// C16-RR-01 (independent re-review of the C16 IR corrections, head 37d3e401): model staging must decide everything about
// an existing release id UNDER its staging lease, must never be disturbed by journal recovery, and an identical restage
// must be one transaction with a single commit point (MODEL_VERIFIED.json, written last).
//
// Barrier-controlled (ModelStaging.TestHook + ManualResetEventSlim; no timing or sleeps):
//   - two stagers of the same release id with DIFFERENT model files; B inspects the (absent) id, pauses before taking
//     the lease, A stages and publishes, then B resumes. Before the fix B still believed the id absent, moved A's verified
//     installation aside and installed B under the same id (immutable identity defeated).
//   - journal recovery while a model staging holds its lease. Before the fix the staging root lived under scratch/,
//     which Recover cleans recursively: on Windows recovery failed on the open lease, on Linux it deleted a live lease.
//   - a crash at final publication, and between the vector, evidence and marker updates of an identical restage.
//   - an identical restage whose params differ from the installed params for the same generation (before the fix only
//     the .mimvec hash was compared, and the release was accepted while the installed params stayed as they were).
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.Generation;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

/// ModelStaging.TestHook is process-wide: every test that sets it runs in this one (sequential) collection, and each hook
/// acts only on its own site root, so stagings of other test classes running in parallel pass through untouched.
[CollectionDefinition("ModelStagingHook", DisableParallelization = false)]
public sealed class ModelStagingHookCollection;

[Collection("ModelStagingHook")]
public class C16IrRr01ModelStagingRaceTests
{
    static TrustList Trust(DevRegisterKey k) => TrustList.Parse(DevRegisterKey.TrustList((k, ["model"], false)));
    static DateOnly Today => DateOnly.FromDateTime(DateTime.UtcNow);
    static readonly TimeSpan Wait = TimeSpan.FromSeconds(60);
    static readonly byte[] OtherModel = Encoding.ASCII.GetBytes("rr-01: a different model published under the same release id");

