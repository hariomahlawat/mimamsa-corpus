using System.Net;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Manual;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;
using Xunit;

namespace Mimamsa.Tests;

/// R1.1 annotated provision view: what is said about a provision, and what is never claimed.
public class ProvisionDossierTests
{
    static ProvisionVersion V(string id, string prov, string kind, string fromStatus, string? date = null, string? reported = null, string? summary = null,
                              string instrument = "Synthetic Amending Act", string? retro = null, params ResolvedEvidence[] ev) =>
        new(id, "AA1950", prov, kind, summary, fromStatus, date, reported, null, null, "AUTOMATED_CANDIDATE_NOT_VERIFIED", ev,
            (JsonObject)JsonNode.Parse($$"""{"created_by":{"instrument":"{{instrument}}","instrument_date":"1992-09-06"},"retrospective_deemed_effect_from":{{(retro is null ? "null" : $"\"{retro}\"")}},"savings_transitional":[],"conflicts":[]}""")!);
    static ResolvedEvidence Ev(string role, string? doc) => new(role, "x", doc, doc is null ? null : 2, null, doc is null ? "COPY_NOT_HELD_IN_THIS_INSTALLATION" : "RESOLVED_TO_VERIFIED_COPY");

    static DocumentRecord Act(string id, string title, params string[] pages)
    {
        var d = new DocumentRecord { DocId = id, DocType = "act", Title = title, Language = "en", CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int i = 0; i < pages.Length; i++) d.Pages[i + 1] = new PageText(i + 1, pages[i], "pdf_text", false, null);
        return d;
    }

    [Fact] public void APassageLinksToTheProvisionItPrintsAndNeverGuessesBetweenTwo()
    {
        static List<string> P(string[] units, string? opening, string text) => Mimamsa.Web.Api.ProvisionsPrinted(units, x => x, opening, text);
        Assert.Equal(["80"], P(["79", "80"], null, "80. Punishment of persons.\u2014Subject to section 79."));
        Assert.Equal(["22"], P(["21", "22"], "22. Hearing of charge.", "(3) The commanding officer shall"));
        Assert.Equal(["22"], P(["22"], null, "(3) The commanding officer shall"));      // one candidate: no doubt which
        Assert.Empty(P(["21", "22"], null, "(3) The commanding officer shall"));          // two and neither printed: none is named
        Assert.Equal(["8"], P(["8", "80"], null, "8. Officers exercising powers."));
    }

    [Fact] public void AnActThatALaterHeldActRepealsIsNotShownAsUnchanged()
    {
        var old = Act("act-old", "The Synthetic Tribunals Act, 2021", "1. Text.\n35. (1) The Synthetic Tribunals Ordinance, 2021 is hereby repealed.");
        var other = Act("act-other", "The Synthetic Pensions Act, 2020", "The Synthetic Tribunals Act, 2021 is amended. Words of the Synthetic Pensions Act, 2020 are omitted.");
        var by = Act("act-new", "The Synthetic Tribunals Act, 2026", "1. Text.", "24. (1) The Synthetic Tribunals\nAct, 2021 (33 of 2021) is hereby repealed.\n(2) Savings.");
        var found = StatuteRelations.RepealsIn([old, other, by]);
        Assert.Equal(["act-old"], found.Keys);
        Assert.Equal(("act-new", 2), (found["act-old"].DocId, found["act-old"].Page));
        var docs = new[] { old, other, by }.ToDictionary(d => d.DocId);
        var rel = new StatuteRelations { Instruments = [], FamilyOfDoc = new Dictionary<string, string>(), Edges = [], Notices = new Dictionary<string, List<StatuteNotice>>(),
            CommanderTasks = [], TableStatus = new Dictionary<string, string>(), EnactedRepeals = found };
        var label = LawStatus.For("act-old", rel, docs)!;
        Assert.Contains("The Synthetic Tribunals Act, 2026, says this Act is repealed (page 2)", label.Text);
        Assert.Contains("does not record the date", label.Text);                // never said to be repealed outright
        Assert.Equal("Repeal to check", ProvisionDossier.Status(false, [], label).Label);
        var hidden = LawStatus.For("act-old", rel, docs, id => id != "act-new")!;
        Assert.Equal("repeal_enacted", hidden.Code);
        Assert.DoesNotContain("2026", hidden.Text);
        Assert.Null(hidden.Repeal);
        Assert.Null(LawStatus.For("act-new", rel, docs));
    }

