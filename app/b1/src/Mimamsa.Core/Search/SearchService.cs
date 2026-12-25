// Query execution: identifier tier (pinned) -> identifier mentions -> BM25 ranked passages. Lexical only in B1:
// there is no semantic/vector layer, and the response says so ("mode" is "identifier" or "lexical", never "hybrid").
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Search;

public sealed record SearchFilters(IReadOnlySet<string>? Types = null, IReadOnlySet<string>? Courts = null, int? YearFrom = null,
                                   int? YearTo = null, IReadOnlySet<string>? Statuses = null)
{
    public bool Any => Types is { Count: > 0 } || Courts is { Count: > 0 } || YearFrom is not null || YearTo is not null || Statuses is { Count: > 0 };
}

public sealed record Chip(string Kind, string Text, string? Source);
public sealed record Hit(int PassageIndex, string Tier, double Score, IReadOnlyList<string> Reasons);
public sealed record FacetValue(string Value, int Count);

public sealed record SearchResult(string State, string Mode, IReadOnlyList<Chip> Chips, IReadOnlyList<Hit> Hits,
                                  int TotalPassages, int TotalDocuments, IReadOnlyDictionary<string, IReadOnlyList<FacetValue>> Facets,
                                  string? Error, int? ErrorPosition, IReadOnlyList<string> HighlightTerms,
                                  IReadOnlyList<IReadOnlyList<string>> HighlightPhrases, IReadOnlyList<string> Notes,
                                  string? Service = null, IReadOnlyList<ProvisionHit>? Provisions = null,
                                  GlossaryUse? ProvisionGlossary = null, IReadOnlyList<RelatedProvision>? RelatedProvisions = null,
                                  IReadOnlyList<ProvisionReferenceOutcome>? ProvisionReferences = null);

public sealed partial class SearchService
{
    public const int MaxHits = 200;
    readonly SearchIndex _ix;
    readonly Func<string, bool> _docHidden;   // withdrawn (serving fence) -> hidden from every surface

    public SearchService(SearchIndex ix, Func<string, bool> docHidden) { _ix = ix; _docHidden = docHidden; }
    public SearchIndex Index => _ix;
    /// C14 S4 hybrid PoC. Null (the default) = B1 lexical behaviour, unchanged.
    public ISemanticScorer? Semantic { get; init; }
    /// C16 B06 (2.1 lexical-only releases): when set and false for the current request, the semantic path is skipped
    /// entirely (no query embedding, no dense candidates); lexical search is unchanged. Null (default) = always allowed.
    public Func<bool>? SemanticAllowed { get; set; }
    /// The scorer this request may use: Semantic unless SemanticAllowed says no.
    public ISemanticScorer? ActiveSemantic => Semantic is not null && (SemanticAllowed?.Invoke() ?? true) ? Semantic : null;
    /// C15 WP2: optional cross-encoder rerank stage (off when null).
    public IReranker? Reranker { get; init; }
    /// C15 WP2/WP7: provision-heading boost for procedural queries (off when null).
    public ProvisionHeadings? Headings { get; init; }
    public HybridOptions Hybrid { get; init; } = new();
    /// V3 S2: order judgments pinned by a case name by exact party match, then by the number of other held judgments
    /// that print the judgment's own neutral or reported citation, then court level, then date (newest first). False =
    /// the C14 order (date, newest first). The order and the counts are shown in the hit reasons.
    public bool CaseNameExactOrder { get; init; } = true;
    /// V3 S3: provision index; when set, plain queries also return a separate provision list (passages unchanged).
    public ProvisionIndex? Provisions { get; init; }
    /// V3 S7: glossary expansion of the provision-list query (off when null). Passage ranking is not affected.
    public LegalGlossary? Glossary { get; init; }
    /// V3 H1 (Tier B experiment): embedding order fused into the provision list (off when null; never a default).
    public IProvisionSemantic? ProvisionSemantic { get; init; }
    /// R1.1: the research agent looks for the provisions an everyday question means (null = words only, as before).
    public IProvisionMeaning? AgentMeaning { get; init; }
    /// V3 Q14: separate "related provisions to check" list from printed cross-references of the top provisions.
    public bool RelatedProvisions { get; init; }

    sealed class Ctx
    {
        public bool Exact;
        public Func<int, bool> Hidden = _ => false;
        public readonly HashSet<string> Highlight = new(StringComparer.Ordinal);
        public readonly List<IReadOnlyList<string>> Phrases = new();
        // C15 WP1: match counts per display term, in first-noted order; Reasons() builds the per-passage view on demand
        // for displayed hits only. C16 WP05: each display keeps the passage-ordered (passage, count) arrays its clauses
        // already produced (one segment per noting clause) instead of a dictionary entry per matched passage; a
        // passage's count for a display is the sum over that display's segments, exactly as the dictionary summed it.
        public readonly List<(string display, List<Seg> segs)> Matched = new();
        public readonly Dictionary<string, int> MatchedIndex = new(StringComparer.Ordinal);
        public readonly List<Chip> Chips = new();
        /// C15: passage -> reason for a provision-heading boost (shown with the match reasons).
        public readonly Dictionary<int, string> HeadingReasons = new();
    }

    /// Passages (ascending) noted for one display by one clause, with their counts (null = 1 each).
    readonly record struct Seg(int[] P, int[]? N, int Count);

    SpellingSuggester? _speller;
    SpellingSuggester Speller => _speller ??= new SpellingSuggester(_ix);

    /// R1 research agent only: a provision index used for the agent's statute lane when the UI provision list is off
    /// (Provisions null). Setting it does not change any search response.
    public ProvisionIndex? AgentProvisions { get; init; }
    /// Provision records for display pages only (provision view, Manual reader); no search or agent path reads it.
    public ProvisionIndex? BrowseProvisions { get; init; }
    /// R1.1 statute lane shape for the research agent (AgentCandidates). LaneDivisor: the lane takes max(LaneMin, k /
    /// LaneDivisor) of the k candidates. PassagesPerProvision: opening passages taken from each provision. The R1 shape
    /// was (3, 2, 2): at the agent's k = 8 the lane held 2 passages, usually both from ONE provision. Measured on the
    /// development sets (legal_knowledge/audit_work/R11-RETRIEVAL), one passage from each of more provisions recovers
    /// most of the gap to the provision ranking without lowering the judgment queries.
    public int AgentLaneDivisor { get; init; } = 3;
    public int AgentLaneMin { get; init; } = 2;
    /// F1 experiment (development only): a provision none of whose passages this reply may show does not take a meaning slot.
    public bool AgentMeaningAdmissible { get; init; }
    public int AgentLanePassagesPerProvision { get; init; } = 1;
    /// R1.1 PE-13: the research agent's candidates prefer the service the question concerns (a rank or service noun,
    /// or a named service instrument): same-service material is raised and other services' lowered, in the statute lane
    /// and in plain ranking (the search page's ServicePreference). Ordering only; nothing is filtered out.
    public bool AgentServicePreference { get; init; } = true;
    /// R1.1 item 1.2: the V3 S7 glossary (colloquial wording to statutory terms, versioned, per-entry provenance) expands the
    /// statute lane's provision lookup for the research agent, so "overstayed leave" reaches "absence without leave".
    /// Terms are added to the user's words, never replace them; plain ranking is unchanged. Null = off.
    public LegalGlossary? AgentGlossary { get; init; }
    /// PREREG_VOC (dev only): spelt-out forms of the abbreviations a query uses, added to the statute lookup's expansion terms.
    public Func<string, IReadOnlyList<string>>? AgentAbbreviations { get; init; }
    /// R1.1 MIML configuration 3: the Manual's paragraph map. The provisions cited by the Manual paragraphs that best match
    /// the question are put at the head of the statute lane (at most AgentMimlProvisions); the lane then continues with
    /// the ranked lookup. The provisions are retrieved and quoted from the held Acts and Rules. Null = off.
    public MimlNavigation? AgentMiml { get; init; }
    public int AgentMimlProvisions { get; init; } = 2;
    /// How many ranked lookup hits keep their place ahead of the Manual-guided provisions (0 = the Manual leads).
    public int AgentMimlAfter { get; init; } = 0;
    /// Fusion instead of placement: lookup and Manual rankings combined by reciprocal rank (k = 60); a provision both
    /// rank highly leads. AgentMimlWeight scales the Manual's share. 0 = placement (AgentMimlProvisions/AgentMimlAfter).
    public double AgentMimlWeight { get; init; } = 0;
    /// Additive guidance (Fable 2026-12-16): the lane's own passages are never evicted; the Manual-guided provisions'
    /// passages are extra (their own budget, AgentMimlProvisions) and go after the first AgentMimlAfter lane passages.
    public bool AgentMimlAdditive { get; init; }
    /// Configuration 4: judgments citing each Army Act section / Army Rule (GraphGuidance.CitingJudgments). Judgments
    /// citing the first AgentGraphLeadProvisions provisions of the statute lane lead the plain-ranking passages. Null = off.
    public IReadOnlyDictionary<string, HashSet<string>>? AgentGraphCiting { get; init; }
    public int AgentGraphLeadProvisions { get; init; } = 2;
    /// R1.1 current law: a question about the present position that names a replaced criminal code also looks up its successor.
    public bool AgentCodeSuccessors { get; init; } = true;
    /// R1.1 current law: an omitted provision whose subject the question names is shown with its omission line.
    public bool AgentOmittedSubject { get; init; } = true;
    /// R1.1: a few plain-English phrases also search by the statute's own words (PlainWords). Off by default.
    public bool AgentPlainWords { get; init; }
    /// R1.1: a provision whose whole printed heading (two or more subject words) is in the question leads the lane: a question
    /// about "the hearing of a charge" names Army Rule 22 by its heading. Army Act and Army Rules only. Off by default.
    public bool AgentHeadingNamed { get; init; }
    /// Statute lane before plain ranking for every question (default: only when an instrument is named).
    public bool AgentLaneFirst { get; init; }
    /// Bench/diagnostic: when set, AgentCandidates records how each returned passage entered (lookup, miml, graph, plain).
    public Dictionary<int, string>? AgentTrace { get; init; }
    /// D1 diagnostic (development only): the statute lane's ordered provisions (unit id, tier, score) for the last query.
    public List<string>? AgentLaneTrace { get; init; }
    /// Base-reach diagnostic (development only): the score each returned passage entered with (plain ranking score, or its provision's lane score).
    public Dictionary<int, double>? AgentScoreTrace { get; init; }
    /// PREREG_LC (dev only): when set, AgentCandidates records the statute-lane passages it returned with their lane rank (1..n), and,
    /// when AgentLaneBelow > 0, the next AgentLaneBelow eligible lane provisions' first passages ranked n+1.., marked Below (not returned).
    public List<(int Passage, int Rank, bool Below)>? AgentLaneOut { get; init; }
    public int AgentLaneBelow { get; init; }
    /// PREREG_AG (dev only): when set, AgentCandidates records the first AgentAgreeDepth provisions by words and by meaning, each list
    /// before the two are merged. Recording only: the returned candidates do not change.
    public List<(ProvisionUnit Unit, bool ByMeaning, int Rank)>? AgentAgreeOut { get; init; }
    public const int AgentAgreeDepth = 5;
    /// PREREG_REL (dev only): when set, AgentCandidates records the provisions one printed cross-reference away from the statute lane's
    /// lead provisions (ProvisionIndex.Related: refers_to edges, both directions unless AgentRelatedOutgoing), as (first passage, score).
    public List<(int Passage, double Score)>? AgentRelatedOut { get; init; }
    public bool AgentRelatedOutgoing { get; init; }
    /// No Manual guidance when the question itself cites a section or rule number ("Army Rule 180", "s. 69").
    [System.Text.RegularExpressions.GeneratedRegex(@"\b(?:section|sections|sec\.?|ss?\.|rule|rules|r\.)\s*\d+", System.Text.RegularExpressions.RegexOptions.IgnoreCase)]
    private static partial System.Text.RegularExpressions.Regex CitedProvision();
    /// R1.1 (Fable RC-1 grading, Q02/Q13): contents-list passages from plain ranking (an Act's arrangement of sections)
    /// go after the other plain passages; they name a provision but do not state it. Stable; nothing is removed.
    public bool AgentContentsLast { get; init; } = true;
    const string MimlArmyAct = "act-army-1950", MimlArmyRules = "rules-army-rules-1954", TribunalAct = "act-armed-forces-tribunal-2007";

