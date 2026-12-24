using Mimamsa.Core.Generation;
using Mimamsa.Core.Research.Agent;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;
using Xunit;

namespace Mimamsa.Tests.Research;

/// A question that names a provision is answered with that provision's words, not with the words before it. All texts are made up.
public class NamedProvisionTests
{
    static readonly (int, int, bool) Fifteen = (300, 900, false);
    [Fact] public void WordsBeforeTheProvisionAskedForGiveWayToIt() => Assert.Equal(Fifteen, ResearchAgent.NamedOutside([Fifteen], 0, 1000, 10, 299));
    [Fact] public void WordsInsideItStay() => Assert.Null(ResearchAgent.NamedOutside([Fifteen], 0, 1000, 500, 700));
    [Fact] public void AQuotationThatRunsWellIntoItStays() => Assert.Null(ResearchAgent.NamedOutside([Fifteen], 0, 1000, 100, 520));
    [Fact] public void AQuotationThatOnlyTouchesItDoesNot() => Assert.Equal(Fifteen, ResearchAgent.NamedOutside([Fifteen], 0, 1000, 100, 320));
    [Fact] public void AShortProvisionQuotedWholeStays() => Assert.Null(ResearchAgent.NamedOutside([(300, 360, false)], 0, 1000, 100, 360));
    [Fact] public void OnlyThePassageThatHoldsItsBeginningIsMoved() => Assert.Null(ResearchAgent.NamedOutside([Fifteen], 400, 1000, 950, 990));
    [Fact] public void NothingNamedNothingMoves() => Assert.Null(ResearchAgent.NamedOutside([], 0, 1000, 10, 299));

    [Fact] public void TheQuotationEndsWithTheProvisionOrAtASentence()
    {
        var page = "15. Medals. The medals go to the next of kin. They are sent by post.\n16. Costs. The costs are paid.";
        int end = page.IndexOf("\n16.");
        Assert.Equal((end, false), ResearchAgent.EndWithin(page, 0, end, false, 700)); Assert.Equal((end, true), ResearchAgent.EndWithin(page, 0, end, true, 700));
        var (cut, more) = ResearchAgent.EndWithin(page, 0, end, false, 50); Assert.True(more); Assert.EndsWith("next of kin.", page[..cut]);
    }

    [Fact] public void ItsPlaceOnThePageComesFromTheSplit()
    {
        var d = new DocumentRecord { DocId = "x", DocType = "act", Title = "The Synthetic Act, 2020", Language = "en", CopySha = new string('0', 64), Completeness = "COMPLETE",
            QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        string Page(int from) => string.Concat(Enumerable.Range(from, 6).Select(n => $"{n}. Matter of kind {n}.\u2014The board shall keep a register of the matter.\n"));
        d.Pages[1] = new PageText(1, Page(1), "pdf_text", false, null); d.Pages[2] = new PageText(2, Page(7), "pdf_text", false, null);
        ProvisionUnit U(int n, int page) => new($"x#s{n}", 0, "x", "The Synthetic Act, 2020", "s", n.ToString(), "Matter of kind " + n, false, page, 0, [0], false);
        var (s, e, over) = ProvisionRemainder.OnItsPage(d, U(9, 2))!.Value;
        Assert.Equal("9. Matter of kind 9.\u2014The board shall keep a register of the matter.", d.Pages[2].Text[s..e].Trim()); Assert.False(over);
        Assert.Null(ProvisionRemainder.OnItsPage(d, U(9, 1)));
    }
}
