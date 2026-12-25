using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Statutes;
using Xunit;

namespace Mimamsa.Tests;

/// Owner 25 Dec 2026: annexures keep their relation to the provision that refers to them and are never shown as part of the last numbered rule.
public class AnnexureTests
{
    static DocumentRecord Doc(string id, string copy, int pages)
    {
        var d = new DocumentRecord { DocId = id, DocType = "rules", Title = "Synthetic", Language = "en", CopySha = copy, PageCount = pages, Completeness = "COMPLETE",
            QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int p = 1; p <= pages; p++) d.Pages[p] = new PageText(p, "Text.", "pdf_text", false, null);
        return d;
    }
    const string Rules2023 = "rules-entitlement-casualty-pension-disability-2023", Rules2008 = "rules-entitlement-casualty-pensionary-awards-2008";
    static DocumentRecord Held(string id) => Doc(id, Annexures.Recorded.Keys.Single(k => k.Doc == id).Copy, 40);

    [Fact] public void EveryEntryNamesItsPagesOnceAndSaysThatItIsNoNumberedProvision()
    {
        Assert.Equal(10, Annexures.Recorded.Count);
        foreach (var (key, list) in Annexures.Recorded)
        {
            Assert.Matches("^[0-9a-f]{64}$", key.Copy);
            foreach (var a in list)
            {
                if (a.Pages.Count == 0) { Assert.EndsWith("This copy does not hold that appendix.", a.Notice); Assert.NotEmpty(a.Parents); continue; }
                Assert.Equal(a.Pages.Distinct().Order(), a.Pages);
                Assert.Matches(@"(not part of a numbered (rule|regulation)|not part of the Act)\.$", a.Notice);
                Assert.True(a.Notice.Split(". ")[0].Length <= 40, a.Notice);      // the short label the screens show
                Assert.DoesNotContain("in force", a.Notice);                       // nothing is said about that
            }
            var shared = list.SelectMany(a => a.Pages).GroupBy(p => p).Where(g => g.Count() > 1).Select(g => g.Key).ToList();
            Assert.Equal(key.Doc == "regs-regulations-for-the-navy-part-ii" ? [144] : [], shared);   // Form 20 begins below Form 19
        }
    }

    [Fact] public void TheNoticeIsShownWithEveryPageOfTheAnnexureAndNoOther()
    {
        var d = Held(Rules2023);
        Assert.Empty(d.NoticesFor([19]));
        Assert.StartsWith("Annexure I to these Rules. ", Assert.Single(d.NoticesFor([20])));
        Assert.StartsWith("Annexure II to these Rules. ", Assert.Single(d.NoticesFor([29])));
        foreach (var p in new[] { 28, 30, 31 }) Assert.StartsWith("Classification of Diseases. ", Assert.Single(d.NoticesFor([p])));   // page 29 lies between its sheets
        Assert.StartsWith("Annexure III to these Rules. ", Assert.Single(d.NoticesFor([35])));
        Assert.Empty(d.NoticesFor([36]));
        Assert.Contains("Sheet 2 of its three sheets is missing", Assert.Single(Held(Rules2008).NoticesFor([22, 23])));
    }

    [Fact] public void TheAppendicesOfThePensionRegulationsKeepTheirRegulations()
    {
        const string one = "ca01-cda-army-pension-part-i", two = "regulations-pension-army-part-ii-2008";
        DocumentRecord Book(string id, string type) { var copy = Annexures.Recorded.Keys.Single(k => k.Doc == id).Copy; var d = new DocumentRecord { DocId = id, DocType = type, Title = "Synthetic", Language = "en", CopySha = copy, PageCount = 183, Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() }; return d; }
        // the book prints no Entitlement Rules at Appendix IV: an officer sent there must be told so
        var iv = Annexures.Of(Book(one, "regulations")).Single(a => a.Name.StartsWith("Appendix IV:"));
        Assert.Equal([115], iv.Pages); Assert.Equal(["81", "82", "95", "105"], iv.Parents); Assert.Contains("prints no rules", iv.Notice); Assert.Contains("prints no rules", iv.Beside!);
        Assert.Equal([148, 149], Annexures.Of(Book(two, "regulations")).Single(a => a.Name.StartsWith("Appendix XVI:")).Pages);      // printed "APENDIX-XVI"
        // regulation 36 names a form that stands in another appendix: told on both sides
        var xix = Annexures.Of(Book(two, "regulations")).Single(a => a.Name.StartsWith("Appendix XIX:"));
        Assert.Contains("36", xix.Parents); Assert.Contains("stands in Appendix XXI", xix.Beside!); Assert.Contains("stands in Appendix XXI", xix.Notice);
        // regulations 34 and 45 of Part II mean Appendix VII of Part I
        var held = new Dictionary<string, DocumentRecord> { [one] = Book(one, "regulations"), [two] = Book(two, "regulations") };
        foreach (var n in new[] { "34", "45" }) { var (book, entry) = Assert.Single(Annexures.InOtherBooks(held, two, n)); Assert.Equal(one, book.DocId); Assert.StartsWith("Appendix VII:", entry.Name); }
        Assert.Empty(Annexures.InOtherBooks(held, two, "32")); Assert.Empty(Annexures.InOtherBooks(new Dictionary<string, DocumentRecord> { [two] = held[two] }, two, "34"));
        Assert.Equal(["32", "39"], Annexures.Of(Book(two, "regulations")).Single(a => a.Name.StartsWith("Appendix VII:")).Parents);
        Assert.Equal(Enumerable.Range(91, 93), Annexures.Of(Book(two, "regulations")).SelectMany(a => a.Pages).Order());             // every page after the last regulation
        Assert.Equal(Enumerable.Range(109, 37), Annexures.Of(Book(one, "regulations")).SelectMany(a => a.Pages).Order());
        Assert.Empty(Annexures.Of(Book(one, "judgment")));
    }

