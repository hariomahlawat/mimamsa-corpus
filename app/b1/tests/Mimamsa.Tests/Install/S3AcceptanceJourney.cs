// C16 Stage 3 integrated ACCEPTANCE journeys (owner requirement for PR #93's follow-up). These extend the S3-C real
// restore journey (S3cRestoreJourneyTests, run by app/b1/build/c16_s3c_restore.py run --acceptance) with the phases the
// combined system needs, and add a REAL-SAMPLE journey over the real 290-document kbuild build (local only; run by
// app/b1/build/c16_s3_acceptance.py real-sample). Nothing here weakens a test, an oracle, anti-replay, SG, the staging
// marker check or the response boundary: every acceptance phase only ADDS checks.
//
//   S3Acc.CaptureBaseline   subjects and counts on the serving site BEFORE any exclusion (graph nodes, Studio document
//                           and note citing both copies, speller probes, search/library/admin/graph counts)
//   S3Acc.SurfaceMatrix     every route of ActivationRouteInventory exercised with E1 (doc id) and E2 (copy hash) and a
//                           served control document; the swept route set must equal the inventory (coverage proof)
//   S3Acc.SwapWithReaders   a live journal transition (B06, DECIDED and OPEN) with reader loops and a request paused
//                           across the in-process swap: no response mixes generations; the paused one is answered wholly
//                           from the generation that admitted it
//   S3Acc.VectorPhase       B10/B04 vector-pack adoption over the journey's own staged generation (FromVerifiedPack,
//                           0 passage embeds) and the vector refusal sub-matrix (tampered / incomplete / incompatible:
//                           wrong model, dimension, pooling, query-embedding parameters)
//   S3Acc.ImporterRefusals  the B01 importer refusal matrix the Python driver ran (c16_s3_acceptance.refusals), asserted
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Install;
using Mimamsa.Core.Knowledge;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;
using Mimamsa.Tests.Activation;
using Mimamsa.Web;
using Npgsql;

namespace Mimamsa.Tests.Install;

/// The documents and handles one surface sweep needs; taken on the serving site before any exclusion.
public sealed class AccSubjects
{
    public required string DocA, ShaA, Statute, ShaS, Legacy, LegacySha;
    public string? StatuteTitle, Section, NodeA, NodeS, PathFrom, ProbeA, ProbeS, StudioDoc, Note, GraphControl, SoleNeighbourA;
    public string SearchQuery = S3Acc.Query;
    public List<string> Domains = [];
    public JsonObject Baseline = new();
    /// V3 successor: set only while ResearchOnPhase sweeps a research-ON web (the synthetic inputs bound to these subjects).
    public ResearchAcc? Research;
    // an excluded id or hash as a whole token (real corpora have ids that extend another, e.g. act-air-force-1950-hi)
    static int Find(string body, string tok)
    {
        for (int i = body.IndexOf(tok, StringComparison.Ordinal); i >= 0; i = body.IndexOf(tok, i + 1, StringComparison.Ordinal))
        {
            static bool IdChar(char c) => char.IsAsciiLetterOrDigit(c) || c is '-' or '_';
            bool before = i == 0 || !IdChar(body[i - 1]), after = i + tok.Length >= body.Length || !IdChar(body[i + tok.Length]);
            if (before && after) return i;
        }
        return -1;
    }
    public bool ContentFree(string body) => Find(body, DocA) < 0 && Find(body, Statute) < 0 && Find(body, ShaA) < 0 && Find(body, ShaS) < 0;
    /// Where an excluded id or hash occurs in a body (diagnostics only).
    public string Leak(string body)
    {
        foreach (var tok in new[] { DocA, Statute, ShaA, ShaS })
        {
            int i = Find(body, tok);
            if (i >= 0) return $" LEAK {tok[..Math.Min(16, tok.Length)]}: ...{body[Math.Max(0, i - 160)..Math.Min(body.Length, i + tok.Length + 80)]}...";
        }
        return "";
    }
}

internal static partial class S3Acc
{
    public const string Query = "court martial";

    public static async Task<(HttpClient c, string csrf)> Login(Cp1Web w, string user)
    {
        var c = new HttpClient(new HttpClientHandler { UseCookies = true, CookieContainer = new CookieContainer(), AllowAutoRedirect = false }) { BaseAddress = new Uri(w.Base) };
        var r = await c.PostAsJsonAsync("/api/login", new { username = user, password = $"{user}-password-1" });
        r.EnsureSuccessStatusCode();
        return (c, (string)JsonNode.Parse(await r.Content.ReadAsStringAsync())!["csrf"]!);
    }

    public static async Task<HttpResponseMessage> Post(HttpClient c, string csrf, string url, object body)
    {
        var m = new HttpRequestMessage(HttpMethod.Post, url) { Content = JsonContent.Create(body) };
        m.Headers.Add("X-CSRF-Token", csrf);
        return await c.SendAsync(m);
    }

    static string Gen(HttpResponseMessage r) => r.Headers.TryGetValues("X-Mimamsa-Generation", out var v) ? v.Single() : "";
    static string E(string s) => Uri.EscapeDataString(s);

    /// Web environment additions of the acceptance journeys (admin user, pause hooks, diagnostics, B04 index adoption).
    public static void AddWebEnv(Dictionary<string, string> env, string pauseDir)
    {
        env["Mimamsa__Test__Users__1"] = "admin:Admin:admin-password-1";
        env["Mimamsa__Login__ThrottlePerSource"] = "1000";
        env["Mimamsa__Test__PauseDir"] = pauseDir;
        env["Mimamsa__Diagnostics__Enabled"] = "true";
        env["Mimamsa__Search__AdoptShipped"] = "development";   // B04 (S3-B): adopt the shipped lexical index after its checks
    }

    static int Facet(JsonNode s, string facet, string value) =>
        s["facets"]?[facet]?.AsArray().Where(v => (string?)v!["value"] == value).Select(v => (int)v!["count"]!).FirstOrDefault() ?? 0;

