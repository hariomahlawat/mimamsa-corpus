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
        Assert.All(e.Completes.Concat(e.Conditions.SelectMany(c => c)).Concat(e.Rest), p => Assert.Equal(d.Pages[p.Page].Text[p.Start..p.End], p.Text));

    static string Long(int n = 8) => string.Concat(Enumerable.Repeat(Filler, n));
    const string Next = "\n\n2. Payment of fees.\u2014A fee is payable unless it is waived.\n";

    [Fact] public void ALaterTimeLimitAndProvisoAreShownAcrossThePageAndTheRestIsOffered()
    {
        var d = Doc("act", "1. Appeals.\u2014(1) An appeal lies to the board. " + Long() + "\n(2) Every appeal shall be made within thirty\n",
            "days of the order:\nProvided that the board may admit a late appeal for good reason.\n(3) The board sits in the town hall." + Next);
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e);
        Assert.False(e.Whole); Assert.Empty(e.Completes);
        Assert.Equal(["(2) Every appeal shall be made within thirty", "days of the order:"], e.Conditions[0].Select(p => p.Text));
        Assert.Equal([1, 2], e.Conditions[0].Select(p => p.Page));
        Assert.StartsWith("Provided that", e.Conditions[1][0].Text);
        Assert.Equal(2, e.Conditions.Count);                                          // neither the filler, nor sub-section (3), nor the next section's condition
        Assert.Contains("The register is kept", e.Rest[0].Text); Assert.EndsWith("town hall.", e.Rest[^1].Text); Assert.False(e.RestMore);
        Assert.Empty(e.TimeLimits);                                                   // the only one is already on the page
    }

    [Fact] public void AShortRestIsGivenWholeAndAnEndedProvisionGivesNothing()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. It is heard in public on a day fixed by the board.\nCHAPTER II\nOF FEES" + Next);
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e); Assert.True(e.Whole); Assert.Empty(e.Rest); Assert.Equal("It is heard in public on a day fixed by the board.", Assert.Single(e.Completes).Text);
        Assert.Null(After(d, "fixed by the board."));
    }

    [Fact] public void ALimitTooLongToShowIsNamedAndStandsInTheRest()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. (2) No appeal lies after the expiry of ninety days " + string.Concat(Enumerable.Repeat("from the day of the order made by the officer ", 12)) + "." + Next);
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e); Assert.Empty(e.Conditions); Assert.Contains("No appeal lies", e.Rest[0].Text); Assert.Equal(["after the expiry of ninety days"], e.TimeLimits);
    }

    [Fact] public void ABrokenSentenceIsFinishedAndAnAbbreviationIsNotItsEnd()
    {
        var d = Doc("judgment", "He was sent home on leave from the unit under Rule No. 7 of the Rules. The next sentence stands apart.");
        var e = PassageEnds.OfSentence(d, 1, d.Pages[1].Text.IndexOf(" from the unit", StringComparison.Ordinal))!;
        Exact(d, e); Assert.Equal("from the unit under Rule No. 7 of the Rules.", Assert.Single(e.Completes).Text);
        Assert.Null(PassageEnds.OfSentence(d, 1, d.Pages[1].Text.IndexOf(" The next", StringComparison.Ordinal)));
    }

    [Fact] public void NothingIsTakenFromAPageNotForQuotationAndTheReaderIsToldThereMayBeMore()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. " + Long() + "\n", "(2) No appeal lies after ninety days unless the board allows it." + Next);
        d.RestrictedPages[2] = new PageRestriction("TEXT_DEFECT", "e");
        var e = After(d, "An appeal lies to the board.")!;
        Assert.Empty(e.Conditions); Assert.Empty(e.TimeLimits); Assert.All(e.Rest, p => Assert.Equal(1, p.Page)); Assert.True(e.RestMore);
    }

    [Fact] public void AnAmendmentFootnoteIsNotPartOfTheProvision()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board.\n1. Subs. by Act 9 of 2021, s. 4, for \"within ten days, unless the board allows\" (w.e.f. 1-1-2021).\n", Next);
        Assert.Null(After(d, "An appeal lies to the board."));
    }

    [Fact] public void ATimeLimitWithheldFromQuotationIsNotNamed()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. (2) Every appeal shall be made within thirty days " + string.Concat(Enumerable.Repeat("from the day of the order made by the officer ", 12)) + "and heard within sixty days." + Next);
        int s = d.Pages[1].Text.IndexOf("thirty", StringComparison.Ordinal);
        d.RestrictedPassages[1] = [new PassageRestriction(s, s + 6, "TEXT_DIFFERS_FROM_PAGE_IMAGE", "e")];
        Assert.Equal(["within sixty days"], After(d, "An appeal lies to the board.")!.TimeLimits);
    }

    [Fact] public void ALongListShownInPartSaysThatItIsCut()
    {
        string items = string.Concat(Enumerable.Range(0, 20).Select(i => $"({(char)('a' + i)}) keeps the register in a form other than the printed one;\n"));
        var d = Doc("act", "1. Offences.\u2014Any officer who\n" + items + "shall be liable to a fine." + Next);
        var e = After(d, "Any officer who")!;
        Exact(d, e); Assert.True(e.Cut); Assert.False(e.Whole); Assert.EndsWith(";", e.Completes[^1].Text); Assert.EndsWith("liable to a fine.", e.Rest[^1].Text);
    }

    // Words of another provision or paper must never stand under this one's name.
    static DocumentRecord Rules(int upTo, string tail) => Doc("rules", string.Concat(Enumerable.Range(1, upTo).Select(n => $"{n}. Heading of rule {n}.\u2014Words of rule {n}.\n\n")) + tail);
    static ProvisionUnit Unit(string n) => new("x#r" + n, 0, "x", "x", "r", n, "Appeals", false, 1, 0, new[] { 0 }, false);
    static PassageEnd? AfterRule(DocumentRecord d, string n, string words) => PassageEnds.OfProvision(d, Unit(n), 1, d.Pages[1].Text.IndexOf(words, StringComparison.Ordinal) + words.Length);
    const string Later = "Filing is done at the office of the board on any working day.\n";

    [Fact] public void ANumberReadWrongAddsNothing()
    {
        var d = Rules(14, "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n16. Hearing.\u2014No hearing is held after thirty days.\n\n19. Orders.\u2014An order is signed.\n");
        Assert.Contains(ProvisionSegmenter.Segment(d).Provisions, p => p.Number == "18" && d.Pages[1].Text[p.Start..p.End].Contains("thirty days"));   // the splitter puts rule 16 under 18
        Assert.Null(AfterRule(d, "18", "An appeal lies to the board."));
    }

    [Fact] public void ACommaAfterTheNextNumberStillEndsTheProvision()
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n19, Matters to be attended to.\u2014No matter is heard after thirty days.\n\n20. Diary.\u2014A diary is kept.\n");
        var e = AfterRule(d, "18", "An appeal lies to the board.")!;
        Exact(d, e); Assert.DoesNotContain(e.Completes.Concat(e.Rest), p => p.Text.Contains("thirty"));
    }

    [Fact] public void AnotherPaperBoundAfterTheLastProvisionIsNotItsText()
    {
        var d = Rules(13, "14. Appeals.\u2014An appeal lies to the board. " + Later + "\nTo\nThe Chief of Staff\nNo award is made after thirty days.\n");
        d.Pages[2] = new PageText(2, "Cadets are paid within sixty days unless the award is refused.\n", "pdf_text", false, null);
        var e = AfterRule(d, "14", "An appeal lies to the board.")!;
        Exact(d, e); Assert.False(e.Whole); Assert.True(e.RestMore); Assert.Equal(Later.Trim(), Assert.Single(e.Rest).Text);
        Assert.Null(PassageEnds.OfProvision(d, Unit("14"), 2, 10));                    // a passage on a later page is not known to be Rule 14's
    }

    [Fact] public void RunningTitlesAreLeftOut()
    {
        string[] pages = ["An appeal lies to the board and", "the board hears it in the town hall." + Next, "Third.\n", "Fourth.\n", "Fifth.\n"];
        var d = Doc("act", pages.Select((x, i) => $"{i + 30}\n \nSynthetic Rules, Part II\n \n" + (i == 0 ? "1. Appeals.\u2014" : "") + x).ToArray());
        var e = After(d, "lies to the board")!;
        Exact(d, e); Assert.True(e.Whole); Assert.Equal(["and", "the board hears it in the town hall."], e.Completes.Select(p => p.Text));
    }

    [Fact] public void EachProvisionGetsOneLimitFirstAndMoreOnlyWhileTheListStaysShort()
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board and is heard there on any working day. " + Later + "No appeal is heard after the expiry of thirty days.\n\n19. Orders.\u2014An order is signed.\n");
        var e = AfterRule(d, "18", "An appeal lies to the board")!;
        var limit = new PassageEnd(e.Completes, false, false, [e.Whole ? [] : e.Conditions[0]], e.Rest, false, []);
        if (e.Whole) limit = Split(d, e);
        int finish = limit.Completes.Sum(p => p.Text.Length), cond = limit.Conditions[0].Sum(p => p.Text.Length);

        var all = PassageEnds.Fit([(d, limit), (d, null)], (finish + cond) * 13);
        Assert.Null(all[1]); Assert.Equal(limit.Completes, all[0]!.Completes); Assert.Single(all[0]!.Conditions);

        var one = PassageEnds.Fit([(d, limit)], cond * 7)[0]!;                         // the limit has the larger share; the end of the sentence has not
        Exact(d, one); Assert.Empty(one.Completes); Assert.Single(one.Conditions);
        Assert.Equal(limit.Completes[0].Start, one.Rest[0].Start); Assert.Equal(limit.Rest[^1].End, one.Rest[^1].End);

        var none = PassageEnds.Fit([(d, limit)], 100)[0]!;                              // no room: all of it is in the rest, and the time limit is named
        Exact(d, none); Assert.Empty(none.Conditions); Assert.Contains(none.TimeLimits, x => x.Contains("thirty days"));

        var whole = PassageEnds.Fit([(d, e with { Whole = true, Conditions = [], Rest = [] })], 100)[0]!;
        Assert.False(whole.Whole); Assert.Equal(e.Completes, whole.Rest);
    }
    // the same words as a finished sentence, a limit and the rest
    static PassageEnd Split(DocumentRecord d, PassageEnd e)
    {
        var w = Assert.Single(e.Completes); string page = d.Pages[w.Page].Text; int dot = page.IndexOf("working day.", w.Start, StringComparison.Ordinal) + 12, at = page.IndexOf("No appeal", StringComparison.Ordinal);
        PagePart P(int a, int b) { while (char.IsWhiteSpace(page[a])) a++; return new(w.Page, a, b, page[a..b]); }
        return new([P(w.Start, dot)], false, false, [[P(at, w.End)]], [P(dot, w.End)], false, []);
    }

    [Fact] public void TableCellsAreNeverALimitOnTheirOwn()
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + Later + Later + Later + "(2)\nMajor\n(a) Extra\nwork not\nexceeding\nten\ndays.\n(3) The board keeps a book of appeals and of orders made on them in the form it thinks fit.\n\n19. Orders.\u2014An order is signed.\n");
        var e = AfterRule(d, "18", "An appeal lies to the board.")!;
        Exact(d, e); Assert.Empty(e.Conditions); Assert.Empty(e.TimeLimits); Assert.Contains(e.Rest, p => p.Text.Contains("exceeding"));
    }

    [Fact] public void NumberedNotesInsideAProvisionAreReadWhenItsNextNumberFollows()
    {
        string notes = "Notes on the filing of appeals\n1. The form is blue.\n2. No appeal is taken after the expiry of thirty days.\n";
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + Later + Later + Later + notes + "\n19. Orders.\u2014An order is signed.\n");
        var e = AfterRule(d, "18", "An appeal lies to the board.")!;
        Exact(d, e); Assert.False(e.RestMore); Assert.Contains(e.Rest, p => p.Text.Contains("thirty days")); Assert.DoesNotContain(e.Rest, p => p.Text.Contains("signed"));
        var last = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + notes);        // nothing shows that the notes are Rule 18's
        Assert.DoesNotContain(AfterRule(last, "18", "An appeal lies to the board.")!.Rest, p => p.Text.Contains("thirty days"));
    }

    [Fact] public void ThePageNumberAndTheNextChaptersTitleAreLeftOut()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board and\n- 6 -\n", "- 7 -\nthe board hears it in the town hall." + Later + "\nCHAPTER II\n\nORDERS\n\nOrders and their form\n" + Next);
        var e = After(d, "lies to the board")!;
        Exact(d, e); Assert.DoesNotContain(e.Completes.Concat(e.Rest), p => p.Text.Contains("- 6") || p.Text.Contains("- 7") || p.Text.Contains("CHAPTER"));
    }
}
