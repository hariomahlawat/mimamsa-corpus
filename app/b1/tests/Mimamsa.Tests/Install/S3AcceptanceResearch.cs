// V3 successor (owner directive 2026-12-14, item 1): the four V3 item 7 research routes in the S3 acceptance surface
// sweep. Before this, ActivationRouteInventory listed them (d96bb4be) but SurfaceMatrix never exercised them, so every
// acceptance journey stopped at acc_surface_inventory_fully_covered. Nothing here is a new disclosure policy: every
// expectation is the existing research disclosure contract (Api.Research.cs) as V3ResearchAppIntegrationTests already
// asserts it, applied to the journey's own subjects (E1 doc id, E2 copy hash, a served control) on the journey's site:
//   * research OFF (the journeys' normal webs): no research route exists, 404 for anonymous, User and Admin alike, and
//     the session carries no research capability;
//   * research ON (ResearchOnPhase: one extra web on the same site and database with synthetic research inputs bound
//     to the journey's documents): anonymous 401; Admin and User receive byte-identical responses; research states
//     only for a visible, bound copy (CANDIDATE / INSUFFICIENT_INFORMATION, never legally validated); excluded copies
//     answer exactly as an unknown document and are absent from the status; the treatment feed is HELD with no item;
//     MIML locators only (allowlisted keys, no text, the access matrix's serving decision, withdrawn renditions absent);
//     a local withdrawal removes the research state at once and a reinstatement restores it; no route is writable; the
//     synthetic private store's canary text and path appear in no response or log line.
// Synthetic research inputs only, written under the system temp directory (outside any Git or served tree) and deleted
// afterwards: provision rows are copies of committed C2 records re-pointed at the journey's documents; the locator
// records are the committed C4 metadata (no manual wording) with three publication modes recorded.
using System.Net;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Research;
using Mimamsa.Web;

namespace Mimamsa.Tests.Install;

/// The synthetic research inputs of one ON phase, bound to the journey's documents.
public sealed class ResearchAcc
{
    public required string Dir, EvidenceSha, Store, TextAllUsersRendition, TextAdminRendition, WithdrawnRendition;
    /// visible documents besides the subjects: bound to another copy, never bound, and bound then withdrawn locally
    public required string Mismatch, Unbound, Withdraw;
    public required int RenditionsServed;
    public required Dictionary<string, string> Settings;

    /// The canary words, the store path and its folder name, and a C4 field the locator DTO does not carry.
    public bool Clean(string s) => !s.Contains("vorquil", StringComparison.Ordinal) && !s.Contains("garroway", StringComparison.Ordinal)
                                   && !s.Contains(Store, StringComparison.OrdinalIgnoreCase) && !s.Contains("private-miml-store", StringComparison.OrdinalIgnoreCase)
                                   && !s.Contains("MML 1.doc", StringComparison.Ordinal);
}

internal static partial class S3Acc
{
    const string RStatus = "GET /api/research/status", REvidence = "GET /api/research/evidence/{docId}",
                 RTreat = "GET /api/research/treatments", RMiml = "GET /api/research/miml/locators";
    const string UnknownDoc = "s3acc-no-such-document";

    // Response-field allowlists. Treatments and locators: exactly as V3ResearchAppIntegrationTests asserts. Status and
    // evidence: the fields Api.Research.cs emits (no response may carry a field outside these).
    static readonly string[] TreatKeys = ["notice", "reason", "state"];
    static readonly string[] LocatorKeys = ["derived_sha256", "document_authority", "format", "lines", "may_support_statement_of_law", "pages", "publication_mode",
                                            "rendition_id", "source_sha256", "text_available", "text_reason", "work_id"];
    static readonly string[] LocatorsTop = ["authority", "authority_label", "locators", "notice"];
    static readonly string[] StatusTop = ["auth_ledger_version", "authority", "authority_label", "evidence_states", "miml", "notice", "treatments"];
    static readonly string[] StatusEvidence = ["file_sha256", "instruments", "rules_version", "schema_version", "state"];
    static readonly string[] StatusInstrument = ["binding", "binding_text", "display_states", "doc_id", "provisions", "title"];
    static readonly string[] StatusMiml = ["notice", "renditions", "state", "text_path"];
    static readonly string[] EvidenceTop = ["authority", "authority_label", "copy_sha256", "doc_id", "file_sha256", "notice", "provisions", "title"];
    static readonly string[] ProvisionKeys = ["authority", "authority_label", "binding", "binding_text", "label", "legally_validated", "mapped_state", "mapped_state_text", "provision", "research"];

