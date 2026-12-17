using Mimamsa.Core.Generation;
using Mimamsa.Core.Legal;
using Mimamsa.Core.Search;

namespace Mimamsa.Tests;

/// V3 S2 (exact case-name order) and S3 (provision segmentation). Synthetic text only; no held or manual wording.
public class V3SearchTests
{
    static DocumentRecord Doc(string id, string type, Judicial? j = null, params string[] pages)
    {
        var d = new DocumentRecord { DocId = id, DocType = type, Title = id, Language = "en", Judicial = j, CopySha = new string('0', 64),
                                     Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int i = 0; i < pages.Length; i++) d.Pages[i + 1] = new PageText(i + 1, pages[i], "pdf_text", false, null);
        return d;
    }
    static Judicial J(string court, string pet, string res) => new(court, null, Array.Empty<string>(), null, Array.Empty<string>(), pet, res, Array.Empty<string>());

    const string ActText =
        "ARRANGEMENT OF SECTIONS\n1. Short title.\n2. Persons subject.\n3. Definitions.\n4. Absence.\n5. [Omitted.]\n\n" +
        "1. Short title.—(1) This Act may be called the Example Act.\n\n" +
        "2. Persons subject.—The following persons are subject to this Act.\n" +
        "3. Definitions.—In this Act, unless the context otherwise requires, words have their meaning.\n\n" +
        "1. Subs. by Act 1 of 2000, s. 2.\n\n" +
        "2[3A. Inserted provision.—Text of an inserted provision.]\n\n" +
        "4. Absence.—Any person who is absent shall be punished.\n\n" +
        "5. [Old punishment.] Omitted by the Example (Amendment) Act, 1992.\n\nTHE SCHEDULE\nForms.\n";

    [Fact] public void ActIsSplitIntoBodySectionsSkippingTheArrangementListAndFootnotes()
    {
        var s = ProvisionSegmenter.Segment(Doc("act-example", "act", null, ActText));
        Assert.Equal(new[] { "1", "2", "3", "3A", "4", "5" }, s.Provisions.Select(p => p.Number));
        Assert.Equal("Absence", s.Provisions.Single(p => p.Number == "4").Heading);
        var five = s.Provisions.Single(p => p.Number == "5");
        Assert.True(five.Omitted);
        Assert.Equal("[Old punishment.]", five.Heading);
        Assert.DoesNotContain("SCHEDULE", s.ProvisionText(five));       // the last unit stops at the schedule
        Assert.All(s.Provisions, p => Assert.Equal(p.End, p.NotesStart)); // Acts carry no NOTES field
    }

    [Fact] public void TheLastSectionStopsAtTheFirstSchedule()
    {
        var s = ProvisionSegmenter.Segment(Doc("act-example", "act", null, ActText.Replace("THE SCHEDULE", "THE FIRST SCHEDULE")));
        Assert.DoesNotContain("SCHEDULE", s.ProvisionText(s.Provisions[^1]));
    }

    // a ministry letter that puts rules into force: its list of addressees is numbered too, and its second appendix starts again
    [Fact] public void AddresseesOfACoveringLetterAreNotRules()
    {
        const string rules = "Appendix I\n\n1. Title. These are the rules.\n\n2. Extent. They apply to all.\n\n3. Duty. A person is on duty when ordered.\n\n";
        const string text = "To\n\nThe Chief\n\nThese rules shall apply.\n\nCopy to :-\n\n1. The Secretary\n\n2. The CGDA\n\n5. The PCDA\n\n" + rules + "Appendix II\n\n4. Guide. A different text.\n";
        var s = ProvisionSegmenter.Segment(Doc("rules-letter", "rules", null, text));
        Assert.Equal(new[] { "1", "2", "3" }, s.Provisions.Select(p => p.Number));
        Assert.StartsWith("1. Title", s.ProvisionText(s.Provisions[0])); Assert.DoesNotContain("Appendix II", s.ProvisionText(s.Provisions[^1]));
        Assert.Equal("4", ProvisionSegmenter.Segment(Doc("rules-plain", "rules", null, rules + "4. Guide. A different text.\n")).Provisions[^1].Number);   // no letter: unchanged
    }

    // Gazette print: the section opens with its words and the heading stands in the margin, read at the foot of the page.
    static readonly string[] GazettePages =
    [
        "THE EXAMPLE ACT, 2023\n1. (1) This Act may be called the Example Act, 2023.\n(2) It shall come into force on such date as may be appointed.\nShort title and\ncommencement.\n",
        "2\nTHE GAZETTE OF INDIA EXTRAORDINARY\n2. The provisions of this Act shall apply to all persons.\n3.  (1) In this Act, words have their meaning.\n45 of 1950.\nApplication.\nDefinitions.\n",
        "SEC. 1]\nTHE GAZETTE OF INDIA EXTRAORDINARY\n4. The Authority may make rules.\n7. Of the table is not a section here.\n5. No suit shall lie.\nTHE FIRST SCHEDULE\n6. Forms.\n",
    ];

