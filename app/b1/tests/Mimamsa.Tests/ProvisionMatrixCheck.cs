// V3A reference resolution: comparison of one provision-reference matrix row with the resolver's outcome. Shared by
// the xUnit theory (ProvisionReferenceMatrixTests) and the corpus run (bench RetrievalEval --reference-matrix).
// A row's "expect" lists one entry per outcome, in query order; every field given must match exactly:
//   state, reason, instrument_state, number, sub, proviso, units (exact list of unit ids), candidates (exact set),
//   candidates_include (subset). "must_not_contain": unit ids that must appear in no outcome's units or candidates.
using System.Text.Json.Nodes;
using Mimamsa.Core.Search;

public static class MatrixCheck
{
    public static List<string> Compare(JsonObject row, ProvisionLookup got)
    {
        var f = new List<string>();
        var exp = row["expect"]!.AsArray();
        var obs = got.References;
        if (exp.Count != obs.Count) f.Add($"expected {exp.Count} outcome(s), got {obs.Count}: [{string.Join("; ", obs.Select(o => $"{o.Label} {o.State}/{o.Reason}"))}]");
        for (int i = 0; i < Math.Min(exp.Count, obs.Count); i++)
        {
            var e = exp[i]!.AsObject(); var o = obs[i];
            void Eq(string field, string? actual)
            {
                if (!e.ContainsKey(field)) return;
                var want = e[field]?.GetValue<string>();
                if (want != actual) f.Add($"#{i} {field}: expected {want ?? "null"}, got {actual ?? "null"}");
            }
            Eq("state", o.State); Eq("reason", o.Reason); Eq("instrument_state", o.InstrumentState); Eq("number", o.Number);
            Eq("sub", o.Sub); Eq("proviso", o.Proviso);
            if (e["units"] is JsonArray us)
            {
                var want = us.Select(x => x!.GetValue<string>()).ToList(); var have = o.Units.Select(u => u.Id).ToList();
                if (!want.SequenceEqual(have)) f.Add($"#{i} units: expected [{string.Join(", ", want)}], got [{string.Join(", ", have)}]");
            }
            if (e["candidates"] is JsonArray cs)
            {
                var want = cs.Select(x => x!.GetValue<string>()).ToHashSet(); var have = o.Candidates.Select(u => u.Id).ToHashSet();
                if (!want.SetEquals(have)) f.Add($"#{i} candidates: expected {{{string.Join(", ", want.Order())}}}, got {{{string.Join(", ", have.Order())}}}");
            }
            if (e["candidates_include"] is JsonArray ci)
                foreach (var c in ci.Select(x => x!.GetValue<string>()))
                    if (!o.Candidates.Any(u => u.Id == c)) f.Add($"#{i} candidates: missing {c}");
        }
        if (row["must_not_contain"] is JsonArray bad)
            foreach (var b in bad.Select(x => x!.GetValue<string>()))
                if (obs.Any(o => o.Units.Concat(o.Candidates).Any(u => u.Id == b)) || got.Hits.Any(h => h.Unit.Id == b))
                    f.Add($"{b} must not be resolved or offered");
        return f;
    }
}