    static bool Within(JsonNode? o, string[] allowed) => o is JsonObject j && j.All(kv => allowed.Contains(kv.Key));
    static bool Exactly(JsonNode? o, string[] keys) => o is JsonObject j && j.Select(kv => kv.Key).Order(StringComparer.Ordinal).SequenceEqual(keys.Order(StringComparer.Ordinal));
    static JsonNode? TryParse(string body) { try { return JsonNode.Parse(body); } catch (System.Text.Json.JsonException) { return null; } }

    static HttpClient Anonymous(Cp1Web w) =>
        new(new HttpClientHandler { UseCookies = true, CookieContainer = new CookieContainer(), AllowAutoRedirect = false }) { BaseAddress = new Uri(w.Base) };

    /// Called by SurfaceMatrix: records every research route under the OFF or the ON contract, by what the session says.
    static async Task ResearchRoutes(Cp1Web web, AccSubjects s, HttpClient rc, string rcsrf, HttpClient ac, Action<string, string, HttpStatusCode, bool, string> rec)
    {
        var anon = Anonymous(web);
        async Task<(HttpStatusCode st, string body)> G(HttpClient c, string u) { var r = await c.GetAsync(u); return (r.StatusCode, await r.Content.ReadAsStringAsync()); }
        string A = E(s.DocA), S = E(s.Statute), L = E(s.Legacy);
        var (sst, sbody) = await G(rc, "/api/session");
        var session = TryParse(sbody);
        bool on = (bool?)session?["capabilities"]?["research_layer"] == true;
        var principals = new[] { ("anonymous", anon), ("User", rc), ("Admin", ac) };

        if (!on)
        {
            if (s.Research is not null) rec(RStatus, "ON expected", sst, false, "the journey configured the research layer but the session reports it OFF");
            rec(RStatus, "OFF session", sst, sst == HttpStatusCode.OK && !sbody.Contains("research_layer", StringComparison.Ordinal), "research OFF: the session carries no research capability");
            foreach (var (route, subject, url) in new[]
            {
                (RStatus, "", "/api/research/status"),
                (REvidence, " control", $"/api/research/evidence/{L}"), (REvidence, " control provision", $"/api/research/evidence/{L}?provision=s.1"),
                (REvidence, " E1", $"/api/research/evidence/{A}"), (REvidence, " E2", $"/api/research/evidence/{S}"),
                (RTreat, "", "/api/research/treatments"), (RMiml, "", "/api/research/miml/locators"),
            })
                foreach (var (who, c) in principals)
                {
                    var (st, body) = await G(c, url);
                    rec(route, $"OFF {who}{subject}", st, st == HttpStatusCode.NotFound && s.ContentFree(body), "research OFF: the route does not exist (404, not 401) for every principal" + s.Leak(body));
                }
            return;
        }

        if (s.Research is not { } R) { rec(RStatus, "ON without a journey research fixture", sst, false, "research ON on a web the journey did not configure for it"); return; }
        // ---- anonymous: 401 on every research route
        foreach (var (route, url) in new[] { (RStatus, "/api/research/status"), (REvidence, $"/api/research/evidence/{L}"), (RTreat, "/api/research/treatments"), (RMiml, "/api/research/miml/locators") })
        {
            var (st, body) = await G(anon, url);
            rec(route, "ON anonymous", st, st == HttpStatusCode.Unauthorized && s.ContentFree(body) && R.Clean(body), "research ON: anonymous 401");
        }
        rec(RStatus, "ON session", sst, (bool?)session?["capabilities"]?["research_layer"] == true && (bool?)TryParse((await G(ac, "/api/session")).body)?["capabilities"]?["research_layer"] == true,
            "Admin and User sessions both carry the research capability");

        // ---- status
        {
            var (st, body) = await G(rc, "/api/research/status");
            var j = TryParse(body);
            var ev = j?["evidence_states"];
            var inst = ev?["instruments"]?.AsArray().ToDictionary(i => (string)i!["doc_id"]!, i => (string?)i!["binding"]) ?? [];
            bool shape = Exactly(j, StatusTop) && Within(ev, StatusEvidence) && Within(j?["miml"], StatusMiml) && Exactly(j?["treatments"], TreatKeys)
                         && (ev?["instruments"]?.AsArray().All(i => Within(i, StatusInstrument)) ?? false);
            bool ok = st == HttpStatusCode.OK && shape && s.ContentFree(body) && R.Clean(body)
                      && (string?)j?["authority"] == ResearchEvidenceView.AuthorityMarker && (string?)j?["authority_label"] == ResearchEvidenceView.Label
                      && (string?)ev?["state"] == "LOADED" && (string?)ev?["file_sha256"] == R.EvidenceSha
                      && inst.GetValueOrDefault(s.Legacy) == "BOUND" && inst.GetValueOrDefault(R.Mismatch) == "COPY_MISMATCH" && inst.GetValueOrDefault(R.Unbound) == "NO_BINDING"
                      && inst.GetValueOrDefault(R.Withdraw) == "BOUND" && !inst.ContainsKey(s.DocA) && !inst.ContainsKey(s.Statute)
                      && (string?)j?["treatments"]?["state"] == "HELD" && (string?)j?["miml"]?["text_path"] == "NOT_ENABLED" && (int?)j?["miml"]?["renditions"] == R.RenditionsServed;
            rec(RStatus, "ON User", st, ok, "research candidates only for visible instruments (control BOUND, mismatch, unbound); E1 and E2 absent; treatments HELD; MIML text path NOT_ENABLED; fields within the allowlist"
                + s.Leak(body) + (shape ? "" : " SHAPE"));
            var (ast, abody) = await G(ac, "/api/research/status");
            rec(RStatus, "ON Admin = User", ast, ast == HttpStatusCode.OK && abody == body, "no per-role viewing tier: byte-identical to the User response");
        }

        // ---- evidence: the control (bound to its served copy)
        var (ust, unknownBody) = await G(rc, $"/api/research/evidence/{UnknownDoc}");
        {
            var (st, body) = await G(rc, $"/api/research/evidence/{L}");
            var j = TryParse(body);
            var provs = j?["provisions"]?.AsArray() ?? [];
            bool each = provs.Count == 5 && provs.All(p =>
            {
                var display = (string?)p?["research"]?["display_state"];
                var quals = p?["research"]?["qualifiers"]?.AsArray().Select(q => (string?)q!["code"]).ToList() ?? [];
                return Within(p, ProvisionKeys) && (string?)p!["binding"] == "BOUND" && (string?)p["authority"] == ResearchEvidenceView.AuthorityMarker
                       && (bool?)p["legally_validated"] == false && display is not null
                       && (string?)p["mapped_state"] == ResearchEvidenceVocabulary.Map(display).ToString()
                       && (string?)p["mapped_state"] is "CANDIDATE" or "INSUFFICIENT_INFORMATION"
                       && quals.Contains("NOT_LEGALLY_REVIEWED")
                       && (string?)p["research"]?["axes"]?["legal_review"] == ResearchEvidenceVocabulary.LegalReviewFixed;
            });
            bool ok = st == HttpStatusCode.OK && Exactly(j, EvidenceTop) && (string?)j?["copy_sha256"] == s.LegacySha && (string?)j?["file_sha256"] == R.EvidenceSha
                      && provs.Select(p => (string?)p!["provision"]).SequenceEqual(["s.1", "s.2", "s.3", "s.4", "s.5"]) && each && s.ContentFree(body) && R.Clean(body);
            rec(REvidence, "ON User control", st, ok, "research states for the visible bound copy only: CANDIDATE / INSUFFICIENT_INFORMATION, not legally validated, NOT_LEGALLY_REVIEWED" + s.Leak(body));
            var (ast, abody) = await G(ac, $"/api/research/evidence/{L}");
            rec(REvidence, "ON Admin = User control", ast, ast == HttpStatusCode.OK && abody == body, "byte-identical to the User response");
            var (pst, pbody) = await G(rc, $"/api/research/evidence/{L}?provision=s.3");
            var one = TryParse(pbody)?["provisions"]?.AsArray();
            rec(REvidence, "ON User control provision", pst, pst == HttpStatusCode.OK && one?.Count == 1 && (string?)one[0]!["provision"] == "s.3", "one provision on request");
            var (bst, bbody) = await G(rc, $"/api/research/evidence/{L}?provision=" + E("all of it"));
            rec(REvidence, "ON User malformed provision", bst, bst == HttpStatusCode.BadRequest && s.ContentFree(bbody), "a malformed provision is refused (400)");
        }
        // ---- evidence: bound to another copy, and never bound: the binding is said, the state withheld
        foreach (var (doc, binding) in new[] { (R.Mismatch, "COPY_MISMATCH"), (R.Unbound, "NO_BINDING") })
        {
            var (st, body) = await G(rc, $"/api/research/evidence/{E(doc)}");
            var provs = TryParse(body)?["provisions"]?.AsArray();
            var p = provs?.Count == 1 ? provs[0] : null;
            rec(REvidence, "ON User " + binding, st, st == HttpStatusCode.OK && p is not null && (string?)p["binding"] == binding && p["research"] is null
                && (string?)p["mapped_state"] == "INSUFFICIENT_INFORMATION" && s.ContentFree(body) && R.Clean(body), "the binding is said; no research state is shown");
            var (ast, abody) = await G(ac, $"/api/research/evidence/{E(doc)}");
            rec(REvidence, "ON Admin = User " + binding, ast, ast == st && abody == body, "byte-identical to the User response");
        }
        // ---- evidence: excluded copies answer exactly as an unknown document, for both roles
        foreach (var (subject, d) in new[] { ("E1", A), ("E2", S) })
            foreach (var (who, c) in new[] { ("User", rc), ("Admin", ac) })
            {
                var (st, body) = await G(c, $"/api/research/evidence/{d}");
                rec(REvidence, $"ON {who} {subject}", st, st == HttpStatusCode.NotFound && ust == HttpStatusCode.NotFound && body == unknownBody && s.ContentFree(body),
                    "withheld: the generic unavailable answer, identical to an unknown document" + s.Leak(body));
            }

        // ---- treatments: HELD, no item
        {
            var (st, body) = await G(rc, "/api/research/treatments");
            var j = TryParse(body);
            rec(RTreat, "ON User", st, st == HttpStatusCode.OK && Exactly(j, TreatKeys) && (string?)j?["state"] == "HELD" && (string?)j?["reason"] == ResearchSurface.TreatmentFeedReason
                && ((string?)j?["notice"] ?? "").StartsWith("Held.", StringComparison.Ordinal) && s.ContentFree(body), "the C2 treatment feed is HELD and carries no item");
            var (ast, abody) = await G(ac, "/api/research/treatments");
            rec(RTreat, "ON Admin = User", ast, ast == HttpStatusCode.OK && abody == body, "byte-identical to the User response");
        }

        // ---- MIML: locators only, the access matrix's serving decision, no text
        foreach (var (who, c, role) in new[] { ("User", rc, MimlRole.USER), ("Admin", ac, MimlRole.ADMIN) })
        {
            var (st, body) = await G(c, "/api/research/miml/locators");
            var j = TryParse(body);
            var locs = j?["locators"]?.AsArray() ?? [];
            bool each = locs.All(l => Exactly(l, LocatorKeys) && (bool?)l!["text_available"] == false && (bool?)l["may_support_statement_of_law"] == false
                                     && (string?)l["document_authority"] == "UNVERIFIED_MANUAL"
                                     && (string?)l["text_reason"] == MimlTextGate.ServingDecision(role, MimlPurpose.DISPLAY, (string)l["publication_mode"]!).Reason);
            var all = locs.FirstOrDefault(l => (string?)l!["rendition_id"] == R.TextAllUsersRendition);
            var adm = locs.FirstOrDefault(l => (string?)l!["rendition_id"] == R.TextAdminRendition);
            bool ok = st == HttpStatusCode.OK && Exactly(j, LocatorsTop) && (string?)j?["authority"] == MimlLocator.AuthorityMarker && locs.Count == R.RenditionsServed && each
                      && locs.All(l => (string?)l!["rendition_id"] != R.WithdrawnRendition)
                      && (string?)all?["text_reason"] == "APP_TEXT_PATH_NOT_ENABLED"
                      && (string?)adm?["text_reason"] == (role == MimlRole.ADMIN ? "APP_TEXT_PATH_NOT_ENABLED" : "TEXT_ADMIN_ONLY")
                      && R.Clean(body) && !body.Contains("ESTABLISHED", StringComparison.Ordinal) && s.ContentFree(body);
            rec(RMiml, "ON " + who, st, ok, "locators only (allowlisted keys); no text even where a text mode is recorded; withdrawn rendition absent; no manual text or store path");
        }

        // ---- read-only surface: no write route exists
        foreach (var (route, url) in new[] { (RStatus, "/api/research/status"), (REvidence, $"/api/research/evidence/{L}"), (RTreat, "/api/research/treatments"), (RMiml, "/api/research/miml/locators") })
        {
            var r = await Post(rc, rcsrf, url, new { });
            rec(route, "ON User POST", r.StatusCode, r.StatusCode is HttpStatusCode.NotFound or HttpStatusCode.MethodNotAllowed, "read-only: no write route");
        }
    }

