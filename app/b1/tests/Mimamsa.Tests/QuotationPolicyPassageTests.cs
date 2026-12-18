// R1.1 owner direction 18 Dec 2026: "Restrict only the demonstrably defective passage wherever technically feasible. A
// defective passage must not suppress an otherwise useful answer or prevent quotation from unaffected portions of the
// document." Passage restrictions (format /2) are pinned to the page text and located by code-point offsets.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;

namespace Mimamsa.Tests;

public class QuotationPolicyPassageTests
{
    static readonly string ShaA = new('a', 64);
    const string Page1 = "In OA-20/2023 the applicant served 12 years. The Tribunal allowed the application on 3 May 2024.";
    // the stored text misreads the case number; "OA-20/2023" in the page image
    const string Stored = "In QA-20/2023 the applicant served 12 years. The Tribunal allowed the application on 3 May 2024.";

    static DocumentRecord Doc(string page1 = Stored)
    {
        var d = new DocumentRecord
        {
            DocId = "aft-x", DocType = "judgment", CopySha = ShaA, Provenance = new JsonObject(), Restriction = new JsonObject(), FieldOrigin = new JsonObject(),
            StatusAxes = new JsonObject(), Completeness = "COMPLETE", DerivativeId = "aft-x@p/1", DerivativeTextSha = new string('b', 64),
            DerivativeQuotingPermitted = true, TextBinding = "NOT_C16_GOVERNED",
        };
        d.Pages[1] = new PageText(1, page1, "pdf_text", false, null);
        d.Pages[2] = new PageText(2, "Page two is unaffected.", "pdf_text", false, null);
        return d;
    }

    static string Hex(string s) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(s))).ToLowerInvariant();
    static QuotationPolicy Parse(string json)
    {
        var b = Encoding.UTF8.GetBytes(json);
        return QuotationPolicy.Parse(b, Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant());
    }
    static string Register(string passages, string format = "mimamsa-quotation-policy/2", string pages = "[]") =>
        $$"""{"format":"{{format}}","owner_decision":"2026-12-18 restrict only the defective passage","document_authorisations":[],"page_restrictions":{{pages}},"passage_restrictions":{{passages}}}""";
    static string Row(int start, int end, string textSha, int page = 1) =>
        $$"""{"doc_id":"aft-x","sha256":"{{ShaA}}","page":{{page}},"page_text_sha256":"{{textSha}}","start":{{start}},"end":{{end}},"reason":"NUMBERS_DIFFER_FROM_PAGE_IMAGE","evidence":"case number OA-20/2023 read as QA-20/2023"}""";

    static DocumentRecord Applied(out QuotationPolicy.Outcome o, string? textSha = null, int start = 3, int end = 13)
    {
        var d = Doc();
        o = Parse(Register($"[{Row(start, end, textSha ?? Hex(Stored))}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        return d;
    }

    [Fact]
    public void Only_the_defective_span_is_withheld_and_the_page_stays_quotable()
    {
        var d = Applied(out var o);
        Assert.Equal(1, o.PassagesRestricted);
        Assert.Empty(o.NotApplied);
        Assert.True(d.PageQuotable(1));                              // the page is still offered as a quotation
        Assert.False(d.PageRestrictedOnly([1]));
        var q = d.QuoteText(1, Stored);
        Assert.DoesNotContain("QA-20/2023", q);                       // the defective wording is not quoted
        Assert.StartsWith("In [passage withheld: numbers in the stored text differ from the page image; read page 1 of the original]", q);
        Assert.EndsWith("the applicant served 12 years. The Tribunal allowed the application on 3 May 2024.", q);   // the rest is
        Assert.Equal("Page two is unaffected.", d.QuoteText(2, d.Pages[2].Text));
        Assert.Equal("The Tribunal allowed the application", d.QuoteText(1, "The Tribunal allowed the application"));
    }

    [Theory]
    [InlineData("-20/2023 the applicant served")]   // an excerpt that starts inside the span
    [InlineData("In QA-20/20")]                      // an excerpt that ends inside it
    public void A_span_cut_by_an_excerpt_edge_is_still_withheld(string excerpt)
    {
        var d = Applied(out _);
        var q = d.QuoteText(1, excerpt);
        Assert.Contains("[passage withheld:", q);
        Assert.DoesNotContain("QA-20", q);
        Assert.DoesNotContain("-20/20", q);
    }

    [Fact]
    public void An_excerpt_not_found_in_the_page_still_has_the_defective_wording_masked()
    {
        var d = Applied(out _);
        var joined = "Heading\n" + Stored;                                 // e.g. a provision assembled across pages
        Assert.DoesNotContain("QA-20/2023", d.QuoteText(1, joined));
    }

    [Fact]
    public void The_reader_text_keeps_passage_anchors_aligned()
    {
        var d = Applied(out _);
        var (text, map) = d.QuotePage(1);
        int s = Stored.IndexOf("the applicant", StringComparison.Ordinal);
        Assert.Equal("the applicant", text.Substring(map(s), "the applicant".Length));
        Assert.Equal(0, map(0));
        Assert.Equal(3, map(5));                                        // inside the span: the marker's start
    }

    [Fact]
    public void A_page_text_that_no_longer_matches_the_pin_falls_back_to_the_whole_page()
    {
        var d = Applied(out var o, textSha: new string('e', 64));
        Assert.Equal(0, o.PassagesRestricted);
        Assert.Equal(1, o.Restricted);
        Assert.False(d.PageQuotable(1));
        Assert.Contains(o.NotApplied, x => x.EndsWith("PAGE_TEXT_DIFFERS_WHOLE_PAGE_RESTRICTED"));
        Assert.True(d.PageQuotable(2));
    }

    [Fact]
    public void Offsets_count_code_points_not_utf16_units()
    {
        var page = "\U0001D400 bold A then QA-20/2023 here";                         // one astral character before the span
        var d = Doc(page);
        int cpStart = 1 + " bold A then ".Length;
        var o = Parse(Register($"[{Row(cpStart, cpStart + 10, Hex(page))}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.Equal(1, o.PassagesRestricted);
        Assert.DoesNotContain("QA-20/2023", d.QuoteText(1, page));
        Assert.StartsWith("\U0001D400 bold A then [passage withheld:", d.QuoteText(1, page));
    }

    [Theory]
    [InlineData("mimamsa-quotation-policy/1")]   // passages need format /2
    public void Passages_are_refused_in_format_1(string format) =>
        Assert.Throws<InvalidOperationException>(() => Parse(Register($"[{Row(3, 13, Hex(Stored))}]", format)));

    [Theory]
    [InlineData(13, 3)]
    [InlineData(-1, 3)]
    [InlineData(0, 2001)]
    public void A_bad_span_is_refused(int start, int end) =>
        Assert.Throws<InvalidOperationException>(() => Parse(Register($"[{Row(start, end, Hex(Stored))}]")));

    [Fact]
    public void A_passage_on_a_page_restricted_whole_is_refused()
    {
        var page = $$"""[{"doc_id":"aft-x","sha256":"{{ShaA}}","page":1,"reason":"TABLE_STRUCTURE_LOST","evidence":"e"}]""";
        Assert.Throws<InvalidOperationException>(() => Parse(Register($"[{Row(3, 13, Hex(Stored))}]", pages: page)));
    }
}
