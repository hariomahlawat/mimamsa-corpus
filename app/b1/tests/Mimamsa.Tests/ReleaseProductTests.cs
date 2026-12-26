// Contract 2.2 at serving time: each release is served with its own register, research profile, tables and vectors, and never with a
// previous release's or this site's. Synthetic releases with real staging markers.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public sealed class ReleaseProductTests : IDisposable
{
    readonly string _site = S3b.NewDir("release-product");
    public void Dispose() => S3b.Delete(_site);
    static readonly Dictionary<string, string> Site = new()
    {
        [ResearchAgentHost.EnabledKey] = "true", [ResearchAgentHost.ImprovedKey] = "true", ["Mimamsa:Activation:Enabled"] = "true",
    };
    ReleaseProduct Load(string gen, params (string K, string V)[] more) =>
        ReleaseProduct.Load(_site, gen, k => more.Where(x => x.K == k).Select(x => x.V).FirstOrDefault() ?? Site.GetValueOrDefault(k));
    string File_(string gen, string rel) => Path.Combine(_site, "generations", gen, rel.Replace('/', Path.DirectorySeparatorChar));

    /// A staged release whose remedy table names `section`; `meaning`: the state staging recorded for its vectors, null when it ships none.
    string Release(string gen, string section, int clauseCap = 10, string? meaning = null, bool register = true, bool profile = true)
    {
        JsonObject Put(string rel, string text)
        {
            var p = File_(gen, rel); Directory.CreateDirectory(Path.GetDirectoryName(p)!); File.WriteAllText(p, text);
            return new JsonObject { ["path"] = rel, ["sha256"] = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(text))) };
        }
        var comps = new JsonArray();
        void Comp(string kind, string authority, params JsonObject[] files) => comps.Add(new JsonObject { ["kind"] = kind, ["authority"] = authority, ["files"] = new JsonArray(files) });
        if (register) Comp(ProductComponents.Register, "AUTHORITATIVE", Put(ProductComponents.RegisterPath,
            $$"""{"format":"mimamsa-quotation-policy/1","owner_decision":"synthetic {{gen}}","document_authorisations":[],"page_restrictions":[]}"""));
        if (profile)
        {
            var table = Put("research-profile/remedies.json", $$$"""{"remedies":[{"doc":"act-x","number":"{{{section}}}","object":"x","quote":"q"}],"triggers":{"x":[{"doc":"act-x","number":"{{{section}}}"} ] } }""");
            var needs = meaning is null ? """["Mimamsa:Quotation:PolicyFile"]"""
                : """["Mimamsa:Quotation:PolicyFile","Mimamsa:Research:Agent:Meaning:ModelDir","Mimamsa:Research:Agent:Meaning:VectorsFile","Mimamsa:Research:Agent:Meaning:VectorsSha256"]""";
            Comp(ProductComponents.Profile, "AUTHORITATIVE", table, Put(ProductComponents.ProfilePath,
                $$$"""{"format":"{{{ProductComponents.ProfileFormat}}}","id":"syn","requires":{"{{{ResearchAgentHost.ImprovedKey}}}":"true"},"requires_set":{{{needs}}},"settings":{"ClauseCap":{{{clauseCap}}}},"tables":{"RemedyTable":{"file":"remedies.json","sha256":"{{{table["sha256"]}}}"} } }"""));
        }
        if (meaning is not null) Comp(ActivationOutcome.Meaning, "ACCELERATOR", Put(ProductComponents.MeaningPath, "vectors of " + gen), Put(ProductComponents.MeaningParamsPath,
            $$"""{"format":"{{MeaningPackParams.Format}}","model_sha256":"m","tokenizer_sha256":"t","dim":4,"max_tokens":256,"pooling":"cls","passage_prefix":"","query_prefix":"","normalised":true}"""));
        Put("KNOWLEDGE_RELEASE.json", new JsonObject { ["components"] = comps }.ToJsonString());
        Put("generation.json", $$"""{"release_id":"{{gen}}","release_sequence":1,"sums_sha256":"s"}""");
        var states = new Dictionary<string, string>(); if (meaning is not null) states["state:" + ActivationOutcome.Meaning] = meaning;
        var layout = new SiteLayout(_site);
        StagingMarker.Write(File_(gen, GenerationCatalog.Marker), StagingMarker.Build(layout, gen, new StagingEvidence(true, false, 1, states, new Dictionary<string, string>(), "a", "b", [])));
        return gen;
    }

    [Fact]
    public void EachReleaseIsServedWithItsOwnFilesAndASwapBackRestoresTheEarlierOnes()
    {
        string g1 = Release("R-1", "11", clauseCap: 7), g2 = Release("R-2", "22", meaning: "VERIFIED");
        var (p1, p2) = (Load(g1), Load(g2));
        Assert.NotEqual(p1.Digests["quotation_register"], p2.Digests["quotation_register"]);
        Assert.Equal(p1.Digests["quotation_register"], p1.Register!.Sha256);
        Assert.Equal((7, 10), (p1.Research!.ClauseCap, p2.Research!.ClauseCap));
        // the table of the release being served, whichever was served before
        foreach (var (p, section) in new[] { (p1, "11"), (p2, "22"), (Load(g1), "11") })
        {
            Assert.Contains($"\"number\":\"{section}\"", File.ReadAllText(p.Research!.RemedyTable));
            Assert.Same(Api.RemedyOf(p.Research), Api.RemedyOf(p.Research));
        }
        Assert.NotSame(Api.RemedyOf(p1.Research), Api.RemedyOf(p2.Research));
        Assert.False(p1.ShipsMeaning); Assert.Null(p1.Meaning);
        Assert.Equal(File_(g2, ProductComponents.MeaningPath), p2.Meaning!.File);
        Assert.Equal(p2.Digests["provision_meaning"], p2.Meaning.Sha256);
    }

    sealed class NamedModel : Mimamsa.Core.Research.Agent.ILocalModel
    {
        public string ModelId => "syn";
        public string Generate(string system, string user, int maxNewTokens, CancellationToken ct = default) => "";
    }

    [Fact]
    public void AReleaseWithAResearchProfileIsNeverServedWithALanguageModel()
    {
        int loads = 0;
        ResearchAgentHost Host(params (string K, string V)[] more) => new(k => k == ResearchAgentHost.ModelPathKey ? "model" : more.Where(x => x.K == k).Select(x => x.V).FirstOrDefault(),
                                                                         _ => { loads++; return new NamedModel(); });
        using var host = Host();
        Assert.Null(host.ModelFor(Load(Release("R-1", "11"))));
        Assert.Equal(0, loads);                                                       // not even loaded: it takes gigabytes
        Assert.NotNull(host.ModelFor(Load(Release("R-2", "11", profile: false))));     // a release without a profile: R1 as it was
        Assert.NotNull(host.ModelFor(ReleaseProduct.None));
        using var file = new TempProfile();
        using var named = Host((ResearchProfile.FileKey, file.Path), (ResearchProfile.ShaKey, file.Sha));   // the same profile started by name
        Assert.Null(named.ModelFor(ReleaseProduct.None));
    }
    sealed class TempProfile : IDisposable
    {
        public string Path { get; } = System.IO.Path.GetTempFileName();
        public string Sha { get; }
        public TempProfile()
        {
            File.WriteAllText(Path, $$$"""{"format":"{{{ProductComponents.ProfileFormat}}}","id":"syn","requires":{},"requires_set":[],"settings":{"ClauseCap":10},"tables":{}}""");
            Sha = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(Path)));
        }
        public void Dispose() => File.Delete(Path);
    }

    [Fact]
    public void AReleaseWithoutTheseFilesBringsNone()
    {
        Assert.Same(ReleaseProduct.None, Load(Release("R-3", "1", register: false, profile: false)));
        Directory.CreateDirectory(Path.Combine(_site, "generations", "R-4"));
        Assert.Same(ReleaseProduct.None, Load("R-4"));   // an older release: no knowledge manifest
    }

    [Theory]
    [InlineData(ProductComponents.RegisterPath)]
    [InlineData(ProductComponents.ProfilePath)]
    [InlineData("research-profile/remedies.json")]
    public void AChangedRegisterProfileOrTableIsNeverServed(string rel)
    {
        var g = Release("R-5", "1");
        var was = File.ReadAllBytes(File_(g, rel)); var changed = (byte[])was.Clone(); changed[^1] = (byte)' ';   // same size: the marker's quick check passes
        File.WriteAllBytes(File_(g, rel), changed);
        Assert.Contains("differs from the signed inventory", Assert.Throws<InvalidOperationException>(() => Load(g)).Message);
        File.WriteAllBytes(File_(g, rel), was);
        Assert.NotNull(Load(g).Register);
        File.Delete(File_(g, GenerationCatalog.Marker));
        Assert.Contains("staging marker", Assert.Throws<InvalidOperationException>(() => Load(g)).Message);
    }

    [Fact]
    public void AResearchSettingOfTheSiteBesideTheReleasesProfileIsRefused()
    {
        var g = Release("R-6", "1");
        Assert.Contains("OVERRIDE", Assert.Throws<InvalidOperationException>(() => Load(g, (AgentExperiment.Prefix + "Pool", "20"))).Message);
        Assert.Contains("OVERRIDE", Assert.Throws<InvalidOperationException>(() => Load(g, (AgentExperiment.Prefix + "ClauseCap", "9"))).Message);
        Assert.Contains("REQUIRES", Assert.Throws<InvalidOperationException>(() => Load(g, (ResearchAgentHost.ImprovedKey, "false"))).Message);
        // a profile, register or vector file of the site's own is never read in place of the release's
        var p = Load(g, (ResearchProfile.FileKey, "C:/elsewhere.json"), (ResearchProfile.ShaKey, "0"), (QuotationPolicySettings.FileKey, "C:/elsewhere.json"));
        Assert.Equal(10, p.Research!.ClauseCap);
    }

    [Fact]
    public void VectorsThatStagingDidNotVerifyAreNotUsedAndTheReleaseIsStillServed()
    {
        var p = Load(Release("R-7", "1", meaning: "FAILED"));
        Assert.True(p.ShipsMeaning); Assert.Null(p.Meaning); Assert.Contains("not verified", p.MeaningWhy);
        Assert.NotNull(p.Research); Assert.NotNull(p.Register);
        var g = Release("R-8", "1", meaning: "VERIFIED");
        var prm = File_(g, ProductComponents.MeaningParamsPath); var b = File.ReadAllBytes(prm); b[^1] = (byte)' '; File.WriteAllBytes(prm, b);
        var q = Load(g);
        Assert.Null(q.Meaning); Assert.Contains("unusable", q.MeaningWhy); Assert.NotNull(q.Research);
    }

    [Fact]
    public void UnderActivationASiteMayNameTheModelAlone()
    {
        string P(string k) => MeaningSettings.Prefix + k;
        var c = new Dictionary<string, string> { [P("ModelDir")] = "m", [P("ModelSha256")] = "a", [P("TokenizerSha256")] = "b" };
        Assert.NotNull(MeaningSettings.From(c.GetValueOrDefault, true, activationEnabled: true));
        Assert.Throws<InvalidOperationException>(() => MeaningSettings.From(c.GetValueOrDefault, true));
        c.Remove(P("TokenizerSha256"));
        Assert.Throws<InvalidOperationException>(() => MeaningSettings.From(c.GetValueOrDefault, true, activationEnabled: true));
    }
}
