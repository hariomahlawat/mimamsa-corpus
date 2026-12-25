// Owner PD-QUAL-ER2008 (19 Dec 2026): a page notice (for example a printed sheet missing from the held copy) is shown with
// every display of the pages it names. It restricts nothing and changes no text.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;

namespace Mimamsa.Tests;

public class QuotationPolicyNoticeTests
{
    static readonly string ShaA = new('a', 64);
    const string Notice = "Printed sheet 2 of the annexure is missing from the held copy.";

    static DocumentRecord Doc()
    {
        var d = new DocumentRecord
        {
            DocId = "rules-x", DocType = "rules", CopySha = ShaA, Provenance = new JsonObject(), Restriction = new JsonObject(), FieldOrigin = new JsonObject(),
            StatusAxes = new JsonObject(), Completeness = "COMPLETE", DerivativeId = "rules-x@p/1", DerivativeTextSha = new string('b', 64),
            DerivativeQuotingPermitted = true, TextBinding = "NOT_C16_GOVERNED",
        };
        for (int p = 1; p <= 3; p++) d.Pages[p] = new PageText(p, $"Page {p} text.", "pdf_text", false, null);
        return d;
    }

    static QuotationPolicy Parse(string json)
    {
        var b = Encoding.UTF8.GetBytes(json);
        return QuotationPolicy.Parse(b, Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant());
    }
    static string Register(string notices, string sha = "") =>
        $$"""{"format":"mimamsa-quotation-policy/1","owner_decision":"2026-12-19 PD-QUAL-ER2008","document_authorisations":[],"page_restrictions":[],"page_notices":{{notices}}}""";
    static string Row(string pages, string? sha = null, string notice = Notice) =>
        $$"""{"doc_id":"rules-x","sha256":"{{sha ?? ShaA}}","pages":{{pages}},"notice":"{{notice}}","evidence":"Fable qualification"}""";

