// C16-IR97-04 / C16-IR101-04 (independent review, 2026-12-06): staging an intelligence release must be transactional.
// Before the fix, restaging an installed release id deleted MODEL_VERIFIED.json and MODEL_EVIDENCE.json and overwrote
// the installed model files BEFORE the self-test, the dimension check, the spot re-embed and the filtered-generation
// check ran; a refused restage left a valid prior model unverified or changed, and a different model under the same id
// replaced the installed one. Now everything is staged in a private directory, release ids are immutable, and the
// commit is one rename (or, for a byte-identical restage, an atomic addition of new vectors).
using System.Security.Cryptography;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

public class C16IrModelStagingTests
{
    static TrustList Trust(DevRegisterKey k) => TrustList.Parse(DevRegisterKey.TrustList((k, ["model"], false)));
    static DateOnly Today => DateOnly.FromDateTime(DateTime.UtcNow);

    /// Every file under models/<id> with its sha256 (the whole prior installation, byte for byte).
    static SortedDictionary<string, string> Tree(string dir)
    {
        var t = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (!Directory.Exists(dir)) return t;
        foreach (var f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories))
            t[Path.GetRelativePath(dir, f).Replace('\\', '/')] = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(f)));
        return t;
    }

    static void ActivatesAndServesSemantically(FixtureSite site, string modelId, string g)
    {
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        Assert.True(p.LoadHead());
        using var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-ir", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40), Production = false,
        });
        eng.AcquireLock();
        eng.Transition("MODELS", modelId);
        eng.Transition("KNOWLEDGE", g);
        var pin = p.Pin();
        Assert.True(pin.SemanticSearch);
        Assert.Equal(modelId, pin.Models);
        p.Unpin(pin);
    }

    public static TheoryData<string> RefusedRestages => new() { "same_files_bad_pack", "other_model_fails_to_load", "other_model_valid" };

    [Theory]
    [MemberData(nameof(RefusedRestages))]
    public void A_refused_restage_of_an_installed_release_id_leaves_the_prior_installation_byte_identical_and_usable(string variant)
    {
        var (site, g) = C16S3bModelTests.Site("ir-ms-" + variant[..8]);
        using var _ = site;
        var key = new DevRegisterKey();
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        var baseDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            const string id = "M-ir-immutable";
            var good = ModelReleaseBuilder.Write(Path.Combine(baseDir, "good"), id, [gen], key.Sign);
            var ok = ModelStaging.VerifyAndStage(site.Layout, good, Trust(key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.True(ok.Ok, string.Join("; ", ok.Issues));
            var mdir = Path.Combine(site.Layout.ModelsDir, id);
            var before = Tree(mdir);
            Assert.Contains("MODEL_VERIFIED.json", before.Keys);

            var otherModel = "a different test model under the same release id"u8.ToArray();
            ModelStagingReport rep = variant switch
            {
                // identical model files; the vectors do not match the model (fails at the spot re-embed, step 6)
                "same_files_bad_pack" => ModelStaging.VerifyAndStage(site.Layout,
                    ModelReleaseBuilder.Write(Path.Combine(baseDir, "bad"), id, [gen], key.Sign, packEmbedder: new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, noise: 1.0)),
                    Trust(key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts()),
                // a different model under the same id that fails its self-test (step 5)
                "other_model_fails_to_load" => ModelStaging.VerifyAndStage(site.Layout,
                    ModelReleaseBuilder.Write(Path.Combine(baseDir, "other1"), id, [gen], key.Sign, modelBytes: otherModel),
                    Trust(key), false, Today, _ => throw new InvalidOperationException("does not load"), S3b.Contracts()),
                // a different, fully valid model under the same id: release ids are immutable
                _ => ModelStaging.VerifyAndStage(site.Layout,
                    ModelReleaseBuilder.Write(Path.Combine(baseDir, "other2"), id, [gen], key.Sign, modelBytes: otherModel),
                    Trust(key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts()),
            };
            Assert.False(rep.Ok, variant + " was staged");
            Assert.Equal(before, Tree(mdir));                                   // the whole prior installation, unchanged
            var rec = new GenerationCatalog(site.Layout).Model(id);
            Assert.True(rec is { Verified: true } && rec.VectorsFor.Contains(g));
            Assert.Equal(id, ModelStaging.Installed(site.Layout, ModelReleaseBuilder.TestLoader())(ModelReleaseBuilder.ModelSha)?.ModelId);
            Assert.Empty(Directory.GetDirectories(ModelStaging.StagingRoot(site.Layout)));   // no private leftovers (C16-RR-01: own namespace)
            ActivatesAndServesSemantically(site, id, g);                       // subsequent activation and serving
        }
        finally { TestDirs.Delete(baseDir); }
    }

    [Fact]
    public void A_byte_identical_restage_succeeds_and_keeps_the_installed_model_and_vectors()
    {
        var (site, g) = C16S3bModelTests.Site("ir-ms-identical");
        using var _ = site;
        var key = new DevRegisterKey();
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        var baseDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            const string id = "M-ir-same";
            var rel = ModelReleaseBuilder.Write(Path.Combine(baseDir, "a"), id, [gen], key.Sign);
            Assert.True(ModelStaging.VerifyAndStage(site.Layout, rel, Trust(key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts()).Ok);
            var mdir = Path.Combine(site.Layout.ModelsDir, id);
            var before = Tree(mdir);
            var again = ModelStaging.VerifyAndStage(site.Layout, rel, Trust(key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.True(again.Ok, string.Join("; ", again.Issues));
            var after = Tree(mdir);
            Assert.Equal(before.Keys, after.Keys);
            foreach (var (k, v) in before)
                if (k != ModelStaging.EvidenceFile) Assert.Equal(v, after[k]);    // only the evidence of the new verification differs
            ActivatesAndServesSemantically(site, id, g);
        }
        finally { TestDirs.Delete(baseDir); }
    }

    [Fact]
    public void A_new_release_id_refused_late_leaves_no_models_directory()
    {
        var (site, g) = C16S3bModelTests.Site("ir-ms-new-late");
        using var _ = site;
        var key = new DevRegisterKey();
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        var baseDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            var bad = ModelReleaseBuilder.Write(Path.Combine(baseDir, "bad"), "M-ir-new", [gen], key.Sign, packEmbedder: new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, noise: 1.0));
            var rep = ModelStaging.VerifyAndStage(site.Layout, bad, Trust(key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.StartsWith("MODEL_VECTOR_PACK", rep.Issues[0]);
            Assert.False(Directory.Exists(Path.Combine(site.Layout.ModelsDir, "M-ir-new")));   // nothing reached models/
            var selfFail = ModelReleaseBuilder.Write(Path.Combine(baseDir, "self"), "M-ir-new2", [gen], key.Sign);
            var rep2 = ModelStaging.VerifyAndStage(site.Layout, selfFail, Trust(key), false, Today, _ => throw new IOException("simulated failure mid-staging"), S3b.Contracts());
            Assert.StartsWith("MODEL_SELFTEST", rep2.Issues[0]);
            Assert.False(Directory.Exists(Path.Combine(site.Layout.ModelsDir, "M-ir-new2")));
            Assert.Empty(Directory.GetDirectories(ModelStaging.StagingRoot(site.Layout)));
        }
        finally { TestDirs.Delete(baseDir); }
    }

    [Fact]
    public void A_second_concurrent_model_staging_is_refused()
    {
        var (site, g) = C16S3bModelTests.Site("ir-ms-lease");
        using var _ = site;
        var key = new DevRegisterKey();
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        var baseDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            var rel = ModelReleaseBuilder.Write(Path.Combine(baseDir, "a"), "M-ir-lease", [gen], key.Sign);
            var stagingRoot = ModelStaging.StagingRoot(site.Layout);   // C16-RR-01: not under the journal's scratch/
            Directory.CreateDirectory(stagingRoot);
            using (new FileStream(Path.Combine(stagingRoot, ModelStaging.LeaseFile), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None))
            {
                var rep = ModelStaging.VerifyAndStage(site.Layout, rel, Trust(key), false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
                Assert.StartsWith("MODEL_STAGING_LEASE_HELD", rep.Issues[0]);
            }
            Assert.False(Directory.Exists(Path.Combine(site.Layout.ModelsDir, "M-ir-lease")));
        }
        finally { TestDirs.Delete(baseDir); }
    }
}
