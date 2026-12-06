// C16-IR101-03 (independent review, 2026-12-06): the site-operation protocol that coordinates a DELTA import (Python
// importer, mimamsa_importer/siteops.py), retention (ActivationEngine.Prune) and activation on one site.
//
//   SITE_OPERATION.lock  (site root) the shared serialisation point. A site operation that reads or changes which
//                        generations exist holds an OS byte-range lock on it at LockOffset: the importer while it
//                        creates or releases an import reservation and while it re-checks its base and publishes (the
//                        rename into generations/), and Prune for its whole decision and removal. Bounded waits; a
//                        contended lock refuses (the importer) or skips (Prune removes nothing), never proceeds.
//   import-reservations/<release_id>.json
//                        a durable import reservation {record_kind, release_id, base_release_id, created_at, pid}, written
//                        (under the site lock) BEFORE the importer checks or reads its base. While its owner lives it holds
//                        a byte-range lock on the file at LockOffset (beyond the content, so readers are never blocked).
//                        Prune keeps the base of every live reservation. A reservation whose lock can be taken is
//                        abandoned (its importer died): Prune or the next import moves it to quarantine/import-reservations
//                        (never deleted) and the base is ordinary history again. An unreadable live reservation, or an
//                        unreadable generation record (DeltaBase unknown), makes Prune remove nothing (fail closed).
//
// Linearisation: the importer re-checks, under the site lock, that its base is still retained (and, for policy
// "active", still ACTIVE) and renames the generation into place before releasing the lock; Prune decides and removes
// under the same lock. A prune therefore happens wholly before (the re-check refuses the import) or wholly after the
// publish (the staged generation's DeltaBase protects the base).
//
// C16-RR-03 (independent re-review): the activation tool writes the KNOWLEDGE pointer (ACTIVE) under the same lock
// (ActivationEngine.RollForward), so ACTIVE cannot change between the importer's re-check and its rename: a switch falls
// wholly before the publish (the "active" re-check refuses the import) or wholly after it. Lock order: LOCK.guard ->
// SITE_OPERATION.lock in the tool (Prune and the pointer write alike); importer lock -> SITE_OPERATION.lock in the
// importer, which never takes LOCK.guard. No cycle exists, and every wait is bounded.
//
// C16-RR-02: ImporterOffset (LockOffset + 1) is the importer's single-importer lock, held for a whole import. The tool
// never takes it; the constant is here so both sides agree on the byte range (a test enforces it).
using System.Text.Json.Nodes;

namespace Mimamsa.Core.Activation;

public static class SiteOperations
{
    public const string LockFile = "SITE_OPERATION.lock";
    public const string ReservationsDir = "import-reservations";
    public const long LockOffset = 1L << 30;   // the same offset in siteops.py; beyond any record's content
    public const long ImporterOffset = LockOffset + 1;   // siteops.IMPORTER_OFFSET (C16-RR-02); never taken by the tool

    public static TimeSpan Timeout { get; set; } = TimeSpan.FromSeconds(10);

    public static string LockPath(SiteLayout s) => Path.Combine(s.Root, LockFile);
    public static string ReservationsPath(SiteLayout s) => Path.Combine(s.Root, ReservationsDir);

    static FileStream Open(string path, FileMode mode) =>
        new(path, mode, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete, 1, FileOptions.None);

    /// The site-operation lock, or null when it stayed held by another operation for `timeout`.
    public static IDisposable? TryAcquire(SiteLayout s, TimeSpan? timeout = null)
    {
        var deadline = DateTime.UtcNow + (timeout ?? Timeout);
        while (true)
        {
            var f = Open(LockPath(s), FileMode.OpenOrCreate);
            try { f.Lock(LockOffset, 1); return new Held(f); }
            catch (IOException) { f.Dispose(); }
            if (DateTime.UtcNow >= deadline) return null;
            Thread.Sleep(20);
        }
    }

    sealed class Held(FileStream f) : IDisposable
    {
        bool _done;
        public void Dispose()
        {
            if (_done) return;
            _done = true;
            try { f.Unlock(LockOffset, 1); } catch (IOException) { }
            f.Dispose();
        }
    }

    /// True while the owner of the reservation file holds its lock (an OS lock is released when its process dies).
    public static bool OwnerAlive(string reservationPath)
    {
        FileStream f;
        try { f = Open(reservationPath, FileMode.Open); }
        catch (FileNotFoundException) { return false; }
        catch (DirectoryNotFoundException) { return false; }
        catch (IOException) { return true; }               // cannot be opened: treat as held (fail closed)
        catch (UnauthorizedAccessException) { return true; }
        using (f)
        {
            try { f.Lock(LockOffset, 1); }
            catch (IOException) { return true; }
            try { f.Unlock(LockOffset, 1); } catch (IOException) { }
            return false;
        }
    }

    public sealed record Reservations(HashSet<string> ProtectedBases, List<string> Recovered, string? Unknown);

    /// Live reservations (their bases are protected); abandoned ones are moved to quarantine when `recover` (the caller
    /// holds the site lock). Unknown is set when a live reservation cannot be read: the caller must not prune.
    public static Reservations ReadReservations(SiteLayout s, bool recover)
    {
        var bases = new HashSet<string>(StringComparer.Ordinal);
        var recovered = new List<string>();
        string? unknown = null;
        var dir = ReservationsPath(s);
        if (!Directory.Exists(dir)) return new(bases, recovered, null);
        foreach (var f in Directory.GetFiles(dir).Order(StringComparer.Ordinal))
        {
            var name = Path.GetFileName(f);
            if (name.StartsWith('.')) continue;                 // a reservation being written (tmp): not yet published
            if (!OwnerAlive(f))
            {
                if (recover)
                {
                    var q = Path.Combine(s.Root, "quarantine", ReservationsDir);
                    Directory.CreateDirectory(q);
                    try { File.Move(f, Path.Combine(q, $"{name}-{DateTime.UtcNow.Ticks}")); recovered.Add(name); }
                    catch (IOException) { unknown ??= name + ": abandoned reservation could not be recovered"; }
                }
                continue;
            }
            try
            {
                var b = DurableFile.ReadIfExists(f);
                var o = b is null ? null : JsonNode.Parse(b) as JsonObject;
                if (o is null || (string?)o["record_kind"] != "import_reservation" || o["base_release_id"] is not JsonValue v
                    || !v.TryGetValue<string>(out var baseId))
                    throw new FormatException("not an import reservation");
                bases.Add(SiteLayout.CheckId(baseId));
            }
            catch (Exception e) when (e is FormatException or System.Text.Json.JsonException or InvalidOperationException or ActivationRefused or IOException)
            {
                unknown ??= name + ": unreadable live import reservation";
            }
        }
        return new(bases, recovered, unknown);
    }
}