    // ============================================================================================ baseline
    public static async Task<AccSubjects> CaptureBaseline(Cp1Web web, string docA, string shaA, string statute, string shaS, string legacy, string legacySha,
                                                          string? statuteTitle, Action<string, bool, string?> check, string label, IEnumerable<string>? controlCandidates = null)
    {
        var s = new AccSubjects { DocA = docA, ShaA = shaA, Statute = statute, ShaS = shaS, Legacy = legacy, LegacySha = legacySha, StatuteTitle = statuteTitle };
        var (rc, csrf) = await Login(web, "reader");
        var (ac, _) = await Login(web, "admin");
        async Task<JsonNode?> J(HttpClient c, string u) { var r = await c.GetAsync(u); return r.IsSuccessStatusCode ? JsonNode.Parse(await r.Content.ReadAsStringAsync()) : null; }
        s.Section = (string?)(await J(rc, $"/api/documents/{E(statute)}/sections"))?["sections"]?.AsArray().FirstOrDefault()?["number"];
        s.NodeA = (string?)(await J(rc, $"/api/graph/resolve?doc={E(docA)}"))?["node_id"];
        s.NodeS = (string?)(await J(rc, $"/api/graph/resolve?doc={E(statute)}"))?["node_id"];
        if (s.NodeA is not null)
        {
            var n = await J(rc, $"/api/graph/node?id={E(s.NodeA)}");
            var neighbours = n?["edges"]?.AsArray().Select(e => (string?)e!["from"]?["id"] == s.NodeA ? (string?)e["to"]?["id"] : (string?)e["from"]?["id"])
                             .Where(x => x is not null && x != s.NodeS).Select(x => x!).Distinct().ToList() ?? [];
            // C16 MKR-1: the control node must stay attested after E1 and E2 are withdrawn, so pick a neighbour that is
            // also connected to some node other than E1's and E2's. A neighbour connected ONLY to them is evidence of E1
            // alone; withdrawal must withhold it too, so it becomes an extra Withheld subject (E1-only neighbour). At the
            // 290-document scale the first neighbour happened to be shared; at full scale it need not be.
            foreach (var cand in neighbours.Take(25))
            {
                var cn = await J(rc, $"/api/graph/node?id={E(cand)}");
                bool shared = cn?["edges"]?.AsArray().Any(e => (string?)e!["from"]?["id"] is { } f && (string?)e["to"]?["id"] is { } t
                                                           && f != s.NodeA && t != s.NodeA && f != s.NodeS && t != s.NodeS) ?? false;
                if (shared) s.PathFrom ??= cand;
                else s.SoleNeighbourA ??= cand;
                if (s.PathFrom is not null && s.SoleNeighbourA is not null) break;
            }
        }
        foreach (var cand in new[] { legacy }.Concat(controlCandidates ?? []).Where(x => x != docA && x != statute).Distinct().Take(40))
            if ((string?)(await J(rc, $"/api/graph/resolve?doc={E(cand)}"))?["node_id"] is { } cn) { s.GraphControl = cand; s.PathFrom ??= cn; break; }
        s.Domains = (await J(rc, "/api/commander/domains"))?["domains"]?.AsArray().Select(d => (string)d!["id"]!).ToList() ?? [];
        s.ProbeA = await C16S3dWebTests.UniqueSuggestedTerm(rc, docA, statute);
        s.ProbeS = await C16S3dWebTests.UniqueSuggestedTerm(rc, statute, docA);
        var b = s.Baseline;
        // the search probe: a query whose baseline hits include the excluded copies, so the recount is not vacuous
        JsonNode? search = null;
        foreach (var q in new[] { s.ProbeA, statuteTitle, "section", "appellant relied on section 69", Query, "army act" }.Where(x => !string.IsNullOrWhiteSpace(x)).Distinct())
        {
            var res = (await J(rc, "/api/search?q=" + E(q!) + "&page_size=50"))!;
            var hits = res["documents"]?.AsObject().Select(kv => kv.Key).ToHashSet() ?? [];
            int n = (hits.Contains(docA) ? 1 : 0) + (hits.Contains(statute) ? 1 : 0);
            if (search is null || n > 0) { search = res; s.SearchQuery = q!; }
            if (n == 2) break;
        }
        var hit0 = search!["documents"]?.AsObject().Select(kv => kv.Key).ToHashSet() ?? [];
        check($"acc_baseline_search_probe_hits_an_excluded_copy {label}", hit0.Contains(docA) || hit0.Contains(statute), s.SearchQuery);
        b["search_query"] = s.SearchQuery;
        b["search"] = search.DeepClone();
        b["library_documents"] = (int)(await J(rc, "/api/library"))!["documents"]!;
        b["admin_verified_documents"] = (int)(await J(ac, "/api/admin/overview"))!["verified"]!["documents"]!;
        var gs = (await J(rc, "/api/graph/stats"))!;
        b["graph_nodes"] = (int)gs["nodes"]!; b["graph_edges"] = (int)gs["edges"]!;
        if (statuteTitle is not null && s.Section is not null)
        {
            var idq = (await J(rc, "/api/search?q=" + E($"section {s.Section} {statuteTitle}")))!;
            b["identifier_chips"] = idq["chips"]?.DeepClone();
        }
        // a Studio working document and a note citing both copies (the reader's own; BoundaryPrivate)
        var sd = JsonNode.Parse(await (await Post(rc, csrf, "/api/studio/documents", new { title = "S3 acceptance brief", template = "blank" })).Content.ReadAsStringAsync())!;
        s.StudioDoc = (string)sd["id"]!;
        var saved = await Post(rc, csrf, $"/api/studio/documents/{s.StudioDoc}/save", new
        {
            base_version = (int)sd["version"]!, title = "S3 acceptance brief", state = "draft",
            blocks = new object[]
            {
                new { type = "text", origin = "user", text = "Working notes." },
                new { type = "citation", doc_id = docA, copy = shaA[..12], page = 1 },
                new { type = "citation", doc_id = statute, copy = shaS[..12], page = 1 },
                new { type = "citation", doc_id = legacy, copy = legacySha[..12], page = 1 },
            },
        });
        check($"acc_baseline_studio_document_saved {label}", saved.StatusCode == HttpStatusCode.OK, $"{(int)saved.StatusCode}");
        var note = await Post(rc, csrf, "/api/studio/notes", new { text = "see the judgment", ref_doc = docA, ref_copy = shaA[..12], ref_page = 1 });
        s.Note = (string?)JsonNode.Parse(await note.Content.ReadAsStringAsync())?["id"];
        var studio0 = (await J(rc, $"/api/studio/documents/{s.StudioDoc}"))!;
        check($"acc_baseline_studio_citations_available {label}", studio0["blocks"]!.AsArray().Where(x => (string?)x!["type"] == "citation").All(x => (bool?)x!["available"] == true), null);
        check($"acc_baseline_subjects_served {label}", (await rc.GetAsync($"/api/documents/{E(docA)}")).StatusCode == HttpStatusCode.OK
              && (await rc.GetAsync($"/api/documents/{E(statute)}")).StatusCode == HttpStatusCode.OK, null);
        b["subjects"] = new JsonObject
        {
            ["node_a"] = s.NodeA is not null, ["node_s"] = s.NodeS is not null, ["path_from"] = s.PathFrom is not null, ["section"] = s.Section,
            ["domains"] = s.Domains.Count, ["speller_probe_doc_id"] = s.ProbeA, ["speller_probe_copy_hash"] = s.ProbeS,
            ["identifier_chip_names_statute_before"] = statuteTitle is not null && (b["identifier_chips"]?.AsArray().Any(c => ((string?)c!["text"] ?? "").Contains(statuteTitle, StringComparison.OrdinalIgnoreCase)
                                                                                    && (string?)c["kind"] is "identifier" or "alias") ?? false),
        };
        return s;
    }