    /// R1 research agent candidates for one planned query: up to a third of `k` (at least 2) from the statute lane (the
    /// opening passages of the best-matching, not omitted provisions of Acts and Rules, via the provision index), then
    /// plain passage ranking. `admit` applies the caller's eligibility rules to every candidate (both lanes); the order
    /// is statute lane first. Without a provision index this is exactly the plain passage ranking.
    public List<int> AgentCandidates(string query, int k, Func<int, bool> admit, string? question = null, Func<int, bool>? quietAdmit = null, string? whole = null)
    {
        var outp = new List<int>(k); AgentOutsidePart.Clear();
        List<ProvisionHit>? laneLead = null;
        var omittedAsked = new HashSet<string>(StringComparer.Ordinal);
        var seen = new HashSet<int>();
        bool namedQuery = false;
        // the service/tribunal cue and any criminal-code mention are read from the user's question when given: a planned
        // sub-query ("writ petition High Court") may have lost the words that made the question a service-law one
        var cueText = question ?? query;
        bool codeMentioned = CodeMention.IsMatch(cueText) || CodeMention.IsMatch(query);
        var cueDocs = NamedInstrument(cueText, out var cueExplicit);
        bool serviceCue = !codeMentioned && cueDocs.Count > 0 && !cueExplicit;
        // the one service the cue's instrument(s) belong to (Army Act or Army Rules -> army); none for a general instrument
        // the service comes from a named instrument, or else from service and rank words only: a procedure cue ("summary of
        // evidence" -> Army Rules) orders the statute lane but does not say which service the question concerns (Codex, #124)
        string? agentService = !AgentServicePreference ? null : ServiceOfPart(cueText, whole);
        var pix = Provisions ?? AgentProvisions;
        if (pix is not null && !string.IsNullOrWhiteSpace(query))
        {
            int lane = Math.Min(k, Math.Max(AgentLaneMin, k / Math.Max(1, AgentLaneDivisor)));
            try
            {
                var terms = (AgentGlossary?.Match(query + " " + cueText).Terms ?? []).Concat(AgentPlainWords ? PlainWords.For(cueText) : [])
                    .Concat(AgentAbbreviations?.Invoke(query + " " + cueText) ?? []).Distinct().ToList();
                var expand = terms.Count > 0 ? new ProvisionQuery(Expansion: terms) : null;
                var successorLead = new List<ProvisionHit>();
                var hits = pix.Lookup(query, _ix.Resolver, _docHidden, 30, expand).Hits;
                // a named instrument ("Army Act 1950") puts its own provisions first: the ranked lookup scores the
                // instrument words like topic words, so a same-named heading in another Act could outrank it
                var named = NamedInstrument(query, out var explicitName);
                // R1.1 item 1.1 (Q10): when the question also names a criminal code, the code's provisions can fill the
                // first 30 lookup hits; the named or cued instrument's own best provisions are then taken from a deeper lookup.
                // Not for a rank word alone ("rifleman"): that cue is a service hint, and the Army Rules may hold the answer
                if (named.Count > 0 && (explicitName || codeMentioned) && hits.Count(h => named.Contains(h.Unit.Doc)) < lane)
                    hits = hits.Concat(pix.Lookup(query, _ix.Resolver, _docHidden, NamedLookupDepth, expand).Hits
                                           .Where(h => named.Contains(h.Unit.Doc) && !hits.Any(x => x.Unit.Id == h.Unit.Id))).ToList();
                if (named.Count > 0) hits = hits.Where(h => named.Contains(h.Unit.Doc)).Concat(hits.Where(h => !named.Contains(h.Unit.Doc))).ToList();
                // R1-D009/D010: with no instrument named, service-law instruments (Army, Navy, Air Force, AFT) come before
                // the general criminal codes, which otherwise take the lane for words like "High Court" or "discharge"
                else hits = hits.OrderBy(h => GeneralCode(h.Unit.Doc) ? 1 : 0).ToList();
                // R1 RC-2 re-test (Q08): a service or tribunal cue with no code named keeps the general criminal codes out of
                // the statute lane; they remain reachable through plain ranking, and an explicit name ("BNS") brings them back
                // Fable caution: a criminal code mentioned by any name ("IPC", "BNS", "Sanhita") keeps the codes in
                if (serviceCue && !explicitName) hits = hits.Where(h => !GeneralCode(h.Unit.Doc)).ToList();
                // PE-13: another service's provisions (Air Force Act s.39 for a sepoy's overstayed leave) go last
                hits = OtherServiceLast(hits, h => _ix.Service[h.Unit.Doc], agentService);
                namedQuery = explicitName;
                if (AgentCodeSuccessors && CurrentLaw.Successors(query, cueText) is { Count: > 0 } succ)
                {   // the successor code's best provision leads, then the named (repealed) code's: both stay visible
                    var lead = succ.SelectMany(s => pix.Lookup(s.Query, _ix.Resolver, _docHidden, NamedLookupDepth, expand).Hits
                                                       .Where(h => h.Unit.DocId == s.NewDoc && !h.Unit.Omitted).Take(2)).ToList();
                    hits = lead.Concat(hits.Where(h => lead.All(x => x.Unit.Id != h.Unit.Id))).ToList();
                    namedQuery |= lead.Count > 0;
                    successorLead = lead;
                }
                if (AgentOmittedSubject)
                {
                    var om = pix.Units.Where(u => u.Omitted && u.DocId is MimlArmyAct or MimlArmyRules).Where(u => u.Omitted && !_docHidden(u.DocId)
                                              && CurrentLaw.AsksAboutOmitted(u.Heading, cueText)).Take(2).ToList();
                    omittedAsked = om.Select(u => u.Id).ToHashSet(StringComparer.Ordinal);
                    if (om.Count > 0)
                        hits = om.Select(u => new ProvisionHit(u, "omitted", 0, new[] { "Omitted provision on the subject asked about" }))
                                 .Concat(hits.Where(h => !omittedAsked.Contains(h.Unit.Id))).ToList();
                }
                List<ProvisionHit>? additive = null;
                laneLead = hits;
                if (AgentMiml is { } miml && !explicitName && !CitedProvision().IsMatch(cueText))
                {   // the Manual names the operative provisions for a topic: those go first, then the ranked lookup
                    var byKey = pix.Units.Where(u => u.DocId is MimlArmyAct or MimlArmyRules)
                                         .GroupBy(u => (u.DocId == MimlArmyAct ? "s." : "r.") + u.Number, StringComparer.OrdinalIgnoreCase)
                                         .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);
                    var guided = new List<ProvisionHit>();
                    foreach (var m in miml.Match(cueText, take: AgentMimlWeight > 0 ? 5 : 3))
                        foreach (var key in m.Paragraph.Sections.Concat(m.Paragraph.Rules))
                            if (byKey.TryGetValue(key, out var u) && !_docHidden(u.DocId) && guided.All(g => g.Unit.Id != u.Id))
                                guided.Add(new ProvisionHit(u, "miml", m.Score, new[] { "Cited in the Manual of Military Law at " + m.Paragraph.Locator }));
                    if (AgentMimlWeight > 0)
                    {
                        var score = new Dictionary<string, double>(StringComparer.Ordinal);
                        var unit = new Dictionary<string, ProvisionHit>(StringComparer.Ordinal);
                        for (int i = 0; i < hits.Count; i++) { score[hits[i].Unit.Id] = 1.0 / (61 + i); unit[hits[i].Unit.Id] = hits[i]; }
                        for (int i = 0; i < guided.Count; i++)
                        {
                            score[guided[i].Unit.Id] = score.GetValueOrDefault(guided[i].Unit.Id) + AgentMimlWeight / (61 + i);
                            unit.TryAdd(guided[i].Unit.Id, guided[i]);
                        }
                        hits = score.OrderByDescending(x => x.Value).ThenBy(x => x.Key, StringComparer.Ordinal).Select(x => unit[x.Key]).ToList();
                        guided = new List<ProvisionHit>();
                    }
                    guided = guided.Take(AgentMimlProvisions).ToList();
                    if (AgentMimlAdditive) additive = guided;
                    else
                    {
                        var rest = hits.Where(h => guided.All(g => g.Unit.Id != h.Unit.Id)).ToList();
                        hits = rest.Take(AgentMimlAfter).Concat(guided).Concat(rest.Skip(AgentMimlAfter)).ToList();
                    }
                }
                // the Manual predates the successor codes, so fusing it in must not move their provisions back
                if (successorLead.Count > 0) hits = successorLead.Concat(hits.Where(h => successorLead.All(x => x.Unit.Id != h.Unit.Id))).ToList();
                if (AgentAgreeOut is { } ago)
                {
                    foreach (var (h, i) in hits.Where(h => h.Tier == "ranked").Take(AgentAgreeDepth).Select((h, i) => (h, i))) ago.Add((h.Unit, false, i + 1));
                    foreach (var (h, i) in Meant(cueText, agentService).Take(AgentAgreeDepth).Select((h, i) => (h, i))) ago.Add((h.Unit, true, i + 1));
                }
                if (AgentMeaning is not null && omittedAsked.Count == 0 && !explicitName && !codeMentioned && !CitedProvision().IsMatch(cueText))
                {   // the provisions nearest in meaning lead, then the ordinary lookup, whose best result keeps a place
                    var phrases = AgentPlainWords && (agentService ?? ArmyService) == ArmyService ? PlainWords.For(cueText) : [];
                    var printed = phrases.Count == 0 ? [] : PlainHeadings(pix.Units.Where(u => !_docHidden(u.DocId)), phrases, hits).Take(1).ToList();   // a heading known to say it keeps the first place
                    var meant = printed.Concat(Meant(cueText, agentService).Where(h => printed.All(x => x.Unit.Id != h.Unit.Id))
                                       .Where(h => !AgentMeaningAdmissible || h.Unit.Passages.Take(Math.Max(1, AgentLanePassagesPerProvision)).Any(p => !seen.Contains(p) && admit(p)))).Take(MeantStatutes + MeantRegulations).ToList();
                    foreach (var u in OutsidePart(meant.Select(h => h.Unit), hits.Select(h => h.Unit), lane))
                        AgentOutsidePart.UnionWith(u.Passages.Where(x => pix.UnitsAt(_ix.Passages[x].DocId, _ix.Passages[x].Page, _ix.Passages[x].CharStart).All(y => y.OutsideHeldPart)));
                    hits = OtherServiceLast(meant.Concat(hits.Where(h => meant.All(x => x.Unit.Id != h.Unit.Id))).ToList(), h => _ix.Service[h.Unit.Doc], agentService ?? ArmyService);
                    if (meant.Count > 0) lane = Math.Min(k, Math.Max(lane, meant.Count + 1));
                }
                else if (AgentPlainWords && omittedAsked.Count == 0 && !explicitName && !CitedProvision().IsMatch(cueText) && (agentService is null || agentService.Equals("Army", StringComparison.OrdinalIgnoreCase)))
                {   // a plain phrase stands for words a heading prints: the provisions printing them lead, in their ranked order.
                    // A question about a criminal code looks in that code first, and in the Army Act only beside a find there
                    var phrases = PlainWords.For(cueText);
                    var units = phrases.Count == 0 ? [] : pix.Units.Where(u => !_docHidden(u.DocId)).ToList();
                    var said = !codeMentioned ? PlainHeadings(units, phrases, hits).Concat(PlainHeadings(units, phrases, hits, TribunalAct).Take(1)).ToList()
                        : CurrentLaw.CodePairNamed(cueText).SelectMany(code => PlainHeadings(units, phrases, hits, code).Take(1)).ToList();
                    if (codeMentioned && said.Count == 0)
                        said = CurrentLaw.CodePairNamed(cueText).Select(code => ClosestUnit(code, cueText)).OfType<ProvisionUnit>()
                                         .Select(u => new ProvisionHit(u, "heading", 0, new[] { "The question names this provision's heading" })).ToList();
                    else if (codeMentioned) said.AddRange(PlainHeadings(units, phrases, hits).Take(1));
                    hits = said.Concat(hits.Where(h => said.All(x => x.Unit.Id != h.Unit.Id))).ToList();
                }
                // the instrument the question names comes before the Army Act and Rules: "Regulations for the Army ... court of inquiry"
                if (AgentHeadingNamed && ((explicitName ? NamedByHeading(cueText, pix.Units.Where(u => named.Contains(u.Doc))) : null) ?? NamedByHeading(cueText)) is { } byName)
                    hits = hits.Where(h => h.Unit.Id == byName.Id).DefaultIfEmpty(new ProvisionHit(byName, "heading", 0, new[] { "The question names this provision's heading" }))
                               .Concat(hits.Where(h => h.Unit.Id != byName.Id)).ToList();
                laneLead = hits;
                if (AgentRelatedOut is { } ro)
                    foreach (var rp in pix.Related(hits, _docHidden, seeds: 5, keep: Math.Max(6, lane * 2), add: 4, outgoingOnly: AgentRelatedOutgoing))
                        if (!rp.Unit.Omitted && rp.Unit.Passages.Count > 0 && (quietAdmit ?? admit)(rp.Unit.FirstPassage)) ro.Add((rp.Unit.FirstPassage, rp.Score));
                if (AgentLaneTrace is { } lt) { lt.Clear(); lt.AddRange(hits.Take(Math.Max(6, lane * 2)).Select(h => $"{h.Unit.Id}|{h.Tier}|{h.Score:G6}|lane {lane}")); }
                bool hist = HistoricalCue(cueText);
                var seenBefore = AgentLaneOut is not null && AgentLaneBelow > 0 ? new HashSet<int>(seen) : null;
                var lanePs = LanePassages(hits.Where(h => hist || !h.Unit.Omitted || omittedAsked.Contains(h.Unit.Id)), lane, AgentLanePassagesPerProvision,
                                          admit, seen, includeOmitted: true);
                if (additive is { Count: > 0 })
                {   // guided provisions not already in the lane: their opening passage(s), inserted after AgentMimlAfter lane passages
                    var laneUnits = hits.Take(Math.Max(6, lane * 2)).Select(h => h.Unit.Id).ToHashSet(StringComparer.Ordinal);
                    var extra = LanePassages(additive.Where(g => !laneUnits.Contains(g.Unit.Id)), additive.Count * Math.Max(1, AgentLanePassagesPerProvision),
                                             AgentLanePassagesPerProvision, admit, seen, includeOmitted: HistoricalCue(cueText));
                    lanePs.InsertRange(Math.Min(AgentMimlAfter, lanePs.Count), extra);
                }
                if (AgentLaneOut is { } lo)
                {   // PREREG_LC: the lane as returned, then (LC1b) the provisions just below the cut, by the same eligibility, never returned
                    for (int i = 0; i < lanePs.Count; i++) lo.Add((lanePs[i], i + 1, false));
                    if (seenBefore is not null)
                    {
                        var got = lanePs.ToHashSet();
                        var below = LanePassages(hits.Where(h => hist || !h.Unit.Omitted || omittedAsked.Contains(h.Unit.Id)), lanePs.Count + AgentLaneBelow,
                                                 AgentLanePassagesPerProvision, quietAdmit ?? admit, seenBefore, includeOmitted: true).Where(p => !got.Contains(p)).Take(AgentLaneBelow).ToList();
                        for (int i = 0; i < below.Count; i++) lo.Add((below[i], lanePs.Count + i + 1, true));
                    }
                }
                if (AgentTrace is { } tr0)
                {
                    var tierOf = new Dictionary<int, string>();
                    foreach (var h in hits.Concat(additive ?? new List<ProvisionHit>())) foreach (var pi0 in h.Unit.Passages) { tierOf.TryAdd(pi0, h.Tier); AgentScoreTrace?.TryAdd(pi0, h.Score); }
                    foreach (var pi0 in lanePs) tr0[pi0] = tierOf.GetValueOrDefault(pi0) == "miml" ? "lane:miml" : "lane:lookup";
                }
                outp.AddRange(lanePs);
            }
            catch (Exception ex) { LaneFault = ex; /* the statute lane is an aid: a lookup failure leaves plain ranking */ }
        }
        // named instrument: statute lane first. Otherwise lane and plain ranking alternate, plain first, so judgments
        // bearing on the question are not pushed below provisions that only share its words (R1-D009).
        var lanePart = outp.ToList();
        var plain = new List<int>();
        foreach (var h in Search(query, new SearchFilters(), plainAfterConfirmation: true, service: agentService).Hits)
        {
            if (lanePart.Count + plain.Count >= k) break;
            if (seen.Add(h.PassageIndex) && admit(h.PassageIndex)) { plain.Add(h.PassageIndex); AgentScoreTrace?.TryAdd(h.PassageIndex, h.Score); }
        }
        // a service or tribunal cue with no code named: general criminal-code passages from plain ranking go last (Q08)
        if (serviceCue) plain = plain.OrderBy(pi => GeneralCode(_ix.DocOf(pi)) ? 1 : 0).ToList();
        if (AgentGraphCiting is { } citing && laneLead is { Count: > 0 })
        {
            var keys = laneLead.Where(h => h.Unit.DocId is MimlArmyAct or MimlArmyRules && !h.Unit.Omitted)
                               .Select(h => (h.Unit.DocId == MimlArmyAct ? "s." : "r.") + h.Unit.Number).Distinct().Take(AgentGraphLeadProvisions);
            var docs = keys.SelectMany(k2 => citing.TryGetValue(k2, out var s) ? s : Enumerable.Empty<string>()).ToHashSet(StringComparer.Ordinal);
            if (docs.Count > 0) plain = plain.OrderBy(pi => docs.Contains(_ix.Docs[_ix.DocOf(pi)].DocId) ? 0 : 1).ToList();
            if (AgentTrace is { } tr1) foreach (var pi in plain) if (docs.Contains(_ix.Docs[_ix.DocOf(pi)].DocId)) tr1[pi] = "plain:graph";
        }
        if (AgentContentsLast) plain = plain.OrderBy(pi => ProvisionHeadings.IsContentsList(_ix.Passages[pi].Text) ? 1 : 0).ToList();
        if (AgentTrace is { } tr2) foreach (var pi in plain) tr2.TryAdd(pi, "plain");
        if (namedQuery || AgentLaneFirst || lanePart.Count == 0) return lanePart.Concat(plain).ToList();
        var merged = new List<int>(k);
        for (int i = 0; i < Math.Max(lanePart.Count, plain.Count); i++)
        {
            if (i < plain.Count) merged.Add(plain[i]);
            if (i < lanePart.Count) merged.Add(lanePart[i]);
        }
        return merged;
    }

    /// The service of a question that shows no other, as the index names services (LegalIdentifierResolver.ServiceLabels).
    internal const string ArmyService = "army";
    /// The last statute-lane failure (tests and the evaluation harness read it; answers fall back to plain ranking).
    internal Exception? LaneFault { get; private set; }
    /// How many provisions nearest in meaning lead an answer, and how deep the list is read before another service's provisions are put last.
    /// Three Act or Rules provisions and one regulation: the administrative regulations are long and would otherwise crowd out the law they apply.
    public const int MeantStatutes = 3, MeantRegulations = 1, MeantDepth = 40;

    /// The provisions nearest in meaning to the question: those of its service (the Army when no other is shown) and those of every
    /// service first, another service's after them, the general criminal codes last. Nothing is excluded.
    public List<ProvisionHit> Meant(string question, string? service)
    {
        if (AgentMeaning is not { } meaning || (Provisions ?? AgentProvisions) is not { } pix) return [];
        var units = pix.Units;
        var own = OwnLawByMeaning(meaning, units, question, service);
        return LawAndRegulation(own.Where(x => _ix.Docs[units[x.Unit].Doc].DocType != "regulations" || (_ix.Service[units[x.Unit].Doc] ?? service ?? ArmyService) == (service ?? ArmyService)), x => _ix.Docs[units[x.Unit].Doc].DocType == "regulations")
            .Select(x => new ProvisionHit(units[x.Unit], "meaning", x.Score, new[] { "Near in meaning to the question (" + meaning.Description + "); not a legal relevance judgment" })).ToList();
    }

    IEnumerable<(int Unit, double Score)> OwnLawByMeaning(IProvisionMeaning meaning, IReadOnlyList<ProvisionUnit> units, string question, string? service) =>
        OwnLawFirst(meaning.TopK(question, MeantDepth, u => MayLead(units[u], _docHidden) && (ExperimentalMeaningReference?.Contains(units[u].Id) ?? true)),
                    x => _ix.Service[units[x.Unit].Doc], x => GeneralCode(units[x.Unit].Doc), service);

    /// R1.1 diagnostic D2b (development only): when set, only units in this reference set (another generation's unit ids)
    /// take part in the meaning ranking; the lexical lookup is unaffected.
    public static IReadOnlySet<string>? ExperimentalMeaningReference { get; private set; }
    public static void SetExperimentalMeaningReference(IReadOnlySet<string>? reference) => ExperimentalMeaningReference = reference;

    /// PREREG_ILS2 / RMS (dev only): the rank of each unit of the given instruments among those instruments' units, by words and by meaning, for a text.
    public (IReadOnlyDictionary<string, int> Words, IReadOnlyDictionary<string, int> Meaning) RanksWithin(IReadOnlyCollection<string> docIds, string text)
    {
        var words = new Dictionary<string, int>(StringComparer.Ordinal); var near = new Dictionary<string, int>(StringComparer.Ordinal);
        if ((Provisions ?? AgentProvisions) is not { } pix) return (words, near);
        foreach (var h in pix.Lookup(text, _ix.Resolver, _docHidden, int.MaxValue).Hits.Where(h => docIds.Contains(h.Unit.DocId) && !h.Unit.Omitted)) words.TryAdd(h.Unit.Id, words.Count + 1);
        if (AgentMeaning is { } meaning)
            foreach (var (u, _) in meaning.TopK(text, int.MaxValue, i => docIds.Contains(pix.Units[i].DocId) && !pix.Units[i].Omitted)) near.TryAdd(pix.Units[u].Id, near.Count + 1);
        return (words, near);
    }

    /// The Act or Rules provisions next closest in meaning that the passages shown do not include: a list of headings to look at, not evidence.
    /// On development questions three of them held the expected provision for 24 of 71 questions whose passages missed it.
    public const int AlsoCloseShown = 3;
    public List<ProvisionUnit> AlsoClose(string question, IEnumerable<(string DocId, int Page, int Start, int End)> shown)
    {
        if (AgentMeaning is not { } meaning || (Provisions ?? AgentProvisions) is not { } pix || CodeMention.IsMatch(question)) return [];
        var have = shown.SelectMany(e => ProvisionsAt(e.DocId, e.Page, e.Start, e.End).Select(n => (e.DocId, n))).ToHashSet();
        var service = QuestionService(question);
        return NotShown(OwnLawByMeaning(meaning, pix.Units, question, service).Select(x => pix.Units[x.Unit]).Where(u => !GeneralCode(u.Doc) && (_ix.Service[u.Doc] ?? service) == service),
            have, u => _ix.Docs[u.Doc].DocType == "regulations").Where(u => !u.OutsideHeldPart).ToList();
    }
    internal static List<ProvisionUnit> NotShown(IEnumerable<ProvisionUnit> byCloseness, IReadOnlySet<(string, string)> shown, Func<ProvisionUnit, bool> regulation) =>
        byCloseness.Where(u => !regulation(u) && !shown.Contains((u.DocId, u.Number))).Take(AlsoCloseShown).ToList();

    /// The passages of the last AgentCandidates call that lead only by nearness in meaning although they stand outside the part their Act is
    /// held for (HeldPart). They keep their place in the selection and are left out of the finished answer, so that the place stays empty:
    /// on 80 questions the next provision by closeness seldom fitted either, and the answers became longer.
    public HashSet<int> AgentOutsidePart { get; } = [];
    /// Provisions outside the part among those leading by meaning; one that the words of the search also put among its first results is none.
    internal static List<ProvisionUnit> OutsidePart(IEnumerable<ProvisionUnit> byMeaning, IEnumerable<ProvisionUnit> byWords, int places) =>
        byMeaning.Where(u => u.OutsideHeldPart).ExceptBy(byWords.Take(places).Select(u => u.Id), u => u.Id).ToList();

    internal static bool MayLead(ProvisionUnit u, Func<string, bool> hidden) => !u.Omitted && !hidden(u.DocId);
    internal static List<T> LawAndRegulation<T>(IEnumerable<T> items, Func<T, bool> regulation)
    {
        int law = 0, reg = 0;
        return items.Where(x => regulation(x) ? ++reg <= MeantRegulations : ++law <= MeantStatutes).ToList();
    }
    /// Stable: law of the question's service (the Army when none is shown) or of every service, then the rest.
    internal static IEnumerable<T> OwnLawFirst<T>(IEnumerable<T> items, Func<T, string?> serviceOf, Func<T, bool> general, string? service) =>
        items.OrderBy(x => general(x) || serviceOf(x) is { } s && s != (service ?? ArmyService) ? 1 : 0);

    /// The service a question states: by its instrument or a service or rank word, else by the service's own name ("a naval officer").
    /// Null when it states none or more than one; the Army is then assumed (owner, 25 December 2026). It is never guessed from the context.
    internal string? ServiceOfQuestion(string question) =>
        AgentServiceOf(question, PhraseServices) ?? (CodeMention.IsMatch(question) || NamesInstrument(question) || ServiceWordCues(question).Any() ? null
            : SingleService(ServiceWord.Matches(question).Select(m => char.ToLowerInvariant(m.Value[0]) == 'n' ? "navy" : m.Value.Length == 4 ? ArmyService : "airforce")));
    /// A long question is also searched part by part: when the whole states the Navy or the Air Force, so does every part.
    /// The Army needs no passing on: it is what a part that states nothing goes by.
    internal string? ServiceOfPart(string part, string? whole) =>
        whole is not null && ServiceOfQuestion(whole) is { } other && other != ArmyService ? other : ServiceOfQuestion(part);
    bool NamesInstrument(string question) => NamedInstrument(question, out var named).Count > 0 && named;

    /// The Manual's key of a provision it annotates ("s.39", "r.22"); null for other instruments.
    public static string? ManualKey(ProvisionUnit u) => u.DocId == MimlArmyAct ? "s." + u.Number : u.DocId == MimlArmyRules ? "r." + u.Number : null;

    /// Printed words that count as the question's own: PlainWords, or the headings of the provisions nearest in meaning.
    public IReadOnlyList<string> PrintedWordsFor(string question) => AgentMeaning is null || CodeMention.IsMatch(question) ? PlainWords.For(question)
        : PlainWords.For(question).Concat(Meant(question, ServiceOfQuestion(question)).Select(h => h.Unit.Heading)).Distinct().ToList();

    public const int PlainHeadingsShown = 3;
    /// Sections of `doc` (the Army Act unless given) whose printed heading holds every word of one of the `phrases` (PlainWords), at most three: those
    /// already in `hits` in that order, then the shortest heading first. The question's own words decide between them.
    public static List<ProvisionHit> PlainHeadings(IEnumerable<ProvisionUnit> units, IReadOnlyList<string> phrases, IReadOnlyList<ProvisionHit> hits, string doc = MimlArmyAct)
    {
        if (phrases.Count == 0) return [];
        var rank = new Dictionary<string, int>(StringComparer.Ordinal); for (int i = 0; i < hits.Count; i++) rank.TryAdd(hits[i].Unit.Id, i);
        var want = phrases.Select(Stems).Where(w => w.Count > 0).ToList();
        return units.Where(u => u.DocId == doc && !u.Omitted && Stems(u.Heading) is var h && want.Any(w => w.IsSubsetOf(h)))
                  .OrderBy(u => rank.GetValueOrDefault(u.Id, int.MaxValue)).ThenBy(u => Stems(u.Heading).Count).ThenBy(u => u.FirstPassage).Take(PlainHeadingsShown)
                  .Select(u => rank.TryGetValue(u.Id, out var at) ? hits[at] : new ProvisionHit(u, "plain", 0, new[] { "Its printed heading says what the question says in plain words" })).ToList();
    }

    /// The Army Act section or Army Rule whose whole printed heading is in the question, the longest heading first; null when none.
    public ProvisionUnit? NamedByHeading(string question) =>
        NamedByHeading(question, (Provisions ?? AgentProvisions)?.Units.Where(u => u.DocId is MimlArmyAct or MimlArmyRules) ?? []);

    ProvisionUnit? NamedByHeading(string question, IEnumerable<ProvisionUnit> units) => units
        .Where(u => !u.Omitted && !_docHidden(u.DocId) && CurrentLaw.AsksAboutOmitted(u.Heading, question))
        .OrderByDescending(u => u.Heading.Length).FirstOrDefault();

    static HashSet<string> Stems(string s) => Text.Tokenize(s).Select(t => t.Term).Where(t => t.Length > 2 && !Text.Stopwords.Contains(t) && !t.All(char.IsDigit)).Select(Text.Stem).ToHashSet(StringComparer.Ordinal);
    // words of a question about the codes that name no subject
    static readonly HashSet<string> CodeWords = Stems("soldier officer charge charged charges offence offences law laws code codes act penal criminal procedure evidence section sections provision provisions apply applies applied force same date indian new old case trial proceeding proceedings bharatiya nyaya nagarik suraksha sakshya sanhita adhiniyam court courts person persons");

    /// The provision of one code whose whole heading is in the question's words (fullest heading first); null when none is.
    /// One shared word is not enough: it named "Theft after preparation made for causing death" for a plain theft.
    public Statutes.NamedProvision? ClosestIn(string docId, string question) =>
        ClosestUnit(docId, question) is { } u ? new Statutes.NamedProvision(u.Number, u.Heading, u.StartPage) : null;

    ProvisionUnit? ClosestUnit(string docId, string question) => (Provisions ?? AgentProvisions)?.Units
        .Where(u => u.DocId == docId && !_docHidden(docId) && NamesSubject(u, question))
        .OrderByDescending(u => Stems(u.Heading).Count).ThenBy(u => u.FirstPassage).FirstOrDefault();

    /// Subject words of a question about the codes: code names and procedural words left out.
    public static HashSet<string> SubjectStems(string question) { var w = Stems(question); w.ExceptWith(CodeWords); return w; }
    /// Every word of the heading is in the question, and at least one of them is a subject word.
    public static bool NamesSubject(ProvisionUnit u, string question) =>
        !u.Omitted && Stems(u.Heading) is { Count: > 0 } h && h.IsSubsetOf(Stems(question)) && h.Overlaps(SubjectStems(question));

    /// R1.1: below this share of the question's words (weighted by rarity), no Army provision shown is taken to be about it.
    /// Set on Fable's blind grades of 248 development answers: 61 of 105 Poor flagged, 28 of 143 others.
    public const double ArmyMatchFloor = 0.3;
    public const string WeakMatchText = "No Army Act, Army Rules or Armed Forces Tribunal Act passage shown here shares the main words of your question. These passages may not answer it.";

    /// Said wherever the Army was assumed: no service, instrument or rank word of one is in the question. A question about a code or a general
    /// Act is told so only when a provision of one service stands in its answer.
    public const string NoServiceText = "The question names no service, so the Army is assumed. The Navy and the Air Force have their own Acts. If you mean one of them, name it in the question.";
    public bool ServiceNotStated(string question, IEnumerable<string> shownDocs) =>
        NotHeldInstruments(question).Count == 0 && !ServiceWord.IsMatch(question) && ServiceOfQuestion(question) is null
        && !ServiceWordCues(question).Any()
        && SayAssumed(CodeMention.IsMatch(question) || NamesInstrument(question), shownDocs.Where(d => _ix.Docs.Any(x => x.DocId == d && !x.IsCaseLaw)).Select(DocService));
    internal static bool SayAssumed(bool aboutGeneralLaw, IEnumerable<string?> servicesOfShownLaw) => !aboutGeneralLaw || servicesOfShownLaw.Any(x => x is not null);
    static readonly System.Text.RegularExpressions.Regex ServiceWord = new(@"\b(army|navy|naval|air[\s-]*force)\b", System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.Compiled);

    /// True when a question that names no other service, code or instrument is answered without an Army provision on its words.
    public bool WeakArmyMatch(string question, IEnumerable<(string DocId, string Text)> shown)
    {
        if (AgentMeaning is not null) return false;   // found by meaning, shared words say nothing; no signal tried told misses from hits (docs/evaluation)
        if (CodeMention.IsMatch(question) || new[] { ServiceNamed(question), AgentServiceOf(question, PhraseServices) }.Any(v => v is not null && !v.Equals("Army", StringComparison.OrdinalIgnoreCase))) return false;
        if (NamedInstrument(question, out var named) is { } docs && named && !docs.Any(d => IsArmyStatute(_ix.Docs[d].DocId))) return false;
        var weight = new Dictionary<string, double>(StringComparer.Ordinal);
        foreach (var t in Text.Tokenize(question).Select(t => t.Term).Where(t => t.Length > 2 && !Text.Stopwords.Contains(t) && !t.All(char.IsDigit)).Distinct())
            weight[Text.Stem(t)] = _ix.Idf(_ix.Postings.Df(t));
        return WeakArmyMatch(weight, shown);
    }

    public static bool WeakArmyMatch(IReadOnlyDictionary<string, double> weight, IEnumerable<(string DocId, string Text)> shown)
    {
        var total = weight.Values.Sum();
        if (total <= 0) return false;
        double best = shown.Where(x => IsArmyStatute(x.DocId)).Select(x => Stems(x.Text).Where(weight.ContainsKey).Sum(t => weight[t]) / total).DefaultIfEmpty(0).Max();
        return best < ArmyMatchFloor;
    }
    static bool IsArmyStatute(string id) => id is MimlArmyAct or MimlArmyRules || id.StartsWith("act-armed-forces-tribunal", StringComparison.Ordinal);

    /// L2 experiment (development only): passages of a shown provision that open a proviso, explanation or exception, found by
    /// the drafting markers printed at a line start, and not already inside a shown span. An annexe to the shown item, never
    /// evidence: it cannot bring in a provision that is not shown. Shown: index of the shown span the passage belongs to.
    public List<(int Shown, ProvisionUnit Unit, Passage P)> Annexe(IReadOnlyList<(string DocId, int Page, int Start, int End)> shown, int perProvision = 2, int max = 4)
    {
        var outp = new List<(int, ProvisionUnit, Passage)>();
        if ((Provisions ?? AgentProvisions) is not { } pix) return outp;
        bool Shown(Passage x) => shown.Any(sp => sp.DocId == x.DocId && sp.Page == x.Page && sp.Start < x.CharEnd && x.CharStart < sp.End);
        for (int i = 0; i < shown.Count && outp.Count < max; i++)
        {
            var (d, pg, s, e) = shown[i];
            foreach (var u in pix.Units.Where(u => u.DocId == d && !u.Omitted && u.Passages.Any(p => _ix.Passages[p] is var x && x.Page == pg && x.CharStart < e && s < x.CharEnd)))
            {
                int n = 0;
                foreach (var pi in u.Passages)
                {
                    var x = _ix.Passages[pi];
                    if (Shown(x) || outp.Any(o => o.Item3.DocId == x.DocId && o.Item3.PassageId == x.PassageId) || !DraftingMarker.IsMatch(x.Text)) continue;
                    outp.Add((i, u, x));
                    if (++n >= perProvision || outp.Count >= max) break;
                }
                if (outp.Count >= max) break;
            }
        }
        return outp;
    }
    static readonly System.Text.RegularExpressions.Regex DraftingMarker = new(@"(?m)^[\s\[(\d.]*(?:Provided\s+(?:further\s+|also\s+)?that|Explanation\b|Exception\b)",
        System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.Compiled);

    /// Numbers of the provisions whose passages overlap a span of a page ("106"); empty when not known.
    public IReadOnlyCollection<string> ProvisionsAt(string docId, int page, int start, int end) =>
        (Provisions ?? AgentProvisions)?.Units.Where(u => u.DocId == docId && u.Passages.Any(p => _ix.Passages[p] is var x && x.Page == page && x.CharStart < end && start < x.CharEnd)).Select(u => u.Number).ToList() ?? [];

    /// Provision records for display: whichever index this installation built.
    public ProvisionIndex? DisplayProvisions => Provisions ?? AgentProvisions ?? BrowseProvisions;
    /// Provision pages, the numbers printed at a passage, and links: the fuller division where it was built.
    public ProvisionIndex? PageProvisions => BrowseProvisions ?? DisplayProvisions;
    Statutes.OmittedSubjects? _omitted;
    /// Omitted Army provisions a text mentions, from the held Act and Rules (built once; what the caller may see is checked each time).
    public IEnumerable<Statutes.OmittedMention> OmittedIn(string text, bool citations = true) =>
        LazyInitializer.EnsureInitialized(ref _omitted, () => new Statutes.OmittedSubjects(
            (DisplayProvisions?.Units ?? []).Where(u => u.Omitted && (u.DocId is MimlArmyAct or MimlArmyRules)).Select(u => new Statutes.OmittedProvision(u.DocId, u.Number, u.Heading, u.StartPage)),
            _ix.Docs.Where(d => d.DocId is MimlArmyAct or MimlArmyRules).SelectMany(d => d.Pages.Values.Select(p => p.Text))))
        .In(text, d => !_docHidden(d), citations);
    public IReadOnlyList<(string How, string Subject, string Number)> OmittedItems { get { _ = OmittedIn("").Any(); return _omitted!.Items; } }

    /// Depth of the second lookup that finds a named instrument's own provisions (3,141 units in the RC-3 corpus).
    public const int NamedLookupDepth = 400;

    /// R1.1 item 1.1 (PE-15, Q09): a question about the law at an earlier time, or about an omission or repeal. The statute
    /// lane then keeps omitted provisions, whose held text is the printed "[Heading.] Omitted by ..." line, so the
    /// answer can say that the provision was omitted and by what. A year that is part of an instrument's name
    /// ("Army Act 1950", "Act 37 of 1992") is not a cue.
    public static bool HistoricalCue(string? question) =>
        question is not null && (HistoricalWords().IsMatch(question) || HistoricalYear().Matches(question).Count > 0);

    [System.Text.RegularExpressions.GeneratedRegex(@"\b(?:omitted|omission|repealed|repeal|abolished|deleted|no longer|any longer|still (?:available|in force|applicable|exist)|available today|at (?:that|the) time|in those days|used to)\b", System.Text.RegularExpressions.RegexOptions.IgnoreCase)]
    private static partial System.Text.RegularExpressions.Regex HistoricalWords();

    // a year not preceded by an instrument word or "of" ("Act 37 of 1992"), nor followed by one ("1954 Rules")
    [System.Text.RegularExpressions.GeneratedRegex(@"(?<!\b(?:act|acts|rules|regulations|code|sanhita|adhiniyam|of|no\.?)\s+)\b(?:18|19|20)\d\d\b(?!\s+(?:act|rules|regulations|edition))", System.Text.RegularExpressions.RegexOptions.IgnoreCase)]
    private static partial System.Text.RegularExpressions.Regex HistoricalYear();

    /// The one service a set of instruments belongs to; null when they span services or are general (null service).
    internal static string? SingleService(IEnumerable<string?> services)
    {
        var l = services.Distinct().ToList();
        return l.Count == 1 ? l[0] : null;
    }

    /// Stable reorder: items of a service other than `service` go last; same-service and general items keep their order.
    /// The one service every part of an answer goes by: the service the question states, otherwise the Army (owner PD-A-SVC-01, "When navy and
    /// airforce are not mentioned specifically, army is the default", and PD-SVC-01).
    public string QuestionService(string question) => ServiceOfQuestion(question) ?? ArmyService;
    Dictionary<string, string?>? _docService;
    /// The single service of a held document, or null (tri-service and general instruments).
    public string? DocService(string docId) =>
        (_docService ??= Enumerable.Range(0, _ix.Docs.Count).GroupBy(i => _ix.Docs[i].DocId).ToDictionary(g => g.Key, g => _ix.Service[g.First()])).GetValueOrDefault(docId);

    internal static List<T> OtherServiceLast<T>(List<T> items, Func<T, string?> serviceOf, string? service) =>
        service is null ? items : items.OrderBy(x => serviceOf(x) is { } s && s != service ? 1 : 0).ToList();

    /// The statute lane's passages: the opening `perProvision` passage(s) of each provision (omitted ones only with
    /// `includeOmitted`), in hit order, until `lane` are taken. Scans at most max(6, 2 x lane) provisions. `seen` collects every passage taken.
    public static List<int> LanePassages(IEnumerable<ProvisionHit> hits, int lane, int perProvision, Func<int, bool> admit, HashSet<int> seen,
                                         bool includeOmitted = false)
    {
        var outp = new List<int>(lane);
        foreach (var h in hits.Take(Math.Max(6, lane * 2)))
        {
            if (h.Unit.Omitted && !includeOmitted) continue;
            foreach (var pi in h.Unit.Passages.Take(Math.Max(1, perProvision)))
                if (outp.Count < lane && seen.Add(pi) && admit(pi)) outp.Add(pi);
            if (outp.Count >= lane) break;
        }
        return outp;
    }

    static readonly System.Text.RegularExpressions.Regex CodeMention = new(
        @"\b(IPC|CrPC|Cr\.P\.C|BNS|BNSS|BSA|IEA|Penal Code|Sanhita|Adhiniyam|Evidence Act|Criminal Procedure)\b",
        System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.Compiled);

    bool GeneralCode(int doc)
    {
        var d = _ix.Docs[doc];
        var c = Mimamsa.Core.Statutes.InstrumentCatalog.Category(d.Title ?? "", d.Number, d.DocId);
        return c == Mimamsa.Core.Statutes.InstrumentCatalog.CategoryOrder[4] || c == Mimamsa.Core.Statutes.InstrumentCatalog.CategoryOrder[5];
    }

    /// The held, visible statute(s) a query names by an instrument phrase ending in Act/Rules/Regulations (optionally
    /// followed by a year): the longest phrase of up to four words before the keyword that resolves to one scope.
    /// The services of the held, visible statute(s) an instrument phrase resolves to; null when it resolves to none.
    IReadOnlyCollection<string?>? PhraseServices(IReadOnlyList<string> phrase)
    {
        var sc = _ix.Resolver.ResolveInstrument(phrase, d => _docHidden(_ix.Docs[d].DocId));
        return sc.Kind == Mimamsa.Core.Legal.ScopeKind.Scoped && sc.Docs.Count > 0 ? sc.Docs.Select(d => _ix.Service[d]).Distinct().ToList() : null;
    }

    /// The service the research agent prefers for a question (R1.1 PE-13), or none. Every instrument the question names by
    /// an instrument phrase counts, not only the first: "the Army Act and the Air Force Act" names two services and so sets
    /// none (Codex, #124). With no instrument named, the service and rank words decide ("airman", "sepoy"); procedure cues
    /// ("summary of evidence") do not. A general instrument (AFT Act, criminal codes) has no service and sets none.
    internal static string? AgentServiceOf(string question, Func<IReadOnlyList<string>, IReadOnlyCollection<string?>?> phraseServices)
    {
        var w = question.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Select(x => x.Trim(',', '.', '?', ';', ':', '(', ')')).ToList();
        var named = new List<string?>();
        bool any = false;
        for (int i = 0; i < w.Count; i++)
        {
            if (w[i].ToLowerInvariant() is not ("act" or "rules" or "regulations")) continue;
            int end = i + 1 < w.Count && w[i + 1].Length == 4 && w[i + 1].All(char.IsDigit) ? i + 1 : i;
            for (int start = Math.Max(0, i - 4); start < i; start++)   // longest phrase first, as NamedInstrument
                if (phraseServices(w.GetRange(start, end - start + 1)) is { } s) { named.AddRange(s); any = true; break; }
        }
        if (any) return SingleService(named);
        return SingleService(ServiceWordCues(question).Distinct().Select(p => phraseServices(p.Split(' '))).Where(s => s is not null).SelectMany(s => s!));
    }

    HashSet<int> NamedInstrument(string query, out bool explicitName)
    {
        explicitName = false;
        var w = query.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Select(x => x.Trim(',', '.', '?', ';', ':', '(', ')')).ToList();
        for (int i = 0; i < w.Count; i++)
        {
            if (w[i].ToLowerInvariant() is not ("act" or "rules" or "regulations")) continue;
            if (CurrentLaw.ServiceRegulationsNamed(string.Join(' ', w.Skip(i).Take(5))) is [var forService, ..] &&
                Enumerable.Range(0, _ix.Docs.Count).Where(x => (_ix.Docs[x].Title ?? "").StartsWith(forService, StringComparison.OrdinalIgnoreCase) && !_docHidden(_ix.Docs[x].DocId)).ToHashSet() is { Count: > 0 } volumes)
            { explicitName = true; return volumes; }     // "Regulations for the Army": the service follows the keyword, and the set may be several volumes
            int end = i + 1 < w.Count && w[i + 1].Length == 4 && w[i + 1].All(char.IsDigit) ? i + 1 : i;
            for (int start = Math.Max(0, i - 4); start < i; start++)
            {
                var sc = _ix.Resolver.ResolveInstrument(w.GetRange(start, end - start + 1), d => _docHidden(_ix.Docs[d].DocId));
                if (sc.Kind == Mimamsa.Core.Legal.ScopeKind.Scoped && sc.Docs.Count > 0) { explicitName = true; return sc.Docs.ToHashSet(); }
            }
        }
        // no instrument phrase: a service noun or a procedure that one instrument governs names it (R1-D005, R1-D006).
        // Ordering aid only: other instruments' provisions still follow, and nothing is filtered out.
        var lower = " " + string.Join(' ', w).ToLowerInvariant() + " ";
        foreach (var (cue, instrument) in ServiceCues)
            if (lower.Contains(cue))
            {
                var sc = _ix.Resolver.ResolveInstrument(instrument.Split(' '), d => _docHidden(_ix.Docs[d].DocId));
                if (sc.Kind == Mimamsa.Core.Legal.ScopeKind.Scoped && sc.Docs.Count > 0) return sc.Docs.ToHashSet();
            }
        return new HashSet<int>();
    }

    /// The instrument phrases implied by the service and rank words of a question, in cue order; procedure cues excluded.
    internal static IEnumerable<string> ServiceWordCues(string question)
    {
        var w = question.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Select(x => x.Trim(',', '.', '?', ';', ':', '(', ')'));
        var lower = " " + string.Join(' ', w).ToLowerInvariant() + " ";
        foreach (var (cue, instrument) in ServiceCues)
            if (!ProcedureCues.Contains(cue) && lower.Contains(cue)) yield return instrument;
    }

    static readonly HashSet<string> ProcedureCues = new(StringComparer.Ordinal)
        { "court of inquiry", "courts of inquiry", "summary of evidence", "abstract of evidence", "armed forces tribunal", " aft " };

    /// The typed name is how a held instrument's printed title begins ("Entitlement Rules" -> "Entitlement Rules for Casualty
    /// Pensionary Awards ..., 2008"), so it is not reported as not held. A typed year must be in that title or its dates.
    public static bool TitleBegins(IReadOnlyList<string> words, string? title, string? issueDate)
    {
        static string N(string x) => System.Text.RegularExpressions.Regex.Replace(x, @"[^A-Za-z0-9]+", " ").Trim();
        var year = words.Count > 0 && words[^1].Length == 4 && words[^1].All(char.IsDigit) ? words[^1] : null;
        var name = N(string.Join(' ', year is null ? words : words.Take(words.Count - 1)));
        return name.Contains(' ')   // "Rules" alone names nothing
            && (N(title ?? "") + " ").StartsWith(name + " ", StringComparison.OrdinalIgnoreCase)
            && (year is null || title!.Contains(year) || issueDate?.StartsWith(year, StringComparison.Ordinal) == true);
    }

    /// R1 PE-14: instruments a question names that this library does not hold ("Coast Guard Act", "Army Order 12 of 2019").
    /// Capitalised phrase before Act/Rules/Regulations/Code (with an optional year), or an Army/Navy/Air Force Order or
    /// Instruction by number. Reported only when no held, visible statute resolves for the phrase; absence in the library
    /// is not evidence that the instrument does not exist.
    public List<string> NotHeldInstruments(string question)
    {
        var outp = new List<string>();
        if (string.IsNullOrWhiteSpace(question)) return outp;
        Func<int, bool> hidden = d => _docHidden(_ix.Docs[d].DocId);
        foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(question,
                     @"\b((?:[A-Z][A-Za-z()&'-]*\s+){1,5})(Act|Rules|Regulations|Code)\b(?:,?\s+(\d{4}))?"))
        {
            var words = m.Groups[1].Value.Split(' ', StringSplitOptions.RemoveEmptyEntries)
                .SkipWhile(x => x is "The" or "Under" or "What" or "Is" or "Does" or "Can" or "In" or "Of" or "A" or "An").ToList();
            if (words.Count == 0) continue;
            words.Add(m.Groups[2].Value);
            if (m.Groups[3].Success) words.Add(m.Groups[3].Value);
            var sc = _ix.Resolver.ResolveInstrument(words, hidden);
            if (sc.Kind == Mimamsa.Core.Legal.ScopeKind.NotHeld
                && !Enumerable.Range(0, _ix.Docs.Count).Any(d => _ix.Docs[d].IsStatute && !hidden(d) && TitleBegins(words, _ix.Docs[d].Title, _ix.Docs[d].IssueDate))) outp.Add(string.Join(' ', words));
        }
        foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(question,
                     @"\b(Army|Navy|Air Force|Special Army)\s+(Order|Instruction)s?\s+(?:No\.?\s*)?(\d+)\s+of\s+(\d{4})\b", System.Text.RegularExpressions.RegexOptions.IgnoreCase))
        {
            var phrase = m.Value.Trim();
            var key = m.Groups[3].Value + " of " + m.Groups[4].Value;
            bool held = _ix.Docs.Any(d => !_docHidden(d.DocId) && ((d.Title ?? "").Contains(phrase, StringComparison.OrdinalIgnoreCase)
                || ((d.Title ?? "").Contains(m.Groups[1].Value + " " + m.Groups[2].Value, StringComparison.OrdinalIgnoreCase) && (d.Number ?? d.Title ?? "").Contains(key))));
            if (!held) outp.Add(phrase);
        }
        foreach (var (force, act) in OtherForces)      // a force outside the three services is governed by its own Act
            if (force.IsMatch(question) && !outp.Any(o => o.StartsWith(act[..^6], StringComparison.OrdinalIgnoreCase)) && _ix.Resolver.ResolveInstrument(act.Replace(",", "").Split(' ').ToList(), hidden).Kind == Mimamsa.Core.Legal.ScopeKind.NotHeld) outp.Add(act);
        foreach (var name in CurrentLaw.ServiceRegulationsNamed(question))
            if (!_ix.Docs.Any(d => !_docHidden(d.DocId) && (d.Title ?? "").Contains(name, StringComparison.OrdinalIgnoreCase))) outp.Add(name);
        return outp.Distinct(StringComparer.OrdinalIgnoreCase).ToList();
    }

    /// Armed forces of the Union outside the Army, Navy and Air Force, with the Act that governs each.
    static readonly (System.Text.RegularExpressions.Regex Force, string Act)[] OtherForces = new[]
    {
        (@"\bcoast\s*guards?\b", "Coast Guard Act, 1978"), (@"\b(border security force|BSF)\b", "Border Security Force Act, 1968"),
        (@"\b(central reserve police|CRPF)\b", "Central Reserve Police Force Act, 1949"), (@"\b(indo-tibetan border police|ITBP)\b", "Indo-Tibetan Border Police Force Act, 1992"),
        (@"\b(sashastra seema bal|SSB)\b", "Sashastra Seema Bal Act, 2007"), (@"\b(central industrial security force|CISF)\b", "Central Industrial Security Force Act, 1968"),
        (@"\bassam rifles\b", "Assam Rifles Act, 2006"),
    }.Select(x => (new System.Text.RegularExpressions.Regex(x.Item1, System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.Compiled), x.Item2)).ToArray();

    internal static string? ServiceNamed(string text)
    {
        var s = System.Text.RegularExpressions.Regex.Matches(text, @"\b(Army|Navy|Air\s+Force)\s+Act\b").Select(m => m.Groups[1].Value[0] switch { 'N' => "Navy", _ => m.Groups[1].Value == "Army" ? "Army" : "Air Force" }).Distinct().ToList();
        return s.Count == 1 ? s[0] : null;
    }

    /// A named scheme, rank or body in a question ("Agniveer") that no held Act, Rules or Regulations print, with the held
    /// documents that do (notifications and orders first, then the latest); none: nothing held mentions it.
    public List<NamedElsewhere> NamesOutsideStatutes(string question)
    {
        var outp = new List<NamedElsewhere>();
        var instruments = string.Join(" ", NotHeldInstruments(question));
        // the Acts, Rules and Regulations the statement rests on, the Army's first
        var searched = Enumerable.Range(0, _ix.Docs.Count).Where(d => _ix.Docs[d].DocType is "act" or "rules" or "regulations" && !_docHidden(_ix.Docs[d].DocId))
            .OrderBy(d => _ix.Service[d] == "army" ? 0 : 1).ThenBy(d => _ix.Docs[d].Title, StringComparer.Ordinal).Select(d => _ix.Docs[d].Title ?? _ix.Docs[d].DocId).ToList();
        foreach (var w in CurrentLaw.NamedWords(question).Where(w => !instruments.Contains(w, StringComparison.OrdinalIgnoreCase)))
        {
            var t = w.ToLowerInvariant();
            var forms = _ix.StemGroups.TryGetValue(Text.Stem(t), out var g) ? g.Append(t).Distinct() : new[] { t };
            var docs = new Dictionary<int, int>();   // document -> first passage printing the word
            foreach (var f in forms) if (_ix.Postings.TryGetValue(f, out var post)) foreach (var p in post) docs.TryAdd(_ix.DocOf(p.P), p.P);
            var seen = docs.Keys.Where(d => !_docHidden(_ix.Docs[d].DocId)).Select(d => _ix.Docs[d]).ToList();
            var at = docs.ToDictionary(x => _ix.Docs[x.Key].DocId, x => x.Value, StringComparer.Ordinal);
            if (seen.Any(d => d.DocType is "act" or "rules" or "regulations")) continue;
            outp.Add(new NamedElsewhere(w, seen.Count, seen.OrderBy(d => d.IsCaseLaw ? 1 : 0).ThenByDescending(d => d.IssueDate, StringComparer.Ordinal)
                .Take(5).Select(d => new NamedIn(d.DocId, d.Title ?? d.DocId, d.DocType, d.IssueDate, ServiceNamed(_ix.Passages[at[d.DocId]].Text))).ToList(), searched.Take(6).ToList(), searched.Count));
        }
        return outp;
    }

    static bool InstrumentKindWord(string w) =>
        w.Trim(',', '.', ';', ':', '(', ')').ToLowerInvariant() is "act" or "acts" or "rule" or "rules" or "regulation" or "regulations" or "order" or "orders" or "manual" or "code";

    /// Cue (lower case, space-padded where a whole word is meant) -> the instrument phrase it implies. Procedures first:
    /// a court of inquiry or a summary of evidence is governed by the Army Rules even when a soldier is mentioned.
    static readonly (string Cue, string Instrument)[] ServiceCues =
    {
        ("court of inquiry", "Army Rules 1954"), ("courts of inquiry", "Army Rules 1954"),
        ("summary of evidence", "Army Rules 1954"), ("abstract of evidence", "Army Rules 1954"),
        ("armed forces tribunal", "Armed Forces Tribunal Act 2007"), (" aft ", "Armed Forces Tribunal Act 2007"),
        (" soldier", "Army Act 1950"), (" sepoy", "Army Act 1950"), (" jawan", "Army Act 1950"), (" havildar", "Army Act 1950"),
        (" naik", "Army Act 1950"), (" lance naik", "Army Act 1950"), (" subedar", "Army Act 1950"), (" rifleman", "Army Act 1950"),
        (" gunner", "Army Act 1950"), (" sapper", "Army Act 1950"), (" signalman", "Army Act 1950"),
        // R1.1 PE-13: words used only of the Army (an "Army Rule" by number names the Army Rules)
        (" army rule", "Army Rules 1954"), (" the army", "Army Act 1950"), (" jco", "Army Act 1950"), (" kote", "Army Act 1950"),
        (" quarter guard", "Army Act 1950"), (" battalion", "Army Act 1950"), (" company commander", "Army Act 1950"),
        (" risaldar", "Army Act 1950"), (" sowar", "Army Act 1950"),
        (" airman", "Air Force Act 1950"), (" airmen", "Air Force Act 1950"), (" corporal", "Air Force Act 1950"),
        (" sergeant", "Air Force Act 1950"), (" warrant officer", "Air Force Act 1950"),
        (" sailor", "Navy Act 1957"), (" seaman", "Navy Act 1957"), (" petty officer", "Navy Act 1957"), (" the navy", "Navy Act 1957"),
        (" the air force", "Air Force Act 1950"),
    };

    public SearchResult Search(string raw, SearchFilters filters, bool plainAfterConfirmation = false, string? service = null)
    {
        var semantic = ActiveSemantic;   // C16 B06: null when the activation gate disables semantic search for this request
        ParsedQuery q;
        // A citation such as "(2013) 7 SCC 316" uses brackets as part of the identifier, not as query syntax (C14 F06).
        if (!plainAfterConfirmation && Legal.LegalIdentifierResolver.IsIdentifierQuery(raw ?? ""))
            q = new ParsedQuery(raw!, false, true, null, raw!.Split(' ', StringSplitOptions.RemoveEmptyEntries));
        else try { q = plainAfterConfirmation ? QueryParser.PlainWords(raw!) : QueryParser.Parse(raw!); }
        catch (ParseException e)
        {
            return new SearchResult("parser_error", "parser_error", Array.Empty<Chip>(), Array.Empty<Hit>(), 0, 0,
                new Dictionary<string, IReadOnlyList<FacetValue>>(), e.Message, e.Position, Array.Empty<string>(), Array.Empty<IReadOnlyList<string>>(), Array.Empty<string>());
        }
        var ctx = new Ctx { Exact = q.Exact };
        // C16 S3-D: one hidden decision per document for this query, shared by the case-name, identifier, instrument
        // scope and spelling rules, so no chip or suggestion names, counts or draws vocabulary from a hidden document
        // (withdrawn, restricted, or excluded at the response boundary). With nothing hidden nothing changes.
        var hidMemo = new sbyte[_ix.Docs.Count];
        bool HiddenDoc(int d)
        {
            if (hidMemo[d] == 0) hidMemo[d] = _docHidden(_ix.Docs[d].DocId) ? (sbyte)1 : (sbyte)2;
            return hidMemo[d] == 1;
        }
        ctx.Hidden = HiddenDoc;
        var notes = new List<string> { "Word and phrase search (BM25). Meaning-based search is not included in this release." };
        // C16 WP05: hits are held as entries (passage, score, explicit hit or -1) until a hit is read. Explicit hits are
        // the pinned, mention, case-name, title, heading-first, fused and reranked ones, created as before; a ranked
        // lexical hit (-1) is created on read as new Hit(p, "lexical", score, Reasons(p, ctx)), as it was eagerly.
        var ordered = new Entries(this, ctx);
        var seen = new HashSet<int>();
        string mode = "lexical";
        if (q.Exact) ctx.Chips.Add(new Chip("mode", "Exact: lexical only, no abbreviation expansion", null));

        if (q.Plain)
        {
            var (pinned, mentions, rest) = IdentifierTiers(q.Raw, ctx);
            foreach (var h in pinned) if (seen.Add(h.PassageIndex)) ordered.Add(h);
            // Case-name tier (C14 F02): a query naming the parties pins those judgments above judgments that cite them.
            if (rest.Count > 0 && Identifiers.Recognise(q.Raw).Count == 0 && _ix.Resolver.ResolveCaseName(rest, HiddenDoc) is { } cn)
            {
                if (cn.TooMany)
                    ctx.Chips.Add(new Chip("case_name", $"Party name matches {cn.Count} judgments",
                        $"Too many to pin. Add the other party (“X v Y”), the year, or use party:“{string.Join(" ", cn.Terms)}”. Results below are ranked by words."));
                else
                {
                    ctx.Chips.Add(new Chip("case_name", cn.Docs.Count == 1 ? $"Case name · {_ix.Resolver.CaseLabel(cn.Docs[0])}" : $"Case name · {cn.Docs.Count} judgments with these parties",
                        "Matched against the parties recorded in the judgment metadata (crawler, not verified). Judgments that only cite the case follow as ranked results."));
                    var cnDocs = cn.Docs.ToList();
                    if (CaseNameExactOrder && cnDocs.Count > 1)
                        cnDocs = cnDocs.Select((d, i) => (d, i, ex: _ix.Resolver.PartyExactness(d, rest), cited: CitedBy(d), court: Legal.LegalIdentifierResolver.CourtLevel(_ix.Docs[d])))
                                       .OrderByDescending(x => x.ex).ThenByDescending(x => x.cited).ThenBy(x => x.court).ThenBy(x => x.i).Select(x => x.d).ToList();
                    foreach (var d in cnDocs)
                        if (seen.Add(_ix.DocPassages[d][0]))
                        {
                            var why = new List<string> { $"Case name: parties {_ix.Resolver.CaseLabel(d)} (metadata, not verified)" };
                            if (CaseNameExactOrder && cnDocs.Count > 1)
                                why.Add($"Order among {cnDocs.Count} judgments with these parties: party match {_ix.Resolver.PartyExactness(d, rest) switch { 3 => "exact, in the printed order", 2 => "exact", _ => "partial" }}; its own citation printed in {CitedBy(d)} other held judgment(s); court level; date. Citation counts are text matches, not treatment");
                            ordered.Add(new Hit(_ix.DocPassages[d][0], "case_name", 1e9, why));
                        }
                }
            }
            if (ordered.Count > 0) mode = "identifier";
            foreach (var h in mentions) if (seen.Add(h.PassageIndex)) ordered.Add(h);
            if (!q.Exact && mode == "lexical" && rest.Count > 0 && Speller.Suggest(rest, HiddenDoc) is { } suggestion)
                ctx.Chips.Add(new Chip("suggestion", $"Did you mean: {suggestion}", suggestion));
            if (rest.Count > 0)
            {
                // Short-title match: plain words that are exactly an instrument's title (ignoring years/stopwords) put
                // that instrument's first passage first, labelled as a title match.
                var words = rest.SelectMany(w => Text.Tokenize(w)).Select(t => t.Term).Where(t => !Text.Stopwords.Contains(t) && !t.All(char.IsDigit)).ToHashSet();
                if (words.Count >= 2)
                {
                    var titleSets = StatuteTitleSets;
                    for (int d = 0; d < _ix.Docs.Count; d++)
                        if (_ix.Docs[d].IsStatute && titleSets[d]!.SetEquals(words) && seen.Add(_ix.DocPassages[d][0]))
                            ordered.Add(new Hit(_ix.DocPassages[d][0], "title", 5e8, new[] { $"title match: {_ix.Docs[d].Title}" }));
                }
                var scores = PlainScores(rest, ctx);
                // C15 WP2/WP7: provision-heading boost for procedural plain-language queries (see ProvisionHeadings).
                if (!q.Exact && Headings is not null)
                    scores = Boost(scores, rest, ctx.HeadingReasons);
                // In hybrid and rerank modes the matched provisions are placed before fused/reranked results (after the
                // identifier, case-name and title tiers): rank fusion would otherwise dilute the boost. Added after the
                // C14 walkthrough queries showed no effect in hybrid mode (development data; DECLARATIONS.md item 3).
                if (ctx.HeadingReasons.Count > 0 && (semantic is not null || Reranker is not null) && !q.Exact)
                    foreach (var p in ctx.HeadingReasons.Keys.Where(scores.Contains).OrderByDescending(scores.ScoreOf).ThenBy(p => p))
                        if (!_docHidden(_ix.Passages[p].DocId) && seen.Add(p)) ordered.Add(new Hit(p, "lexical", scores.ScoreOf(p), Reasons(p, ctx)));
                // ---- C15 WP2 rerank stage (begin). Only when a reranker is configured; pinned tiers above are untouched.
                if (Reranker is not null && !q.Exact)
                {
                    var lex = scores.Ranked();
                    var query = string.Join(" ", rest);
                    var dense = semantic is null ? new List<(int Passage, double Score)>()
                        : semantic.TopK(query, Hybrid.RerankPool, p => !_docHidden(_ix.Passages[p].DocId)).ToList();
                    var pool = new List<(int p, bool lexical)>();
                    var inPool = new HashSet<int>();
                    foreach (var p in lex.Where(p => !seen.Contains(p) && !_docHidden(_ix.Passages[p].DocId)).Take(Hybrid.RerankPool)) if (inPool.Add(p)) pool.Add((p, true));
                    foreach (var (p, _) in dense) if (!seen.Contains(p) && inPool.Add(p)) pool.Add((p, false));
                    var rr = pool.Count == 0 ? Array.Empty<float>() : Reranker.Score(query, pool.Select(x => _ix.Passages[x.p].Text).ToList());
                    var kept = pool.Select((x, i) => (x.p, x.lexical, s: rr[i], i))
                                   .Where(x => x.lexical || x.s >= Hybrid.RerankAdmit)
                                   .OrderByDescending(x => x.s).ThenBy(x => x.i).ToList();
                    foreach (var k in kept)
                    {
                        if (!seen.Add(k.p)) continue;
                        var why = new List<string>(k.lexical ? Reasons(k.p, ctx) : Array.Empty<string>());
                        why.Add($"Reranked by textual relevance (cross-encoder logit {k.s:0.00}); textual relevance is not legal relevance");
                        ordered.Add(new Hit(k.p, k.lexical ? "lexical" : "semantic", k.s, why));
                    }
                    ordered.AddRanked(scores, seen);   // lexical tail beyond the pool
                    if (mode == "lexical" && pool.Count > 0) mode = "hybrid";
                    notes[0] = $"Hybrid search (BM25{(semantic is null ? "" : $" with embedding candidates: {semantic.Description}")}, reranked by {Reranker.Description}). Identifier matches are placed first and are never re-ranked.";
                }
                else
                // ---- C15 WP2 rerank stage (end)
                // ---- C14 S4 hybrid hook (begin). Only plain, non-exact queries; identifier and title tiers above are
                // already placed and are never re-ranked. With no semantic scorer this block is skipped entirely.
                if (semantic is not null && !q.Exact)
                {
                    var lex = scores.Ranked();
                    // C15 WP2: eligibility is applied inside the dense scan (withdrawn passages never use up depth)
                    var dense = HybridAdmission.Admit(semantic.TopK(string.Join(" ", rest), Hybrid.DenseDepth, p => !_docHidden(_ix.Passages[p].DocId)), Hybrid);
                    var sim = dense.ToDictionary(x => x.Passage, x => x.Score);
                    foreach (var f in HybridFusion.Rrf(lex, dense.Select(x => x.Passage).ToList(), Hybrid))
                    {
                        if (!seen.Add(f.Passage)) continue;
                        var why = new List<string>(f.LexRank is null ? Array.Empty<string>() : Reasons(f.Passage, ctx));
                        if (f.DenseRank is { } dr) why.Add($"Similar wording (embedding similarity {sim[f.Passage]:0.00}, rank {dr}); similarity is not legal relevance");
                        ordered.Add(new Hit(f.Passage, f.LexRank is null ? "semantic" : "lexical", f.Fused, why));
                    }
                    ordered.AddRanked(scores, seen);   // lexical tail beyond fusion depth
                    if (mode == "lexical" && dense.Count > 0) mode = "hybrid";
                    notes[0] = $"Hybrid search (BM25 fused with embedding similarity: {semantic.Description}). Identifier matches are placed first and are never re-ranked.";
                }
                else
                // ---- C14 S4 hybrid hook (end)
                ordered.AddRanked(scores, seen);
            }
        }
        else
        {
            var scores = Eval(q.Root!, ctx);
            ordered.AddRanked(scores, seen);
            DescribeChips(q.Root!, ctx);
        }

        // eligibility is decided once per document within this query (C15 WP1), not once per passage hit
        var hiddenByDoc = new sbyte[_ix.Docs.Count];   // 0 not yet asked, 1 hidden, 2 shown
        ordered.Keep(p =>
        {
            int d = _ix.DocOf(p);
            if (hiddenByDoc[d] == 0) hiddenByDoc[d] = _docHidden(_ix.Docs[d].DocId) ? (sbyte)1 : (sbyte)2;
            return hiddenByDoc[d] == 2;
        });
        if (service is not null && Legal.LegalIdentifierResolver.ServiceLabels.TryGetValue(service, out var svcLabel))
        {
            ServicePreference(ordered, service, hybrid: mode == "hybrid");
            notes.Add($"Service preference: {svcLabel}. Ranked results from {svcLabel} instruments and judgments are raised and those of other services lowered; identifier, case-name and mention tiers are unchanged and nothing is excluded.");
        }
        else service = null;
        var facets = Facets(ordered, filters);
        var passByDoc = new sbyte[_ix.Docs.Count];
        ordered.Keep(p =>
        {
            int d = _ix.DocOf(p);
            if (passByDoc[d] == 0) passByDoc[d] = Pass(_ix.Docs[d], filters, null) ? (sbyte)2 : (sbyte)1;
            return passByDoc[d] == 2;
        });
        int docs = 0;
        var counted = new bool[_ix.Docs.Count];
        for (int i = 0; i < ordered.Count; i++) if (!counted[_ix.DocOf(ordered.P[i])]) { counted[_ix.DocOf(ordered.P[i])] = true; docs++; }
        var filtered = ordered.ToHitList();
        var state = filtered.Count > 0 ? "results" : "empty";
        // All filtered hits are returned in relevance order; the HTTP layer pages them by document (C14 F10).
        IReadOnlyList<ProvisionHit>? provisions = null;
        IReadOnlyList<ProvisionReferenceOutcome>? provisionRefs = null;
        GlossaryUse? gloss = null;
        IReadOnlyList<RelatedProvision>? related = null;
        if (Provisions is not null && q.Plain && !q.Exact && !plainAfterConfirmation)
        {
            gloss = Glossary?.Match(q.Raw);
            var lookup = Provisions.Lookup(q.Raw, _ix.Resolver, _docHidden, ProvisionIndex.DefaultTake,
                new ProvisionQuery(gloss is { Matches.Count: > 0 } ? gloss.Terms : null, ProvisionSemantic));
            provisions = lookup.Hits; provisionRefs = lookup.References;
            if (RelatedProvisions) related = Provisions.Related(lookup.Hits, _docHidden);
        }
        return new SearchResult(state, mode, ctx.Chips, filtered, filtered.Count, docs, facets, null, null,
            ctx.Highlight.ToList(), ctx.Phrases, notes, service, provisions, gloss, related, provisionRefs);
    }

    // ------------------------------------------------------------------ V3 S2: citation count for case-name order
    readonly System.Collections.Concurrent.ConcurrentDictionary<int, int> _citedBy = new();

    /// Number of other held documents with a passage printing this judgment's own neutral or reported citation
    /// (phrase match on the citation's tokens). A count of text occurrences, not of treatment or approval.
    public int CitedBy(int d) => _citedBy.GetOrAdd(d, doc =>
    {
        if (_ix.Docs[doc].Judicial is not { } j) return 0;
        var cites = new List<string>(j.ReportedCitations);
        if (j.NeutralCitation is { } nc) cites.Add(nc);
        var docs = new HashSet<int>();
        foreach (var c in cites)
        {
            var toks = Text.Tokenize(c).Select(t => t.Term).ToList();
            if (toks.Count < 3) continue;   // too short to be a citation phrase
            foreach (var (p, _) in PhraseOccurrences(toks).Pairs()) if (_ix.DocOf(p) != doc) docs.Add(_ix.DocOf(p));
        }
        return docs.Count;
    });

    // ------------------------------------------------------------------ service preference (C14 F09, short term)
    public const double SameServiceBoost = 1.6, OtherServicePenalty = 0.5;

    /// Re-orders only the ranked tiers ("lexical", "title"): a document of the preferred service scores ×1.6, one of
    /// another service ×0.5, a general document ×1.0. Pinned tiers keep their place and order. Deterministic.
    /// Hybrid mode (Codex review of PR #70): fused RRF scores, the raw-BM25 lexical tail beyond LexicalDepth and
    /// dense-only ("semantic") hits are not on one scale, so the preference is applied to a rank-based score
    /// 1/(RrfK + position) over the incoming hybrid order (fused hits, then the tail). Equal multipliers therefore keep
    /// that order exactly, and dense-only hits are ranked with the others instead of being treated as pinned.
    /// Lexical-only search keeps the original BM25 × multiplier behaviour.
    /// C16 WP05: applied to the entries in place (same order and scores as the former list version).
    void ServicePreference(Entries hits, string service, bool hybrid = false)
    {
        bool Ranked(int i) => hits.Tier(i) is "lexical" || (hybrid && hits.Tier(i) is "semantic");
        double F(int p) => _ix.Service[_ix.DocOf(p)] is not { } s ? 1.0 : s == service ? SameServiceBoost : OtherServicePenalty;
        var fixedPart = new List<int>();
        var ranked = new List<int>();
        for (int i = 0; i < hits.Count; i++) (Ranked(i) ? ranked : fixedPart).Add(i);
        var s = new double[ranked.Count];
        for (int i = 0; i < ranked.Count; i++) s[i] = (hybrid ? 1.0 / (HybridRankK + i + 1) : hits.S[ranked[i]]) * F(hits.P[ranked[i]]);
        var order = Ranking.Descending(s, ranked.Count);   // by s descending, then by i (stable)
        hits.Reorder(fixedPart.Concat(order.Select(k => ranked[k])).ToArray(), fixedPart.Count, order.Select(k => s[k]).ToArray());
    }

    /// Same constant as the default RRF k (HybridOptions.RrfK), so a position weight matches the fusion's own scale.
    public const int HybridRankK = 60;

    // ------------------------------------------------------------------ document-level pages and instrument groups (C14 F10, F11)
    public sealed record GroupVariant(int Doc, string Label, int Passage);
    public sealed record ResultGroup(int Doc, IReadOnlyList<GroupVariant> Variants);
    public sealed record ResultPage(IReadOnlyList<Hit> Hits, IReadOnlyList<ResultGroup> Groups, int Page, int PageSize, int PageCount, int TotalGroups,
                                    IReadOnlyDictionary<int, int> PassageCounts);
    public const int DefaultPageSize = 25, MaxPageSize = 100;

    /// Groups hits by instrument (editions and language versions of one instrument form one group, represented by
    /// the English, unsuffixed copy when it has hits) and returns one page of groups. Passages keep the relevance
    /// order of the full result; sort "new"/"old" orders groups by the representative's date (undated last).
    public ResultPage Page(SearchResult r, int page, int size, string? sort)
    {
        size = Math.Clamp(size <= 0 ? DefaultPageSize : size, 1, MaxPageSize);
        var order = new List<string>();
        var members = new Dictionary<string, List<int>>(StringComparer.Ordinal);
        var firstPassage = new Dictionary<int, int>();
        // C16 WP05: passages are read from the hit list without creating Hit objects; only the page's hits are created.
        var all = r.Hits;
        var hl = all as HitList;
        int n = all.Count;
        int PassageAt(int i) => hl is not null ? hl.PassageAt(i) : all[i].PassageIndex;
        for (int i = 0; i < n; i++)
        {
            int p = PassageAt(i), d = _ix.DocOf(p);
            if (!firstPassage.TryAdd(d, p)) continue;
            var key = _ix.GroupKey[d];
            if (!members.TryGetValue(key, out var l)) { members[key] = l = new(); order.Add(key); }
            l.Add(d);
        }
        var groups = order.Select(k =>
        {
            var ds = members[k];
            int rep = ds.OrderBy(d => Legal.LegalIdentifierResolver.PrimaryRank(_ix.Docs[d])).ThenBy(d => ds.IndexOf(d)).First();
            return new ResultGroup(rep, ds.Where(d => d != rep).Select(d => new GroupVariant(d, Legal.LegalIdentifierResolver.VariantLabel(_ix.Docs[d]), firstPassage[d])).ToList());
        }).ToList();
        if (sort is "new" or "old")
        {
            var idx = groups.Select((g, i) => (g, i)).ToList();
            string Date(ResultGroup g) => _ix.Docs[g.Doc].IssueDate ?? "";
            groups = (sort == "new"
                ? idx.OrderBy(x => Date(x.g).Length == 0).ThenByDescending(x => Date(x.g), StringComparer.Ordinal)
                : idx.OrderBy(x => Date(x.g).Length == 0).ThenBy(x => Date(x.g), StringComparer.Ordinal)).ThenBy(x => x.i).Select(x => x.g).ToList();
        }
        int pages = Math.Max(1, (groups.Count + size - 1) / size);
        page = Math.Clamp(page <= 0 ? 1 : page, 1, pages);
        var slice = groups.Skip((page - 1) * size).Take(size).ToList();
        // Passages carried by a page: the first LeadPassages in relevance order (unchanged from before paging, so the
        // top of the ranking is complete), then at most PassagesPerGroup per document. Counts are reported per group.
        var shown = slice.Select(g => g.Doc).ToHashSet();
        var perDoc = new Dictionary<int, int>();
        var counts = new Dictionary<int, int>();
        var hits = new List<Hit>();
        for (int i = 0; i < n; i++)
        {
            int d = _ix.DocOf(PassageAt(i));
            if (!shown.Contains(d)) continue;
            counts[d] = counts.GetValueOrDefault(d) + 1;
            if (hits.Count < LeadPassages || perDoc.GetValueOrDefault(d) < PassagesPerGroup) { hits.Add(all[i]); perDoc[d] = perDoc.GetValueOrDefault(d) + 1; }
        }
        return new ResultPage(hits, slice, page, size, pages, groups.Count, counts);
    }
    public const int LeadPassages = 20, PassagesPerGroup = 3;

    // ------------------------------------------------------------------ identifier tiers
    /// Whether the question names a decision: a citation or case number, or parties recorded for a held judgment. The parties
    /// are found by the same matching as in the search; inside a sentence it is tried on the words on both sides of "v".
    public bool NamesCase(string question)
    {
        if (Identifiers.Recognise(question).Any(i => i.Kind != IdKind.Section)) return true;
        bool Hidden(int d) => _docHidden(_ix.Docs[d].DocId);
        var w = question.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        if (_ix.Resolver.ResolveCaseName(w, Hidden) is not null) return true;
        for (int i = 1; i < w.Length - 1; i++)
            if (w[i].TrimEnd('.').ToLowerInvariant() is "v" or "vs" or "versus")
                for (int l = 1; l <= 4 && i - l >= 0; l++)
                    for (int r = 1; r <= 4 && i + r < w.Length; r++)
                        if (_ix.Resolver.ResolveCaseName(w[(i - l)..(i + r + 1)], Hidden) is not null) return true;
        return false;
    }

    (List<Hit> pinned, List<Hit> mentions, List<string> rest) IdentifierTiers(string raw, Ctx ctx)
    {
        var ids = Identifiers.Recognise(raw);
        var pinned = new List<Hit>(); var mentions = new List<Hit>();
        // words outside identifier spans
        var outside = new System.Text.StringBuilder();
        int last = 0;
        foreach (var id in ids) { outside.Append(raw, last, id.Start - last).Append(' '); last = id.End; }
        outside.Append(raw[last..]);
        var restWords = outside.ToString().Split(' ', StringSplitOptions.RemoveEmptyEntries).ToList();

        foreach (var id in ids.Where(i => i.Kind != IdKind.Section))
        {
            var idToks = Text.Tokenize(id.Raw).Select(t => t.Term).ToList();
            var label = id.Kind switch { IdKind.NeutralCitation => "Neutral citation", IdKind.ReportedCitation => "Reported citation", _ => "Case number" };
            var docs = new SortedSet<int>();
            if (_ix.MetaIds.TryGetValue(id.Normalized, out var m)) docs.UnionWith(m);
            var cover = new SortedSet<int>();
            if (_ix.CoverIds.TryGetValue(id.Normalized, out var c)) cover.UnionWith(c.Where(d => !docs.Contains(d)));
            docs.RemoveWhere(d => ctx.Hidden(d)); cover.RemoveWhere(d => ctx.Hidden(d));   // C16 S3-D: never counted or pinned
            ctx.Chips.Add(new Chip("identifier", $"{label} · {id.Raw.Trim()}", docs.Count + cover.Count > 0 ? $"{docs.Count + cover.Count} matching document(s)" : "no document carries this identifier"));
            if (docs.Count + cover.Count == 0 && id.Kind is IdKind.ReportedCitation or IdKind.NeutralCitation)
                ctx.Chips.Add(new Chip("not_held", $"Citation not recorded in this library: {id.Raw.Trim()}",
                    "No held document carries this citation in its metadata or in the masthead of its first page. Parallel citations (SCC, AIR, SCALE) are often not recorded: search the party names or the neutral citation. Absence here is not evidence that the judgment is not held, or that it does not exist."));
            ctx.Phrases.Add(idToks);
            var mentionHits = PhraseOccurrences(idToks);
            // A document-level identifier pins ONE representative passage per matching document: a passage that
            // contains the identifier (labelled as such), else the document's first passage (labelled as a document
            // match, not an identifier hit). Other passages are not inflated into identifier hits (review F05).
            foreach (var (set, why) in new[] { (docs, $"{label} {id.Raw.Trim()} in document metadata"), (cover, $"{label} {id.Raw.Trim()} printed at the top of p.1 (extracted, not verified)") })
                foreach (var d in set)
                {
                    var ps = _ix.DocPassages[d];
                    var withId = ps.Where(mentionHits.Contains).ToList();
                    if (withId.Count > 0)
                        foreach (var p in withId.Take(3))
                            pinned.Add(new Hit(p, "identifier", 1e9, new[] { why, "the identifier appears in this passage" }));
                    else
                        pinned.Add(new Hit(ps[0], "document", 1e9, new[] { why + "; this passage is the document's first passage and does not itself contain the identifier" }));
                }
            foreach (var (p, n) in mentionHits.Pairs().OrderByDescending(kv => kv.n).ThenBy(kv => kv.p))
                if (!docs.Contains(_ix.DocOf(p)) && !cover.Contains(_ix.DocOf(p)))
                    mentions.Add(new Hit(p, "mention", 1e6 + n, new[] { $"mentions {id.Raw.Trim()} ({n}); a mention is not the identified document" }));
        }

        foreach (var id in ids.Where(i => i.Kind == IdKind.Section))
        {
            // Instrument scoping (review F05, F14) and short names/abbreviations (C14 F01): Legal.LegalIdentifierResolver.
            // R1-D008: "Army Rule 180" names the Army Rules, not the Army Act. A Rule or Regulation provision word implies
            // that kind of instrument when the typed words name no kind themselves.
            var instrWords = restWords;
            if (id.ProvisionWord is "Rule" or "Regulation" && restWords.Count > 0 && !restWords.Any(w => InstrumentKindWord(w)))
                instrWords = restWords.Append(id.ProvisionWord + "s").ToList();
            var scope = _ix.Resolver.ResolveInstrument(instrWords, ctx.Hidden);
            if (scope.Kind is Legal.ScopeKind.NotHeld && !ReferenceEquals(instrWords, restWords))
                scope = _ix.Resolver.ResolveInstrument(restWords, ctx.Hidden);
            var actWords = scope.Terms.ToList();
            void AliasChips()
            {
                foreach (var a in scope.Aliases)
                    ctx.Chips.Add(new Chip("alias", $"{a.Alias.ToUpperInvariant()} → {a.HeldTitle}",
                        $"The letters “{a.Alias.ToUpperInvariant()}” were read as the held instrument “{a.HeldTitle}”. An alias says which title was searched; it is not a statement that two instruments are equivalent."));
            }
            if (scope.Kind == Legal.ScopeKind.NotHeld)
            {
                ctx.Chips.Add(new Chip("not_held", $"No instrument titled “{scope.Text}” in this library",
                    $"{id.ProvisionWord} {id.Base}{id.Sub} was not looked up in any other instrument. The words are searched as plain text. Absence here is not evidence that the instrument or provision does not exist."));
                ctx.Phrases.Add(Text.Tokenize(id.Raw).Select(t => t.Term).ToList());
                continue;
            }
            if (scope.Kind == Legal.ScopeKind.Ambiguous)
            {
                ctx.Chips.Add(new Chip("ambiguous", $"{id.ProvisionWord} {id.Base}{id.Sub}: which instrument?", "Several instruments could be meant: " + scope.Text + ". Add the full title or year."));
                AliasChips();
                restWords.Clear();
                continue;
            }
            var scoped = scope.Docs.ToList();
            var scopeText = scope.Text;
            if (scope.Kind == Legal.ScopeKind.Scoped) restWords.Clear();
            var label = $"{id.ProvisionWord} {id.Base}{id.Sub}";
            ctx.Chips.Add(new Chip("identifier", $"{label} · {scopeText}", null));
            AliasChips();
            var found = new List<(int p, int strength)>();
            foreach (var d in scoped)
                foreach (var p in _ix.DocPassages[d])
                {
                    int st = Identifiers.ProvisionStrength(_ix.Passages[p].Text, id.Base!, id.Sub, true);
                    if (st > 0) found.Add((p, st));
                }
            // Regulations: the split paragraphs decide, because their printed layouts differ from Acts ("557" alone on its line)
            if (scoped.Count > 0 && DisplayProvisions is { } held && scoped.All(d => ServiceRegulations.Is(_ix.Docs[d])))
            {
                var own = HeldParagraphs(held.Units, scoped.Select(d => _ix.Docs[d].DocId), id.Base!).Select(u => u.FirstPassage).ToList();
                found.RemoveAll(x => own.Contains(x.p));
                found.AddRange(own.Select(p => (p, 3)));
                if (own.Count == 0) ctx.Chips.Add(new Chip("not_held", $"{label}: no text in the copy held here", "The number may be printed blank, be missing from this copy, or not exist. Check the issued Regulations."));
            }
            foreach (var (p, st) in found.OrderByDescending(x => x.strength).ThenBy(x => x.p))
                pinned.Add(new Hit(p, "identifier", 1e9 + st, new[] { st switch
                {
                    3 => $"{label}: provision text in {_ix.Docs[_ix.DocOf(p)].Title}",
                    2 => $"{label}: heading in {_ix.Docs[_ix.DocOf(p)].Title}",
                    _ => $"{label}: reference in {_ix.Docs[_ix.DocOf(p)].Title}",
                } }));
            // mentions in other documents: provision reference together with the Act's name in the same passage
            if (actWords.Count > 0 && scoped.Count > 0 && scopeText != "")
            {
                var actPhrase = actWords;
                foreach (var (p, _) in PhraseOccurrences(actPhrase).Pairs())
                    if (!scoped.Contains(_ix.DocOf(p)) && Identifiers.PassageHasProvision(_ix.Passages[p].Text, id.Base!, id.Sub, false))
                        mentions.Add(new Hit(p, "mention", 1e6, new[] { $"refers to {label} of {string.Join(" ", actWords)}" }));
            }
            ctx.Phrases.Add(Text.Tokenize(id.Raw).Select(t => t.Term).ToList());
        }
        return (pinned, mentions, restWords);
    }

    /// The paragraphs with this number in a set of Regulations volumes; empty when the held copy prints no text for it.
    public static IEnumerable<ProvisionUnit> HeldParagraphs(IEnumerable<ProvisionUnit> units, IEnumerable<string> volumes, string number)
    {
        var v = volumes.ToHashSet(StringComparer.Ordinal);
        return units.Where(u => u.Kind == ServiceRegulations.Kind && v.Contains(u.DocId) && u.Number.Equals(number, StringComparison.OrdinalIgnoreCase));
    }

    static string NormTitle(string? t) => Legal.LegalIdentifierResolver.NormTitle(t);

    /// C16 WP05: the normalised title words of every statute (null for other documents), computed once per index
    /// instead of once per document for every query of two or more words. Same words, same comparison.
    HashSet<string>?[]? _titleSets;
    HashSet<string>?[] StatuteTitleSets => _titleSets ??= _ix.Docs.Select(d => d.IsStatute ? NormTitle(d.Title).Split(' ').ToHashSet() : null).ToArray();

    /// Phrase occurrences, ascending by passage (passage, count).
    sealed class Occ(int[] p, int[] n, int count)
    {
        public static readonly Occ None = new(Array.Empty<int>(), Array.Empty<int>(), 0);
        public readonly int[] P = p, N = n;
        public readonly int Count = count;
        public bool Contains(int passage) => Array.BinarySearch(P, 0, Count, passage) >= 0;
        public IEnumerable<(int p, int n)> Pairs() { for (int i = 0; i < Count; i++) yield return (P[i], N[i]); }
    }

    /// C15 WP1: merge join over the passage-ordered posting lists with binary search on the ascending positions (same
    /// result and order as the B1 dictionary/HashSet version, without materialising every posting). C16 WP05: the
    /// result is a pair of passage-ordered arrays instead of a dictionary (it was filled in passage order).
    Occ PhraseOccurrences(IReadOnlyList<string> terms)
    {
        if (terms.Count == 0 || terms.Any(t => !_ix.Postings.ContainsKey(t))) return Occ.None;
        var first = _ix.Postings[terms[0]];
        var others = terms.Skip(1).Select(t => _ix.Postings[t]).ToArray();
        var at = new int[others.Length];
        var cur = new int[]?[others.Length];
        var ps = new List<int>(); var ns = new List<int>();
        foreach (var post in first)
        {
            bool all = true;
            for (int k = 0; k < others.Length; k++)
            {
                var l = others[k];
                while (at[k] < l.Count && l[at[k]].P < post.P) at[k]++;
                cur[k] = at[k] < l.Count && l[at[k]].P == post.P ? l[at[k]].Pos : null;
                if (cur[k] is null) all = false;
            }
            if (!all) continue;
            int n = 0;
            foreach (var pos in post.Pos)
            {
                bool ok = true;
                for (int k = 0; k < others.Length && ok; k++) ok = Array.BinarySearch(cur[k]!, pos + k + 1) >= 0;
                if (ok) n++;
            }
            if (n > 0) { ps.Add(post.P); ns.Add(n); }
        }
        return ps.Count == 0 ? Occ.None : new Occ(ps.ToArray(), ns.ToArray(), ps.Count);
    }

    /// Positions of `term` in passage p (binary search on the passage-ordered list), or null.
    static int[]? PositionsIn(List<SearchIndex.Posting> post, int p)
    {
        int lo = 0, hi = post.Count - 1;
        while (lo <= hi)
        {
            int mid = (lo + hi) >>> 1, c = post[mid].P.CompareTo(p);
            if (c == 0) return post[mid].Pos;
            if (c < 0) lo = mid + 1; else hi = mid - 1;
        }
        return null;
    }

    // ------------------------------------------------------------------ plain words (ranked any-word match)
    Scored PlainScores(List<string> words, Ctx ctx)
    {
        var clauses = new List<(string display, QNode node, double weight)>();
        foreach (var w in words)
        {
            var toks = Text.Tokenize(w).Select(t => t.Term).ToList();
            if (toks.Count == 0) continue;
            if (toks.Count == 1 && Text.Stopwords.Contains(toks[0]) && words.Count > 1) continue;
            clauses.Add((w, toks.Count == 1 ? new QTerm(toks[0], false) : new QPhrase(toks, w), 1.0));
            var code = w.Trim('.', ',', ';', ':', '?', '!');
            if (!ctx.Exact && _ix.Abbrev.TryGetValue(code, out var ab) && code.All(char.IsUpper))
            {
                foreach (var meaning in ab.Preferred)
                {
                    var mt = Text.Tokenize(meaning).Select(t => t.Term).ToList();
                    if (mt.Count > 0) clauses.Add((meaning, mt.Count == 1 ? new QTerm(mt[0], false) : new QPhrase(mt, meaning), 0.8));
                }
                ctx.Chips.Add(new Chip("abbreviation", $"{code} → {string.Join(" | ", ab.Preferred)}",
                    (ab.Preferred.Count > 1 ? "several meanings searched; " : "one listed meaning searched; context decides; ") + ab.Origin));
            }
        }
        if (clauses.Count == 0) return Scored.Empty;
        var total = clauses.Count(c => c.weight >= 1.0);
        // Every clause is evaluated first, in order (their notes and highlights are recorded in the same order as
        // before); then the per-passage sums are formed in clause order, exactly as the dictionary accumulated them.
        var evals = clauses.Select(c => Eval(c.node, ctx)).ToList();
        var ps = new List<int>(); var s = new List<double>();
        double sum = 0; int hits = 0, cur = -1;
        void Close() { if (cur >= 0) { ps.Add(cur); s.Add(sum * (0.5 + 0.5 * Math.Min(1.0, (double)Math.Max(hits, 1) / Math.Max(total, 1)))); } }
        // coordination: passages matching more of the user's words rank higher (Lucene classic coord)
        var walk = new KWay(evals.Select(r => (r.P, r.Count)).ToArray());
        while (walk.Next(out int p, out int c, out int i))
        {
            if (p != cur) { Close(); cur = p; sum = 0; hits = 0; }
            sum = sum + evals[c].S[i] * clauses[c].weight;
            hits = hits + (clauses[c].weight >= 1.0 ? 1 : 0);
        }
        Close();
        return new Scored(ps.ToArray(), s.ToArray(), ps.Count);
    }

    /// C15 WP2/WP7 provision-heading boost on the passage-ordered scores (ProvisionHeadings.Picks; same rule and
    /// arithmetic as ProvisionHeadings.Boost on a dictionary: boosted passages get the new score, new ones are added).
    Scored Boost(Scored scores, IReadOnlyList<string> words, Dictionary<int, string> reasons)
    {
        var picks = Headings!.Picks(scores.ScoreOf, () => scores.Count > 0 ? scores.Max() : 1.0, words);
        if (picks.Count == 0) return scores;
        var map = new SortedDictionary<int, double>();
        foreach (var (p, s, why) in picks) { map[p] = s; reasons[p] = why; }
        return scores.With(map);
    }

    // ------------------------------------------------------------------ Boolean evaluation
    IEnumerable<string> Variants(string term, bool prefix, Ctx ctx)
    {
        if (prefix) return _ix.Postings.Keys.Where(k => k.StartsWith(term, StringComparison.Ordinal)).Take(256);
        if (ctx.Exact) return new[] { term };
        return _ix.StemGroups.TryGetValue(Text.Stem(term), out var g) ? g.Append(term).Distinct() : new[] { term };
    }

    /// Records that `display` matched passages `ps` (ascending) with counts `ns` (null = 1 each). The display takes
    /// its place in first-noted order when it is first noted with at least one passage, as before.
    static void Note(Ctx ctx, string display, int[] ps, int[]? ns, int count)
    {
        if (count == 0) return;
        if (!ctx.MatchedIndex.TryGetValue(display, out var i)) { i = ctx.Matched.Count; ctx.MatchedIndex[display] = i; ctx.Matched.Add((display, new List<Seg>())); }
        ctx.Matched[i].segs.Add(new Seg(ps, ns, count));
    }

    Scored Eval(QNode node, Ctx ctx)
    {
        switch (node)
        {
            case QTerm t:
            {
                var lists = new List<List<SearchIndex.Posting>>();
                foreach (var v in Variants(t.Term, t.Prefix, ctx))
                {
                    if (!_ix.Postings.TryGetValue(v, out var post)) continue;
                    ctx.Highlight.Add(v);
                    lists.Add(post);
                }
                int[] ps, tf;
                if (lists.Count == 1)
                {
                    var l = lists[0];
                    ps = new int[l.Count]; tf = new int[l.Count];
                    for (int i = 0; i < l.Count; i++) { ps[i] = l[i].P; tf[i] = l[i].Pos.Length; }
                }
                else
                {
                    // union of the variants' passage-ordered lists; tf is the sum of their position counts
                    var arrays = lists.Select(l => { var a = new int[l.Count]; for (int i = 0; i < a.Length; i++) a[i] = l[i].P; return a; }).ToArray();
                    var pl = new List<int>(); var tl = new List<int>();
                    var walk = new KWay(arrays.Select(a => (a, a.Length)).ToArray());
                    while (walk.Next(out int p, out int li, out int ii))
                    {
                        int n = lists[li][ii].Pos.Length;
                        if (pl.Count > 0 && pl[^1] == p) tl[^1] += n; else { pl.Add(p); tl.Add(n); }
                    }
                    ps = pl.ToArray(); tf = tl.ToArray();
                }
                double idf = _ix.Idf(ps.Length);
                var s = new double[ps.Length];
                for (int i = 0; i < ps.Length; i++) s[i] = idf * _ix.TfNorm(tf[i], ps[i]);
                Note(ctx, t.Term + (t.Prefix ? "*" : ""), ps, tf, ps.Length);
                return new Scored(ps, s, ps.Length);
            }
            case QPhrase ph:
            {
                var occ = PhraseOccurrences(ph.Terms);
                ctx.Phrases.Add(ph.Terms);
                // Df is the posting-list length (TryGetValue(t).Count before), read without loading the list
                double idf = ph.Terms.Sum(t => _ix.Postings.Df(t) is var df && df > 0 ? _ix.Idf(df) : 0);
                // A phrase that is itself a provision identifier ("Rule 8(3)(a)"): the provision's own text in an Act or
                // Rules document ranks before passages that merely mention it (exact-identifier rule, design 03 §2).
                var ids = Identifiers.Recognise(ph.Display);
                var prov = ids.Count == 1 && ids[0].Kind == IdKind.Section && ids[0].Start == 0 && ids[0].End >= ph.Display.TrimEnd().Length ? ids[0] : null;
                var s = new double[occ.Count];
                var provText = new List<int>();
                for (int i = 0; i < occ.Count; i++)
                {
                    int p = occ.P[i];
                    s[i] = idf * _ix.TfNorm(occ.N[i], p);
                    if (prov is not null && _ix.Docs[_ix.DocOf(p)].IsStatute)
                    {
                        int st = Identifiers.ProvisionStrength(_ix.Passages[p].Text, prov.Base!, prov.Sub, true);
                        if (st >= 2) { s[i] += 1000 * st; provText.Add(p); }
                    }
                }
                Note(ctx, "“" + ph.Display + "”", occ.P, occ.N, occ.Count);
                if (prov is not null) Note(ctx, $"{prov.ProvisionWord} {prov.Base}{prov.Sub} provision text", provText.ToArray(), null, provText.Count);
                return new Scored(occ.P, s, occ.Count);
            }
            case QAnd a:
            {
                var pos = a.Items.Where(i => i is not QNot).ToList();
                var neg = a.Items.OfType<QNot>().ToList();
                Scored? acc = null;
                foreach (var i in pos)
                {
                    var r = Eval(i, ctx);
                    acc = acc is null ? r : Scored.Intersect(acc, r);
                }
                acc ??= Scored.All(_ix.N);
                foreach (var n in neg)
                {
                    var r = Eval(n.Item, new Ctx { Exact = ctx.Exact });
                    acc = Scored.Except(acc, r);
                }
                return acc;
            }
            case QOr o:
            {
                // items are evaluated in order first (notes and highlights as before); each passage's score is then
                // 0.0 + s(item 0) + s(item 1) + ... over the items that matched it, in item order (GetValueOrDefault + s)
                var rs = o.Items.Select(i => Eval(i, ctx)).ToList();
                var ps = new List<int>(); var s = new List<double>();
                var walk = new KWay(rs.Select(r => (r.P, r.Count)).ToArray());
                while (walk.Next(out int p, out int li, out int ii))
                {
                    if (ps.Count > 0 && ps[^1] == p) s[^1] = s[^1] + rs[li].S[ii];
                    else { ps.Add(p); s.Add(0.0 + rs[li].S[ii]); }
                }
                return new Scored(ps.ToArray(), s.ToArray(), ps.Count);
            }
            case QNot n:
            {
                var r = Eval(n.Item, new Ctx { Exact = ctx.Exact });
                return Scored.Except(Scored.All(_ix.N), r);
            }
            case QNear nr:
            {
                var l = Eval(nr.Left, ctx); var r = Eval(nr.Right, ctx);
                var spans = new SpanSource(this, ctx);
                var ps = new List<int>(); var ss = new List<double>();
                for (int i = 0, j = 0; i < l.Count && j < r.Count;)
                {
                    int c = l.P[i].CompareTo(r.P[j]);
                    if (c < 0) { i++; continue; }
                    if (c > 0) { j++; continue; }
                    int p = l.P[i];
                    var ls = spans.Of(nr.Left, p); var rsp = spans.Of(nr.Right, p);
                    if (ls.Any(x => rsp.Any(y => Math.Max(0, Math.Max(x.s, y.s) - Math.Min(x.e, y.e) - 1) <= nr.Distance)))
                    { ps.Add(p); ss.Add(l.S[i] + r.S[j]); }
                    i++; j++;
                }
                return new Scored(ps.ToArray(), ss.ToArray(), ps.Count);
            }
            case QField f: return EvalField(f, ctx);
            default: return Scored.Empty;
        }
    }

    /// Word or phrase positions in one passage, for NEAR. C16 WP05: the posting lists of each operand are resolved
    /// once per NEAR evaluation instead of once per candidate passage (same lists, same positions, same order).
    sealed class SpanSource(SearchService svc, Ctx ctx)
    {
        readonly Dictionary<QNode, List<List<SearchIndex.Posting>>?> _lists = new(ReferenceEqualityComparer.Instance);

        List<List<SearchIndex.Posting>>? Lists(QNode node)
        {
            if (_lists.TryGetValue(node, out var l)) return l;
            var ix = svc._ix;
            switch (node)
            {
                case QTerm t:
                    l = new();
                    foreach (var v in svc.Variants(t.Term, t.Prefix, ctx))
                        if (ix.Postings.TryGetValue(v, out var post)) l.Add(post);
                    break;
                case QPhrase ph:
                    l = ph.Terms.All(ix.Postings.ContainsKey) ? ph.Terms.Select(t => ix.Postings[t]).ToList() : null;
                    break;
            }
            return _lists[node] = l;
        }

        public List<(int s, int e)> Of(QNode node, int p)
        {
            var res = new List<(int, int)>();
            switch (node)
            {
                case QTerm t:
                    foreach (var post in Lists(t)!)
                        if (PositionsIn(post, p) is { } xs) res.AddRange(xs.Select(i => (i, i)));
                    break;
                case QPhrase ph:
                    if (Lists(ph) is { } lists)
                    {
                        var sets = lists.Select(post => PositionsIn(post, p)?.ToHashSet() ?? new()).ToList();
                        foreach (var st in sets[0])
                            if (Enumerable.Range(1, sets.Count - 1).All(k => sets[k].Contains(st + k))) res.Add((st, st + sets.Count - 1));
                    }
                    break;
                case QOr o: foreach (var i in o.Items) res.AddRange(Of(i, p)); break;
                default: throw new ParseException("NEAR works between words or phrases.", 0);
            }
            return res;
        }
    }

    Scored DocPassages(Func<DocumentRecord, bool> pred, double score = 0)
    {
        var ps = new List<int>();
        for (int d = 0; d < _ix.Docs.Count; d++)
            if (pred(_ix.Docs[d])) ps.AddRange(_ix.DocPassages[d]);
        var arr = ps.ToArray();
        // passages are numbered document by document, so this is already ascending; kept exact if it ever is not
        for (int i = 1; i < arr.Length; i++) if (arr[i] <= arr[i - 1]) { arr = arr.Distinct().Order().ToArray(); break; }
        var s = new double[arr.Length];
        Array.Fill(s, score);
        return new Scored(arr, s, arr.Length);
    }

    static bool Contains(string? hay, IReadOnlyList<string> terms)
    {
        if (hay is null || terms.Count == 0) return false;
        var toks = Text.Tokenize(hay).Select(t => t.Term).ToList();
        for (int i = 0; i + terms.Count <= toks.Count; i++)
            if (Enumerable.Range(0, terms.Count).All(k => toks[i + k] == terms[k])) return true;
        return false;
    }

    Scored EvalField(QField f, Ctx ctx)
    {
        switch (f.Field)
        {
            case "title": return DocPassages(d => Contains(d.Title, f.Terms), 0.5);
            case "party": return DocPassages(d => Contains(d.Judicial?.Petitioner, f.Terms) || Contains(d.Judicial?.Respondent, f.Terms));
            case "judge":
                ctx.Chips.Add(new Chip("caveat", "Judge metadata may be incomplete (crawler); absence here is not evidence.", "Supreme Court records often hold only the first judge. Read the bench from the original."));
                return DocPassages(d => d.Judicial?.Judges.Any(j => Contains(j, f.Terms)) == true);
            case "court": return DocPassages(d => Contains(d.Judicial?.Court ?? d.IssuingAuthority, f.Terms));
            case "bench": return DocPassages(d => Contains(d.Judicial?.Bench, f.Terms));
            case "type":
            {
                var v = f.Value.ToLowerInvariant().TrimEnd('s');
                return DocPassages(d => d.DocType.TrimEnd('s') == v || (v == "statute" && d.IsStatute));
            }
            case "case":
            {
                var n = Identifiers.NormCase(f.Value) ?? Identifiers.NormCitation(f.Value);
                return DocPassages(d => d.Judicial?.CaseNumbers.Any(c => (Identifiers.NormCase(c) ?? Identifiers.NormCitation(c)) == n) == true);
            }
            case "citation":
            {
                var n = Identifiers.NormCitation(f.Value);
                return DocPassages(d => d.Judicial is { } j && ((j.NeutralCitation is { } nc && Identifiers.NormCitation(nc) == n)
                                                               || j.ReportedCitations.Any(r => Identifiers.NormCitation(r) == n)));
            }
            case "date":
            case "year":
            {
                string from = f.RangeFrom ?? f.Value, to = f.RangeTo ?? f.Value;
                if (f.Field == "year") { from = from.Length == 4 ? from + "-01-01" : from; to = to.Length == 4 ? to + "-12-31" : to; }
                return DocPassages(d => d.IssueDate is { } dt && string.CompareOrdinal(dt, from) >= 0 && string.CompareOrdinal(dt, to) <= 0);
            }
            case "section":
            {
                var m = System.Text.RegularExpressions.Regex.Match(f.Value, @"^(?<n>\d{1,4}[A-Za-z]{0,2})(?<sub>(\([0-9a-zA-Z]{1,4}\))*)$");
                if (!m.Success) throw new ParseException("section: needs a number such as 69 or 8(3)(a).", 0);
                var baseNo = m.Groups["n"].Value.ToUpperInvariant(); var sub = m.Groups["sub"].Value;
                if (!_ix.Postings.TryGetValue(baseNo.ToLowerInvariant(), out var post)) return Scored.Empty;
                var ps = new List<int>(); var ss = new List<double>();
                var text = new List<int>(); var refs = new List<int>();
                foreach (var x in post)
                {
                    int st = Identifiers.ProvisionStrength(_ix.Passages[x.P].Text, baseNo, sub, _ix.Docs[_ix.DocOf(x.P)].IsStatute);
                    if (st > 0) { ps.Add(x.P); ss.Add(st >= 2 ? 1000.0 * st : 1.0); (st >= 2 ? text : refs).Add(x.P); }
                }
                // the two displays take their places in the order they were first noted (passage order)
                string tDisp = $"provision {baseNo}{sub} (text)", rDisp = $"reference to {baseNo}{sub}";
                if (text.Count > 0 && (refs.Count == 0 || text[0] < refs[0]))
                { Note(ctx, tDisp, text.ToArray(), null, text.Count); Note(ctx, rDisp, refs.ToArray(), null, refs.Count); }
                else
                { Note(ctx, rDisp, refs.ToArray(), null, refs.Count); Note(ctx, tDisp, text.ToArray(), null, text.Count); }
                ctx.Highlight.Add(baseNo.ToLowerInvariant());
                return new Scored(ps.ToArray(), ss.ToArray(), ps.Count);
            }
            case "act":
            {
                var res = DocPassages(d => d.IsStatute && Contains(d.Title, f.Terms), 0.5);
                ctx.Phrases.Add(f.Terms);
                var occ = PhraseOccurrences(f.Terms);
                Note(ctx, "“" + f.Value + "”", occ.P, occ.N, occ.Count);
                var one = new double[occ.Count];
                Array.Fill(one, 1.0);
                return Scored.Union(res, new Scored(occ.P, one, occ.Count));   // res[p] = res.GetValueOrDefault(p) + 1.0
            }
            default: return Scored.Empty;
        }
    }

    void DescribeChips(QNode n, Ctx ctx)
    {
        switch (n)
        {
            case QField f: ctx.Chips.Add(new Chip("field", $"{char.ToUpperInvariant(f.Field[0])}{f.Field[1..]} = {f.Value}", null)); break;
            case QNear nr: ctx.Chips.Add(new Chip("operator", $"NEAR/{nr.Distance}", "within that many words, any order")); DescribeChips(nr.Left, ctx); DescribeChips(nr.Right, ctx); break;
            case QAnd a: foreach (var i in a.Items) DescribeChips(i, ctx); break;
            case QOr o: foreach (var i in o.Items) DescribeChips(i, ctx); break;
            case QNot x: ctx.Chips.Add(new Chip("operator", "NOT " + Describe(x.Item), "excluded")); break;
            case QPhrase p: ctx.Chips.Add(new Chip("phrase", "“" + p.Display + "”", "contiguous words")); break;
        }
    }

    static string Describe(QNode n) => n switch
    {
        QTerm t => t.Term, QPhrase p => "“" + p.Display + "”", QField f => f.Field + ":" + f.Value, _ => "(group)"
    };

    /// C15 WP1: built on first read (only displayed hits are ever read), from the same per-passage match counts.
    /// C15 WP2: a provision-heading match adds its reason after the matched terms.
    /// C16 WP05: a display's count for p is the sum over its segments (binary search), as the dictionary summed it.
    IReadOnlyList<string> Reasons(int p, Ctx ctx) => new LazyReasons(() =>
    {
        var m = new List<KeyValuePair<string, int>>();
        foreach (var (display, segs) in ctx.Matched)
        {
            int n = 0; bool any = false;
            foreach (var g in segs)
            {
                int i = Array.BinarySearch(g.P, 0, g.Count, p);
                if (i >= 0) { any = true; n += g.N is null ? 1 : g.N[i]; }
            }
            if (any) m.Add(new KeyValuePair<string, int>(display, n));
        }
        var r = m.Count > 0
            ? new List<string> { "Matched: " + string.Join(", ", m.OrderByDescending(kv => kv.Value).Take(4).Select(kv => $"{(kv.Key.StartsWith('“') ? kv.Key : "'" + kv.Key + "'")} ({kv.Value})")) }
            : new List<string> { "Matched the query filters" };
        if (ctx.HeadingReasons.TryGetValue(p, out var h)) r.Add(h);
        return r;
    });

    sealed class LazyReasons(Func<List<string>> make) : IReadOnlyList<string>
    {
        readonly Lazy<List<string>> _v = new(make, LazyThreadSafetyMode.ExecutionAndPublication);
        public string this[int i] => _v.Value[i];
        public int Count => _v.Value.Count;
        public IEnumerator<string> GetEnumerator() => _v.Value.GetEnumerator();
        System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();
    }

    // ------------------------------------------------------------------ filters and facets
    static bool Pass(DocumentRecord d, SearchFilters f, string? except)
    {
        if (except != "type" && f.Types is { Count: > 0 } && !f.Types.Contains(d.DocType)) return false;
        if (except != "court" && f.Courts is { Count: > 0 } && !f.Courts.Contains(d.CourtOrIssuer)) return false;
        if (except != "status" && f.Statuses is { Count: > 0 } && !f.Statuses.Contains(d.CorpusStatus)) return false;
        if (except != "year" && (f.YearFrom is not null || f.YearTo is not null))
        {
            if (d.Year is not { } y) return false;
            if (f.YearFrom is { } a && y < a) return false;
            if (f.YearTo is { } b && y > b) return false;
        }
        return true;
    }

    /// Facet counts over the distinct documents of the hits. C16 WP05: the documents are collected with one flag per
    /// document (ascending) instead of Distinct() over every hit; each facet's values are fully ordered (count, then
    /// value; or value), so the order in which documents are visited does not change the result.
    Dictionary<string, IReadOnlyList<FacetValue>> Facets(Entries hits, SearchFilters f)
    {
        var present = new bool[_ix.Docs.Count];
        for (int i = 0; i < hits.Count; i++) present[_ix.DocOf(hits.P[i])] = true;
        var docs = new List<DocumentRecord>();
        for (int d = 0; d < present.Length; d++) if (present[d]) docs.Add(_ix.Docs[d]);
        IReadOnlyList<FacetValue> Count(string name, Func<DocumentRecord, string?> key, bool byCountDesc = true)
        {
            var g = docs.Where(d => Pass(d, f, name)).GroupBy(d => key(d) ?? "Not recorded").Select(x => new FacetValue(x.Key, x.Count()));
            return (byCountDesc ? g.OrderByDescending(x => x.Count).ThenBy(x => x.Value, StringComparer.Ordinal) : g.OrderByDescending(x => x.Value, StringComparer.Ordinal)).ToList();
        }
        return new()
        {
            ["type"] = Count("type", d => d.DocType),
            ["court"] = Count("court", d => d.CourtOrIssuer),
            ["year"] = Count("year", d => d.Year?.ToString(), byCountDesc: false),
            ["status"] = Count("status", d => d.CorpusStatus),
        };
    }

    // ------------------------------------------------------------------ C16 WP05: evaluator data structures

    /// Hits of one query before they are read: parallel arrays of passage, score and explicit-hit index (-1 = a ranked
    /// lexical hit whose Hit is created on read with Reasons(p, ctx); otherwise an index into Explicit).
    sealed class Entries(SearchService svc, Ctx ctx)
    {
        public int[] P = new int[16];
        public double[] S = new double[16];
        public int[] X = new int[16];
        public int Count;
        public readonly List<Hit> Explicit = new();

        void Grow(int need)
        {
            if (need <= P.Length) return;
            int n = Math.Max(need, P.Length * 2);
            Array.Resize(ref P, n); Array.Resize(ref S, n); Array.Resize(ref X, n);
        }

        void Put(int p, double s, int x) { Grow(Count + 1); P[Count] = p; S[Count] = s; X[Count] = x; Count++; }

        public void Add(Hit h) { Explicit.Add(h); Put(h.PassageIndex, h.Score, Explicit.Count - 1); }

        /// The ranked lexical tier: passages by score descending, then passage ascending, skipping those already placed.
        public void AddRanked(Scored scores, HashSet<int> seen)
        {
            var order = scores.Order;   // ties keep index order = passage order
            Grow(Count + order.Length);
            foreach (var k in order)
            {
                int p = scores.P[k];
                if (seen.Contains(p)) continue;
                P[Count] = p; S[Count] = scores.S[k]; X[Count] = -1; Count++;
            }
        }

        public string Tier(int i) => X[i] < 0 ? "lexical" : Explicit[X[i]].Tier;

        /// Keeps, in order, the entries whose passage passes.
        public void Keep(Func<int, bool> pass)
        {
            int w = 0;
            for (int i = 0; i < Count; i++)
                if (pass(P[i])) { P[w] = P[i]; S[w] = S[i]; X[w] = X[i]; w++; }
            Count = w;
        }

        /// New order (indexes into the current entries); entries from position `rescoredFrom` on take `scores`.
        public void Reorder(int[] order, int rescoredFrom, double[] scores)
        {
            var p = new int[Count]; var s = new double[Count]; var x = new int[Count];
            for (int i = 0; i < order.Length; i++)
            {
                int k = order[i];
                p[i] = P[k]; x[i] = X[k];
                if (i < rescoredFrom) s[i] = S[k];
                else
                {
                    s[i] = scores[i - rescoredFrom];
                    if (X[k] >= 0) { Explicit.Add(Explicit[X[k]] with { Score = s[i] }); x[i] = Explicit.Count - 1; }   // as `h with { Score }`
                }
            }
            P = p; S = s; X = x;
        }

        public HitList ToHitList() => new(svc, ctx, P, S, X, Count, Explicit);
    }

    /// The returned hits. A ranked lexical hit is created on first read, exactly as it was created eagerly before
    /// (new Hit(p, "lexical", score, Reasons(p, ctx))), and then kept, so each index always returns the same object.
    sealed class HitList(SearchService svc, Ctx ctx, int[] p, double[] s, int[] x, int count, List<Hit> explicitHits) : IReadOnlyList<Hit>
    {
        readonly Dictionary<int, Hit> _made = new();
        public int Count => count;
        public int PassageAt(int i) => (uint)i < (uint)count ? p[i] : throw new ArgumentOutOfRangeException(nameof(i));
        public Hit this[int i]
        {
            get
            {
                if ((uint)i >= (uint)count) throw new ArgumentOutOfRangeException(nameof(i));
                if (x[i] >= 0) return explicitHits[x[i]];
                lock (_made)
                {
                    if (!_made.TryGetValue(i, out var h)) _made[i] = h = new Hit(p[i], "lexical", s[i], svc.Reasons(p[i], ctx));
                    return h;
                }
            }
        }
        public IEnumerator<Hit> GetEnumerator() { for (int i = 0; i < count; i++) yield return this[i]; }
        System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();
    }
}

