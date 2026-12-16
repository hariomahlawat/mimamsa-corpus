// Search configuration under test, selected by --flags.
//   (none)  S1 baseline: Mimamsa.Web's C16 defaults (memory engine; provision-heading boost on; semantic, reranker and
//           service preference off; case-name matches in date order; no provision index).
//   s2      + exact case-name order (SearchService.CaseNameExactOrder).
//   s3      + provision index (SearchService.Provisions), notes field off.
//   notes   + the printed NOTES field searchable in the provision index (pending roadmap M3; measured only).
//   r1lane  the research agent's statute lane in its R1 shape (before/after comparison of AgentCandidates).
//   nosvc   the research agent without its service preference (R1.1 PE-13 before/after comparison).
using System.Text.Json.Nodes;
using Mimamsa.Core.Search;

static class Configure
{
    public static SearchService Service(SearchIndex ix, ISet<string> flags) =>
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
        };

    // "laneD-M-P": explicit lane shape (divisor, minimum, passages per provision) for a parameter scan
    static int? Lane(ISet<string> flags, int i) =>
        flags.FirstOrDefault(f => f.StartsWith("lane", StringComparison.Ordinal)) is { } f ? int.Parse(f[4..].Split('-')[i]) : null;

    public static JsonObject Describe(SearchService s) => new()
    {
        ["provision_headings"] = s.Headings is not null, ["semantic"] = s.Semantic is not null, ["reranker"] = s.Reranker is not null,
        ["service_preference"] = null, ["agent_service_preference"] = s.AgentServicePreference, ["case_name_exact_order"] = s.CaseNameExactOrder,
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