    [Fact]
    public void Notice_is_attached_to_named_pages_only_and_restricts_nothing()
    {
        var d = Doc();
        var o = Parse(Register($"[{Row("[2,3]")}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.Empty(o.NotApplied);
        Assert.Empty(d.NoticesFor([1]));
        Assert.Equal([Notice], d.NoticesFor([2]));
        Assert.Equal([Notice], d.NoticesFor([1, 2, 3]));            // each notice once across pages
        Assert.True(d.PagesQuotable([1, 2, 3]));                      // no restriction
        Assert.Equal("Page 2 text.", d.QuoteText(2, "Page 2 text.")); // no text change
    }

    [Fact]
    public void An_AI_transcribed_page_is_never_called_the_files_own_text_nor_exact()
    {
        foreach (var said in new[] { "Unverified AI transcription. No person has checked this page's text against the original page image.",
                                     "AI transcription, checked only by AI. No person has checked this page's text against the original page image." })
        {
            var d = Doc();
            Assert.Equal("pdf_text", d.MethodShown(d.Pages[2]));
            Parse(Register($"[{Row("[2]", notice: said)}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
            Assert.Equal("ai_transcription", d.MethodShown(d.Pages[2]));
            Assert.Equal("pdf_text", d.MethodShown(d.Pages[1]));
        }
        var scan = Doc();
        Parse(Register($"[{Row("[2]", notice: "Unverified scanner text (OCR). It may contain reading errors.")}]")).Apply(new Dictionary<string, DocumentRecord> { [scan.DocId] = scan });
        Assert.False(scan.AiTranscribed(2));
        Assert.Equal("ocr", scan.MethodShown(scan.Pages[2]));          // shown as what it is
        Assert.Equal("pdf_text", scan.Pages[2].Method);                // search and quotation are untouched
        Assert.True(scan.PagesQuotable([1, 2, 3]));
    }

    [Fact]
    public void A_not_verified_copy_with_transcribed_pages_does_not_claim_exact_quotations()
    {
        DocumentRecord NotChecked() => new()
        {
            DocId = "rules-x", DocType = "rules", CopySha = ShaA, Provenance = new JsonObject(), Restriction = new JsonObject(), FieldOrigin = new JsonObject(),
            StatusAxes = new JsonObject(), Completeness = "NOT_CHECKED", DerivativeId = "rules-x@p/1", DerivativeTextSha = new string('b', 64),
            DerivativeQuotingPermitted = true, TextBinding = "NOT_C16_GOVERNED",
        };
        string Said(string notices)
        {
            var d = NotChecked(); d.Pages[2] = new PageText(2, "Page 2 text.", "pdf_text", false, null);
            var json = Register(notices).Replace("\"document_authorisations\":[]", $$"""
                "document_authorisations":[{"doc_id":"rules-x","sha256":"{{ShaA}}","basis":"OWNER_2026-12-17_QUOTATION_BY_DEFAULT_NO_DEMONSTRATED_DEFECT","evidence":"test"}]
                """.Trim());
            Parse(json).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
            Assert.True(d.CompletenessNotVerified);
            return SourceCompleteness.DiscoveryNotice(d)!;
        }
        Assert.Equal(SourceCompleteness.NotVerifiedNotice, Said("[]"));
        foreach (var n in new[] { "Unverified AI transcription. Not checked.", "Unverified scanner text (OCR). Not checked." })
            Assert.DoesNotContain("exact from the held copy", Said($"[{Row("[2]", notice: n)}]"));
    }

    [Fact]
    public void Notice_for_another_copy_or_missing_page_is_reported_not_applied()
    {
        var d = Doc();
        var o = Parse(Register($"[{Row("[2]", new string('c', 64))},{Row("[9]")}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.Contains("rules-x notice: SOURCE_COPY_DIFFERS", o.NotApplied);
        Assert.Contains("rules-x p9 notice: NO_SUCH_PAGE", o.NotApplied);
        Assert.Empty(d.PageNotices);
    }

    [Theory]
    [InlineData("[]")]
    [InlineData("[0]")]
    [InlineData("\"2\"")]
    public void Malformed_pages_refuse(string pages) =>
        Assert.Throws<InvalidOperationException>(() => Parse(Register($"[{Row(pages)}]")));

    [Fact]
    public void Overlong_notice_refuses() =>
        Assert.Throws<InvalidOperationException>(() => Parse(Register($"[{Row("[2]", notice: new string('x', QuotationPolicy.MaxNoticeLength + 1))}]")));

    [Fact]
    public void Register_without_notices_still_parses() =>
        Assert.Empty(Parse("""{"format":"mimamsa-quotation-policy/1","owner_decision":"x","document_authorisations":[],"page_restrictions":[]}""").Notices);

    [Fact]
    public void ER2008_basis_is_recorded() =>
        Assert.Contains("OWNER_2026-12-19_PD-QUAL-ER2008", QuotationPolicy.Bases);

    static string Web(params string[] p) => File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile(["app", "b1", "src", "Mimamsa.Web", .. p]));

    // Codex PR 170: the Original view shows page notices too, from the document's page list (current exact copy only)
    [Fact]
    public void Original_view_shows_page_notices()
    {
        Assert.Contains("chars = x.Length,", Web("Api.cs"));
        Assert.Contains("page_notices = d.NoticesFor([x.Page]),", Web("Api.cs"));
        var js = Web("wwwroot", "assets", "js", "research.js");
        Assert.Contains("const notices = tab.copy ? [] : pageRec?.page_notices || [];", js);
        Assert.Contains("{ terms: terms(), ocr: pageOcr, anchor, notices, parents: tab.copy ? [] : pageRec?.referred_to_by || [] }", js);
        var viewer = Web("wwwroot", "assets", "js", "viewer.js");
        Assert.Contains("for (const n of this.notices || [])", viewer);
    }

    // Codex PR 170: the citation toast carries every applicable qualification; none hides another
    [Fact]
    public void Citation_toast_combines_notices()
    {
        var js = Web("wwwroot", "assets", "js", "research.js");
        Assert.Contains("copied${citationNotes(c, internal)}", js);
        Assert.Contains("if (c.restriction_notice) n.push(c.restriction_notice);", js);
        Assert.Contains("for (const x of c.page_notices || []) n.push(x);", js);
    }

    // Fable, 23 Dec 2026: the notice was only among the reply's notes, not beside the passage it concerns
    [Fact]
    public void A_passage_answers_for_every_page_its_text_comes_from()
    {
        var e = new Mimamsa.Core.Research.Agent.EvidenceItem("E1", "d", "c", "t", 5, 0, 1, "x", Mimamsa.Core.Research.Agent.EvidenceRole.RELEVANT, null, null);
        Assert.Equal(new[] { 5 }, e.Pages);
        Assert.Equal(new[] { 4, 5, 6 }, (e with { Opening = new(4, 0, 1, "o"), Rest = new(6, 0, 1, "r") }).Pages);
        Assert.Equal(new[] { 5 }, (e with { Opening = new(5, 0, 1, "o") }).Pages);
    }

    [Fact]
    public void Research_passages_carry_their_page_notices()
    {
        Assert.Contains("page_notices = s.Generation.Documents.GetValueOrDefault(e.DocId)?.NoticesFor(e.Pages) ?? []", Web("Api.Agent.cs"));
        Assert.Contains("...(e.page_notices || []).map(", Web("wwwroot", "assets", "js", "assistant.js"));
    }

    // Codex PR 170: a page that may be quoted is not also called "search only"; the scan origin is always stated
    [Fact]
    public void The_scan_note_agrees_with_the_quoting_permission()
    {
        Assert.Contains("search only", SourceCompleteness.OcrNote(false));
        Assert.DoesNotContain("search only", SourceCompleteness.OcrNote(true));
        Assert.Contains("read from a scan", SourceCompleteness.OcrNote(true));
        Assert.Contains("SourceCompleteness.OcrNote(d.PageQuotable(page) && d.AccessMarking is null)", Web("Api.cs"));
        var js = Web("wwwroot", "assets", "js", "research.js");
        Assert.Contains($"\"{SourceCompleteness.OcrQuotableNote}\" : \"{SourceCompleteness.OcrSearchOnlyNote}\"", js);
        Assert.Contains("ocrNote(p.quotable)", js); Assert.Contains("ocrNote(pg.quotable)", js);
        Assert.Contains("r.quotable === true ?", Web("wwwroot", "assets", "js", "provision.js"));
    }

    // ... and the 2008 Rules were reported as not held in a reply that quoted them
    [Theory]
    [InlineData("Entitlement Rules", true)]
    [InlineData("Entitlement Rules 2008", true)]
    [InlineData("Entitlement Rules 2010", true)]      // issued 18 January 2010
    [InlineData("Entitlement Rules 1982", false)]     // another edition
    [InlineData("Casualty Rules", false)]
    [InlineData("Rules", false)]
    [InlineData("Rules 2008", false)]
    [InlineData("Entitle", false)]
    public void A_name_that_begins_a_held_title_is_held(string typed, bool held) =>
        Assert.Equal(held, Mimamsa.Core.Search.SearchService.TitleBegins(typed.Split(' '),
            "Entitlement Rules for Casualty Pensionary Awards to Armed Forces Personnel, 2008", "2010-01-18"));

    [Fact]
    public void Another_instrument_that_only_contains_the_name_is_not_it() =>
        Assert.False(Mimamsa.Core.Search.SearchService.TitleBegins(["Air", "Force", "Rules"], "Army and Air Force (Disposal of Private Property) Rules, 1953", null));
}
