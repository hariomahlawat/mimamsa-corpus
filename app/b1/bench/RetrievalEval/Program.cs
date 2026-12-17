// V3 S1 retrieval measurement. Usage:
//   RetrievalEval --site <site> --judgment-queries <dev_queries.json> --provision-questions <dev_questions.json>
//                 --out <result.json> [--label baseline] [--commit <sha>] [--repeat 3]
// Measures the application's SearchService in-process, configured as Mimamsa.Web's defaults (memory engine,
// provision-heading boost on, no semantic layer, no reranker, no service preference). Withdrawal/eligibility fences are
// not applied (a fresh dev site has none). Development query files only; small-set counts, not accuracy rates.
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

string? Arg(string n) { var i = Array.IndexOf(args, n); return i >= 0 && i + 1 < args.Length ? args[i + 1] : null; }
if (args.Contains("--provision-inventory")) { Environment.ExitCode = ReferenceMatrix.Inventory(args); return; }   // V3A, see ReferenceMatrix.cs
if (args.Contains("--reference-matrix")) { Environment.ExitCode = ReferenceMatrix.Run(args); return; }
if (args.Contains("--provision-experiment")) { Environment.ExitCode = ProvisionExperiment.Run(args); return; }   // V3 S7/Q14/H1/S6, see ProvisionExperiment.cs
if (Arg("--segment-text") is { } segFile)
{
    // development aid: segment a derived text file ([[page N]] markers) and print numbers and headings (no body text)
    var dr = new DocumentRecord { DocId = "probe", DocType = Arg("--doc-type") ?? "act", CopySha = "", Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
    var parts = System.Text.RegularExpressions.Regex.Split(File.ReadAllText(segFile), @"\[\[page (\d+)\]\]\r?\n");
    for (int i = 1; i + 1 < parts.Length; i += 2) dr.Pages[int.Parse(parts[i])] = new PageText(int.Parse(parts[i]), parts[i + 1], "probe", false, null);
    var sdp = ProvisionSegmenter.Segment(dr);
    foreach (var p in sdp.Provisions) Console.WriteLine($"{p.Number}	{(p.Omitted ? "OMITTED" : "")}	p{p.StartPage}	{p.End - p.Start}	{p.End - p.NotesStart}	{p.Heading}");
    return;
}
var site = Arg("--site") ?? throw new ArgumentException("--site is required");
var jqPath = Arg("--judgment-queries") ?? throw new ArgumentException("--judgment-queries is required");
var pqPath = Arg("--provision-questions") ?? throw new ArgumentException("--provision-questions is required");
var outPath = Arg("--out") ?? throw new ArgumentException("--out is required");
var label = Arg("--label") ?? "baseline";
int repeat = int.Parse(Arg("--repeat") ?? "3");
var flags = (Arg("--flags") ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries).ToHashSet(StringComparer.Ordinal);

var sw = Stopwatch.StartNew();
var gen = GenerationStore.Load(site, null, TextStoreOptions.Memory, Console.Error.WriteLine);
long loadMs = sw.ElapsedMilliseconds; sw.Restart();
var ix = SearchIndex.Build(gen);
long buildMs = sw.ElapsedMilliseconds; sw.Restart();
var svc = Configure.Service(ix, flags, gen);
long extraMs = sw.ElapsedMilliseconds;
Console.Error.WriteLine($"loaded {gen.Documents.Count} docs, {ix.N} passages; load {loadMs} ms, index {buildMs} ms, extras {extraMs} ms");

// ---------------------------------------------------------------- provision attribution (measurement only)
const string ArmyAct = "act-army-1950", ArmyRules = "rules-army-rules-1954";
var seg = new Dictionary<string, SegmentedDocument>();
foreach (var id in new[] { ArmyAct, ArmyRules })
    if (gen.Documents.TryGetValue(id, out var d)) seg[id] = ProvisionSegmenter.Segment(d);
string Key(string docId, ProvisionSpan p) => (docId == ArmyAct ? "s." : "r.") + p.Number;
List<string> ProvisionsOfPassage(int p)
{
    var ps = ix.Passages[p];
    if (!seg.TryGetValue(ps.DocId, out var sd)) return new();
    int a = sd.Global(ps.Page, ps.CharStart), b = sd.Global(ps.Page, ps.CharEnd);
    return a < 0 ? new() : sd.Overlapping(a, b).Select(i => Key(ps.DocId, sd.Provisions[i])).ToList();
}

List<string> DocOrder(SearchResult r, int max)
{
    var docs = new List<string>();
    int page = 1;
    while (docs.Count < max)
    {
        var pg = svc.Page(r, page, SearchService.MaxPageSize, null);
        foreach (var g in pg.Groups)
        {
            // a group (instrument editions/language versions) occupies one rank; every member doc shares it
            var members = new[] { ix.Docs[g.Doc].DocId }.Concat(g.Variants.Select(v => ix.Docs[v.Doc].DocId));
            docs.Add(string.Join("|", members));
        }
        if (page >= pg.PageCount) break;
        page++;
    }
    return docs;
}
int? RankOf(List<string> order, string docId)
{
    for (int i = 0; i < order.Count; i++) if (order[i].Split('|').Contains(docId)) return i + 1;
    return null;
}

double Median(List<double> xs) { var s = xs.OrderBy(x => x).ToList(); return s.Count == 0 ? 0 : s.Count % 2 == 1 ? s[s.Count / 2] : (s[s.Count / 2 - 1] + s[s.Count / 2]) / 2; }
double Pct(List<double> xs, double q) { var s = xs.OrderBy(x => x).ToList(); return s.Count == 0 ? 0 : s[Math.Min(s.Count - 1, (int)Math.Ceiling(q * s.Count) - 1)]; }
string Sha(string path) => Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(path))).ToLowerInvariant();

