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

    // Codex PR 157 (P1): a snippet or provision text whose whitespace was reformatted still has the span withheld
    [Fact]
    public void A_reformatted_excerpt_still_has_the_wording_withheld()
    {
        const string page = "In QA-20/\n  2023 the applicant served 12 years.";
        var d = Doc(page);
        var o = Parse(Register($"[{Row(3, 17, Hex(page))}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.Equal(1, o.PassagesRestricted);
        var q = d.QuoteText(1, "In QA-20/ 2023 the applicant served 12 years.");        // collapsed whitespace
        Assert.DoesNotContain("QA-20", q); Assert.DoesNotContain("2023", q);
        Assert.EndsWith("the applicant served 12 years.", q);
        Assert.DoesNotContain("2023", d.QuoteText(1, "QA-20/ 2023 the"));
        Assert.DoesNotContain("QA-20", d.QuoteText(1, "In QA-20/"));                    // cut at the excerpt's end
    }

    // Codex PR 157 (P2): a repeated excerpt is located by its source offset, not its first occurrence
    [Fact]
    public void A_repeated_excerpt_is_masked_only_at_the_restricted_occurrence()
    {
        const string page = "Held: the appeal is allowed. Held: the appeal is allowed.";
        int second = page.LastIndexOf("Held", StringComparison.Ordinal);
        var d = Doc(page);
        Parse(Register($"[{Row(second + 10, second + 16, Hex(page))}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        const string ex = "Held: the appeal is allowed.";
        Assert.Equal(ex, d.QuoteText(1, ex, 0));                                         // the unrestricted occurrence
        Assert.Contains("[passage withheld:", d.QuoteText(1, ex, second));               // the restricted one
        Assert.Contains("[passage withheld:", d.QuoteText(1, ex));                       // no offset: never shown unmasked
        Assert.Contains("[passage withheld:", d.QuoteText(1, ex, 5));                    // a wrong offset is not trusted
    }

    // Codex PR 157 (P1): synthesis and its support checks read the masked evidence
    [Fact]
    public void Synthesis_reads_policy_masked_evidence()
    {
        var agent = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Core", "Research", "Agent", "ResearchAgent.cs"));
        Assert.Contains("var synthInput = evidence.Select(x => _doc(x.DocId)?.Quote is { } q ? x with { Text = q(x.Page, x.Text, x.Start) } : x).ToList();", agent);
        Assert.Contains("Synthesise(question, synthInput, ct, disclosures)", agent);
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.Agent.cs"));
        Assert.Contains("d.RestrictedPassages.Count == 0 ? null : d.QuoteText,", api);
        Assert.Contains("d.PageNotices.Count == 0 ? null : d.NoticesFor) : null;", api);   // PD-QUAL-ER2008 page notices
    }

    [Fact]
    public void Overlapping_spans_are_merged_so_every_defective_character_is_withheld()
    {   // Codex PR 157: [2,9) and [4,6) used to leave "678" visible and cut into the inner marker
        const string t = "0123456789 suffix";
        var d = Doc(t);
        var o = Parse(Register($"[{Row(2, 9, Hex(t))},{Row(4, 6, Hex(t))}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.Equal(2, o.PassagesRestricted);
        Assert.Single(d.RestrictedPassages[1]);
        var marker = "[passage withheld: numbers in the stored text differ from the page image; read page 1 of the original]";
        Assert.Equal("01" + marker + "9 suffix", d.QuoteText(1, t));
        var (qt, map) = d.QuotePage(1);
        Assert.Equal("01" + marker + "9 suffix", qt);
        Assert.Equal(qt.IndexOf("9 suffix", StringComparison.Ordinal), map(9));
        Assert.Equal(2, map(5));                                   // inside the withheld span: the marker's start
    }

    [Fact]
    public void Stored_quotations_from_anchors_and_edges_are_masked_or_withheld()
    {   // Codex PR 157: citing-judgment quotes (provision dossier), graph edges and assessment evidence
        var d = Applied(out _);
        var q = d.QuotableExcerpt(1, "In QA-20/2023 the applicant served 12 years.");
        Assert.NotNull(q);
        Assert.DoesNotContain("QA-20/2023", q);
        Assert.Contains("[passage withheld:", q);
        Assert.Equal("Page two is unaffected.", d.QuotableExcerpt(2, "Page two is unaffected."));
        Assert.Null(d.QuotableExcerpt(null, "In QA-20/2023"));            // no page: cannot be placed, fail closed
        Assert.Null(d.QuotableExcerpt(1, null));
        d.RestrictedPages[2] = new PageRestriction("TEXT_DIFFERS_FROM_PAGE_IMAGE", "e");
        Assert.Null(d.QuotableExcerpt(2, "Page two is unaffected."));    // a page restricted whole is not quoted
    }

    [Fact]
    public void A_truncated_stored_quotation_still_has_a_span_cut_at_its_edge_withheld()
    {   // Codex PR 157: the graph stores whitespace-collapsed quotes cut at 400 characters with "…"
        const string t = "Applicant\nserved in QA-20/2023 for twelve years.";
        var d = Doc(t);
        int s = t.IndexOf("QA-20", StringComparison.Ordinal);
        Parse(Register($"[{Row(s, s + 10, Hex(t))}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        var stored = "Applicant served in QA-20/2" + "…";               // collapsed, truncated inside the withheld span
        var q = d.QuotableExcerpt(1, stored)!;
        Assert.DoesNotContain("QA-20", q);
        Assert.StartsWith("Applicant served in [passage withheld:", q);
        Assert.EndsWith("…", q);
        Assert.Equal("…for twelve years.", d.QuotableExcerpt(1, "…for twelve years."));   // unaffected wording kept
    }

    [Fact]
    public void A_located_passage_that_itself_ends_with_an_ellipsis_keeps_its_offset()
    {   // Codex PR 157: the source offset is tried before an ellipsis is read as a truncation mark
        const string first = "Held: the appeal is allowed.…";
        const string t = first + " " + first;
        var d = Doc(t);
        int s = t.LastIndexOf("appeal", StringComparison.Ordinal);
        Parse(Register($"[{Row(s, s + 6, Hex(t))}]")).Apply(new Dictionary<string, DocumentRecord> { [d.DocId] = d });
        Assert.Equal(first, d.QuoteText(1, first, 0));                       // the unrestricted first occurrence
        Assert.DoesNotContain("appeal", d.QuoteText(1, first, first.Length + 1));   // the restricted second one
    }
}
