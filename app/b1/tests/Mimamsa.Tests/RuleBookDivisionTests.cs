using Mimamsa.Core.Generation; using Mimamsa.Core.Search;
namespace Mimamsa.Tests;

/// Rule books that print a title in capitals above the number and open with the first clause. All texts are made up.
public class RuleBookDivisionTests
{
    static DocumentRecord Doc(params string[] pages)
    {
        var d = new DocumentRecord { DocId = "regulations-x", DocType = "regulations", Title = "X Regulations, 2020", Language = "en", CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int i = 0; i < pages.Length; i++) d.Pages[i + 1] = new PageText(i + 1, pages[i], "pdf_text", false, null);
        return d;
    }
    const string Foot = "\n\nX Regulations, Part I (2020)\n                    ";
    static string Reg(int n, string title, string end = "The clerk keeps the second copy.") => $"\n\n{title}\n\n{n}.     (a) The lamp of store {n} is lit at dusk.\n\n       (b) {end}\n";
    static string[] Book(Func<int, string>? between = null, Func<int, string>? end = null, Func<int, string>? title = null) =>
        Enumerable.Range(0, 6).Select(p => string.Concat(Enumerable.Range(p * 4 + 1, 4).Select(n => (between?.Invoke(n) ?? "") + Reg(n, title?.Invoke(n) ?? $"LIGHTING OF STORE {(char)('A' + n)}", end?.Invoke(n) ?? "The clerk keeps the second copy."))) + Foot + (p + 1) + "\n").ToArray();
    static ProvisionSpan P(SegmentedDocument s, int n) => s.Provisions.Single(p => p.Number == n.ToString());
    static string Text(SegmentedDocument s, int n) => s.Text[P(s, n).Start..P(s, n).End].TrimEnd();

    [Fact] public void EveryRegulationIsFoundWithItsOwnTitleAndEndsBeforeTheNextOne()
    {
        var s = ProvisionSegmenter.Segment(Doc(Book()));
        Assert.Equal(Enumerable.Range(1, 24).Select(n => n.ToString()), s.Provisions.Select(p => p.Number));
        Assert.All(Enumerable.Range(1, 24), n => { Assert.Equal($"LIGHTING OF STORE {(char)('A' + n)}", P(s, n).Heading); Assert.EndsWith("The clerk keeps the second copy.", Text(s, n)); });
    }
    [Theory]
    [InlineData("\n\nCHAPTER-II\n\nCARE OF LAMPS\n")] [InlineData("\n\n        SECTION – 2: Lamps of the depot held in respect of\n\n              the workshop\n\n     Sub-Section-I: General\n")]
    [InlineData("\n\nPART II\n\nLamps of the depot\n")]
    public void TheTitleOfAChapterOrSectionBelongsToNeitherNeighbour(string division)
    {
        var s = ProvisionSegmenter.Segment(Doc(Book(n => n == 11 ? division : "")));
        Assert.EndsWith("The clerk keeps the second copy.", Text(s, 10)); Assert.Equal("LIGHTING OF STORE L", P(s, 11).Heading);
    }
    [Theory] [InlineData("The other lamps are kept as laid down in\nSection-I shall apply.")] [InlineData("The other lamps are kept as laid down in\nPart II of the list.")]
    [InlineData("The other lamps are kept as laid down in\nSection-I")]
    public void TheLastWordsOfASentenceAreNotTakenForATitle(string end) =>
        Assert.EndsWith(end, Text(ProvisionSegmenter.Segment(Doc(Book(end: n => n == 10 ? end : "The clerk keeps the second copy."))), 10));
    [Fact] public void ATitleOnSeveralShortLinesIsReadWhole()
    {
        var s = ProvisionSegmenter.Segment(Doc(Book(title: n => n == 7 ? "LIGHTING OF\nLAMPS \nUNDER THE LAMP\nACT 1950" : $"LIGHTING OF STORE {(char)('A' + n)}")));
        Assert.Equal("LIGHTING OF LAMPS UNDER THE LAMP ACT 1950", P(s, 7).Heading); Assert.EndsWith("second copy.", Text(s, 6));
    }
    [Fact] public void ABookTheOrdinaryReadingFindsKeepsIt()
    {
        var pages = Enumerable.Range(0, 6).Select(p => string.Concat(Enumerable.Range(p * 4 + 1, 4).Select(n => $"\n\nTITLE OF RULE {(char)('A' + n)}\n\n{n}. The lamp of store {n} is lit at dusk.\n"))).ToArray();
        var s = ProvisionSegmenter.Segment(Doc(pages)); Assert.Equal(24, s.Provisions.Count); Assert.StartsWith("The lamp of store 7", P(s, 7).Heading);
    }
    [Fact] public void ATitleWithADashThatRunsOverTwoLinesOpensItsRule()
    {
        var rules = string.Concat(Enumerable.Range(1, 24).Select(n => n == 14 ? "14.\nHanding over of the lamps by the clerk of the store under\nrule 3 or rule 4. —\n(1) The lamps are handed over at dusk.\n" : $"{n}.\nLighting of store {(char)('A' + n)}. —The lamp is lit at dusk.\n"));
        var s = ProvisionSegmenter.Segment(Doc(rules));
        Assert.Equal(24, s.Provisions.Count); Assert.EndsWith("The lamp is lit at dusk.", Text(s, 13));
    }
    [Fact] public void ATitleThatSaysNothingByItselfIsShownUnderItsSection()
    {
        var s = ProvisionSegmenter.Segment(Doc(Book(
            n => n switch { 5 => "\n\nCHAPTER-II\n\nCARE OF LAMPS\n", 9 => "\n\n     SECTION – 1: Oil Lamps\n\n     Sub-Section-I: General\n", 13 => "\n\n     Sub-Section-II: Lamps of the depot\n", 17 => "\n\nCHAPTER-III\n\nCARE OF ROPES\n", _ => "" },
            title: n => n is 5 or 9 or 13 or 17 ? "WHEN ADMISSIBLE" : $"LIGHTING OF STORE {(char)('A' + n)}")));
        Assert.Equal(["WHEN ADMISSIBLE (CARE OF LAMPS)", "WHEN ADMISSIBLE (Oil Lamps)", "WHEN ADMISSIBLE (Oil Lamps, Lamps of the depot)", "WHEN ADMISSIBLE (CARE OF ROPES)"], new[] { 5, 9, 13, 17 }.Select(n => P(s, n).Heading));
        Assert.Equal("LIGHTING OF STORE K", P(s, 10).Heading);      // a title that speaks for itself stays as printed
    }

