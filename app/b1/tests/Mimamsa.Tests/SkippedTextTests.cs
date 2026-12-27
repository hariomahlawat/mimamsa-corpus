// A rule begins on one page and the quotation lies further down the next: the words between them are quoted too, or their absence is marked.
using Mimamsa.Core.Generation;
using Mimamsa.Core.Research;
using Mimamsa.Core.Research.Agent;
using Xunit;

namespace Mimamsa.Tests;

public class SkippedTextTests
{
    static readonly string Sha = new('a', 64);
    sealed class Leaves(params string[] pages) : IClaimEvidenceSource
    { public SourcePage? Page(string d, string c, int p) => p >= 1 && p <= pages.Length ? new SourcePage(d, c, p, pages[p - 1], true, true, d) : null; }

    const string One = "4. Colours.\nEvery van is green.\n\n5. Loan of vans.";
    const string First = "(1) A van is lent for ninety-six hours at most.\n\n", Second = "(2) The garage allowance is paid to the driver of a lent van.";

    static IReadOnlyList<EvidenceItem> Ask(string two, params string[] found)
    {
        var src = new Leaves(One, two);
        var ps = found.Select((f, i) => { int at = two.IndexOf(f, StringComparison.Ordinal); return new Passage("r-one", "p" + i, 2, at, at + f.Length, null, f); }).ToList();
        var agent = new ResearchAgent((_, _) => ps, d => new AgentDoc(d, Sha, d, "rules", null), new ClaimVerifier(src, new IssuedPackRegistry()), null,
            new AgentOptions { Openings = _ => [("4", "Colours", 1), ("5", "Loan of vans", 1)] }, src);
        return agent.Ask(new RequestContext("resp-1", "user-1", "sess-1", OutputClass.ORIGINAL_SOURCE_RESEARCH), "Who is paid the garage allowance for a lent van?").Evidence;
    }

    [Theory]
    [InlineData("")]
    [InlineData("17\n")]
    public void ASkippedSubRuleIsQuotedWithTheRest(string number)
    {
        var e = Assert.Single(Ask(number + First + Second, Second));
        Assert.Equal(First + Second, e.Text); Assert.Equal(number.Length, e.Start);
        Assert.Equal((1, "5. Loan of vans.", false), (e.Opening!.Page, e.Opening.Text.Trim(), e.OpeningGap));
    }

    [Theory]
    [InlineData("")]
    [InlineData("17\n")]
    [InlineData("- 17 -\n\n")]
    public void OnlyAPageNumberAboveIsNoGap(string number)
    {
        var e = Assert.Single(Ask(number + Second, Second));
        Assert.Equal(Second, e.Text); Assert.False(e.OpeningGap); Assert.Equal(1, e.Opening!.Page);
    }

    [Fact]
    public void ALongTextLeftOutIsMarked()
    {
        var e = Assert.Single(Ask("(1) " + string.Concat(Enumerable.Repeat("A van is lent out. ", 80)) + "\n\n" + Second, Second));
        Assert.Equal(Second, e.Text); Assert.True(e.OpeningGap); Assert.Equal("5. Loan of vans.", e.Opening!.Text.Trim());
    }

    [Fact]
    public void WordsAlreadyShownAboveAreNotRepeatedButMarked()
    {
        const string one = "(1) The garage allowance for a lent van is paid for ninety-six hours at most.\n\n";
        var es = Ask(one + "(1A) A note is kept of every loan.\n\n" + Second, one.Trim(), Second);
        Assert.Equal([one.Trim(), Second], es.Select(e => e.Text)); Assert.Equal([false, true], es.Select(e => e.OpeningGap));
    }

    [Fact]
    public void WordsQuotedWithTheRestAreNotQuotedAgain()
    {   // the skipped words are found as a passage of their own, later in the list (Codex, PR 242)
        var e = Assert.Single(Ask(First + Second, Second, First.Trim()));
        Assert.Equal(First + Second, e.Text);
    }

    [Fact]
    public void APassageHigherUpOnThePageIsNotTakenAsShown()
    {   // it stands in the marked gap: an offset of the page before must not make it count as part of the quotation below it
        const string key = "The garage allowance is not paid while the van is under repair.";
        string gap = string.Concat(Enumerable.Repeat("A van is lent out. ", 40));
        var es = Ask("(1) " + gap + key + " " + gap + "\n\n" + Second, Second, key);
        Assert.Equal(2, es.Count); Assert.Contains(es, e => e.Text == Second && e.OpeningGap); Assert.Contains(es, e => e.Text.Contains(key));
    }

    [Fact]
    public void AQuotationWidenedOverTheEndOfOneRuleNamesTheNextOneToo()
    {   // the skipped words stand in rule 5 alone; the passage found holds the end of rule 5 and the start of rule 6
        const string three = "\n\n6. Garages.\nA garage for a lent van is swept by the driver who is paid the allowance.";
        var e = Assert.Single(Ask(First + Second + three, Second + three));
        Assert.Equal((0, First.Length), (e.Start, e.FoundAt)); Assert.Contains("6. Garages.", e.Text);
        Passage P(string doc, int page, int from, int to) => new(doc, "p", page, from, to, null, "");
        Passage above = P("r-one", 2, 0, First.Length), found = P("r-one", 2, First.Length, First.Length + Second.Length + three.Length);
        (string Number, Passage[] In)[] units = [("5", [above, found]), ("6", [found]), ("7", [P("r-one", 1, 0, 900), P("r-two", 2, 0, 900), P("r-one", 2, e.End, e.End + 90)])];
        var touched = units.Where(u => u.In.Any(e.StartsIn)).Select(u => u.Number).ToList();
        Assert.Equal(["5", "6"], Mimamsa.Web.Api.ProvisionsPrinted(touched, x => x, e.Opening?.Text, e.Text));
    }

    [Fact]
    public void AQuotationThatWasNotWidenedHasNoSecondPlace()
    {
        var e = Assert.Single(Ask(Second, Second));
        Assert.Null(e.FoundAt);
        Assert.False(e.StartsIn(new Passage("r-one", "p", 2, 1, e.End, null, ""))); Assert.True(e.StartsIn(new Passage("r-one", "p", 2, 0, 1, null, "")));
    }

    [Fact]
    public void TheOrderOfThePassagesStays()
    {
        const string three = "\n\n6. Garages.\nThe garage allowance is paid to the owner of a lent van as well.";
        var es = Ask(First + Second + three, Second, three.Trim());
        Assert.Equal(2, es.Count); Assert.Equal(First + Second, es[0].Text); Assert.Contains("to the owner", es[1].Text);
    }

    [Fact]
    public void TheEndOfAnEarlierRuleIsNotJoined()
    {   // the number of a later rule stands above: the quotation belongs to that one
        var e = Assert.Single(Ask("(1) A van is lent for a day.\n\n15. Payments.\n" + Second, Second));
        Assert.Equal(Second, e.Text); Assert.True(e.Opening is null || e.OpeningGap);
    }
}
