using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;
using Xunit;

namespace Mimamsa.Tests;

/// Prints the splitter used to miss: a heading closed by two en dashes, rules with no blank line between them, and an Act whose
/// main copy divides only along its table of contents while another held copy divides properly. All texts are made up.
public class ProvisionSplitRepairTests
{
    static DocumentRecord Doc(string id, string type, params string[] pages)
    {
        var d = new DocumentRecord { DocId = id, DocType = type, Title = "The Synthetic Act, 2020", Language = "en", CopySha = new string('0', 64), Completeness = "COMPLETE",
            QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int i = 0; i < pages.Length; i++) d.Pages[i + 1] = new PageText(i + 1, pages[i], "pdf_text", false, null);
        return d;
    }
    static string[] Numbers(DocumentRecord d) => ProvisionSegmenter.Segment(d, true).Provisions.Select(p => p.Number).ToArray();
    static readonly string[] Twelve = Enumerable.Range(1, 12).Select(i => i.ToString()).ToArray();
    static string Act(string dash) => string.Concat(Twelve.Select(n => $"{n}. Matter of kind {n}.{dash}The board shall keep a register of the matter for the office.\n"));

    [Fact] public void TwoEnDashesCloseAHeadingAsOneLongDashDoes()
    {
        var d = Doc("x", "act", Act("\u2013\u2013")); Assert.Equal(Twelve, Numbers(d));
        Assert.Equal("Matter of kind 7", ProvisionSegmenter.Segment(d, true).Provisions[6].Heading);
        Assert.Equal(Numbers(Doc("x", "act", Act("\u2014"))), Numbers(d));
    }

    [Fact] public void AComparingFootnoteIsNotASection() =>
        Assert.Equal(Twelve, Numbers(Doc("x", "act", Act("\u2013\u2013").Replace("\n4. ", "\n10. Cf. the General Words Act, s. 3.\n4. "))));

    static string Long(int to) => string.Concat(Enumerable.Range(1, to).Select(n => $"{n}. Matter of kind {n}.\u2014The board shall keep a register of matter {n} for the office.\n\n"));
    static string[] Upto(int n) => Enumerable.Range(1, n).Select(i => i.ToString()).ToArray();

    [Fact] public void AFootnoteMarkSetAgainstTheNumberIsNoPartOfIt()
    {
        var d = Doc("x", "act", Long(120).Replace("\n118. ", "\n1118. ")); var s = ProvisionSegmenter.Segment(d, false);
        Assert.Equal(Upto(120), s.Provisions.Select(p => p.Number)); Assert.StartsWith("118. Matter of kind 118.", s.Text[s.Provisions[117].Start..]);
        // out of turn it is a number of its own kind and opens nothing
        Assert.Equal(Upto(120), ProvisionSegmenter.Segment(Doc("x", "act", Long(120).Replace("\n60. ", "\n1118. Of another Act.\u2014Words.\n60. ")), false).Provisions.Select(p => p.Number));
    }

    [Fact] public void ASectionWithoutItsDashOrRepealedOverTwoLinesIsStillASection()
    {
        var d = Doc("x", "act", Long(30).Replace("Matter of kind 9.\u2014The", "Matter of kind 9.  The").Replace("Matter of kind 12.\u2014The board shall keep a register of matter 12 for the office.", "[Matter of kind 12, in respect of\nthe old stores.] Rep. by the Tidying Act, 1950."));
        var p = ProvisionSegmenter.Segment(d, false).Provisions; Assert.Equal(Upto(30), p.Select(x => x.Number)); Assert.True(p[11].Omitted); Assert.Equal("Matter of kind 9", p[8].Heading);
        // a numbered line of a list is not one
        Assert.Equal(Upto(30), ProvisionSegmenter.Segment(Doc("x", "act", Long(30).Replace("matter 9 for the office.", "matter 9, namely:\n\n3. Books.  They are bound.\n\n4. Maps.  They are rolled.")), false).Provisions.Select(x => x.Number));
    }

    [Fact] public void RulesWithoutABlankLineBetweenThemAreDivided()
    {
        var d = Doc("x", "rules", "The Government hereby makes the following rules:-\n1.\nShort title. \u2014These rules may be called the Synthetic Rules.\n2.\nStoring of goods. (1) The keeper shall store the goods.\n" +
            "(2) He shall list them.\n3.\nSale of goods. \u2014The keeper may sell the goods.\n");
        var p = ProvisionSegmenter.Segment(d, true).Provisions;
        Assert.Equal(["1", "2", "3"], p.Select(x => x.Number)); Assert.Equal(["Short title", "Storing of goods", "Sale of goods"], p.Select(x => x.Heading));
    }