/// C16 WP05: matches of a query node as parallel arrays in ascending passage order (was Dictionary<int, double>).
/// Every operation reproduces the dictionary arithmetic exactly, in the same operand order.
internal sealed class Scored(int[] p, double[] s, int count)
{
    public static readonly Scored Empty = new(Array.Empty<int>(), Array.Empty<double>(), 0);
    public readonly int[] P = p;
    public readonly double[] S = s;
    public readonly int Count = count;

    public bool Contains(int passage) => Array.BinarySearch(P, 0, Count, passage) >= 0;
    /// The passage's score, or 0 when it has none (GetValueOrDefault).
    public double ScoreOf(int passage) => Array.BinarySearch(P, 0, Count, passage) is var i && i >= 0 ? S[i] : 0;

    /// Enumerable.Max over the scores (NaN skipped unless every score is NaN).
    public double Max()
    {
        int i = 0;
        double v = S[i];
        while (double.IsNaN(v)) { if (++i >= Count) return v; v = S[i]; }
        for (i++; i < Count; i++) if (S[i] > v) v = S[i];
        return v;
    }

    /// Indexes by score descending, then passage ascending (the former OrderByDescending(Value).ThenBy(Key)); sorted
    /// once and shared by the hybrid, rerank and ranked-tier steps of one query.
    public int[] Order => _order ??= Ranking.Descending(S, Count);
    int[]? _order;