    // ============================================================================================ surface x exclusion
    /// Every inventory route, with E1 (doc id: DocA), E2 (copy hash: Statute's copy) and a served control (Legacy).
    /// Records matrix[route][subject] = "<status> <verdict>" and returns the swept route keys.
    public static async Task SurfaceMatrix(Cp1Web web, string label, AccSubjects s, Action<string, bool, string?> check, JsonObject matrix, bool countsComparable = true)
    {
        var (rc, rcsrf) = await Login(web, "reader");
        var (ac, acsrf) = await Login(web, "admin");
        var swept = new HashSet<string>(StringComparer.Ordinal);
        var row = new JsonObject();
        matrix[label] = row;
        void Rec(string route, string subject, HttpStatusCode st, bool ok, string verdict)
        {
            swept.Add(route);
            var r = row[route] as JsonObject ?? new JsonObject();
            row[route] = r;
            r[subject] = $"{(int)st} {verdict}";
            check($"acc_surface {label} {route} {subject}", ok, $"{(int)st} {verdict}");
        }
        async Task<(HttpStatusCode st, string body)> Get(HttpClient c, string url, Action<HttpRequestMessage>? f = null)
        {
            var m = new HttpRequestMessage(HttpMethod.Get, url);
            f?.Invoke(m);
            var resp = await c.SendAsync(m);
            return (resp.StatusCode, await resp.Content.ReadAsStringAsync());
        }
        async Task Withheld(string route, string subject, HttpClient c, string url)
        {
            var (st, body) = await Get(c, url);
            Rec(route, subject, st, st == HttpStatusCode.NotFound && s.ContentFree(body), "withheld (404, content-free)" + s.Leak(body));
        }
        async Task Served(string route, string subject, HttpClient c, string url)
        {
            var (st, body) = await Get(c, url);
            Rec(route, subject, st, (int)st is >= 200 and < 300 && s.ContentFree(body), "control served, names no excluded copy" + s.Leak(body));
        }
        async Task Global(string route, HttpClient c, string url, string subject = "E1+E2")
        {
            var (st, body) = await Get(c, url);
            Rec(route, subject, st, st == HttpStatusCode.OK && s.ContentFree(body), "served without either excluded copy" + s.Leak(body));
        }
        string A = E(s.DocA), S = E(s.Statute), L = E(s.Legacy);

        // ---- document surfaces (statutes and sections, citations and permalinks)
        foreach (var (route, suffix) in new[] { ("GET /api/documents/{docId}", ""), ("GET /api/documents/{docId}/text", "/text"), ("GET /api/documents/{docId}/sections", "/sections"),
                                                ("GET /api/documents/{docId}/citation", "/citation?page=1"), ("GET /api/documents/{docId}/relations", "/relations") })
        {
            await Withheld(route, "E1", rc, $"/api/documents/{A}{suffix}");
            await Withheld(route, "E2", rc, $"/api/documents/{S}{suffix}");
            await Served(route, "control", rc, $"/api/documents/{L}{suffix}");
        }
        await Withheld("GET /api/cite", "E1", rc, $"/api/cite?doc={A}&sha={s.ShaA}&page=1");
        await Withheld("GET /api/cite", "E2", rc, $"/api/cite?doc={S}&sha={s.ShaS}&page=1");
        await Served("GET /api/cite", "control", rc, $"/api/cite?doc={L}&sha={s.LegacySha}&page=1");
        // ---- PDF and original access, Range
        await Withheld("GET /api/v2/documents/{docId}/pdf-meta", "E1", rc, $"/api/v2/documents/{A}/pdf-meta");
        await Withheld("GET /api/v2/documents/{docId}/pdf-meta", "E2", rc, $"/api/v2/documents/{S}/pdf-meta");
        await Served("GET /api/v2/documents/{docId}/pdf-meta", "control", rc, $"/api/v2/documents/{L}/pdf-meta");
        foreach (var (subject, d, sha) in new[] { ("E1", A, s.ShaA), ("E2", S, s.ShaS) })
        {
            var (st, body) = await Get(rc, $"/api/v2/documents/{d}/copies/{sha}/range", m => m.Headers.Range = new System.Net.Http.Headers.RangeHeaderValue(0, 99));
            Rec("GET /api/v2/documents/{docId}/copies/{sha}/range", subject, st, st == HttpStatusCode.NotFound && s.ContentFree(body), "withheld before the first byte (404)");
        }
        {
            var m = new HttpRequestMessage(HttpMethod.Get, $"/api/v2/documents/{L}/copies/{s.LegacySha}/range");
            m.Headers.Range = new System.Net.Http.Headers.RangeHeaderValue(0, 99);
            var resp = await rc.SendAsync(m);
            var bytes = await resp.Content.ReadAsByteArrayAsync();
            Rec("GET /api/v2/documents/{docId}/copies/{sha}/range", "control", resp.StatusCode, resp.StatusCode == HttpStatusCode.PartialContent && bytes.Length == 100, $"control 206, {bytes.Length} bytes");
        }

        // ---- search: hits, totals, facets, snippets, suggestions (spelling, legal identifier)
        var (sst, sbody) = await Get(rc, "/api/search?q=" + E(s.SearchQuery) + "&page_size=50");
        var s1 = JsonNode.Parse(sbody)!;
        Rec("GET /api/search", "E1+E2 hits/snippets/facets", sst, sst == HttpStatusCode.OK && s.ContentFree(sbody) && s1["facets"] is JsonObject, "no excluded copy in hits, snippets, chips or facets");
        if (countsComparable && s.Baseline["search"] is JsonNode s0)
        {
            // The page holds at most 50 documents. When the baseline page holds every hit the recount must be exact (as
            // S3-D's facet test); on a larger corpus the excluded copies may match beyond the page, so the totals must
            // drop by at least the excluded copies seen on the page and at most by both, and every type facet must drop
            // by exactly its share of that same total drop (facets are counted over the surviving results only).
            var hit0 = s0["documents"]!.AsObject().Select(kv => kv.Key).ToHashSet();
            int t0 = (int)s0["total_documents"]!, t1 = (int)s1["total_documents"]!;
            bool wholePage = hit0.Count >= t0;
            int seen = new[] { s.DocA, s.Statute }.Count(hit0.Contains);
            var typeOf = s0["documents"]!.AsObject().ToDictionary(kv => kv.Key, kv => (string?)kv.Value!["type"]);
            var types = s0["facets"]?["type"]?.AsArray().Select(v => (string)v!["value"]!).ToList() ?? [];
            bool totals = wholePage ? t1 == t0 - seen : t1 <= t0 - seen && t1 >= t0 - 2;
            bool facets = wholePage
                ? types.All(t => Facet(s1, "type", t) == Facet(s0, "type", t) - new[] { s.DocA, s.Statute }.Count(d => hit0.Contains(d) && typeOf[d] == t))
                : types.All(t => Facet(s1, "type", t) <= Facet(s0, "type", t) && Facet(s1, "type", t) >= Facet(s0, "type", t) - 2)
                  && types.Sum(t => Facet(s0, "type", t) - Facet(s1, "type", t)) == t0 - t1;
            Rec("GET /api/search", "E1+E2 counts", sst, totals && facets && (wholePage ? seen > 0 : t0 - t1 > 0),
                $"totals {t0}->{t1} ({(wholePage ? $"exact, removed {seen}" : $"page of {hit0.Count}: {seen} excluded on the page, drop {t0 - t1}")}); type facets recounted over the survivors");
        }
        foreach (var (subject, probe) in new[] { ("E1 speller", s.ProbeA), ("E2 speller", s.ProbeS) })
        {
            if (probe is null) { row["GET /api/search"]!.AsObject()[subject] = "n/a: the fixture holds no speller term unique to this copy (recorded, not asserted)"; continue; }
            var never = await C16S3dWebTests.NeverSuggested(rc, probe);
            Rec("GET /api/search", subject, HttpStatusCode.OK, never, $"term '{probe}' held only by the excluded copies is never suggested");
        }
        if (s.StatuteTitle is not null && s.Section is not null)
        {
            var (ist, ibody) = await Get(rc, "/api/search?q=" + E($"section {s.Section} {s.StatuteTitle}"));
            var chips = JsonNode.Parse(ibody)?["chips"]?.AsArray() ?? [];
            bool named = chips.Any(c => (string?)c!["kind"] is "identifier" or "alias" && ((string?)c["text"] ?? "").Contains(s.StatuteTitle, StringComparison.OrdinalIgnoreCase));
            Rec("GET /api/search", "E2 legal-identifier chips", ist, ist == HttpStatusCode.OK && !named && s.ContentFree(ibody), "no identifier/alias chip names the excluded instrument");
        }

        // ---- library, statutes, graph (stats, resolve, node, path), reasoning, Commander
        await Global("GET /api/library", rc, "/api/library");
        await Global("GET /api/statutes", rc, "/api/statutes");
        await Global("GET /api/graph/stats", rc, "/api/graph/stats");
        if (countsComparable)
        {
            var lib = JsonNode.Parse((await Get(rc, "/api/library")).body)!;
            Rec("GET /api/library", "E1+E2 counts", HttpStatusCode.OK, (int)lib["documents"]! == (int)s.Baseline["library_documents"]! - 2, $"{s.Baseline["library_documents"]} -> {lib["documents"]}");
            var gs = JsonNode.Parse((await Get(rc, "/api/graph/stats")).body)!;
            Rec("GET /api/graph/stats", "E1+E2 counts", HttpStatusCode.OK, (int)gs["nodes"]! < (int)s.Baseline["graph_nodes"]!, $"nodes {s.Baseline["graph_nodes"]} -> {gs["nodes"]}");
        }
        await Withheld("GET /api/graph/resolve", "E1", rc, $"/api/graph/resolve?doc={A}");
        await Withheld("GET /api/graph/resolve", "E2", rc, $"/api/graph/resolve?doc={S}");
        if (s.GraphControl is not null) await Served("GET /api/graph/resolve", "control " + s.GraphControl, rc, $"/api/graph/resolve?doc={E(s.GraphControl)}");
        if (s.NodeA is not null) await Withheld("GET /api/graph/node", "E1", rc, $"/api/graph/node?id={E(s.NodeA)}");
        if (s.NodeS is not null) await Withheld("GET /api/graph/node", "E2", rc, $"/api/graph/node?id={E(s.NodeS)}");
        // C16 MKR-1: a node attested only through E1 must be withheld once E1 is withdrawn (no evidence remains)
        if (s.SoleNeighbourA is not null) await Withheld("GET /api/graph/node", "E1-only neighbour", rc, $"/api/graph/node?id={E(s.SoleNeighbourA)}");
        if (s.PathFrom is not null)
        {
            await Served("GET /api/graph/node", "control", rc, $"/api/graph/node?id={E(s.PathFrom)}");
            foreach (var (subject, n) in new[] { ("E1", s.NodeA), ("E2", s.NodeS) })
            {
                if (n is null) continue;
                var (st, body) = await Get(rc, $"/api/graph/path?from={E(s.PathFrom)}&to={E(n)}");
                Rec("GET /api/graph/path", subject, st, st == HttpStatusCode.OK && s.ContentFree(body), "a path to the excluded node names nothing excluded");
                var (st2, body2) = await Get(rc, $"/api/graph/path?from={E(n)}&to={E(n)}");
                Rec("GET /api/graph/path", subject + " self", st2, st2 == HttpStatusCode.OK && (bool?)JsonNode.Parse(body2)?["found"] == false && s.ContentFree(body2), "self path of an excluded node: not found");
            }
        }
        if (s.Section is not null)
            await Withheld("GET /api/reasoning/assess", "E2", rc, $"/api/reasoning/assess?kind=temporal&doc={S}&section={E(s.Section)}");
        {
            var (st, body) = await Get(rc, $"/api/reasoning/assess?kind=temporal&doc={A}&section=1");
            Rec("GET /api/reasoning/assess", "E1", st, st != HttpStatusCode.OK && (int)st < 500 && s.ContentFree(body), "not assessed, content-free");
        }
        await Global("GET /api/reasoning/rule-gate", rc, "/api/reasoning/rule-gate");
        await Global("GET /api/commander/domains", rc, "/api/commander/domains");
        foreach (var d in s.Domains) await Global("GET /api/commander/domains/{id}", rc, $"/api/commander/domains/{E(d)}", "E1+E2 " + d);
        if (s.Domains.Count == 0) row["GET /api/commander/domains/{id}"] = new JsonObject { ["n/a"] = "no Commander domain in this release" };

        // ---- Document Studio (BoundaryPrivate)
        await Global("GET /api/studio/templates", rc, "/api/studio/templates");
        await Global("GET /api/studio/documents", rc, "/api/studio/documents");
        if (s.StudioDoc is { } sid)
        {
            var (st, body) = await Get(rc, $"/api/studio/documents/{sid}");
            var cites = JsonNode.Parse(body)?["blocks"]?.AsArray().Where(b => (string?)b!["type"] == "citation").ToList() ?? [];
            bool exclOk = cites.Where(b => (string?)b!["doc_id"] == s.DocA || (string?)b!["doc_id"] == s.Statute)
                               .All(b => (bool?)b!["available"] == false && (string?)b["notice"] == Mimamsa.Web.Api.SourceUnavailable && b["title"] is null && b["citation"] is null && b["permalink"] is null);
            bool ctrlOk = cites.Where(b => (string?)b!["doc_id"] == s.Legacy).All(b => (bool?)b!["available"] == true);
            Rec("GET /api/studio/documents/{id}", "E1+E2 citations", st, st == HttpStatusCode.OK && cites.Count >= 3 && exclOk && ctrlOk, "excluded citations in the C15 'source no longer available' form; control available");
            await Global("GET /api/studio/documents/{id}/versions", rc, $"/api/studio/documents/{sid}/versions");
            foreach (var fmt in new[] { "md", "html" })
            {
                var (est, ebody) = await Get(rc, $"/api/studio/documents/{sid}/export?format={fmt}");
                Rec("GET /api/studio/documents/{id}/export", "E1+E2 " + fmt, est, est == HttpStatusCode.OK && s.ContentFree(ebody), "export carries no excluded source text or id");
            }
            var cur = JsonNode.Parse(body)!;
            var save = await Post(rc, rcsrf, $"/api/studio/documents/{sid}/save", new { base_version = (int)cur["version"]!, title = "S3 acceptance brief", state = "draft", blocks = cur["blocks"] });
            var saveBody = await save.Content.ReadAsStringAsync();
            Rec("POST /api/studio/documents/{id}/save", "E1+E2", save.StatusCode, save.StatusCode == HttpStatusCode.OK && s.ContentFree(saveBody.Replace(s.DocA, "").Replace(s.Statute, "")) && !saveBody.Contains("\"available\":true,\"doc_id\":\"" + s.DocA),
                "saved; excluded citations stay unavailable");
            var app = await Post(rc, rcsrf, $"/api/studio/documents/{sid}/append", new { blocks = new object[] { new { type = "citation", doc_id = s.Statute, copy = s.ShaS[..12], page = 1 } } });
            var appBody = JsonNode.Parse(await app.Content.ReadAsStringAsync());
            bool appendedUnavailable = appBody?["blocks"]?.AsArray().Where(b => (string?)b!["doc_id"] == s.Statute).All(b => (bool?)b!["available"] == false && b["title"] is null) ?? false;
            Rec("POST /api/studio/documents/{id}/append", "E2", app.StatusCode, app.StatusCode == HttpStatusCode.OK && appendedUnavailable, "a citation of the excluded copy is appended only in the unavailable form");
        }
        {
            var (nst, nbody) = await Get(rc, "/api/studio/notes");
            var notes = JsonNode.Parse(nbody)?["notes"]?.AsArray() ?? [];
            Rec("GET /api/studio/notes", "E1", nst, nst == HttpStatusCode.OK && s.ContentFree(nbody) && notes.All(n => n!["reference"] is null || (bool?)n["reference"]!["available"] == false), "note reference unavailable, content-free");
            var cr = await Post(rc, rcsrf, "/api/studio/documents", new { title = "S3 acceptance scratch", template = "blank" });
            var crb = await cr.Content.ReadAsStringAsync();
            Rec("POST /api/studio/documents", "E1+E2", cr.StatusCode, (int)cr.StatusCode is >= 200 and < 300 && s.ContentFree(crb), "created, content-free");
            var tmpId = (string?)JsonNode.Parse(crb)?["id"];
            if (tmpId is not null)
            {
                var del = await Post(rc, rcsrf, $"/api/studio/documents/{tmpId}/delete", new { });
                Rec("POST /api/studio/documents/{id}/delete", "E1+E2", del.StatusCode, del.StatusCode == HttpStatusCode.OK && s.ContentFree(await del.Content.ReadAsStringAsync()), "deleted, content-free");
            }
            var nn = await Post(rc, rcsrf, "/api/studio/notes", new { text = "acceptance note", ref_doc = s.Statute, ref_copy = s.ShaS[..12], ref_page = 1 });
            var nnb = await nn.Content.ReadAsStringAsync();
            Rec("POST /api/studio/notes", "E2", nn.StatusCode, nn.StatusCode == HttpStatusCode.Created && s.ContentFree(nnb), "note stored, response content-free");
            if ((string?)JsonNode.Parse(nnb)?["id"] is { } nid)
            {
                var nd = await Post(rc, rcsrf, $"/api/studio/notes/{nid}/delete", new { });
                Rec("POST /api/studio/notes/{id}/delete", "E2", nd.StatusCode, nd.StatusCode == HttpStatusCode.OK && s.ContentFree(await nd.Content.ReadAsStringAsync()), "deleted, content-free");
            }
        }

        // ---- administrative views (Admin only)
        await Global("GET /api/admin/overview", ac, "/api/admin/overview");
        if (countsComparable)
        {
            var ov = JsonNode.Parse((await Get(ac, "/api/admin/overview")).body)!;
            Rec("GET /api/admin/overview", "E1+E2 counts", HttpStatusCode.OK, (int)ov["verified"]!["documents"]! == (int)s.Baseline["admin_verified_documents"]! - 2, $"{s.Baseline["admin_verified_documents"]} -> {ov["verified"]!["documents"]}");
        }
        {
            var (ust, ubody) = await Get(rc, "/api/admin/overview");
            Rec("GET /api/admin/overview", "non-admin", ust, ust == HttpStatusCode.Forbidden && s.ContentFree(ubody), "a User is refused (admin-only)");
        }
        await Withheld("GET /api/admin/withdraw-scope", "E1", ac, $"/api/admin/withdraw-scope?doc_id={A}");
        await Withheld("GET /api/admin/withdraw-scope", "E2", ac, $"/api/admin/withdraw-scope?doc_id={S}");
        await Served("GET /api/admin/withdraw-scope", "control", ac, $"/api/admin/withdraw-scope?doc_id={L}");
        foreach (var (subject, d) in new[] { ("E1", s.DocA), ("E2", s.Statute) })
        {
            var re = await Post(ac, acsrf, "/api/admin/reinstate", new { doc_id = d, reason = "acceptance: reinstatement attempt of an excluded copy" });
            Rec("POST /api/admin/reinstate", subject, re.StatusCode, re.StatusCode == HttpStatusCode.NotFound && s.ContentFree(await re.Content.ReadAsStringAsync()), "a local reinstatement never overrides the signed exclusion");
        }
        {
            var wd = await Post(ac, acsrf, "/api/admin/withdraw", new { doc_id = s.DocA, reason = "acceptance: local withdrawal of an excluded copy" });
            var wb = await wd.Content.ReadAsStringAsync();
            Rec("POST /api/admin/withdraw", "E1", wd.StatusCode, (int)wd.StatusCode < 500 && !wb.Contains(s.Statute) && !wb.Contains(s.ShaS), "protective action; names only what the Admin asked about");
        }
        {
            var (ast, abody) = await Get(ac, "/api/admin/audit");
            Rec("GET /api/admin/audit", "E1+E2", ast, ast == HttpStatusCode.OK && s.ContentFree(abody), "audit rows naming an excluded copy lose object and detail");
        }
        // ---- content-free routes
        foreach (var (route, url) in new[] { ("GET /health", "/health"), ("GET /api/session", "/api/session"), ("GET /api/policy", "/api/policy") })
            await Global(route, rc, url, "content-free");
        await Global("GET /api/admin/accounts", ac, "/api/admin/accounts", "content-free");
        {
            var (dst, dbody) = await Get(rc, "/api/diag/memory");
            Rec("GET /api/diag/memory", "content-free", dst, (dst == HttpStatusCode.OK || dst == HttpStatusCode.NotFound) && s.ContentFree(dbody), "diagnostics carry no document content");
            var (fst, fbody) = await Get(rc, "/library/acceptance-spa-path");
            Rec(ActivationRouteInventory.Fallback, "content-free", fst, (int)fst < 500 && s.ContentFree(fbody), "SPA shell carries no document content");
            var un = await Post(ac, acsrf, "/api/admin/unlock", new { username = "reader", reason = "acceptance" });
            Rec("POST /api/admin/unlock", "content-free", un.StatusCode, (int)un.StatusCode < 500 && s.ContentFree(await un.Content.ReadAsStringAsync()), "content-free");
            var (lc, lcsrf) = await Login(web, "reader");
            Rec("POST /api/login", "content-free", HttpStatusCode.OK, true, "login succeeded (no document content)");
            var lo = await Post(lc, lcsrf, "/api/logout", new { });
            Rec("POST /api/logout", "content-free", lo.StatusCode, (int)lo.StatusCode < 400 && s.ContentFree(await lo.Content.ReadAsStringAsync()), "content-free");
        }
        // ---- V3 item 7 research routes: the OFF contract on the journeys' webs, the ON contract under ResearchOnPhase
        await ResearchRoutes(web, s, rc, rcsrf, ac, Rec);
        // ---- R1 routes: the AI research agent (OFF contract on the journeys' webs, ON under ResearchOnPhase) and user feedback
        await AgentAndFeedbackRoutes(web, s, rc, rcsrf, ac, acsrf, Rec);
        // ---- R1.1 reading pages: provision view and Manual reader (OFF on the journeys' webs, ON under ResearchOnPhase)
        await ReadingRoutes(web, s, rc, ac, Rec);
        // ---- coverage proof: every route of the S3-D inventory was exercised in this sweep
        var missing = ActivationRouteInventory.Routes.Keys.Where(k => !swept.Contains(k) && !(row[k] is JsonObject)).Order(StringComparer.Ordinal).ToList();
        row["_coverage"] = new JsonObject { ["inventory_routes"] = ActivationRouteInventory.Routes.Count, ["exercised"] = swept.Count, ["missing"] = new JsonArray(missing.Select(m => (JsonNode)m).ToArray()) };
        check($"acc_surface_inventory_fully_covered {label}", missing.Count == 0, string.Join(", ", missing));
    }

