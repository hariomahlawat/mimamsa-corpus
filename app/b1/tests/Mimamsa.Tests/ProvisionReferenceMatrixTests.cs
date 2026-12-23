using Mimamsa.Core.Research.Agent;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Legal;
using Mimamsa.Core.Search;

namespace Mimamsa.Tests;

/// V3A reference resolution: the generated matrix (fixtures/provision_reference_matrix.json, made by
/// make_provision_reference_matrix.py from fixtures/provision_inventory.json) run through the application's resolver
/// over a catalog rebuilt from the inventory: the held statutes' real titles, numbers, dates and split provision
/// numbers (no text). The same matrix runs over the real split with bench RetrievalEval --reference-matrix.
public class ProvisionReferenceMatrixTests
{
    static string Fixture(string name) => Path.Combine(AppContext.BaseDirectory, "fixtures", name);

    sealed record Held(List<DocumentRecord> Docs, ProvisionCatalog Catalog, LegalIdentifierResolver Resolver);

    static readonly Lazy<Held> Inventory = new(() =>
    {
        var inv = JsonNode.Parse(File.ReadAllText(Fixture("provision_inventory.json")))!["documents"]!.AsArray();
        var docs = new List<DocumentRecord>();
        var units = new List<ProvisionUnit>();
        var structure = new Dictionary<int, ProvisionStructure>();
        foreach (var o in inv)
        {
            var d = new DocumentRecord
            {
                DocId = (string)o!["doc_id"]!, DocType = (string)o["doc_type"]!, Title = (string?)o["title"], Language = (string?)o["language"],
                Number = (string?)o["number"], IssueDate = (string?)o["issue_date"], CopySha = new string('0', 64),
                Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new(),
            };
            int di = docs.Count;
            docs.Add(d);
            if (o["structure"] is not JsonObject s) continue;
            var kind = (string)o["kind"]!;
            var omitted = ((string?)o["omitted_as_printed"] ?? "").Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet();
            var nums = ((string?)o["numbers"] ?? "").Split(' ', StringSplitOptions.RemoveEmptyEntries);
            foreach (var n in nums)
                units.Add(new ProvisionUnit($"{d.DocId}#{kind}{n}", di, d.DocId, d.Title ?? d.DocId, kind, n, "", omitted.Contains(n), 1, 0, new[] { 0 }, false));
            structure[di] = new ProvisionStructure(di, d.DocId, (string)s["state"]!, (int)s["units"]!,
                new SegmentationDiagnostics((int)s["candidates"]!, (int?)s["first_number"], (int)s["accepted"]!, (int)s["skipped_for_gap"]!,
                    (string?)s["last_number"], (string?)s["failure"]));
        }
        var resolver = new LegalIdentifierResolver(docs, docs.Select(x => Text.Tokenize(x.Title ?? "").Select(t => t.Term).ToHashSet()).ToList());
        return new Held(docs, new ProvisionCatalog(units, structure), resolver);
    });

    static readonly Lazy<Dictionary<string, JsonObject>> Rows = new(() =>
        JsonNode.Parse(File.ReadAllText(Fixture("provision_reference_matrix.json")))!["rows"]!.AsArray()
            .Select(r => r!.AsObject()).ToDictionary(r => (string)r["id"]!));

    public static IEnumerable<object[]> RowIds() => Rows.Value.Keys.Select(k => new object[] { k });

    [Theory]
    [MemberData(nameof(RowIds))]
    public void MatrixRow(string id)
    {
        var row = Rows.Value[id];
        var h = Inventory.Value;
        var got = ProvisionReferences.Resolve((string)row["query"]!, h.Resolver, h.Catalog, _ => false);
        var fails = MatrixCheck.Compare(row, got);
        Assert.True(fails.Count == 0, $"{id} “{row["query"]}”: " + string.Join(" | ", fails));
    }

    [Fact] public void MatrixCoversEveryInstrumentTheDirectiveNamesThatIsHeld()
    {
        var instruments = Rows.Value.Values.Select(r => (string?)r["instrument"]).Where(x => x is not null).ToHashSet();
        foreach (var d in new[] { "act-army-1950", "rules-army-rules-1954", "act-air-force-1950", "act-navy-1957", "act-armed-forces-tribunal-2007",
                                  "act-bns-2023", "act-bnss-2023", "act-bsa-2023", "act-ipc-1860", "act-crpc-1973", "act-evidence-1872" })
            Assert.Contains(d, instruments);
        Assert.Contains(Rows.Value.Values, r => (string?)r["source"] == "codex-differential-2026-12-09");
    }

