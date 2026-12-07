// V3 S7 / Q14 / H1 / S6 measurement on the provision list (ProvisionIndex), both development question sets.
//   RetrievalEval --provision-experiment --site <site> --set1 dev_questions.json --set2 dev_questions_set2.json --out runs.json
//                 [--model-dir <bge-m3 dir> --onnx onnx/model_int8.onnx --pooling cls --emb-cache <dir>] [--local-terms terms.json]
// Writes, per question, the ranked provision keys ("s.N" Army Act, "r.N" Army Rules; Army instruments only, as in the
// research index) of every method, and the all-instrument lists for the lexical methods. Scoring and intervals are done
// by score_provisions.py. No document text is written. Constants are the application defaults; nothing is tuned.
using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

static class ProvisionExperiment
{
    const string ArmyAct = "act-army-1950", ArmyRules = "rules-army-rules-1954";
    const int Keep = 50;

    public static int Run(string[] args)
    {
        string? Arg(string n) { var i = Array.IndexOf(args, n); return i >= 0 && i + 1 < args.Length ? args[i + 1] : null; }
        var site = Arg("--site") ?? throw new ArgumentException("--site");
        var outPath = Arg("--out") ?? throw new ArgumentException("--out");
        var sw = Stopwatch.StartNew();
        var gen = GenerationStore.Load(site, null, TextStoreOptions.Memory, Console.Error.WriteLine);
        var ix = SearchIndex.Build(gen);
        var lex = ProvisionIndex.Build(ix, includeNotes: false);
        var lexn = ProvisionIndex.Build(ix, includeNotes: true);
        Console.Error.WriteLine($"index ready in {sw.ElapsedMilliseconds} ms; {lex.Count} units; {lex.References.Count} printed references ({lexn.References.Count} with notes); unresolved {lex.UnresolvedReferences}");
        var gloss = LegalGlossary.LoadBuiltIn();
        Dictionary<string, List<string>>? local = null;
        string? localSha = null, localModel = null;
        if (Arg("--local-terms") is { } lt)
        {
            var o = JsonNode.Parse(File.ReadAllText(lt))!;
            localSha = o["source_sha256"]?.GetValue<string>(); localModel = o["gguf"]?.GetValue<string>();
            local = o["terms"]!.AsObject().ToDictionary(kv => kv.Key, kv => kv.Value!.AsArray().Select(x => x!.GetValue<string>()).ToList());
        }
        Mimamsa.Hybrid.ProvisionDenseIndex? sem = null;
        if (Arg("--model-dir") is { } md)
        {
            var pool = Arg("--pooling") ?? "cls";
            var emb = new Mimamsa.Hybrid.E5Embedder(md, threads: int.Parse(Arg("--threads") ?? "4"), onnxFile: Arg("--onnx") ?? "onnx/model.onnx", pooling: pool)
            { QueryPrefix = Arg("--query-prefix") ?? "", PassagePrefix = Arg("--passage-prefix") ?? "" };
            sem = Mimamsa.Hybrid.ProvisionDenseIndex.Build(lex, emb, Arg("--emb-cache"), Arg("--model-label") ?? Path.GetFileName(md.TrimEnd('/', '\\')), log: Console.Error.WriteLine);
        }
        bool Hidden(string _) => false;
        string? Key(ProvisionUnit u) => u.DocId == ArmyAct ? "s." + u.Number : u.DocId == ArmyRules ? "r." + u.Number : null;
        List<string> Army(IEnumerable<ProvisionUnit> us) => us.Select(Key).Where(k => k is not null).Select(k => k!).Distinct().Take(Keep).ToList();
        List<string> All(IEnumerable<ProvisionUnit> us) => us.Select(u => Key(u) ?? "other:" + u.Id).Take(Keep).ToList();
        // Q14 completion, appended: first 10 as retrieved, then related provisions of the top 5, then the rest.
        List<string> Append(ProvisionIndex pi, List<ProvisionHit> hits)
        {
            var army = hits.Where(h => Key(h.Unit) is not null).ToList();
            var head = army.Take(10).Select(h => h.Unit).ToList();
            var rel = pi.Related(army, Hidden).Select(r => r.Unit).Where(u => Key(u) is not null).ToList();
            return Army(head.Concat(rel).Concat(army.Skip(10).Select(h => h.Unit)));
        }

        var sets = new JsonObject();
        var lat = new List<double>();
        foreach (var (name, path) in new[] { ("SET1", Arg("--set1")), ("SET2", Arg("--set2")) })
        {
            if (path is null) continue;
            var qs = JsonNode.Parse(File.ReadAllText(path))!["questions"]!.AsArray();
            var arr = new JsonArray();
            foreach (var qn in qs)
            {
                var id = qn!["id"]!.GetValue<string>();
                var text = qn["question"]!.GetValue<string>();
                var primary = (qn["primary"] ?? qn["gold_author"])!.AsArray().Select(x => x!.GetValue<string>()).Distinct().ToList();
                var conseq = qn["consequential"] is JsonArray ca ? ca.Select(c => c!["provision"]!.GetValue<string>()).Where(c => !primary.Contains(c)).Distinct().ToList() : new();
                var g = gloss.Match(text);
                var gTerms = g.Terms.ToList();
                var lTerms = local?.GetValueOrDefault(id) ?? new();
                var runs = new JsonObject();
                List<ProvisionHit> S(ProvisionIndex pi, IReadOnlyList<string> exp, bool hyb) =>
                    pi.Search(text, ix.Resolver, Hidden, 400, new ProvisionQuery(exp.Count > 0 ? exp : null, hyb ? sem : null));
                void Put(string m, List<string> l) => runs[m] = new JsonArray(l.Select(x => (JsonNode)x!).ToArray());
                var t0 = Stopwatch.GetTimestamp();
                var lexRaw = S(lex, Array.Empty<string>(), false);
                lat.Add(Stopwatch.GetElapsedTime(t0).TotalMilliseconds);
                var lexGl = S(lex, gTerms, false);
                Put("LEX[RAW]", Army(lexRaw.Select(h => h.Unit)));
                Put("LEX[GLOSS]", Army(lexGl.Select(h => h.Unit)));
                Put("ALL:LEX[RAW]", All(lexRaw.Select(h => h.Unit)));
                Put("ALL:LEX[GLOSS]", All(lexGl.Select(h => h.Unit)));
                var lexnRaw = S(lexn, Array.Empty<string>(), false);
                var lexnGl = S(lexn, gTerms, false);
                Put("LEXN[RAW]", Army(lexnRaw.Select(h => h.Unit)));
                Put("LEXN[GLOSS]", Army(lexnGl.Select(h => h.Unit)));
                Put("APPEND:XREF(LEX[RAW])", Append(lex, lexRaw));
                Put("APPEND:XREF(LEX[GLOSS])", Append(lex, lexGl));
                Put("APPEND:XREF+NOTES(LEXN[GLOSS])", Append(lexn, lexnGl));
                if (local is not null)
                {
                    var gl = gTerms.Concat(lTerms).ToList();
                    Put("LEX[GLOSS_LOCAL]", Army(S(lex, gl, false).Select(h => h.Unit)));
                    Put("LEXN[GLOSS_LOCAL]", Army(S(lexn, gl, false).Select(h => h.Unit)));
                    if (sem is not null) Put("HYB(LEXN[GLOSS_LOCAL])", Army(S(lexn, gl, true).Select(h => h.Unit)));
                }
                if (sem is not null)
                {
                    Put("SEM[RAW]", Army(sem.TopK(text, 400).Select(x => lex.Units[x.Unit])));
                    Put("SEM[GLOSS]", Army(sem.TopK(text + " " + string.Join(" ; ", gTerms), 400).Select(x => lex.Units[x.Unit])));
                    var hr = S(lex, Array.Empty<string>(), true);
                    var hg = S(lex, gTerms, true);
                    Put("HYB(LEX[RAW])", Army(hr.Select(h => h.Unit)));
                    Put("HYB(LEX[GLOSS])", Army(hg.Select(h => h.Unit)));
                    Put("HYB(LEXN[RAW])", Army(S(lexn, Array.Empty<string>(), true).Select(h => h.Unit)));
                    var hng = S(lexn, gTerms, true);
                    Put("HYB(LEXN[GLOSS])", Army(hng.Select(h => h.Unit)));
                    Put("APPEND:XREF(HYB(LEX[GLOSS]))", Append(lex, hg));
                }
                arr.Add(new JsonObject
                {
                    ["id"] = id, ["primary"] = new JsonArray(primary.Select(x => (JsonNode)x!).ToArray()),
                    ["consequential"] = new JsonArray(conseq.Select(x => (JsonNode)x!).ToArray()),
                    ["glossary_entries"] = new JsonArray(g.Matches.Select(m => (JsonNode)m.Id!).ToArray()),
                    ["local_terms_count"] = lTerms.Count, ["runs"] = runs,
                });
            }
            sets[name] = arr;
        }
        var keys = lex.Units.Select(Key).Where(k => k is not null).ToHashSet();
        var o2 = new JsonObject
        {
            ["code_commit"] = Arg("--commit"), ["site_release"] = gen.Release.ReleaseId, ["units"] = lex.Count, ["army_units"] = keys.Count,
            ["printed_references"] = lex.References.Count, ["printed_references_with_notes"] = lexn.References.Count, ["unresolved_references"] = lex.UnresolvedReferences,
            ["army_reference_edges"] = lex.References.Count(r => Key(lex.Units[r.From]) is not null && Key(lex.Units[r.To]) is not null),
            ["army_reference_edges_from_notes"] = lex.References.Count(r => r.Relation == "notes_refer_to" && Key(lex.Units[r.From]) is not null && Key(lex.Units[r.To]) is not null),
            // keys and the printed reference only (e.g. "section 102"); no provision text
            ["army_reference_edge_list"] = new JsonArray(lex.References.Where(r => Key(lex.Units[r.From]) is not null && Key(lex.Units[r.To]) is not null)
                .Select(r => (JsonNode)$"{Key(lex.Units[r.From])} -> {Key(lex.Units[r.To])} [{r.Relation}] {r.Printed}"!).ToArray()),
            ["glossary"] = new JsonObject { ["id"] = gloss.GlossaryId, ["version"] = gloss.Version, ["source_sha256"] = gloss.SourceSha256, ["entries"] = gloss.Entries.Count },
            ["local_terms"] = local is null ? null : new JsonObject { ["model_file"] = localModel, ["source_sha256"] = localSha },
            ["embedding"] = sem is null ? null : new JsonObject { ["description"] = sem.Description, ["chunks"] = sem.Chunks, ["embedded_now"] = sem.Embedded, ["build_seconds"] = Math.Round(sem.BuildTime.TotalSeconds, 1) },
            ["lexical_latency_ms_p50"] = lat.Count == 0 ? null : Math.Round(lat.OrderBy(x => x).ElementAt(lat.Count / 2), 1),
            ["gold_keys_not_in_index"] = new JsonArray(sets.SelectMany(s => s.Value!.AsArray()).SelectMany(q => q!["primary"]!.AsArray().Concat(q["consequential"]!.AsArray()))
                .Select(x => x!.GetValue<string>()).Distinct().Where(k => !keys.Contains(k)).OrderBy(k => k).Select(k => (JsonNode)k!).ToArray()),
            ["sets"] = sets,
        };
        File.WriteAllText(outPath, o2.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        Console.Error.WriteLine($"done in {sw.Elapsed.TotalSeconds:0} s -> {outPath}");
        return 0;
    }
}
