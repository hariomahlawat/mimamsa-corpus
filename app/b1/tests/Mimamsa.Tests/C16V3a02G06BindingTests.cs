// V3A-02 (P1): the application must serve, index and quote only the derivative the copy's G06 receipt verified.
// GenerationStore (load, staged-generation verification before activation, KBuildAccel S6) recomputes every served
// C16 copy's G06 binding from the generation's materialised, digest-checked corpus-v2/admissions.jsonl and refuses a
// copy whose selected derived text is any other bytes. The API projection carries the binding and never offers an
// unbound derivative for quotation.
//
// Adverse case: the committed importer-built fixture site (fixtures/c16_b01, synthetic bytes) with the served C16
// copy's selected derivative substituted on disk by another, well-formed OCR-style text whose derived_text record is
// re-hashed so that every older B1 load check (file hash, page markers, passage hashes) passes.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Tests.Activation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public class C16V3a02G06BindingTests
{
    const string DocA = "sc-2020-b01-eligible-ca0101";     // eligible C16 copy, served, G06-bound
    const string DocC = "aft-2020-b01-legacy-oa0103";      // established legacy v1 copy (not C16-governed)
    const string Gen = "R16-b01-e2e-20261128-00000002";
    static string Fixture => Path.Combine(AppContext.BaseDirectory, "fixtures", "c16_b01", "site");
    static string GDir(string site) => Path.Combine(site, "generations", Gen);
    static string Sha(byte[] b) => Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
    static string Sha(string s) => Sha(Encoding.UTF8.GetBytes(s));

    static string CopySite()
    {
        var dst = TestDirs.NewSite("v3a02");
        foreach (var f in Directory.EnumerateFiles(Fixture, "*", SearchOption.AllDirectories))
        {
            var t = Path.Combine(dst, Path.GetRelativePath(Fixture, f));
            Directory.CreateDirectory(Path.GetDirectoryName(t)!);
            File.Copy(f, t);
            File.SetAttributes(t, FileAttributes.Normal);
        }
        return dst;
    }

    static List<JsonObject> ReadJsonl(string p) =>
        File.ReadAllLines(p, Encoding.UTF8).Where(l => l.Trim().Length > 0).Select(l => JsonNode.Parse(l)!.AsObject()).ToList();

    static void WriteJsonl(string p, IEnumerable<JsonObject> rows) =>
        File.WriteAllBytes(p, Encoding.UTF8.GetBytes(string.Concat(rows.Select(r => r.ToJsonString() + "\n"))));

    /// The generation's selection for DocA is replaced by another OCR-style text (same pages and lengths, character
    /// errors); its record is re-hashed (text_sha256 and every passage text_sha256) and the file written under its hash.
    /// Returns (G06-bound sha, substituted sha).
    static (string Bound, string Substituted) SubstituteSelection(string site)
    {
        var gdir = GDir(site);
        var recPath = Path.Combine(gdir, "records", "derived_text.jsonl");
        var rows = ReadJsonl(recPath);
        var a = rows.Single(r => r["doc_id"]!.GetValue<string>() == DocA);
        var bound = a["text_sha256"]!.GetValue<string>();
        var text = File.ReadAllText(Path.Combine(gdir, "derived", bound + ".txt"), new UTF8Encoding(false));
        var sub = text.Replace("section", "sect1on").Replace("the ", "tne ");
        Assert.NotEqual(text, sub);
        Assert.Equal(text.Length, sub.Length);
        var subBytes = new UTF8Encoding(false).GetBytes(sub);
        var subSha = Sha(subBytes);
        File.WriteAllBytes(Path.Combine(gdir, "derived", subSha + ".txt"), subBytes);
        var pages = GenerationStore.SplitPages(sub)!;
        foreach (var ps in a["passages"]!.AsArray())
        {
            var body = pages[ps!["page"]!.GetValue<int>()];
            ps["text_sha256"] = Sha(body[ps["char_start"]!.GetValue<int>()..ps["char_end"]!.GetValue<int>()]);
        }
        a["text_sha256"] = subSha;
        WriteJsonl(recPath, rows);
        return (bound, subSha);
    }

    static void AssertRefused(GenerationStore g, string code)
    {
        Assert.False(g.Documents.ContainsKey(DocA));
        Assert.True(g.LoadIssues.ContainsKey(code), string.Join(",", g.LoadIssues.Keys));
        Assert.DoesNotContain(g.HeldCopies.Values, h => h.DocId == DocA);
        Assert.True(g.Documents.ContainsKey(DocC));                 // the rest of the generation still serves
        Assert.Equal("NOT_C16_GOVERNED", g.Documents[DocC].TextBinding);
    }

    [Fact]
    public void BoundCopiesStillServeWithTheirBindingProjected()
    {
        var g = GenerationStore.Load(Fixture);
        var a = g.Documents[DocA];
        Assert.Equal("G06_BOUND", a.TextBinding);
        Assert.Equal(2, a.Pages.Count);
        Assert.Equal(a.QuotingPermitted, a.QuotableText);
        Assert.DoesNotContain("C16_SERVED_TEXT_NOT_G06_BOUND", g.LoadIssues.Keys);
        Assert.DoesNotContain("C16_ADMISSIONS_UNVERIFIED", g.LoadIssues.Keys);
        Assert.Equal("NOT_C16_GOVERNED", g.Documents[DocC].TextBinding);
        var proj = JsonSerializer.SerializeToNode(Api.DerivativeProjection(a))!;
        Assert.Equal("G06_BOUND", proj["text_binding"]!.GetValue<string>());
        Assert.Equal(a.DerivativeTextSha, proj["text_sha256"]!.GetValue<string>());
    }

    [Theory]
    [InlineData("memory")]
    [InlineData("disk")]
    public void ASubstitutedOcrSelectionIsRefusedAtLoad(string store)
    {
        var site = CopySite();
        try
        {
            var (_, sub) = SubstituteSelection(site);
            var opts = store == "memory" ? TextStoreOptions.Memory : new TextStoreOptions { Store = "disk", Dir = Path.Combine(site, "ts") };
            var g = GenerationStore.Load(site, text: opts);
            AssertRefused(g, "C16_SERVED_TEXT_NOT_G06_BOUND");
            Assert.DoesNotContain(g.Documents.Values, d => d.DerivativeTextSha == sub);
            // staged-generation verification (before an activation switch) loads by id: the same refusal
            AssertRefused(GenerationStore.Load(site, text: opts, generationId: Gen, includeLocallyExcluded: true), "C16_SERVED_TEXT_NOT_G06_BOUND");
        }
        finally { TestDirs.Delete(site); }
    }

    [Fact]
    public void RewritingTheMaterialisedAdmissionToMatchTheSubstitutionIsRefused()
    {
        var site = CopySite();
        try
        {
            var (bound, sub) = SubstituteSelection(site);
            // the attacker also rewrites the G06 receipt's derivative in the materialised admissions to the substitution
            var p = Path.Combine(GDir(site), "corpus-v2", "admissions.jsonl");
            File.WriteAllText(p, File.ReadAllText(p, Encoding.UTF8).Replace(bound, sub), new UTF8Encoding(false));
            AssertRefused(GenerationStore.Load(site), "C16_ADMISSIONS_UNVERIFIED");
        }
        finally { TestDirs.Delete(site); }
    }

    [Fact]
    public void AMissingMaterialisedAdmissionsFileFailsClosed()
    {
        var site = CopySite();
        try
        {
            File.Delete(Path.Combine(GDir(site), "corpus-v2", "admissions.jsonl"));
            var g = GenerationStore.Load(site);
            AssertRefused(g, "C16_ADMISSIONS_UNVERIFIED");
        }
        finally { TestDirs.Delete(site); }
    }

    [Theory]
    [InlineData("UNBOUND", true, false)]
    [InlineData(null, true, false)]
    [InlineData("G06_BOUND", true, true)]
    [InlineData("NOT_C16_GOVERNED", true, true)]
    [InlineData("G06_BOUND", false, false)]
    public void TheProjectionOfAnUnverifiedDerivativeIsNeverQuotable(string? binding, bool producerFlag, bool quotable)
    {
        var d = new DocumentRecord
        {
            DocId = "x", DocType = "judgment", CopySha = new string('a', 64), Provenance = new JsonObject(), StatusAxes = new JsonObject(),
            Restriction = new JsonObject(), FieldOrigin = new JsonObject(),
            DerivativeId = "x@p/1", DerivativeTextSha = new string('b', 64), DerivativeQuotingPermitted = producerFlag, TextBinding = binding,
            // R2-B1: completeness established and, for a G06-bound copy, identity signals that permit, so only the binding
            // and the producer flag decide here (R2B1QuotationGateTests covers the new signals)
            Completeness = "COMPLETE",
            IdentityQuoting = binding == "G06_BOUND" ? SourceCompleteness.IdentityPermitted : null,
            IdentityCompleteness = binding == "G06_BOUND" ? "COMPLETE" : null,
        };
        Assert.Equal(quotable, d.QuotableText);
        var proj = JsonSerializer.SerializeToNode(Api.DerivativeProjection(d))!;
        Assert.Equal(quotable, proj["quoting_permitted"]!.GetValue<bool>());
        Assert.Equal(binding, proj["text_binding"]?.GetValue<string>());
    }

    // PD-EXP-01 (owner, 18 Dec 2026): a -exp- development generation may serve an EXPERIMENT_UNVERIFIED corrected text
    // that names exactly the copy's G06 derivative, for discovery only (never quoted). Every other case is refused.
    static void MarkExperiment(string site, string g06, string releaseId, string importMode)
    {
        var gdir = GDir(site);
        var recPath = Path.Combine(gdir, "records", "derived_text.jsonl");
        var rows = ReadJsonl(recPath);
        var a = rows.Single(r => r["doc_id"]!.GetValue<string>() == DocA);
        a["pipeline"]!["tools"] = new JsonObject { ["c16_experiment"] = "EXPERIMENT_UNVERIFIED", ["c16_experiment_g06"] = g06 };
        WriteJsonl(recPath, rows);
        var genPath = Path.Combine(gdir, "generation.json");
        var gen = JsonNode.Parse(File.ReadAllText(genPath))!.AsObject();
        gen["release_id"] = releaseId; gen["import_mode"] = importMode;
        File.WriteAllText(genPath, gen.ToJsonString());
    }

    [Theory]
    [InlineData("memory")]
    [InlineData("disk")]
    public void AnExperimentGenerationServesTheMarkedCorrectionForDiscoveryOnly(string store)
    {
        var site = CopySite();
        try
        {
            var (bound, sub) = SubstituteSelection(site);
            MarkExperiment(site, bound, "R16-b01-exp-1-20261218-00000002", "development");
            var opts = store == "memory" ? TextStoreOptions.Memory : new TextStoreOptions { Store = "disk", Dir = Path.Combine(site, "ts") };
            var g = GenerationStore.Load(site, text: opts);
            var a = g.Documents[DocA];
            Assert.Equal(sub, a.DerivativeTextSha);
            Assert.Equal(DocumentRecord.ExperimentUnverified, a.TextBinding);
            Assert.False(a.DerivativeBound);
            Assert.False(a.QuotingPermitted);
            Assert.Equal(SourceCompleteness.RefusalUnbound, a.QuoteRefusal);
            Assert.DoesNotContain("C16_SERVED_TEXT_NOT_G06_BOUND", g.LoadIssues.Keys);
            var proj = JsonSerializer.SerializeToNode(Api.DerivativeProjection(a))!;
            Assert.Equal("EXPERIMENT_UNVERIFIED", proj["text_binding"]!.GetValue<string>());
            Assert.False(proj["quoting_permitted"]!.GetValue<bool>());
        }
        finally { TestDirs.Delete(site); }
    }

    [Theory]
    [InlineData("R16-b01-e2e-20261218-00000002", "development", true)]    // not an experiment release
    [InlineData("R16-b01-exp-1-20261218-00000002", "production", true)]   // production import
    [InlineData("R16-b01-exp-1-20261218-00000002", "development", false)] // marker names another derivative
    public void EveryOtherMarkedCorrectionIsRefused(string releaseId, string importMode, bool namesBound)
    {
        var site = CopySite();
        try
        {
            var (bound, _) = SubstituteSelection(site);
            MarkExperiment(site, namesBound ? bound : new string('b', 64), releaseId, importMode);
            AssertRefused(GenerationStore.Load(site), "C16_SERVED_TEXT_NOT_G06_BOUND");
        }
        finally { TestDirs.Delete(site); }
    }
}
