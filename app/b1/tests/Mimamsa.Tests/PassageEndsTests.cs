using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;

namespace Mimamsa.Tests;

/// What a quoted passage leaves out is given back from the held page, word for word. All texts here are made up.
public class PassageEndsTests
{
    const string Filler = "The register is kept in the form printed in the schedule and is open to the officer who keeps it at the office. ";
    static DocumentRecord Doc(string type, params string[] pages)
    {
        var d = new DocumentRecord { DocId = "x", DocType = type, Title = "The Synthetic Act, 2020", Language = "en", CopySha = new string('0', 64), Completeness = "COMPLETE",
            QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int i = 0; i < pages.Length; i++) d.Pages[i + 1] = new PageText(i + 1, pages[i], "pdf_text", false, null);
        return d;
    }
    static ProvisionUnit One => new("x#s1", 0, "x", "The Synthetic Act, 2020", "s", "1", "Appeals", false, 1, 0, new[] { 0 }, false);
    static PassageEnd? After(DocumentRecord d, string words, int page = 1) => PassageEnds.OfProvision(d, One, page, d.Pages[page].Text.IndexOf(words, StringComparison.Ordinal) + words.Length);
    static void Exact(DocumentRecord d, PassageEnd e) =>
        Assert.All(e.Completes.Concat(e.Conditions.SelectMany(c => c)), p => Assert.Equal(d.Pages[p.Page].Text[p.Start..p.End], p.Text));

