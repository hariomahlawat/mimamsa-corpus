// R1.1: the annotated provision view and the Manual reader in the S3 acceptance surface sweep (four Manual routes and
// /api/provision). The expectations are the routes' own contracts (Api.Manual.cs, Api.Provision.cs):
//   * OFF (the journeys' normal webs): no such route for any principal, and no session capability;
//   * ON (ResearchOnPhase, with the synthetic Manual store of ManualReaderTests: invented wording only): anonymous 401;
//     Admin and User receive byte-identical responses; an excluded document's provisions answer exactly as an unknown
//     document's; no response names either excluded copy, also where the Manual cites a provision of an excluded Act.
using System.Net;
using System.Text.Json.Nodes;

namespace Mimamsa.Tests.Install;

internal static partial class S3Acc
{
    const string MContents = "GET /api/manual/contents", MUnit = "GET /api/manual/unit", MRegs = "GET /api/manual/regulations",
                 MSearch = "GET /api/manual/search", PView = "GET /api/provision";

    /// Settings that switch both pages on over a synthetic Manual store written under `dir`.
    static Dictionary<string, string> ReadingSettings(string dir)
    {
        var (store, manifest) = ManualFixture.Write(dir);
        return new()
        {
            ["Mimamsa__ProvisionView__Enabled"] = "true", ["Mimamsa__Manual__Reader__Enabled"] = "true",
            ["Mimamsa__Manual__Reader__StorePath"] = store, ["Mimamsa__Manual__Reader__ManifestPath"] = manifest,
        };
    }

    /// Called by SurfaceMatrix after the agent routes.
    static async Task ReadingRoutes(Cp1Web web, AccSubjects s, HttpClient rc, HttpClient ac, Action<string, string, HttpStatusCode, bool, string> rec)
    {
        var anon = Anonymous(web);
        async Task<(HttpStatusCode st, string body)> G(HttpClient c, string u) { var r = await c.GetAsync(u); return (r.StatusCode, await r.Content.ReadAsStringAsync()); }
        string P(string doc, string number) => $"/api/provision?doc={E(doc)}&number={E(number)}";
        // the section number printed for the excluded statute where the journey knows one, else 1
        var number = System.Text.RegularExpressions.Regex.Match(s.Section ?? "", @"\d+[A-Z]*").Value is { Length: > 0 } n ? n : "1";
        var all = new (string route, string url)[]
        {
            (MContents, "/api/manual/contents"), (MUnit, "/api/manual/unit?id=s.39"), (MRegs, "/api/manual/regulations?para=1"),
            (MSearch, "/api/manual/search?q=absence"), (PView, P(s.Legacy, "1")),
        };
        var caps = TryParse((await G(rc, "/api/session")).body)?["capabilities"];
        bool manual = (bool?)caps?["manual_reader"] == true, view = (bool?)caps?["provision_view"] == true;
        rec(PView, "switches", HttpStatusCode.OK, manual == view && view == (s.Research is not null), $"both pages are {(view ? "on" : "off")}, as configured");
        if (!view)
        {
            foreach (var (route, url) in all)
                foreach (var (who, c) in new[] { ("anonymous", anon), ("User", rc), ("Admin", ac) })
                {
                    var (st, body) = await G(c, url);
                    rec(route, $"OFF {who}", st, st == HttpStatusCode.NotFound && s.ContentFree(body), "page OFF: the route does not exist (404) for every principal" + s.Leak(body));
                }
            return;
        }
        foreach (var (route, url) in all)
        {
            var (st, body) = await G(anon, url);
            rec(route, "ON anonymous", st, st == HttpStatusCode.Unauthorized && s.ContentFree(body), "anonymous 401" + s.Leak(body));
        }
        foreach (var (route, url) in all.Where(x => x.route != PView).Append((MUnit, "/api/manual/unit?id=r.22")).Append((MUnit, "/api/manual/unit?id=" + E("syn:ch1:para1"))))
        {
            var (st, body) = await G(rc, url);
            rec(route, "ON User " + url[(url.LastIndexOf('/') + 1)..], st, st == HttpStatusCode.OK && s.ContentFree(body), "served; names neither excluded copy" + s.Leak(body));
            var (ast, abody) = await G(ac, url);
            rec(route, "ON Admin = User " + url[(url.LastIndexOf('/') + 1)..], ast, ast == HttpStatusCode.OK && abody == body, "byte-identical to the User response");
        }
        var (_, unknown) = await G(rc, P(UnknownDoc, number));
        foreach (var (who, c) in new[] { ("User", rc), ("Admin", ac) })
        {
            foreach (var (subject, doc) in new[] { ("E1", s.DocA), ("E2", s.Statute) })
            {
                var (st, body) = await G(c, P(doc, number));
                rec(PView, $"ON {who} {subject}", st, st == HttpStatusCode.NotFound && body == unknown && s.ContentFree(body), "withheld, exactly as an unknown document" + s.Leak(body));
            }
            var (cst, cbody) = await G(c, P(s.Legacy, "1"));
            rec(PView, $"ON {who} control", cst, cst is HttpStatusCode.OK or HttpStatusCode.NotFound && s.ContentFree(cbody), "served where the control is split into provisions; names neither excluded copy" + s.Leak(cbody));
        }
    }
}
