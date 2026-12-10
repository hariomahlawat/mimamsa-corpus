// R2-B1 (owner decisions B1 and B8, 2026-12-10).
// B1: "Refuse quotation for all 763 copies with conflicting permission flags until reconciled. Uncertainty shall not
//     confer quotation permission." Quotation is offered only when every permission signal that exists for a copy
//     permits it: the v1 derived_text flag AND, for a C16-governed copy, the identity's research_eligibility and its
//     declared derivative equal to the served (G06-bound) text. A disagreement, or a missing or unknown identity signal,
//     refuses with QUOTE_PERMISSION_CONFLICT.
// B8: "Sources of undetermined or unchecked completeness shall remain discovery-only unless their completeness is
//     established." NOT_CHECKED, missing, UNDETERMINED or unknown completeness (v1 record or C16 identity) refuses with
//     SOURCE_COMPLETENESS_NOT_ESTABLISHED and withholds whole-work inference; discovery (load, pages, passages) stays.
// The single decision is DocumentRecord.QuotingPermitted / QuoteRefusal / DiscoveryOnly; every surface reads it.
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Reasoning;
using Mimamsa.Tests.Activation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public class R2B1QuotationGateTests
{
    const string DocA = "sc-2020-b01-eligible-ca0101";     // eligible C16 copy, served, G06-bound (fixture identity permits)
    const string DocC = "aft-2020-b01-legacy-oa0103";      // established legacy v1 copy (not C16-governed)
    const string Gen = "R16-b01-e2e-20261128-00000002";
    static string Fixture => Path.Combine(AppContext.BaseDirectory, "fixtures", "c16_b01", "site");

    static DocumentRecord Doc(string? completeness, string? binding, bool v1Flag, string? identityQuoting = null,
                              string? identityCompleteness = null, string? integrity = null) => new()
    {
        DocId = "x", DocType = "judgment", CopySha = new string('a', 64), Provenance = new JsonObject(),
        StatusAxes = integrity is null ? new JsonObject() : new JsonObject { ["source_integrity"] = new JsonObject { ["value"] = integrity } },
        Restriction = new JsonObject(), FieldOrigin = new JsonObject(), Completeness = completeness,
        DerivativeId = "x@p/1", DerivativeTextSha = new string('b', 64), DerivativeQuotingPermitted = v1Flag, TextBinding = binding,
        IdentityQuoting = identityQuoting, IdentityCompleteness = identityCompleteness,
    };

    static void AssertGate(DocumentRecord d, bool quotable, string? refusal)
    {
        Assert.Equal(quotable, d.QuotingPermitted);
        Assert.Equal(d.QuotingPermitted, d.QuotableText);
        Assert.Equal(refusal, d.QuoteRefusal);
        Assert.Equal(quotable, d.QuoteRefusal is null);        // every refusal has a reason; no reason without a refusal
        var proj = JsonSerializer.SerializeToNode(Api.DerivativeProjection(d))!;
        Assert.Equal(quotable, proj["quoting_permitted"]!.GetValue<bool>());
        Assert.Equal(refusal, proj["quote_refusal"]?.GetValue<string>());
        Assert.Equal(d.QuotePermissionConflict, proj["quote_permission_conflict"]!.GetValue<bool>());
        Assert.Equal(d.IdentityQuoting, proj["identity_quoting"]?.GetValue<string>());
        Assert.Equal(quotable, SourceCompleteness.QuoteRefusalNotice(d) is null);   // every refusal has its notice
    }

    // ------------------------------------------------------------------ B1: permission conflict

    [Fact]
    public void TheV1FlagPermitsButTheIdentityDerivativeDoesNotIsRefusedAsAConflict()
    {
        // the shape of the 763 copies: v1 derived_text quoting_permitted=true, bound identity derivative false
        var d = Doc("COMPLETE", "G06_BOUND", v1Flag: true, SourceCompleteness.IdentityNotPermitted, "COMPLETE");
        Assert.True(d.QuotePermissionConflict);
        AssertGate(d, false, SourceCompleteness.RefusalConflict);
        Assert.Equal(SourceCompleteness.ConflictQuoteNotice, SourceCompleteness.QuoteRefusalNotice(d));
        // only quotation is refused: completeness is established, so the copy is not discovery-only
        Assert.False(d.DiscoveryOnly);
        Assert.True(d.WholeWorkInferencePermitted);
        Assert.Equal("cite", SourceCompleteness.Qualify("cite", d));
    }

    [Theory]
    [InlineData(SourceCompleteness.IdentityUnknown)]
    [InlineData(null)]                 // a G06-bound copy whose identity signal was never attached: missing = refused
    [InlineData("SOMETHING_ELSE")]
    public void AMissingOrUnknownIdentitySignalNeverConfersPermission(string? identityQuoting)
    {
        var d = Doc("COMPLETE", "G06_BOUND", v1Flag: true, identityQuoting, identityQuoting is null ? null : "COMPLETE");
        Assert.True(d.QuotePermissionConflict);
        Assert.False(d.QuotingPermitted);
        Assert.Contains(d.QuoteRefusal, new[] { SourceCompleteness.RefusalConflict });
    }

    [Fact]
    public void AnIdentityThatPermitsDoesNotRescueAV1FlagThatRefuses()
    {
        var d = Doc("COMPLETE", "G06_BOUND", v1Flag: false, SourceCompleteness.IdentityPermitted, "COMPLETE");
        Assert.False(d.QuotePermissionConflict);   // the v1 flag already refuses; reported as OCR_TEXT (existing reason kept)
        AssertGate(d, false, SourceCompleteness.RefusalOcr);
    }

    [Fact]
    public void IdentityQuotingIsDerivedFromEligibilityAndTheBoundDerivative()
    {
        var ident = FixtureIdentity(DocA);
        var served = ident["text_derivatives"]![0]!["derivative_text_sha256"]!.GetValue<string>();
        Assert.Equal(SourceCompleteness.IdentityPermitted, GenerationStore.IdentityQuoting(ident, served));
        // the 763 shape: the identity's bound derivative says not quotable
        var denied = ident.DeepClone().AsObject();
        denied["text_derivatives"]![0]!["quoting_permitted"] = false;
        Assert.Equal(SourceCompleteness.IdentityNotPermitted, GenerationStore.IdentityQuoting(denied, served));
        var ineligible = ident.DeepClone().AsObject();
        ineligible["research_eligibility"]!["quoting_permitted"] = false;
        Assert.Equal(SourceCompleteness.IdentityNotPermitted, GenerationStore.IdentityQuoting(ineligible, served));
        // unknown: no identity, a non-boolean flag, or no declared derivative for the served text
        Assert.Equal(SourceCompleteness.IdentityUnknown, GenerationStore.IdentityQuoting(null, served));
        var mistyped = ident.DeepClone().AsObject();
        mistyped["text_derivatives"]![0]!["quoting_permitted"] = "yes";
        Assert.Equal(SourceCompleteness.IdentityUnknown, GenerationStore.IdentityQuoting(mistyped, served));
        Assert.Equal(SourceCompleteness.IdentityUnknown, GenerationStore.IdentityQuoting(ident, new string('c', 64)));
    }

    // ------------------------------------------------------------------ B8: completeness not established

    [Theory]
    [InlineData("NOT_CHECKED", null)]
    [InlineData(null, null)]                    // no completeness recorded
    [InlineData("COMPLETE", "NOT_CHECKED")]     // the C16 identity has not checked it
    [InlineData("COMPLETE", "UNDETERMINED")]    // an identity of undetermined completeness
    [InlineData("COMPLETE", SourceCompleteness.IdentityUnknown)]
    public void ACopyOfUncheckedOrUndeterminedCompletenessIsDiscoveryOnly(string? v1, string? identityCompleteness)
    {
        var d = identityCompleteness is null
            ? Doc(v1, "NOT_C16_GOVERNED", v1Flag: true)
            : Doc(v1, "G06_BOUND", v1Flag: true, SourceCompleteness.IdentityPermitted, identityCompleteness);
        Assert.False(d.SourceIncomplete);
        Assert.False(d.CompletenessEstablished);
        Assert.True(d.DiscoveryOnly);
        AssertGate(d, false, SourceCompleteness.RefusalNotEstablished);
        Assert.False(d.WholeWorkInferencePermitted);
        Assert.Equal(SourceCompleteness.NotEstablishedNotice, SourceCompleteness.DiscoveryNotice(d));
        Assert.Equal(SourceCompleteness.NotEstablishedQuoteNotice, SourceCompleteness.QuoteRefusalNotice(d));
        Assert.Equal(SourceCompleteness.NotEstablishedOutcomesWithheld, SourceCompleteness.OutcomesWithheldNotice(d));
        Assert.Equal("cite" + SourceCompleteness.NotEstablishedCitationQualifier, SourceCompleteness.Qualify("cite", d));
    }

    [Fact]
    public void AnUndeterminedV1ValueStaysFailClosedAsIncomplete()
    {
        // UNDETERMINED is not a v1 completeness value; an unrecognised value is treated as incomplete (V3A-03, unchanged)
        var d = Doc("UNDETERMINED", "NOT_C16_GOVERNED", v1Flag: true);
        Assert.True(d.DiscoveryOnly);
        AssertGate(d, false, SourceCompleteness.RefusalIncomplete);
    }

    [Fact]
    public void ADamagedIntegrityAxisIsNeverEstablished()
    {
        var d = Doc("COMPLETE", "NOT_C16_GOVERNED", v1Flag: true, integrity: "MISMATCH");
        Assert.False(d.CompletenessEstablished);
        AssertGate(d, false, SourceCompleteness.RefusalIncomplete);
    }

    // ------------------------------------------------------------------ controls and precedence

    [Theory]
    [InlineData("G06_BOUND")]
    [InlineData("NOT_C16_GOVERNED")]
    public void AFullyPermittedCopyIsStillQuotable(string binding)
    {
        var d = binding == "G06_BOUND"
            ? Doc("COMPLETE", binding, v1Flag: true, SourceCompleteness.IdentityPermitted, "COMPLETE")
            : Doc("COMPLETE", binding, v1Flag: true);
        Assert.True(d.CompletenessEstablished);
        Assert.False(d.DiscoveryOnly);
        Assert.False(d.QuotePermissionConflict);
        AssertGate(d, true, null);
        Assert.True(d.WholeWorkInferencePermitted);
        Assert.Null(SourceCompleteness.DiscoveryNotice(d));
        Assert.Equal("cite", SourceCompleteness.Qualify("cite", d));
    }

    [Fact]
    public void TheRefusalPrecedenceKeepsTheExistingOrderAndAppendsTheNewReasons()
    {
        Assert.Equal(new[] { "SOURCE_INCOMPLETE", "TEXT_NOT_BOUND", "OCR_TEXT", "QUOTE_PERMISSION_CONFLICT", "SOURCE_COMPLETENESS_NOT_ESTABLISHED" },
                     SourceCompleteness.RefusalOrder);
        // a conflict on a copy of unchecked completeness names the conflict (B1 is visible in the count)
        AssertGate(Doc("NOT_CHECKED", "G06_BOUND", true, SourceCompleteness.IdentityNotPermitted, "NOT_CHECKED"), false, SourceCompleteness.RefusalConflict);
        // the existing reasons still win over the new ones
        AssertGate(Doc("TRUNCATED_AT_SOURCE", "G06_BOUND", true, SourceCompleteness.IdentityNotPermitted, "NOT_CHECKED"), false, SourceCompleteness.RefusalIncomplete);
        AssertGate(Doc("NOT_CHECKED", "UNBOUND", true, SourceCompleteness.IdentityNotPermitted, "NOT_CHECKED"), false, SourceCompleteness.RefusalUnbound);
        AssertGate(Doc("NOT_CHECKED", "G06_BOUND", false, SourceCompleteness.IdentityNotPermitted, "NOT_CHECKED"), false, SourceCompleteness.RefusalOcr);
    }

    [Fact]
    public void AssessmentsRestingOnACopyOfUnestablishedCompletenessAreInsufficient()
    {
        var finding = new Finding("f", "a finding", EvidenceState.CANDIDATE,
            new[] { new EvidenceLink("unchecked-doc", 1, "quoted text", null, "CANDIDATE", "test") }, "");
        var a = new Assessment("k", "s", new Dictionary<string, string?>(), EvidenceState.CANDIDATE, new[] { finding },
            new List<string>(), new List<string>(), "", 0);
        var q = EvidenceAssessor.QualifyIncompleteSources(a, _ => false, new string?[] { "unchecked-doc" }, id => id == "unchecked-doc");
        Assert.Equal(EvidenceState.INSUFFICIENT_INFORMATION, q.Overall);
        Assert.Null(q.Findings[0].Evidence[0].Quote);
        Assert.EndsWith(SourceCompleteness.NotEstablishedInferenceBasis, q.Findings[0].Basis);
        Assert.Contains(EvidenceAssessor.NotEstablishedSubjectBlocker, q.Blockers);
        Assert.DoesNotContain(EvidenceAssessor.IncompleteSubjectBlocker, q.Blockers);
    }

    // ------------------------------------------------------------------ load (GenerationStore) on the committed fixture

    [Fact]
    public void LoadAttachesIdentitySignalsAndKeepsDiscovery()
    {
        var g = GenerationStore.Load(Fixture);
        var a = g.Documents[DocA];
        Assert.Equal("G06_BOUND", a.TextBinding);
        Assert.Equal(SourceCompleteness.IdentityPermitted, a.IdentityQuoting);
        Assert.Equal("NOT_CHECKED", a.IdentityCompleteness);       // the fixture identity has not checked completeness
        Assert.False(a.CompletenessEstablished);
        Assert.True(a.DiscoveryOnly);
        Assert.False(a.QuotingPermitted);
        Assert.False(a.WholeWorkInferencePermitted);
        Assert.Equal(2, a.Pages.Count);                             // discovery stays: the copy, its pages and passages load
        Assert.NotEmpty(a.Passages);
        var c = g.Documents[DocC];
        Assert.Null(c.IdentityQuoting);                             // a v1 copy has no identity signal
        Assert.Null(c.IdentityCompleteness);
        Assert.DoesNotContain("C16_IDENTITIES_UNVERIFIED", g.LoadIssues.Keys);
    }

    [Fact]
    public void AnAlteredMaterialisedIdentityFileMakesEverySignalUnknownButKeepsDiscovery()
    {
        var site = CopySite();
        var path = Path.Combine(site, "generations", Gen, "corpus-v2", "identities.jsonl");
        // flip the identity to "permitted" everywhere it says not permitted: the digest breaks, so nothing is trusted
        File.WriteAllText(path, File.ReadAllText(path, Encoding.UTF8).Replace("\"quoting_permitted\":false", "\"quoting_permitted\":true"), new UTF8Encoding(false));
        var g = GenerationStore.Load(site);
        Assert.True(g.LoadIssues.ContainsKey("C16_IDENTITIES_UNVERIFIED"), string.Join(",", g.LoadIssues.Keys));
        var a = g.Documents[DocA];
        Assert.Equal(SourceCompleteness.IdentityUnknown, a.IdentityQuoting);
        Assert.Equal(SourceCompleteness.IdentityUnknown, a.IdentityCompleteness);
        Assert.False(a.QuotingPermitted);
        Assert.Equal(2, a.Pages.Count);
    }

    static JsonObject FixtureIdentity(string docId) =>
        File.ReadAllLines(Path.Combine(Fixture, "generations", Gen, "corpus-v2", "identities.jsonl"), Encoding.UTF8)
            .Where(l => l.Trim().Length > 0).Select(l => JsonNode.Parse(l)!.AsObject()).Single(o => o["doc_id"]!.GetValue<string>() == docId);

    static string CopySite()
    {
        var dst = TestDirs.NewSite("r2b1");
        foreach (var f in Directory.EnumerateFiles(Fixture, "*", SearchOption.AllDirectories))
        {
            var t = Path.Combine(dst, Path.GetRelativePath(Fixture, f));
            Directory.CreateDirectory(Path.GetDirectoryName(t)!);
            File.Copy(f, t);
            File.SetAttributes(t, FileAttributes.Normal);
        }
        return dst;
    }
}