    [Fact] public void AGazettePrintIsSplitInStrictSequenceAndItsMarginalHeadingsAreNotAssigned()
    {
        var d = Doc("act-gazette", "act", null, GazettePages);
        var s = ProvisionSegmenter.Segment(d);
        Assert.Equal(new[] { "1", "2", "3", "4", "5" }, s.Provisions.Take(5).Select(p => p.Number));
        Assert.True(s.MarginHeadings);
        Assert.All(s.Provisions, p => Assert.Equal("", p.Heading));
        Assert.Equal(new[] { 1, 2, 2, 3, 3 }, s.Provisions.Take(5).Select(p => p.StartPage));
        Assert.DoesNotContain("SCHEDULE", s.ProvisionText(s.Provisions[4]));
        Assert.Equal(5, s.Provisions.Count);                                     // a numbered entry in the schedule is not a section
        Assert.Contains("in the margin", Mimamsa.Core.Statutes.ProvisionDossier.LayoutNotice(d));
        Assert.Null(Mimamsa.Core.Statutes.ProvisionDossier.CommencementNotice(d));
        var later = Doc("act-gazette", "act", null, GazettePages[0].Replace("on such date as may be appointed", "on such date as the Central\nGovernment may, by notification, appoint"), GazettePages[1], GazettePages[2]);
        Assert.Contains("starting date", Mimamsa.Core.Statutes.ProvisionDossier.CommencementNotice(later));
        // an inserted section the ordinary splitter reads is never given up for the Gazette split
        var inserted = ProvisionSegmenter.Segment(Doc("act-gazette", "act", null, "THE GAZETTE OF INDIA\n\n1. Short title.—This Act may be called the Example Act.\n\n2[1A. Inserted provision.—The words of it.\n2. The second section.\n3. The third section.\n4. The fourth section.\n5. The fifth section.\n"));
        Assert.Contains("1A", inserted.Provisions.Select(p => p.Number));
        Assert.False(inserted.MarginHeadings);
        var omitted = ProvisionSegmenter.Segment(Doc("act-gazette", "act", null, "THE GAZETTE OF INDIA\n\n1. Short title.—This Act may be called the Example Act.\n\n2. Omitted.\n\n3. The third section.\n4. The fourth section.\n5. The fifth section.\n"));
        Assert.True(omitted.Provisions.Single(p => p.Number == "2").Omitted);
        Assert.False(omitted.MarginHeadings);
        // a numbered entry inside a section is not the next section when that section's own start is established
        var listed = ProvisionSegmenter.Segment(Doc("act-gazette", "act", null, "THE GAZETTE OF INDIA\n\n1. Short title.—This Act may be called the Example Act.\n\n2. Table.—The entries are:\n3. A table entry.\n\n3. Definitions.—In this Act words have their meaning.\n4. The fourth section.\n5. The fifth section.\n6. The sixth section.\n"));
        Assert.Equal(new[] { "1", "2", "3", "4", "5", "6" }, listed.Provisions.Select(p => p.Number));
        Assert.Contains("A table entry", listed.ProvisionText(listed.Provisions[1]));
        Assert.StartsWith("3. Definitions", listed.ProvisionText(listed.Provisions[2]));
        // a footnote carrying a section's number, printed before that section, is not taken for it
        // a section whose number and heading stand on separate lines is kept when the Gazette reading is chosen
        var apart = ProvisionSegmenter.Segment(Doc("act-gazette", "act", null, "THE GAZETTE OF INDIA\n1. (1) This Act may be called the Test Act.\n\n2.\nDefinitions.—In this Act, words have their meaning.\n3. The first.\n4. The second.\n5. The third.\n6. The fourth.\n"));
        Assert.Equal(new[] { "1", "2", "3", "4", "5", "6" }, apart.Provisions.Select(p => p.Number)); Assert.Empty(apart.Unread);
        Assert.DoesNotContain("Definitions", apart.ProvisionText(apart.Provisions[0]));
        var noted = ProvisionSegmenter.Segment(Doc("act-gazette", "act", null, GazettePages[0] + "\n2. Subs. by Act 1 of 2000, s. 2.\n3. The words \"and others\" omitted by Act 1 of 2000.\n", GazettePages[1], GazettePages[2]));
        Assert.Equal(s.Provisions.Select(p => (p.Number, p.StartPage)), noted.Provisions.Select(p => (p.Number, p.StartPage)));
        Assert.DoesNotContain("Subs. by", noted.ProvisionText(noted.Provisions[1]));
        var orders = ProvisionSegmenter.Segment(Doc("act-gazette", "act", null, GazettePages[0], GazettePages[1], GazettePages[2].Replace("4. The", "4. The words shall be omitted. The")));
        Assert.Equal(new[] { "1", "2", "3", "4", "5" }, orders.Provisions.Select(p => p.Number));
        var poor = Doc("act-gazette", "act", null, GazettePages[0], GazettePages[1], GazettePages[2].Replace("4. The", "J4. The"));
        Assert.Equal(new[] { "1", "2", "3", "5" }, ProvisionSegmenter.Segment(poor).Provisions.Select(p => p.Number));
        Assert.Contains("The number of section 4 could not be read", Mimamsa.Core.Statutes.ProvisionDossier.LayoutNotice(poor));
        Assert.Null(Mimamsa.Core.Statutes.ProvisionDossier.LayoutNotice(Doc("act-example", "act", null, ActText)));
    }

