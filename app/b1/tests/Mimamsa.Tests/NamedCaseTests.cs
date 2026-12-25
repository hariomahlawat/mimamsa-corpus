using Mimamsa.Core.Generation;
using Mimamsa.Core.Research;
using Mimamsa.Core.Research.Agent;
using Mimamsa.Core.Search;
using Xunit;

namespace Mimamsa.Tests;

/// A held judgment that a question names by its parties inside a sentence. Made-up judgments of the test library: Vale v. Lark
/// (two decisions) and Fern v. Wren (one decision, held twice).
public class NamedCaseTests
{
    static readonly SearchIndex Ix = SearchIndex.Build(Syn.Gen);
    static SearchService S(Func<string, bool>? hidden = null) => new(Ix, hidden ?? (_ => false));
    static string[] Found(string q, Func<string, bool>? hidden = null) => S(hidden).NamedCaseOf(q)?.Docs.Select(d => Ix.Docs[d].DocId).Order(StringComparer.Ordinal).ToArray() ?? [];

    [Theory]
    [InlineData("What was decided in Vale v. Lark about notice?")]
    [InlineData("In Vale vs Lark, was notice given?")]
    [InlineData("does vale versus lark help a soldier")]
    [InlineData("What does Ex Sep Vale v Lark & Ors say on notice?")]
    [InlineData("What does Hav 14523B Vale v. Lark say on notice?")]
    public void TheJudgmentIsFoundInsideASentence(string q) => Assert.Equal(["syn-j-allow", "syn-j-lookalike"], Found(q));

    [Fact] public void OneDecisionHeldTwiceCountsOnce() => Assert.Single(Found("Was the plea rejected in Fern v. Wren?"));

    [Theory]
    [InlineData("Sepoy Vale was absent for ten days. What can be done?")]           // a party's name alone may be the officer's own man
    [InlineData("What is better, discharge v. release on medical grounds?")]        // ordinary words
    [InlineData("What was decided in Vale v. Larkspur about notice?")]              // not held
    [InlineData("What was decided in Mohan Vale v. Lark about notice?")]            // another party with the same surname
    [InlineData("What was decided in Vale v. Lark Kumar about notice?")]
    [InlineData("What was decided in Vale v. Lark of Punjab about notice?")]
    [InlineData("v. Lark")] [InlineData("Vale v.")] [InlineData("What is a warrant?")]
    public void NothingIsTakenForANamedJudgment(string q) => Assert.Empty(Found(q));

    [Fact] public void AHiddenJudgmentIsNotFound()
    {
        Assert.Equal(["syn-j-lookalike"], Found("What was decided in Vale v. Lark?", d => d == "syn-j-allow"));
        Assert.Empty(Found("What was decided in Vale v. Lark?", d => d.StartsWith("syn-j-", StringComparison.Ordinal)));
    }

    [Fact] public void OnlyPassagesThatMayBeShownAreOfferedAndTheNamesDoNotChooseThem()
    {
        var s = S(); var named = s.NamedCaseOf("What was decided in Vale v. Lark about notice?")!;
        Assert.DoesNotContain("Vale", named.Rest);
        var all = s.NamedCasePassages(named, 2, _ => true);
        Assert.InRange(all.Count, 1, 2);
        Assert.All(all, x => Assert.StartsWith("syn-j-", x.Passage.DocId));
        Assert.All(all, x => Assert.DoesNotContain("vale", x.Terms));
        Assert.Empty(s.NamedCasePassages(named, 2, _ => false));
        Assert.All(s.NamedCasePassages(named, 2, p => p.DocId == "syn-j-lookalike"), x => Assert.Equal("syn-j-lookalike", x.Passage.DocId));
    }

    static (Passage, EvidenceRole) P(string doc, int n) => (new Passage(doc, "p" + n, n, 0, 4, null, "text"), EvidenceRole.RELEVANT);
    static string[] Order(IEnumerable<(Passage P, EvidenceRole)> shown, params (Passage, EvidenceRole)[] named) =>
        ResearchAgent.NamedJudgmentFirst(shown.ToList(), named.Select(x => x.Item1).ToList(), p => p.DocId.StartsWith('j')).Select(x => x.Item1.DocId + x.Item1.Page).ToArray();

    [Fact] public void TheNamedJudgmentTakesThePlacesOfJudgmentsAndProvisionsStay()
    {
        var shown = new[] { P("act", 1), P("j", 1), P("rule", 2), P("j", 2), P("rule", 3) };
        Assert.Equal(["act1", "jn1", "rule2", "jn2", "rule3"], Order(shown, P("jn", 1), P("jn", 2)));
        Assert.Equal(["act1", "jn1", "rule2", "j1", "rule3"], Order(shown, P("jn", 1)));
        Assert.Equal(["act1", "j2", "rule2", "j1", "rule3"], Order(shown, P("j", 2)));               // already shown: only moved
        Assert.Equal(["act1", "rule2", "jn1"], Order([P("act", 1), P("rule", 2)], P("jn", 1), P("jn", 2)));   // one more at most
        Assert.Equal(["act1", "jn1", "jn2"], Order([P("act", 1), P("j", 1)], P("jn", 1), P("jn", 2)));
        Assert.Equal(["act1", "j1"], Order([P("act", 1), P("j", 1)]));
    }

    [Fact] public void AQuotationIsWidenedToWholeSentencesThatFit()
    {
        const string t = "First one here. The second one is asked for. A third follows. Fourth.";
        int s = t.IndexOf("The second", StringComparison.Ordinal), e = s + "The second one is asked for.".Length;
        string W(int max) => ResearchAgent.Widened(t, s, e, max) is var w ? t[w.start..w.end] : "";
        Assert.Equal("The second one is asked for.", W(30));
        Assert.Equal("The second one is asked for. A third follows.", W(50));
        Assert.Equal(t, W(700));
    }

    [Theory]
    [InlineData("a non-bailable offence", 6, 22, "offence")]        // begins inside "non-bailable"
    [InlineData("the member's right to-", 0, 22, "the member's right to")]
    [InlineData("in 1,000 cases", 0, 5, "in")]
    [InlineData("  whole words ", 0, 14, "whole words")]
    [InlineData("word", 1, 3, "")]
    public void AQuotationBeginsAndEndsWithAWholeWord(string t, int s, int e, string want) =>
        Assert.Equal(want, ClaimVerifier.OnWordBoundary(t, s, e) is var b ? t[b.Start..b.End] : null);
}
