using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;

namespace Mimamsa.Tests;

/// What a quoted passage leaves out is given back from the held page, word for word. All texts here are made up.
public class ProvisionRemainderTests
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
    static ProvisionRest? After(DocumentRecord d, string words, int page = 1) => ProvisionRemainder.After(d, One, page, d.Pages[page].Text.IndexOf(words, StringComparison.Ordinal) + words.Length);
    static void Exact(DocumentRecord d, ProvisionRest e) => Assert.All(e.Parts, p => Assert.Equal(d.Pages[p.Page].Text[p.Start..p.End], p.Text));
    static string Text(ProvisionRest e) => string.Join("\n", e.Parts.Select(p => p.Text));

    static string Long(int n = 8) => string.Concat(Enumerable.Repeat(Filler, n));
    const string Next = "\n\n2. Payment of fees.\u2014A fee is payable unless it is waived.\n";

    [Fact] public void TheRestRunsToTheEndOfTheProvisionAcrossThePage()
    {
        var d = Doc("act", "1. Appeals.\u2014(1) An appeal lies to the board. " + Long() + "\n(2) Every appeal shall be made within thirty\n",
            "days of the order:\nProvided that the board may admit a late appeal for good reason.\n(3) The board sits in the town hall." + Next);
        var e = After(d, "An appeal lies")!;
        Exact(d, e); Assert.False(e.More); Assert.Equal([1, 2], e.Parts.Select(p => p.Page));
        Assert.StartsWith("to the board.", e.Parts[0].Text); Assert.EndsWith("within thirty", e.Parts[0].Text);
        Assert.StartsWith("days of the order:", e.Parts[1].Text); Assert.EndsWith("town hall.", e.Parts[1].Text);
    }

    [Fact] public void AnEndedProvisionGivesNothingAndTheNextChaptersTitleIsNotItsText()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. It is heard in public on a day fixed by the board.\nCHAPTER II\nOF FEES" + Next);
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e); Assert.False(e.More); Assert.Equal("It is heard in public on a day fixed by the board.", Assert.Single(e.Parts).Text);
        Assert.Null(After(d, "fixed by the board."));
    }

    [Fact] public void ALongRestStopsAtAStopAndSaysThereIsMore()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. " + Long(80) + Next);
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e); Assert.True(e.More); Assert.EndsWith(".", Text(e)); Assert.InRange(Text(e).Length, 5000, ProvisionRemainder.RestChars);
    }

    [Fact] public void NothingIsTakenFromAPageNotForQuotationAndTheReaderIsToldThereMayBeMore()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. " + Long() + "\n", "(2) No appeal lies after ninety days unless the board allows it." + Next);
        d.RestrictedPages[2] = new PageRestriction("TEXT_DEFECT", "e");
        var e = After(d, "An appeal lies to the board.")!;
        Exact(d, e); Assert.All(e.Parts, p => Assert.Equal(1, p.Page)); Assert.True(e.More);
    }

    [Fact] public void AnAmendmentFootnoteIsNotPartOfTheProvision()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board.\n1. Subs. by Act 9 of 2021, s. 4, for \"within ten days, unless the board allows\" (w.e.f. 1-1-2021).\n", Next);
        Assert.Null(After(d, "An appeal lies to the board."));
        Assert.Null(After(d, "Act 9 of 2021"));                                       // Codex on PR 198: the quotation ends inside the footnote
        var over = Doc("act", d.Pages[1].Text, "(i) any sum ordered to be paid for the maintenance of a wife or child." + Next);
        foreach (var end in new[] { "Act 9 of 2021", "1-1-2021)." })                                   // clause (i) overleaf is still the provision's
            Assert.Equal("(i) any sum ordered to be paid for the maintenance of a wife or child.", Text(After(over, end)!));
    }

    // Words of another provision or paper must never stand under this one's name.
    static DocumentRecord Rules(int upTo, string tail) => Doc("rules", string.Concat(Enumerable.Range(1, upTo).Select(n => $"{n}. Heading of rule {n}.\u2014Words of rule {n}.\n\n")) + tail);
    static ProvisionUnit Unit(string n) => new("x#r" + n, 0, "x", "x", "r", n, "Appeals", false, 1, 0, new[] { 0 }, false);
    static ProvisionRest? AfterRule(DocumentRecord d, string n, string words) => ProvisionRemainder.After(d, Unit(n), 1, d.Pages[1].Text.IndexOf(words, StringComparison.Ordinal) + words.Length);
    const string Later = "Filing is done at the office of the board on any working day.\n";

    [Fact] public void WordsArePlacedByWhereTheyStandAndNotByTheProvisionBefore()
    {
        var d = Rules(17, "18. Appeals.\u2014\nAn appeal lies to the board. " + Later + "\n19. Orders.\u2014An order is signed.\n"); string t = d.Pages[1].Text;
        int start = t.IndexOf("An appeal lies", StringComparison.Ordinal), end = start + "An appeal lies to the board.".Length;
        Assert.True(ProvisionRemainder.Holds(d, Unit("18"), 1, start, 1, end)); Assert.False(ProvisionRemainder.Holds(d, Unit("17"), 1, start, 1, end));
        Assert.False(ProvisionRemainder.Holds(d, Unit("18"), 1, t.IndexOf("Words of rule 17", StringComparison.Ordinal), 1, end));    // begins in the rule before
        Assert.False(ProvisionRemainder.Holds(d, Unit("18"), 1, start, 1, t.IndexOf("An order", StringComparison.Ordinal) + 5));      // ends in the rule after
    }

    /// "20." with "(a)" on the next line is not taken for a heading, so regulation 20 stands under 19. Its words are not to be named by 19.
    // Found by Fable in the Code of Criminal Procedure 1973: the splitter had read the table of contents
    [Fact] public void ALineOfTheTableOfContentsIsNeverCalledTheProvision()
    {
        string list = string.Concat(Enumerable.Range(1, 14).Where(n => n != 9).Select(n => $"{n}. Heading of rule {n}.\n"));
        var d = Doc("rules", list, "Of appeals\nAn appeal lies to the board. " + Later);
        Assert.Equal(1, ProvisionRemainder.PageOfListed(d, "7")); Assert.Null(ProvisionRemainder.PageOfListed(d, "9")); Assert.Null(ProvisionRemainder.PageOfMissed(d, "7"));
        string longList = string.Concat(Enumerable.Range(1, 14).Select(n => $"{n}. Heading of rule {n} with words that go on for a while.\n"));      // Codex: no fold there
        var goesOn = Doc("act", longList, string.Concat(Enumerable.Range(1, 14).Select(n => $"{n}. Heading of rule {n}.\u2014" + Later + "\n")));
        Assert.Null(ProvisionRemainder.After(goesOn, Unit("7"), 1, longList.IndexOf("rule 7", StringComparison.Ordinal) + 6));
        var lettered = Doc("rules", list.Replace("8. Heading", "8A. Heading"));
        Assert.Equal(1, ProvisionRemainder.PageOfListed(lettered, "8a")); Assert.Null(ProvisionRemainder.PageOfListed(lettered, "8"));
        Assert.StartsWith("These words are from a list of headings on page 1", ProvisionRemainder.MissedNotice(d, Unit("7")));
        foreach (int longOne in new[] { 5, 14 })      // Codex: the last entry counts too
        {
        var body = Doc("rules", string.Concat(Enumerable.Range(1, 14).Select(n => $"{n}. Heading of rule {n}.\n" + (n == longOne ? string.Concat(Enumerable.Repeat(Later, 6)) : ""))));
        Assert.Null(ProvisionRemainder.PageOfListed(body, "7")); Assert.Null(ProvisionRemainder.MissedNotice(body, Unit("7")));      // short rules, but one is long
        }
    }

    [Fact] public void APrintedHeadingIsFoundOnItsPageWithoutTheSplit()
    {
        string list = string.Concat(Enumerable.Range(1, 14).Select(n => $"{n}. Heading of section {n}.\n"));
        var d = Doc("act", list, "1. Title.\u2013\u2013This is an Act.\n\n2. Appeals.\u2014An appeal lies.\n\n2. A plain item.\n", "3. Orders.\u2014An order is signed.\n\n1[3A. Copies.\u2014A copy is given.\n\n9. Forms.\u2014See the form.\n", "4. Hearing.\u2014It is public.\n\n5. Fees.\u2014None.\n", "5. Fees.\u2014Printed again.\n\n6. Costs.\u2014None.\n",
            string.Concat(Enumerable.Range(10, 5).Select(n => $"{n}. Rule {n}.\u2014Words.\n\n")));
        Assert.Equal([2, 2, 3, 3], new[] { "1", "2", "3", "3a" }.Select(n => ProvisionRemainder.PageOfPrinted(d, n)!.Value));
        Assert.Null(ProvisionRemainder.PageOfPrinted(d, "5"));      // on two pages
        Assert.Null(ProvisionRemainder.PageOfPrinted(d, "9"));      // before 6, whose page is later
        Assert.Null(ProvisionRemainder.PageOfPrinted(d, "7"));      // in the table of contents only
        ProvisionUnit At(string n, int page) => new("x#s" + n, 0, "x", "x", "s", n, "Orders", false, page, 0, new[] { 0 }, false);
        Assert.True(ProvisionRemainder.Misread(d, At("3", 1))); Assert.True(ProvisionRemainder.Misread(d, At("3", 5)));      // the contents; another page
        Assert.False(ProvisionRemainder.Misread(d, At("3", 3))); Assert.False(ProvisionRemainder.Misread(d, At("5", 4)));    // right; not known
        Assert.Null(ProvisionRemainder.PageOfPrinted(Doc("act", "Letter.\n1. Reply.\u2014Write soon.\n"), "1"));      // one such line is no proof
    }
    [Theory] [InlineData("act-x-1973-consolidated", true)] [InlineData("act-x-1973-alt-0a1b2c", true)] [InlineData("act-x-1973-hi", false)] [InlineData("act-x-1973", false)] [InlineData("act-x-1973-amendment-consolidated", false)]
    public void OnlyAnotherEnglishCopyOfTheSameInstrumentCounts(string id, bool copy)
    {
        var c = new DocumentRecord { DocId = id, DocType = "act", Title = "The X Act", Language = id.EndsWith("-hi") ? "hi" : "en", CopySha = new string('0', 64), Completeness = "COMPLETE", QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        Assert.Equal(copy, ProvisionRemainder.IsCopyOf(c, "act-x-1973"));
    }

    // Codex on PR 203: a footnote whose number falls in a gap
    [Theory]
    [InlineData("19. Subs. by Act 5 of 1960, s. 2, for the former rule.\n", false)]
    [InlineData("19. \n(b) A register is kept by the clerk of the board.\n", true)]
    public void AnAmendmentFootnoteIsNotAMissedProvision(string line, bool missed) => Found(line, missed ? 1 : null, "19");
    [Fact] public void ALetteredNumberIsNotThePlainOne() { Found("19A. \n(a) A register is kept by the clerk of the board.\n", null, "19"); Found("19A. \n(a) A register is kept by the clerk of the board.\n", 1, "19a"); }
    [Fact] public void ADashReadForTheFullStopOpensTheNextProvision() => Found("19- Records of the board. The clerk keeps them.\n", 1, "19");
    [Fact] public void AHeadingAfterSeveralMissingNumbersEndsTheProvision()
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board.\n\n21. Records. \u2014The clerk keeps them.\n\n22. Orders.\u2014An order is signed.\n");
        var seg = ProvisionSegmenter.Segment(d);
        if (seg.Provisions.Any(x => x.Number == "21")) return;      // the split found it itself
        var own = ProvisionRemainder.OnItsPage(d, Unit("18"))!.Value;
        Assert.EndsWith("to the board.", d.Pages[1].Text[own.Start..own.End].TrimEnd());
        Assert.Equal(1, ProvisionRemainder.PageOfMissed(d, "21"));
    }
    static void Found(string line, int? page, string number)
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n" + line + "\n20. Orders.\u2014An order is signed.\n");
        var seg = ProvisionSegmenter.Segment(d); Assert.DoesNotContain(seg.Provisions, p => p.Number == "19");
        Assert.Equal(page, ProvisionRemainder.PageOfMissed(d, number));
    }

    [Fact] public void WordsAfterAMissedHeadingAreNotNamedByTheProvisionBefore()
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board.\n\n19. \n(b) The office keeps a register.\n\n20. Orders.\u2014An order is signed. See\n3. below.\n");
        var pix = ProvisionSegmenter.Segment(d); var text = d.Pages[1].Text;
        Assert.DoesNotContain(pix.Provisions, p => p.Number == "19");
        var u = Unit("18");
        Assert.False(ProvisionRemainder.PastMissedHeading(d, u, 1, text.IndexOf("to the board")));
        Assert.True(ProvisionRemainder.PastMissedHeading(d, u, 1, text.IndexOf("a register")));
        Assert.StartsWith("Number 19 (page 1) was not separated", ProvisionRemainder.MissedNotice(d, u));
        var own = ProvisionRemainder.OnItsPage(d, u)!.Value;      // named by its number: quoted up to the heading passed over
        Assert.StartsWith("18. Appeals.", text[own.Start..own.End]); Assert.EndsWith("to the board.", text[own.Start..own.End].TrimEnd()); Assert.False(own.GoesOn);
        Assert.Null(ProvisionRemainder.MissedNotice(d, Unit("17")));
        Assert.Equal(1, ProvisionRemainder.PageOfMissed(d, "19")); Assert.Null(ProvisionRemainder.PageOfMissed(d, "18")); Assert.Null(ProvisionRemainder.PageOfMissed(d, "99"));
        var twenty = Unit("20");
        Assert.False(ProvisionRemainder.PastMissedHeading(d, twenty, 1, text.Length));      // no number is missing after it
    }

    [Fact] public void ANumberReadWrongGivesNothing()
    {
        var d = Rules(14, "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n16. Hearing.\u2014No hearing is held after thirty days.\n\n19. Orders.\u2014An order is signed.\n");
        Assert.Contains(ProvisionSegmenter.Segment(d).Provisions, p => p.Number == "18" && d.Pages[1].Text[p.Start..p.End].Contains("thirty days"));   // the splitter puts rule 16 under 18
        Assert.Null(AfterRule(d, "18", "An appeal lies to the board."));
        // the same when the quotation already stands past the misread heading: what follows is rule 16's, not rule 18's
        var past = Rules(14, "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n16. Hearing.\u2014No hearing is held after thirty days. " + Later + "\n19. Orders.\u2014An order is signed.\n");
        Assert.Contains(ProvisionSegmenter.Segment(past).Provisions, p => p.Number == "18" && past.Pages[1].Text[p.Start..p.End].Contains("thirty days"));
        Assert.Null(AfterRule(past, "18", "after thirty days."));
    }

    // Codex on PR 198: the misplaced heading's number stands alone on its line
    // Three more ways another provision's words could stand under this one's name, in each case with the quotation before and inside it
    [Theory]
    [InlineData("1[18A. Hearing.\u2014No hearing is held after thirty days. ")]     // an inserted section has the same leading number
    [InlineData("18A. Hearing.\u2014No hearing is held after thirty days. ")]
    [InlineData("16 Hearing.\u2014No hearing is held after thirty days. ")]         // the scan lost the full stop
    public void AnUnreadHeadingNeverLendsItsWords(string heading)
    {
        string text = "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n" + heading + Later + "\n19. Orders.\u2014An order is signed.\n";
        var d = Rules(17, text); var sp = ProvisionSegmenter.Segment(d).Provisions.Single(p => p.Number == "18");
        if (AfterRule(d, "18", "An appeal lies to the board.") is { } e) Assert.DoesNotContain("thirty days", Text(e));
        if (d.Pages[1].Text[sp.Start..sp.End].Contains("thirty days")) Assert.Null(AfterRule(d, "18", "after thirty days."));
    }

    [Fact] public void AnAmendingActsOrderIsASectionAndNotAFootnote()
    {
        var d = Doc("act", "1. Appeals.\u2014An appeal lies to the board. " + Later + "3. The words \"or sixty days\" shall be omitted.\n", "No hearing is held after thirty days in any case of appeal.\n", Next);
        var e = After(d, "An appeal lies to the board.")!;
        Assert.Equal(Later.Trim(), Text(e)); Assert.True(e.More);
        Assert.Null(After(d, "after thirty days", 2));
    }

    // Codex on PR 198: operative words can be printed in capitals
    [Fact] public void CapitalsThatEndAsASentenceStayAndATitleLeftOutIsNotCalledTheEnd()
    {
        var said = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + "NO APPEAL LIES AFTER THIRTY DAYS.\n\n19. Orders.\u2014An order is signed.\n");
        var e = AfterRule(said, "18", "An appeal lies to the board.")!;
        Assert.EndsWith("NO APPEAL LIES AFTER THIRTY DAYS.", Text(e)); Assert.False(e.More);
        var title = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + "ORDERS AND RECORDS\n\n19. Orders.\u2014An order is signed.\n");
        e = AfterRule(title, "18", "An appeal lies to the board.")!;
        Assert.Equal(Later.Trim(), Text(e)); Assert.True(e.More);
    }

    [Fact] public void ANumberAloneOnItsLineIsAHeadingTooButAPageNumberIsNot()
    {
        var d = Rules(14, "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n16\nHearing.\u2014No hearing is held after thirty days. " + Later + "\n19. Orders.\u2014An order is signed.\n");
        Assert.Contains(ProvisionSegmenter.Segment(d).Provisions, p => p.Number == "18" && d.Pages[1].Text[p.Start..p.End].Contains("thirty days"));
        Assert.Null(AfterRule(d, "18", "An appeal lies to the board.")); Assert.Null(AfterRule(d, "18", "after thirty days."));
        var two = Doc("act", "1. Appeals.\u2014An appeal lies to the board and\n", "27\nIt is heard in public. " + Later + Next);
        Assert.Equal(Later.Trim(), Text(After(two, "It is heard in public.", 2)!));
    }

    [Fact] public void NumberedNotesAndFootnotesBeforeTheQuotationDoNotHideTheRest()
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board.\nNotes\n1. The form is blue.\n2. The register is green. " + Later + "\n19. Orders.\u2014An order is signed.\n");
        Assert.Equal(Later.Trim(), Text(AfterRule(d, "18", "The register is green.")!));
        var two = Doc("act", "1. Appeals.\u2014An appeal lies to the board and\n4. Subs. by Act 9 of 2021, s. 4, for \"court\" (w.e.f. 1-1-2021).\n", "is heard in public. " + Later + Next);
        Assert.Equal(Later.Trim(), Text(After(two, "is heard in public.", 2)!));
    }

    [Fact] public void ACommaAfterTheNextNumberStillEndsTheProvision()
    {
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + "\n19, Matters to be attended to.\u2014No matter is heard after thirty days.\n\n20. Diary.\u2014A diary is kept.\n");
        var e = AfterRule(d, "18", "An appeal lies to the board.")!;
        Exact(d, e); Assert.DoesNotContain("thirty", Text(e));
    }

    [Fact] public void AnotherPaperBoundAfterTheLastProvisionIsNotItsText()
    {
        var d = Rules(13, "14. Appeals.\u2014An appeal lies to the board. " + Later + "\nTo\nThe Chief of Staff\nNo award is made after thirty days.\n");
        d.Pages[2] = new PageText(2, "Cadets are paid within sixty days unless the award is refused.\n", "pdf_text", false, null);
        var e = AfterRule(d, "14", "An appeal lies to the board.")!;
        Exact(d, e); Assert.True(e.More); Assert.Equal(Later.Trim(), Text(e));
        // Codex on PR 198: the quotation itself already stands in the letter
        var inside = Rules(13, "14. Appeals.\u2014An appeal lies to the board. " + Later + "\nTo\nThe Chief of Staff\nNo award is made after thirty days.\n");
        Assert.Null(AfterRule(inside, "14", "The Chief of Staff"));
        Assert.Null(ProvisionRemainder.After(d, Unit("14"), 2, 10));                    // a passage on a later page is not known to be Rule 14's
    }

    [Fact] public void NumberedNotesInsideAProvisionAreReadWhenItsNextNumberFollows()
    {
        string notes = "Notes on the filing of appeals\n1. The form is blue.\n2. No appeal is taken after the expiry of thirty days.\n";
        var d = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + notes + "\n19. Orders.\u2014An order is signed.\n");
        var e = AfterRule(d, "18", "An appeal lies to the board.")!;
        Exact(d, e); Assert.False(e.More); Assert.Contains("thirty days", Text(e)); Assert.DoesNotContain("signed", Text(e));
        e = AfterRule(d, "18", "The form is blue.")!;                                       // the quotation ends among the notes: the count goes on
        Exact(d, e); Assert.False(e.More); Assert.StartsWith("2. No appeal", Text(e)); Assert.DoesNotContain("signed", Text(e));
        var one = Doc("rules", "1. Appeals.\u2014An appeal lies to the board. " + Later + notes + "\n2. Orders.\u2014An order is signed.\n");      // Codex: provision 1 has a note 2
        if (ProvisionSegmenter.Segment(one).Provisions is [_, { Number: "2" } two] && one.Pages[1].Text[two.Start..].StartsWith("2. Orders"))
            { e = AfterRule(one, "1", "An appeal lies to the board.")!; Assert.False(e.More); Assert.Contains("thirty days", Text(e)); Assert.DoesNotContain("signed", Text(e)); }
        else Assert.Fail("the split read the note as rule 2");
        var last = Rules(17, "18. Appeals.\u2014An appeal lies to the board. " + Later + notes);        // nothing shows that the notes are Rule 18's
        Assert.DoesNotContain("thirty days", Text(AfterRule(last, "18", "An appeal lies to the board.")!));
    }

    [Fact] public void ANoteThatExplainsAWordIsNotAnAmendmentFootnote()      // Codex on PR 203
    {
        string Notes(string first) => "18. Appeals.\u2014An appeal lies to the board. " + Later + $"Notes on appeals\n1. {first}\n2. No appeal is taken after thirty days.\n\n19. Orders.\u2014An order is signed.\n";
        var e = AfterRule(Rules(17, Notes("The word \"day\" means a working day for the purpose of this rule.")), "18", "An appeal lies to the board.")!;
        Assert.Contains("working day for", Text(e)); Assert.Contains("thirty days", Text(e)); Assert.False(e.More);
        e = AfterRule(Rules(17, Notes("The word \"day\" omitted by Act 5 of 1960, s. 2.")), "18", "An appeal lies to the board.")!;
        Assert.DoesNotContain("omitted by", Text(e));
    }

    [Fact] public void ALetteredProvisionIsNotANote()      // Codex on PR 203: 1A, which the split passes over, is not note 1 of rule 1
    {
        var d = Doc("rules", "1. Appeals.\u2014An appeal lies to the board. " + Later + "\n1A. \n(a) No appeal is taken after thirty days.\n\n2. Orders.\u2014An order is signed.\n");
        Assert.Equal(["1", "2"], ProvisionSegmenter.Segment(d).Provisions.Select(p => p.Number));
        if (AfterRule(d, "1", "An appeal lies to the board.") is { } e) Assert.DoesNotContain("thirty days", Text(e));
        Assert.Null(AfterRule(d, "1", "No appeal is taken"));
    }

    [Fact] public void PageNumbersAndRunningTitlesAreLeftOut()
    {
        string[] pages = ["An appeal lies to the board and\n- 6 -\n", "the board hears it in the town hall. " + Later + "\nCHAPTER II\n\nORDERS\n\nOrders and their form\n" + Next, "Third.\n", "Fourth.\n", "Fifth.\n"];
        var d = Doc("act", pages.Select((x, i) => $"{i + 30}\n \nSynthetic Rules, Part II\n \n" + (i == 0 ? "1. Appeals.\u2014" : "") + x).ToArray());
        var e = After(d, "lies to the board")!;
        Exact(d, e); Assert.Equal("and", e.Parts[0].Text); Assert.StartsWith("the board hears", e.Parts[1].Text); Assert.EndsWith("working day.", e.Parts[1].Text);
    }
}
