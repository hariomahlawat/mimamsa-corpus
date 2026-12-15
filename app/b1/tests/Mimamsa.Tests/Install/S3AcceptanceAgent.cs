// R1 routes in the S3 acceptance surface sweep (CI baseline, 15 Dec 2026). ActivationRouteInventory lists five R1 routes
// (the AI research agent's ask, progress and status; user feedback and its Admin export), but SurfaceMatrix never exercised
// them, so acc_surface_inventory_fully_covered failed on every journey. The coverage assertion is unchanged; this sweep
// adds the routes under their existing contracts (Api.Agent.cs, Api.Feedback.cs, ActivationRouteInventory classes):
//   * the agent is OFF on the journeys' normal webs: none of its routes exists (404 for anonymous, User and Admin) and
//     the session carries no research_agent capability;
//   * the agent is ON in ResearchOnPhase (deterministic research, no model): anonymous 401; status and progress are
//     content-free; the ask (a BOUNDARY route) answers questions aimed at both excluded subjects and the served control
//     without naming either excluded copy;
//   * feedback is always mapped: anonymous 401; a malformed submission is refused (400) and nothing is stored; the export
//     is Admin-only (a User gets 403) and content-free. No feedback is written, so backup and restore comparisons are
//     unaffected.
using System.Net;
using System.Text.Json.Nodes;

namespace Mimamsa.Tests.Install;

internal static partial class S3Acc
{
    const string AAsk = "POST /api/research/ask", AProgress = "GET /api/research/ask/progress", AStatus = "GET /api/research/agent/status",
                 FPost = "POST /api/feedback", FExport = "GET /api/admin/feedback";

    static string Words(string id) => string.Join(' ', id.Split('-', '_', '.', '/').Where(w => w.Length > 0));

