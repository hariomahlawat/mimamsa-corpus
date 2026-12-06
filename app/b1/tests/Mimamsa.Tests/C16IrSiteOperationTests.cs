// C16-IR101-03 (independent review, 2026-12-06): DELTA import, activation and retention coordinated through the
// site-operation protocol (SiteOperations; mimamsa_importer/siteops.py). Before the fix (a) Prune classified a staged
// generation whose record was malformed as "no delta base" and removed the base it was bound to (ActivationStores
// DeltaBase returned null on every exception), and (b) nothing told Prune that an import was reading its base: a prune
// between the importer's base check and its publish removed the base. Now an unclassifiable record or an unreadable live
// reservation makes Prune remove nothing, a live reservation protects its base, an abandoned one is recovered to
// quarantine, and Prune runs only under the site-operation lock the importer holds while it publishes.
using System.Text;
using Mimamsa.Core.Activation;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

public class C16IrSiteOperationTests
{
    static readonly string[] Gens = ["R1", "R2", "R3", "R4", "R5"];

    sealed class Rig : IDisposable
    {
        public readonly FixtureSite Fx = FixtureSite.Simple("ir101-03", Gens);
        public readonly ActivationEngine Eng;
        public readonly List<string> Log = new();
        public Rig()
        {
            var p = new ActivationParticipant(new SiteInspector(Fx.Layout, Fx.NewReader()));
            p.LoadHead();
            Eng = new ActivationEngine(new ActivationEngineOptions
            {
                Site = Fx.Layout, WriterId = "ir101-03", Database = Fx.Db, Exclusions = Fx.NewReader(), Participant = new DirectParticipantLink(p),
                Disk = new FixedDiskProbe(1L << 40), KeepPrevious = 1, Production = false, Log = m => { lock (Log) Log.Add(m); },
            });
            Eng.AcquireLock();
            Eng.Transition("KNOWLEDGE", "R2");
            Eng.Transition("KNOWLEDGE", "R3");
            Eng.Transition("KNOWLEDGE", "R4");   // active R4, previous R3; R1 and R2 beyond the limit; R5 staged
        }
        public string Gen(string g) => Path.Combine(Fx.Layout.GenerationsDir, g, "generation.json");
        public List<string> Installed() => new GenerationCatalog(Fx.Layout).Installed();
        public void Dispose() { try { Eng.ReleaseLock(); } catch { } Eng.Dispose(); Fx.Dispose(); }
    }

    /// A reservation written exactly as siteops.py writes it; the returned handle holds its owner lock (null: abandoned).
    static FileStream? Reserve(SiteLayout s, string release, string? baseRelease, bool alive, string? rawBody = null)
    {
        var dir = SiteOperations.ReservationsPath(s);
        Directory.CreateDirectory(dir);
        var path = Path.Combine(dir, release + ".json");
        File.WriteAllText(path, rawBody ?? $"{{\"base_release_id\": \"{baseRelease}\", \"created_at\": \"2026-12-06T00:00:00Z\", \"pid\": 1, \"record_kind\": \"import_reservation\", \"release_id\": \"{release}\"}}");
        if (!alive) return null;
        var f = new FileStream(path, FileMode.Open, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete);
        f.Lock(SiteOperations.LockOffset, 1);
        return f;
    }

    public static TheoryData<string> Malformed => new()
    {
        "{\"release_id\": \"R5\", \"delta\": {\"base_release_id\": \"R1\"",         // truncated
        "{\"release_id\": \"R5\", \"delta\": \"R1\"}",                              // delta not an object
        "{\"release_id\": \"R5\", \"delta\": {\"base_release_id\": 1}}",            // base not a string
        "{\"release_id\": \"R5\", \"delta\": {}}",                                  // base missing
        "[\"not an object\"]",
        "\u0000\u0001 not json",
    };

    [Theory]
    [MemberData(nameof(Malformed))]
    public void A_staged_generation_whose_record_cannot_be_classified_makes_prune_remove_nothing(string record)
    {
        using var r = new Rig();
        File.WriteAllText(r.Gen("R5"), record);
        var before = r.Installed();
        Assert.Empty(r.Eng.Prune());
        Assert.Equal(before, r.Installed());
        Assert.Contains(r.Log, m => m.Contains("cannot be classified") && m.Contains("R5"));
        File.WriteAllText(r.Gen("R5"), "{\"release_id\": \"R5\", \"delta\": {\"base_release_id\": \"R1\", \"base_policy\": \"active\"}}");
        Assert.Equal(["R2", "R5"], r.Eng.Prune().Order(StringComparer.Ordinal));   // classified again: the base R1 kept
    }

