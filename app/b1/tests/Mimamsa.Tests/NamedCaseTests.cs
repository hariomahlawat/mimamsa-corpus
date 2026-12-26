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
    [InlineData("does vale versus lark decide on notice")]
    [InlineData("What does Ex Sep Vale v Lark & Ors say on notice?")]
    [InlineData("Notice Vale v. Lark")] [InlineData("What do Vale v. Lark and Kumar v. State say on notice?")] [InlineData("What do Vale v. Lark and Rule 14 say on notice?")]
    [InlineData("What do the Army Act and Vale v. Lark say on notice?")]
    [InlineData("What was decided in Vale v. Lark and what was held?")]
    [InlineData("what was decided in vale v. lark and what was held?")]
    [InlineData("What was decided in Vale v. Lark & Ors.?")]
    [InlineData("what was decided in vale v. lark & ors")]
    [InlineData("What was decided in vale v. lark and another?")]
    [InlineData("What was decided in Vale v. Lark and was he taken back?")]
    [InlineData("what was decided in vale v. lark and was he taken back")]
    [InlineData("what was decided in vale v. lark and why")]
    [InlineData("Tell me about notice and Vale v. Lark")] [InlineData("What does Vale v. Lark and others say on notice?")] [InlineData("notice vale v. lark notice")] [InlineData("Vale v. Lark: was notice given?")] [InlineData("what was decided in vale v. lark about notice?")]
    [InlineData("What does Hav 14523B Vale v. Lark say on notice?")]
    public void TheJudgmentIsFoundInsideASentence(string q) => Assert.Equal(["syn-j-allow", "syn-j-lookalike"], Found(q));

    [Fact] public void OneDecisionHeldTwiceCountsOnce() => Assert.Single(Found("Was the plea rejected in Fern v. Wren?"));

    [Theory]
    [InlineData("Sepoy Vale was absent for ten days. What can be done?")]           // a party's name alone may be the officer's own man
    [InlineData("What is better, discharge v. release on medical grounds?")]        // ordinary words
    [InlineData("What was decided in Vale v. Larkspur about notice?")]              // not held
    [InlineData("What was decided in Mohan Vale v. Lark about notice?")]            // another party with the same surname
    [InlineData("Mohan Vale v. Lark")] [InlineData("Mohan Vale v. Lark: was notice given?")]   // the same at the start of the question
    [InlineData("What was decided in mohan vale v. lark?")] [InlineData("What was decided in vale v. lark kumar?")]
    [InlineData("What was decided in Vale v. Lark and Kumar?")] [InlineData("What was decided in vale v. lark & kumar?")] [InlineData("What was decided in Kumar and Vale v. Lark?")]                         // and in small letters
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

    [Theory]
    [InlineData("MOHAN DEEP", "UNION OF INDIA & ORS.", 3)]
    [InlineData("NO 2498272N EX SEP MOHAN DEEP", "UNION OF INDIA AND ANR", 3)]       // a service number and a rank before the name
    [InlineData("MOHAN DEEP ETC.", "UNION OF INDIA ETC.", 3)]                         // an ending of the cause title
    [InlineData("Late Hav MOHAN DEEP (Retd), VSM", "UNION OF INDIA", 3)]
    [InlineData("UNION OF INDIA", "EX NK MOHAN DEEP", 2)]                             // the later appeal of the other party
    [InlineData("MOHAN DEEP SINGH", "UNION OF INDIA", 0)]                             // another person
    public void RecordedNamesAreComparedWithoutNumbersRanksAndEndings(string pet, string res, int want)
    {
        var d = new DocumentRecord { DocId = "j", DocType = "judgment", Title = "t", Judicial = new(null, null, [], null, [], pet, res, []), CopySha = new string('0', 64),
                                     Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        var r = new Mimamsa.Core.Legal.LegalIdentifierResolver([d], [new HashSet<string>()]);
        Assert.Equal(want, r.PartyExactness(0, ["Mohan", "Deep", "v.", "Union", "of", "India"], SearchService.NoName));
    }

    static Mimamsa.Core.Legal.LegalIdentifierResolver Held(params (string Pet, string Res)[] cases) => new(cases.Select((c, i) => new DocumentRecord
    {
        DocId = "j" + i, DocType = "judgment", Title = "t", Judicial = new(null, null, [], null, [], c.Pet, c.Res, []), CopySha = new string('0', 64),
        Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new(),
    }).ToList(), cases.Select(_ => new HashSet<string>()).ToList());

    [Theory]
    [InlineData("UOI AND ORS.", "Mohan Deep v. Union of India", true)]
    [InlineData("U.O.I. & ANR", "Mohan Deep v Union of India", true)]
    [InlineData("U O I", "Mohan Deep v Union of India", true)]
    [InlineData("UNION OF INDIA", "Mohan Deep vs UOI", true)]
    [InlineData("UNION OF INDIA", "Mohan Deep vs U.O.I.", true)]
    [InlineData("UOI", "Mohan Deep vs UOI", true)]
    [InlineData("STATE OF PUNJAB", "Mohan Deep v UOI", false)]
    [InlineData("LUOI KAR", "Mohan Deep v Union of India", false)]           // whole words only
    public void UoiIsReadAsUnionOfIndia(string recorded, string typed, bool found)
    {
        var r = Held(("MOHAN DEEP", recorded)); var w = typed.Split(' ');
        Assert.Equal(found, r.ResolveCaseName(w) is { Count: 1 });
        if (found) Assert.Equal(3, r.PartyExactness(0, w));
    }

    [Theory]
    [InlineData("MOHAN DEEP", "U.O.I.TH.MIN.OF DEFENCE AND ORS", "Mohan Deep v. Union of India", true)]
    [InlineData("MOHAN DEEP", "UNION OF INDIA THRU. ITS SECY.", "Mohan Deep v UOI", true)]
    [InlineData("MOHAN DEEP", "UNION OF INDIA", "Mohan Deep v Union of India through Secretary, Ministry of Defence", true)]
    [InlineData("MOHAN DEEP THROUGH HIS WIFE ANITA DEEP", "UNION OF INDIA", "Mohan Deep v Union of India", true)]
    [InlineData("Ex-Sep Th Mohan Deep", "UNION OF INDIA", "Ex-Sep Th Mohan Deep v Union of India", true)]     // here Th is part of a name
    [InlineData("Ex-Sep Th Mohan Deep", "UNION OF INDIA", "Mohan Deep v Union of India", false)]
    [InlineData("MOHAN DEEP OF 14 TH BATTALION", "UNION OF INDIA", "Mohan Deep of 14 TH Battalion v Union of India", false)]
    public void WhatFollowsThroughIsNotPartOfTheName(string pet, string res, string typed, bool same)
    {
        var r = Held((pet, res)); var w = typed.Split(' ');
        Assert.Equal(same, r.PartyExactness(0, w, SearchService.NoName) == 3 && r.ResolveCaseName(w) is { Count: 1 });
    }

    [Theory]
    [InlineData("IC-12345X COL MOHAN DEEP")]
    [InlineData("MOHAN DEEP IC 12345 X")]
    [InlineData("No. 1234567K Ex Sep Mohan Deep")]
    [InlineData("NO1234567-K SEP MOHAN DEEP")]
    [InlineData("123456 N EX SGT MOHAN DEEP")]
    [InlineData("SERVICE NO. SS-12345W CAPT. MOHAN DEEP (RETD)")]
    [InlineData("NO. JC-123456M SUB MAJ MOHAN DEEP")]
    [InlineData("MOHAN DEEP (123456-H)")]
    [InlineData("NO 01234567 A EX HAV SH MOHAN DEEP AND ANOTHER")]
    [InlineData("SH. MOHAN DEEP")] [InlineData("Smti Mohan Deep")]
    public void AServiceNumberIsNotPartOfTheName(string recorded)
    {
        var r = Held((recorded, "UNION OF INDIA"));
        Assert.Equal(3, r.PartyExactness(0, "Mohan Deep v Union of India".Split(' '), SearchService.NoName));
        Assert.NotEqual(3, r.PartyExactness(0, "Mohan Kiran v Union of India".Split(' '), SearchService.NoName));
    }

    [Theory]
    [InlineData("123456 R MOHAN", "R Mohan v Union of India", true)]                 // an initial, not a letter of the number
    [InlineData("123456 R MOHAN", "K Mohan v Union of India", false)]
    [InlineData("K MOHAN 123456-K", "K Mohan v Union of India", true)]
    [InlineData("OA-1234567 MOHAN DEEP", "Mohan Deep v Union of India", false)]       // a case number is none
    public void OnlyTheLettersOfTheNumberGo(string recorded, string typed, bool same) =>
        Assert.Equal(same, Held((recorded, "UNION OF INDIA")).PartyExactness(0, typed.Split(' '), SearchService.NoName) == 3);

    [Theory]
    [InlineData("Ex Sgt Mohan Deep 123456 v Union of India", "Ex Sgt Mohan Deep   v Union of India")]
    [InlineData("In 2019 a man of 34 years", "In   a man of 34 years")]
    [InlineData("14 TH BATTALION", "14 TH BATTALION")]
    public void TheVersusAndShortNumbersStay(string s, string left) =>
        Assert.Equal(left.Split(' ', StringSplitOptions.RemoveEmptyEntries), Mimamsa.Core.Legal.LegalIdentifierResolver.WithoutServiceNumber(s).Split(' ', StringSplitOptions.RemoveEmptyEntries));

    [Theory]
    [InlineData("Mohan Deep v Union of India & Ors.")] [InlineData("Mohan Deep v. Union of India and others")] [InlineData("Mohan Deep & Anr v Union of India and another")]
    [InlineData("Ex Sepoy Mohan Deep 123456 v Union of India & Ors")] [InlineData("Mohan Deep v Union of India")]
    public void OrsDoesNotChooseAnotherMansCase(string typed)
    {   // the case meant is recorded with "AND OTHERS"; only the other man's prints "ORS"
        var r = Held(("EX SEPOY MOHAN DEEP", "UNION OF INDIA AND OTHERS"), ("MOHAN DEEP KIRAN", "UNION OF INDIA & ORS."));
        var name = SearchService.TypedName(typed.Split(' '));
        Assert.Contains(0, r.ResolveCaseName(name)!.Docs);
        Assert.True(r.PartyExactness(0, name, SearchService.NoName) == 3 && r.PartyExactness(1, name, SearchService.NoName) < 2);
    }

    /// Sixty judgments share each word of "Mohan Deep", so neither word is uncommon among parties.
    static Mimamsa.Core.Legal.LegalIdentifierResolver Common(params (string Pet, string Res)[] cases) =>
        Held([.. cases, .. Enumerable.Range(0, 60).Select(i => ($"MOHAN X{(char)('A' + i % 26)}{(char)('A' + i / 26)}Q DEEP", "UNION OF INDIA"))]);

    [Theory]
    [InlineData("Mohan Deep v Union of India", new[] { 0, 1 })]              // the whole name, with number, rank and ending left out; either order
    [InlineData("Union of India v Mohan Deep", new[] { 0, 1 })]
    [InlineData("Mohan Deep v State of Punjab", new int[0])]                 // the other side is not that party
    [InlineData("Deep v Union of India", new int[0])]                        // part of a name only
    [InlineData("Mohan Deep v Kiran", new[] { 4 })]
    [InlineData("Mohan Deep v Lark", new int[0])]                            // of two names both must be whole
    public void ANameOfCommonWordsCountsWhereItIsAPartysWholeName(string typed, int[] want)
    {
        var r = Common(("NO 1234567K EX SEP MOHAN DEEP (RETD)", "UNION OF INDIA & ORS"), ("UNION OF INDIA", "MOHAN DEEP"), ("MOHAN DEEP KIRAN", "UNION OF INDIA"),
                       ("MOHAN DEEP", "KIRAN LARK"), ("MOHAN DEEP", "KIRAN"));
        if (typed.Contains("Mohan Deep") && typed.Contains("India")) Assert.Null(r.ResolveCaseName(typed.Split(' ')));   // the search leaves such names alone
        Assert.Equal(want, r.ResolveWholeNames(typed.Split(' '), null, SearchService.NoName).Order());
    }

    [Theory]
    [InlineData("What was decided in Mohan Deep v. Union of India about notice?", true)]
    [InlineData("Mohan Deep v Union of India", true)]
    [InlineData("What was decided in Mohan Deep v. State of Punjab about notice?", false)]     // not held
    [InlineData("Sepoy Mohan Deep was absent for ten days. What can be done?", false)]
    public void AJudgmentTheReplyNamesIsNeverInTheClosedBlock(string question, bool named)
    {   // the search leaves a name of common words alone; the reply finds it, and both must agree on where the judgment stands
        var ix = SearchIndex.Build(Syn.Gen);
        typeof(SearchIndex).GetProperty(nameof(SearchIndex.Resolver))!.SetValue(ix, Common(("NO 1234567K EX SEP MOHAN DEEP (RETD)", "UNION OF INDIA & ORS")));
        ((List<DocumentRecord>)ix.Docs).AddRange(Enumerable.Repeat(ix.Docs[0], 61));      // a document for each made-up pair of parties
        var s = new SearchService(ix, _ => false);
        Assert.Null(ix.Resolver.ResolveCaseName("Mohan Deep v Union of India".Split(' ')));
        Assert.Equal(named, s.NamedCaseOf(question) is not null);
        Assert.Equal(named, s.NamesCase(question));
    }

    [Fact] public void AHiddenJudgmentWithACommonNameIsNotFound() =>
        Assert.Empty(Common(("MOHAN DEEP", "UNION OF INDIA")).ResolveWholeNames("Mohan Deep v Union of India".Split(' '), d => d == 0, SearchService.NoName));

    [Theory]
    [InlineData("Mohan Deep v Union of India", true)] [InlineData("Mohan Deep v. UOI", true)] [InlineData("Union of India v Mohan Deep", false)] [InlineData("Mohan Deep", false)]
    public void TheTypedOrderOfThePartiesIsKnown(string typed, bool want) =>
        Assert.Equal(want, Held(("NO 1234567K SPR LARKON MOHAN DEEP", "UNION OF INDIA AND OTHERS")).InTypedOrder(0, typed.Split(' ')));

    [Fact] public void ThAfterANumberIsKeptWhole()
    {
        var r = Held(("MOHAN DEEP OF 14 TH BATTALION", "UNION OF INDIA"));
        Assert.Equal(1, r.PartyTerms["battalion"]);
        Assert.Equal(1, r.ResolveCaseName("Deep Battalion v Union of India".Split(' '))!.Count);                   // the word still belongs to the party
        Assert.Null(Held(("MOHAN DEEP THROUGH BATTALION", "UNION OF INDIA")).ResolveCaseName("Mohan Kiran v Union of India".Split(' ')));
    }

    [Fact] public void ReadingUoiNeverTakesAwayWhatWasPinnedBefore()
    {   // two judgments print the words typed; with the four that print UOI there would be too many to pin
        var r = Held(("MOHAN DEEP", "UNION OF INDIA"), ("MOHAN DEEP", "UNION OF INDIA AND ORS"), ("MOHAN DEEP", "UOI"), ("MOHAN DEEP", "UOI"), ("MOHAN DEEP", "UOI"), ("MOHAN DEEP", "UOI"));
        Assert.Equal([0, 1], r.ResolveCaseName("Mohan Deep v Union of India".Split(' '))!.Docs.Order());
        Assert.Equal([2, 3, 4, 5], r.ResolveCaseName("Mohan Deep v UOI".Split(' '))!.Docs.Order());
    }

    [Fact] public void OfSeveralJudgmentsWithTheseParties_TheFirstTwoAreEachShown()
    {
        var s = S(); var named = s.NamedCaseOf("What was decided in Vale v. Lark about notice?")!;
        Assert.Equal((2, 2), (named.Docs.Count, named.Best));
        var three = s.NamedCasePassages(named, 3, _ => true);
        Assert.Equal(2, three.Take(2).Select(x => x.Passage.DocId).Distinct().Count());
        // in the other order the parties are the same; the judgments are found all the same
        Assert.Equal(2, s.NamedCaseOf("What was decided in Lark v. Vale about notice?")!.Docs.Count);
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
