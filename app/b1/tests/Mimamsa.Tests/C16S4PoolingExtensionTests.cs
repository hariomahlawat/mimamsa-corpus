// C16 Stage 4: the additive pooling extension, PREPARED FOR INDEPENDENT REVIEW ONLY
// (docs/architecture/c16/proposals/C21_POOLING_EXTENSION.md). It sits behind the off-by-default switch
// Mimamsa:Contract:Proposals:PoolingExtension and is enabled nowhere by default.
//   OFF (default): the 2.1 behaviour byte for byte - the params of a mean pack serialise to the same bytes as the 2.1
//                  golden fixture, evidence is identical, and a `cls` pack is refused at every boundary (params parse,
//                  pack verification, model staging, serving).
//   ON:            a CLS-pooled test pack verifies with a CLS-pooling model and serves; the query pooling must equal the
//                  pack's (QUERY_EMBEDDING_PARAMS_MISMATCH otherwise); a re-embedding model that pools differently fails
//                  the spot check; `last_token` and unknown values are still refused (no implemented site embedder).
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

public class C16S4PoolingExtensionTests
{
    static GenerationStore G => Syn.Gen;
    static string Sha(byte[] b) => Convert.ToHexStringLower(SHA256.HashData(b));

    static byte[] WithPooling(byte[] prm, string? pooling)
    {
        var o = JsonNode.Parse(prm)!.AsObject();
        if (pooling is null) o.Remove("pooling"); else o["pooling"] = pooling;
        return Encoding.UTF8.GetBytes(o.ToJsonString());
    }

    static ComponentEvidence Verify(S3b.Pack p, byte[] prm, IPassageEmbedder emb, bool ext) =>
        VectorPackVerifier.Verify(G, p.Path, prm, S3b.ModelA, p.ResultDigest, p.SourceDigest, "R-s4-pool", emb, B04Sampling.Override(VectorPackVerifier.Spot, 50, 1e-6), poolingExtension: ext);

    static JsonObject Comparable(ComponentEvidence ev)
    {
        var j = ev.ToJson(VectorPackVerifier.Required);
        j.Remove("timings_ms");
        return j;
    }

    // ------------------------------------------------------------------------------------------------- switch OFF

    [Fact]
    public void OffTheParamsOfAMeanPackSerialiseToTheGolden21Bytes()
    {
        var golden = JsonNode.Parse(File.ReadAllBytes(TestDirs.RepoFile("app", "contract", "fixtures", "c16", "v2_1", "component_verification", "golden.json")))!["params"]!.AsObject();
        var bytes = Encoding.UTF8.GetBytes(golden.ToJsonString());
        var p = VectorPackParams.Parse(bytes);
        Assert.Equal("mean", p.PoolingMode);
        Assert.Equal(golden.ToJsonString(), p.ToJson().ToJsonString());
        Assert.Equal(p, VectorPackParams.Parse(bytes, poolingExtension: false));
        // the constructor default (what central builders and S3b.BuildPack write) is still exactly the 2.1 shape
        Assert.Equal("""{"dim":8,"format":"mimamsa-vector-pack-params/2.1","max_tokens":256,"model_sha256":"m","normalised":true,"passage_prefix":"passage: ","pooling":"mean","query_prefix":"query: "}""",
                     new VectorPackParams("m", 8, 256, "passage: ", "query: ").ToJson().ToJsonString());
        Assert.Equal(VectorPackParams.Pooling, VerifiedVectors.QueryEmbedding.Default.Pooling);
    }

    [Theory]
    [InlineData("cls")]
    [InlineData("last_token")]
    [InlineData("max")]
    [InlineData("MEAN")]
    [InlineData(null)]
    public void OffEveryPoolingOtherThanMeanIsRefusedByParse(string? pooling)
    {
        var mean = new VectorPackParams(S3b.ModelA, 8, 256, "passage: ", "query: ").ToJson();
        var bytes = WithPooling(Encoding.UTF8.GetBytes(mean.ToJsonString()), pooling);
        Assert.Throws<FormatException>(() => VectorPackParams.Parse(bytes));
        Assert.Throws<FormatException>(() => VectorPackParams.Parse(bytes, poolingExtension: false));
        Assert.False(VectorPackParams.PoolingAllowed(pooling, false));
    }

