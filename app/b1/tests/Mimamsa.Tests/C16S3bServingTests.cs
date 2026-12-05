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
        var r = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test");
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
        var r = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test");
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
        Assert.Null(VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, other, "test").Scorer);
        Assert.Equal(0, other.Calls);
        var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha);
        // a byte flipped after staging: trailer fails
        var orig = File.ReadAllBytes(c.PackPath);
        var b = (byte[])orig.Clone(); b[100] ^= 1; File.WriteAllBytes(c.PackPath, b);
        var r1 = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test");
        Assert.Null(r1.Scorer); Assert.Contains("trailer", r1.Reason);
        // a well-formed pack with other vectors (valid trailer, same keys): differs from the verified digest
        var file = VectorPackFile.Open(Path.Combine(c.Release, "accelerators", "vectors", "g0", ModelReleaseBuilder.ModelSha + ".mimvec"), out _)!;
        var noisy = new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, noise: 1.0);
        VectorPackFile.Write(c.PackPath, 8, file.Keys.Select(k => (k, noisy.EmbedOne(k.ToString(), 256))));
        var r2 = VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test");
        Assert.Null(r2.Scorer); Assert.Contains("verified digest", r2.Reason);
        Assert.Equal(0, emb.Calls);
        File.WriteAllBytes(c.PackPath, orig);
        Assert.NotNull(VerifiedVectors.Load(c.Site.Root, c.G, c.Ix, emb, "test").Scorer);   // restored: verified again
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
        Assert.Equal(1, program.Split("DenseIndex.Build(").Length - 1);      // only the default-mode (activation off) path builds and embeds
        Assert.Contains("activationConf ? VerifiedScorer(generation, index, emb)", program);
        Assert.Contains("embedder is null ? null : VerifiedScorer(g, ix, embedder)", program);   // S3-D LoadSlot (in-process swap)
    }
}