    [Fact] public void TheRuleThatRefersToThemNamesThem()
    {
        string[] Of(string id, string rule) => Annexures.Of(Held(id)).Where(a => a.Parents.Contains(rule)).Select(a => a.Name.Split(':')[0]).ToArray();
        Assert.Equal(["Annexure I", "Annexure II", "Classification of Diseases (marked Annexure II on the page)", "Annexure III"], Of(Rules2023, "3"));
        Assert.Equal(["Annexure I"], Of(Rules2008, "2"));
        Assert.Equal(["Annexure II", "Annexure III", "Classification of Diseases (marked Annexure III on the page; sheet 2 is missing from this copy)"], Of(Rules2008, "3"));
        Assert.Empty(Of(Rules2023, "21")); Assert.Empty(Of(Rules2008, "14"));      // the last rules own none of them
        Assert.Equal(["Form 9", "Form 10"], Of("regs-regulations-for-the-navy-part-ii", "159"));
        // printed "114-A", divided and opened as 114A
        Assert.Contains("regulation 114-A", Assert.Single(Annexures.Of(Held("regs-regulations-for-the-navy-part-ii")), a => a.Parents.Contains("114A")).Notice);
        Assert.All(Annexures.Recorded.Values.SelectMany(l => l).SelectMany(a => a.Parents), p => Assert.Matches("^[0-9]+[A-Z]?$", p));
        Assert.Equal(Enumerable.Range(1, 34), Annexures.Of(Held("regs-regulations-for-the-navy-part-ii")).Select(a => Regex.Match(a.Name, @"^Form (\d+):")).Where(m => m.Success).Select(m => int.Parse(m.Groups[1].Value)));
    }

    [Fact] public void TheRulesThatExcludeTheseCasesAreQuotedSo()
    {
        foreach (var (id, page) in new[] { (Rules2023, 20), (Rules2023, 29), (Rules2008, 13), (Rules2008, 21) })
            Assert.Contains("says that these Rules do not apply", Assert.Single(Held(id).NoticesFor([page])));
        foreach (var (id, page) in new[] { (Rules2023, 32), (Rules2008, 9) }) Assert.Contains("later amendments are not shown here", Assert.Single(Held(id).NoticesFor([page])));
        Assert.Equal(["Appendix V"], Annexures.Of(Held("regs-regulations-for-the-navy-part-ii")).Where(a => a.Parents.Contains("147G")).Select(a => a.Name.Split(':')[0]));
    }

    [Fact] public void ThePageLeadsBackToTheProvision()
    {
        Assert.Equal([("Rule 3", "3")], Annexures.ParentsAt(Held(Rules2023), 30));
        Assert.Empty(Annexures.ParentsAt(Held(Rules2023), 19));
    }

    [Fact] public void AParentTheCopyDoesNotHaveIsReported()
    {
        var d = Held(Rules2008); (string, string)[] has = [(Rules2008, "2")];
        var w = Annexures.Unresolved([d], has);
        Assert.DoesNotContain(w, x => x.EndsWith("no provision 2")); Assert.Contains(w, x => x.EndsWith("no provision 3"));
        Assert.DoesNotContain(w, x => x.Contains("no page"));
        Assert.Contains(Annexures.Unresolved([Doc(Rules2008, d.CopySha, 20)], has), x => x.EndsWith("no page 23"));
        Assert.Empty(Annexures.Unresolved([Doc("another", d.CopySha, 20)], has));
    }

    [Fact] public void AnotherCopyIsNotLabelled()
    {
        var other = Doc(Rules2023, new string('0', 64), 40);
        Assert.Empty(Annexures.Of(other)); Assert.Empty(other.NoticesFor([20, 28]));
    }

    [Fact] public void WordsThatRunOverIntoAnAnnexureAreNotCalledPartOfItAltogether()
    {
        var d = Held("act-navy-1957");
        foreach (var p in new[] { 61, 62, 63, 64 }) d.Pages[p] = new PageText(p, "Text.", "pdf_text", false, null);
        Assert.Empty(d.NoticesFor([61]));
        Assert.StartsWith("Page 62 only. Statement of Objects and Reasons. ", Assert.Single(d.NoticesFor([61, 62])));
        Assert.StartsWith("Pages 62, 63 only. ", Assert.Single(d.NoticesFor([61, 62, 63])));
        Assert.StartsWith("Statement of Objects and Reasons. ", Assert.Single(d.NoticesFor([62, 63])));
        var r = Held(Rules2023).NoticesFor([28, 29]);
        Assert.Equal(["Page 29 only", "Page 28 only"], r.Select(x => x.Split(". ")[0]));
    }

    [Fact] public void ThePagesOwnNoticesStandFirst()
    {
        var d = Held(Rules2023); d.PageNotices[20] = ["Unverified AI transcription. Check it."];
        Assert.Equal(["Unverified AI transcription. Check it."], d.NoticesFor([20]).Take(1)); Assert.Equal(2, d.NoticesFor([20]).Count);
    }
}
