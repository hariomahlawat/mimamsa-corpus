// Owner, 24 Dec 2026: the 2023 Entitlement Rules are quoted in evaluation builds page by page, once a page's text has passed the
// independent check. Production admission is unchanged.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;

namespace Mimamsa.Tests;

public class QuotationPolicyVerifiedPagesTests
{
    static readonly string Copy = new('a', 64), Text = new('b', 64);
    const string Notice = "AI transcription, checked only by AI. No person has checked this page's text against the original page image.";

    static DocumentRecord Doc(string? text = null)
    {
        var d = new DocumentRecord
        {
            DocId = "rules-x", DocType = "rules", CopySha = Copy, Provenance = new JsonObject(), Restriction = new JsonObject(), FieldOrigin = new JsonObject(),
            StatusAxes = new JsonObject(), Completeness = "NOT_CHECKED", DerivativeId = "rules-x@ocr/1", DerivativeTextSha = text ?? Text,
            DerivativeQuotingPermitted = false, TextBinding = "NOT_C16_GOVERNED",
        };
        for (int p = 1; p <= 4; p++) d.Pages[p] = new PageText(p, $"Page {p} text.", "ocr", false, null);
        return d;
    }

    static QuotationPolicy Parse(string pages, string notices = "[2,3,4]", string? basis = null, string restrictions = "[]")
    {
        var b = Encoding.UTF8.GetBytes($$"""
            {"format":"mimamsa-quotation-policy/1","owner_decision":"2026-12-24","page_restrictions":{{restrictions}},
             "document_authorisations":[{"doc_id":"rules-x","sha256":"{{Copy}}","basis":"{{basis ?? QuotationPolicy.VerifiedPagesBasis}}","evidence":"test"{{pages}}}],
             "page_notices":[{"doc_id":"rules-x","sha256":"{{Copy}}","pages":{{notices}},"notice":"{{Notice}}","evidence":"test"}]}
            """);
        return QuotationPolicy.Parse(b, Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant());
    }
    static readonly string Pin = $",\"derivative_text_sha256\":\"{Text}\"";
    static Dictionary<string, DocumentRecord> Lib(DocumentRecord d) => new() { [d.DocId] = d };

    [Fact]
    public void Only_the_named_pages_open_and_only_with_a_notice()
    {
        var d = Doc(); Assert.False(d.PageQuotable(2));
        var o = Parse(Pin + ",\"verified_pages\":[1,2]").Apply(Lib(d), evaluation: true);
        Assert.Equal(1, o.Authorised); Assert.Empty(o.NotApplied);
        Assert.True(d.PageQuotable(2));
        Assert.False(d.PageQuotable(1));      // named, but no notice on it
        Assert.False(d.PageQuotable(3)); Assert.False(d.PageQuotable(4));
        Assert.False(d.PagesQuotable([2, 3]));      // a passage that runs on to an unchecked page
        Assert.Equal([Notice], d.NoticesFor([2]));
    }

    [Fact]
    public void A_register_bound_to_a_signed_release_opens_nothing()
    {
        var d = Doc();
        var o = Parse(Pin + ",\"verified_pages\":[2]").Apply(Lib(d));
        Assert.Equal(["rules-x: EVALUATION_BUILDS_ONLY"], o.NotApplied);
        Assert.Equal(0, o.Authorised); Assert.False(d.PageQuotable(2));
    }

    [Fact]
    public void Another_text_or_a_page_that_does_not_exist_opens_nothing()
    {
        var d = Doc(new string('c', 64));
        Assert.Equal(["rules-x: QUALIFIED_TEXT_DIFFERS"], Parse(Pin + ",\"verified_pages\":[2]").Apply(Lib(d), true).NotApplied);
        Assert.False(d.PageQuotable(2));
        d = Doc();
        Assert.Equal(["rules-x p9: NO_SUCH_PAGE"], Parse(Pin + ",\"verified_pages\":[2,9]").Apply(Lib(d), true).NotApplied);
        Assert.False(d.PageQuotable(2));
    }

    [Fact]
    public void A_recorded_defect_still_withholds_a_checked_page()
    {
        var d = Doc();
        Parse(Pin + ",\"verified_pages\":[2,3]", restrictions: $$"""[{"doc_id":"rules-x","sha256":"{{Copy}}","page":3,"reason":"TABLE_STRUCTURE_LOST","evidence":"test"}]""").Apply(Lib(d), true);
        Assert.True(d.PageQuotable(2)); Assert.False(d.PageQuotable(3));
    }

    [Fact]
    public void Badly_formed_entries_are_refused()
    {
        foreach (var bad in new[] { Pin, ",\"verified_pages\":[2]", Pin + ",\"verified_pages\":[]", Pin + ",\"verified_pages\":[2,2]", Pin + ",\"verified_pages\":[0]", Pin + ",\"verified_pages\":\"all\"" })
            Assert.Contains("QUOTATION_POLICY_INVALID", Assert.Throws<InvalidOperationException>(() => Parse(bad)).Message);
        Assert.Contains("verified_pages", Assert.Throws<InvalidOperationException>(() => Parse(Pin + ",\"verified_pages\":[2]", basis: "OWNER_2026-12-19_PD-QUAL-ER2008")).Message);
    }
}
