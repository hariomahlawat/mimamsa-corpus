// C16-RR-04 (independent re-review of the C16 IR corrections, head 37d3e401): binding a served slot to a model release
// must pin the FULL embedder identity, not only model.onnx. A process may load its SentencePiece tokenizer from an
// independent path (Mimamsa:Hybrid:SentencePieceModel) and its prefixes, pooling and query truncation from configuration;
// two releases may share an ONNX hash yet differ in tokenizer bytes or external data. Before the fix
// SlotModelBinding.RequiredModelRelease compared the ONNX sha only, so a process with another tokenizer (or another query
// configuration) passed and embedded queries into a space the release's vectors do not live in.
//
// The release's identity (tokenizer sha, ONNX external data, embedding configuration) is recorded at staging in
// MODEL_EVIDENCE.json `embedder_identity`; the process embedder declares its own through IPassageEmbedder; any
// difference, or an undeclared tokenizer, is MODEL_NOT_SERVABLE.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;
using Mimamsa.Tests.Activation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public class C16IrRr04ModelIdentityTests
{
    const string M1 = "M-rr04-1", M1t = "M-rr04-1t", M1x = "M-rr04-1x";
    static readonly byte[] OtherTokenizer = "spm, but another vocabulary"u8.ToArray();
    static readonly byte[] ExternalData = "onnx external data of the test model"u8.ToArray();
    static string Sha(byte[] b) => Convert.ToHexStringLower(SHA256.HashData(b));
    static DateOnly Today => DateOnly.FromDateTime(DateTime.UtcNow);

    sealed class Rig : IDisposable
    {
        public FixtureSite Site = null!;
        public string G = null!;
        public string RelDir = null!;
        public GenerationStore Gen = null!;
        public SearchIndex Ix = null!;
        public Dictionary<string, ModelStagingReport> Reports = new();
        public VerifiedVectors.Result Scorer(HashEmbedder emb, string models) =>
            SlotModelBinding.Scorer(Site.Layout, Gen, Ix, emb, models, "t", VerifiedVectors.QueryEmbedding.Default);
        public void Dispose() { Ix.Release(); Site.Dispose(); TestDirs.Delete(RelDir); }
    }

    /// Two releases of the SAME model.onnx: M1 (the default tokenizer), M1t (another tokenizer). C16 round 3 (R3-04): a
    /// release with ONNX external data (M1x) is refused at staging, so it is no longer part of the rig.
    static Rig NewRig(string label)
    {
        var (site, g) = C16S3bModelTests.Site(label);
        var rig = new Rig { Site = site, G = g, RelDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel") };
        var key = new DevRegisterKey();
        var trust = TrustList.Parse(DevRegisterKey.TrustList((key, ["model"], false)));
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        foreach (var (id, tok, extra) in new (string, byte[]?, Dictionary<string, byte[]>?)[]
                 { (M1, null, null), (M1t, OtherTokenizer, null) })
        {
            var rel = ModelReleaseBuilder.Write(Path.Combine(rig.RelDir, id), id, [gen], key.Sign, tokenizerBytes: tok, extraModelFiles: extra);
            var rep = ModelStaging.VerifyAndStage(site.Layout, rel, trust, false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.True(rep.Ok, id + ": " + string.Join("; ", rep.Issues));
            rig.Reports[id] = rep;
        }
        rig.Gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g, includeLocallyExcluded: true);
        rig.Ix = SearchIndex.Build(rig.Gen);
        return rig;
    }

    static void NotServable(Rig rig, HashEmbedder emb, string models) =>
        Assert.StartsWith("MODEL_NOT_SERVABLE", Assert.Throws<ModelNotServableException>(() => rig.Scorer(emb, models)).Message);

    [Fact]
    public void RR04_staging_records_the_full_embedder_identity_in_the_release_evidence()
    {
        using var rig = NewRig("rr04-evidence");
        var idn = rig.Reports[M1t].Evidence["embedder_identity"]!.AsObject();
        Assert.Equal(ModelReleaseBuilder.ModelSha, (string?)idn["model_sha256"]);
        Assert.Equal(Sha(OtherTokenizer), (string?)idn["tokenizer"]!["sha256"]);
        Assert.Equal("onnx/sentencepiece.bpe.model", (string?)idn["tokenizer"]!["path"]);
        Assert.Empty(idn["onnx_external_data"]!.AsObject());
        var emb = idn["embedding"]!.AsObject();
        Assert.Equal(8, (int)emb["dim"]!);
        Assert.Equal("mean", (string?)emb["pooling"]);
        Assert.Equal("query: ", (string?)emb["query_prefix"]);
        Assert.Equal("passage: ", (string?)emb["passage_prefix"]);
        Assert.Equal(128, (int)emb["query_max_tokens"]!);
        // and it is what is installed
        var installed = JsonNode.Parse(File.ReadAllBytes(Path.Combine(rig.Site.Layout.ModelsDir, M1t, ModelStaging.EvidenceFile)))!;
        Assert.Equal(Sha(OtherTokenizer), (string?)installed["embedder_identity"]!["tokenizer"]!["sha256"]);
    }

    [Fact]
    public void RR04_an_identical_onnx_with_a_different_tokenizer_is_not_servable()
    {
        using var rig = NewRig("rr04-tokenizer");
        var defaultTok = new HashEmbedder(ModelReleaseBuilder.ModelSha);                     // loads the default tokenizer
        Assert.Equal("installed model " + M1, rig.Scorer(defaultTok, M1).Source);
        NotServable(rig, defaultTok, M1t);                                                   // same ONNX sha, other tokenizer
        var otherTok = new HashEmbedder(ModelReleaseBuilder.ModelSha) { TokenizerSha256 = Sha(OtherTokenizer) };
        Assert.Equal("installed model " + M1t, rig.Scorer(otherTok, M1t).Source);
        NotServable(rig, otherTok, M1);
        Assert.Null(VerifiedVectors.Load(rig.Site.Root, rig.Gen, rig.Ix, defaultTok, "t", VerifiedVectors.QueryEmbedding.Default, modelRelease: M1t).Scorer);
    }

    [Fact]
    public void RR04_a_wrong_or_undeclared_tokenizer_override_is_not_servable()
    {
        using var rig = NewRig("rr04-override");
        NotServable(rig, new HashEmbedder(ModelReleaseBuilder.ModelSha) { TokenizerSha256 = Sha("an overriding sentencepiece model"u8.ToArray()) }, M1);
        NotServable(rig, new HashEmbedder(ModelReleaseBuilder.ModelSha) { TokenizerSha256 = null }, M1);   // the embedder does not say: fail closed
    }

    public static TheoryData<string> ConfigurationMismatches => new() { "query_prefix", "passage_prefix", "query_max_tokens", "pooling", "dim", "undeclared" };

    [Theory]
    [MemberData(nameof(ConfigurationMismatches))]
    public void RR04_an_embedding_configuration_mismatch_is_not_servable_even_with_identical_model_files(string what)
    {
        using var rig = NewRig("rr04-cfg-" + (what.Length > 5 ? what[..5] : what));
        var sha = ModelReleaseBuilder.ModelSha;
        var emb = what switch
        {
            "query_prefix" => new HashEmbedder(sha) { QueryPrefix = "q: " },
            "passage_prefix" => new HashEmbedder(sha) { PassagePrefix = "p: " },
            "query_max_tokens" => new HashEmbedder(sha) { QueryMaxTokens = 64 },
            "pooling" => new HashEmbedder(sha, pooling: "cls"),
            "dim" => new HashEmbedder(sha, dim: 16),
            _ => new HashEmbedder(sha) { QueryPrefix = null, PassagePrefix = null, QueryMaxTokens = null },
        };
        NotServable(rig, emb, M1);
        Assert.Equal("installed model " + M1, rig.Scorer(new HashEmbedder(sha), M1).Source);   // the matching process serves it
    }

    [Fact]
    public void RR04_onnx_external_data_is_part_of_the_identity()
    {
        using var rig = NewRig("rr04-extdata");
        NotServable(rig, new HashEmbedder(ModelReleaseBuilder.ModelSha) { OnnxExternalDataSha256 = new Dictionary<string, string> { ["model.onnx_data"] = Sha(ExternalData) } }, M1);
        NotServable(rig, new HashEmbedder(ModelReleaseBuilder.ModelSha) { OnnxExternalDataSha256 = null }, M1);   // undeclared
    }

    [Fact]
    public void R3_04_a_model_release_with_onnx_external_data_is_refused_at_staging()
    {
        // C16 round 3 (R3-04, pre-semantic blocker): external-data graphs are refused until their tensor references are
        // parsed, constrained and the exact bytes loaded are bound. Nothing is installed.
        var (site, g) = C16S3bModelTests.Site("r3-04-ext");
        using var _ = site;
        var key = new DevRegisterKey();
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        var relDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            var rel = ModelReleaseBuilder.Write(relDir, M1x, [gen], key.Sign, extraModelFiles: new Dictionary<string, byte[]> { ["onnx/model.onnx_data"] = ExternalData });
            var trust = TrustList.Parse(DevRegisterKey.TrustList((key, ["model"], false)));
            var rep = ModelStaging.VerifyAndStage(site.Layout, rel, trust, false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.False(rep.Ok);
            Assert.StartsWith("MODEL_EXTERNAL_DATA_UNSUPPORTED", rep.Issues[0]);
            Assert.False(Directory.Exists(Path.Combine(site.Layout.ModelsDir, M1x)));
            // and a loaded model that reports external data is refused even for a release without any
            var plain = ModelReleaseBuilder.Write(Path.Combine(relDir, "plain"), M1, [gen], key.Sign);
            var rep2 = ModelStaging.VerifyAndStage(site.Layout, plain, trust, false, Today,
                _ => new HashEmbedder(ModelReleaseBuilder.ModelSha) { OnnxExternalDataSha256 = new Dictionary<string, string> { ["model.onnx_data"] = Sha(ExternalData) } }, S3b.Contracts());
            Assert.False(rep2.Ok);
            Assert.StartsWith("MODEL_SELFTEST", rep2.Issues[0]);
        }
        finally { TestDirs.Delete(relDir); }
    }

    [Fact]
    public void R3_04_an_installed_identity_that_records_external_data_is_never_servable()
    {
        // A release staged before round 3 may record ONNX external data in its identity: serving refuses it even for a
        // process embedder that reports exactly that external data.
        using var rig = NewRig("r3-04-serve");
        var evPath = Path.Combine(rig.Site.Layout.ModelsDir, M1, ModelStaging.EvidenceFile);
        var ev = JsonNode.Parse(File.ReadAllBytes(evPath))!.AsObject();
        ev["embedder_identity"]!["onnx_external_data"] = new JsonObject { ["model.onnx_data"] = Sha(ExternalData) };
        File.WriteAllText(evPath, ev.ToJsonString());
        var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha) { OnnxExternalDataSha256 = new Dictionary<string, string> { ["model.onnx_data"] = Sha(ExternalData) } };
        var ex = Assert.Throws<ModelNotServableException>(() => rig.Scorer(emb, M1));
        Assert.Contains("external data", ex.Message);
        Assert.Contains("refused", ex.Message);
    }

    [Fact]
    public void RR04_staging_refuses_a_loaded_model_whose_tokenizer_is_not_the_releases()
    {
        var (site, g) = C16S3bModelTests.Site("rr04-selftest");
        using var _ = site;
        var key = new DevRegisterKey();
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        var relDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            var rel = ModelReleaseBuilder.Write(relDir, "M-rr04-self", [gen], key.Sign);
            var rep = ModelStaging.VerifyAndStage(site.Layout, rel, TrustList.Parse(DevRegisterKey.TrustList((key, ["model"], false))), false, Today,
                _ => new HashEmbedder(ModelReleaseBuilder.ModelSha) { TokenizerSha256 = Sha(OtherTokenizer) }, S3b.Contracts());
            Assert.False(rep.Ok);
            Assert.StartsWith("MODEL_SELFTEST", rep.Issues[0]);
            Assert.False(Directory.Exists(Path.Combine(site.Layout.ModelsDir, "M-rr04-self")));
        }
        finally { TestDirs.Delete(relDir); }
    }
}