    /// The search keeps the pieces that were evaluated; the fuller division is for pages, labels and links only.
    [Fact]
    public void The_fuller_division_is_not_used_by_the_search()
    {
        var d = Doc(Book()); var pages = ProvisionSegmenter.Segment(d); var search = ProvisionSegmenter.SegmentForSearch(d);
        Assert.Equal(24, pages.Provisions.Count); Assert.True(search.Provisions.Count < 24);
        Assert.False(ProvisionSegmenter.OnPagesOnly(d));
        var ix = Mimamsa.Core.Search.SearchIndex.Build(Syn.Gen);
        var forSearch = Mimamsa.Core.Search.ProvisionIndex.Build(ix); var forPages = Mimamsa.Core.Search.ProvisionIndex.Build(ix, forPages: true);
        var svc = new Mimamsa.Core.Search.SearchService(ix, _ => false) { AgentProvisions = forSearch, BrowseProvisions = forPages };
        Assert.Same(forPages, svc.PageProvisions); Assert.Same(forSearch, svc.DisplayProvisions);
        Assert.Same(forSearch, new Mimamsa.Core.Search.SearchService(ix, _ => false) { AgentProvisions = forSearch }.PageProvisions);
    }

    /// "Part-1" and "Part I" are one book: a part printed in figures finds the title printed in Roman numbers.
    [Fact] public void APartInFiguresIsTheSameBook()
    {
        static string L(string s) => Mimamsa.Core.Search.ProvisionIndex.Letters(s);
        Assert.Equal(L("Lamp Regulations for the Army, Part I (2008)"), L("the Lamp Regulations for the Army , Part-1"));
        Assert.Equal(L("Lamp Regulations for the Army, Part II (2008)"), L("Lamp Regulations for the Army, Part- 2 (2008)"));
        Assert.NotEqual(L("Lamp Regulations for the Army, Part I"), L("Lamp Regulations for the Army, Part 2"));
    }

    [Theory]
    [InlineData("under Regulation 6 or Regulation 9 of Lamp Regulations for the Army, Part-I (2008)", "Lamp Regulations for the Army, Part-I,Lamp Regulations for the Army, Part-I")]
    [InlineData("under sections 4, 6 or section 7 of the Lamp Act, 1950", "Lamp Act,Lamp Act")]
    [InlineData("under section 4 or under section 7 of the Lamp Act, 1950", "-,Lamp Act")]           // may mean its own section 4
    [InlineData("under section 4 of the Oil Act or section 7 of the Lamp Act", "Oil Act,Lamp Act")]
    [InlineData("under regulation 4 or section 7 of the Lamp Act", "-,Lamp Act")]
    [InlineData("Regulation 6 of the Lamp Regulations; as defined in Regulation 6 above", "Lamp Regulations,Lamp Regulations")]
    [InlineData("Regulation 6 of the Lamp Regulations; as defined in Regulation 7 above", "Lamp Regulations,-")]
    [InlineData("Regulation 6 of the Lamp Regulations; as defined in Regulation 6", "Lamp Regulations,-")]
    public void JoinedAndRepeatedReferencesShareTheirBook(string text, string books) =>
        Assert.Equal(books, string.Join(",", Mimamsa.Core.Search.ProvisionIndex.ParseReferences(text).Select(r => r.Book ?? "-")));

    /// A reference goes to the book printed after its number, whether or not "the" stands before the name.
    [Theory]
    [InlineData("under Regulation 7 of Lamp Regulations for the Army, Part-I (2008), the clerk", "Lamp Regulations for the Army, Part-I", true, false)]
    [InlineData("see regulation 7 of the Lamp Regulations for the Army , Part- I (2008).", "Lamp Regulations for the Army , Part- I", true, false)]
    [InlineData("under section 84 of Lamp Act, 1950 will", "Lamp Act", false, false)]
    [InlineData("under Regulation 8 of Part-1 of these Regulations can be made", "Part-1", true, true)]
    [InlineData("under regulation 7 of these Regulations the clerk", null, false, false)]
    [InlineData("under regulation 7 above, the Lamp Act notwithstanding", null, false, false)]
    public void AReferenceNamesItsBook(string text, string? book, bool part, bool same)
    {
        var r = Assert.Single(Mimamsa.Core.Search.ProvisionIndex.ParseReferences(text));
        Assert.Equal((book, part, same), (r.Book, r.Part, r.SameWork));
    }
}