    // ============================================================================================ live swap
    /// Runs `transition` (a journal transition through the activation CLI, participant = this web) while 4 reader
    /// loops run and one request is paused across the swap. Records consistency evidence.
    public static async Task<JsonObject> SwapWithReaders(Cp1Web web, string pauseDir, string label, string from, string to,
                                                         Func<(int code, JsonObject o)> transition, string journalPath, Action<string, bool, string?> check)
    {
        var (rc, _) = await Login(web, "reader");
        var token = $"acc-{label}-{Guid.NewGuid():N}"[..30];
        var inflight = new HttpRequestMessage(HttpMethod.Get, "/api/library");
        inflight.Headers.Add("X-Mimamsa-Test-Pause", token);
        var inflightTask = rc.SendAsync(inflight);
        for (int i = 0; i < 300 && !File.Exists(Path.Combine(pauseDir, token + ".paused")); i++) await Task.Delay(50);
        check($"acc_swap_{label}_inflight_paused_on_{from}", File.Exists(Path.Combine(pauseDir, token + ".paused")), null);
        var stop = new CancellationTokenSource();
        var obs = new ConcurrentBag<(string url, HttpStatusCode st, string gen, string? rel, string? state)>();
        var loops = Enumerable.Range(0, 4).Select(i => Task.Run(async () =>
        {
            var urls = new[] { "/api/session", "/api/library", "/api/search?q=" + E(Query), "/api/statutes" };
            int k = i;
            while (!stop.IsCancellationRequested)
            {
                var url = urls[k++ % urls.Length];
                try
                {
                    var resp = await rc.GetAsync(url);
                    JsonNode? body = null;
                    try { body = JsonNode.Parse(await resp.Content.ReadAsStringAsync()); } catch (System.Text.Json.JsonException) { }
                    string? rel = url.StartsWith("/api/search") ? (string?)body?["run"]?["release_id"] : url is "/api/session" or "/api/library" ? (string?)body?["release"]?["release_id"] : null;
                    obs.Add((url, resp.StatusCode, Gen(resp), rel, (string?)body?["state"]));
                }
                catch (HttpRequestException) { obs.Add((url, (HttpStatusCode)0, "", null, "transport")); }
            }
        })).ToList();
        await Task.Delay(400);
        var sw = Stopwatch.StartNew();
        var (code, o) = await Task.Run(transition);
        var switchMs = sw.ElapsedMilliseconds;
        await Task.Delay(400);
        stop.Cancel();
        await Task.WhenAll(loops);
        var after = await rc.GetAsync("/api/session");
        check($"acc_swap_{label}_transition_ok_in_process", code == 0 && Gen(after) == to, $"{code} {o.ToJsonString()[..Math.Min(300, o.ToJsonString().Length)]} gen={Gen(after)}");
        File.WriteAllText(Path.Combine(pauseDir, token + ".release"), "go");
        var ir = await inflightTask;
        var ib = JsonNode.Parse(await ir.Content.ReadAsStringAsync());
        check($"acc_swap_{label}_inflight_answered_wholly_from_{from}", ir.StatusCode == HttpStatusCode.OK && Gen(ir) == from && (string?)ib?["release"]?["release_id"] == from,
              $"{(int)ir.StatusCode} {Gen(ir)} {(string?)ib?["release"]?["release_id"]}");
        var all = obs.ToList();
        var ok = all.Where(x => x.st == HttpStatusCode.OK).ToList();
        var mixed = ok.Where(x => x.rel is not null && x.rel != x.gen).ToList();
        bool statusesOk = all.All(x => x.st == HttpStatusCode.OK || (x.st == HttpStatusCode.ServiceUnavailable && x.state == "activation_not_serving"));
        check($"acc_swap_{label}_request_level_consistency", all.Count > 10 && mixed.Count == 0 && statusesOk && ok.Any(x => x.gen == from || x.gen == to),
              $"{all.Count} responses, {ok.Count} ok ({ok.Count(x => x.gen == from)} {from}, {ok.Count(x => x.gen == to)} {to}), {mixed.Count} mixed, 503 {all.Count(x => x.st == HttpStatusCode.ServiceUnavailable)}");
        var j = ActivationJournal.Read(journalPath);
        var txn = j.Transactions.Last();
        check($"acc_swap_{label}_journal_decided_and_open", j.Has(txn, "DECIDED") && j.Has(txn, "OPEN") && (j.Begin(txn).To == to), string.Join(",", j.Steps(txn)));
        for (int i = 0; i < 100 && !web.Logged("previous generation released"); i++) await Task.Delay(50);
        return new JsonObject
        {
            ["from"] = from, ["to"] = to, ["responses"] = all.Count, ["ok"] = ok.Count, ["ok_from"] = ok.Count(x => x.gen == from), ["ok_to"] = ok.Count(x => x.gen == to),
            ["not_serving_503"] = all.Count(x => x.st == HttpStatusCode.ServiceUnavailable), ["mixed"] = mixed.Count, ["transition_ms"] = switchMs,
            ["journal_steps"] = new JsonArray(j.Steps(txn).Select(x => (JsonNode)x).ToArray()), ["old_released_logged"] = web.Logged("previous generation released"),
        };
    }