    [Fact] public void ANumberedListInsideARuleStillOpensNoRule() =>
        Assert.Equal(["1", "2"], Numbers(Doc("x", "rules", "1. Short title.  These rules may be called the Synthetic Rules.\n\n2. Papers.  The keeper shall send\n3. Two copies of the list\n4. One receipt\n")));

    [Fact] public void AGazettePageHeadIsNoRule() =>
        Assert.Equal(["1", "2"], Numbers(Doc("x", "rules", "\n1. Short title.\u2014These rules may be called the Synthetic Rules.\n", "2\nTHE GAZETTE OF INDIA: EXTRAORDINARY\n\n2. Meanings.\u2014In these rules the board means the board.\n")));

    static string Clauses(int from, int to) => string.Concat(Enumerable.Range(from, to - from + 1).Select(n => $"{n}.\n(a) The keeper shall send paper {n} to the board.\n\n(b) He shall keep a copy.\n\n"));

    [Fact] public void ARegulationThatOpensWithItsFirstClauseIsDivided() => Assert.Equal(Twelve, Numbers(Doc("x", "regulations", Clauses(1, 12))));

    [Fact] public void TheFirstClauseMayBeSpacedOrLackItsFullStopOrHoldAnother()
    {
        string t = Clauses(1, 12).Replace("4.\n(a) The", "4. (a)(i) The").Replace("6.\n(a) The", "6.     (a  ) The").Replace("8.\n(a) The", "8    (a). The").Replace("9.\n(a) The", "9. (i)   The");
        Assert.Equal(Twelve, Numbers(Doc("x", "regulations", t)));
        Assert.Equal(Twelve, Numbers(Doc("x", "regulations", t.Replace("5.\n(a)", "Table 7    (a) stores\n\n5.\n(a)"))));      // in a line of words it opens nothing
    }

    [Fact] public void TheLastRuleEndsAtTheFileLineOfTheGazette()
    {
        string t = Clauses(1, 12) + "\n[F. No. 9(9)/2001-Z (Stores Cell)]\nA. KEEPER, Under Secy.\nFORM I\n"; var s = ProvisionSegmenter.Segment(Doc("x", "rules", t), true);
        Assert.Equal("12", s.Provisions[^1].Number); Assert.DoesNotContain("KEEPER", s.Text[s.Provisions[^1].Start..s.Provisions[^1].End]);
    }

    [Fact] public void OnlyTheNextNumberMayOpenSo() =>
        Assert.Equal(["1", "2", "3"], Numbers(Doc("x", "regulations", Clauses(1, 3) + "9.\n(a) Column nine of the form.\n\n")));

    [Fact] public void ANumberedPrefaceDoesNotTakeThePlaceOfTheRegulations()
    {
        var p = ProvisionSegmenter.Segment(Doc("x", "regulations", "PREFACE\n\n2.\nThe earlier book is replaced.\n\n3.\nOther orders stand.\n\n4.\nNo change may be made.\n\n", Clauses(1, 12)), true).Provisions;
        Assert.Equal(Twelve, p.Select(x => x.Number)); Assert.All(p, x => Assert.Equal(2, x.StartPage));
    }

    [Fact] public void InSuchADocumentANumberUnderACapitalHeadingOrBeforeBlankLinesAlsoOpensOne() =>
        Assert.Equal(Twelve.Append("13").Append("14").Append("15"), Numbers(Doc("x", "regulations", Clauses(1, 12) +
            "MODE OF PAYMENT\n13.  (a) The board pays in cash.\n\n14.\n \n The keeper signs the list.\n\n" + "RECOVERY OF CLAIMS\n15.\n(a) The board may recover a claim.\n\n")));

    [Fact] public void ElsewhereANumberUnderCapitalsStillOpensNothing() =>
        Assert.Equal(["1", "2"], Numbers(Doc("x", "rules", "1. Short title.  These are the rules.\n\n2. Papers.  The keeper keeps papers.\n\nLIST OF PAPERS\n3. One receipt\n")));

    [Fact] public void ADocumentTheWiderReadingCannotCompleteKeepsItsEarlierSplit()
    {
        var gaps = string.Concat(Enumerable.Range(1, 12).Where(n => n is not (6 or 7)).Select(n => n < 6 || n > 7 ? $"{n}. Matter {n}.\u2013\u2013The board shall keep a register for the office.\n" : ""));
        Assert.Equal(["1"], Numbers(Doc("x", "act", gaps)));
    }