    /// Called by SurfaceMatrix after the research-layer routes.
    static async Task AgentAndFeedbackRoutes(Cp1Web web, AccSubjects s, HttpClient rc, string rcsrf, HttpClient ac, string acsrf,
                                             Action<string, string, HttpStatusCode, bool, string> rec)
    {
        var anon = Anonymous(web);
        async Task<(HttpStatusCode st, string body)> G(HttpClient c, string u) { var r = await c.GetAsync(u); return (r.StatusCode, await r.Content.ReadAsStringAsync()); }
        async Task<(HttpStatusCode st, string body)> P(HttpClient c, string csrf, string u, object b) { var r = await Post(c, csrf, u, b); return (r.StatusCode, await r.Content.ReadAsStringAsync()); }
        var session = TryParse((await G(rc, "/api/session")).body);
        bool on = (bool?)session?["capabilities"]?["research_agent"] == true;
        const string Nonce = "s3acc-agent-nonce-01";

        // ---- feedback (always mapped)
        {
            var (st, body) = await P(anon, "", "/api/feedback", new { kind = "helpful" });
            rec(FPost, "anonymous", st, st == HttpStatusCode.Unauthorized && s.ContentFree(body), "anonymous 401" + s.Leak(body));
            (st, body) = await P(rc, rcsrf, "/api/feedback", new { kind = "not-a-kind", comment = "acceptance: malformed", page = "/library" });
            rec(FPost, "User malformed", st, st == HttpStatusCode.BadRequest && s.ContentFree(body), "a malformed submission is refused (400); nothing is stored" + s.Leak(body));
            (st, body) = await G(anon, "/api/admin/feedback");
            rec(FExport, "anonymous", st, st == HttpStatusCode.Unauthorized && s.ContentFree(body), "anonymous 401" + s.Leak(body));
            (st, body) = await G(rc, "/api/admin/feedback");
            rec(FExport, "non-admin", st, st == HttpStatusCode.Forbidden && s.ContentFree(body), "a User is refused (admin-only)" + s.Leak(body));
            (st, body) = await G(ac, "/api/admin/feedback");
            rec(FExport, "E1+E2", st, st == HttpStatusCode.OK && s.ContentFree(body), "export of user feedback only; names no excluded copy" + s.Leak(body));
        }

        var principals = new[] { ("anonymous", anon, ""), ("User", rc, rcsrf), ("Admin", ac, acsrf) };
        if (!on)
        {
            rec(AStatus, "OFF session", HttpStatusCode.OK, session is not null && session["capabilities"]?["research_agent"] is null,
                "agent OFF: the session carries no research_agent capability");
            foreach (var (who, c, csrf) in principals)
            {
                foreach (var (route, url) in new[] { (AStatus, "/api/research/agent/status"), (AProgress, $"/api/research/ask/progress?nonce={Nonce}") })
                {
                    var (st, body) = await G(c, url);
                    rec(route, $"OFF {who}", st, st == HttpStatusCode.NotFound && s.ContentFree(body), "agent OFF: the route does not exist (404) for every principal" + s.Leak(body));
                }
                var (ast, abody) = await P(c, csrf, "/api/research/ask", new { question = "court martial", nonce = Nonce });
                rec(AAsk, $"OFF {who}", ast, ast is HttpStatusCode.NotFound or HttpStatusCode.MethodNotAllowed && s.ContentFree(abody),
                    "agent OFF: no ask route for any principal" + s.Leak(abody));
            }
            return;
        }

        // ---- agent ON (ResearchOnPhase): anonymous 401 on every agent route
        foreach (var (route, st, body) in new[]
        {
            (AStatus, await G(anon, "/api/research/agent/status")), (AProgress, await G(anon, $"/api/research/ask/progress?nonce={Nonce}")),
            (AAsk, await P(anon, "", "/api/research/ask", new { question = "court martial", nonce = Nonce })),
        }.Select(x => (x.Item1, x.Item2.st, x.Item2.body)))
            rec(route, "ON anonymous", st, st == HttpStatusCode.Unauthorized && s.ContentFree(body), "agent ON: anonymous 401" + s.Leak(body));
        // ---- status: content-free, the same for both roles
        {
            var (st, body) = await G(rc, "/api/research/agent/status");
            var j = TryParse(body);
            rec(AStatus, "ON User", st, st == HttpStatusCode.OK && (bool?)j?["enabled"] == true && (string?)j?["synthesis"] == "off" && s.ContentFree(body),
                "enabled, deterministic research, synthesis off; content-free" + s.Leak(body));
            var (ast, abody) = await G(ac, "/api/research/agent/status");
            rec(AStatus, "ON Admin = User", ast, ast == HttpStatusCode.OK && abody == body, "byte-identical to the User response");
        }
        // ---- progress: nonce validated; an unknown nonce says nothing
        {
            var (st, body) = await G(rc, "/api/research/ask/progress?nonce=bad");
            rec(AProgress, "ON User malformed nonce", st, st == HttpStatusCode.BadRequest && s.ContentFree(body), "a malformed nonce is refused (400)");
            (st, body) = await G(rc, $"/api/research/ask/progress?nonce={Nonce}");
            rec(AProgress, "ON User unknown nonce", st, st == HttpStatusCode.OK && (string?)TryParse(body)?["stage"] == "none" && s.ContentFree(body), "no request in flight: stage none, content-free");
        }
        // ---- ask (BOUNDARY): questions aimed at each excluded subject and at the control name neither excluded copy
        foreach (var (subject, question) in new[]
        {
            // the answer echoes the question, so the excluded ids themselves are never typed: their words are (an id is
            // only a leak as a whole token, and these words reach the same documents through retrieval)
            ("E1", $"{Words(s.DocA)} court martial"),
            ("E2", $"{s.StatuteTitle ?? Words(s.Statute)} court martial {s.Section ?? ""}".Trim()),
            ("control", $"{Words(s.Legacy)} {Query}"),
        })
            foreach (var (who, c, csrf) in principals.Skip(1))
            {
                var (st, body) = await P(c, csrf, "/api/research/ask", new { question, nonce = Nonce });
                var j = TryParse(body);
                bool shape = j?["evidence"] is JsonArray ev && ev.All(e => (string?)e!["doc_id"] != s.DocA && (string?)e["doc_id"] != s.Statute
                                                                        && (string?)e["copy_sha256"] != s.ShaA && (string?)e["copy_sha256"] != s.ShaS);
                rec(AAsk, $"ON {who} {subject}", st, st == HttpStatusCode.OK && shape && s.ContentFree(body),
                    "answered behind the boundary: no evidence from, and no mention of, either excluded copy" + s.Leak(body));
            }
        {
            var (st, body) = await P(rc, rcsrf, "/api/research/ask", new { question = "ab" });
            rec(AAsk, "ON User malformed", st, st == HttpStatusCode.BadRequest && s.ContentFree(body), "a question under 3 characters is refused (400)");
        }
    }
}
