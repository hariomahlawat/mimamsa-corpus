using Mimamsa.Core.Search;
using Xunit;

namespace Mimamsa.Tests.Research;

public class ClarificationTests   // PREREG_PCB
{
    static Clarification C(Dictionary<string, IReadOnlySet<string>>? links = null, string[]? noPromote = null) => new()
    {
        Id = "stage", Question = "?", Choices = new[] { "A", "B", "C", "D", "P", "T" }.Select(x => new Clarification.Choice(x, x)).ToList(),
        Order = ["A", "B", "C", "D", "P"], AlwaysKept = new HashSet<string> { "P" },
        Units = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["d#sa"] = "A", ["d#sb"] = "B", ["d#sc"] = "C", ["d#sd"] = "D", ["d#sp"] = "P", ["d#st"] = "T", ["d#sa2"] = "A" },
        NoPromote = (noPromote ?? []).ToHashSet(StringComparer.OrdinalIgnoreCase),
        Links = links ?? new Dictionary<string, IReadOnlySet<string>>(StringComparer.OrdinalIgnoreCase),
    };
    static (string, IReadOnlyList<string>) F(string r, params string[] u) => (r, u);

    [Theory] [InlineData("")] [InlineData("UNSURE")] [InlineData("MULTIPLE")] [InlineData("nonsense")]
    public void No_usable_choice_places_nothing(string v)
    { var p = C().Place(v, [], [F("F1", "d#sa"), F("F2", "d#sd")]); Assert.Empty(p.Promote); Assert.Empty(p.Withhold); }

    [Fact] public void Same_stage_is_promoted_once_only()
    { var p = C().Place("A", [], [F("F1", "d#sa"), F("F2", "d#sa2")]); Assert.Equal(["F1"], p.Promote); Assert.Empty(p.Withhold); }

    [Fact] public void A_provision_limited_to_a_class_of_person_is_listed_and_the_next_one_may_be_promoted()
    {
        var c = C(noPromote: ["d#sa"]);
        Assert.Equal(["F2"], c.Place("A", [], [F("F1", "D#SA"), F("F2", "d#sa2")]).Promote);
        var p = c.Place("A", [], [F("F1", "d#sa", "d#sa2")]); Assert.Empty(p.Promote); Assert.Empty(p.Withhold);
    }

    [Fact] public void Earlier_and_next_stages_stay_listed()
    { var p = C().Place("B", [], [F("F1", "d#sa"), F("F2", "d#sc")]); Assert.Empty(p.Promote); Assert.Empty(p.Withhold); }

    [Fact] public void Two_or_more_stages_later_is_set_aside_but_a_remedy_never_is()
    { var p = C().Place("A", [], [F("F1", "d#sc"), F("F2", "d#sd"), F("F3", "d#sp")]); Assert.Equal(["F1", "F2"], p.Withhold); }

    [Fact] public void Unknown_mixed_and_other_track_provisions_stay_listed()
    { var p = C().Place("A", [], [F("F1", "d#sx"), F("F2", "d#sd", "d#sx"), F("F3", "d#st"), F("F4")]); Assert.Empty(p.Promote); Assert.Empty(p.Withhold); }

    [Fact] public void A_track_choice_sets_nothing_aside()
    { var p = C().Place("T", [], [F("F1", "d#sd"), F("F2", "d#st")]); Assert.Equal(["F2"], p.Promote); Assert.Empty(p.Withhold); }

    [Fact] public void An_exception_or_proviso_of_a_shown_provision_is_never_set_aside()
    {
        var c = C(new(StringComparer.OrdinalIgnoreCase) { ["d#sd"] = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "d#s1" } });
        Assert.Empty(c.Place("A", ["D#S1"], [F("F1", "d#sd")]).Withhold); Assert.Equal(["F1"], c.Place("A", ["d#s2"], [F("F1", "d#sd")]).Withhold);
    }

    [Fact] public void The_question_is_offered_only_when_a_choice_would_change_something()
    {
        Assert.Null(C().For([], [F("F1", "d#sx")])); Assert.Null(C().For([], []));
        var o = C().For([], [F("F1", "d#sd")]); Assert.NotNull(o); Assert.Equal(["A", "B", "D"], o!.Placements.Keys.Order());
    }
}