    /// Passages in Order.
    public int[] Ranked() { var o = Order; var r = new int[o.Length]; for (int i = 0; i < o.Length; i++) r[i] = P[o[i]]; return r; }

    public static Scored All(int n)
    {
        var p = new int[n];
        for (int i = 0; i < n; i++) p[i] = i;
        return new Scored(p, new double[n], n);
    }

    /// a ∩ b with score a + b.
    public static Scored Intersect(Scored a, Scored b)
    {
        var p = new List<int>(); var s = new List<double>();
        for (int i = 0, j = 0; i < a.Count && j < b.Count;)
        {
            int c = a.P[i].CompareTo(b.P[j]);
            if (c < 0) i++;
            else if (c > 0) j++;
            else { p.Add(a.P[i]); s.Add(a.S[i] + b.S[j]); i++; j++; }
        }
        return new Scored(p.ToArray(), s.ToArray(), p.Count);
    }

    /// a minus the passages of b, scores of a.
    public static Scored Except(Scored a, Scored b)
    {
        var p = new List<int>(); var s = new List<double>();
        for (int i = 0, j = 0; i < a.Count; i++)
        {
            while (j < b.Count && b.P[j] < a.P[i]) j++;
            if (j < b.Count && b.P[j] == a.P[i]) continue;
            p.Add(a.P[i]); s.Add(a.S[i]);
        }
        return new Scored(p.ToArray(), s.ToArray(), p.Count);
    }