    // ============================================================================================ vectors (B04/B10, SG)
    /// Vector-pack adoption and refusals over the journey's own staged generation `gen` of `siteRoot` (copied into an
    /// isolated scratch activation site, so the journey's site is not changed). Deterministic stand-in model
    /// (HashEmbedder): the real multilingual-e5-small path is S3-B's C16S3bRealModelTests (local).
    public static JsonObject VectorPhase(string siteRoot, string gen, string label, Action<string, bool, string?> check)
    {
        var ev = new JsonObject();
        var refusals = new JsonObject();
        ev["refusals"] = refusals;
        var site = new FixtureSite("acc-vec", ["L1", gen], "L1", null, new Dictionary<string, (bool, string[])>(), lexicalOnly: ["L1"]);
        var relBase = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            void Copy(string sub)
            {
                var src = Path.Combine(siteRoot, sub);
                if (!Directory.Exists(src)) return;
                foreach (var f in Directory.GetFiles(src, "*", SearchOption.AllDirectories))
                {
                    var dst = Path.Combine(site.Root, sub, Path.GetRelativePath(src, f));
                    if (File.Exists(dst)) continue;
                    Directory.CreateDirectory(Path.GetDirectoryName(dst)!);
                    File.Copy(f, dst);
                    File.SetAttributes(dst, FileAttributes.Normal);
                }
            }
            Copy(Path.Combine("generations", gen));
            Copy("vault");
            foreach (var f in Directory.GetFiles(siteRoot)) { var dst = Path.Combine(site.Root, Path.GetFileName(f)); if (!File.Exists(dst) && Path.GetFileName(f) != "ACTIVE") File.Copy(f, dst); }
            var sw = Stopwatch.StartNew();
            var g = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, gen, includeLocallyExcluded: true);
            var ix = SearchIndex.Build(g);
            var key = new DevRegisterKey();
            var trust = TrustList.Parse(DevRegisterKey.TrustList((key, ["model"], false)));
            var today = DateOnly.FromDateTime(DateTime.UtcNow);
            var good = ModelReleaseBuilder.Write(Path.Combine(relBase, "ok"), "M-acc-ok", [g], key.Sign);
            var rep = ModelStaging.VerifyAndStage(site.Layout, good, trust, false, today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            check($"acc_vectors_{label}_intelligence_release_verified_and_staged", rep.Ok && rep.VectorsFor.Contains(gen), $"ok={rep.Ok} vectors_for=[{string.Join(",", rep.VectorsFor)}] gen={gen} g={g.GenerationId} issues={string.Join("; ", rep.Issues)} ev={rep.Evidence.ToJsonString()[..Math.Min(400, rep.Evidence.ToJsonString().Length)]}");
            ev["staging_ms"] = sw.ElapsedMilliseconds;
            ev["vector_pack_checks"] = rep.Evidence["vector_packs"]?[0]?["evidence"]?["checks"]?.DeepClone();
            var qe = VerifiedVectors.QueryEmbedding.Default;
            var emb = new HashEmbedder(ModelReleaseBuilder.ModelSha);
            sw.Restart();
            var r = VerifiedVectors.Load(site.Root, g, ix, emb, "acc", qe);
            ev["load_ms"] = sw.ElapsedMilliseconds;
            check($"acc_vectors_{label}_from_verified_pack_zero_passage_embeds", r.Scorer is not null && emb.Calls == 0 && r.Scorer.Embedded == 0 && r.Scorer.Count == ix.Passages.Count,
                  $"{r.Reason}; calls {emb.Calls}; passages {ix.Passages.Count}");
            var top = r.Scorer?.TopK(Query, 5) ?? [];
            check($"acc_vectors_{label}_only_the_query_is_embedded", top.Count > 0 && emb.Calls == 1, $"calls {emb.Calls}");
            ev["passages"] = ix.Passages.Count; ev["passage_embeds_on_site"] = 0; ev["query_embeds"] = emb.Calls;
            // owner decision "Narrow the check": the left boundary counts only the passage-index call, not V3 S1's
            // ProvisionDenseIndex.Build( (its own key below); still exactly one, on the default-mode (activation off) path
            var programSrc = File.ReadAllText(TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Program.cs"));
            ev["program_one_densebuild_default_path_only"] = System.Text.RegularExpressions.Regex.Matches(programSrc, @"(?<![A-Za-z0-9_])DenseIndex\.Build\(").Count == 1;
            ev["program_one_provision_densebuild_activation_off_only"] = programSrc.Split("ProvisionDenseIndex.Build(").Length - 1 == 1
                && programSrc.Contains("VerifiedVectors.RefuseProvisionSiteEmbedding(activationConf", StringComparison.Ordinal);

            // ---- serving-time refusals: lexical-only, never a silent mismatch, never a passage embed
            void Serve(string id, string klass, IPassageEmbedder e, VerifiedVectors.QueryEmbedding q, string expect)
            {
                var res = VerifiedVectors.Load(site.Root, g, ix, e, "acc", q);
                int calls = e is HashEmbedder h ? h.Calls : -1;
                bool ok = res.Scorer is null && res.Reason.Contains(expect, StringComparison.Ordinal) && calls == 0;
                refusals[id] = new JsonObject { ["class"] = klass, ["stage"] = "serving (VerifiedVectors.Load)", ["outcome"] = res.Scorer is null ? "lexical-only" : "SERVED", ["reason"] = res.Reason, ["expected"] = expect, ["refused"] = ok };
                check($"acc_vectors_{label}_refused {id}", ok, res.Reason);
            }
            Serve("serve_wrong_model", "incompatible", new HashEmbedder(S3b.ModelB), qe, "no verified vector pack for this generation and model");
            Serve("serve_wrong_dimension", "incompatible", new HashEmbedder(ModelReleaseBuilder.ModelSha, 16), qe, "model and pack mismatch");
            Serve("serve_wrong_pooling", "incompatible", new HashEmbedder(ModelReleaseBuilder.ModelSha), qe with { Pooling = "cls" }, VerifiedVectors.QueryParamsMismatch);
            Serve("serve_wrong_query_prefix", "incompatible", new HashEmbedder(ModelReleaseBuilder.ModelSha), qe with { QueryPrefix = "" }, VerifiedVectors.QueryParamsMismatch);
            Serve("serve_wrong_passage_prefix", "incompatible", new HashEmbedder(ModelReleaseBuilder.ModelSha), qe with { PassagePrefix = "" }, VerifiedVectors.QueryParamsMismatch);
            Serve("serve_wrong_passage_context", "incompatible", new HashEmbedder(ModelReleaseBuilder.ModelSha), qe with { PassageContext = "title" }, VerifiedVectors.QueryParamsMismatch);
            var packPath = Path.Combine(site.Layout.ModelsDir, "M-acc-ok", "vectors", gen + ".mimvec");
            var orig = File.ReadAllBytes(packPath);
            var flipped = (byte[])orig.Clone(); flipped[orig.Length / 2] ^= 1;
            File.WriteAllBytes(packPath, flipped);
            Serve("serve_tampered_pack_after_staging", "tampered", new HashEmbedder(ModelReleaseBuilder.ModelSha), qe, "trailer");
            File.Delete(packPath);
            Serve("serve_missing_pack_after_staging", "incomplete", new HashEmbedder(ModelReleaseBuilder.ModelSha), qe, "pack missing");
            File.WriteAllBytes(packPath, orig);
            check($"acc_vectors_{label}_restored_pack_verifies_again", VerifiedVectors.Load(site.Root, g, ix, new HashEmbedder(ModelReleaseBuilder.ModelSha), "acc", qe).Scorer is not null, null);

            // ---- staging-time refusals of the intelligence release: nothing staged
            string Sha(byte[] b) => Convert.ToHexStringLower(SHA256.HashData(b));
            void Stage(string id, string klass, string what, string dir, string expect, Func<string, IPassageEmbedder>? loader = null)
            {
                var mid = Path.GetFileName(dir);
                var rr = ModelStaging.VerifyAndStage(site.Layout, dir, trust, false, today, loader ?? ModelReleaseBuilder.TestLoader(), S3b.Contracts());
                var staged = new GenerationCatalog(site.Layout).Model("M-acc-" + mid) is not null;
                // "NOT_USED": the release stages but its pack matches no installed generation, so it gives no vectors (lexical-only)
                bool ok = expect == "NOT_USED" ? rr.Ok && !rr.VectorsFor.Contains(gen)
                                               : !rr.Ok && rr.Issues.Count > 0 && rr.Issues[0].StartsWith(expect, StringComparison.Ordinal) && !staged;
                refusals[id] = new JsonObject { ["class"] = klass, ["stage"] = "staging (ModelStaging.VerifyAndStage)", ["what"] = what, ["first_issue"] = rr.Issues.FirstOrDefault(), ["expected"] = expect, ["vectors_for_generation"] = rr.VectorsFor.Contains(gen), ["staged"] = staged, ["refused"] = ok };
                check($"acc_vectors_{label}_refused {id}", ok, string.Join("; ", rr.Issues.Take(2)));
            }
            string W(string id, IPassageEmbedder? packEmb = null, Action<string>? before = null, IEnumerable<GenerationStore>? gens = null) =>
                ModelReleaseBuilder.Write(Path.Combine(relBase, id), "M-acc-" + id, gens ?? [g], key.Sign, packEmbedder: packEmb, beforeSigning: before);
            var paramsRel = $"accelerators/vectors/g0/{ModelReleaseBuilder.ModelSha}.params.json";
            var packRel = $"accelerators/vectors/g0/{ModelReleaseBuilder.ModelSha}.mimvec";
            var t1 = W("tpack"); var pb = File.ReadAllBytes(Path.Combine(t1, packRel)); pb[pb.Length / 2] ^= 1; File.WriteAllBytes(Path.Combine(t1, packRel), pb);
            Stage("stage_tampered_vector_pack", "tampered", "one byte flipped in the .mimvec after signing", t1, "MODEL_INVENTORY");
            var t2 = W("tsig"); var sb = File.ReadAllBytes(Path.Combine(t2, "SHA256SUMS.sig")); sb[0] ^= 1; File.WriteAllBytes(Path.Combine(t2, "SHA256SUMS.sig"), sb);
            Stage("stage_tampered_signature", "tampered", "one byte flipped in SHA256SUMS.sig", t2, "MODEL_SIGNATURE");
            var t3 = W("mfile"); File.Delete(Path.Combine(t3, paramsRel));
            Stage("stage_missing_file", "incomplete", "the pack's params.json deleted after signing", t3, "MODEL_INVENTORY");
            Stage("stage_wrong_model", "incompatible", "pack keyed by another model inside this model's release (S4-08: the whole release is refused, no longer staged and silently unused)", W("wmodel", new HashEmbedder(S3b.ModelB)), ModelStaging.PackModelMismatch);
            Stage("stage_wrong_vectors", "incompatible", "vectors of another model labelled with this model (keys match, vectors differ)", W("wvec", new HashEmbedder(ModelReleaseBuilder.ModelSha, 8, noise: 1.0)), "MODEL_VECTOR_PACK");
            Stage("stage_wrong_dimension", "incompatible", "pack of dimension 16 for an 8-dimension model", W("wdim", new HashEmbedder(ModelReleaseBuilder.ModelSha, 16)), ModelStaging.PackModelMismatch);
            Stage("stage_wrong_pooling", "incompatible", "params.json records pooling 'cls' (validly signed)", W("wpool", before: dir =>
            {
                var pp = Path.Combine(dir, paramsRel.Replace('/', Path.DirectorySeparatorChar));
                var o = JsonNode.Parse(File.ReadAllText(pp))!.AsObject(); o["pooling"] = "cls";
                var b = Encoding.UTF8.GetBytes(o.ToJsonString()); File.WriteAllBytes(pp, b);
                var km = Path.Combine(dir, "KNOWLEDGE_RELEASE.json"); var m = JsonNode.Parse(File.ReadAllText(km))!.AsObject();
                foreach (var c in m["components"]!.AsArray()) foreach (var f in c!["files"]!.AsArray()) if ((string?)f!["path"] == paramsRel) f["sha256"] = Sha(b);
                File.WriteAllText(km, m.ToJsonString());
            }), ModelStaging.PackModelMismatch);
            Stage("stage_model_self_test_mismatch", "incompatible", "the installed model file is not the pinned one", W("self"), "MODEL_SELFTEST", _ => new HashEmbedder(S3b.ModelB));
            // a release that ships NO vector pack for the generation: staged, but the generation has no verified vectors
            var nov = W("novec", gens: []);
            var rn = ModelStaging.VerifyAndStage(site.Layout, nov, trust, false, today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            refusals["missing_component_vector_pack"] = new JsonObject { ["class"] = "incomplete", ["stage"] = "staging + serving", ["what"] = "intelligence release without a VECTOR_PACK for the generation",
                                                                        ["staged"] = rn.Ok, ["vectors_for"] = new JsonArray(rn.VectorsFor.Select(x => (JsonNode)x).ToArray()), ["refused"] = rn.Ok && !rn.VectorsFor.Contains(gen) };
            check($"acc_vectors_{label}_missing_component_gives_no_vectors_for_generation", rn.Ok && !rn.VectorsFor.Contains(gen), string.Join("; ", rn.Issues));
        }
        finally
        {
            S3b.Delete(relBase);
            site.Dispose();
        }
        return ev;
    }

    // ============================================================================================ importer refusals
    public static JsonObject ImporterRefusals(string path, string label, Action<string, bool, string?> check)
    {
        var o = JsonNode.Parse(File.ReadAllText(path))!.AsObject();
        foreach (var row in o["rows"]!.AsArray())
        {
            var id = (string)row!["id"]!;
            if ((string?)row["class"] == "baseline") { check($"acc_importer_{label}_{id}_accepted", (bool?)row["accepted"] == true, row["result"]?.ToJsonString()); continue; }
            check($"acc_importer_{label}_refused {id}", (bool?)row["refused"] == true, row["result"]?.ToJsonString());
        }
        return o;
    }
}

public partial class S3cRestoreJourneyTests
{
    /// REAL-SAMPLE acceptance: the real 290-document kbuild build (S3-A, development-signed) imported by the streaming
    /// importer, staged with the production `stage` command (B03 rows, B04 text store and lexical index, outcome rule),
    /// activated through the journal, served with both exclusion kinds on every surface, and the vector phase over the
    /// staged real generation. Runs only when app/b1/build/c16_s3_acceptance.py real-sample points
    /// MIMAMSA_S3ACC_REAL_CONTEXT at it (local host; real data never enters CI or git).
    [Fact]
    public async Task S3AcceptanceRealSample()
    {
        var ctxPath = Environment.GetEnvironmentVariable("MIMAMSA_S3ACC_REAL_CONTEXT");
        if (string.IsNullOrEmpty(ctxPath)) return;
        var ctx = Obj(ctxPath);
        string S(string k) => (string)ctx[k]!;
        string work = S("work");
        var rel = ctx["releases"]!["R"]!;
        string id = (string)rel["release_id"]!;
        var checks = new JsonObject();
        var timings = new JsonObject();
        void Check(string name, bool ok, string? detail = null)
        {
            checks[name] = detail is null ? ok : new JsonObject { ["ok"] = ok, ["detail"] = detail.Length > 600 ? detail[..600] : detail };
            Assert.True(ok, name + (detail is null ? "" : ": " + detail));
        }
        // C16 MKR-1: the driver may name the evidence level (e.g. FULL-CORPUS); the journey itself is scale-independent
        string level = (string?)ctx["acceptance_level"] ?? "REAL-SAMPLE: real 290-document build (development-signed, S3-A); local host only; not full-corpus";
        var results = new JsonObject { ["acceptance_level"] = level, ["checks"] = checks, ["timings_ms"] = timings };
        var r = S3cPg.Rand();
        string prefix = $"c16s3c_acc{r}_", db = prefix + "real";
        var roles = SiteRoles.For(prefix);
        var cfg = S3cDirs.Config(Path.Combine(work, "site"), db: db, prefix: prefix);
        var cf = Path.Combine(work, "install.json");
        File.WriteAllBytes(cf, cfg.SourceBytes);
        string secrets = Path.Combine(work, "secrets");
        string Env(string label, string value) { var n = $"S3ACC_R_{label}_{r}".ToUpperInvariant(); Environment.SetEnvironmentVariable(n, value); return n; }
        var adminEnv = Env("admin", S3cPg.AdminDsn("postgres"));
        var ownerEnv = Env("owner", S3cPg.OwnerDsn("postgres"));
        (int code, JsonObject o) Cli(params string[] args)
        {
            var sw = new StringWriter();
            int c = InstallCli.Commands.Contains(args[0]) ? InstallCli.Run(args, sw) : ActivationCli.Run(args, sw);
            var last = sw.ToString().Trim().Split('\n').Last(l => l.TrimStart().StartsWith('{'));
            return (c, JsonNode.Parse(last)!.AsObject());
        }
        (int code, string output) Py(params string[] args)
        {
            var psi = new ProcessStartInfo(S("python")) { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
            foreach (var a in new[] { "-I", S("driver") }.Concat(args)) psi.ArgumentList.Add(a);
            using var p = Process.Start(psi)!;
            var o = p.StandardOutput.ReadToEndAsync(); var e = p.StandardError.ReadToEndAsync();
            p.WaitForExit();
            return (p.ExitCode, o.Result + e.Result);
        }
        Cp1Web? web = null;
        var pauseDir = Path.Combine(work, "pause");
        try
        {
            var sw = Stopwatch.StartNew();
            var (code, o) = Cli("install-layout", "--config", cf, "--payload", $"R=import={(string)rel["bundle"]!}");
            Check("real_install_layout_with_measured_preflight", code == 0 && (string?)o["record"]!["preflight"]!["result"] == "PASS", o.ToJsonString());
            (code, o) = Cli("db-setup", "--config", cf, "--admin-env", adminEnv, "--owner-env", ownerEnv, "--secrets", secrets, "--create-db");
            Check("real_db_setup_hardened_probe_matrix", code == 0 && (bool)o["probe"]!["all_ok"]!, o.ToJsonString());
            timings["install"] = sw.ElapsedMilliseconds;
            var site = cfg.Site;
            var (pc, po) = Py("setup-site", "--site", site.Root);
            Check("real_signed_exclusion_channel", pc == 0, po);
            Directory.CreateDirectory(Path.GetDirectoryName(site.ChannelKeyPath)!);
            File.WriteAllBytes(site.ChannelKeyPath, RandomNumberGenerator.GetBytes(32)); if (!File.Exists(Mimamsa.Core.Activation.SiteKind.PathOf(site))) File.WriteAllText(Mimamsa.Core.Activation.SiteKind.PathOf(site), "development\n");   // as an installer leaves it
            (code, o) = Cli("release-check", "--dir", (string)rel["bundle"]!);
            Check("real_release_media_path_safe", code == 0, o.ToJsonString());
            sw.Restart();
            (pc, po) = Py("import", "--site", site.Root, "--release", "R", "--context", ctxPath);
            timings["streaming_import"] = sw.ElapsedMilliseconds;
            Check("real_b01_streaming_import_signature_sums_digests_verified", pc == 0, po);
            Environment.SetEnvironmentVariable(ownerEnv, S3cPg.OwnerDsn(db));
            var loader = Env("loader", S3cPg.RoleDsn(db, roles.Loader, File.ReadAllText(Path.Combine(secrets, roles.Loader + ".pw")).Trim()));
            sw.Restart();
            (code, o) = Cli("stage", "--config", cf, "--generation", id, "--pg-env", ownerEnv, "--loader-env", loader, "--contracts", S("contracts"), "--development");
            timings["stage"] = sw.ElapsedMilliseconds;
            var inputs = o["inputs"]?.AsObject() ?? new JsonObject();
            Check("real_stage_b03_rows_b04_components_outcome", code == 0 && (bool)o["staged"]! && (string?)inputs["KNOWLEDGE_ROWS"] == "VERIFIED" && (string?)inputs["LEXICAL_INDEX"] == "VERIFIED"
                  && (string?)inputs["TEXT_STORE"] == "VERIFIED" && (string?)inputs["GRAPH"] == "VERIFIED" && (string?)o["outcome"]!["result"] == "ACTIVE_DEGRADED", o.ToJsonString());
            results["stage"] = o.DeepClone();
            Check("real_staging_marker_bound_and_valid", new GenerationCatalog(site).MarkerProblem(id, full: true) is null, null);
            (code, o) = Cli("init", "--site", site.Root, "--knowledge", id, "--development");
            Check("real_journal_init", code == 0, o.ToJsonString());
            var env = new Dictionary<string, string>
            {
                ["Mimamsa__Site"] = site.Root, ["Mimamsa__Db"] = new NpgsqlConnectionStringBuilder(S3cPg.OwnerDsn(db)) { MaxPoolSize = 8 }.ConnectionString,
                ["Mimamsa__Test__Enabled"] = "true", ["Mimamsa__Test__Users__0"] = "reader:User:reader-password-1", ["Mimamsa__RestrictedRegister"] = S("register"),
                ["Mimamsa__Activation__Enabled"] = "true", ["Mimamsa__Activation__RepeatedLiveSwitching"] = "UNQUALIFIED_ENABLED", ["Mimamsa__Activation__DevelopmentTrust"] = "true", ["Mimamsa__Activation__Pipe"] = "mimamsa-s3acc-real-" + r,
                ["Mimamsa__Activation__KeyFile"] = site.ChannelKeyPath, ["Mimamsa__Text__Store"] = "disk", ["Mimamsa__Text__Dir"] = Path.Combine(cfg.Root("text_store"), "web"),
                ["Mimamsa__Search__Engine"] = "disk", ["Mimamsa__Search__IndexDir"] = Path.Combine(cfg.Root("search_index"), "web"),
            };
            S3Acc.AddWebEnv(env, pauseDir);
            sw.Restart();
            web = await Cp1Web.StartAsync(env);
            timings["web_start"] = sw.ElapsedMilliseconds;
            Check("real_web_adopted_shipped_lexical_index_b04", web.Logged($"search index: adopted the shipped index for {id}"), string.Join("\n", web.LogSnapshot().Where(l => l.Contains("search index") || l.Contains("text store")).Take(5)));
            Check("real_route_inventory_startup_self_check", web.Logged("route inventory complete"), null);
            // subjects: a served judgment (E1 doc id), a served statute (E2 copy hash), another served judgment (control)
            var gdir = Path.Combine(site.GenerationsDir, id);
            var served = JsonNode.Parse(File.ReadAllText(Path.Combine(gdir, "generation.json")))!["servable"]!["documents"]!.AsArray().Select(x => (string)x!).ToHashSet();
            var docs = File.ReadLines(Path.Combine(gdir, "records", "documents.jsonl")).Where(l => l.Trim().Length > 0).Select(l => JsonNode.Parse(l)!.AsObject())
                           .Where(d => served.Contains((string)d["doc_id"]!)).OrderBy(d => (string)d["doc_id"]!, StringComparer.Ordinal).ToList();
            var rc0 = await web.LoginAsync("reader");
            async Task<bool> Pdf(string d) => (await rc0.GetAsync($"/api/v2/documents/{Uri.EscapeDataString(d)}/pdf-meta")).StatusCode == HttpStatusCode.OK
                                             && (await rc0.GetAsync($"/api/documents/{Uri.EscapeDataString(d)}/relations")).StatusCode == HttpStatusCode.OK;
            JsonObject? Pick(Func<JsonObject, bool> f, params string[] not) => docs.FirstOrDefault(d => f(d) && !not.Contains((string)d["doc_id"]!));
            var judgments = docs.Where(d => (string?)d["doc_type"] == "judgment").ToList();
            JsonObject? a = null, l = null;
            foreach (var d in judgments) if (await Pdf((string)d["doc_id"]!)) { if (a is null) a = d; else { l = d; break; } }
            var st = Pick(d => (string?)d["doc_type"] == "act");
            Check("real_subjects_found", a is not null && l is not null && st is not null, null);
            string docA = (string)a!["doc_id"]!, statute = (string)st!["doc_id"]!, legacy = (string)l!["doc_id"]!;
            string shaA = (string)a["source_copy"]!["sha256"]!, shaL = (string)l["source_copy"]!["sha256"]!;
            var shaS = (string)JsonNode.Parse(await rc0.GetStringAsync($"/api/documents/{Uri.EscapeDataString(statute)}/text"))!["copy_sha256"]!;
            results["subjects"] = new JsonObject { ["e1_doc_id"] = docA, ["e2_statute"] = statute, ["control"] = legacy };
            sw.Restart();
            var subj = await S3Acc.CaptureBaseline(web, docA, shaA, statute, shaS, legacy, shaL, (string?)st["title"], Check, "real", docs.Select(d => (string)d["doc_id"]!));
            timings["baseline"] = sw.ElapsedMilliseconds;
            results["baseline_subjects"] = subj.Baseline["subjects"]!.DeepClone();
            // E1 (doc id) and E2 (copy hash) through the activation guard and the signed channel
            var reader = ActivationCli.Reader(site, production: false);
            foreach (var what in new[] { new[] { "--doc", docA }, new[] { "--sha", shaS } })
            {
                var seq = reader.Read().Sequence!.Value + 1;
                ActivationEngine.AcceptExclusion(site, new SiteInspector(site, reader), () =>
                {
                    var (c, outp) = Py(["exclude", "--site", site.Root, "--sequence", seq.ToString(), .. what]);
                    if (c != 0) throw new InvalidOperationException("exclusion append failed: " + outp);
                });
            }
            Check("real_exclusions_e1_e2_accepted", reader.Read().Sequence >= 3, null);
            var matrix = new JsonObject();
            sw.Restart();
            await S3Acc.SurfaceMatrix(web, "real", subj, Check, matrix);
            timings["surface_matrix"] = sw.ElapsedMilliseconds;
            await web.DisposeAsync(); web = null;
            // V3 successor: the research routes under the ON contract, on one web over the same site
            sw.Restart();
            var researchCandidates = judgments.Select(d => ((string)d["doc_id"]!, (string)d["source_copy"]!["sha256"]!)).Take(50).ToList();
            await S3Acc.ResearchOnPhase(new Dictionary<string, string>(env), e => Cp1Web.StartAsync(e), "real-research-on", subj, researchCandidates, Check, matrix);
            timings["research_on_phase"] = sw.ElapsedMilliseconds;
            results["surface_matrix"] = matrix;
            sw.Restart();
            results["vectors"] = S3Acc.VectorPhase(site.Root, id, "real", Check);
            timings["vector_phase"] = sw.ElapsedMilliseconds;
            File.WriteAllText(S("results"), results.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
        }
        finally
        {
            if (web is not null) await web.DisposeAsync();
            if (!File.Exists(S("results"))) File.WriteAllText(S("results"), results.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
            NpgsqlConnection.ClearAllPools();
            try { await S3cPg.DropDbAsync(db); } catch (Exception e) { Console.Error.WriteLine($"acc cleanup db: {e.GetType().Name}"); }
            foreach (var role in roles.All) try { await S3cPg.DropRoleAsync(role); } catch (Exception e) { Console.Error.WriteLine($"acc cleanup role: {e.GetType().Name}"); }
        }
    }
}