    const string RulesText =
        "THE EXAMPLE RULES\n\n1.\nShort title.  These rules may be called the Example Rules.\n\n" +
        "2.\nHearing.  The charge shall be heard in the presence of the accused.\n\nNOTES\n\n1.\nSee the Act and a note thereto.\n\n" +
        "3.\nRemand.  The accused may be remanded under section\n4.  This line continues a sentence and is not a rule.\n\n" +
        "4.\nOmitted vide SRO 1 of 1993.\n\n" +
        "5\nRule printed without a full stop.  Its text.\n\n" +
        "6 to 8.\nCancelled vide SRO 2 of 1993.\n\n" +
        "9.\n‘Corps’ prescribed.  Its text.\n\nAPPENDIX I\nForm.\n";

    [Fact] public void RulesAreSplitWithNotesSeparatedRangesExpandedAndOmissionsFlagged()
    {
        var s = ProvisionSegmenter.Segment(Doc("rules-example", "rules", null, RulesText));
        Assert.Equal(new[] { "1", "2", "3", "4", "5", "6", "7", "8", "9" }, s.Provisions.Select(p => p.Number));
        var two = s.Provisions.Single(p => p.Number == "2");
        Assert.Equal("Hearing", two.Heading);
        Assert.DoesNotContain("a note thereto", s.ProvisionText(two));   // notes never in the rule-text field
        Assert.Contains("a note thereto", s.NotesText(two));
        Assert.True(s.Provisions.Single(p => p.Number == "4").Omitted);
        Assert.All(s.Provisions.Where(p => p.Number is "6" or "7" or "8"), p => Assert.True(p.Omitted));
        Assert.False(s.Provisions.Single(p => p.Number == "3").Omitted);
        Assert.DoesNotContain("APPENDIX", s.ProvisionText(s.Provisions.Single(p => p.Number == "9")));
    }

    [Fact] public void OverlappingMapsPageOffsetsToProvisions()
    {
        var s = ProvisionSegmenter.Segment(Doc("act-example", "act", null, "front matter\n", ActText));
        int a = s.Global(2, ActText.IndexOf("4. Absence.—", StringComparison.Ordinal));
        Assert.Equal("4", s.Provisions[s.Overlapping(a, a + 5).Single()].Number);
        Assert.Equal(-1, s.Global(9, 0));
    }

    [Fact] public void PartyExactnessAndCourtLevelOrderEqualNameMatches()
    {
        var docs = new List<DocumentRecord>
        {
            Doc("sc", "judgment", J("Supreme Court of India", "DHARAMVIR SINGH", "UNION OF INDIA & ORS.")),
            Doc("hc", "judgment", J("High Court of Delhi", "DHARAMVIR SINGH", "UNION OF INDIA AND ORS")),
            Doc("other", "judgment", J("High Court of Delhi", "UNION OF INDIA", "EX HAV DHARAMVIR PILANIA")),
        };
        var r = new LegalIdentifierResolver(docs, docs.Select(_ => new HashSet<string>()).ToList());
        var q = "Dharamvir Singh v Union of India".Split(' ');
        Assert.Equal(3, r.PartyExactness(0, q));
        Assert.Equal(3, r.PartyExactness(1, q));
        Assert.Equal(2, r.PartyExactness(0, "Union of India v Dharamvir Singh".Split(' ')));   // reverse order
        Assert.Equal(0, r.PartyExactness(2, q));
        Assert.Equal(2, r.PartyExactness(0, new[] { "Dharamvir", "Singh" }));
        Assert.Equal(0, LegalIdentifierResolver.CourtLevel(docs[0]));
        Assert.Equal(1, LegalIdentifierResolver.CourtLevel(docs[1]));
    }