    /// a ∪ b with score a.GetValueOrDefault(p) + b (b-only passages: 0.0 + b; a-only passages: a).
    public static Scored Union(Scored a, Scored b)
    {
        var p = new List<int>(); var s = new List<double>();
        int i = 0, j = 0;
        while (i < a.Count || j < b.Count)
        {
            if (j >= b.Count || (i < a.Count && a.P[i] < b.P[j])) { p.Add(a.P[i]); s.Add(a.S[i]); i++; }
            else if (i >= a.Count || b.P[j] < a.P[i]) { p.Add(b.P[j]); s.Add(0.0 + b.S[j]); j++; }
            else { p.Add(a.P[i]); s.Add(a.S[i] + b.S[j]); i++; j++; }
        }
        return new Scored(p.ToArray(), s.ToArray(), p.Count);
    }

    /// A copy in which the given passages have the given scores (replaced, or added in passage order).
    public Scored With(SortedDictionary<int, double> set)
    {
        var p = new List<int>(Count + set.Count); var s = new List<double>(Count + set.Count);
        using var e = set.GetEnumerator();
        bool more = e.MoveNext();
        for (int i = 0; i < Count; i++)
        {
            while (more && e.Current.Key < P[i]) { p.Add(e.Current.Key); s.Add(e.Current.Value); more = e.MoveNext(); }
            if (more && e.Current.Key == P[i]) { p.Add(P[i]); s.Add(e.Current.Value); more = e.MoveNext(); }
            else { p.Add(P[i]); s.Add(S[i]); }
        }
        while (more) { p.Add(e.Current.Key); s.Add(e.Current.Value); more = e.MoveNext(); }
        return new Scored(p.ToArray(), s.ToArray(), p.Count);
    }
}