    [Fact]
    public void OffAClsPackFailsVerificationAndAMeanPackGivesIdenticalEvidence()
    {
        var dir = S3b.NewDir("pool");
        try
        {
            var pack = S3b.BuildPack(G, new HashEmbedder(S3b.ModelA), dir);
            var off = Verify(pack, pack.Params, new HashEmbedder(S3b.ModelA), ext: false);
            Assert.True(off.Verified(VectorPackVerifier.Required), string.Join("; ", off.Issues));
            // the switch changes nothing for a mean pack: identical evidence (timings aside)
            var on = Verify(pack, pack.Params, new HashEmbedder(S3b.ModelA), ext: true);
            Assert.Equal(Comparable(off).ToJsonString(), Comparable(on).ToJsonString());
            // a validly built CLS pack is refused with the switch off (params unreadable under 2.1)
            var cls = S3b.BuildPack(G, new HashEmbedder(S3b.ModelA, pooling: "cls"), Path.Combine(dir, "c"));
            var refused = Verify(cls, WithPooling(cls.Params, "cls"), new HashEmbedder(S3b.ModelA, pooling: "cls"), ext: false);
            Assert.Equal("FAIL", refused.Checks["VECTOR_KEYS_RECOMPUTED"]);
            Assert.False(refused.Verified(VectorPackVerifier.Required));
        }
        finally { S3b.Delete(dir); }
    }

    // ------------------------------------------------------------------------------------------------- switch ON

    [Theory]
    [InlineData("last_token")]
    [InlineData("max")]
    [InlineData("CLS")]
    [InlineData("")]
    [InlineData(null)]
    public void OnUnknownOrUnimplementedPoolingsAreStillRefused(string? pooling)
    {
        var bytes = WithPooling(Encoding.UTF8.GetBytes(new VectorPackParams(S3b.ModelA, 8, 256, "passage: ", "query: ").ToJson().ToJsonString()), pooling);
        Assert.Throws<FormatException>(() => VectorPackParams.Parse(bytes, poolingExtension: true));
        Assert.False(VectorPackParams.PoolingAllowed(pooling, true));
    }

    [Fact]
    public void OnAClsPackVerifiesWithAClsModelAndFailsWithAMeanModel()
    {
        var dir = S3b.NewDir("pool");
        try
        {
            var cls = S3b.BuildPack(G, new HashEmbedder(S3b.ModelA, pooling: "cls"), dir);
            var prm = WithPooling(cls.Params, "cls");
            Assert.Equal("cls", VectorPackParams.Parse(prm, poolingExtension: true).PoolingMode);
            Assert.Equal(Encoding.UTF8.GetString(prm), VectorPackParams.Parse(prm, poolingExtension: true).ToJson().ToJsonString());
            var ok = Verify(cls, prm, new HashEmbedder(S3b.ModelA, pooling: "cls"), ext: true);
            Assert.True(ok.Verified(VectorPackVerifier.Required), string.Join("; ", ok.Issues));
            var meanModel = Verify(cls, prm, new HashEmbedder(S3b.ModelA), ext: true);
            Assert.Equal("FAIL", meanModel.Checks[VectorPackVerifier.Spot]);
            Assert.Contains(meanModel.Issues, i => i.Contains("pooling mismatch", StringComparison.Ordinal));
        }
        finally { S3b.Delete(dir); }
    }