var none = new SearchFilters();
var statuteFilter = new SearchFilters(Types: new HashSet<string> { "act", "rules" });
SearchResult Timed(string q, SearchFilters f, List<double> lat)
{
    SearchResult r = svc.Search(q, f);
    for (int k = 0; k < repeat; k++)
    {
        var t = Stopwatch.GetTimestamp();
        r = svc.Search(q, f);
        lat.Add(Stopwatch.GetElapsedTime(t).TotalMilliseconds);
    }
    return r;
}

// ---------------------------------------------------------------- judgment queries (A2_retrieval)
var jq = JsonNode.Parse(File.ReadAllText(jqPath))!;
int AgentKJ = int.Parse(Arg("--agent-k") ?? "8");
var jRows = new JsonArray();
var jLat = new List<double>();
var byClass = new Dictionary<string, List<JsonObject>>();
foreach (var q in jq["queries"]!.AsArray())
{
    var text = q!["q"]!.GetValue<string>();
    var lat = new List<double>();
    var r = Timed(text, none, lat);
    jLat.AddRange(lat);
    var order = DocOrder(r, 100);
    var rel = q["relevant"]!.AsArray().Select(x => x!.GetValue<string>()).ToList();
    var ranks = new JsonObject();
    var rs = new List<int>();
    foreach (var d in rel) { var k = RankOf(order, d); ranks[d] = k; if (k is { } v) rs.Add(v); }
    int? first = rs.Count == 0 ? null : rs.Min();
    // R1.1: the same judgments among the research agent's candidates for the question (statute lane plus plain ranking)
    var agentDocs = new List<string>();
    int? agentPassageRank = null; int pr = 0;
    foreach (var pi in svc.AgentCandidates(text, AgentKJ, _ => true, text))
    {
        pr++;
        var id = ix.Docs[ix.DocOf(pi)].DocId;
        if (agentPassageRank is null && rel.Contains(id)) agentPassageRank = pr;   // evidence slots are passages, not documents
        if (!agentDocs.Contains(id)) agentDocs.Add(id);
    }
    var agentRanks = rel.Select(d => agentDocs.IndexOf(d)).Where(i => i >= 0).Select(i => i + 1).ToList();
    var row = new JsonObject
    {
        ["agent_first_relevant_rank"] = agentRanks.Count == 0 ? null : agentRanks.Min(),
        ["agent_first_relevant_passage_rank"] = agentPassageRank,
        ["agent_relevant_found"] = agentRanks.Count,
        ["id"] = q["id"]!.GetValue<string>(), ["class"] = q["class"]!.GetValue<string>(), ["ranks"] = ranks, ["first_relevant_rank"] = first,
        ["recall_at_10"] = Math.Round(rs.Count(x => x <= 10) / (double)rel.Count, 3), ["recall_at_20"] = Math.Round(rs.Count(x => x <= 20) / (double)rel.Count, 3),
        ["relevant_not_in_generation"] = new JsonArray(rel.Where(x => !gen.Documents.ContainsKey(x)).Select(x => (JsonNode)x!).ToArray()),
        ["mode"] = r.Mode, ["top1"] = order.Count > 0 ? order[0] : null, ["tier_of_first_hit"] = r.Hits.Count > 0 ? r.Hits[0].Tier : null,
        ["median_ms"] = Math.Round(Median(lat), 2),
    };
    if (q["superseded_if_ranked_first"] is JsonArray sup && sup.Count > 0)
    {
        var s0 = RankOf(order, sup[0]!.GetValue<string>());
        row["superseded_ranked_above_current"] = s0 is { } sv && rel.Where(x => !sup.Select(y => y!.GetValue<string>()).Contains(x)).All(x => (RankOf(order, x) ?? int.MaxValue) > sv);
    }
    jRows.Add(row);
    (byClass.TryGetValue(row["class"]!.GetValue<string>(), out var l) ? l : byClass[row["class"]!.GetValue<string>()] = new()).Add(row);
}
var jSummary = new JsonObject();
foreach (var (c, rows) in byClass)
{
    int? F(JsonObject o) => o["first_relevant_rank"]?.GetValue<int>();
    jSummary[c] = new JsonObject
    {
        ["queries"] = rows.Count,
        ["first_relevant_at_1"] = rows.Count(o => F(o) == 1),
        ["any_relevant_in_top_10"] = rows.Count(o => F(o) is <= 10),
        ["any_relevant_in_top_20"] = rows.Count(o => F(o) is <= 20),
        ["none_in_top_100"] = rows.Count(o => F(o) is null),
        ["mean_recall_at_10"] = Math.Round(rows.Average(o => o["recall_at_10"]!.GetValue<double>()), 3),
        ["mean_recall_at_20"] = Math.Round(rows.Average(o => o["recall_at_20"]!.GetValue<double>()), 3),
        ["mrr"] = Math.Round(rows.Average(o => F(o) is { } f ? 1.0 / f : 0), 3),
        ["agent_any_relevant"] = rows.Count(o => o["agent_first_relevant_rank"] is not null),
        ["agent_relevant_passage_in_top_6"] = rows.Count(o => o["agent_first_relevant_passage_rank"]?.GetValue<int>() is <= 6),
        ["agent_relevant_found"] = rows.Sum(o => o["agent_relevant_found"]!.GetValue<int>()),
        ["agent_mrr_docs"] = Math.Round(rows.Average(o => o["agent_first_relevant_rank"]?.GetValue<int>() is { } f ? 1.0 / f : 0), 3),
    };
}