    [Theory]
    [InlineData("para 348 of the Regulations for the Army", "348", "regulations-army-1987-vol-1")]
    [InlineData("Regulations for the Army paragraph 700", "700", "regulations-army-1987-vol-2")]
    [InlineData("regulation 348 of the Regulations for the Army 1987", "348", "regulations-army-1987-vol-1")]
    [InlineData("para 999 of the Regulations for the Army", null, null)]
    public void AParagraphOfTheRegulationsIsFoundInTheVolumeThatHasIt(string query, string? number, string? doc)
    {
        static DocumentRecord D(string id, string type, string title) => new()
        { DocId = id, DocType = type, Title = title, CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        var docs = new List<DocumentRecord> { D("regulations-army-1987-vol-1", "regulations", "Regulations for the Army, Volume I (paragraphs 1 to 550), typed copy"),
            D("regulations-army-1987-vol-2", "regulations", "Regulations for the Army, Volume II (paragraphs 551 to 1500), typed copy"), D("a", "act", "The Army Act, 1950"), D("r", "rules", "The Army Rules, 1954") };
        ProvisionUnit U(int i, string k, string n) => new($"{docs[i].DocId}#{k}{n}", i, docs[i].DocId, docs[i].Title!, k, n, "", false, 1, 0, new[] { 0 }, false);
        var units = new List<ProvisionUnit> { U(0, "para", "348"), U(1, "para", "700"), U(2, "s", "48"), U(3, "r", "22") };
        var structure = Enumerable.Range(0, 4).ToDictionary(i => i, i => new ProvisionStructure(i, docs[i].DocId, "split", 1, new SegmentationDiagnostics(1, 1, 1, 0, "1", null)));
        var resolver = new LegalIdentifierResolver(docs, docs.Select(x => Text.Tokenize(x.Title ?? "").Select(t => t.Term).ToHashSet()).ToList());
        Assert.Equal("Regulations for the Army", resolver.ResolveInstrument(["Regulations", "for", "the", "Army"]).Text);      // the set, not one volume of it
        var got = ProvisionReferences.Resolve(query, resolver, new ProvisionCatalog(units, structure), _ => false).References.Single();
        Assert.True((number is null ? "unresolved" : "resolved") == got.State, got.Reason + ": " + got.Message);
        Assert.Equal(doc is null ? [] : new[] { doc }, got.Units.Select(u => u.DocId));
    }

    [Fact] public void AHiddenInstrumentIsNeitherResolvedNorNamed()
    {
        var h = Inventory.Value;
        var got = ProvisionReferences.Resolve("Army Rules 1954 rule 22", h.Resolver, h.Catalog, id => id == "rules-army-rules-1954");
        var o = Assert.Single(got.References);
        Assert.Equal(("unresolved", "instrument_not_held"), (o.State, o.Reason));
        Assert.DoesNotContain(got.Hits, x => x.Unit.DocId == "rules-army-rules-1954");
        var any = ProvisionReferences.Resolve("rule 22", h.Resolver, h.Catalog, id => id == "rules-army-rules-1954");
        Assert.DoesNotContain(any.References.Single().Candidates, u => u.DocId == "rules-army-rules-1954");
    }

    [Fact] public void ResolvedAndCandidateHitsAreLabelledAndInstrumentWordsAreNotRankingWords()
    {
        var h = Inventory.Value;
        var got = ProvisionReferences.Resolve("Army Rules 1954 rule 22", h.Resolver, h.Catalog, _ => false);
        Assert.Equal("reference", Assert.Single(got.Hits).Tier);
        Assert.Empty(got.TopicWords);                                    // "Army Rules 1954" named the instrument
        var amb = ProvisionReferences.Resolve("rule 22", h.Resolver, h.Catalog, _ => false);
        Assert.All(amb.Hits, x => Assert.Equal("reference_candidate", x.Tier));
        var topic = ProvisionReferences.Resolve("punishment under section 69 of the Army Act", h.Resolver, h.Catalog, _ => false);
        Assert.Equal(new[] { "punishment" }, topic.TopicWords);
        var sub = ProvisionReferences.Resolve("proviso to sub-rule (2) of rule 22 of the Army Rules", h.Resolver, h.Catalog, _ => false);
        Assert.Contains(sub.Hits.Single().Reasons, r => r.Contains("not split separately"));
    }

    [Fact] public void UnsplitAndIncompleteSplitsAreExplainedNotSilent()
    {
        var h = Inventory.Value;
        var un = ProvisionReferences.Resolve("rule 3 of the Army and Air Force (Disposal of Private Property) Rules, 1953", h.Resolver, h.Catalog, _ => false).References.Single();
        Assert.Contains("1 to 3", un.Message);
        Assert.NotNull(un.Detail);
        var inc = ProvisionReferences.Resolve("CrPC 482", h.Resolver, h.Catalog, _ => false).References.Single();
        Assert.Contains("incomplete", inc.Message);
        Assert.Contains("not evidence", inc.Message);
    }

    // S1 limitation (Codex): an excerpt that begins at section 17 is not split; the state says why.
    [Fact] public void AnExcerptStartingAtSection17ReportsWhyItWasNotSplit()
    {
        var d = new DocumentRecord { DocId = "act-excerpt", DocType = "act", CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        var body = string.Concat(Enumerable.Range(17, 12).Select(n => $"{n}. Heading {n}.—Text of section {n} follows here.\n\n"));
        d.Pages[1] = new PageText(1, body, "pdf_text", false, null);
        var s = ProvisionSegmenter.Segment(d);
        Assert.Empty(s.Provisions);
        Assert.Equal("first_number_not_1_to_3", s.Diagnostics.Failure);
        Assert.Equal(17, s.Diagnostics.FirstNumber);
        Assert.Contains("excerpt", s.Diagnostics.Explain());
    }

    [Theory]
    [InlineData("Army Rules 1954 rule 22", "22", "Rule")]
    [InlineData("AA 69", "69", "Section")]
    [InlineData("302 IPC", "302", "Section")]
    [InlineData("AR 22", "22", "Rule")]
    public void RecogniserReadsYearsAsTitlesAndAbbreviationsAsInstruments(string q, string n, string word)
    {
        var id = Assert.Single(Identifiers.Recognise(q));
        Assert.Equal((n, word), (id.Base, id.ProvisionWord));
    }

    [Fact] public void RecogniserKeepsRangesSubsAndProvisos()
    {
        var r = Assert.Single(Identifiers.Recognise("ss. 75-76"));
        Assert.Equal(("75", "76"), (r.Base, r.RangeEnd));
        var p = Assert.Single(Identifiers.Recognise("first proviso to sub-rule (2) of rule 22"));
        Assert.Equal(("22", "(2)", "first proviso"), (p.Base, p.Sub, p.Proviso));
        Assert.Equal("(xviii)", Assert.Single(Identifiers.Recognise("section 3(xviii)")).Sub);
        Assert.DoesNotContain(Identifiers.Recognise("ARMY ACT 1950 SECTION 69"), i => i.Kind == IdKind.NeutralCitation);
    }
}

/// V3A: the search service and the API view carry the reference outcomes and, on every provision record, its source
/// edition, recorded as-of status and amendment uncertainty (V3A-10). Synthetic SYN site (MIMAMSA_TEST_SITE).
public class ProvisionReferenceServingTests
{
    static readonly Lazy<(SearchIndex ix, SearchService svc)> S = new(() =>
    {
        var ix = SearchIndex.Build(Syn.Gen);
        return (ix, new SearchService(ix, _ => false) { Provisions = ProvisionIndex.Build(ix) });
    });

    [Theory]
    [InlineData("section 1 of the Bracken Service Act")]
    [InlineData("Bracken Service Act rule 1")]
    [InlineData("section 999 of the Bracken Service Act")]
    [InlineData("section 1 of the Unheld Example Act")]
    public void EveryTypedReferenceHasAVisibleOutcome(string q)
    {
        var (ix, svc) = S.Value;
        var r = svc.Search(q, new SearchFilters());
        var refs = System.Text.Json.JsonSerializer.SerializeToNode(Mimamsa.Web.ProvisionView.References(r))!.AsArray();
        var o = Assert.Single(refs)!;
        var state = o["state"]!.GetValue<string>();
        Assert.Contains(state, new[] { "resolved", "ambiguous", "unresolved" });
        Assert.False(string.IsNullOrWhiteSpace(o["message"]!.GetValue<string>()));
        if (state != "resolved") Assert.NotNull(o["reason"]);
        var list = System.Text.Json.JsonSerializer.SerializeToNode(Mimamsa.Web.ProvisionView.List(r, ix))!.AsArray();
        foreach (var p in list)
        {
            var qf = p!["qualification"]!;
            Assert.Equal("AUTOMATED_SPLIT_NOT_VERIFIED", qf["record_kind"]!.GetValue<string>());
            Assert.False(string.IsNullOrEmpty(qf["source_copy_sha256"]!.GetValue<string>()));
            Assert.Contains("not been established", qf["applicability_note"]!.GetValue<string>());
            Assert.NotNull(qf["amendment_note"]);
            Assert.NotNull(p["role"]);
        }
        if (q.Contains("Unheld")) Assert.Equal("instrument_not_held", o["reason"]!.GetValue<string>());
        if (q.Contains("rule 1")) Assert.NotEqual("resolved", state);   // an Act has sections, not rules
        if (q.Contains("999")) Assert.Equal("unresolved", state);
    }
}

/// R1.1: the notices that say what the shown passages lack, and each code's closest heading (synthetic SYN site).
public class PassageNamingNoticeTests
{
    static readonly Lazy<SearchService> Svc = new(() => { var ix = SearchIndex.Build(Syn.Gen); return new SearchService(ix, _ => false) { Provisions = ProvisionIndex.Build(ix) }; });

    [Fact] public void AnswersWithoutAnArmyProvisionOnTheQuestionsWordsAreFlagged()
    {
        var w = new Dictionary<string, double> { [Text.Stem("theft")] = 5, [Text.Stem("comrade")] = 5, [Text.Stem("soldier")] = 1 };
        Assert.False(SearchService.WeakArmyMatch(w, new[] { ("act-army-1950", "52. Theft from a comrade") }));
        Assert.True(SearchService.WeakArmyMatch(w, new[] { ("act-army-1950", "Any soldier may be relieved") }));
        Assert.True(SearchService.WeakArmyMatch(w, new[] { ("sc-1990-x", "theft from a comrade by a soldier") }));   // a judgment is not a provision
        Assert.True(SearchService.WeakArmyMatch(w, Array.Empty<(string, string)>()));
    }

    [Theory]
    [InlineData("May a sailor be tried under the Navy Act for theft?")]
    [InlineData("Does the Air Force Act allow stoppages?")]
    [InlineData("Is theft under the IPC triable by court-martial?")]
    public void QuestionsAboutOtherLawAreNotFlagged(string q) => Assert.False(Svc.Value.WeakArmyMatch(q, new[] { ("act-navy-1957", "text") }));

    [Fact] public void TheCandidateRetrievalIsOffUnlessSwitchedOnAsOneSet()
    {
        var off = Mimamsa.Web.ResearchAgentHost.OptionsFor(false, false, _ => true);
        Assert.Equal((0, false, true), (off.ReserveJudgments, off.KeepLeadProvision, off.NamesProvision is null));
        var on = Mimamsa.Web.ResearchAgentHost.OptionsFor(false, true, _ => true);
        Assert.Equal((2, true, false, false), (on.ReserveJudgments, on.KeepLeadProvision, on.NamesProvision is null, on.SynthesisEnabled));
        Assert.Equal((true, true), (off.ModelSelects, off.PrintedWords is null));
        Assert.Equal((false, false), (on.ModelSelects, on.PrintedWords is null));
        Assert.False(Svc.Value.AgentLaneFirst || Svc.Value.AgentPlainWords || Svc.Value.AgentHeadingNamed || Svc.Value.AgentMiml is not null);
    }

    [Theory]
    [InlineData("Under which penal provision is a soldier charged for theft?", "Theft.", true)]
    [InlineData("Under which penal provision is a soldier charged for theft?", "Theft after preparation made for causing death, hurt or restraint", false)]
    [InlineData("Which code applies when a soldier is handed to a magistrate for an offence?", "Order for notifying address of previously convicted offender", false)]
    [InlineData("Is every section of the new penal law in force from the same date?", "Every member of unlawful assembly guilty of offence", false)]
    [InlineData("Which penal law applies to a soldier?", "Offence.", false)]                 // names no subject: nothing is guessed
    public void AClosestHeadingMustBeWhollyInTheQuestion(string question, string heading, bool named)
    {
        ProvisionUnit U(bool omitted) => new("x#s1", 0, "x", "X", "section", "1", heading, omitted, 1, 0, [0], false);
        Assert.Equal(named, SearchService.NamesSubject(U(false), question));
        Assert.False(SearchService.NamesSubject(U(true), question));
        Assert.Null(Svc.Value.ClosestIn("act-not-held", "theft"));
    }

    [Theory]
    [InlineData("Is theft under the Indian Penal Code?", "Theft.", "Theft", true)]
    [InlineData("Is theft under the Indian Penal Code?", "Theft", "Snatching", false)]          // the codes do not print the same heading
    [InlineData("Is theft under the Indian Penal Code?", "Theft", null, false)]                 // found on one side only
    [InlineData("Who can order the arrest of an officer?", "Arrest", "Arrest", false)]          // the question is not about the code
    public void ACodePairIsNamedOnlyWhenBothSidesAgree(string q, string was, string? now, bool named)
    {
        var rel = new Mimamsa.Core.Statutes.StatuteRelations { Instruments = [], FamilyOfDoc = new Dictionary<string, string>(), Edges = [], CommanderTasks = [],
            Notices = new Dictionary<string, List<Mimamsa.Core.Statutes.StatuteNotice>>(), TableStatus = new Dictionary<string, string>() };
        var pair = Assert.Single(Mimamsa.Core.Statutes.CodeChange.For(q, ["act-ipc-1860"], rel, id => new DocumentRecord { DocId = id, DocType = "act", CopySha = new string('0', 64),
            Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() }, d => (d == "act-ipc-1860" ? was : now) is { } h ? new("1", h, 1) : null));
        Assert.Equal((named, named), (pair.OldProvision is not null, pair.NewProvision is not null));
    }

    [Theory]
    [InlineData("a soldier is handed to a magistrate", true)]
    [InlineData("handed over to the civil police", true)]
    [InlineData("the document was handed to him", false)]
    public void HandingToACivilAuthorityMeansDelivery(string q, bool expected) => Assert.Equal(expected, PlainWords.For(q).Contains("delivery"));
}

/// R1.1: plain words for what the Army Act's headings print. Wording here is not taken from the development questions.
public class PlainWordHeadingTests
{
    [Theory]
    [InlineData("The gunner was AWOL for five days.", "absence without leave")]
    [InlineData("He never reported back to his unit after leave.", "absence without leave")]
    [InlineData("A sapper slapped a senior JCO.", "striking or threatening superior officers")]
    [InlineData("The instructor beat a recruit.", "ill-treating a subordinate")]
    [InlineData("She would not obey the order.", "disobedience to superior officer")]
    [InlineData("He sold his service pistol.", "making away with equipment")]
    [InlineData("Is this a case of embezzlement?", "offences in respect of property")]
    [InlineData("He forged a leave certificate.", "falsifying official documents and false declaration")]
    [InlineData("Can he be tried twice?", "prohibition of second trial")]
    [InlineData("Is it too late for him to be tried?", "period of limitation for trial")]
    [InlineData("He has retired. Can he still be tried? He retired and may be tried.", "liability of offender who ceases to be subject to act")]
    [InlineData("How long can he be kept under arrest?", "duty of commanding officer in regard to detention")]
    public void APlainPhraseStandsForThePrintedWords(string q, string printed) => Assert.Contains(printed, PlainWords.For(q));

    [Theory]
    [InlineData("What is the rate of disability pension?")]
    [InlineData("Who may grant casual leave?")]
    [InlineData("What does section 63 say?")]
    [InlineData("A soldier ran away in the face of the enemy.")]      // offences in relation to the enemy, not desertion
    public void OtherQuestionsAddNothing(string q) => Assert.Empty(PlainWords.For(q));

    [Fact] public void TheSectionWhoseHeadingPrintsTheWordsLeads()
    {
        static ProvisionUnit U(string doc, string n, string h, int first, bool omitted = false) => new(doc + "#s" + n, 0, doc, "X", "section", n, h, omitted, 1, first, [first], false);
        ProvisionUnit[] units = [U("act-army-1950", "38", "Desertion and aiding desertion", 1), U("act-army-1950", "40", "Striking or threatening superior officers", 2),
            U("act-army-1950", "75", "Desertion in the field", 3, omitted: true), U("act-air-force-1950", "38", "Desertion and aiding desertion", 4), U("act-army-1950", "113", "Composition of general court-martial", 5),
            U("act-army-1950", "114", "Composition of district court-martial", 6)];
        Assert.Equal(["38"], SearchService.PlainHeadings(units, ["desertion"], []).Select(h => h.Unit.Number));      // not the omitted one, not another service's
        var ranked = new ProvisionHit(units[5], "ranked", 3, []);
        Assert.Equal(["114", "113"], SearchService.PlainHeadings(units, ["composition of court-martial"], [ranked, ranked]).Select(h => h.Unit.Number));
        Assert.Empty(SearchService.PlainHeadings(units, [], [ranked]));
    }
}

/// R1.1: shape of the research agent's statute lane (SearchService.LanePassages, used by AgentCandidates): one opening
/// passage from each of several provisions, not two passages of one. Measured on the development sets in
/// legal_knowledge/audit_work/R11-RETRIEVAL. Constructed provision hits (no site needed).
public class AgentStatuteLaneTests
{
    static ProvisionHit Hit(string n, bool omitted, params int[] passages) =>
        new(new ProvisionUnit("act-x#s" + n, 0, "act-x", "X Act", "section", n, "heading " + n, omitted, 1, passages[0], passages, false), "ranked", 1, []);

    static readonly ProvisionHit[] Hits = { Hit("39", false, 10, 11, 12), Hit("40", true, 20, 21), Hit("80", false, 30, 31), Hit("82", false, 40), Hit("91", false, 50, 51) };

    [Fact] public void OnePassageFromEachOfSeveralProvisions()
    {
        var seen = new HashSet<int>();
        Assert.Equal(new[] { 10, 30, 40 }, SearchService.LanePassages(Hits, 3, 1, _ => true, seen));   // omitted s.40 skipped
        Assert.Equal(new HashSet<int> { 10, 30, 40 }, seen);
    }

    [Fact] public void R1ShapeTookTwoPassagesOfOneProvision()
    {
        Assert.Equal(new[] { 10, 11 }, SearchService.LanePassages(Hits, 2, 2, _ => true, new HashSet<int>()));
        Assert.Equal(new[] { 10, 30 }, SearchService.LanePassages(Hits, 2, 1, _ => true, new HashSet<int>()));
    }

    [Fact] public void AdmissionAndSeenAreRespected()
    {
        var seen = new HashSet<int> { 30 };
        Assert.Equal(new[] { 40, 50 }, SearchService.LanePassages(Hits, 2, 1, p => p != 10, seen));
    }

    [Fact] public void DefaultsAreTheMeasuredShape()
    {
        var svc = new SearchService(SearchIndex.Build(Syn.Gen), _ => false);
        Assert.Equal((3, 2, 1), (svc.AgentLaneDivisor, svc.AgentLaneMin, svc.AgentLanePassagesPerProvision));
    }
}

/// R1.1 PE-13: the research agent prefers the service its question concerns. Derivation of that service from the cue's
/// instruments, and the stable "other service last" order of statute-lane provisions (plain ranking uses the search
/// page's ServicePreference, covered by C14SearchTests). Measured on the RC-3 corpus with bench/RetrievalEval.
public class AgentServicePreferenceTests
{
    [Fact] public void TheCueGivesAServiceOnlyWhenItsInstrumentsShareOne()
    {
        Assert.Equal("army", SearchService.SingleService(new string?[] { "army", "army" }));
        Assert.Null(SearchService.SingleService(new string?[] { "army", "navy" }));
        Assert.Null(SearchService.SingleService(new string?[] { null }));       // a general instrument (AFT Act)
        Assert.Null(SearchService.SingleService(Array.Empty<string?>()));       // no cue
    }

    [Fact] public void OtherServicesGoLastAndNothingIsDropped()
    {
        var items = new List<(string Id, string? Svc)> { ("af39", "airforce"), ("aa39", "army"), ("aft14", null), ("na49", "navy"), ("ar22", "army") };
        var o = SearchService.OtherServiceLast(items, x => x.Svc, "army").Select(x => x.Id).ToList();
        Assert.Equal(new[] { "aa39", "aft14", "ar22", "af39", "na49" }, o);
        Assert.Same(items, SearchService.OtherServiceLast(items, x => x.Svc, null));   // no service: unchanged
    }
}

/// R1.1 item 1.1 (PE-15): a question about an earlier time or an omission keeps omitted provisions in the statute lane.
public class HistoricalCueTests
{
    [Theory]
    [InlineData("Was field punishment available under the Army Act in 1990, and is it available today?")]
    [InlineData("A civil offence was committed by a soldier in March 2024. Is he charged under the IPC?")]
    [InlineData("Is section 127 still in force?")]
    [InlineData("Which sections of the Army Act were omitted?")]
    public void HistoricalQuestionsAreCued(string q) => Assert.True(SearchService.HistoricalCue(q));

    [Theory]
    [InlineData("What is the punishment for desertion under the Army Act 1950?")]
    [InlineData("Who can convene a General Court Martial under the Army Rules 1954?")]
    [InlineData("What did Act 37 of 1992 change?")]
    [InlineData("What is the 1954 Rules procedure for a summary of evidence?")]
    [InlineData("A sepoy overstayed leave by 45 days. What are my options?")]
    public void InstrumentYearsAndPresentTenseAreNot(string q) => Assert.False(SearchService.HistoricalCue(q));

    [Fact] public void OmittedProvisionsAreTakenOnlyWhenAsked()
    {
        static ProvisionHit Hit(string n, bool omitted, int p) =>
            new(new ProvisionUnit("act-x#s" + n, 0, "act-x", "X Act", "section", n, "heading " + n, omitted, 1, p, new[] { p }, false), "ranked", 1, []);
        var hits = new[] { Hit("75", true, 1), Hit("76", true, 2), Hit("80", false, 3) };
        Assert.Equal(new[] { 3 }, SearchService.LanePassages(hits, 3, 1, _ => true, new()));
        Assert.Equal(new[] { 1, 2, 3 }, SearchService.LanePassages(hits, 3, 1, _ => true, new(), includeOmitted: true));
    }
}

/// Codex review on #124: the agent's service comes from service and rank words, not from procedure cues.
public class AgentServiceWordTests
{
    [Fact] public void AProcedureCueDoesNotSetTheService()
    {
        Assert.Equal(new[] { "Air Force Act 1950" }, SearchService.ServiceWordCues("What is the summary of evidence procedure for an airman?").Distinct());
        Assert.Empty(SearchService.ServiceWordCues("What rights does an officer have at a court of inquiry?"));
        Assert.Equal(new[] { "Army Act 1950" }, SearchService.ServiceWordCues("A sepoy overstayed leave by 45 days.").Distinct());
        // words of two services: two instruments, so SingleService gives no preference
        Assert.Equal(2, SearchService.ServiceWordCues("Can a sailor be tried with a sepoy?").Distinct().Count());
    }
}

/// Codex review on #124: every explicitly named instrument counts toward the agent's service; a cross-service comparison
/// sets no preference. A stand-in resolver maps instrument phrases to services as the RC-3 catalogue does.
public class AgentServiceOfTests
{
    static IReadOnlyCollection<string?>? Fake(IReadOnlyList<string> phrase) => string.Join(' ', phrase).ToLowerInvariant() switch
    {
        "army act" or "army act 1950" or "the army act" => new[] { "army" },
        "army rules" or "army rules 1954" or "the army rules" => new[] { "army" },
        "air force act" or "air force act 1950" or "the air force act" => new[] { "airforce" },
        "navy act" or "navy act 1957" or "the navy act" => new[] { "navy" },
        "armed forces tribunal act" or "armed forces tribunal act 2007" => new string?[] { null },
        _ => null,
    };

    [Theory]
    [InlineData("How do the Army Act and Air Force Act differ on desertion?", null)]
    [InlineData("Compare the Navy Act 1957 with the Army Act 1950 on summary trials", null)]
    [InlineData("Is the Air Force Act wording the same as the Army Act for absence without leave?", null)]
    [InlineData("What does the Army Act say about desertion, and do the Army Rules add anything?", "army")]
    [InlineData("Under the Air Force Act, can an airman be tried twice?", "airforce")]
    [InlineData("Under the Army Act, what happens when an airman is attached to an Army unit?", "army")]   // a named instrument wins over rank words
    [InlineData("Does the Armed Forces Tribunal Act allow a sailor to appeal?", null)]                      // a general instrument sets none
    [InlineData("What is the summary of evidence procedure for an airman?", "airforce")]
    [InlineData("Can a sailor be tried with a sepoy?", null)]
    [InlineData("A sepoy overstayed leave by 45 days.", "army")]
    [InlineData("What rights does an officer have at a court of inquiry?", null)]
    public void ServiceOfQuestion(string q, string? expected) => Assert.Equal(expected, SearchService.AgentServiceOf(q, Fake));
}

/// R1.1 MIML configuration 3: the Manual paragraph map (locator level, committed WS-C-MML index) parses and guides.
public class MimlNavigationTests(Xunit.Abstractions.ITestOutputHelper log)
{
    static string IndexPath()
    {
        var d = new DirectoryInfo(AppContext.BaseDirectory);
        while (d is not null && !File.Exists(Path.Combine(d.FullName, "legal_knowledge/audit_work/WS-C-MML/mml1_para_index.csv"))) d = d.Parent;
        return Path.Combine(d!.FullName, "legal_knowledge/audit_work/WS-C-MML/mml1_para_index.csv");
    }

    [Fact] public void ParagraphIndexParsesAndCitingParagraphsAreKept()
    {
        var nav = MimlNavigation.FromParagraphIndexCsv(File.ReadAllText(IndexPath()));
        Assert.InRange(nav.Paragraphs.Count, 100, 352);                         // only paragraphs that cite a provision
        Assert.All(nav.Paragraphs, p => Assert.DoesNotContain("wording withheld", p.Headings));
        Assert.All(nav.Paragraphs.SelectMany(p => p.Sections), s => Assert.Matches(@"^s\.\d+[A-Z]?$", s));
        Assert.All(nav.Paragraphs.SelectMany(p => p.Rules), r => Assert.Matches(@"^r\.\d+[A-Z]?$", r));
        foreach (var q in new[] { "What rights does an officer have at a court of inquiry?", "A sepoy overstayed his leave by 45 days.",
                                  "What must the CO do when hearing a charge?", "Can a jawan with red ink entries be discharged?",
                                  "What is the time limit for trial by court martial?" })
            foreach (var m in nav.Match(q))
                log.WriteLine($"{q} -> {m.Paragraph.Locator} [{string.Join(",", m.Matched)}] {string.Join(";", m.Paragraph.Sections.Concat(m.Paragraph.Rules))}");
    }

    [Fact] public void FewerThanTwoSharedWordsDoNotMatch()
    {
        var nav = new MimlNavigation(new[] { new MimlParagraph("p1", "Court of inquiry procedure", new string[0], new[] { "r.177" }) });
        Assert.Single(nav.Match("court of inquiry"));
        Assert.Empty(nav.Match("inquiry"));
        Assert.Empty(new MimlNavigation(new[] { new MimlParagraph("p2", "No citation here", new string[0], new string[0]) }).Paragraphs);
    }
}

/// R1.1 current-law rules of the research agent.
public class CurrentLawTests
{
    [Theory]
    [InlineData("Which IPC section covers theft committed in August 2024?", true)]
    [InlineData("Which IPC section covers theft committed in June 2024?", false)]
    [InlineData("An offence in March 2023 under the Indian Penal Code", false)]
    [InlineData("Offences of May 2024 and August 2024 under the IPC", false)]
    [InlineData("Theft in 2024 under the IPC", false)]
    [InlineData("Theft in 2025 under the IPC", true)]
    [InlineData("Which CrPC provisions apply today?", true)]
    [InlineData("What does the Indian Penal Code say about theft?", false)]
    [InlineData("What was the rule in 2015 and what is it now under the IPC?", false)]
    public void SuccessorNeedsAPresentOrLaterDate(string q, bool expected) => Assert.Equal(expected, CurrentLaw.Successors(q, q).Count > 0);

    [Fact] public void SuccessorQueryNamesTheNewCodeAndDropsTheOldSectionNumber()
    {
        const string q = "Does section 379 of the Indian Penal Code apply to theft today?";
        var s = Assert.Single(CurrentLaw.Successors(q, q));
        Assert.Equal("act-bns-2023", s.NewDoc);
        Assert.Contains("Bharatiya Nyaya Sanhita", s.Query);
        Assert.DoesNotContain("379", s.Query);
        Assert.Equal("act-bsa-2023", Assert.Single(CurrentLaw.Successors("confession", "Does the Evidence Act apply this year?")).NewDoc);
        Assert.Empty(CurrentLaw.Successors("desertion", "What is the punishment for desertion today?"));
    }

    [Theory]
    [InlineData("What does the Regulations for the Army say about leave?", "Regulations for the Army")]
    [InlineData("regulations for the air force 1964", "Regulations for the air force")]
    public void ServiceRegulationsAreRecognised(string q, string name) => Assert.Equal(name, Assert.Single(CurrentLaw.ServiceRegulationsNamed(q)));

    [Fact] public void OmittedSubjectNeedsItsWholeHeading()
    {
        Assert.True(CurrentLaw.AsksAboutOmitted("Field punishment.", "Can a CO award field punishment to a sepoy?"));
        Assert.False(CurrentLaw.AsksAboutOmitted("Field punishment.", "What punishment can a CO award?"));
        Assert.False(CurrentLaw.AsksAboutOmitted("Omitted", "What was omitted?"));
        Assert.False(CurrentLaw.AsksAboutOmitted("Arrest", "Who can order arrest?"));                // one word is too weak
    }
}

/// R1.1 labels telling original and repealed law from current law.
public class LawStatusTests
{
    static readonly string?[] Held = { "The Army Act, 1950", "Army Rules,1954", null };

    [Theory]
    [InlineData("notification", "Army Act 1950 as enacted, Gazette Extraordinary No.306 of 1950", true)]
    [InlineData("notification", "Army Rules, 1954", true)]
    [InlineData("rules", "Army Rules,1954", false)]             // the consolidated text itself
    [InlineData("notification", "Corrigendum", false)]
    [InlineData("notification", null, false)]
    [InlineData("judgment", "The Army Act, 1950", false)]
    public void OriginalTextIsRecognised(string type, string? title, bool expected) =>
        Assert.Equal(expected, Mimamsa.Core.Statutes.LawStatus.IsOriginalText(type, title, Held));
}

/// R1.1 experiment: reserved judgment places in an answer.
public class ReservedJudgmentTests
{
    static Passage P(string doc) => new(doc, "p1", 1, 0, 1, null, "x");
    static bool J(Passage p) => p.DocId[0] == 'j';
    static string Run(string selected, string cand, int n, int max = 6) => string.Join(" ", ResearchAgent.WithJudgments(
        selected.Split(' ').Select(x => (P(x.TrimEnd('!')), x.EndsWith('!') ? EvidenceRole.CONTRARY : EvidenceRole.RELEVANT)).ToList(),
        cand.Split(' ').Select(P).ToList(), max, n, J).Select(x => x.Item1.DocId));

    [Theory]
    [InlineData("s1 s2 s3 s4 s5 s6 j1 j2", "s1 s2 s3 s4 s5 s6 j1 j2", 0, "s1 s2 s3 s4 s5 s6 j1 j2")]    // off: untouched
    [InlineData("s1 s2 s3 s4 s5 s6 j1 j2", "s1 s2 s3 s4 s5 s6 j1 j2", 2, "s1 s2 s3 s4 j1 j2")]
    [InlineData("s1 j1 s3 s4 s5 s6", "s1 j1 s3 s4 s5 s6 j2", 1, "s1 j1 s3 s4 s5 s6")]                       // already met
    [InlineData("s1 s2 s3 s4 s5 s6", "s1 s2 s3 s4 s5 s6", 2, "s1 s2 s3 s4 s5 s6")]                          // none available
    [InlineData("s1 s2 s3 s4 s5 s6!", "s1 s2 s3 s4 s5 s6 j1", 1, "s1 s2 s3 s4 s6 j1")]                      // contrary stays
    [InlineData("s1 s2", "s1 s2 j1", 1, "s1 s2 j1")]                                                         // room left: nothing removed
    public void MissingJudgmentsReplaceTheLastStatutePassages(string sel, string cand, int n, string expected) => Assert.Equal(expected, Run(sel, cand, n));

    [Fact] public void TheFirstPassageAlwaysStays() => Assert.Equal("s1", Run("s1 s2", "s1 s2 j1", 1, max: 1));
}

/// R1.1: labels and statements drawn from what a passage or a question names.
public class PassageNamingTests
{
    static (string, string, string?, string, Func<IEnumerable<(int, string)>>) J(string id, string? date, string head, string text = "") =>
        (id, id, date, head, () => new[] { (1, head), (2, text) });

    [Theory]
    [InlineData("Case X v. Y (2015) 6 SCC 773 : [2015] 4 SCR 676 – held not correct law.", "2023-03-21", true)]
    [InlineData("[2015] 4 S.C.R. 676 overruled", "2023-03-21", true)]
    [InlineData("[2015] 4 SCR 676 – referred to.", "2023-03-21", false)]
    [InlineData("[2015] 5 SCR 676 – overruled", "2023-03-21", false)]          // another report
    [InlineData("[2015] 4 SCR 676 – overruled", "2014-01-01", false)]          // not a later decision
    [InlineData("[2015] 4 SCR 676 – overruled", null, false)]                  // date unknown: nothing said
    public void LaterTreatmentIsTakenOnlyFromAPrintedEntry(string text, string? date, bool labelled)
    {
        var r = Mimamsa.Core.Statutes.LaterTreatment.Build(new[] { J("old", "2015-03-11", "[2015] 4 S.C.R. 676 A v. B"), J("new", date, "[2023] 3 S.C.R. 601 C v. D", text) });
        Assert.Equal(labelled, r.ContainsKey("old"));
        if (labelled) Assert.Equal(("new", 2), (r["old"].LaterDocId, r["old"].Page));
    }

    [Fact] public void ACitationSharedByTwoHeldJudgmentsLabelsNeither() =>
        Assert.Empty(Mimamsa.Core.Statutes.LaterTreatment.Build(new[] { J("a", "2015-03-11", "[2015] 4 SCR 676"), J("b", "2015-03-11", "[2015] 4 SCR 676"),
            J("new", "2023-03-21", "[2023] 3 SCR 601", "[2015] 4 SCR 676 overruled") }));

    [Theory]
    [InlineData("tried under the Code of Criminal Procedure, 1973", 1)]
    [InlineData("tried under the Code of Criminal Procedure, 1898", 0)]
    [InlineData("an offence under section 302 IPC", 1)]
    [InlineData("the Ranbir Penal Code", 0)]
    [InlineData("the Bankers' Books Evidence Act, 1891", 0)]
    [InlineData("the Bharatiya Nyaya Sanhita", 0)]
    public void ReplacedCodesAreNamedOnlyWhenMeant(string text, int n) => Assert.Equal(n, CurrentLaw.ReplacedCodesNamed(text).Count);

    [Theory]
    [InlineData("Does the Army Act apply to an Agniveer in the same way?", "Agniveer")]
    [InlineData("Agniveer discipline rules", "")]                                // opens the sentence: capital says nothing
    [InlineData("what does the CO do?", "")]
    [InlineData("Is a soldier under the Agnipath scheme entitled to pension?", "Agnipath")]
    [InlineData("Can every Agniveer be tried by a summary court-martial?", "Agniveer")]
    [InlineData("On 3 May Sepoy Anand Verma was arrested. His wife, Lakshmi, wrote to the CO.", "")]   // people are not looked up
    [InlineData("Can the CO punish Havildar Verma for this?", "")]
    [InlineData("The complaint names a Verma Travels bus.", "")]
    public void NamedWordsAreCapitalisedInsideASentence(string q, string expected) => Assert.Equal(expected, string.Join(",", CurrentLaw.NamedWords(q)));

    [Theory]
    [InlineData("The MIML note and the current rule differ. Which do I follow?", true)]
    [InlineData("What does the MIML say about arrest?", false)]
    [InlineData("What does the rule say about arrest?", false)]
    public void ManualComparedWithTheRule(string q, bool expected) => Assert.Equal(expected, CurrentLaw.ComparesManual(q));

    [Theory]
    [InlineData("govern handing a soldier over to a magistrate", "delivery,delivery of offender,delivery to commanding officers")]
    [InlineData("Can pay be cut for absence?", "deductions from pay and allowances,stoppages of pay and allowances,forfeiture of pay and allowances")]
    [InlineData("Can the CO stop his pay?", "deductions from pay and allowances,stoppages of pay and allowances,forfeiture of pay and allowances")]
    [InlineData("What pay does a sepoy draw?", "")]
    [InlineData("Who takes over command?", "")]
    public void PlainPhrasesReachTheStatutesWords(string q, string words) => Assert.Equal(words, string.Join(",", PlainWords.For(q)));

    static readonly Mimamsa.Core.Statutes.OmittedSubjects Omitted = new(new[]
    {
        new Mimamsa.Core.Statutes.OmittedProvision("act-army-1950", "75", "Field punishment.", 27),
        new Mimamsa.Core.Statutes.OmittedProvision("act-army-1950", "127", "Successive trials by a criminal court and court-martial.", 36),
        new Mimamsa.Core.Statutes.OmittedProvision("rules-army-rules-1954", "25", "Omitted", 45),
    }, new[] { "13. As to an “abstract of evidence”, see AR 25(2). 14. As to a “friend of the accused”, see AR 95." });

    [Theory]
    [InlineData("he may award field punishments for this", "75")]
    [InlineData("the summary or abstract of evidence must be read", "25")]          // term taken from the held note
    [InlineData("successive trials by a criminal court and a court-martial", "127")]
    [InlineData("see AR 25(2)", "25")]
    [InlineData("see AA s. 127 and AR 22", "127")]
    [InlineData("see AR 250 and AR 22", "")]
    [InlineData("the friend of the accused", "")]                                    // its rule is not omitted
    [InlineData("punishment in the field", "")]
    [InlineData("75. [Field punishment.] Omitted by the Army (Amendment) Act, 1992", "")]   // the omission line itself
    public void MentionsOfOmittedProvisionsComeFromTheHeldText(string text, string numbers) =>
        Assert.Equal(numbers, string.Join(",", Omitted.In(text, _ => true).Select(m => m.Provision.Number)));

    static DocumentRecord Doc(string id, string title, string? note) => new()
    {
        DocId = id, DocType = "rules", Title = title, CorpusStatusNote = note, CopySha = "x", Completeness = "COMPLETE", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new(),
    };

    [Theory]
    [InlineData("Which entitlement rules apply?", "", true)]
    [InlineData("Is the disability attributable?", "r2", true)]          // an edition is among the passages shown
    [InlineData("Is the disability attributable?", "r9", false)]
    public void KnownEditionsAreListedWithTheOnesNotHeld(string q, string shown, bool listed)
    {
        const string n = "Three editions are known (1982, 2008, 2023); which applies turns on the date of the case.";
        var r = Mimamsa.Core.Statutes.Editions.For(q, new[] { shown }, new[] { Doc("r1", "Entitlement Rules for Awards, 2008", n), Doc("r2", "Entitlement Rules for Pension, 2023, with the Guide, 2023", n), Doc("r9", "Army Rules,1954", null) });
        Assert.Equal(listed, r.Count == 1);
        if (listed) { Assert.Equal("2023,2008", string.Join(",", r[0].Held.Select(h => h.Year))); Assert.Equal("1982", Assert.Single(r[0].NotHeld)); }
    }

    [Theory]
    [InlineData("conferred by section 184 of the Navy Act, 1957, Agniveers shall", "Navy")]
    [InlineData("conferred by section 12 of the Air Force Act, 1950", "Air Force")]
    [InlineData("the Army Act and the Navy Act", null)]
    [InlineData("Agniveers shall form a rank", null)]
    public void ServiceIsTakenFromThePassage(string text, string? service) => Assert.Equal(service, SearchService.ServiceNamed(text));

    [Fact] public void EditionsWorkForAnyInstrumentWhoseRecordNamesThem()
    {
        var d = new[] { Doc("p", "Pension Regulations for the Army, Part I, 2008", "Two editions are known (1961, 2008); check the date."), Doc("q", "Adjustment Rules, 1978", "Gazette text not held.") };
        var guide = new[] { Doc("g", "Entitlement Rules for Awards, 2023, with the Guide to Medical Officers, 2023", "Two editions are known (2008, 2023); check the date.") };
        Assert.False(Assert.Single(Assert.Single(Mimamsa.Core.Statutes.Editions.For("What does the Guide to Medical Officers say?", [], guide, _ => false)).Held).TextUsed);
        Assert.Empty(Mimamsa.Core.Statutes.Editions.For("Is there a guide for medical officers?", [], guide));
        var r = Assert.Single(Mimamsa.Core.Statutes.Editions.For("What do the Pension Regulations and Adjustment Rules say?", Array.Empty<string>(), d));
        Assert.Equal(("Pension Regulations", "1961"), (r.Name, Assert.Single(r.NotHeld)));
        Assert.Contains("the 2008 edition", r.Source);                              // the statement names its record
    }

    [Fact] public void CommencementIsReadFromTheNotification()
    {
        var a = Mimamsa.Core.Statutes.StatuteRelations.Appointment("NOTIFICATION\nNew Delhi, the 23rd February, 2024\nS.O. 850(E).—In exercise of the powers conferred by sub-section (2) of section 1 of the Bharatiya\nNyaya Sanhita, 2023 (45 of 2023), the Central Government hereby appoints the 1st day of July, 2024 as the\ndate on which the provisions of the said Sanhita, except the provision of sub-section (2) of section 106,\nshall come into force.")!.Value;
        Assert.Equal(("45 of 2023", "S.O. 850(E)", "1 July 2024", "23 February 2024", "except the provision of sub-section (2) of section 106"), (a.Act, a.Number, a.Date, a.Dated, a.Except));
        // part of an Act only, or a different power: not read as the Act's commencement
        Assert.Null(Mimamsa.Core.Statutes.StatuteRelations.Appointment("S.R.O. 10(E)— In exercise of the powers conferred by sub-section(2) of section 1 of the Jan Vishwas (Amendment of Provisions) Act, 2026 (8 of 2026), the Central Government hereby appoints the 24th day of June, 2026 as the date on which the provisions of the said Act, in so far as it relates to serial number 16, shall come into force."));
        Assert.Null(Mimamsa.Core.Statutes.StatuteRelations.Appointment("S.R.O. 19(E).—In exercise of the powers conferred by section 12 of the Air Force Act, 1950 (45 of 1950), the Central Government hereby notifies"));
    }

    // the operative text of the three held notifications, S.O. 850(E), 848(E) and 849(E), copied from the served text
    static readonly string[] Notifications =
    {
        "New Delhi, the 23rd February, 2024\n\nS.O. 850(E).—In exercise of the powers conferred by sub-section (2) of section 1 of the Bharatiya\nNyaya Sanhita, 2023 (45 of 2023), the Central Government hereby appoints the 1st day of July, 2024 as the\ndate on which the provisions of the said Sanhita, except the provision of sub-section (2) of section 106,\nshall come into force.",
        "New Delhi, the 23rd February, 2024\n\nS.O. 848(E).—In exercise of the powers conferred by sub-section (3) of section 1 of the Bharatiya\nNagarik Suraksha Sanhita, 2023 (46 of 2023), the Central Government hereby appoints the 1st day of July,\n2024 as the date on which the provisions of the said Sanhita, except the provisions of the entry relating to\nsection 106(2) of the Bharatiya Nyaya Sanhita, 2023, in the First Schedule, shall come into force.",
        "New Delhi, the 23rd February, 2024\n\nS.O. 849(E).— In exercise of the powers conferred by sub-section (3) of section 1 of the Bharatiya\nSakshya Adhiniyam, 2023 (47 of 2023), the Central Government hereby appoints the 1st day of July, 2024\nas the date on which the provisions of the said Adhiniyam, shall come into force.",
    };

    [Fact] public void TheFixedOrderingDateIsTheOneEveryNotificationAppoints()
    {
        var a = Notifications.Select(t => Mimamsa.Core.Statutes.StatuteRelations.Appointment(t)!.Value).ToList();
        Assert.Equal(new[] { "45 of 2023", "46 of 2023", "47 of 2023" }, a.Select(x => x.Act));
        Assert.All(a, x => Assert.Equal(CurrentLaw.Commencement, DateOnly.ParseExact(x.Date, "d MMMM yyyy", System.Globalization.CultureInfo.InvariantCulture)));
        Assert.Equal("106|106(2)|", string.Join("|", a.Select(x => string.Join(",", Mimamsa.Core.Statutes.StatuteRelations.ExceptedSections(x.Except)))));
        Assert.True(CurrentLaw.AfterCommencement("in July 2024"));        // the month rule uses the same date
        Assert.False(CurrentLaw.AfterCommencement("in June 2024"));
    }

    [Theory]
    [InlineData("Theft in March 2023: does the Indian Penal Code apply?")]
    [InlineData("Conduct in May 2024, trial in August 2025: does the IPC apply?")]        // one earlier date is enough
    [InlineData("A trial pending in 2023 under the CrPC continues today. Which code?")]
    [InlineData("Does the Evidence Act apply to a court-martial?")]                          // no date
    [InlineData("Conduct in 2024 under the IPC")]                                             // month not given
    public void EarlierOrUndatedQuestionsAreNotReordered(string q) => Assert.Empty(CurrentLaw.Successors(q, q));

    [Theory]
    [InlineData("Is the charge framed under the Indian Penal Code or the new law?", "", "act-bns-2023")]
    [InlineData("Which evidence law applies to it?", "", "act-bsa-2023")]
    [InlineData("Which criminal procedure code applies?", "", "act-bnss-2023")]
    [InlineData("May the CO hear this charge?", "act-ipc-1860", "act-bns-2023")]      // an old code is among the passages shown
    [InlineData("How is a summary of evidence recorded?", "", "")]
    public void ChangedCodesAreShownAsPairs(string q, string shown, string expected)
    {
        var rel = new Mimamsa.Core.Statutes.StatuteRelations { Instruments = [], FamilyOfDoc = new Dictionary<string, string>(), Edges = [],
            Notices = new Dictionary<string, List<Mimamsa.Core.Statutes.StatuteNotice>>(), CommanderTasks = [], TableStatus = new Dictionary<string, string>() };
        var r = Mimamsa.Core.Statutes.CodeChange.For(q, new[] { shown }, rel, id => Doc(id, id, null));
        Assert.Equal(expected, string.Join(",", r.Select(x => x.NewDocId)));
        Assert.All(r, x => Assert.Null(x.Commencement));                                  // nothing is said without a held notice
        Assert.Empty(Mimamsa.Core.Statutes.CodeChange.For(q, new[] { shown }, rel, _ => null));
    }

    [Fact] public void AStatusLabelNeverNamesADocumentTheCallerMayNotSee()
    {
        var by = new Mimamsa.Core.Statutes.RelationEvidence("newcode", 2, "q"); var note = new Mimamsa.Core.Statutes.RelationEvidence("notif", 1, "q");
        var rel = new Mimamsa.Core.Statutes.StatuteRelations { Instruments = [], FamilyOfDoc = new Dictionary<string, string> { ["old"] = "f1", ["newcode"] = "f2" }, Edges = [],
            Notices = new Dictionary<string, List<Mimamsa.Core.Statutes.StatuteNotice>> { ["f1"] = [new("repealed_by", "Repealed by the Secret Code", "x", by, "b")],
                ["f2"] = [new("commencement_notification", "t", "Secret notification appoints a day.", note, "b")] }, CommanderTasks = [], TableStatus = new Dictionary<string, string>() };
        var later = new Dictionary<string, Mimamsa.Core.Statutes.LaterDecision> { ["sc-1"] = new("sc-2", "Secret v State", "2020-01-01", 3, "overruled", "Secret quote") };
        Mimamsa.Core.Statutes.LawStatusLabel? L(string id, params string[] hidden) =>
            Mimamsa.Core.Statutes.LawStatus.ForPassage(id, "text", rel, new Dictionary<string, DocumentRecord>(), later, _ => [], null, x => !hidden.Contains(x));
        Assert.Contains("Secret Code", L("old")!.Text); Assert.Contains("Secret notification", L("old")!.Text); Assert.Contains("Secret v State", L("sc-1")!.Text);
        foreach (var (l, code) in new[] { (L("old", "newcode"), "repealed"), (L("sc-1", "sc-2"), "later_decision") })
        {
            Assert.Equal(code, l!.Code);                                        // the warning stays
            Assert.DoesNotContain("Secret", l.Label + l.Text); Assert.Null(l.Repeal); Assert.DoesNotContain("2020", l.Text);
        }
        Assert.DoesNotContain("Secret notification", L("old", "notif")!.Text);
        Assert.Null(L("newcode", "notif"));
    }

    [Theory] [InlineData(true)] [InlineData(false)]
    public void SavingsWordsAreShownOnlyFromACopyThatMayBeQuoted(bool quotable)
    {
        var rel = new Mimamsa.Core.Statutes.StatuteRelations { Instruments = [], FamilyOfDoc = new Dictionary<string, string> { ["act-ipc-1860"] = "f1" }, Edges = [],
            Notices = new Dictionary<string, List<Mimamsa.Core.Statutes.StatuteNotice>> { ["f1"] = [new("savings_transitional", "t", "x", new("act-bns-2023", 9, "printed words"), "b")] },
            CommanderTasks = [], TableStatus = new Dictionary<string, string>() };
        var bns = Doc("act-bns-2023", "The Bharatiya Nyaya Sanhita, 2023", null); bns.DerivativeQuotingPermitted = quotable;
        var s = Assert.Single(Mimamsa.Core.Statutes.CodeChange.For("Is it under the Indian Penal Code?", [], rel, id => id == bns.DocId ? bns : Doc(id, id, null))).Savings!;
        Assert.Equal(bns.QuotingPermitted ? "printed words" : "", s.Quote);
        Assert.Equal(quotable, bns.QuotingPermitted);
        Assert.Equal((bns.DocId, 9), (s.DocId, s.Page));                          // the link stays
    }

    [Fact] public void ANoticeDoesNotNameAnotherCodeTheCallerMayNotSee()
    {
        var ap = Mimamsa.Core.Statutes.StatuteRelations.Appointment(Notifications[1])!.Value;                 // S.O. 848(E) excepts an entry about another code
        var docs = new[] { Doc("act-bns-2023", "The Bharatiya Nyaya Sanhita, 2023", null), Doc("act-bnss-2023", "The Bharatiya Nagarik Suraksha Sanhita, 2023", null) };
        var names = Mimamsa.Core.Statutes.StatuteRelations.NamedIn(ap.Except, docs);
        Assert.Equal("act-bns-2023", Assert.Single(names));
        var n = new Mimamsa.Core.Statutes.StatuteNotice("commencement_notification", "t", $"It commences on {ap.Date}, {ap.Except}.", new("notif", 1, ap.Quote), "b")
            { Names = names, Without = $"It commences on {ap.Date}, with an exception that cannot be shown here." };
        var rel = new Mimamsa.Core.Statutes.StatuteRelations { Instruments = [], FamilyOfDoc = new Dictionary<string, string> { ["act-bnss-2023"] = "f2" }, Edges = [],
            Notices = new Dictionary<string, List<Mimamsa.Core.Statutes.StatuteNotice>> { ["f2"] = [n] }, CommanderTasks = [], TableStatus = new Dictionary<string, string>() };
        string? Change(string hidden) => Assert.Single(Mimamsa.Core.Statutes.CodeChange.For("Which criminal procedure code applies?", [], rel, id => id == hidden ? null : Doc(id, id, null))).Commencement;
        string Passage(string hidden) => Mimamsa.Core.Statutes.LawStatus.ForPassage("act-bnss-2023", "303. Text.", rel, new Dictionary<string, DocumentRecord>(),
            new Dictionary<string, Mimamsa.Core.Statutes.LaterDecision>(), _ => [], ["303"], x => x != hidden) is { } l ? l.Text + l.Repeal?.Quote : "";
        foreach (var f in new Func<string, string?>[] { Change, Passage })
        {
            Assert.Contains("Nyaya Sanhita", f("-"));
            Assert.DoesNotContain("Nyaya", f("act-bns-2023")); Assert.Contains("an exception that cannot be shown here", f("act-bns-2023")); Assert.Contains("1 July 2024", f("act-bns-2023"));
        }
    }

    [Theory]
    [InlineData("bns", "106. Causing death by negligence.", "106", "commencement_excepted")]
    [InlineData("bns", "Whoever causes death by driving", "106", "commencement_excepted")]        // a later passage of the section
    [InlineData("bns", "303. Theft.", "303", "commencement")]
    [InlineData("bnss", "106(2) Causing death by rash driving: cognizable", "", "commencement_excepted")]
    [InlineData("bns", "303. Theft. See section 106(2) of the other Act", "303", "commencement")]             // a mention is not the section
    [InlineData("bnss", "seized under section 106(2) of this Sanhita", "107", "commencement")]                // this Act's own section 106(2)
    [InlineData("bnss", "106. Power of police officer to seize certain property.", "106", "commencement")]   // another Act's section 106
    public void ExceptedProvisionsAreNotLabelledInForce(string id, string text, string number, string code)
    {
        var e = new Mimamsa.Core.Statutes.RelationEvidence("n", 2, "q");
        List<Mimamsa.Core.Statutes.StatuteNotice> N() => [new("commencement_notification", "t", "Notification appoints 1 July 2024.", e, "b")];
        var rel = new Mimamsa.Core.Statutes.StatuteRelations { Instruments = [], FamilyOfDoc = new Dictionary<string, string> { ["bns"] = "f1", ["bnss"] = "f2" }, Edges = [],
            Notices = new Dictionary<string, List<Mimamsa.Core.Statutes.StatuteNotice>> { ["f1"] = N(), ["f2"] = N() }, CommanderTasks = [], TableStatus = new Dictionary<string, string>(),
            Commencements = new Dictionary<string, (DateOnly, IReadOnlyList<string>)> { ["f1"] = (CurrentLaw.Commencement, ["106"]), ["f2"] = (CurrentLaw.Commencement, ["106(2)"]) } };
        var l = Mimamsa.Core.Statutes.LawStatus.ForPassage(id, text, rel, new Dictionary<string, DocumentRecord>(), new Dictionary<string, Mimamsa.Core.Statutes.LaterDecision>(), _ => [], new[] { number });
        Assert.Equal(code, l!.Code);
    }

    [Theory]
    [InlineData("rules-army-rules-1954", "s.25", 1)]     // Rule 25 omitted, page on Act section 25: the notice shows
    [InlineData("rules-army-rules-1954", "r.25", 0)]     // the rule's own page
    [InlineData("act-army-1950", "r.25", 1)]             // Act section 25 omitted, page on Rule 25
    [InlineData("act-army-1950", "s.25", 0)]
    public void AManualPageHidesOnlyItsOwnOmittedProvision(string omittedIn, string pageId, int shown)
    {
        var o = new Mimamsa.Core.Statutes.OmittedSubjects(new[] { new Mimamsa.Core.Statutes.OmittedProvision(omittedIn, "25", "Delayed custody report.", 3) }, []);
        var u = new Mimamsa.Core.Manual.ManualUnit(pageId, Mimamsa.Core.Manual.ManualUnit.Provision, "g", "t", "25", "h", "", "As to the delayed custody report, see above.", [], null);
        Assert.Equal(shown, Mimamsa.Web.Api.ManualRemoved(u, (t, c) => o.In(t, _ => true, c)).Count);
    }

    [Fact] public void PageListsAreShortened() => Assert.Equal("1, 20–22, 62", Mimamsa.Core.Statutes.Editions.Ranges(new[] { 1, 20, 21, 22, 62 }));

    [Fact] public void TheManualsOmissionWarningsDoNotNeedTheAgentOrTheSearchIndex()
    {
        var ix = SearchIndex.Build(Syn.Gen);
        var browse = ProvisionIndex.Build(ix, false);
        var only = new SearchService(ix, _ => false) { BrowseProvisions = browse };
        Assert.Same(browse, only.DisplayProvisions);
        Assert.Equal(new SearchService(ix, _ => false) { Provisions = ProvisionIndex.Build(ix) }.OmittedItems, only.OmittedItems);
    }

    [Fact] public void NothingIsSaidWhenTheOmittingTextIsHidden() => Assert.Empty(Omitted.In("field punishment", _ => false));

    static Passage P(string id) => new(id, "p1", 1, 0, 1, null, "x");

    [Theory]
    [InlineData("s2 s3", "s1 s2 s3")]
    [InlineData("a1 s1 s3", "s1 a1 s3")]
    [InlineData("s1 s3", "-")]
    public void AProvisionNamedByItsHeadingIsShownFirst(string sel, string expected) => Assert.Equal(expected,
        ResearchAgent.WithLead(sel.Split(' ').Select(x => (P(x), EvidenceRole.RELEVANT)).ToList(), P("s1"), 6, _ => true, first: true) is { } r ? string.Join(" ", r.Select(x => x.Item1.DocId)) : "-");

    static string Lead(string selected, string lead, int max) => ResearchAgent.WithLead(
        selected.Split(' ').Select(x => (P(x.TrimEnd('!')), x.EndsWith('!') ? EvidenceRole.CONTRARY : EvidenceRole.RELEVANT)).ToList(),
        P(lead), max, p => p.DocId[0] == 's') is { } r ? string.Join(" ", r.Select(x => x.Item1.DocId)) : "-";

    [Theory]
    [InlineData("s1 s2", "s1", 6, "-")]                 // already shown
    [InlineData("j1 s2", "j9", 6, "-")]                 // a judgment is not kept this way
    [InlineData("s2 s3", "s1", 6, "s2 s1 s3")]
    [InlineData("s2 s3 s4", "s1", 3, "s2 s1 s3")]
    [InlineData("s2 s3 j4!", "s1", 3, "s2 s1 j4")]      // the contrary passage keeps its place
    public void TheLeadingProvisionIsNotDiscarded(string sel, string lead, int max, string expected) => Assert.Equal(expected, Lead(sel, lead, max));
}
