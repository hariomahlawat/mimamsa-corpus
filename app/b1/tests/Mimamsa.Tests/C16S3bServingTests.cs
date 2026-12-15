// C16 S3-B, owner safeguard SG: missing semantic vectors never trigger silent embedding at the deployment site.
// With activation enabled the web service gets passage vectors only through VerifiedVectors.Load ->
// DenseIndex.FromVerifiedPack (Program start-up and the S3-D GenerationHost LoadSlot). These tests count the serving
// embedder's calls: loading embeds nothing; only the user's query is embedded, and only when the pin allows semantic search.
using System.Security.Cryptography;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

public class C16S3bServingTests
{
    static readonly VerifiedVectors.QueryEmbedding QE = VerifiedVectors.QueryEmbedding.Default;

    sealed record Ctx(FixtureSite Site, string Gen, GenerationStore G, SearchIndex Ix, string ModelId, string Release) : IDisposable
    {
        public string PackPath => Path.Combine(Site.Layout.ModelsDir, ModelId, "vectors", Gen + ".mimvec");
        public void Dispose() { TestDirs.Delete(Release); Site.Dispose(); }
    }

    /// An activation fixture site with a real generation and an installed, verified (test) model with verified vectors.
    static Ctx Staged(string label)
    {
        var gid = Syn.Gen.GenerationId;
        var site = new FixtureSite(label, ["L1", gid], "L1", null, new Dictionary<string, (bool, string[])>(), lexicalOnly: ["L1"]);
        foreach (var f in Directory.GetFiles(Syn.Site, "*", SearchOption.AllDirectories).Where(f => Path.GetFileName(f) != "ACTIVE"))
        {
            var rel = Path.GetRelativePath(Syn.Site, f);
            if (rel.StartsWith("generations", StringComparison.Ordinal) && !rel.StartsWith(Path.Combine("generations", gid), StringComparison.Ordinal)) continue;
            var dst = Path.Combine(site.Root, rel);
            if (File.Exists(dst)) continue;
            Directory.CreateDirectory(Path.GetDirectoryName(dst)!); File.Copy(f, dst);
        }
        var g = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, gid);
        var key = new DevRegisterKey();
        var rel2 = ModelReleaseBuilder.Write(Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel"), "M-s3b-serve", [g], key.Sign);
        var rep = ModelStaging.VerifyAndStage(site.Layout, rel2, TrustList.Parse(DevRegisterKey.TrustList((key, ["model"], false))), false,
                                              DateOnly.FromDateTime(DateTime.UtcNow), ModelReleaseBuilder.TestLoader(), S3b.Contracts());
        Assert.True(rep.Ok, string.Join("; ", rep.Issues));
        return new Ctx(site, gid, g, SearchIndex.Build(g), rep.ModelId!, rel2);
    }

