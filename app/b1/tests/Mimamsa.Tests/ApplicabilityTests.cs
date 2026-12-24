using Mimamsa.Core.Search;
using Xunit;

namespace Mimamsa.Tests;

/// PREREG_A: synthetic scope table and rank terms (no source text).
public class ApplicabilityTests
{
    static Applicability Make()
    {
        var dir = Path.Combine(Path.GetTempPath(), "appl-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        File.WriteAllText(Path.Combine(dir, "scope.json"), """
        {"version":"t","by_act":{"act-navy-1957":"navy"},"units":[
          {"doc_id":"act-army-1950","number":"74","label":"Section 74","scope":["officer"],"method":"heading","evidence":[{"field":"heading","at":12,"words":"officers"}]},
          {"doc_id":"act-army-1950","number":"80","label":"Section 80","scope":["nco","other_ranks"],"method":"heading","evidence":[{"field":"heading","at":0,"words":"persons other than officers"}]},
          {"doc_id":"act-army-1950","number":"38","label":"Section 38","scope":"GENERAL","method":"none","evidence":[]}
        ]}
        """);
        File.WriteAllText(Path.Combine(dir, "terms.json"), """
        {"wide":{"rank_titles":{
          "officer":{"titles":["Major","Captain","Lieutenant Colonel","Colonel"]},
          "junior commissioned officer":{"titles":["Subedar","Naib Subedar"]},
          "warrant officer":{"titles":[]},
          "non-commissioned officer":{"titles":["Havildar","Naik"]},
          "enrolled (group D)":{"titles":["Sepoy","Lance Naik"]}}}}
        """);
        return Applicability.Load(Path.Combine(dir, "scope.json"), Path.Combine(dir, "terms.json"));
    }

    [Fact]
    public void Person_is_the_named_rank_not_the_functionary()
    {
        var a = Make();
        var p = a.PersonOf("His commanding officer, Lieutenant Colonel Rao, charged Sepoy Ram Singh with absence.");
        Assert.NotNull(p);
        Assert.Equal(new[] { "other_ranks" }, p!.Categories);
        Assert.True(p.Army);
        Assert.Null(a.PersonOf("Major Anil Rao and Sepoy Ram Singh were both charged."));   // different categories: unknown
        Assert.Null(a.PersonOf("What is the limitation period for a court-martial?"));    // no person
        Assert.Equal(new[] { "nco", "other_ranks" }, a.PersonOf("Lance Naik Arjun Das overstayed leave.")!.Categories.OrderBy(x => x));
        Assert.Equal(new[] { "officer" }, a.PersonOf("An officer who is found unfit may be released.")!.Categories);
    }

    [Theory]   // v2 rules: the same synthetic sentences as synth_person.py (none from any evaluation set)
    [InlineData("Major Arun Rao tried Sepoy Kamal Das, who had overstayed his leave by ten days.", "other_ranks")]
    [InlineData("Major Arun Rao was tried by a general court-martial for fraud.", "officer")]
    [InlineData("Ex-Naik Bhola Ram claims a disability pension for his knee.", "nco")]
    [InlineData("Havildar (Clerk) Suresh Pal was charged with forging a movement order.", "nco")]
    [InlineData("Recruit Amit Kumar left the training centre without leave.", "other_ranks")]
    [InlineData("The commanding officer, Colonel Vikram Shah, ordered a court of inquiry.", null)]
    [InlineData("Captain Neha Joshi, the defending officer, says Sepoy Ravi Lal was never warned.", "other_ranks")]
    [InlineData("Subedar Mohan Lal and Major Ajay Singh were both charged after the incident.", null)]
    public void Person_v2_rules(string q, string? want)
    {
        var p = Make().PersonOf(q);
        Assert.Equal(want, p is null ? null : string.Join("/", p.Categories));
    }

    [Fact]
    public void Note_only_when_scope_and_person_are_disjoint()
    {
        var a = Make();
        var sepoy = a.PersonOf("Sepoy Ram Singh left the lines.");
        var major = a.PersonOf("Major Anil Rao left the lines.");
        Assert.NotNull(a.NoteFor(sepoy, "act-army-1950", [("74", "Section 74")]));
        Assert.Contains("expressed to apply to officers", a.NoteFor(sepoy, "act-army-1950", [("74", "Section 74")]));
        Assert.Null(a.NoteFor(sepoy, "act-army-1950", [("80", "Section 80")]));          // compatible
        Assert.NotNull(a.NoteFor(major, "act-army-1950", [("80", "Section 80")]));
        Assert.Null(a.NoteFor(sepoy, "act-army-1950", [("38", "Section 38")]));          // GENERAL
        Assert.Null(a.NoteFor(sepoy, "act-army-1950", [("74", "Section 74"), ("38", "Section 38")]));   // ambiguous passage
        Assert.Null(a.NoteFor(null, "act-army-1950", [("74", "Section 74")]));            // no person
        Assert.NotNull(a.NoteFor(sepoy, "act-navy-1957", []));                            // Army person, Navy Act
        Assert.Null(a.NoteFor(a.PersonOf("An officer who deserted."), "act-navy-1957", [])); // branch not identified
    }

    [Fact]
    public void Demotion_never_drops_an_item()
    {
        var shown = Enumerable.Range(1, 10).ToList();
        bool Marked(int x) => x is 2 or 5 or 9;
        var d = Applicability.Demote(shown, 6, Marked);
        Assert.Equal(shown.OrderBy(x => x), d.OrderBy(x => x));                          // same items
        Assert.DoesNotContain(d.Take(6), Marked);                                         // marked items left the first six
        Assert.Equal(new[] { 1, 3, 4, 6, 7, 8 }, d.Take(6));                              // order kept, next unmarked moved up
        var six = Enumerable.Range(1, 6).ToList();
        var d6 = Applicability.Demote(six, 6, Marked);
        Assert.Equal(new[] { 1, 3, 4, 6, 2, 5 }, d6);                                      // no reserve: marked go last, none lost
        Assert.Same(six, Applicability.Demote(six, 6, _ => false));
    }
}
