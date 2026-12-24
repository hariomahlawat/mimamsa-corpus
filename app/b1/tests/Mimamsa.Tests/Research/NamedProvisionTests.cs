using Mimamsa.Core.Generation;
using Mimamsa.Core.Research;
using Mimamsa.Core.Research.Agent;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;
using Xunit;

namespace Mimamsa.Tests.Research;

/// A question that names a provision is answered with that provision's words, not with the words before it. All texts are made up.
public class NamedProvisionTests
{
    static EvidenceItem Item(int page, int start, int end, string doc = "x", EvidenceRest? rest = null) =>
        new("", doc, new string('0', 64), "The Synthetic Rules", page, start, end, "t", EvidenceRole.RELEVANT, "rules", null) { Rest = rest };
    [Theory] [InlineData(true, "/provision/act%20x/12A")] [InlineData(false, "/d/act%20x?p=7")]      // without the provision view its page has no route
    public void ALinkToAProvisionOpensInEitherSetting(bool view, string link) =>
        Assert.Equal(link, Mimamsa.Web.Api.ProvisionPage(new Mimamsa.Core.Search.ProvisionUnit("act x#s12A", 0, "act x", "The X Act", "s", "12A", "Boards", false, 7, 0, new[] { 0 }, false), view));
    [Fact] public void TheNamedProvisionComesFirstAndNothingElseIsLost()
    {
        var named = Item(3, 300, 900); EvidenceItem before = Item(3, 10, 299), other = Item(9, 0, 50), runsIn = Item(3, 100, 400);
        Assert.Equal([named, before, other, runsIn], ResearchAgent.PutFirst([named], [before, other, runsIn]));
    }
    [Fact] public void WordsItAlreadyShowsAreNotRepeated() =>
        Assert.Single(ResearchAgent.PutFirst([Item(3, 300, 900, rest: new EvidenceRest(4, 0, 200, "t"))], [Item(3, 500, 700), Item(4, 20, 180)]));
    [Fact] public void TheSamePlaceInAnotherDocumentStays() => Assert.Equal(2, ResearchAgent.PutFirst([Item(3, 300, 900)], [Item(3, 500, 700, "y")]).Count);
    [Fact] public void WordsThatOnlyRunOnToAHeadingAreARepeatButAnotherProvisionIsNot()
    {
        var named = Item(3, 0, 10); EvidenceItem X(string t) => Item(3, 0, t.Length) with { Text = t };
        Assert.Single(ResearchAgent.PutFirst([named], [X("15. Medals\nCHAPTER IV\nOF COSTS")]));
        Assert.Equal(2, ResearchAgent.PutFirst([named], [X("15. Medals\n16. Costs are paid.")]).Count);
    }

    [Fact] public void WordsBeyondTheCutOfALongProvisionStay()
    {
        var cut = Item(3, 0, 10) with { Continues = true }; EvidenceItem X(string t) => Item(3, 0, t.Length) with { Text = t };
        Assert.Equal(2, ResearchAgent.PutFirst([cut], [X("15. Medals are sent to the next of kin by post.")]).Count);
        Assert.Single(ResearchAgent.PutFirst([cut], [X("15. Medals:-\n\n")]));
        Assert.Single(ResearchAgent.PutFirst([cut], [Item(3, 2, 9)]));
        var rest = new EvidenceRest(4, 0, 200, "t");      // the same for what the item shows overleaf
        Assert.Equal(2, ResearchAgent.PutFirst([cut], [Item(3, 2, 9, rest: rest)]).Count);
        Assert.Single(ResearchAgent.PutFirst([Item(3, 0, 10, rest: rest)], [Item(3, 2, 9, rest: new EvidenceRest(4, 0, 150, "t"))]));
    }

    [Fact] public void TheNamedProvisionIsVerifiedFirstAndItsWordsAreCountedOnce()
    {
        ProposedUnit U(string id, int page, int s, int e, string doc = "x") => new(id, UnitKind.SOURCE_QUOTATION, "t", new QuoteAnchor(doc, new string('0', 64), page, s, e));
        var (sent, within) = ResearchAgent.NamedFirst([U("n0", 3, 300, 900), U("n0+", 4, 0, 200)], [U("q0", 3, 500, 700), U("q1", 3, 100, 400), U("q2", 4, 20, 180), U("q3", 3, 500, 700, "y")]);
        Assert.Equal(["n0", "n0+", "q1", "q3"], sent.Select(u => u.Id));
        Assert.Equal(("n0", "n0+", 2), (within["q0"], within["q2"], within.Count));
    }