internal static class Ranking
{
    /// Indexes 0..n-1 ordered by key descending, ties by index ascending: the order of LINQ's stable
    /// OrderByDescending(key) (Comparer<double>.Default) over items in index order, without its per-item overhead.
    public static int[] Descending(double[] key, int n)
    {
        var neg = new double[n];
        var idx = new int[n];
        for (int i = 0; i < n; i++)
        {
            if (double.IsNaN(key[i])) return Enumerable.Range(0, n).OrderByDescending(k => key[k]).ToArray();   // never expected; exact fallback
            neg[i] = -key[i]; idx[i] = i;
        }
        Array.Sort(neg, idx);   // ascending -key = descending key; equal keys (0.0 and -0.0 included) are adjacent
        for (int a = 0, b = 1; b <= n; b++)
            if (b == n || neg[b] != neg[a]) { if (b - a > 1) Array.Sort(idx, a, b - a); a = b; }
        return idx;
    }
}

/// C16 WP05: k-way merge of passage-ordered lists. Yields every (passage, list, index) in passage order and, for one
/// passage, in list order, so per-passage sums can be formed in the same operand order as the former dictionary
/// accumulation (list 0 first). Holds O(k) state: no per-thread or per-corpus arrays.
internal sealed class KWay
{
    readonly (int[] P, int Count)[] _lists;
    readonly int[] _pos;
    readonly int[] _heap;   // list indexes, min-heap by (current passage, list index)
    int _n;

