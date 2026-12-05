// Root cause of the Windows "file in use" / "access denied" text-store flakes (run 47490206551,
// TextStoreTests.ADerivativeRestoredAfterTheBuildIsAvailableAfterReopen at the DiskTextStore.Build FileStream open; and
// locally TextStoreTests.ReopenedMetadataIsBoundToTheGenerationRecords at the quarantine Directory.Move).
//
// A SqliteCommand that is never disposed keeps its prepared statement. SqliteConnection.Close disposes only the commands
// it can still reach through weak references; if a garbage collection ran after the command's last use, the command is
// gone, its statement is finalised later on the finalizer thread, and sqlite3_close_v2 leaves a "zombie" connection that
// holds the database FILE OPEN until then. On Windows that open handle makes an immediate FileStream open with write
// access, or a Directory.Move of the store, fail. Disposing every command closes the file deterministically.
//
// The tests are deterministic: the finalizer thread is held by a handshake (no sleeps), so "collected but not yet
// finalised" is forced rather than hoped for.
using System.Runtime.CompilerServices;
using Microsoft.Data.Sqlite;

namespace Mimamsa.Tests;

[Collection(nameof(FinalizerHoldingCollection))]
public class SqliteHandleReleaseTests : IDisposable
{
    readonly string _dir = Path.Combine(Path.GetTempPath(), "mimamsa-sqlite-handles-" + Guid.NewGuid().ToString("N")[..8]);

    public SqliteHandleReleaseTests() => Directory.CreateDirectory(_dir);

    public void Dispose()
    {
        GC.Collect(); GC.WaitForPendingFinalizers();
        try { Directory.Delete(_dir, true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }

    sealed class FinalizerBlocker(ManualResetEventSlim entered, ManualResetEventSlim release)
    {
        ~FinalizerBlocker() { entered.Set(); release.Wait(TimeSpan.FromSeconds(60)); }
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static void Abandon(ManualResetEventSlim entered, ManualResetEventSlim release) => _ = new FinalizerBlocker(entered, release);

    /// Holds the finalizer thread inside a finalizer until `release` is set (handshake: returns once it is held).
    static void HoldFinalizerThread(ManualResetEventSlim entered, ManualResetEventSlim release)
    {
        Abandon(entered, release);
        GC.Collect();
        Assert.True(entered.Wait(TimeSpan.FromSeconds(30)), "the finalizer thread was not reached");
    }

    string NewDb()
    {
        var db = Path.Combine(_dir, Guid.NewGuid().ToString("N")[..8] + ".sqlite");
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = db, Mode = SqliteOpenMode.ReadWriteCreate, Pooling = false }.ToString());
        c.Open();
        using var cmd = new SqliteCommand("CREATE TABLE t(x INTEGER); INSERT INTO t VALUES (1);", c);
        cmd.ExecuteNonQuery();
        return db;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static object? QueryLeavingTheCommandUndisposed(SqliteConnection c) => new SqliteCommand("SELECT count(*) FROM t", c).ExecuteScalar();

    [MethodImpl(MethodImplOptions.NoInlining)]
    static object? QueryDisposingTheCommand(SqliteConnection c) { using var cmd = new SqliteCommand("SELECT count(*) FROM t", c); return cmd.ExecuteScalar(); }

    /// Opens, queries, lets a GC run before the close (as one may at any time on a busy host), closes; then reports
    /// whether the database file can be opened exclusively right away.
    bool FileFreeRightAfterClose(string db, Func<SqliteConnection, object?> query)
    {
        using (var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = db, Mode = SqliteOpenMode.ReadOnly, Pooling = false }.ToString()))
        {
            c.Open();
            Assert.Equal(1L, query(c));
            GC.Collect();   // the command is unreachable now; its statement can only be finalised by the (held) finalizer thread
        }
        try { using var f = new FileStream(db, FileMode.Open, FileAccess.ReadWrite, FileShare.None); return true; }
        catch (IOException) { return false; }
    }

    /// The mechanism, demonstrated: with the finalizer thread held, an undisposed command keeps the file open after
    /// Close; a disposed one does not. (Windows only: POSIX has no mandatory sharing modes, so the open file is not
    /// observable there.)
    [Fact]
    public void AnUndisposedCommandKeepsTheFileOpenAfterCloseUntilFinalisedADisposedOneDoesNot()
    {
        if (!OperatingSystem.IsWindows()) return;
        var leaky = NewDb(); var clean = NewDb();
        using var entered = new ManualResetEventSlim(); using var release = new ManualResetEventSlim();
        HoldFinalizerThread(entered, release);
        try
        {
            Assert.True(FileFreeRightAfterClose(clean, QueryDisposingTheCommand), "a disposed command left the file open");
            Assert.False(FileFreeRightAfterClose(leaky, QueryLeavingTheCommandUndisposed),
                "expected the zombie connection: the undisposed command's statement is not finalised yet");
        }
        finally { release.Set(); }
        GC.Collect(); GC.WaitForPendingFinalizers();
        using (new FileStream(leaky, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { }   // released once finalised
    }

    /// The fix, enforced: no product SQLite code creates a command it does not dispose (no `new SqliteCommand(...).Execute*`
    /// chains, and every other `new SqliteCommand(` is a `using` declaration or statement).
    [Fact]
    public void EverySqliteCommandInTheProductIsDisposed()
    {
        var src = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "..", "src"));
        Assert.True(Directory.Exists(src), src);
        var offenders = new List<string>();
        foreach (var file in Directory.EnumerateFiles(src, "*.cs", SearchOption.AllDirectories)
                     .Where(f => !f.Contains($"{Path.DirectorySeparatorChar}obj{Path.DirectorySeparatorChar}") && !f.Contains($"{Path.DirectorySeparatorChar}bin{Path.DirectorySeparatorChar}")))
        {
            var lines = File.ReadAllLines(file);
            for (int i = 0; i < lines.Length; i++)
            {
                var l = lines[i];
                foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(l, @"new SqliteCommand\("))
                {
                    var before = l[..m.Index];
                    bool usingDecl = System.Text.RegularExpressions.Regex.IsMatch(before, @"using\s*(\(\s*)?var\s+\w+\s*=\s*$");
                    // `using (var r = new SqliteCommand(..).ExecuteReader())` disposes the reader, not the command
                    bool chained = System.Text.RegularExpressions.Regex.IsMatch(l[m.Index..], @"^new SqliteCommand\([^;]*\)\s*\.\s*Execute");
                    // the one sanctioned owner: CommandSet.Add registers the command for disposal on the same line
                    bool owned = Path.GetFileName(file) == "SqliteScalar.cs" && l[m.Index..].Contains("_all.Add(cmd);");
                    if ((!usingDecl && !owned) || chained) offenders.Add($"{Path.GetRelativePath(src, file)}:{i + 1}: {l.Trim()}");
                }
                if (l.Contains(".CreateCommand()")) offenders.Add($"{Path.GetRelativePath(src, file)}:{i + 1}: {l.Trim()}");
            }
        }
        Assert.True(offenders.Count == 0, "SqliteCommand not disposed:\n" + string.Join("\n", offenders));
    }
}

/// Tests that hold the finalizer thread do not run in parallel with each other.
[CollectionDefinition(nameof(FinalizerHoldingCollection), DisableParallelization = true)]
public class FinalizerHoldingCollection { }