    [Fact] public void ALaterTimeLimitAndProvisoAreGivenAcrossThePageAndTheRestIsNot()
    {
        var d = Doc("act", "1. Appeals.—(1) An appeal lies to the board. " + string.Concat(Enumerable.Repeat(Filler, 8)) + "\n(2) Every appeal shall be made within thirty\n",
            "days of the order:\nProvided that the board may admit a late appeal for good reason.\n(3) The board sits in the town hall.\n\n2. Payment of fees.—A fee is payable unless it is waived.\n");
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e);
        Assert.False(e.Whole); Assert.Empty(e.Completes); Assert.Equal(0, e.NotShown);
        Assert.Equal(["(2) Every appeal shall be made within thirty", "days of the order:"], e.Conditions[0].Select(p => p.Text));
        Assert.Equal([1, 2], e.Conditions[0].Select(p => p.Page));
        Assert.StartsWith("Provided that", e.Conditions[1][0].Text);
        Assert.Equal(2, e.Conditions.Count);                                          // neither the filler, nor sub-section (3), nor the next section's condition
        Assert.Equal(["within thirty days"], e.TimeLimits);
    }

    [Fact] public void AShortRestIsGivenWholeAndAnEndedProvisionGivesNothing()
    {
        var d = Doc("act", "1. Appeals.—An appeal lies to the board. It is heard in public on a day fixed by the board.\nCHAPTER II\nOF FEES\n\n2. Payment of fees.—A fee is payable.\n");
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e); Assert.True(e.Whole); Assert.Equal("It is heard in public on a day fixed by the board.", Assert.Single(e.Completes).Text);
        Assert.Null(After(d, "fixed by the board."));
    }

    [Fact] public void TimeLeftOutOfAPeriodIsACondition()
    {
        var d = Doc("act", "1. Appeals.—An appeal lies to the board. " + string.Concat(Enumerable.Repeat(Filler, 8)) + "\n(3) In computing the time mentioned above, any time spent in hospital shall be excluded.\n\n2. Payment of fees.—A fee is payable.\n");
        Assert.StartsWith("(3) In computing", Assert.Single(After(d, "An appeal lies to the board.")!.Conditions)[0].Text);
    }

    [Fact] public void ABrokenSentenceIsFinishedAndAnAbbreviationIsNotItsEnd()
    {
        var d = Doc("judgment", "He was sent home on leave from the unit under Rule No. 7 of the Rules. The next sentence stands apart.");
        var e = PassageEnds.OfSentence(d, 1, d.Pages[1].Text.IndexOf(" from the unit", StringComparison.Ordinal))!;
        Exact(d, e); Assert.Equal("from the unit under Rule No. 7 of the Rules.", Assert.Single(e.Completes).Text);
        Assert.Null(PassageEnds.OfSentence(d, 1, d.Pages[1].Text.IndexOf(" The next", StringComparison.Ordinal)));
    }

    [Fact] public void AConditionOnAPageNotForQuotationIsCountedAndNeverShown()
    {
        var d = Doc("act", "1. Appeals.—An appeal lies to the board. " + string.Concat(Enumerable.Repeat(Filler, 8)) + "\n", "(2) No appeal lies after ninety days unless the board allows it.\n\n2. Payment of fees.—A fee is payable.\n");
        d.RestrictedPages[2] = new PageRestriction("TEXT_DEFECT", "e");
        var e = After(d, "An appeal lies to the board.")!;
        Assert.Empty(e.Conditions); Assert.Equal(1, e.NotShown); Assert.Empty(e.TimeLimits);
    }

    [Fact] public void AnAmendmentFootnoteIsNotPartOfTheProvision()
    {
        var d = Doc("act", "1. Appeals.—An appeal lies to the board.\n1. Subs. by Act 9 of 2021, s. 4, for \"within ten days, unless the board allows\" (w.e.f. 1-1-2021).\n", "2. Payment of fees.—A fee is payable.\n");
        Assert.Null(After(d, "An appeal lies to the board."));
    }

    [Fact] public void RunningTitlesAndALaterProvisionTheSplitterMissedAreLeftOut()
    {
        string[] pages = ["12. Appeals.\u2014An appeal lies to the board and", "the board hears it in the town hall.\n14. (a) No fee is payable unless the board says so.\n", "Third.\n", "Fourth.\n", "Fifth.\n"];
        var d = Doc("act", pages.Select((x, i) => $"{i + 30}\n \nSynthetic Rules, Part II\n \n" + x).ToArray());
        var seg = new ProvisionUnit("x#s12", 0, "x", "x", "s", "12", "Appeals", false, 1, 0, new[] { 0 }, false);
        Assert.Null(PassageEnds.OfProvision(d, seg, 1, d.Pages[1].Text.Length));      // the synthetic text opens at number 12, which the splitter refuses
        d = Doc("act", pages.Select((x, i) => $"{i + 30}\n \nSynthetic Rules, Part II\n \n" + (i == 0 ? string.Concat(Enumerable.Range(2, 10).Select(n => $"{n}. Heading of rule {n}.\u2014Words of the rule.\n\n")) : "") + x).ToArray());
        var e = PassageEnds.OfProvision(d, seg, 1, d.Pages[1].Text.IndexOf(" and", StringComparison.Ordinal));
        Exact(d, e!); Assert.True(e!.Whole); Assert.Equal(["and", "the board hears it in the town hall."], e.Completes.Select(p => p.Text));
    }

    [Fact] public void ATimeLimitWithheldFromQuotationIsNotNamed()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. " + string.Concat(Enumerable.Repeat(Filler, 8)) + "\n(2) Every appeal shall be made within thirty days and heard within sixty days.\n\n2. Payment of fees.\u2014A fee is payable.\n");
        int s = d.Pages[1].Text.IndexOf("thirty", StringComparison.Ordinal);
        d.RestrictedPassages[1] = [new PassageRestriction(s, s + 6, "TEXT_DIFFERS_FROM_PAGE_IMAGE", "e")];
        Assert.Equal(["within sixty days"], After(d, "An appeal lies to the board.")!.TimeLimits);
    }

    [Fact] public void ALongListShownInPartSaysThatItIsCut()
    {
        string items = string.Concat(Enumerable.Range(0, 20).Select(i => $"({(char)('a' + i)}) keeps the register in a form other than the printed one;\n"));
        var d = Doc("act", "1. Offences.\u2014Any officer who\n" + items + "shall be liable to a fine.\n\n2. Payment of fees.\u2014A fee is payable.\n");
        var e = After(d, "Any officer who")!;
        Exact(d, e); Assert.True(e.Cut); Assert.False(e.Whole); Assert.EndsWith(";", e.Completes[^1].Text);
    }
}