// ---------------------------------------------------------------- provision questions (M_manual/retrieval)
var pq = JsonNode.Parse(File.ReadAllText(pqPath))!;
int AgentK = int.Parse(Arg("--agent-k") ?? "8");   // ResearchAgentOptions.HitsPerQuery: candidates per planned query
var pRows = new JsonArray();
var pLat = new List<double>();
var methods = new List<string> { "passages_type_filter" };
if (Configure.HasProvisions(svc)) { methods.Add("provision_index"); methods.Add("provision_index_army_only"); }
// R1.1: the Ask evidence candidates as the research agent requests them (SearchService.AgentCandidates: statute lane plus
// plain ranking, the question itself as the planned query); each Army Act / Army Rules passage attributed to its provisions
methods.Add("agent_candidates");
var agg = methods.ToDictionary(m => m, _ => new double[5]);   // r5, r10, r20, mrr, count
foreach (var q in pq["questions"]!.AsArray())
{
    var text = q!["question"]!.GetValue<string>();
    // SET1 carries gold_author; SET2 carries primary (scored here) and consequential gold
    var gold = (q["gold_author"] ?? q["primary"])!.AsArray().Select(x => x!.GetValue<string>()).Distinct().ToList();
    var lat = new List<double>();
    var r = Timed(text, statuteFilter, lat);
    pLat.AddRange(lat);
    var lists = new Dictionary<string, List<string>>();
    var viaPassages = new List<string>();
    for (int i = 0; i < r.Hits.Count && viaPassages.Count < 100; i++)
        foreach (var k in ProvisionsOfPassage(r.Hits[i].PassageIndex)) if (!viaPassages.Contains(k)) viaPassages.Add(k);
    lists["passages_type_filter"] = viaPassages;
    if (Configure.ProvisionKeys(svc, r, ArmyAct, ArmyRules) is { } pk) { lists["provision_index"] = pk.All; lists["provision_index_army_only"] = pk.ArmyOnly; }
    var viaAgent = new List<string>();
    var agentDocIds = new List<string>();
    var agentPassages = new JsonArray();
    svc.AgentTrace?.Clear();
    int? agentFirstGoldPassage = null;
    foreach (var pi in svc.AgentCandidates(text, AgentK, _ => true, text))
    {
        agentDocIds.Add(ix.Docs[ix.DocOf(pi)].DocId);
        var keys = ProvisionsOfPassage(pi).ToList();
        agentPassages.Add(new JsonObject { ["passage"] = pi, ["doc"] = ix.Docs[ix.DocOf(pi)].DocId,
                                           ["via"] = svc.AgentTrace is { } t && t.TryGetValue(pi, out var v) ? v : null,
                                           ["keys"] = new JsonArray(keys.Select(x => (JsonNode)x!).ToArray()) });
        if (agentFirstGoldPassage is null && keys.Any(gold.Contains)) agentFirstGoldPassage = agentPassages.Count;
        foreach (var k in ProvisionsOfPassage(pi)) if (!viaAgent.Contains(k)) viaAgent.Add(k);
    }
    // R1.1 PE-13: every provision question in these sets concerns the Army; a candidate passage from another service's
    // statutory instrument (Air Force / Navy Acts, Rules, Regulations) is wrong-service evidence
    static bool OtherService(string id) => (id.StartsWith("act-") || id.StartsWith("rules-") || id.StartsWith("regs-") || id.StartsWith("regulations-"))
                                           && (id.Contains("air-force") || id.Contains("navy") || id.Contains("naval"));
    lists["agent_candidates"] = viaAgent;
    // unfiltered: where does the first gold provision passage appear in the default (all documents) result?
    var ru = svc.Search(text, none);
    int? firstGoldPassage = null;
    for (int i = 0; i < ru.Hits.Count && i < 500; i++)
        if (ProvisionsOfPassage(ru.Hits[i].PassageIndex).Any(gold.Contains)) { firstGoldPassage = i + 1; break; }
    var row = new JsonObject { ["id"] = q["id"]!.GetValue<string>(), ["area"] = (q["area"] ?? q["stage"])?.GetValue<string>(), ["gold"] = new JsonArray(gold.Select(g => (JsonNode)g!).ToArray()),
                               ["median_ms"] = Math.Round(Median(lat), 2), ["unfiltered_first_gold_passage_rank"] = firstGoldPassage,
                               ["agent_candidate_docs"] = new JsonArray(agentDocIds.Select(x => (JsonNode)x!).ToArray()),
                               ["agent_other_service_passages"] = agentDocIds.Count(OtherService),
                               // per passage (Fable 2026-12-16: a passage spanning two provisions is one place, not two)
                               ["agent_first_gold_passage"] = agentFirstGoldPassage, ["agent_passages"] = agentPassages };
    foreach (var m in methods)
    {
        var l = lists[m];
        var rk = new JsonObject();
        foreach (var g in gold) { int i = l.IndexOf(g); rk[g] = i < 0 ? null : i + 1; }
        var found = gold.Select(g => l.IndexOf(g)).Where(i => i >= 0).Select(i => i + 1).ToList();
        double R(int k) => found.Count(x => x <= k) / (double)gold.Count;
        int? first = found.Count == 0 ? null : found.Min();
        row[m] = new JsonObject { ["ranks"] = rk, ["first_gold_rank"] = first, ["found_at_5"] = found.Count(x => x <= 5), ["found_at_10"] = found.Count(x => x <= 10), ["found_at_20"] = found.Count(x => x <= 20), ["top5"] = new JsonArray(l.Take(5).Select(x => (JsonNode)x!).ToArray()) };
        var a = agg[m]; a[0] += R(5); a[1] += R(10); a[2] += R(20); a[3] += first is { } f ? 1.0 / f : 0; a[4]++;
    }
    pRows.Add(row);
}
var pSummary = new JsonObject();
pSummary["agent_other_service"] = new JsonObject
{
    ["passages"] = pRows.Sum(x => x!["agent_other_service_passages"]!.GetValue<int>()),
    ["questions_with_any"] = pRows.Count(x => x!["agent_other_service_passages"]!.GetValue<int>() > 0),
    ["of_candidates"] = pRows.Sum(x => x!["agent_candidate_docs"]!.AsArray().Count),
};
foreach (var m in methods)
{
    var a = agg[m];
    var rows = pRows.Select(x => x![m]!.AsObject()).ToList();
    pSummary[m] = new JsonObject
    {
        ["questions"] = (int)a[4], ["gold_elements"] = pRows.Sum(x => x!["gold"]!.AsArray().Count),
        ["gold_found_at_5"] = rows.Sum(o => o["found_at_5"]!.GetValue<int>()), ["gold_found_at_10"] = rows.Sum(o => o["found_at_10"]!.GetValue<int>()),
        ["gold_found_at_20"] = rows.Sum(o => o["found_at_20"]!.GetValue<int>()),
        ["first_gold_at_1"] = rows.Count(o => o["first_gold_rank"]?.GetValue<int>() == 1),
        ["no_gold_in_top_20"] = rows.Count(o => o["first_gold_rank"] is null || o["first_gold_rank"]!.GetValue<int>() > 20),
        ["mean_recall_at_5"] = Math.Round(a[0] / a[4], 3), ["mean_recall_at_10"] = Math.Round(a[1] / a[4], 3), ["mean_recall_at_20"] = Math.Round(a[2] / a[4], 3),
        ["mrr"] = Math.Round(a[3] / a[4], 3),
    };
}