    /// Fixture site with the SYN generation as G (full), L1 lexical-only active, no model.
    static (FixtureSite Site, string G) Site(string label)
    {
        var g = Syn.Gen.GenerationId;
        var site = new FixtureSite(label, ["L1", g], "L1", null, new Dictionary<string, (bool, string[])>(), lexicalOnly: ["L1"]);
        foreach (var f in Directory.GetFiles(Syn.Site, "*", SearchOption.AllDirectories).Where(f => !Path.GetFileName(f).Equals("ACTIVE", StringComparison.Ordinal)))
        {
            var rel = Path.GetRelativePath(Syn.Site, f);
            if (rel.StartsWith("generations", StringComparison.Ordinal) && !rel.StartsWith(Path.Combine("generations", g), StringComparison.Ordinal)) continue;
            var dst = Path.Combine(site.Root, rel);
            if (File.Exists(dst)) continue;
            Directory.CreateDirectory(Path.GetDirectoryName(dst)!); File.Copy(f, dst);
        }
        return (site, g);
    }

    static Func<string, IPassageEmbedder> ClsLoader =>
        dir => new HashEmbedder(Sha(File.ReadAllBytes(Path.Combine(dir, "onnx", "model.onnx"))), 8, 0, "cls");

    static string ClsRelease(string dir, string id, GenerationStore gen, DevRegisterKey key)
    {
        var msha = ModelReleaseBuilder.ModelSha;
        var rel = $"accelerators/vectors/g0/{msha}.params.json";
        return ModelReleaseBuilder.Write(dir, id, [gen], key.Sign, packEmbedder: new HashEmbedder(msha, 8, 0, "cls"), beforeSigning: d =>
        {
            var pp = Path.Combine(d, rel.Replace('/', Path.DirectorySeparatorChar));
            var b = WithPooling(File.ReadAllBytes(pp), "cls");
            File.WriteAllBytes(pp, b);
            var km = Path.Combine(d, "KNOWLEDGE_RELEASE.json");
            var m = JsonNode.Parse(File.ReadAllText(km))!.AsObject();
            foreach (var c in m["components"]!.AsArray()) foreach (var f in c!["files"]!.AsArray()) if ((string?)f!["path"] == rel) f["sha256"] = Sha(b);
            File.WriteAllText(km, m.ToJsonString());
        });
    }

    [Fact]
    public void OnAClsModelReleaseStagesAndServesOnlyWithMatchingQueryPooling_OffItIsRefused()
    {
        var (site, g) = Site("s4pool");
        using var _ = site;
        var key = new DevRegisterKey();
        var trust = TrustList.Parse(DevRegisterKey.TrustList((key, ["model"], false)));
        var today = DateOnly.FromDateTime(DateTime.UtcNow);
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g, includeLocallyExcluded: true);
        var baseDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            // OFF (default): the whole release is refused (S4-08), nothing staged
            var off = ModelStaging.VerifyAndStage(site.Layout, ClsRelease(Path.Combine(baseDir, "off"), "M-s4-cls-off", gen, key), trust, false, today, ClsLoader, S3b.Contracts());
            Assert.False(off.Ok);
            Assert.StartsWith(ModelStaging.PackModelMismatch + ": [embedding]", off.Issues[0]);
            Assert.Null(new GenerationCatalog(site.Layout).Model("M-s4-cls-off"));

            // ON: a CLS release with a CLS model stages; with a mean-pooling model the spot re-embed refuses it
            var meanModel = ModelStaging.VerifyAndStage(site.Layout, ClsRelease(Path.Combine(baseDir, "mm"), "M-s4-cls-mm", gen, key), trust, false, today,
                                                        ModelReleaseBuilder.TestLoader(), S3b.Contracts(), poolingExtension: true);
            Assert.False(meanModel.Ok);
            Assert.StartsWith("MODEL_VECTOR_PACK", meanModel.Issues[0]);
            var on = ModelStaging.VerifyAndStage(site.Layout, ClsRelease(Path.Combine(baseDir, "on"), "M-s4-cls", gen, key), trust, false, today, ClsLoader, S3b.Contracts(), poolingExtension: true);
            Assert.True(on.Ok, string.Join("; ", on.Issues));
            Assert.Equal([g], on.VectorsFor);