    [Theory]
    [InlineData("sections 38 and 39 of the X Act", "section 38 and section 39 of the X Act")]
    [InlineData("Rules 22, 23(1) and 24 of the X Rules", "Rule 22 and Rule 23(1) and Rule 24 of the X Rules")]
    [InlineData("section 38 and 39 of the X Act", "section 38 and section 39 of the X Act")]
    [InlineData("section 39 and 14 days in custody", "section 39 and 14 days in custody")]
    [InlineData("the X Rules 1954 and 2008", "the X Rules 1954 and 2008")]
    [InlineData("section 39 of the X Act", "section 39 of the X Act")]
    [InlineData("What does DSR 364 say?", "What does DSR para 364 say?")]
    [InlineData("DSR 1987 para 364", "DSR 1987 para 364")]
    public void EachNumberOfAListIsAReference(string question, string read) => Assert.Equal(read, ProvisionReferences.EachNumbered(question));

    [Fact] public void TwoNamedProvisionsKeepTheirOrder()
    {
        EvidenceItem a = Item(5, 0, 90), b = Item(2, 0, 90);
        Assert.Equal([a, b], ResearchAgent.PutFirst([a, b], []));
    }

    [Fact] public void TheQuotationEndsWithTheProvisionOrAtASentence()
    {
        var page = "15. Medals. The medals go to the next of kin. They are sent by post.\n16. Costs. The costs are paid.";
        int end = page.IndexOf("\n16.");
        Assert.Equal((end, false), ResearchAgent.EndWithin(page, 0, end, false, 700)); Assert.Equal((end, true), ResearchAgent.EndWithin(page, 0, end, true, 700));
        var (cut, more) = ResearchAgent.EndWithin(page, 0, end, false, 50); Assert.True(more); Assert.EndsWith("next of kin.", page[..cut]);
    }

    [Fact] public void ADashAtTheFootOfThePageIsLeftOut()
    {
        const string page = "15. Medals. No proceedings shall lie before the board:-\n\n";
        var (end, more) = ResearchAgent.EndWithin(page, 0, page.Length, true, 700);
        Assert.True(more); Assert.EndsWith("the board:", page[..end]);
    }

    [Fact] public void TheNextPageIsReadToTheProvisionsOwnEnd()
    {
        const string leaf = "12\n(2) The medals are sent by post.\n90.\nSwearing of the clerk. The clerk is sworn.";
        int end = leaf.IndexOf("90.");
        var (a, b, more) = ResearchAgent.RestTo(leaf, end, 700)!.Value;
        Assert.Equal("(2) The medals are sent by post.", leaf[a..b]); Assert.False(more);
        Assert.True(ResearchAgent.RestTo(leaf, null, 700)!.Value.more);          // it goes on beyond this page
        var none = ResearchAgent.RestTo("12\n90.\nSwearing", 3, 700)!.Value;       // nothing of it stands here
        Assert.True(none.start == none.end && !none.more);
    }

    [Fact] public void TheNextHeadingIsNotPartOfIt()
    {
        static string? Rest(string leaf, bool open = false) => ResearchAgent.RestTo(leaf, leaf.Length, 700, open) is { } r ? leaf[r.start..r.end] : null;
        Assert.Equal("and is liable to a fine.", Rest("and is liable to a fine.\n\nCHAPTER XII\n\nOF CLERKS\n"));
        Assert.Equal("", Rest("CHAPTER V\n\nOF CLERKS\n"));
        Assert.Equal("ARMY HQ.", Rest("ARMY HQ.\n", open: true));               // the end of a sentence begun on the page before
        Assert.Equal("sent by the\nARMY HQ", Rest("sent by the\nARMY HQ\n"));
    }

    [Fact] public void ItsPlaceOnThePageComesFromTheSplit()
    {
        var d = new DocumentRecord { DocId = "x", DocType = "act", Title = "The Synthetic Act, 2020", Language = "en", CopySha = new string('0', 64), Completeness = "COMPLETE",
            QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        string Page(int from) => string.Concat(Enumerable.Range(from, 6).Select(n => $"{n}. Matter of kind {n}.\u2014The board shall keep a register of the matter.\n"));
        d.Pages[1] = new PageText(1, Page(1), "pdf_text", false, null); d.Pages[2] = new PageText(2, Page(7), "pdf_text", false, null);
        ProvisionUnit U(int n, int page) => new($"x#s{n}", 0, "x", "The Synthetic Act, 2020", "s", n.ToString(), "Matter of kind " + n, false, page, 0, [0], false);
        var (s, e, over, _) = ProvisionRemainder.OnItsPage(d, U(9, 2))!.Value;
        Assert.Equal("9. Matter of kind 9.\u2014The board shall keep a register of the matter.", d.Pages[2].Text[s..e].Trim()); Assert.False(over);
        Assert.Null(ProvisionRemainder.OnItsPage(d, U(9, 1)));
    }
}
