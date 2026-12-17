// R1.1 MIML experiment, configuration 4: the legal knowledge graph alongside the Manual. From the generation's derived
// graph (GraphBuilder; candidate and extracted edges only, nothing legally reviewed) this keeps, for each Army Act
// section and Army Rule, the judgments whose text cites it (CITES_PROVISION / QUOTES_PROVISION). The research agent
// uses it only to order: judgments citing the provisions its statute lane leads with come first among the plain-ranking
// passages already retrieved. Nothing is added, and a citation edge says nothing about how the judgment treated the law.
using Mimamsa.Core.Graph;

namespace Mimamsa.Core.Search;

public static class GraphGuidance
{
    /// "s.39" / "r.22" (Army Act 1950 / Army Rules 1954) -> doc ids of judgments citing or quoting that provision.
    public static Dictionary<string, HashSet<string>> CitingJudgments(LegalGraph g)
    {
        var node = g.Nodes.ToDictionary(n => n.Id, StringComparer.Ordinal);
        var outp = new Dictionary<string, HashSet<string>>(StringComparer.OrdinalIgnoreCase);
        foreach (var e in g.Edges)
        {
            if (e.Type is not (EdgeType.CitesProvision or EdgeType.QuotesProvision)) continue;
            if (!node.TryGetValue(e.From, out var from) || from.Kind != NodeKind.Judgment || from.DocId is null) continue;
            if (!node.TryGetValue(e.To, out var to) || to.Kind != NodeKind.Provision) continue;
            var prefix = to.DocId switch { "act-army-1950" => "s.", "rules-army-rules-1954" => "r.", _ => null };
            if (prefix is null) continue;
            var label = to.Label.Split(' ', 2)[0];                      // "s.39" / "r.22" (builder label: "<prefix>.<number> <heading>")
            var num = label.Contains('.') ? label[(label.IndexOf('.') + 1)..] : label;
            if (num.Length == 0) continue;
            var key = prefix + num;
            if (!outp.TryGetValue(key, out var set)) outp[key] = set = new HashSet<string>(StringComparer.Ordinal);
            set.Add(from.DocId);
        }
        return outp;
    }
}