            // serving: query pooling must match the pack's
            var ix = SearchIndex.Build(gen);
            var cls = VerifiedVectors.QueryEmbedding.Default with { Pooling = "cls" };
            var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, 0, "cls");
            var served = VerifiedVectors.Load(site.Root, gen, ix, emb, "s4", cls, poolingExtension: true);
            Assert.NotNull(served.Scorer);
            Assert.Equal(0, emb.Calls);                                   // no passage is embedded on site
            var meanQuery = VerifiedVectors.Load(site.Root, gen, ix, new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, 0, "cls"), "s4", VerifiedVectors.QueryEmbedding.Default, poolingExtension: true);
            Assert.Null(meanQuery.Scorer);
            Assert.Contains(VerifiedVectors.QueryParamsMismatch + " (pooling)", meanQuery.Reason);
            // switch OFF at serving: the staged CLS pack is not readable as 2.1 - lexical-only, never a silent mismatch
            var offServe = VerifiedVectors.Load(site.Root, gen, ix, new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, 0, "cls"), "s4", cls);
            Assert.Null(offServe.Scorer);
            Assert.Contains("params unreadable", offServe.Reason);
        }
        finally { TestDirs.Delete(baseDir); }
    }

    // ------------------------------------------------------------------------------------------------- nowhere enabled

    [Fact]
    public void TheSwitchIsEnabledNowhereInTheRepository()
    {
        Assert.Equal("Mimamsa:Contract:Proposals:PoolingExtension", VectorPackParams.PoolingExtensionSwitch);
        var root = TestDirs.RepoFile();
        // where a deployment or a run could set it: app settings, workflows, installer and ops scripts, build/bench drivers
        var places = new (string Dir, string[] Ext)[]
        {
            (Path.Combine("app", "b1", "src"), [".json"]), (".github", [".yml", ".yaml"]), (Path.Combine("app", "installer"), [".ps1", ".psm1", ".sh", ".json"]),
            (Path.Combine("app", "b1", "build"), [".py", ".json"]), (Path.Combine("app", "b1", "bench"), [".py", ".ps1", ".json"]),
            (Path.Combine("app", "b1", "tests"), [".py", ".json", ".runsettings"]), ("config", [".json"]),
        };
        // key-value forms only: "PoolingExtension": true | PoolingExtension=true | ...__PoolingExtension: "true" | ...PoolingExtension=1
        var set = new System.Text.RegularExpressions.Regex(@"Proposals(:|__)PoolingExtension[""']?\s*[:=]\s*[""']?(true|1)\b|""PoolingExtension""\s*:\s*(true|""true"")",
                                                           System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        var hits = new List<string>();
        foreach (var (dir, exts) in places)
        {
            var d = Path.Combine(root, dir);
            if (!Directory.Exists(d)) continue;
            foreach (var f in Directory.EnumerateFiles(d, "*", SearchOption.AllDirectories))
            {
                var parts = Path.GetRelativePath(root, f).Split(Path.DirectorySeparatorChar);
                if (!exts.Contains(Path.GetExtension(f)) || parts.Any(p => p is "bin" or "obj" or "TestResults" or "node_modules")) continue;
                if (set.IsMatch(File.ReadAllText(f))) hits.Add(Path.GetRelativePath(root, f));
            }
        }
        Assert.True(hits.Count == 0, "the pooling-extension proposal switch is set in: " + string.Join(", ", hits));
        // the matcher itself recognises the forms it guards against
        Assert.Matches(set, """{"Mimamsa": {"Contract": {"Proposals": {"PoolingExtension": true}}}}""");
        Assert.Matches(set, "Mimamsa__Contract__Proposals__PoolingExtension=true");
        Assert.Matches(set, "Mimamsa:Contract:Proposals:PoolingExtension: \"true\"");
        Assert.DoesNotMatch(set, "Mimamsa:Contract:Proposals:PoolingExtension=false");
    }
}
