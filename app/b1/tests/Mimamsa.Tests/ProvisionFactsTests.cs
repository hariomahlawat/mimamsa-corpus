using Mimamsa.Core.Search;
using Xunit;

namespace Mimamsa.Tests;

/// PREREG_A3: provision-fact notes are read from the facts table and attached by document and unit, nothing else.
public class ProvisionFactsTests
{
    static ProvisionFacts Sample()
    {
        var path = Path.Combine(Path.GetTempPath(), "facts-" + Guid.NewGuid().ToString("N") + ".json");
        File.WriteAllText(path, """
        {"act-a": {"doc": [], "units": {"75": [{"type":"T","text":"Omitted by Act 37 of 1992. It may still govern facts before that change.","anchor":{}}]}},
         "act-old": {"doc": [{"type":"T","text":"The Old Code was repealed by The New Code, s. 9, with savings.","anchor":{}}], "units": {}}}
        """);
        try { return ProvisionFacts.Load(path); } finally { File.Delete(path); }
    }

    [Fact]
    public void Unit_note_only_for_the_overlapped_unit()
    {
        var f = Sample();
        Assert.Equal(2, f.Notes);
        Assert.Equal("Omitted by Act 37 of 1992. It may still govern facts before that change.", f.NoteFor("act-a", [("75", "Section 75")]));
        Assert.Null(f.NoteFor("act-a", [("74", "Section 74")]));
        Assert.Null(f.NoteFor("act-a", []));
        Assert.Null(f.NoteFor("act-z", [("75", "Section 75")]));
    }

    [Fact]
    public void Several_units_name_the_one_the_note_concerns()
    {
        var n = Sample().NoteFor("act-a", [("74", "Section 74"), ("75", "Section 75")]);
        Assert.Equal("Section 75: Omitted by Act 37 of 1992. It may still govern facts before that change.", n);
    }

    [Fact]
    public void Identical_notes_are_given_once_naming_each_unit()
    {
        var path = Path.Combine(Path.GetTempPath(), "facts-" + Guid.NewGuid().ToString("N") + ".json");
        File.WriteAllText(path, """
        {"rules-r": {"doc": [], "units": {"172": [{"type":"T","text":"Cancelled vide SRO 17E.","anchor":{}}], "173": [{"type":"T","text":"Cancelled vide SRO 17E.","anchor":{}}]}}}
        """);
        ProvisionFacts f; try { f = ProvisionFacts.Load(path); } finally { File.Delete(path); }
        Assert.Equal("Rule 172 and Rule 173: Cancelled vide SRO 17E.", f.NoteFor("rules-r", [("172", "Rule 172"), ("173", "Rule 173"), ("177", "Rule 177")]));
    }

    [Fact]
    public void Incidental_rendering_only_when_a_provision_in_force_shares_the_passage()
    {
        var path = Path.Combine(Path.GetTempPath(), "facts-" + Guid.NewGuid().ToString("N") + ".json");
        File.WriteAllText(path, """
        {"act-a": {"doc": [], "units": {"75": [{"type":"T","text":"Omitted by Act 37 of 1992.","anchor":{}}], "76": [{"type":"T","text":"Omitted by Act 37 of 1992.","anchor":{}}]}}}
        """);
        ProvisionFacts f, g; try { f = ProvisionFacts.Load(path, incidental: true); g = ProvisionFacts.Load(path); } finally { File.Delete(path); }
        Assert.Equal("The same passage also prints: Section 75 and Section 76: Omitted by Act 37 of 1992.",
                     f.NoteFor("act-a", [("74", "Section 74"), ("75", "Section 75"), ("76", "Section 76")]));
        Assert.Equal("Section 75 and Section 76: Omitted by Act 37 of 1992.", f.NoteFor("act-a", [("75", "Section 75"), ("76", "Section 76")]));   // only omitted units
        Assert.Equal("Omitted by Act 37 of 1992.", f.NoteFor("act-a", [("75", "Section 75")]));
        Assert.Equal("Section 75 and Section 76: Omitted by Act 37 of 1992.",                                                                 // frozen T rendering unchanged
                     g.NoteFor("act-a", [("74", "Section 74"), ("75", "Section 75"), ("76", "Section 76")]));
    }

    [Fact]
    public void Incidental_prefix_is_given_once_before_distinct_unit_notes()
    {
        var path = Path.Combine(Path.GetTempPath(), "facts-" + Guid.NewGuid().ToString("N") + ".json");
        File.WriteAllText(path, """
        {"act-a": {"doc": [], "units": {"444": [{"type":"R","text":"Its heading concerns summary disposal of charges.","anchor":{}}], "447": [{"type":"R","text":"Its heading concerns summary courts-martial.","anchor":{}}]}}}
        """);
        ProvisionFacts f; try { f = ProvisionFacts.Load(path, incidental: true); } finally { File.Delete(path); }
        Assert.Equal("The same passage also prints: Paragraph 444: Its heading concerns summary disposal of charges. Paragraph 447: Its heading concerns summary courts-martial.",
                     f.NoteFor("act-a", [("443", "Paragraph 443"), ("444", "Paragraph 444"), ("447", "Paragraph 447")]));
    }

