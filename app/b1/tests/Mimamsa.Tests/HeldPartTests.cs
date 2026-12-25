using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Tests;

/// An Act held for one part only (made-up Acts).
public class HeldPartTests
{
    static DocumentRecord Doc(string id, string title, string type = "act") => new()
    { DocId = id, DocType = type, Title = title, CopySha = "0", Provenance = [], StatusAxes = [], Restriction = [], FieldOrigin = [] };
    static readonly DocumentRecord Parent = Doc("act-parent", "The River Boats Board Act, 1999");

    /// Every line "N. " begins a provision; the last one ends at a schedule.
    static SegmentedDocument Seg(string text)
    {
        text = text.Replace("\r", ""); int end = text.IndexOf("THE FIRST SCHEDULE", StringComparison.Ordinal); if (end < 0) end = text.Length;
        var at = System.Text.RegularExpressions.Regex.Matches(text, @"(?m)^(\d+)\. ").Where(m => m.Index < end).ToList();
        return new(text, [0], [1], at.Select((m, i) => { int e = i + 1 < at.Count ? at[i + 1].Index : end; return new ProvisionSpan(m.Groups[1].Value, "", false, m.Index, e, e, 1); }).ToList());
    }
    static string Numbers(HeldPart h, SegmentedDocument s) => string.Join(" ", h.Provisions.Order().Select(i => s.Provisions[i].Number));

    const string Text = """
        CHAPTER I
        1. A tax is due.
        CHAPTER II
        2. Another tax is due.
        [PART II—
        PART I
        3. In the Post Act, 1950, a word is left out.
        PART  II
        4. The following is inserted, namely:
        ‘CHAPTER II
        5. words of another Act.
        'PART  III
        BOARDS
        6. In the Mills Act, 1960, a word is left out.
        7. In the River Boat Board Act, 1999, after section 9, a section is inserted.
        8. The Government may make rules.
        THE FIRST SCHEDULE
        PART I
        1. A rate.
        PART IV
        The River Boats Board Act, 1999
        """;

    [Fact] public void OnlyThePrintedPartThatNamesTheOtherActIsHeld()
    {   // the name without its plural s, a stray quote before the heading, a Chapter inside inserted words, the schedule's own Parts
        var s = Seg(Text); var h = HeldPart.Of(Doc("act-money", "The Money Act, 2001"), Parent, s)!;
        Assert.Equal(("PART III", "6 7 8"), (h.Division, Numbers(h, s)));
        Assert.Equal(["CHAPTER I", "CHAPTER II", "PART I", "PART II", "PART III"], HeldPart.Divisions(s).Select(d => d.Label));
    }

    [Fact] public void AnActOnTheSameSubjectOrUnderNoOtherActIsHeldWhole()
    {
        Assert.Null(HeldPart.Of(Doc("a", "The Boards Reforms Act, 2001"), Parent, Seg(Text)));
        Assert.Null(HeldPart.Of(Doc("a", "The Money Act, 2001"), null, Seg(Text)));
        Assert.Null(HeldPart.Of(Doc("a", "The Money Rules, 2001", "rules"), Parent, Seg(Text)));
    }

    [Theory]
    [InlineData("In the River Boat Board Act, 1999", "In the River Boat Board Act, 1998")]    // another Act of the name
    [InlineData("'PART  III", "PART VI")]                                                    // a heading is missing: the last Part read runs on
    [InlineData("CHAPTER I", "")]
    public void APartThatIsNotFoundIsReported(string old, string now)
    {
        var s = Seg(old == "CHAPTER I" ? "1. A tax is due.\n2. In the River Boat Board Act, 1999, a word is left out." : Text.Replace(old, now));
        var h = HeldPart.Of(Doc("a", "The Money Act, 2001"), Parent, s)!;
        if (now == "PART VI") Assert.Equal(("PART II", "4 5 6 7 8"), (h.Division, Numbers(h, s)));   // too much is kept, never too little
        else Assert.True(h.Division is null && h.Provisions.Count == 0);
    }

    [Fact] public void OnlyWhatLeadsByMeaningAloneIsLeftOut()
    {
        static ProvisionUnit U(string n, bool outside = false) => new("d#s" + n, 0, "d", "D", "section", n, "H", false, 1, 0, [0], false) { OutsideHeldPart = outside };
        ProvisionUnit[] meant = [U("1"), U("2", true), U("3", true)];
        Assert.Equal(["2", "3"], SearchService.OutsidePart(meant, [], 4).Select(u => u.Number));
        Assert.Equal(["2"], SearchService.OutsidePart(meant, [U("9"), U("3", true)], 2).Select(u => u.Number));       // the words of the search found it too
        Assert.Equal(["2", "3"], SearchService.OutsidePart(meant, [U("9"), U("3", true)], 1).Select(u => u.Number));  // but not among its first results
    }
}