    // ------------------------------------------------------------------ V3 S7 glossary, Q14 printed references, S3 view
    [Fact] public void BuiltInGlossaryIsVersionedWithPerEntryProvenance()
    {
        var g = LegalGlossary.LoadBuiltIn();
        Assert.Equal("1", g.Version);
        Assert.Equal(84, g.Entries.Count);
        Assert.Equal(g.Entries.Count, g.Entries.Select(e => e.Id).Distinct().Count());
        Assert.All(g.Entries, e =>
        {
            Assert.Contains("@9eb55bd5", e.Source);
            Assert.Equal("not legally reviewed", e.ReviewState);
            Assert.NotEmpty(e.Terms);
        });
        Assert.Equal(64, g.SourceSha256.Length);
    }

    [Fact] public void GlossaryFiresOnlyWhenEveryKeyWordOccurs()
    {
        var g = LegalGlossary.LoadBuiltIn();
        var use = g.Match("He was put in the Quarter Guard on Friday");
        Assert.Contains(use.Matches, m => m.Key == "quarter guard");
        Assert.Contains("military custody", use.Terms);
        Assert.DoesNotContain(g.Match("the quarter ended").Matches, m => m.Key == "quarter guard");   // one key word only
        Assert.Contains(g.Match("Sepoy is AWL since Monday").Matches, m => m.Key == "awl");             // case-insensitive
        Assert.Empty(LegalGlossary.Parse("""{"glossary_id":"t","version":"x","entries":[{"id":"T1","key":"zeppelin","terms":["airship"]}]}""").Match("no match here").Matches);
    }

    [Fact] public void PrintedReferencesAreParsedWithRangesAndInstruments()
    {
        var r = ProvisionIndex.ParseReferences(
            "as provided in section 102 of this Act, and sections 101 and 103; see rules 22 to 25; under section 3 of the Example Penal Code; " +
            "sub-section (2) applies; vide AA s. 69 and rule 7(1).");
        Assert.Contains(r, x => x.Word == "section" && x.Numbers.SequenceEqual(new[] { "102" }) && x.Instrument == "this Act");
        Assert.Contains(r, x => x.Word == "section" && x.Numbers.SequenceEqual(new[] { "101", "103" }) && x.Instrument is null);
        Assert.Contains(r, x => x.Word == "rule" && x.Numbers.SequenceEqual(new[] { "22", "23", "24", "25" }));
        Assert.Contains(r, x => x.Word == "section" && x.Numbers.SequenceEqual(new[] { "3" }) && x.Instrument == "the Example Penal Code");
        Assert.Contains(r, x => x.Word == "AA" && x.Numbers.SequenceEqual(new[] { "69" }));
        Assert.Contains(r, x => x.Word == "rule" && x.Numbers.SequenceEqual(new[] { "7" }) && x.Printed == "rule 7(1)");
        Assert.DoesNotContain(r, x => x.Printed.StartsWith("sub-section"));
        Assert.Equal(6, r.Count);
    }

    [Fact] public void ProvisionViewIsAbsentWhenTheFeaturesAreOff()
    {
        var r = new SearchResult("results", "lexical", Array.Empty<Chip>(), Array.Empty<Hit>(), 0, 0,
            new Dictionary<string, IReadOnlyList<FacetValue>>(), null, null, Array.Empty<string>(), Array.Empty<IReadOnlyList<string>>(), Array.Empty<string>());
        Assert.Null(Mimamsa.Web.ProvisionView.List(r, null!));
        Assert.Null(Mimamsa.Web.ProvisionView.Glossary(r));
        Assert.Null(Mimamsa.Web.ProvisionView.Related(r, null!));
        Assert.Null(Mimamsa.Web.ProvisionView.References(r));
        var g =LegalGlossary.LoadBuiltIn().Match("locked up in the quarter guard");
        var view = System.Text.Json.JsonSerializer.SerializeToNode(Mimamsa.Web.ProvisionView.Glossary(r with { ProvisionGlossary = g }))!;
        Assert.Equal("1", view["version"]!.GetValue<string>());
        Assert.Contains("not legally reviewed", view["state"]!.GetValue<string>());
        Assert.Equal(g.Matches.Count, view["entries"]!.AsArray().Count);
    }
}