    [Fact]
    public void A_live_import_reservation_protects_its_base_and_an_abandoned_one_is_recovered_to_quarantine()
    {
        using var r = new Rig();
        using (Reserve(r.Fx.Layout, "R9", "R1", alive: true))
        {
            Assert.Equal(["R2", "R5"], r.Eng.Prune().Order(StringComparer.Ordinal));   // R1 is being read by an import
            Assert.Contains("R1", r.Installed());
        }
        // the importer died: its OS lock is gone; the reservation is recovered (moved, never deleted) and R1 is history
        Assert.Equal(["R1"], r.Eng.Prune());
        Assert.Empty(Directory.GetFiles(SiteOperations.ReservationsPath(r.Fx.Layout)));
        Assert.Single(Directory.GetFiles(Path.Combine(r.Fx.Root, "quarantine", SiteOperations.ReservationsDir)));
        Assert.Contains(r.Log, m => m.Contains("abandoned import reservation recovered"));
    }

    [Fact]
    public void An_unreadable_live_import_reservation_makes_prune_remove_nothing()
    {
        using var r = new Rig();
        using (Reserve(r.Fx.Layout, "R9", null, alive: true, rawBody: "{\"record_kind\": \"import_reservation\""))
        {
            Assert.Empty(r.Eng.Prune());
            Assert.Contains(r.Log, m => m.Contains("unreadable live import reservation"));
        }
    }

    [Fact]
    public void Prune_removes_nothing_while_an_importer_holds_the_site_operation_lock()
    {
        using var r = new Rig();
        var saved = SiteOperations.Timeout;
        SiteOperations.Timeout = TimeSpan.FromMilliseconds(300);
        try
        {
            using var held = new FileStream(SiteOperations.LockPath(r.Fx.Layout), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete);
            held.Lock(SiteOperations.LockOffset, 1);       // as siteops.py holds it while it re-checks the base and publishes
            Assert.Empty(r.Eng.Prune());
            Assert.Contains(r.Log, m => m.Contains("site-operation lock"));
            held.Unlock(SiteOperations.LockOffset, 1);
            Assert.Equal(["R1", "R2", "R5"], r.Eng.Prune().Order(StringComparer.Ordinal));
        }
        finally { SiteOperations.Timeout = saved; }
    }

    [Fact]
    public void A_prune_racing_an_import_publish_is_wholly_before_or_wholly_after_it()
    {
        // barrier-controlled interleaving of the importer protocol (reserve -> long base read -> lock, re-check, publish,
        // release reservation) with a concurrent Prune, in both orders
        foreach (var pruneFirst in new[] { true, false })
        {
            using var r = new Rig();
            using var reservation = Reserve(r.Fx.Layout, "R9", "R1", alive: true);
            List<string>? pruned = null;
            if (pruneFirst) pruned = r.Eng.Prune();         // during the base read: the reservation protects R1
            using (var op = SiteOperations.TryAcquire(r.Fx.Layout))
            {
                Assert.NotNull(op);
                var t = Task.Run(() => r.Eng.Prune());
                Assert.False(t.Wait(250));                  // prune waits for the publish to finish
                Assert.Contains("R1", r.Installed());      // the importer's re-check under the lock: base retained
                Directory.CreateDirectory(Path.Combine(r.Fx.Layout.GenerationsDir, "R9"));
                File.WriteAllText(r.Gen("R9"), "{\"release_id\": \"R9\", \"delta\": {\"base_release_id\": \"R1\", \"base_policy\": \"retained\"}}");
                reservation!.Unlock(SiteOperations.LockOffset, 1);
                reservation.Dispose();
                File.Delete(Path.Combine(SiteOperations.ReservationsPath(r.Fx.Layout), "R9.json"));
                op!.Dispose();
                Assert.True(t.Wait(TimeSpan.FromSeconds(10)));
                pruned = (pruned ?? []).Concat(t.Result).ToList();
            }
            Assert.DoesNotContain("R1", pruned);            // the staged delta R9 now protects its base
            Assert.Contains("R1", r.Installed());
        }
    }

    [Fact]
    public void Lock_offsets_and_names_match_the_python_importer()
    {
        var py = File.ReadAllText(TestDirs.RepoFile("app", "importer", "mimamsa_importer", "siteops.py"), Encoding.UTF8);
        Assert.Contains("LOCK_OFFSET = 1 << 30", py);
        Assert.Equal(1L << 30, SiteOperations.LockOffset);
        Assert.Contains($"LOCK_FILE = \"{SiteOperations.LockFile}\"", py);
        Assert.Contains($"RESERVATIONS_DIR = \"{SiteOperations.ReservationsDir}\"", py);
        Assert.Contains("\"record_kind\": \"import_reservation\"", py);
    }
}