// ---------------------------------------------------------------- derived lookup sets (S2, S3), generated deterministically
// Citation lookup: every neutral and reported citation recorded in the metadata of each name-query target judgment.
var cRows = new JsonArray();
foreach (var q in jq["queries"]!.AsArray().Where(x => x!["class"]!.GetValue<string>() == "name"))
    foreach (var target in q!["relevant"]!.AsArray().Select(x => x!.GetValue<string>()))
    {
        if (!gen.Documents.TryGetValue(target, out var td) || td.Judicial is not { } tj) continue;
        foreach (var cite in new[] { tj.NeutralCitation }.Concat(tj.ReportedCitations).Where(c => !string.IsNullOrWhiteSpace(c)).Distinct())
        {
            var r = svc.Search(cite!, none);
            cRows.Add(new JsonObject { ["from"] = q["id"]!.GetValue<string>(), ["query"] = cite, ["target"] = target, ["rank"] = RankOf(DocOrder(r, 100), target),
                                       ["tier_of_first_hit"] = r.Hits.Count > 0 ? r.Hits[0].Tier : null });
        }
    }
// Provision lookup: "Army Act section N" / "Army Rules rule N" for every distinct gold element of the provision questions.
var lRows = new JsonArray();
var goldKeys = pq["questions"]!.AsArray().SelectMany(q => (q!["gold_author"] ?? q["primary"])!.AsArray().Select(x => x!.GetValue<string>())).Distinct().OrderBy(x => x, StringComparer.Ordinal).ToList();
foreach (var g in goldKeys)
{
    var n = g[2..];
    var query = g.StartsWith("s.") ? $"Army Act section {n}" : $"Army Rules rule {n}";
    var r = svc.Search(query, none);
    var via = new List<string>();
    for (int i = 0; i < r.Hits.Count && via.Count < 50; i++)
        foreach (var k in ProvisionsOfPassage(r.Hits[i].PassageIndex)) if (!via.Contains(k)) via.Add(k);
    var firstHit = r.Hits.Count > 0 ? ProvisionsOfPassage(r.Hits[0].PassageIndex) : new();
    var row = new JsonObject
    {
        ["gold"] = g, ["query"] = query,
        ["first_passage_is_target_only"] = firstHit.Count == 1 && firstHit[0] == g,
        ["first_passage_contains_target"] = firstHit.Contains(g),
        ["passage_attribution_rank"] = via.IndexOf(g) is var vi && vi >= 0 ? vi + 1 : null,
    };
    if (Configure.ProvisionKeys(svc, r, ArmyAct, ArmyRules) is { } pk)
    {
        row["provision_rank"] = pk.All.IndexOf(g) is var pi && pi >= 0 ? pi + 1 : null;
        row["provision_first_tier"] = r.Provisions is { Count: > 0 } pv ? pv[0].Tier : null;
    }
    lRows.Add(row);
}
JsonObject LookupSummary() => new()
{
    ["citation_queries"] = cRows.Count,
    ["citation_target_at_rank_1"] = cRows.Count(x => x!["rank"]?.GetValue<int>() == 1),
    ["provision_queries"] = lRows.Count,
    ["provision_first_passage_contains_target"] = lRows.Count(x => x!["first_passage_is_target_only"]!.GetValue<bool>() || x!["first_passage_contains_target"]!.GetValue<bool>()),
    ["provision_first_passage_is_target_only"] = lRows.Count(x => x!["first_passage_is_target_only"]!.GetValue<bool>()),
    ["provision_record_at_rank_1"] = Configure.HasProvisions(svc) ? lRows.Count(x => x!["provision_rank"]?.GetValue<int>() == 1) : null,
};