    [Theory]
    [InlineData("order", "", "Ministry of Defence", false)]                    // a Removal of Difficulties Order: empty court record
    [InlineData("order", null, "Ministry of Defence", false)]
    [InlineData("order", "", null, true)]                                      // nothing says who issued it: not presented as legislation
    [InlineData("order", "Armed Forces Tribunal", "AFT Regional Bench", true)]
    [InlineData("judgment", "", null, true)]
    [InlineData("rules", null, "Ministry of Defence", false)]
    public void AStatutoryOrderIsNotCaseLaw(string type, string? court, string? authority, bool caseLaw)
    {
        var d = new DocumentRecord { DocId = "x", DocType = type, IssuingAuthority = authority, CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(),
            FieldOrigin = new(), Judicial = court is null ? null : new(court.Length == 0 ? null : court, null, [], null, [], null, null, []) };
        Assert.Equal(caseLaw, d.IsCaseLaw);
        Assert.Equal(!caseLaw, d.IsStatute);
    }

    [Theory]
    [InlineData("amending_instrument", "hid", "Act 37 of 1992", true)]        // the record's own evidence is hidden
    [InlineData("amending_instrument", null, "Synthetic Amending Act, 1992", true)]   // only the name matches a hidden document
    [InlineData("amending_instrument", null, "Act No. 37 of 1992", true)]     // or its number
    [InlineData("government_compilation", "hid", "Another Act 2001", false)]  // a hidden compilation is not the amending instrument
    [InlineData("amending_instrument", "open", "Another Act 2001", false)]
    public void AHiddenAmendingInstrumentIsNotNamedAnywhere(string role, string? doc, string instrument, bool redacted)
    {
        var hidden = new DocumentRecord { DocId = "hid", DocType = "act", Title = "The Synthetic Amending Act", Number = "37 of 1992", CopySha = new string('0', 64),
            Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        var v = V("AA1950/s.75/v02", "s.75", "omission", "STATED_IN_INSTRUMENT", "1992-09-06", summary: "s.2: omitted by words", instrument: instrument, ev: Ev(role, doc));
        bool Seen(string id) => id != "hid";
        var h = ProvisionDossier.History([v], "AA-1950", "s", "75", x => ProvisionDossier.NamesHidden(x, [hidden], Seen));
        var said = System.Text.Json.JsonSerializer.Serialize(new { h = h.Select(x => new { x.Change, x.Instrument, x.InstrumentDate, x.When, x.Savings }), st = ProvisionDossier.Status(true, h, null) });
        Assert.Equal(!redacted, said.Contains(instrument));
        Assert.Equal(!redacted, said.Contains("1992-09-06"));
        Assert.Equal(!redacted, said.Contains("omitted by words"));
        Assert.Equal("omission", Assert.Single(h).Kind);                      // the change itself stays visible
        Assert.Contains("Omitted", said);
    }

    [Theory]
    [InlineData("as_enacted", false)]            // the first edition of the same Act is not a missing instrument
    [InlineData("edition", false)] [InlineData("commencement", false)]
    [InlineData("omission", true)] [InlineData("substitution", true)]
    public void OnlyAChangeNamesAnotherInstrument(string kind, bool change) => Assert.Equal(change, ProvisionDossier.IsChange(kind));

    [Theory]
    [InlineData("COMPLETE", true, 0)]
    [InlineData("TRUNCATED_AT_SOURCE", true, 1)]
    [InlineData(null, true, 1)]                          // completeness never checked
    [InlineData("COMPLETE", false, 1)]                   // complete, but its text may not be quoted
    [InlineData(null, false, 2)]
    public void LimitsOfTheHeldCopyAreStatedBesideTheText(string? completeness, bool derivativeQuotable, int notices)
    {
        var d = new DocumentRecord { DocId = "x", DocType = "act", Title = "x", CopySha = new string('0', 64), Completeness = completeness, DerivativeQuotingPermitted = derivativeQuotable,
            Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        Assert.Equal(notices, ProvisionDossier.SourceNotices(d).Count);
        Assert.Equal(notices == 0, d.QuotingPermitted);
    }

    [Fact] public void HistoryIsTheProvisionsOwnInOrderAndPlainlyWorded()
    {
        var h = ProvisionDossier.History([V("AA1950/s.75/v02", "s.75", "omission", "NOT_STATED_PENDING_ADVICE", summary: "s.2: omitted", ev: Ev("amending_instrument", "act-x")),
                                          V("AA1950/s.75/v01", "s.75", "as_enacted", "REPORTED_IN_COMPILATION_ONLY", reported: "1950-07-22"),
                                          V("AA1950/s.7/v01", "s.7", "as_enacted", "NOT_DETERMINED")], "AA-1950", "s", "75");
        Assert.Equal(new[] { "as_enacted", "omission" }, h.Select(x => x.Kind));
        Assert.Contains("22 July 1950 according to the printed compilation", h[0].When);
        Assert.False(h[0].InstrumentHeld); Assert.True(h[1].InstrumentHeld);
        Assert.Contains("does not state when", h[1].When);            // an assent date is never offered as the date of effect
        Assert.DoesNotContain("1992", h[1].When);
    }

    [Theory]
    [InlineData("STATED_IN_INSTRUMENT", "1993-12-06", null, "From 6 December 1993, as the instrument states.", true)]
    [InlineData("STATED_DEEMED_IN_INSTRUMENT", "1988-09-17", "1979-06-04", "Treated as having effect from 4 June 1979, as the instrument states.", true)]
    [InlineData("STATED_IN_INSTRUMENT", null, null, "The date it took effect is not established.", false)]
    [InlineData("INSTRUMENT_NOT_HELD", "1993-12-06", null, "The instrument is not held, so the date is not confirmed.", false)]
    public void DatesCarryTheirBasis(string status, string? date, string? retro, string want, bool stated)
    {
        var h = Assert.Single(ProvisionDossier.History([V("a", "s.5", "substitution", status, date, retro: retro, summary: "s.5: replaced - wording as printed in X (p.1); not reproduced here")], "AA-1950", "s", "5"));
        Assert.Equal((want, stated), (h.When, h.DateStated));
        Assert.Equal("Replaced: s.5: replaced", h.Change);            // notes to checkers are not shown
    }

    [Theory]
    [InlineData("75. [Old.] Omitted by Act 37 of 1992, s. 2 (w.e.f. 6-9-1992).", "6 September 1992")]
    [InlineData("Omitted (w.e.f. 6-9-1992) and again (w.e.f. 7-9-1992).", null)]
    [InlineData("Omitted (w.e.f. 31-2-1992).", null)]
    [InlineData("Omitted.", null)]
    public void APrintedDateIsGivenAsTheCompilations(string text, string? date)
    {
        Assert.Equal(date, ProvisionDossier.PrintedDate(text));
        var h = ProvisionDossier.History([V("v1", "s.5", "omission", "NOT_STATED_PENDING_ADVICE")], "AA-1950", "s", "5");
        var said = ProvisionDossier.Status(true, h, null, null, text).Text;
        if (date is null) Assert.DoesNotContain("compilation prints", said); else Assert.Contains($"The held compilation prints {date} as the date.", said);
    }

    [Fact] public void StatusNeverClaimsAProvisionIsInForce()
    {
        List<ProvisionChange> H(params string[] kinds) => ProvisionDossier.History(kinds.Select((k, i) => V($"v{i}", "s.5", k, "NOT_STATED_PENDING_ADVICE")), "AA-1950", "s", "5");
        var all = new[]
        {
            (want: "no_change", s: ProvisionDossier.Status(false, H("as_enacted"), null)), (want: "no_change", s: ProvisionDossier.Status(false, [], null)),
            (want: "amended", s: ProvisionDossier.Status(false, H("as_enacted", "amendment_words"), null)),
            (want: "omitted", s: ProvisionDossier.Status(true, H("as_enacted", "omission"), null)), (want: "omitted", s: ProvisionDossier.Status(true, [], null)),
            (want: "conflict", s: ProvisionDossier.Status(false, H("as_enacted", "omission"), null)),
            (want: "amended", s: ProvisionDossier.Status(false, H("omission", "insertion"), null)),
            (want: "repealed", s: ProvisionDossier.Status(false, [], new LawStatusLabel("repealed", "Repealed code", "It can still apply to earlier acts.", null, null))),
        };
        Assert.All(all, x => { Assert.Equal(x.want, x.s.Code); Assert.DoesNotContain("in force", x.s.Label + x.s.Text, StringComparison.OrdinalIgnoreCase); });
        Assert.Contains("Synthetic Amending Act", all[3].s.Text);
        Assert.Contains("not recorded", all[4].s.Text);
    }

    [Fact] public void HeldTextKeepsItsWordsAndClauses()
    {
        var p = ProvisionDossier.Paragraphs("5. Heading.—(1) A person who\nabsents himself\n[[page 12]]\n\nwithout leave; or\n(b) overstays,\nshall be liable.\nProvided that it is so.");
        Assert.Equal(new[] { "5. Heading.—(1) A person who absents himself without leave; or", "(b) overstays, shall be liable.", "Provided that it is so." }, p);
    }

    [Fact] public void NoteReferencesAreReadInTheManualsShortForm()
    {
        Assert.Equal(new[] { "s.69", "s.70", "r.22", "r.23", "r.24" }, ManualReader.ProvisionsNamed("See AA ss. 69 and 70, and AR 22 to 24. See IPC s. 302."));
        Assert.Equal(new[] { "516 and 526", "9" }, ManualReader.RegulationsParas("See Regs\nfor the Army paras 516 and 526; Regs Army para 9. See para 4 above."));
    }
    [Fact] public void AWithheldPassageOnOnePageDoesNotMaskTheSameWordsOnAnother()
    {   // Codex PR 157: provision text is masked per source page before paragraphs are merged
        var d = Act("act-x", "The Synthetic Act, 2020",
            "1. Short title.—(1) This Act is alpha forbidden beta.\n",
            "(2) Gamma forbidden delta.\n2. Next.—(1) Other text.\n");
        int s = d.Pages[1].Text.IndexOf("forbidden", StringComparison.Ordinal);
        d.RestrictedPassages[1] = [new PassageRestriction(s, s + 9, "TEXT_DIFFERS_FROM_PAGE_IMAGE", "e")];
        var u = new ProvisionUnit("act-x#s1", 0, "act-x", "The Synthetic Act, 2020", "s", "1", "Short title", false, 1, 0, new[] { 0 }, false);
        var plain = ProvisionDossier.Paragraphs(d, u);
        Assert.Contains(plain, p => p.Contains("Gamma forbidden delta"));      // the provision spans both pages
        var q = ProvisionDossier.QuotableParagraphs(d, u);
        var all = string.Join("\n", q);
        Assert.Contains("alpha [passage withheld:", all);                       // page 1's defective word withheld
        Assert.Contains("(2) Gamma forbidden delta.", all);                     // page 2's same word kept
        Assert.Equal(plain.Count, q.Count);
    }
}

/// The synthetic site prints no section the splitter accepts, so page content is checked on the real library, not here.
[Collection("research-layer")]
public class ProvisionViewHttpTests(ResearchLayerServiceFixture f)
{
    [Fact] public async Task TheViewIsOfferedToBothRolesAndRefusesWhatIsNotHeldOrNotVisible()
    {
        foreach (var who in new[] { "reader", "admin" })
        {
            var (c, _) = await f.Login(who);
            if (JsonNode.Parse(await c.GetStringAsync("/api/session"))!["capabilities"]!["provision_view"] is null) Assert.Fail("provision view is not offered");
            foreach (var bad in new[] { "doc=syn-s-act&number=999", "doc=syn-v-withdrawn&number=1", "doc=nope&number=1", "" })
                Assert.Equal(HttpStatusCode.NotFound, (await c.GetAsync("/api/provision?" + bad)).StatusCode);
        }
        Assert.Equal(HttpStatusCode.Unauthorized, (await f.Anon().GetAsync("/api/provision?doc=syn-s-act&number=17")).StatusCode);
    }

}