    static ResearchAcc WriteResearch(AccSubjects s, IEnumerable<(string doc, string sha)> candidates)
    {
        var extra = candidates.Where(c => c.doc != s.DocA && c.doc != s.Statute && c.doc != s.Legacy).DistinctBy(c => c.doc).Take(3).ToList();
        if (extra.Count < 3) throw new InvalidOperationException("the research acceptance phase needs three served documents besides the subjects");
        var dir = Path.Combine(Path.GetTempPath(), "mimamsa-s3acc-research-" + Guid.NewGuid().ToString("N")[..10]);
        Directory.CreateDirectory(dir);
        var c2 = File.ReadAllLines(Repo.P("legal_knowledge", "audit_work", "V3-C2", "outputs", "PROVISION_EVIDENCE_STATES.v1.jsonl"))
            .Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!.AsObject()).ToList();
        JsonObject Pick(string display, string instrument, string provision)
        {
            var r = c2.First(x => (string)x["display"]!["state"]! == display).DeepClone().AsObject();
            r["instrument_id"] = instrument; r["provision"] = provision;
            return r;
        }
        string mismatch = extra[0].doc, unbound = extra[1].doc, withdraw = extra[2].doc;
        var rows = new List<JsonObject>
        {
            Pick("UNVERIFIED_NO_ISSUE_RECORDED", s.Legacy, "s.1"), Pick("NOT_VERIFIABLE_RECORD_MISSING", s.Legacy, "s.2"),
            Pick("QUALIFIED_RECORDED_ISSUE", s.Legacy, "s.3"), Pick("BLOCKED_RECORDED_CONFLICT", s.Legacy, "s.4"),
            Pick("HISTORICAL_PROVISION_OMITTED", s.Legacy, "s.5"),
            Pick("UNVERIFIED_NO_ISSUE_RECORDED", s.DocA, "s.1"),      // bound to its own copy, then excluded (E1)
            Pick("UNVERIFIED_NO_ISSUE_RECORDED", s.Statute, "s.1"),   // bound to its own copy, then excluded (E2)
            Pick("UNVERIFIED_NO_ISSUE_RECORDED", mismatch, "s.1"),    // bound to another copy
            Pick("UNVERIFIED_NO_ISSUE_RECORDED", unbound, "s.1"),     // no binding
            Pick("UNVERIFIED_NO_ISSUE_RECORDED", withdraw, "s.1"),    // bound; withdrawn locally during the phase
        };
        var bytes = System.Text.Encoding.UTF8.GetBytes(string.Concat(rows.Select(r => r.ToJsonString() + "\n")));
        var sha = ResearchEvidenceLoader.Sha256Hex(bytes);
        var evidence = Path.Combine(dir, "evidence_states.jsonl");
        File.WriteAllBytes(evidence, bytes);
        var binding = new JsonObject
        {
            ["schema_version"] = "research_binding.v1", ["evidence_states_sha256"] = sha,
            ["bindings"] = new JsonArray(
                new JsonObject { ["instrument_id"] = s.Legacy, ["copy_sha256"] = s.LegacySha },
                new JsonObject { ["instrument_id"] = s.DocA, ["copy_sha256"] = s.ShaA },
                new JsonObject { ["instrument_id"] = s.Statute, ["copy_sha256"] = s.ShaS },
                new JsonObject { ["instrument_id"] = mismatch, ["copy_sha256"] = ResearchLayerFixtureFiles.WrongCopy },
                new JsonObject { ["instrument_id"] = withdraw, ["copy_sha256"] = extra[2].sha }),
        };
        var bindingPath = Path.Combine(dir, "research_binding.json");
        File.WriteAllText(bindingPath, binding.ToJsonString());
        var recs = JsonNode.Parse(File.ReadAllText(Repo.P("legal_knowledge", "audit_work", "V3-C4", "MIML_ADMITTED_RENDITION_RECORDS.json")))!.AsArray();
        recs[0]!["publication"]!["mode"] = "TEXT_ALL_USERS"; recs[0]!["publication"]!["decision_ref"] = ResearchLayerFixtureFiles.DecisionRef;
        recs[1]!["publication"]!["mode"] = "TEXT_ADMIN"; recs[1]!["publication"]!["decision_ref"] = ResearchLayerFixtureFiles.DecisionRef;
        recs[2]!["publication"]!["mode"] = "WITHDRAWN";
        recs[3]!["access"]!["evidence_ref"] = ResearchLayerFixtureFiles.Canary;   // an unmapped field: must be dropped, never echoed
        var locators = Path.Combine(dir, "miml_rendition_records.json");
        File.WriteAllText(locators, recs.ToJsonString());
        var store = Path.Combine(dir, "private-miml-store");
        Directory.CreateDirectory(Path.Combine(store, "derived"));
        File.WriteAllText(Path.Combine(store, "derived", (string)recs[0]!["rendition_id"]! + ".txt"), string.Join("\n", Enumerable.Repeat(ResearchLayerFixtureFiles.Canary, 20)));
        return new ResearchAcc
        {
            Dir = dir, EvidenceSha = sha, Store = store, Mismatch = mismatch, Unbound = unbound, Withdraw = withdraw,
            TextAllUsersRendition = (string)recs[0]!["rendition_id"]!, TextAdminRendition = (string)recs[1]!["rendition_id"]!, WithdrawnRendition = (string)recs[2]!["rendition_id"]!,
            RenditionsServed = recs.Count - 1,
            Settings = new()
            {
                ["Mimamsa__Research__Surface__Enabled"] = "true",
                ["Mimamsa__Research__EvidenceStates__Enabled"] = "true",
                ["Mimamsa__Research__EvidenceStates__Path"] = evidence,
                ["Mimamsa__Research__EvidenceStates__Sha256"] = sha,
                ["Mimamsa__Research__EvidenceStates__BindingPath"] = bindingPath,
                ["Mimamsa__Miml__Locators__Enabled"] = "true",
                ["Mimamsa__Miml__Locators__RecordsPath"] = locators,
                ["Mimamsa__Miml__PrivateStorePath"] = store,
                // R1: the AI research agent ON in the same phase (deterministic research: no model path, synthesis off)
                ["Mimamsa__Research__Agent__Enabled"] = "true",
            },
        };
    }

    /// One extra web on the journey's site and database with the research layer ON (synthetic inputs bound to the
    /// journey's documents): the whole surface sweep under the ON contract, a local withdrawal and reinstatement of a
    /// bound document, and the log check. `env` is a fresh web environment from the journey (its own text/index
    /// directories and pipe when another web may still run); `start` starts it under the journey's own tracking.
    public static async Task ResearchOnPhase(Dictionary<string, string> env, Func<Dictionary<string, string>, Task<Cp1Web>> start, string label, AccSubjects s,
                                             IEnumerable<(string doc, string sha)> candidates, Action<string, bool, string?> check, JsonObject matrix, bool countsComparable = true)
    {
        var R = WriteResearch(s, candidates);
        Cp1Web? web = null;
        try
        {
            foreach (var (k, v) in R.Settings.Concat(ReadingSettings(R.Dir))) env[k] = v;
            web = await start(env);
            check($"acc_research_on_layer_started {label}", web.Logged("V3 research layer ON"), null);
            s.Research = R;
            await SurfaceMatrix(web, label, s, check, matrix, countsComparable);

            // a local withdrawal removes the research state at once (both roles); only Admin withdraws; reinstated after
            var (rc, rcsrf) = await Login(web, "reader");
            var (ac, acsrf) = await Login(web, "admin");
            string W = E(R.Withdraw);
            async Task<(HttpStatusCode st, string body)> G(HttpClient c, string u) { var r = await c.GetAsync(u); return (r.StatusCode, await r.Content.ReadAsStringAsync()); }
            bool Bound((HttpStatusCode st, string body) x) => x.st == HttpStatusCode.OK && TryParse(x.body)?["provisions"]?.AsArray() is { Count: 1 } p
                                                             && (string?)p[0]!["binding"] == "BOUND" && p[0]!["research"] is not null;
            check($"acc_research_on_withdrawal_subject_bound_before {label}", Bound(await G(rc, $"/api/research/evidence/{W}")), R.Withdraw);
            var uw = await Post(rc, rcsrf, "/api/admin/withdraw", new { doc_id = R.Withdraw, reason = "acceptance: research-layer withdrawal attempt by a User" });
            check($"acc_research_on_user_cannot_withdraw {label}", uw.StatusCode == HttpStatusCode.Forbidden, $"{(int)uw.StatusCode}");
            var aw = await Post(ac, acsrf, "/api/admin/withdraw", new { doc_id = R.Withdraw, reason = "acceptance: research-layer withdrawal" });
            check($"acc_research_on_admin_withdraws {label}", aw.StatusCode == HttpStatusCode.OK, $"{(int)aw.StatusCode}");
            try
            {
                var (_, unknownBody) = await G(rc, $"/api/research/evidence/{UnknownDoc}");
                foreach (var (who, c) in new[] { ("User", rc), ("Admin", ac) })
                {
                    var (st, body) = await G(c, $"/api/research/evidence/{W}");
                    check($"acc_research_on_withdrawn_evidence_unavailable {label} {who}", st == HttpStatusCode.NotFound && body == unknownBody, $"{(int)st}");
                    var (sst, sbody) = await G(c, "/api/research/status");
                    check($"acc_research_on_withdrawn_absent_from_status {label} {who}", sst == HttpStatusCode.OK && !sbody.Contains(R.Withdraw, StringComparison.Ordinal), $"{(int)sst}");
                }
            }
            finally
            {
                var re = await Post(ac, acsrf, "/api/admin/reinstate", new { doc_id = R.Withdraw, reason = "acceptance: research-layer withdrawal reversed" });
                check($"acc_research_on_admin_reinstates {label}", re.StatusCode == HttpStatusCode.OK, $"{(int)re.StatusCode}");
            }
            check($"acc_research_on_reinstated_bound_again {label}", Bound(await G(rc, $"/api/research/evidence/{W}"))
                  && (await G(rc, "/api/research/status")).body.Contains(R.Withdraw, StringComparison.Ordinal), R.Withdraw);

            await Task.Delay(300);
            var log = string.Join("\n", web.LogSnapshot());
            check($"acc_research_on_log_free_of_manual_text_and_store {label}", R.Clean(log) && !log.Contains(R.Dir, StringComparison.OrdinalIgnoreCase)
                  && log.Contains("request GET /api/research/evidence/{docId} 200", StringComparison.Ordinal), null);
        }
        finally
        {
            s.Research = null;
            if (web is not null) await web.DisposeAsync();
            try { Directory.Delete(R.Dir, true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }
}
