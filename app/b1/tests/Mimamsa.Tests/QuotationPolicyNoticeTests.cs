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
        Assert.Contains("page_notices = d.NoticesFor([x.Page]) })", Web("Api.cs"));
        var js = Web("wwwroot", "assets", "js", "research.js");
        Assert.Contains("const notices = tab.copy ? [] : pageRec?.page_notices || [];", js);
        Assert.Contains("{ terms: terms(), ocr: pageOcr, anchor, notices }", js);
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
}