    public KWay((int[] P, int Count)[] lists)
    {
        _lists = lists;
        _pos = new int[lists.Length];
        _heap = new int[lists.Length];
        for (int i = 0; i < lists.Length; i++) if (lists[i].Count > 0) { _heap[_n] = i; Up(_n++); }
    }

    bool Less(int a, int b)
    {
        int pa = _lists[a].P[_pos[a]], pb = _lists[b].P[_pos[b]];
        return pa < pb || (pa == pb && a < b);
    }

    void Up(int i)
    {
        while (i > 0) { int parent = (i - 1) >> 1; if (!Less(_heap[i], _heap[parent])) break; (_heap[i], _heap[parent]) = (_heap[parent], _heap[i]); i = parent; }
    }

    void Down(int i)
    {
        while (true)
        {
            int l = 2 * i + 1, r = l + 1, m = i;
            if (l < _n && Less(_heap[l], _heap[m])) m = l;
            if (r < _n && Less(_heap[r], _heap[m])) m = r;
            if (m == i) return;
            (_heap[i], _heap[m]) = (_heap[m], _heap[i]); i = m;
        }
    }

    public bool Next(out int passage, out int list, out int index)
    {
        if (_n == 0) { passage = list = index = -1; return false; }
        list = _heap[0]; index = _pos[list]; passage = _lists[list].P[index];
        if (++_pos[list] < _lists[list].Count) Down(0);
        else { _heap[0] = _heap[--_n]; if (_n > 0) Down(0); }
        return true;
    }
}

/// Service: the one service whose Act the passage printing the word names (its title can mislead); null when none or several.
public sealed record NamedIn(string DocId, string Title, string DocType, string? IssueDate, string? Service);
/// Count: how many held documents print the word; Docs: the first five. Searched: the first Acts, Rules and Regulations
/// searched (of SearchedCount), none of which prints it.
public sealed record NamedElsewhere(string Word, int Count, IReadOnlyList<NamedIn> Docs, IReadOnlyList<string> Searched, int SearchedCount);