    [Fact]
    public void AVerifiedPackLoadsWithZeroPassageEmbedsAndOnlyTheQueryIsEmbedded()
    {
        using var c = Staged("serve-ok");
        var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha);
        var r = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test", QE);
        Assert.NotNull(r.Scorer);
        Assert.Equal(0, emb.Calls);                       // loading embedded no passage
        Assert.Equal(0, r.Scorer!.Embedded);
        Assert.Equal(c.Ix.Passages.Count, r.Scorer.Count);
        Assert.NotEmpty(r.Scorer.TopK("written notice of the hearing", 5));
        Assert.Equal(1, emb.Calls);                       // exactly the user's query
        // per-pin gate: with semantic search not allowed, not even the query is embedded
        var svc = new SearchService(c.Ix, _ => false) { Semantic = r.Scorer, SemanticAllowed = () => false };
        svc.Search("written notice of the hearing", new SearchFilters());
        Assert.Equal(1, emb.Calls);
        svc.SemanticAllowed = () => true;
        svc.Search("written notice of the hearing", new SearchFilters());
        Assert.Equal(2, emb.Calls);
    }

    [Fact]
    public void AMissingPackGivesLexicalOnlyWithZeroEmbeds()
    {
        using var c = Staged("serve-missing");
        File.Delete(c.PackPath);
        var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha);
        var r = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test", QE);
        Assert.Null(r.Scorer);
        Assert.Contains("pack missing", r.Reason);
        Assert.Equal(0, emb.Calls);
    }

    [Fact]
    public void ATamperedOrMismatchedPackIsRefusedAndServedLexicalOnly()
    {
        using var c = Staged("serve-bad");
        // mismatched model
        var other = new HashEmbedder(S3b.ModelB);
        Assert.Null(VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, other, "test", QE).Scorer);
        Assert.Equal(0, other.Calls);
        var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha);
        // a byte flipped after staging: trailer fails
        var orig = File.ReadAllBytes(c.PackPath);
        var b = (byte[])orig.Clone(); b[100] ^= 1; File.WriteAllBytes(c.PackPath, b);
        var r1 = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test", QE);
        Assert.Null(r1.Scorer); Assert.Contains("trailer", r1.Reason);
        // a well-formed pack with other vectors (valid trailer, same keys): differs from the verified digest
        var file = VectorPackFile.Open(Path.Combine(c.Release, "accelerators", "vectors", "g0", ModelReleaseBuilder.ModelSha + ".mimvec"), out _)!;
        var noisy = new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, noise: 1.0);
        VectorPackFile.Write(c.PackPath, 8, file.Keys.Select(k => (k, noisy.EmbedOne(k.ToString(), 256))));
        var r2 = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test", QE);
        Assert.Null(r2.Scorer); Assert.Contains("verified digest", r2.Reason);
        Assert.Equal(0, emb.Calls);
        File.WriteAllBytes(c.PackPath, orig);
        Assert.NotNull(VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test", QE).Scorer);   // restored: verified again
    }

    // C16 S3 acceptance fail-closed fix: query embedding parameters that differ from the pack's recorded params
    // (S3-E Pooling, query and passage prefixes, PassageContext) refuse hybrid for that generation: lexical-only, 0 embeds.
    public static TheoryData<string, string, string, string, string> QueryParamMismatches => new()
    {
        { "cls", "query: ", "passage: ", "none", "pooling" },
        { "mean", "", "passage: ", "none", "query_prefix" },
        { "mean", "query:", "passage: ", "none", "query_prefix" },
        { "mean", "query: ", "", "none", "passage_prefix" },
        { "mean", "query: ", "passage: ", "title", "passage_context" },
        { "cls", "", "", "title", "pooling, query_prefix, passage_prefix, passage_context" },
    };

    [Theory]
    [MemberData(nameof(QueryParamMismatches))]
    public void QueryEmbeddingParamsThatDifferFromThePacksAreRefusedAndServedLexicalOnly(string pooling, string qp, string pp, string ctx, string named)
    {
        using var c = Staged("serve-qp");
        var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha);
        var r = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test", new VerifiedVectors.QueryEmbedding(pooling, qp, pp, ctx));
        Assert.Null(r.Scorer);
        Assert.Contains(VerifiedVectors.QueryParamsMismatch, r.Reason);
        Assert.Contains($"({named})", r.Reason);
        Assert.Equal(0, emb.Calls);                       // nothing embedded: neither passages nor a probe query
        // the same generation and pack with the pack's own params loads (the refusal is about the params only)
        Assert.NotNull(VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test", QE).Scorer);
    }

    [Fact]
    public void TheDefaultQueryEmbeddingEqualsThePackParametersSoDefaultsAreUnchanged()
    {
        var p = new VectorPackParams("m", 8, 256, "passage: ", "query: ");
        Assert.Empty(QE.Mismatches(p));
        Assert.Equal(new VerifiedVectors.QueryEmbedding("mean", "query: ", "passage: ", "none"), QE);
        // the web derives the parameters from the constructed embedder and the configuration, for start-up and LoadSlot
        var program = File.ReadAllText(TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Program.cs"));
        Assert.Contains("new Mimamsa.Hybrid.VerifiedVectors.QueryEmbedding(e.Pooling, e.QueryPrefix, e.PassagePrefix, conf[\"Mimamsa:Hybrid:PassageContext\"] ?? \"none\")", program);
        // one loader, used by start-up and the in-process swap: Program -> SlotModelBinding.Scorer -> VerifiedVectors.Load
        // bound to the slot's model release (C16-IR97-01)
        Assert.Equal(0, program.Split("VerifiedVectors.Load(").Length - 1);
        Assert.Equal(1, program.Split("SlotModelBinding.Scorer(").Length - 1);
        var binding = File.ReadAllText(TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "SlotModelBinding.cs"));
        Assert.Equal(1, binding.Split("VerifiedVectors.Load(").Length - 1);
        Assert.Contains("modelRelease: bind", binding);
    }

    [Fact]
    public void AConfigurationThatWouldEmbedPassagesUnderActivationIsRefusedAtStartUp()
    {
        var e = Assert.Throws<InvalidOperationException>(() => VerifiedVectors.RefuseSiteEmbedding(true, true, "E:/cache"));
        Assert.StartsWith("SITE_EMBEDDING_REFUSED", e.Message);
        VerifiedVectors.RefuseSiteEmbedding(false, true, "E:/cache");   // default mode: the C15 development path is unchanged
        VerifiedVectors.RefuseSiteEmbedding(true, true, null);          // activation: verified packs only
        VerifiedVectors.RefuseSiteEmbedding(true, false, "E:/cache");   // hybrid off: nothing is embedded
        // the web start-up calls the guard before any model is loaded (Program.cs)
        var program = File.ReadAllText(TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Program.cs"));
        Assert.Contains("VerifiedVectors.RefuseSiteEmbedding(activationConf", program);
        // only the default-mode (activation off) path builds and embeds passages; the left boundary excludes the V3 S1
        // provision call ProvisionDenseIndex.Build( (owner decision "Narrow the check"), checked in the next test
        Assert.Equal(1, System.Text.RegularExpressions.Regex.Matches(program, @"(?<![A-Za-z0-9_])DenseIndex\.Build\(").Count);
        Assert.Contains("activationConf ? InitialBoundScorer(emb)", program);                         // start-up (C16-IR97-01: bound)
        Assert.Contains("try { return VerifiedScorer(generation, index, e, initialModels); }", program);
        Assert.Contains("embedder is null ? null : VerifiedScorer(g, ix, embedder, models)", program);   // S3-D LoadSlot (in-process swap)
    }

    [Fact]
    public void AProvisionHybridThatWouldEmbedProvisionsUnderActivationIsRefusedAtStartUp()
    {
        // V3 S1 x C16 S3-B (owner decision "Narrow the check"): the H1 provision hybrid embeds provision text on site,
        // so with activation on it is refused; activation off or provision hybrid off is unchanged.
        var e = Assert.Throws<InvalidOperationException>(() => VerifiedVectors.RefuseProvisionSiteEmbedding(true, true));
        Assert.StartsWith("SITE_EMBEDDING_REFUSED", e.Message);
        VerifiedVectors.RefuseProvisionSiteEmbedding(false, true);   // activation off: the V3 S1 experiment is unchanged
        VerifiedVectors.RefuseProvisionSiteEmbedding(true, false);   // provision hybrid off: nothing is embedded
        VerifiedVectors.RefuseProvisionSiteEmbedding(false, false);
        // the web start-up calls the guard, and the provision embedding has exactly one call site (Program.cs)
        var program = File.ReadAllText(TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Program.cs"));
        Assert.Contains("VerifiedVectors.RefuseProvisionSiteEmbedding(activationConf, conf.GetValue(\"Mimamsa:Search:ProvisionHybrid:Enabled\", false))", program);
        Assert.Equal(1, program.Split("ProvisionDenseIndex.Build(").Length - 1);
        Assert.True(program.IndexOf("VerifiedVectors.RefuseProvisionSiteEmbedding(", StringComparison.Ordinal) < program.IndexOf("ProvisionDenseIndex.Build(", StringComparison.Ordinal));
    }
}
