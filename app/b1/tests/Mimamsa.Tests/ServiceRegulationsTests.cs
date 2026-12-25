using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;
using Xunit;

namespace Mimamsa.Tests;

/// R1.1: paragraphs of the "Regulations for the Army" volumes. Synthetic text in the same layout; no text of the Regulations.
public class ServiceRegulationsTests
{
    const string Text = """
        CHAPTER XII
        1. A list that comes before the volume's own range
        2. Second item
        551. First Duty.—(a) An officer will attend.
        1. A numbered item inside the paragraph.
        2. Another item.
        552.
        Second Duty.—He will also report to the office of the unit.
        553.
        554.
        555, 556
        557 Third Duty.—Without a full stop, under the Travel Rules, 558.Fourth Duty.—Run on in one line of the copy.
        (The following Para 559 has been reconstructed by DRAFT AMENDMENT TO SYNTHETIC REGULATIONS)
        [559. Complaints.—(a) Complaints may be made in writing.
        560. 561. Last Duty.—See para 552 above for the rest.
        562A. Inserted Duty.—Added later to the volume.
        <<Previous Next>>
        """;

    static (List<ProvisionSpan> Spans, List<int> Blank) Split() => ServiceRegulations.Split(Text, _ => 1);

    [Theory]
    [InlineData("1. Black-Listing of Contractors.—On the recommendation of the Director, names are listed.", "Black-Listing of Contractors")]
    [InlineData("1. Re-Enrolment After Discharge.-An ex-serviceman is eligible.", "Re-Enrolment After Discharge")]
    [InlineData("1. Strength-The strength of a unit is laid down.", "Strength")]
    public void AHyphenInsideAWordDoesNotEndTheHeading(string text, string heading) => Assert.Equal(heading, ServiceRegulations.Split(text, _ => 1).Spans.Single().Heading);

    [Fact] public void EveryPrintedParagraphIsFoundAndBlankNumbersAreNotInvented()
    {
        var (s, blank) = Split();
        Assert.Equal(new[] { "551", "552", "557", "558", "559", "561", "562A" }, s.Select(x => x.Number));
        Assert.Equal(new[] { 553, 554, 555, 556, 560 }, blank);
        Assert.Equal("Second Duty", s[1].Heading);
        Assert.Contains("2. Another item.", Text[s[0].Start..s[0].End]);          // list numbers stay inside their paragraph
        Assert.DoesNotContain("553", Text[s[1].Start..s[1].End]);
        Assert.DoesNotContain("following Para", Text[s[3].Start..s[3].End]);       // the note above 559 is not part of 558
        Assert.DoesNotContain("Previous", Text[s[^1].Start..s[^1].End]);
    }

    [Theory]
    [InlineData("552", true)] [InlineData("557", true)] [InlineData("562a", true)]   // a number alone on its line, without a full stop, lettered
    [InlineData("553", false)] [InlineData("700", false)]                             // printed blank; not in the copy
    public void ASearchedNumberIsJudgedByTheSplitParagraphs(string number, bool held)
    {
        var units = Split().Spans.Select((x, i) => new ProvisionUnit("v2#" + x.Number, 0, "v2", "t", ServiceRegulations.Kind, x.Number, x.Heading, false, 1, i, new[] { i }, false)).ToList();
        Assert.Equal(held, SearchService.HeldParagraphs(units, ["v1", "v2"], number).Any());
        Assert.Empty(SearchService.HeldParagraphs(units, ["v1"], number));
    }

    [Fact] public void TheLastParagraphEndsWhereTheAppendicesBegin()
    {
        string more = Text + "\nHe keeps the list in the form of Appendix A.\n\n APPENDIX A\n(Referred to in para 551)\nName of the store\n";
        var last = ServiceRegulations.Split(more, _ => 1).Spans[^1]; Assert.Equal("562A", last.Number); Assert.EndsWith("Appendix A.", more[last.Start..last.End]);
    }

    [Fact] public void DraftWordingAndUnverifiedAmendmentsAreSaid()
    {
        var (s, _) = Split();
        Assert.Equal(new[] { "559" }, s.Where(x => x.Caution!.Contains("draft amendment")).Select(x => x.Number));
        Assert.All(s, x => Assert.Contains(ServiceRegulations.CopyCaution, x.Caution));
        var st = ProvisionDossier.Status(false, [], null, s[0].Caution);
        Assert.Equal(("unverified", "Amendments not verified"), (st.Code, st.Label));
    }

    [Theory]
    [InlineData("364 (b), 456 and 494 to 496", "364,456,494,495,496")]
    [InlineData("516 and 526", "516,526")]
    [InlineData("465A", "465A")]
    [InlineData("9-400", "9,400")]                                                  // an implausible range is not expanded
    public void CitedNumbersAreRead(string cited, string want) => Assert.Equal(want.Split(','), ServiceRegulations.NumbersIn(cited));

    /// Local check against the dataset's private records (numbers, pages and text only compared, never printed).
    [Fact] public void TheHeldVolumesSplitExactlyLikeTheDatasetRecords()
    {
        var dir = Environment.GetEnvironmentVariable("MIMAMSA_REGS_DERIVED");
        if (string.IsNullOrEmpty(dir)) return;
        foreach (var doc in new[] { "regulations-army-1987-vol-1", "regulations-army-1987-vol-2" })
        {
            var sb = new System.Text.StringBuilder(); var offs = new List<int>();
            foreach (var pg in System.Text.RegularExpressions.Regex.Split(File.ReadAllText(Path.Combine(dir, doc + ".txt")), @"\[\[page \d+\]\]\n").Skip(1)) { offs.Add(sb.Length); sb.Append(pg); }
            var text = sb.ToString();
            var got = ServiceRegulations.Split(text, at => offs.FindLastIndex(o => o <= at) + 1).Spans;
            var want = File.ReadAllLines(Path.Combine(dir, doc + ".paragraphs.jsonl")).Select(l => JsonNode.Parse(l)!).ToList();
            string W(JsonNode n, string k) => n[k]!.ToString();
            var wn = want.Select(x => W(x, "number")).ToList(); var gn = got.Select(x => x.Number).ToList();
            Assert.True(wn.SequenceEqual(gn), $"{doc}: missing {string.Join(",", wn.Except(gn).Take(20))}; extra {string.Join(",", gn.Except(wn).Take(20))}");
            Assert.Equal(want.Select(x => W(x, "number") + "@" + W(x, "page_start")), got.Select(x => x.Number + "@" + x.StartPage));
            Assert.Equal(want.Where(x => x["draft_wording"]!.GetValue<bool>()).Select(x => W(x, "number")), got.Where(x => x.Caution!.Contains("draft amendment")).Select(x => x.Number));
            static string Bare(string t) => string.Concat(System.Text.RegularExpressions.Regex.Replace(t, @"(?m)^.*(<<\s*Previous|Next\s*>>).*$", "").Where(c => !char.IsWhiteSpace(c)));
            var diff = want.Zip(got).Where(p => Bare(W(p.First, "text")) != Bare(text[p.Second.Start..p.Second.End])).Select(p => p.Second.Number).ToList();
            Assert.True(diff.Count == 0, $"{doc}: text differs in {diff.Count}: {string.Join(",", diff.Take(15))}");
        }
    }
}