// ---------------------------------------------------------------- segmentation report (measurement aid)
var segReport = new JsonObject();
foreach (var (id, sd) in seg)
{
    var nums = sd.Provisions.Select(p => p.Number).ToList();
    var ints = nums.Select(n => int.Parse(new string(n.TakeWhile(char.IsDigit).ToArray()))).ToHashSet();
    int max = ints.Count == 0 ? 0 : ints.Max();
    segReport[id] = new JsonObject
    {
        ["units"] = nums.Count, ["omitted_units"] = sd.Provisions.Count(p => p.Omitted), ["highest_number"] = max,
        ["numbers_not_found"] = new JsonArray(Enumerable.Range(1, max).Where(n => !ints.Contains(n)).Select(n => (JsonNode)n).ToArray()),
        ["units_with_notes"] = sd.Provisions.Count(p => p.NotesStart < p.End),
    };
}

var outObj = new JsonObject
{
    ["label"] = label,
    ["record_kind"] = "v3_s1_retrieval_measurement",
    ["note"] = "Development query files only (not protected). Small sets written by one author; figures are counts on these queries, not accuracy rates. Relevance lists are known items only.",
    ["code_commit"] = Arg("--commit"),
    ["flags"] = new JsonArray(flags.OrderBy(x => x).Select(x => (JsonNode)x!).ToArray()),
    ["configuration"] = Configure.Describe(svc),
    ["index"] = new JsonObject
    {
        ["engine"] = ix.Engine, ["release_id"] = gen.Release.ReleaseId, ["generation_id"] = gen.GenerationId, ["documents_loaded"] = gen.Documents.Count,
        ["documents_indexed"] = ix.Docs.Count, ["passages"] = ix.N, ["vocabulary"] = ix.VocabularySize,
        ["load_ms"] = loadMs, ["index_build_ms"] = buildMs, ["extras_build_ms"] = extraMs,
        ["provision_units"] = Configure.ProvisionUnitCount(svc),
    },
    ["query_files"] = new JsonObject { ["judgment_queries_sha256"] = Sha(jqPath), ["provision_questions_sha256"] = Sha(pqPath) },
    ["latency_note"] = $"In-process SearchService.Search wall time, {repeat} timed repeats per query after one warm-up call; no HTTP, no paging. Shared development host; indicative only.",
    ["judgments"] = new JsonObject
    {
        ["summary"] = jSummary,
        ["latency_ms"] = new JsonObject { ["p50"] = Math.Round(Median(jLat), 2), ["p95"] = Math.Round(Pct(jLat, 0.95), 2), ["max"] = Math.Round(jLat.Max(), 2) },
        ["rows"] = jRows,
    },
    ["provisions"] = new JsonObject
    {
        ["unit_note"] = "passages_type_filter: the application's passage results with the type filter act+rules; each Army Act / Army Rules passage is attributed to every provision it overlaps (ProvisionSegmenter), in hit order. provision_index (S3): the provision result list; _army_only drops units of other instruments.",
        ["summary"] = pSummary,
        ["latency_ms"] = new JsonObject { ["p50"] = Math.Round(Median(pLat), 2), ["p95"] = Math.Round(Pct(pLat, 0.95), 2), ["max"] = Math.Round(pLat.Max(), 2) },
        ["rows"] = pRows,
    },
    ["lookups"] = new JsonObject
    {
        ["note"] = "Derived deterministically from the development files: citations recorded in the metadata of the name-query targets; one provision query per distinct gold element.",
        ["summary"] = LookupSummary(), ["citation_rows"] = cRows, ["provision_rows"] = lRows,
    },
    ["segmentation"] = segReport,
};
File.WriteAllText(outPath, outObj.ToJsonString(new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
Console.WriteLine(JsonSerializer.Serialize(new { label, judgments = jSummary, provisions = pSummary, lookups = LookupSummary() }, new JsonSerializerOptions { WriteIndented = true }));
