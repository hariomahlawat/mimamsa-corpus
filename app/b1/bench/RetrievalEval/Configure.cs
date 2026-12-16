// Search configuration under test, selected by --flags.
//   (none)  S1 baseline: Mimamsa.Web's C16 defaults (memory engine; provision-heading boost on; semantic, reranker and
//           service preference off; case-name matches in date order; no provision index).
//   s2      + exact case-name order (SearchService.CaseNameExactOrder).
//   s3      + provision index (SearchService.Provisions), notes field off.
//   notes   + the printed NOTES field searchable in the provision index (pending roadmap M3; measured only).
//   r1lane  the research agent's statute lane in its R1 shape (before/after comparison of AgentCandidates).
//   nosvc   the research agent without its service preference (R1.1 PE-13 before/after comparison).
//   aglos   the research agent's statute lane expanded by the V3 S7 glossary (R1.1 item 1.2).
//   avocab  the same expansion from a candidate table at MIMAMSA_BENCH_VOCAB (not reviewed; measurement only).
//   miml[N] MIML configuration 3: N (default 2) provisions cited by the best-matching Manual paragraphs lead the lane.
using System.Text.Json.Nodes;
using Mimamsa.Core.Search;

static class Configure
{
    static (int n, int k) MimlFlag(IEnumerable<string> flags)
    {
        var f = flags.FirstOrDefault(x => System.Text.RegularExpressions.Regex.IsMatch(x, @"^miml\d*(at\d+)?$"));
        if (f is null) return (2, 0);
        var m = System.Text.RegularExpressions.Regex.Match(f, @"^miml(\d*)(?:at(\d+))?$");
        return (m.Groups[1].Length > 0 ? int.Parse(m.Groups[1].Value) : 2, m.Groups[2].Success ? int.Parse(m.Groups[2].Value) : 0);
    }

    public static SearchService Service(SearchIndex ix, ISet<string> flags, Mimamsa.Core.Generation.GenerationStore? gen = null) =>
        new(ix, _ => false)
        {
            Headings = ProvisionHeadings.Build(ix),
            CaseNameExactOrder = flags.Contains("s2"),
            Provisions = flags.Contains("s3") ? ProvisionIndex.Build(ix, includeNotes: flags.Contains("notes")) : null,
            // r1lane: the R1 statute-lane shape (max(2, k/3) passages, two per provision), for before/after comparison
            AgentLaneDivisor = Lane(flags, 0) ?? 3,
            AgentLaneMin = Lane(flags, 1) ?? 2,
            AgentLanePassagesPerProvision = Lane(flags, 2) ?? (flags.Contains("r1lane") ? 2 : 1),
            AgentServicePreference = !flags.Contains("nosvc"),
            AgentCodeSuccessors = !flags.Contains("nosucc"), AgentOmittedSubject = !flags.Contains("noomit"),
            AgentContentsLast = !flags.Contains("nocontentslast"),
            AgentGlossary = flags.Contains("aglos") ? LegalGlossary.LoadBuiltIn()
                : flags.Contains("avocab") ? LegalGlossary.Parse(File.ReadAllText(Environment.GetEnvironmentVariable("MIMAMSA_BENCH_VOCAB")!)) : null,
            // miml / mimlN: MIML configuration 3 with N guided provisions (paragraph index from MIMAMSA_BENCH_MIML_INDEX)
            // mimlsrc-index = committed locator-level paragraph index; mimlsrc-units[-notes|-part1] = private derived units
            AgentMiml = !flags.Any(f => f.StartsWith("miml", StringComparison.Ordinal) && !f.StartsWith("mimlsrc", StringComparison.Ordinal)) ? null
                : flags.Contains("mimlsrc-index")
                    ? MimlNavigation.FromParagraphIndexCsv(File.ReadAllText(Environment.GetEnvironmentVariable("MIMAMSA_BENCH_MIML_INDEX")
                        ?? throw new InvalidOperationException("MIMAMSA_BENCH_MIML_INDEX must point to mml1_para_index.csv")))
                    : MimlNavigation.FromPrivateUnits(Environment.GetEnvironmentVariable("MIMAMSA_BENCH_MIML_UNITS")
                        ?? throw new InvalidOperationException("MIMAMSA_BENCH_MIML_UNITS must point to the private units folder"),
                        includeNotes: !flags.Contains("mimlsrc-part1"), includePart1: !flags.Contains("mimlsrc-notes")),
            // miml<N>[at<K>]: N guided provisions, placed after the first K ranked hits
            AgentMimlProvisions = MimlFlag(flags).n, AgentMimlAfter = MimlFlag(flags).k,
            // mimlrrf<W>: fusion with Manual weight W/10 (mimlrrf10 = equal weight)
            AgentMimlAdditive = flags.Contains("mimladd"),
            AgentLaneFirst = flags.Contains("statutefirst"),
            AgentTrace = new Dictionary<int, string>(),
            // graph4: configuration 4, judgments citing the lane's leading Army provisions lead plain ranking
            AgentGraphCiting = flags.Contains("graph4") && gen is not null ? GraphGuidance.CitingJudgments(Mimamsa.Core.Graph.GraphBuilder.Build(gen)) : null,
            AgentMimlWeight = flags.FirstOrDefault(f => f.StartsWith("mimlrrf", StringComparison.Ordinal)) is { } rf ? int.Parse(rf[7..]) / 10.0 : 0,
        };