    [Fact]
    public void Heading_note_only_where_the_passage_does_not_print_the_heading()
    {
        var path = Path.Combine(Path.GetTempPath(), "facts-" + Guid.NewGuid().ToString("N") + ".json");
        File.WriteAllText(path, """
        {"act-a": {"doc": [], "units": {"119": [{"type":"R","text":"Its heading concerns district courts-martial.","anchor":{}}],
                                        "75": [{"type":"T","text":"Omitted by Act 37 of 1992.","anchor":{}}]}}}
        """);
        ProvisionFacts f, g; try { f = ProvisionFacts.Load(path, incidental: true, headingAware: true); g = ProvisionFacts.Load(path, incidental: true); } finally { File.Delete(path); }
        var h = new Dictionary<string, string> { ["119"] = "Powers of district courts-martial", ["75"] = "Field punishment" };
        Assert.Null(f.NoteFor("act-a", [("119", "Section 119")], "119. POWERS OF DISTRICT COURTS-MARTIAL.— A district court-martial may try", h));   // heading printed
        Assert.Equal("Its heading concerns district courts-martial.", f.NoteFor("act-a", [("119", "Section 119")], "(2) It may sentence to imprisonment", h));   // below the heading
        Assert.Equal("Its heading concerns district courts-martial.", g.NoteFor("act-a", [("119", "Section 119")], "119. Powers of district courts-martial", h)); // not heading-aware
        // a T note is never suppressed by the heading rule
        Assert.Equal("Omitted by Act 37 of 1992.", f.NoteFor("act-a", [("75", "Section 75")], "75. Field punishment", h));
        // a suppressed unit counts as un-noted for the incidental prefix
        Assert.Equal("The same passage also prints: Section 75: Omitted by Act 37 of 1992.",
                     f.NoteFor("act-a", [("75", "Section 75"), ("119", "Section 119")], "75. Omitted 119. Powers of district courts-martial", h));
    }

    [Fact]
    public void Proviso_note_only_where_the_passage_does_not_print_the_quoted_words()
    {
        var path = Path.Combine(Path.GetTempPath(), "facts-" + Guid.NewGuid().ToString("N") + ".json");
        File.WriteAllText(path, """
        {"act-a": {"doc": [], "units": {"20": [{"type":"X","text":"Its text contains an express proviso or exception ('Provided that no officer shall be …') (Section 20).","anchor":{"quote":"Provided that no officer shall be …"}}]}}}
        """);
        ProvisionFacts f; try { f = ProvisionFacts.Load(path, incidental: true, headingAware: true); } finally { File.Delete(path); }
        var h = new Dictionary<string, string> { ["20"] = "Dismissal" };
        Assert.Null(f.NoteFor("act-a", [("20", "Section 20")], "(3) ... Provided that no officer shall be dismissed under", h));
        Assert.Equal("Its text contains an express proviso or exception ('Provided that no officer shall be …') (Section 20).",
                     f.NoteFor("act-a", [("20", "Section 20")], "20. Dismissal. (1) The Chief of the Army Staff may dismiss", h));
    }

    [Fact]
    public void Document_note_applies_to_every_passage_of_the_document()
    {
        var f = Sample();
        Assert.Equal("The Old Code was repealed by The New Code, s. 9, with savings.", f.NoteFor("act-old", []));
        Assert.Equal("The Old Code was repealed by The New Code, s. 9, with savings.", f.NoteFor("act-old", [("302", "Section 302")]));
    }

    // PREREG_PM stage C: a chapter note is withheld where the passage itself prints the chapter heading
    [Fact]
    public void Chapter_note_only_where_the_passage_does_not_print_the_heading()
    {
        var path = Path.Combine(Path.GetTempPath(), "facts-" + Guid.NewGuid().ToString("N") + ".json");
        File.WriteAllText(path, """
        {"act-a": {"doc": [], "units": {"108": [{"type":"C","text":"It is in the part of The A Act headed 'CHAPTER X COURTS-MARTIAL'.","anchor":{"number":"107","quote":"CHAPTER X COURTS-MARTIAL"}}]}}}
        """);
        ProvisionFacts f; try { f = ProvisionFacts.Load(path, incidental: true, headingAware: true); } finally { File.Delete(path); }
        var h = new Dictionary<string, string> { ["108"] = "Kinds of courts-martial" };
        Assert.Null(f.NoteFor("act-a", [("108", "Section 108")], "... the rank of the officer. CHAPTER X Courts-Martial 108. Kinds of courts-martial", h));
        Assert.Contains("CHAPTER X COURTS-MARTIAL", f.NoteFor("act-a", [("108", "Section 108")], "108. Kinds of courts-martial. For the purposes of this Act", h));
    }
}
