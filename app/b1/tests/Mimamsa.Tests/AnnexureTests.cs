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
        var d = new DocumentRecord { DocId = id, DocType = "rules", Title = "Synthetic", Language = "en", CopySha = copy, Completeness = "COMPLETE",
            QuotationAuthorisation = "test", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int p = 1; p <= pages; p++) d.Pages[p] = new PageText(p, "Text.", "pdf_text", false, null);
        return d;
    }
    const string Rules2023 = "rules-entitlement-casualty-pension-disability-2023", Rules2008 = "rules-entitlement-casualty-pensionary-awards-2008";
    static DocumentRecord Held(string id) => Doc(id, Annexures.Recorded.Keys.Single(k => k.Doc == id).Copy, 40);

    [Fact] public void EveryEntryNamesItsPagesOnceAndSaysThatItIsNoNumberedProvision()
    {
        Assert.Equal(8, Annexures.Recorded.Count);
        foreach (var (key, list) in Annexures.Recorded)
        {
            Assert.Matches("^[0-9a-f]{64}$", key.Copy);
            foreach (var a in list)
            {
                Assert.NotEmpty(a.Pages); Assert.Equal(a.Pages.Distinct().Order(), a.Pages);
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

    [Fact] public void TheRuleThatRefersToThemNamesThem()
    {
        string[] Of(string id, string rule) => Annexures.Of(Held(id)).Where(a => a.Parents.Contains(rule)).Select(a => a.Name.Split(':')[0]).ToArray();
        Assert.Equal(["Annexure I", "Annexure II", "Filed with Annexure II", "Annexure III"], Of(Rules2023, "3"));
        Assert.Equal(["Annexure I"], Of(Rules2008, "2"));
        Assert.Equal(["Annexure II", "Annexure III", "Filed with Annexure III"], Of(Rules2008, "3"));
        Assert.Empty(Of(Rules2023, "21")); Assert.Empty(Of(Rules2008, "14"));      // the last rules own none of them
        Assert.Equal(["Form 9", "Form 10"], Of("regs-regulations-for-the-navy-part-ii", "159"));
        // printed "114-A", divided and opened as 114A
        Assert.Contains("regulation 114-A", Assert.Single(Annexures.Of(Held("regs-regulations-for-the-navy-part-ii")), a => a.Parents.Contains("114A")).Notice);
        Assert.All(Annexures.Recorded.Values.SelectMany(l => l).SelectMany(a => a.Parents), p => Assert.Matches("^[0-9]+[A-Z]?$", p));
        Assert.Equal(Enumerable.Range(1, 34), Annexures.Of(Held("regs-regulations-for-the-navy-part-ii")).Select(a => Regex.Match(a.Name, @"^Form (\d+):")).Where(m => m.Success).Select(m => int.Parse(m.Groups[1].Value)));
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
