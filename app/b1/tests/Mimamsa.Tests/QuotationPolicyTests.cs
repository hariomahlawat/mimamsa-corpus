// R1.1 owner policy 2026-12-17: "Quotation by default, restriction by demonstrated exception". The source-pinned register
// lifts only the completeness-not-established refusal for an exact copy, never any other refusal; whole-work inference
// still needs established completeness; restricted pages of an exact copy are not offered as quotations.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public class QuotationPolicyTests
{
    static readonly string ShaA = new('a', 64), ShaB = new('c', 64);
    const string Basis = "OWNER_2026-12-17_ARMY_RULES_CONDITIONAL_QUOTATION";

    static DocumentRecord Doc(string id, string sha, string? completeness = "NOT_CHECKED", bool v1Flag = true, string? integrity = null)
    {
        var d = new DocumentRecord
        {
            DocId = id, DocType = "rules", CopySha = sha, Provenance = new JsonObject(), Restriction = new JsonObject(), FieldOrigin = new JsonObject(),
            StatusAxes = integrity is null ? new JsonObject() : new JsonObject { ["source_integrity"] = new JsonObject { ["value"] = integrity } },
            Completeness = completeness, DerivativeId = id + "@p/1", DerivativeTextSha = new string('b', 64), DerivativeQuotingPermitted = v1Flag,
            TextBinding = "NOT_C16_GOVERNED",
        };
        d.Pages[1] = new PageText(1, "Rule 1. text", "pdf_text", false, null);
        d.Pages[2] = new PageText(2, "Rule 23. text", "pdf_text", false, null);
        return d;
    }

    static byte[] Register(string docs, string pages = "[]") => Encoding.UTF8.GetBytes(
        $$"""{"format":"mimamsa-quotation-policy/1","owner_decision":"2026-12-17 quotation by default","document_authorisations":{{docs}},"page_restrictions":{{pages}}}""");
    static string DocRow(string id, string sha, string basis = Basis) => $$"""{"doc_id":"{{id}}","sha256":"{{sha}}","basis":"{{basis}}","evidence":"owner policy"}""";
    static QuotationPolicy Parse(byte[] b) => QuotationPolicy.Parse(b, Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant());

    [Fact]
    public void An_authorised_unchecked_copy_is_quoted_with_the_indicator_but_supports_no_whole_work_inference()
    {
        var d = Doc("rules-army-1954", ShaA);
        Assert.False(d.QuotingPermitted);
        Assert.Equal(SourceCompleteness.RefusalNotEstablished, d.QuoteRefusal);
        var o = Parse(Register($"[{DocRow("rules-army-1954", ShaA)}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.Equal(1, o.Authorised);
        Assert.True(d.QuotingPermitted);
        Assert.Null(d.QuoteRefusal);   // the refusal reason agrees with the serving decision (Codex PR 150)
        Assert.False(d.DiscoveryOnly);
        Assert.True(d.CompletenessNotVerified);
        Assert.False(d.WholeWorkInferencePermitted);
        Assert.Equal(SourceCompleteness.NotVerifiedNotice, SourceCompleteness.DiscoveryNotice(d));
        Assert.Equal("Rule [completeness not verified]", SourceCompleteness.Qualify("Rule", d));
        Assert.Equal(SourceCompleteness.NotEstablishedOutcomesWithheld, SourceCompleteness.OutcomesWithheldNotice(d));
    }

    [Theory]
    [InlineData("TRUNCATED_AT_SOURCE", true, null, "SOURCE_INCOMPLETE")]
    [InlineData("NOT_CHECKED", false, null, "OCR_TEXT")]
    [InlineData("NOT_CHECKED", true, "MISMATCH", "SOURCE_INCOMPLETE")]
    [InlineData("COMPLETE", true, null, "ALREADY_QUOTABLE")]
    public void No_other_refusal_is_lifted(string completeness, bool v1Flag, string? integrity, string reason)
    {
        var d = Doc("x", ShaA, completeness, v1Flag, integrity);
        bool before = d.QuotingPermitted;
        var o = Parse(Register($"[{DocRow("x", ShaA)}]")).Apply(new Dictionary<string, DocumentRecord> { ["x"] = d });
        Assert.Equal(0, o.Authorised);
        Assert.Contains($"x: {reason}", o.NotApplied);
        Assert.Equal(before, d.QuotingPermitted);
        Assert.Null(d.QuotationAuthorisation);
    }

    const string Er2008 = "OWNER_2026-12-19_PD-QUAL-ER2008";
    static readonly string TextB = new('b', 64);
    static string QualifiedRow(string text, string basis = Er2008) =>
        $$"""{"doc_id":"x","sha256":"{{ShaA}}","basis":"{{basis}}","derivative_text_sha256":"{{text}}","evidence":"qualified against the page images"}""";

    [Theory]
    [InlineData("NOT_CHECKED")]
    [InlineData("COMPLETE")]
    public void A_qualified_transcription_is_quoted_only_as_the_exact_pinned_text(string completeness)
    {
        var d = Doc("x", ShaA, completeness, v1Flag: false);
        Assert.Equal(SourceCompleteness.RefusalOcr, d.QuoteRefusal);
        var other = Parse(Register($"[{QualifiedRow(new string('d', 64))}]")).Apply(new Dictionary<string, DocumentRecord> { ["x"] = d });
        Assert.Equal(["x: QUALIFIED_TEXT_DIFFERS"], other.NotApplied);   // the uncorrected OCR of the same copy stays refused
        Assert.False(d.QuotingPermitted);
        Assert.Equal(SourceCompleteness.RefusalOcr, d.QuoteRefusal);
        var o = Parse(Register($"[{QualifiedRow(TextB)}]")).Apply(new Dictionary<string, DocumentRecord> { ["x"] = d });
        Assert.Equal(1, o.Authorised);
        Assert.True(d.QuotingPermitted);
        Assert.Null(d.QuoteRefusal);
        Assert.Equal(completeness == "COMPLETE", d.WholeWorkInferencePermitted);
    }

    [Theory]
    [InlineData("TRUNCATED_AT_SOURCE", null, "NOT_C16_GOVERNED", "SOURCE_INCOMPLETE")]
    [InlineData("NOT_CHECKED", "MISMATCH", "NOT_C16_GOVERNED", "SOURCE_INCOMPLETE")]
    [InlineData("NOT_CHECKED", null, "EXPERIMENT_UNVERIFIED", "TEXT_NOT_BOUND")]
    [InlineData("NOT_CHECKED", null, "G06_BOUND", "QUOTE_PERMISSION_CONFLICT")]
    public void A_qualified_transcription_lifts_no_other_refusal(string completeness, string? integrity, string binding, string reason)
    {
        var d = Doc("x", ShaA, completeness, v1Flag: false, integrity);
        d.TextBinding = binding;
        var o = Parse(Register($"[{QualifiedRow(TextB)}]")).Apply(new Dictionary<string, DocumentRecord> { ["x"] = d });
        Assert.Equal((0, $"x: {reason}"), (o.Authorised, Assert.Single(o.NotApplied)));
        Assert.False(d.QuotingPermitted);
        Assert.Equal(reason, d.QuoteRefusal);
    }

    [Fact]
    public void A_transcription_pin_needs_a_basis_that_qualifies_one_and_a_well_formed_hash()
    {
        Assert.Contains("may not qualify", Assert.Throws<InvalidOperationException>(() => Parse(Register($"[{QualifiedRow(TextB, Basis)}]"))).Message);
        Assert.Contains("64-hex", Assert.Throws<InvalidOperationException>(() => Parse(Register($"[{QualifiedRow("abc")}]"))).Message);
    }

    [Fact]
    public void An_entry_for_another_copy_applies_to_nothing()
    {
        var d = Doc("x", ShaB);
        var o = Parse(Register($"[{DocRow("x", ShaA)}]", $$"""[{"doc_id":"x","sha256":"{{ShaA}}","page":2,"reason":"WORDING_DIFFERS_FROM_GAZETTE","evidence":"r.23"}]"""))
            .Apply(new Dictionary<string, DocumentRecord> { ["x"] = d });
        Assert.Equal((0, 0), (o.Authorised, o.Restricted));
        Assert.Equal(["x: SOURCE_COPY_DIFFERS", "x p2: SOURCE_COPY_DIFFERS"], o.NotApplied);
        Assert.False(d.QuotingPermitted);
        Assert.Empty(d.RestrictedPages);
    }

    [Fact]
    public void A_restricted_page_is_not_quotable_and_other_pages_are()
    {
        var d = Doc("x", ShaA);
        var o = Parse(Register($"[{DocRow("x", ShaA)}]", $$"""[{"doc_id":"x","sha256":"{{ShaA}}","page":2,"reason":"WORDING_DIFFERS_FROM_GAZETTE","evidence":"r.23 'not'"},{"doc_id":"x","sha256":"{{ShaA}}","page":9,"reason":"WORDING_DIFFERS_FROM_GAZETTE","evidence":"none"}]"""))
            .Apply(new Dictionary<string, DocumentRecord> { ["x"] = d });
        Assert.Equal((1, 1), (o.Authorised, o.Restricted));
        Assert.Equal(["x p9: NO_SUCH_PAGE"], o.NotApplied);
        Assert.True(d.PageQuotable(1));
        Assert.False(d.PageQuotable(2));
        Assert.Equal("WORDING_DIFFERS_FROM_GAZETTE", d.RestrictedPages[2].Reason);
    }

    [Theory]
    [InlineData("""{"format":"other","owner_decision":"x","document_authorisations":[],"page_restrictions":[]}""")]
    [InlineData("""{"format":"mimamsa-quotation-policy/1","document_authorisations":[],"page_restrictions":[]}""")]
    [InlineData("""{"format":"mimamsa-quotation-policy/1","owner_decision":"x","document_authorisations":[{"doc_id":"x","sha256":"AA","basis":"OWNER_2026-12-17_ARMY_RULES_CONDITIONAL_QUOTATION","evidence":"e"}],"page_restrictions":[]}""")]
    [InlineData("""{"format":"mimamsa-quotation-policy/1","owner_decision":"x","document_authorisations":[{"doc_id":"x","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","basis":"I_SAY_SO","evidence":"e"}],"page_restrictions":[]}""")]
    [InlineData("""{"format":"mimamsa-quotation-policy/1","owner_decision":"x","document_authorisations":[],"page_restrictions":[{"doc_id":"x","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","page":0,"reason":"WORDING_DIFFERS_FROM_GAZETTE","evidence":"e"}]}""")]
    public void A_malformed_register_is_refused(string json) =>
        Assert.StartsWith("QUOTATION_POLICY_INVALID", Assert.Throws<InvalidOperationException>(() => Parse(Encoding.UTF8.GetBytes(json))).Message);

    [Fact]
    public void The_pin_and_activation_are_enforced()
    {
        var path = Path.GetTempFileName();
        try
        {
            var b = Register("[]"); File.WriteAllBytes(path, b);
            var sha = Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
            Func<string, string?> Conf(string? f, string? s) => k => k == QuotationPolicySettings.FileKey ? f : k == QuotationPolicySettings.ShaKey ? s : null;
            Assert.Null(QuotationPolicySettings.Load(Conf(null, null), activationEnabled: true));
            Assert.NotNull(QuotationPolicySettings.Load(Conf(path, sha), activationEnabled: false));
            Assert.StartsWith("QUOTATION_POLICY_PIN", Assert.Throws<InvalidOperationException>(() => QuotationPolicySettings.Load(Conf(path, ShaA), false)).Message);
            Assert.StartsWith("QUOTATION_POLICY_PIN", Assert.Throws<InvalidOperationException>(() => QuotationPolicySettings.Load(Conf(path, null), false)).Message);
            Assert.StartsWith("QUOTATION_POLICY_REFUSED", Assert.Throws<InvalidOperationException>(() => QuotationPolicySettings.Load(Conf(path, sha), true)).Message);
        }
        finally { File.Delete(path); }
    }
    // Codex PR 150 P1: every page a quotation spans is checked, on every surface (Studio, provision view, search, relations)
    [Fact]
    public void A_span_touching_a_restricted_page_is_not_quotable_and_says_why()
    {
        var d = Doc("x", ShaA);
        Parse(Register($"[{DocRow("x", ShaA)}]", $$"""[{"doc_id":"x","sha256":"{{ShaA}}","page":2,"reason":"WORDING_DIFFERS_FROM_GAZETTE","evidence":"r.23"}]"""))
            .Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.True(d.PagesQuotable([1]));
        Assert.False(d.PagesQuotable([1, 2]));
        Assert.True(d.PageRestrictedOnly([1, 2]));
        Assert.False(d.PageRestrictedOnly([1]));
        var unq = Doc("y", ShaB);   // not authorised: refused for completeness, not for a page
        Assert.False(unq.PagesQuotable([1]));
        Assert.False(unq.PageRestrictedOnly([2]));
    }

    [Fact]
    public void Pages_spanned_by_a_provision_cover_each_page_its_text_overlaps()
    {
        var seg = new Mimamsa.Core.Search.SegmentedDocument("aaaa" + "bbbb" + "cccc", [0, 4, 8], [41, 42, 43], []);
        Assert.Equal([41], seg.PagesSpanned(0, 4));
        Assert.Equal([41, 42, 43], seg.PagesSpanned(3, 9));
        Assert.Equal([43], seg.PagesSpanned(8, 12));
    }
    // 44 of 172 Rule excerpts in 104 development answers ended inside their Rule and did not say so
    [Fact]
    public void AnExcerptThatEndsInsideItsProvisionSaysSo()
    {
        string[] rule = ["27. Delay reports. (1) A report shall be made every eight days.", "(2) No report is needed where the accused is on active service."];
        Assert.True(Mimamsa.Web.Api.GoesOnAfter(rule, "27.\nDelay reports. (1) A report shall be made\nevery eight days."));
        Assert.False(Mimamsa.Web.Api.GoesOnAfter(rule, "(2) No report is needed where the accused is on active service."));
        Assert.False(Mimamsa.Web.Api.GoesOnAfter(rule, "Words of some other provision that are not in this one."));
        Assert.False(Mimamsa.Web.Api.GoesOnAfter(rule, "A report"));
        Assert.False(Mimamsa.Web.Api.GoesOnAfter([rule[0], "1. Subs. by Act 37 of 1992, s. 14, for certain words (w.e.f. 6-9-1992)."], rule[0]));
    }
    // PREREG_LM: only what the print says makes one provision the limit of another
    [Fact]
    public void ALimitIsReadFromThePrint()
    {
        Assert.Matches(Mimamsa.Web.Api.LimitHeading(), "Limit of punishments under section 80");
        Assert.DoesNotMatch(Mimamsa.Web.Api.LimitHeading(), "Prohibition of second trial");
        Assert.True(Mimamsa.Web.Api.NamesProvision("Limit of punishments under section 80", "80"));
        Assert.False(Mimamsa.Web.Api.NamesProvision("Limit of punishments under section 80", "8"));
        Assert.Equal("94", Mimamsa.Web.Api.SubjectTo().Match("Subject to the provisions of section 94 the following deductions").Groups["n"].Value);
        Assert.DoesNotMatch(Mimamsa.Web.Api.SubjectTo(), "subject to the provisions of section 9 of the Bharatiya Nyaya Sanhita, 2023");
    }
    // Codex PR 181: a task item opens the provision page only when that page exists for it
    [Fact]
    public void ATaskItemKeepsItsStatutesLinkWithoutAProvisionPage()
    {
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.Workspace.cs"));
        Assert.Contains("HasProvisionPage(s, r.DocId, pr.Number) ? $\"/provision/", api);
        Assert.Contains(": $\"/s/{r.DocId}/", api);
    }
    // A copy can number other lines before its provisions (a covering letter's addressees): a task page never shows those as the rule
    [Fact]
    public void ATaskItemNeedsAHeadingThatFits()
    {
        var r = new Mimamsa.Core.Commander.ProvisionRef("doc:x", "Rule", "4", "Invalidment");
        Assert.True(r.Fits("Invalidment from Service")); Assert.False(r.Fits("The Controller, Somewhere")); Assert.False(r.Fits(null));
        Assert.True((r with { Expect = null }).Fits(null));
        var all = Mimamsa.Core.Commander.CommanderDomains.All.SelectMany(d => d.Groups.SelectMany(g => g.Items).Concat(d.Safeguards)).ToList();
        Assert.All(all.Where(i => i.Family.Contains("entitlement")), i => Assert.False(string.IsNullOrEmpty(i.Expect)));
        Assert.DoesNotContain(Mimamsa.Core.Commander.CommanderDomains.All.SelectMany(d => d.ReviewQuestions), q => q.Contains("not held"));
    }
    // Codex PR 150: the Commander excerpt of an authorised copy carries the completeness indicator, rendered by workspace.js
    [Fact]
    public void CommanderExcerptsCarryTheCompletenessIndicator()
    {
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.Workspace.cs"));
        Assert.Contains("completeness_not_verified = pq && vd.CompletenessNotVerified", api);
        var js = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "wwwroot", "assets", "js", "workspace.js"));
        Assert.Contains("it.completeness_not_verified ?", js);
    }
    // Fable on 5396: a restricted page of a quotable copy is delivered as discovery text, not treated as a changed source
    [Fact]
    public void ARestrictedPageOfAQuotableCopyIsDeliverableAsDiscovery()
    {
        var d = Doc("x", ShaA);
        Parse(Register($"[{DocRow("x", ShaA)}]", $$"""[{"doc_id":"x","sha256":"{{ShaA}}","page":2,"reason":"WORDING_DIFFERS_FROM_GAZETTE","evidence":"r.23"}]"""))
            .Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.True(Api.DiscoveryDeliverable(d, 2));
        Assert.False(Api.DiscoveryDeliverable(d, 1));   // quotable page: delivered as a quotation, not as discovery
        var plain = Doc("y", ShaB);                      // not authorised: discovery-only as before
        Assert.Equal(Api.AgentDiscoveryAllowed(plain), Api.DiscoveryDeliverable(plain, 1));
    }
    // Codex PR 150: the provision view shows the page-defect notice through source_notices, which provision.js renders
    [Fact]
    public void TheProvisionViewShowsThePageDefectNotice()
    {
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.Provision.cs"));
        Assert.Contains(".Append(d.PageRestrictedOnly(spanned) ? SourceCompleteness.RestrictedPageNotice : null).OfType<string>()", api);
        var js = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "wwwroot", "assets", "js", "provision.js"));
        Assert.Contains("source_notices", js);
    }
    // Codex PR 150: extractor anchors on a restricted page are not quoted; search shows both policy indicators
    [Fact]
    public void AnchorsAndSearchPassagesHonourThePolicy()
    {
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.cs"));
        Assert.Contains("(SourceQuotable(c, s) && !AnchorRestricted(c, s, a.CopySha, a.Page)) || a.Quote is null", api);
        var js = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "wwwroot", "assets", "js", "research.js"));
        Assert.Contains("p.page_restricted", js);
        Assert.Contains("p.completeness_not_verified", js);
    }
    // Codex PR 150: Commander shows the page-defect warning, not the completeness message, beside a restricted-page excerpt
    [Fact]
    public void CommanderDiscoveryExcerptsOfARestrictedPageSayWhy()
    {
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.Workspace.cs"));
        Assert.Contains("page_restricted = pRestricted,", api);
        var js = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "wwwroot", "assets", "js", "workspace.js"));
        Assert.Contains("it.discovery_excerpt ? h(\"div\", it.page_restricted", js);
    }
    // Fable on 5396 (check g): the reader's text and citation endpoints carry the page restriction
    [Fact]
    public void TheReaderEndpointsCarryThePageRestriction()
    {
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.cs"));
        Assert.Contains("quotable = d.PageQuotable(t.x.Page) && d.AccessMarking is null,", api);
        Assert.Contains("passage_withheld_notice", api);   // passage restrictions (R1.1, 18 Dec) keep the page quotable
        Assert.Contains("quotation_permitted = d.PageQuotable(page),", api);
        var js = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "wwwroot", "assets", "js", "research.js"));
        Assert.Contains("pg.page_restricted ?", js);
    }
    // Codex PR 150: the document reader shows the not-verified indicator and keeps it on copied text
    [Fact]
    public void TheReaderShowsAndCopiesTheCompletenessIndicator()
    {
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.Completeness.cs"));
        Assert.Contains("completeness_not_verified = d.CompletenessNotVerified,", api);
        var js = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "wwwroot", "assets", "js", "research.js"));
        Assert.Contains("\"data-source-completeness\": \"NOT_VERIFIED\"", js);
        Assert.Contains("else if (notVerifiedSource(tab.doc)) box.addEventListener(\"copy\"", js);
        Assert.Contains("completeness not verified; exact from the held copy", js);
    }
}