    static SortedDictionary<string, string> Tree(string dir)
    {
        var t = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (!Directory.Exists(dir)) return t;
        foreach (var f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories))
            t[Path.GetRelativePath(dir, f).Replace('\\', '/')] = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(f)));
        return t;
    }

    sealed class Ctx : IDisposable
    {
        public FixtureSite Site = null!;
        public string G = null!;
        public GenerationStore Gen = null!;
        public DevRegisterKey Key = new();
        public string RelDir = null!;
        public string Rel(string name, string id, IEnumerable<GenerationStore>? packsFor = null, byte[]? modelBytes = null, Func<byte[], byte[]>? paramsTransform = null) =>
            ModelReleaseBuilder.Write(Path.Combine(RelDir, name), id, packsFor ?? [Gen], Key.Sign, modelBytes: modelBytes, paramsTransform: paramsTransform);
        public ModelStagingReport Stage(string rel) =>
            ModelStaging.VerifyAndStage(Site.Layout, rel, Trust(Key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
        public void Dispose() { ModelStaging.TestHook = null; Site.Dispose(); TestDirs.Delete(RelDir); }
    }

    static Ctx New(string label)
    {
        var (site, g) = C16S3bModelTests.Site(label);
        return new Ctx
        {
            Site = site, G = g, Gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g),
            RelDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel"),
        };
    }

    static ActivationEngine Engine(FixtureSite site, ActivationParticipant p) => new(new ActivationEngineOptions
    {
        Site = site.Layout, WriterId = "rr-01", Database = site.Db, Exclusions = site.NewReader(),
        Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40), Production = false,
    });

    static void ActivatesAndServesSemantically(FixtureSite site, string modelId, string g)
    {
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        Assert.True(p.LoadHead());
        using var eng = Engine(site, p);
        eng.AcquireLock();
        eng.Transition("MODELS", modelId);
        eng.Transition("KNOWLEDGE", g);
        var pin = p.Pin();
        Assert.True(pin.SemanticSearch);
        Assert.Equal(modelId, pin.Models);
        p.Unpin(pin);
        eng.ReleaseLock();
    }

    /// Runs `stage` on its own thread; the thread pauses at hook point `at` (this site only) until released.
    sealed class PausedStager
    {
        public readonly ManualResetEventSlim Paused = new(false), Go = new(false);
        public ModelStagingReport? Report;
        public Exception? Error;
        public readonly Thread Thread;
        public PausedStager(Func<ModelStagingReport> stage)
        {
            Thread = new Thread(() => { try { Report = stage(); } catch (Exception e) { Error = e; } }) { IsBackground = true };
        }
        public void Hook(string point, string at)
        {
            if (Thread.CurrentThread != Thread || point != at) return;
            Paused.Set();
            if (!Go.Wait(Wait)) throw new TimeoutException("barrier never released");
        }
        public void Finish() { Go.Set(); Assert.True(Thread.Join(Wait), "the paused stager did not finish"); Assert.Null(Error); }
    }

    [Fact]
    public void RR01_a_stager_that_inspected_the_id_before_another_published_it_is_refused_and_the_published_release_is_untouched()
    {
        using var c = New("rr01-race");
        const string id = "M-rr01-race";
        var relA = c.Rel("a", id);
        var relB = c.Rel("b", id, modelBytes: OtherModel);
        var b = new PausedStager(() => c.Stage(relB));
        var root = c.Site.Layout.Root;
        ModelStaging.TestHook = (point, r) => { if (r == root) b.Hook(point, "before-lease"); };
        b.Thread.Start();
        Assert.True(b.Paused.Wait(Wait), "B never reached the lease");     // B has inspected the absent id and is paused
        var a = c.Stage(relA);                                               // A takes the lease, stages and publishes
        Assert.True(a.Ok, string.Join("; ", a.Issues));
        var mdir = Path.Combine(c.Site.Layout.ModelsDir, id);
        var published = Tree(mdir);
        b.Finish();                                                          // B now acquires the lease after A
        Assert.False(b.Report!.Ok, "a different model was installed under an already published release id");
        Assert.StartsWith("MODEL_RELEASE_ID_CONFLICT", b.Report.Issues[0]);
        Assert.Equal(published, Tree(mdir));                                 // A's verified installation, byte for byte
        Assert.Equal(id, ModelStaging.Installed(c.Site.Layout, ModelReleaseBuilder.TestLoader())(ModelReleaseBuilder.ModelSha)?.ModelId);
        Assert.Null(ModelStaging.Installed(c.Site.Layout, ModelReleaseBuilder.TestLoader())(Convert.ToHexStringLower(SHA256.HashData(OtherModel))));
        ModelStaging.TestHook = null;
        ActivatesAndServesSemantically(c.Site, id, c.G);
    }

    [Fact]
    public void RR01_journal_recovery_while_a_model_staging_holds_its_lease_neither_fails_nor_disturbs_the_staging()
    {
        using var c = New("rr01-recover");
        const string id = "M-rr01-recover";
        var rel = c.Rel("a", id);
        var b = new PausedStager(() => c.Stage(rel));
        var root = c.Site.Layout.Root;
        ModelStaging.TestHook = (point, r) => { if (r == root) b.Hook(point, "before-commit"); };
        b.Thread.Start();
        Assert.True(b.Paused.Wait(Wait), "the staging never reached its commit");   // lease held, private directory complete
        var p = new ActivationParticipant(new SiteInspector(c.Site.Layout, c.Site.NewReader()));
        Assert.True(p.LoadHead());
        using (var eng = Engine(c.Site, p))
        {
            eng.AcquireLock();
            Assert.Null(Record.Exception(() => eng.Recover()));            // recovery never touches the model staging namespace
            eng.ReleaseLock();
        }
        // the lease survived recovery: a second staging is still refused while the first holds it
        var second = c.Stage(c.Rel("c", "M-rr01-recover-2"));
        Assert.StartsWith("MODEL_STAGING_LEASE_HELD", second.Issues[0]);
        b.Finish();
        Assert.True(b.Report!.Ok, string.Join("; ", b.Report.Issues));
        Assert.True(new GenerationCatalog(c.Site.Layout).Model(id) is { Verified: true } m && m.VectorsFor.Contains(c.G));
        ModelStaging.TestHook = null;
        ActivatesAndServesSemantically(c.Site, id, c.G);
    }

    [Fact]
    public void RR01_a_crash_at_final_publication_publishes_nothing_and_a_later_staging_succeeds()
    {
        using var c = New("rr01-crash-pub");
        const string id = "M-rr01-crash";
        var rel = c.Rel("a", id);
        var root = c.Site.Layout.Root;
        ModelStaging.TestHook = (point, r) => { if (r == root && point == "before-commit") throw new IOException("simulated crash at final publication"); };
        Assert.Throws<IOException>(() => c.Stage(rel));
        Assert.False(Directory.Exists(Path.Combine(c.Site.Layout.ModelsDir, id)));
        Assert.Null(new GenerationCatalog(c.Site.Layout).Model(id));
        ModelStaging.TestHook = null;
        var ok = c.Stage(rel);
        Assert.True(ok.Ok, string.Join("; ", ok.Issues));
        // and a crash at the publication of a DIFFERENT model under the now published id leaves it byte-identical
        var mdir = Path.Combine(c.Site.Layout.ModelsDir, id);
        var published = Tree(mdir);
        ModelStaging.TestHook = (point, r) => { if (r == root && point == "before-commit") throw new IOException("simulated crash at final publication"); };
        var other = c.Rel("b", id, modelBytes: OtherModel);
        try { Assert.False(c.Stage(other).Ok); } catch (IOException) { }
        ModelStaging.TestHook = null;
        Assert.Equal(published, Tree(mdir));
        ActivatesAndServesSemantically(c.Site, id, c.G);
    }

    [Fact]
    public void RR01_a_crash_after_setting_aside_a_never_verified_attempt_publishes_nothing_and_leaves_nothing_behind()
    {
        using var c = New("rr01-aside");
        const string id = "M-rr01-aside";
        new GenerationCatalog(c.Site.Layout).StageModel(id, false, []);    // a never-verified attempt under the id
        var rel = c.Rel("a", id);
        var root = c.Site.Layout.Root;
        ModelStaging.TestHook = (point, r) => { if (r == root && point == "new:prior-set-aside") throw new IOException("simulated crash between set-aside and publication"); };
        Assert.Throws<IOException>(() => c.Stage(rel));
        ModelStaging.TestHook = null;
        Assert.Null(new GenerationCatalog(c.Site.Layout).Model(id));        // nothing verified was ever visible
        var ok = c.Stage(rel);
        Assert.True(ok.Ok, string.Join("; ", ok.Issues));
        Assert.Empty(Directory.GetDirectories(ModelStaging.StagingRoot(c.Site.Layout)));   // the set-aside copy was removed under the lease
        Assert.False(Directory.Exists(Path.Combine(c.Site.Layout.ScratchDir, "model-staging")));   // never in the journal's scratch/
        ActivatesAndServesSemantically(c.Site, id, c.G);
    }

    [Fact]
    public void RR01_an_identical_restage_with_different_params_for_an_installed_generation_is_refused_and_changes_nothing()
    {
        using var c = New("rr01-params");
        const string id = "M-rr01-params";
        Assert.True(c.Stage(c.Rel("a", id)).Ok);
        var mdir = Path.Combine(c.Site.Layout.ModelsDir, id);
        var before = Tree(mdir);
        // identical model files and identical vector bytes; the params record another query prefix
        var rel = c.Rel("b", id, paramsTransform: b =>
        {
            var o = JsonNode.Parse(b)!.AsObject();
            o["query_prefix"] = "q: ";
            return Encoding.UTF8.GetBytes(o.ToJsonString());
        });
        var rep = c.Stage(rel);
        Assert.False(rep.Ok, "an identical restage with different params was accepted");
        Assert.StartsWith("MODEL_RELEASE_ID_CONFLICT", rep.Issues[0]);
        Assert.Equal(before, Tree(mdir));
        ActivatesAndServesSemantically(c.Site, id, c.G);
    }

    public static TheoryData<string> RestageCrashPoints => new() { "restage:vectors-written", "restage:evidence-written" };

    [Theory]
    [MemberData(nameof(RestageCrashPoints))]
    public void RR01_a_crash_inside_an_identical_restage_never_advertises_absent_vectors_and_the_restage_can_complete(string crashAt)
    {
        using var c = New("rr01-rs-" + crashAt[8..12]);
        const string id = "M-rr01-restage";
        var r0 = c.Stage(c.Rel("a", id, packsFor: []));                   // installed and verified, vectors for nothing yet
        Assert.True(r0.Ok, string.Join("; ", r0.Issues));
        var cat = new GenerationCatalog(c.Site.Layout);
        Assert.Empty(cat.Model(id)!.VectorsFor);
        var rel = c.Rel("b", id);                                            // identical model files, vectors for G
        var root = c.Site.Layout.Root;
        ModelStaging.TestHook = (point, r) => { if (r == root && point == crashAt) throw new IOException("simulated crash " + crashAt); };
        Assert.Throws<IOException>(() => c.Stage(rel));
        ModelStaging.TestHook = null;
        // the marker advertises only what was advertised before the crash, and every advertised vector is present
        var m = cat.Model(id)!;
        Assert.True(m.Verified);
        Assert.DoesNotContain(c.G, m.VectorsFor);
        var mdir = Path.Combine(c.Site.Layout.ModelsDir, id);
        foreach (var v in m.VectorsFor)
        {
            Assert.True(File.Exists(Path.Combine(mdir, "vectors", v + ".mimvec")));
            Assert.True(File.Exists(Path.Combine(mdir, "vectors", v + ".params.json")));
        }
        var again = c.Stage(rel);
        Assert.True(again.Ok, string.Join("; ", again.Issues));
        Assert.Contains(c.G, cat.Model(id)!.VectorsFor);
        ActivatesAndServesSemantically(c.Site, id, c.G);
    }

    // ---- C16 round 3 (R3-04): the manifest that is parsed is the exact, hash-verified signed snapshot.

    [Fact]
    public void R3_04_a_manifest_swapped_after_the_inventory_check_cannot_stage_under_the_original_signature()
    {
        // A valid signed model release. Between the inventory pass (every listed file hashed) and the manifest parse,
        // the manifest on the medium is replaced by one that differs only in an unused field (the release id). The
        // original signature must not stage the alternate id: the bytes parsed are the bytes whose hash the signed
        // inventory lists, or staging is refused (MODEL_MANIFEST) and nothing is installed.
        using var c = New("r3-04");
        const string id = "M-r3-04", alt = "M-r3-04-alt";
        var rel = c.Rel("rel", id);
        var manifest = Path.Combine(rel, ModelStaging.Manifest);
        var swapped = JsonNode.Parse(File.ReadAllBytes(manifest))!.AsObject();
        swapped["release_id"] = alt;
        int fired = 0;
        ModelStaging.TestHook = (point, root) =>
        {
            if (root != c.Site.Root || point != "manifest:before-read" || Interlocked.Exchange(ref fired, 1) == 1) return;
            File.WriteAllText(manifest, swapped.ToJsonString());
        };
        var rep = c.Stage(rel);
        Assert.Equal(1, fired);
        Assert.False(rep.Ok);
        Assert.StartsWith("MODEL_MANIFEST", rep.Issues[0]);
        Assert.False(Directory.Exists(Path.Combine(c.Site.Layout.ModelsDir, alt)));
        Assert.False(Directory.Exists(Path.Combine(c.Site.Layout.ModelsDir, id)));
        Assert.Null(new GenerationCatalog(c.Site.Layout).Model(alt));
    }
}