    // "laneD-M-P": explicit lane shape (divisor, minimum, passages per provision) for a parameter scan
    static int? Lane(ISet<string> flags, int i) =>
        flags.FirstOrDefault(f => f.StartsWith("lane", StringComparison.Ordinal)) is { } f ? int.Parse(f[4..].Split('-')[i]) : null;

    public static JsonObject Describe(SearchService s) => new()
    {
        ["provision_headings"] = s.Headings is not null, ["semantic"] = s.Semantic is not null, ["reranker"] = s.Reranker is not null,
        ["service_preference"] = null, ["agent_service_preference"] = s.AgentServicePreference, ["agent_glossary"] = s.AgentGlossary?.Version, ["agent_miml_paragraphs"] = s.AgentMiml?.Paragraphs.Count, ["agent_miml_provisions"] = s.AgentMimlProvisions, ["agent_miml_after"] = s.AgentMimlAfter, ["agent_miml_weight"] = s.AgentMimlWeight, ["agent_miml_additive"] = s.AgentMimlAdditive, ["agent_lane_first"] = s.AgentLaneFirst, ["agent_contents_last"] = s.AgentContentsLast, ["agent_code_successors"] = s.AgentCodeSuccessors, ["agent_omitted_subject"] = s.AgentOmittedSubject, ["agent_graph_provisions_with_citing_judgments"] = s.AgentGraphCiting?.Count, ["case_name_exact_order"] = s.CaseNameExactOrder,
        ["provision_index"] = s.Provisions is not null, ["provision_index_notes"] = s.Provisions?.IncludeNotes,
    };

    public static bool HasProvisions(SearchService s) => s.Provisions is not null;
    public static int? ProvisionUnitCount(SearchService s) => s.Provisions?.Count;

    public static (List<string> All, List<string> ArmyOnly)? ProvisionKeys(SearchService s, SearchResult r, string act, string rules)
    {
        if (s.Provisions is null) return null;
        string? K(ProvisionHit h) => h.Unit.DocId == act ? "s." + h.Unit.Number : h.Unit.DocId == rules ? "r." + h.Unit.Number : null;
        var all = (r.Provisions ?? Array.Empty<ProvisionHit>()).ToList();
        return (all.Select(h => K(h) ?? "other:" + h.Unit.Id).ToList(), all.Select(K).Where(x => x is not null).Select(x => x!).ToList());
    }
}
