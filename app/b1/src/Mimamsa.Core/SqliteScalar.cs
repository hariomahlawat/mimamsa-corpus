using Microsoft.Data.Sqlite;

namespace Mimamsa.Core;

/// One-shot scalar query whose command is always disposed. An undisposed SqliteCommand keeps its prepared statement
/// until the finalizer runs; if a GC collects the command before its connection closes, sqlite3_close_v2 leaves the
/// database file open (a "zombie" connection) and, on Windows, an immediate FileStream open or Directory.Move of the store
/// fails ("file in use" / "access denied"). See SqliteHandleReleaseTests.
internal static class SqliteScalar
{
    public static object? Of(SqliteConnection c, string sql, SqliteTransaction? tx = null)
    {
        using var cmd = new SqliteCommand(sql, c, tx);
        return cmd.ExecuteScalar();
    }
}

/// Commands that live for a whole batch (prepared once, run many times): all disposed together, also on failure,
/// before their connection closes.
internal sealed class CommandSet : IDisposable
{
    readonly List<SqliteCommand> _all = [];

    public SqliteCommand Add(SqliteConnection c, string sql, SqliteTransaction? tx = null)
    {
        var cmd = new SqliteCommand(sql, c, tx); _all.Add(cmd);   // owned by this set: disposed in Dispose()
        return cmd;
    }

    public void Dispose()
    {
        foreach (var cmd in _all) cmd.Dispose();
        _all.Clear();
    }
}