    static string Contents => "ARRANGEMENT OF SECTIONS\n" + string.Concat(Twelve.Select(n => $"{n}. Matter of kind {n}.\n\n"));
    /// A poor scan: only its table of contents can be divided.
    static DocumentRecord Scan(string id) => Doc(id, "act", Contents, "The bcard shal1 keep a reg1ster of the matter for the 0ffice.");

    [Fact] public void ACopyThatDividesProperlyStandsInForAScanDividedFromItsContents()
    {
        var clean = Doc("act-x-consolidated", "act", Contents, Act("\u2014"));
        Assert.Equal("act-x-consolidated", Assert.Single(ProvisionRemainder.ReadableCopies([Scan("act-x"), clean])).Value);
    }
    [Fact] public void OtherwiseTheMainCopyIsKept()
    {
        var clean = Doc("act-x-consolidated", "act", Contents, Act("\u2014"));
        Assert.Empty(ProvisionRemainder.ReadableCopies([Doc("act-x", "act", Contents, Act("\u2014")), clean]));   // both divide
        Assert.Empty(ProvisionRemainder.ReadableCopies([Scan("act-x"), Scan("act-x-consolidated")]));             // neither does
        Assert.Empty(ProvisionRemainder.ReadableCopies([Scan("act-x"), Doc("act-y-consolidated", "act", Act("\u2014"))]));   // another Act
    }

    static string LastText(string type, params string[] pages) { var s = ProvisionSegmenter.Segment(Doc("x", type, pages), false); Assert.Equal(Twelve, s.Provisions.Select(p => p.Number)); return s.Text[s.Provisions[^1].Start..s.Provisions[^1].End]; }

    [Theory]
    [InlineData("14\n\nSTATEMENT OF OBJECTS AND REASONS\n\nThe law on stores is old.\n")]
    [InlineData("Appendix I\nList of forms\n")]
    [InlineData("[handwriting]\n\nNo.7(2)/80/Stores,\nOffice of Stores\n\nHill Town, dated May 3, 1980.\n\nTo\nThe Chief Keeper,\n\nSubject: Awards to keepers\n2. The award is ten rupees.\n")]
    [InlineData("[handwriting]\n\nOLD STORES RULES\n\nNo. [?12?]/4\nHead Office\nHill Town, 3rd May, 1940\n\nTo\n\nAll depots\n\n1. New rules were made.\n")]
    public void MatterThatBeginsOnAPageOfItsOwnBelowTheLastProvisionIsNoPartOfIt(string page)
    {
        foreach (var type in new[] { "act", "rules" })
        {
            var last = LastText(type, Long(12), page, "The other matter goes on.\n");
            Assert.Contains("a register of matter 12 for the office.", last); Assert.DoesNotContain(page.Trim().Split('\n')[^1], last); Assert.DoesNotContain("goes on", last);
        }
    }

    [Theory]
    [InlineData("(2) The keeper shall send the register to the board every year.\n")]
    [InlineData("No. of copies shall be three.\nThe copies go\nto the board.\n")]
    [InlineData("Appendix I to these rules shows the form of the register.\n")]
    [InlineData("The Bill's statement of objects and reasons is not a part of this.\n")]
    public void AProvisionThatGoesOnOverThePageKeepsItsWords(string page) => Assert.Contains(page.Trim().Split('\n')[^1], LastText("rules", Long(12), page));

    [Fact] public void OtherMatterInTheMiddleOfADocumentEndsNothing()
    {
        var s = ProvisionSegmenter.Segment(Doc("x", "rules", Long(6), "Appendix I\nList of forms\n", string.Concat(Enumerable.Range(7, 6).Select(n => $"{n}. Matter of kind {n}.\u2014The board shall keep a register of matter {n} for the office.\n\n"))), false);
        Assert.Equal(Twelve, s.Provisions.Select(p => p.Number));
    }

    [Fact] public void TheLastParagraphOfServiceRegulationsEndsBeforeTheAppendixPage()
    {
        var body = string.Concat(Enumerable.Range(101, 8).Select(n => $"{n}. Duty {n}.\u2014The officer will report on matter {n} to the office of the unit.\n"));
        var d = new DocumentRecord { DocId = "x", DocType = "regulations", Title = "Regulations for the Navy, Part IX", Language = "en", CopySha = new string('0', 64), Completeness = "COMPLETE",
            QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        d.Pages[1] = new PageText(1, body, "pdf_text", false, null); d.Pages[2] = new PageText(2, "Appendix I\nList of forms\n", "pdf_text", false, null);
        var s = ProvisionSegmenter.Segment(d); var last = s.Provisions[^1];
        Assert.Equal("108", last.Number); Assert.EndsWith("to the office of the unit.", s.Text[last.Start..last.End].TrimEnd());
    }
}
