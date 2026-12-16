// V3 integration item 7: the research layer wired into the web application, proved over real HTTP.
//   * OFF (default; the shared "service" fixture): no research route exists (404 for everyone, not 401), the session has
//     no research capability, nothing is read at start-up.
//   * ON (own service process, own disposable database v3item7_*, dropped afterwards): Admin and User journeys over
//     /api/research/*, anonymous 401, research states only CANDIDATE / INSUFFICIENT_INFORMATION and only for a visible,
//     bound copy, the C2 treatment feed HELD with no item, MIML locators only (allowlisted keys, no text, the access
//     matrix's serving decision), and a synthetic private store whose canary text never appears in any response, header
//     or log line (nor does its path).
//   * Start-up refusals: misplaced private store, evidence pin mismatch (code-only messages, no paths).
// Synthetic data only: research records are copies of committed C2 records re-pointed at SYN documents; the canary is
// invented words; the locator records are the committed C4 metadata (no manual wording exists in them).
using System.Diagnostics;
using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Research;
using Mimamsa.Web;
using Npgsql;

namespace Mimamsa.Tests;

public static class ResearchLayerFixtureFiles
{
    /// 12 invented words: must never appear in any response, header or log.
    public const string Canary = "vorquil bramstead ulphine caddaway morrowick tessaline quorrin dabbleth snivvert oxbarrow plimmet garroway";
    public const string DecisionRef = "TEST-DECISION-SYNTHETIC-0001";
    public const string WrongCopy = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";

    public sealed record Files(string Dir, string Evidence, string EvidenceSha, string Binding, string Locators, string Store,
        string TextAllUsersRendition, string TextAdminRendition, string WithdrawnRendition);

    static JsonObject Pick(IEnumerable<JsonObject> all, string display, string instrument, string provision)
    {
        var r = all.First(x => x["display"]!["state"]!.GetValue<string>() == display).DeepClone().AsObject();
        r["instrument_id"] = instrument; r["provision"] = provision;
        return r;
    }

    /// Writes the synthetic research inputs into a new folder under the system temp directory (outside any Git tree).
    public static Files Write()
    {
        var dir = Path.Combine(Path.GetTempPath(), "mimamsa-v3item7-" + Guid.NewGuid().ToString("N")[..10]);
        Directory.CreateDirectory(dir);
        var c2 = File.ReadAllLines(Repo.P("legal_knowledge", "audit_work", "V3-C2", "outputs", "PROVISION_EVIDENCE_STATES.v1.jsonl"))
            .Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!.AsObject()).ToList();
        var rows = new List<JsonObject>
        {
            Pick(c2, "UNVERIFIED_NO_ISSUE_RECORDED", "syn-s-act", "s.1"),
            Pick(c2, "NOT_VERIFIABLE_RECORD_MISSING", "syn-s-act", "s.2"),
            Pick(c2, "QUALIFIED_RECORDED_ISSUE", "syn-s-act", "s.3"),
            Pick(c2, "BLOCKED_RECORDED_CONFLICT", "syn-s-act", "s.4"),
            Pick(c2, "HISTORICAL_PROVISION_OMITTED", "syn-s-act", "s.5"),
            Pick(c2, "UNVERIFIED_NO_ISSUE_RECORDED", "syn-s-rule", "r.1"),     // bound to another copy
            Pick(c2, "UNVERIFIED_NO_ISSUE_RECORDED", "syn-s-notice", "s.1"),   // no binding
            Pick(c2, "UNVERIFIED_NO_ISSUE_RECORDED", "syn-v-staged", "s.1"),   // never visible
            Pick(c2, "UNVERIFIED_NO_ISSUE_RECORDED", "syn-v-other", "s.1"),    // withdrawn during the journey
        };
        var bytes = Encoding.UTF8.GetBytes(string.Concat(rows.Select(r => r.ToJsonString() + "\n")));
        var sha = ResearchEvidenceLoader.Sha256Hex(bytes);
        var evidence = Path.Combine(dir, "evidence_states.jsonl");
        File.WriteAllBytes(evidence, bytes);
        var g = Syn.Gen;
        var binding = new JsonObject
        {
            ["schema_version"] = "research_binding.v1", ["evidence_states_sha256"] = sha,
            ["bindings"] = new JsonArray(
                new JsonObject { ["instrument_id"] = "syn-s-act", ["copy_sha256"] = g.Documents["syn-s-act"].CopySha },
                new JsonObject { ["instrument_id"] = "syn-s-rule", ["copy_sha256"] = WrongCopy },
                new JsonObject { ["instrument_id"] = "syn-v-staged", ["copy_sha256"] = WrongCopy },
                new JsonObject { ["instrument_id"] = "syn-v-other", ["copy_sha256"] = g.Documents["syn-v-other"].CopySha }),
        };
        var bindingPath = Path.Combine(dir, "research_binding.json");
        File.WriteAllText(bindingPath, binding.ToJsonString());

        // C4 rendition metadata, with three publication modes recorded (the app still has no text path) and a canary in
        // a field the loader does not map (it must be dropped, never echoed).
        var recs = JsonNode.Parse(File.ReadAllText(Repo.P("legal_knowledge", "audit_work", "V3-C4", "MIML_ADMITTED_RENDITION_RECORDS.json")))!.AsArray();
        recs[0]!["publication"]!["mode"] = "TEXT_ALL_USERS"; recs[0]!["publication"]!["decision_ref"] = DecisionRef;
        recs[1]!["publication"]!["mode"] = "TEXT_ADMIN"; recs[1]!["publication"]!["decision_ref"] = DecisionRef;
        recs[2]!["publication"]!["mode"] = "WITHDRAWN";
        recs[3]!["access"]!["evidence_ref"] = Canary;
        var locators = Path.Combine(dir, "miml_rendition_records.json");
        File.WriteAllText(locators, recs.ToJsonString());

        // A synthetic private store: canary text in a derived rendition file. The app must never open it.
        var store = Path.Combine(dir, "private-miml-store");
        Directory.CreateDirectory(Path.Combine(store, "derived"));
        File.WriteAllText(Path.Combine(store, "derived", recs[0]!["rendition_id"]!.GetValue<string>() + ".txt"),
            string.Join("\n", Enumerable.Repeat(Canary, 20)));
        return new Files(dir, evidence, sha, bindingPath, locators, store,
            recs[0]!["rendition_id"]!.GetValue<string>(), recs[1]!["rendition_id"]!.GetValue<string>(), recs[2]!["rendition_id"]!.GetValue<string>());
    }

    public static Dictionary<string, string> OnSettings(Files f) => new()
    {
        ["Mimamsa__Research__Surface__Enabled"] = "true",
        ["Mimamsa__Research__EvidenceStates__Enabled"] = "true",
        ["Mimamsa__Research__EvidenceStates__Path"] = f.Evidence,
        ["Mimamsa__Research__EvidenceStates__Sha256"] = f.EvidenceSha,
        ["Mimamsa__Research__EvidenceStates__BindingPath"] = f.Binding,
        ["Mimamsa__Miml__Locators__Enabled"] = "true",
        ["Mimamsa__Miml__Locators__RecordsPath"] = f.Locators,
        ["Mimamsa__Miml__PrivateStorePath"] = f.Store,
    };
}

/// One service process with the research layer ON, on its own disposable database (v3item7_<random>, dropped after).
public sealed class ResearchLayerServiceFixture : IAsyncLifetime
{
    public readonly System.Collections.Concurrent.ConcurrentQueue<string> Log = new();
    public string Base { get; private set; } = "";
    public ResearchLayerFixtureFiles.Files Files { get; private set; } = null!;
    Process? _p;
    string? _db;

    static string AppDsn => Environment.GetEnvironmentVariable("MIMAMSA_TEST_DB") ?? throw new InvalidOperationException("MIMAMSA_TEST_DB is required");
    static string AdminDsn => new NpgsqlConnectionStringBuilder(Environment.GetEnvironmentVariable("MIMAMSA_TEST_PG_ADMIN") is { Length: > 0 } a ? a : AppDsn)
    { Database = "postgres", MaxPoolSize = 2 }.ConnectionString;

    static async Task Exec(string sql)
    {
        await using var c = new NpgsqlConnection(AdminDsn);
        await c.OpenAsync();
        await using var cmd = new NpgsqlCommand(sql, c);
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task InitializeAsync()
    {
        Files = ResearchLayerFixtureFiles.Write();
        _db = "v3item7_" + Convert.ToHexString(System.Security.Cryptography.RandomNumberGenerator.GetBytes(5)).ToLowerInvariant();
        var owner = new NpgsqlConnectionStringBuilder(AppDsn).Username!;
        await Exec($"CREATE DATABASE \"{_db}\" OWNER \"{owner}\"");
        var l = new System.Net.Sockets.TcpListener(IPAddress.Loopback, 0); l.Start(); int port = ((IPEndPoint)l.LocalEndpoint).Port; l.Stop();
        Base = $"http://127.0.0.1:{port}";
        var psi = ServiceFixture.ServiceStartInfo(Path.Combine(AppContext.BaseDirectory, "Mimamsa.Web.dll"), ServiceFixture.WebDir());
        var env = new Dictionary<string, string>
        {
            ["ASPNETCORE_URLS"] = Base, ["Mimamsa__Site"] = Syn.Site, ["Mimamsa__Test__Enabled"] = "true",
            ["Mimamsa__Db"] = new NpgsqlConnectionStringBuilder(AppDsn) { Database = _db, MaxPoolSize = 10 }.ConnectionString,
            ["Mimamsa__Test__ResetState"] = "true", ["Mimamsa__Test__ResetLedger"] = "true",
            ["Mimamsa__Test__Users__0"] = "admin:Admin:admin-password-1", ["Mimamsa__Test__Users__1"] = "reader:User:reader-password-1",
            ["Mimamsa__RestrictedRegister"] = ServiceFixture.RegisterPath, ["Mimamsa__Login__ThrottlePerSource"] = "1000",
        };
        foreach (var (k, v) in ResearchLayerFixtureFiles.OnSettings(Files)) env[k] = v;
        var (manualStore, manualManifest) = ManualFixture.Write(Files.Dir);      // R1.1 Manual reader (ManualReaderHttpTests)
        env["Mimamsa__ProvisionView__Enabled"] = "true";      // R1.1 (ProvisionViewHttpTests)
        env["Mimamsa__Manual__Reader__Enabled"] = "true"; env["Mimamsa__Manual__Reader__StorePath"] = manualStore; env["Mimamsa__Manual__Reader__ManifestPath"] = manualManifest;
        foreach (var (k, v) in env) psi.Environment[k] = v;
        _p = Process.Start(psi)!;
        _p.OutputDataReceived += (_, e) => { if (e.Data is not null) Log.Enqueue(e.Data); };
        _p.ErrorDataReceived += (_, e) => { if (e.Data is not null) Log.Enqueue(e.Data); };
        _p.BeginOutputReadLine(); _p.BeginErrorReadLine();
        using var h = new HttpClient();
        for (int i = 0; i < 240; i++)
        {
            if (_p.HasExited) throw new InvalidOperationException("research-layer service exited: " + string.Join("\n", Log));
            try { if ((await h.GetAsync(Base + "/health")).IsSuccessStatusCode) return; } catch (HttpRequestException) { }
            await Task.Delay(250);
        }
        throw new TimeoutException("research-layer service did not become healthy");
    }

    public async Task DisposeAsync()
    {
        try { _p?.Kill(true); _p?.WaitForExit(5000); } catch { }
        NpgsqlConnection.ClearAllPools();
        if (_db is not null) try { await Exec($"DROP DATABASE IF EXISTS \"{_db}\" WITH (FORCE)"); } catch { }
        try { Directory.Delete(Files.Dir, true); } catch { }
    }

    public HttpClient Anon() => new(new HttpClientHandler { UseCookies = true, CookieContainer = new CookieContainer(), AllowAutoRedirect = false }) { BaseAddress = new Uri(Base) };

    public async Task<(HttpClient c, string csrf)> Login(string user)
    {
        var c = Anon();
        var r = await c.PostAsJsonAsync("/api/login", new { username = user, password = $"{user}-password-1" });
        r.EnsureSuccessStatusCode();
        return (c, JsonNode.Parse(await r.Content.ReadAsStringAsync())!["csrf"]!.GetValue<string>());
    }
}

[CollectionDefinition("research-layer")] public class ResearchLayerCollection : ICollectionFixture<ResearchLayerServiceFixture> { }

static class ResearchRoutes
{
    public static readonly string[] All = ["/api/research/status", "/api/research/evidence/syn-s-act", "/api/research/treatments", "/api/research/miml/locators"];
}

/// Switch OFF (the default configuration of the shared service fixture): the research layer does not exist.
[Collection("service")]
public class V3ResearchLayerOffHttpTests(ServiceFixture f)
{
    [Fact] public async Task WithTheSwitchOffNoResearchRouteExistsForAnyoneAndTheSessionIsUnchanged()
    {
        var (admin, _) = await f.Login("admin");
        var (user, _) = await f.Login("reader");
        foreach (var path in ResearchRoutes.All.Append("/api/research/evidence/syn-s-act?provision=s.1"))
        {
            Assert.Equal(HttpStatusCode.NotFound, (await f.CreateClient().GetAsync(path)).StatusCode);   // absent, not "needs a session"
            Assert.Equal(HttpStatusCode.NotFound, (await admin.GetAsync(path)).StatusCode);
            Assert.Equal(HttpStatusCode.NotFound, (await user.GetAsync(path)).StatusCode);
        }
        foreach (var c in new[] { admin, user })
        {
            var s = JsonNode.Parse(await c.GetStringAsync("/api/session"))!;
            Assert.Equal(new[] { "generative_ai", "legal_reasoning", "notes", "semantic_search" },
                s["capabilities"]!.AsObject().Select(kv => kv.Key).Order(StringComparer.Ordinal));
            Assert.DoesNotContain("research_layer", s.ToJsonString());
        }
        Assert.DoesNotContain(f.Log, l => l.Contains("V3 research layer", StringComparison.Ordinal));
    }
}

[Collection("research-layer")]
public class V3ResearchLayerOnHttpTests(ResearchLayerServiceFixture f)
{
    static void NoLeak(string s, ResearchLayerFixtureFiles.Files files)
    {
        Assert.DoesNotContain("vorquil", s);
        Assert.DoesNotContain("garroway", s);
        Assert.DoesNotContain(ResearchLayerFixtureFiles.Canary, s);
        Assert.DoesNotContain(files.Store, s, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("private-miml-store", s, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("MML 1.doc", s);              // a C4 field the locator DTO does not carry
        Assert.DoesNotContain("ESTABLISHED", s);
    }

    [Fact] public async Task AnonymousCallersGet401OnEveryResearchRoute()
    {
        foreach (var path in ResearchRoutes.All)
            Assert.Equal(HttpStatusCode.Unauthorized, (await f.Anon().GetAsync(path)).StatusCode);
    }

    [Fact] public async Task AdminAndUserSeeTheSameResearchLayerWithItsQualifications()
    {
        var (admin, _) = await f.Login("admin");
        var (user, _) = await f.Login("reader");
        foreach (var c in new[] { admin, user })
            Assert.True(JsonNode.Parse(await c.GetStringAsync("/api/session"))!["capabilities"]!["research_layer"]!.GetValue<bool>());

        var st = JsonNode.Parse(await user.GetStringAsync("/api/research/status"))!;
        Assert.Equal(ResearchEvidenceView.AuthorityMarker, st["authority"]!.GetValue<string>());
        Assert.Equal("Research candidate, not legally validated", st["authority_label"]!.GetValue<string>());
        Assert.Equal("LOADED", st["evidence_states"]!["state"]!.GetValue<string>());
        Assert.Equal(f.Files.EvidenceSha, st["evidence_states"]!["file_sha256"]!.GetValue<string>());
        var inst = st["evidence_states"]!["instruments"]!.AsArray().ToDictionary(i => i!["doc_id"]!.GetValue<string>(), i => i!["binding"]!.GetValue<string>());
        Assert.Equal("BOUND", inst["syn-s-act"]);
        Assert.Equal("COPY_MISMATCH", inst["syn-s-rule"]);
        Assert.Equal("NO_BINDING", inst["syn-s-notice"]);
        Assert.False(inst.ContainsKey("syn-v-staged"));   // not visible: not even the existence of a record is shown
        Assert.Equal("HELD", st["treatments"]!["state"]!.GetValue<string>());
        Assert.Equal("NOT_ENABLED", st["miml"]!["text_path"]!.GetValue<string>());
        Assert.Equal(7, st["miml"]!["renditions"]!.GetValue<int>());   // 8 recorded, 1 withdrawn

        var ev = JsonNode.Parse(await user.GetStringAsync("/api/research/evidence/syn-s-act"))!;
        var provs = ev["provisions"]!.AsArray();
        Assert.Equal(new[] { "s.1", "s.2", "s.3", "s.4", "s.5" }, provs.Select(p => p!["provision"]!.GetValue<string>()));
        foreach (var p in provs)
        {
            Assert.Equal("BOUND", p!["binding"]!.GetValue<string>());
            Assert.Equal(ResearchEvidenceView.AuthorityMarker, p["authority"]!.GetValue<string>());
            Assert.False(p["legally_validated"]!.GetValue<bool>());
            var display = p["research"]!["display_state"]!.GetValue<string>();
            Assert.Equal(ResearchEvidenceVocabulary.Map(display).ToString(), p["mapped_state"]!.GetValue<string>());
            Assert.Contains(p["mapped_state"]!.GetValue<string>(), new[] { "CANDIDATE", "INSUFFICIENT_INFORMATION" });
            var quals = p["research"]!["qualifiers"]!.AsArray().Select(q => q!["code"]!.GetValue<string>()).ToList();
            Assert.Contains("NOT_LEGALLY_REVIEWED", quals);
            Assert.All(p["research"]!["qualifiers"]!.AsArray(), q => Assert.False(string.IsNullOrWhiteSpace(q!["text"]!.GetValue<string>())));
            Assert.Equal(ResearchEvidenceVocabulary.LegalReviewFixed, p["research"]!["axes"]!["legal_review"]!.GetValue<string>());
        }
        var missing = provs.Single(p => p!["provision"]!.GetValue<string>() == "s.2")!;
        Assert.Equal("Not verifiable: record missing", missing["research"]!["display_label"]!.GetValue<string>());
        Assert.Equal("INSUFFICIENT_INFORMATION", missing["mapped_state"]!.GetValue<string>());
        Assert.Contains("RECORD_MISSING_NOT_VERIFIABLE", missing["research"]!["qualifiers"]!.AsArray().Select(q => q!["code"]!.GetValue<string>()));

        var one = JsonNode.Parse(await user.GetStringAsync("/api/research/evidence/syn-s-act?provision=s.3"))!["provisions"]!.AsArray();
        Assert.Equal("s.3", Assert.Single(one)!["provision"]!.GetValue<string>());
        Assert.Equal(HttpStatusCode.BadRequest, (await user.GetAsync("/api/research/evidence/syn-s-act?provision=" + Uri.EscapeDataString("all of it"))).StatusCode);

        // unbound or bound to another copy: the state is withheld, the binding is said
        foreach (var (doc, binding) in new[] { ("syn-s-rule", "COPY_MISMATCH"), ("syn-s-notice", "NO_BINDING") })
        {
            var p = Assert.Single(JsonNode.Parse(await user.GetStringAsync($"/api/research/evidence/{doc}"))!["provisions"]!.AsArray())!;
            Assert.Equal(binding, p["binding"]!.GetValue<string>());
            Assert.Null(p["research"]);
            Assert.Equal("INSUFFICIENT_INFORMATION", p["mapped_state"]!.GetValue<string>());
        }
        // a document that is not visible gets the generic answer, identical to an unknown id
        var staged = await user.GetAsync("/api/research/evidence/syn-v-staged");
        var unknown = await user.GetAsync("/api/research/evidence/no-such-document");
        Assert.Equal(HttpStatusCode.NotFound, staged.StatusCode);
        Assert.Equal(await unknown.Content.ReadAsStringAsync(), await staged.Content.ReadAsStringAsync());

        // no per-document viewing tiers: Admin and User receive byte-identical research responses
        foreach (var path in new[] { "/api/research/status", "/api/research/evidence/syn-s-act", "/api/research/evidence/syn-s-rule", "/api/research/treatments" })
            Assert.Equal(await user.GetStringAsync(path), await admin.GetStringAsync(path));
    }

    [Fact] public async Task TheTreatmentFeedIsHeldAndCarriesNoItem()
    {
        var (user, _) = await f.Login("reader");
        var t = JsonNode.Parse(await user.GetStringAsync("/api/research/treatments"))!.AsObject();
        Assert.Equal(new[] { "notice", "reason", "state" }, t.Select(kv => kv.Key).Order(StringComparer.Ordinal));
        Assert.Equal("HELD", t["state"]!.GetValue<string>());
        Assert.Equal(ResearchSurface.TreatmentFeedReason, t["reason"]!.GetValue<string>());
        Assert.StartsWith("Held.", t["notice"]!.GetValue<string>());
    }

    [Fact] public async Task MimlIsLocatorsOnlyWithTheAccessMatrixServingDecisionAndNoText()
    {
        var (admin, _) = await f.Login("admin");
        var (user, _) = await f.Login("reader");
        var allowed = new[] { "derived_sha256", "document_authority", "format", "lines", "may_support_statement_of_law", "pages", "publication_mode",
                              "rendition_id", "source_sha256", "text_available", "text_reason", "work_id" };
        foreach (var (c, role) in new[] { (admin, MimlRole.ADMIN), (user, MimlRole.USER) })
        {
            var body = await c.GetStringAsync("/api/research/miml/locators");
            NoLeak(body, f.Files);
            var j = JsonNode.Parse(body)!;
            Assert.Equal(MimlLocator.AuthorityMarker, j["authority"]!.GetValue<string>());
            var locs = j["locators"]!.AsArray();
            Assert.Equal(7, locs.Count);
            Assert.DoesNotContain(locs, l => l!["rendition_id"]!.GetValue<string>() == f.Files.WithdrawnRendition);
            foreach (var l in locs)
            {
                Assert.Equal(allowed, l!.AsObject().Select(kv => kv.Key).Order(StringComparer.Ordinal));
                Assert.False(l["text_available"]!.GetValue<bool>());
                Assert.False(l["may_support_statement_of_law"]!.GetValue<bool>());
                Assert.Equal("UNVERIFIED_MANUAL", l["document_authority"]!.GetValue<string>());
                var mode = l["publication_mode"]!.GetValue<string>();
                Assert.Equal(MimlTextGate.ServingDecision(role, MimlPurpose.DISPLAY, mode).Reason, l["text_reason"]!.GetValue<string>());
            }
            // even a rendition recorded as TEXT_ALL_USERS (with a decision) exposes no text: the app has no text path
            var all = locs.Single(l => l!["rendition_id"]!.GetValue<string>() == f.Files.TextAllUsersRendition)!;
            Assert.Equal("APP_TEXT_PATH_NOT_ENABLED", all["text_reason"]!.GetValue<string>());
            var adm = locs.Single(l => l!["rendition_id"]!.GetValue<string>() == f.Files.TextAdminRendition)!;
            Assert.Equal(role == MimlRole.ADMIN ? "APP_TEXT_PATH_NOT_ENABLED" : "TEXT_ADMIN_ONLY", adm["text_reason"]!.GetValue<string>());
            Assert.All(locs.Where(l => l!["publication_mode"]!.GetValue<string>() == "LOCATOR_ONLY"), l => Assert.Equal("LOCATOR_ONLY", l!["text_reason"]!.GetValue<string>()));
        }
    }

    [Fact] public async Task UsersCannotMutateAndAWithdrawalRemovesTheResearchStateAtOnce()
    {
        var (admin, csrf) = await f.Login("admin");
        var (user, ucsrf) = await f.Login("reader");
        foreach (var path in ResearchRoutes.All)
        {
            var m = new HttpRequestMessage(HttpMethod.Post, path) { Content = JsonContent.Create(new { }) };
            m.Headers.Add("X-CSRF-Token", ucsrf);
            var st = (await user.SendAsync(m)).StatusCode;   // read-only surface: no write route exists (the /api fallback answers)
            Assert.True(st is HttpStatusCode.NotFound or HttpStatusCode.MethodNotAllowed, $"{path}: {st}");
        }
        Assert.Equal(HttpStatusCode.OK, (await user.GetAsync("/api/research/evidence/syn-v-other")).StatusCode);
        var w = new HttpRequestMessage(HttpMethod.Post, "/api/admin/withdraw") { Content = JsonContent.Create(new { doc_id = "syn-v-other", reason = "synthetic research-layer test" }) };
        w.Headers.Add("X-CSRF-Token", ucsrf);
        Assert.Equal(HttpStatusCode.Forbidden, (await user.SendAsync(w)).StatusCode);              // only Admin withdraws
        w = new HttpRequestMessage(HttpMethod.Post, "/api/admin/withdraw") { Content = JsonContent.Create(new { doc_id = "syn-v-other", reason = "synthetic research-layer test" }) };
        w.Headers.Add("X-CSRF-Token", csrf);
        Assert.Equal(HttpStatusCode.OK, (await admin.SendAsync(w)).StatusCode);
        try
        {
            foreach (var c in new[] { admin, user })
            {
                Assert.Equal(HttpStatusCode.NotFound, (await c.GetAsync("/api/research/evidence/syn-v-other")).StatusCode);
                Assert.DoesNotContain("syn-v-other", await c.GetStringAsync("/api/research/status"));
            }
        }
        finally
        {
            var r = new HttpRequestMessage(HttpMethod.Post, "/api/admin/reinstate") { Content = JsonContent.Create(new { doc_id = "syn-v-other", reason = "synthetic research-layer test" }) };
            r.Headers.Add("X-CSRF-Token", csrf);
            Assert.Equal(HttpStatusCode.OK, (await admin.SendAsync(r)).StatusCode);
        }
        Assert.Contains("syn-v-other", await user.GetStringAsync("/api/research/status"));
    }

    /// Design §7.3: the synthetic private store's canary (and its path) appears in no response body or header of any
    /// route, for Admin, User or an anonymous caller, nor in the service log; the UI shell carries no research data.
    [Fact] public async Task NoManualTextOrPrivateStorePathInAnyResponseOrLog()
    {
        var (admin, _) = await f.Login("admin");
        var (user, _) = await f.Login("reader");
        var paths = ResearchRoutes.All.Concat(new[]
        {
            "/api/research/evidence/syn-s-rule", "/api/research/evidence/syn-v-staged", "/api/session", "/api/policy", "/api/search?q=notice",
            "/api/documents/syn-s-act", "/api/documents/syn-s-act/text",
            "/api/documents/syn-h-manual", "/api/documents/syn-h-manual/text", "/api/statutes", "/api/library", "/api/graph/stats",
            "/api/commander/domains", "/api/studio/templates", "/api/admin/overview", "/api/admin/audit", "/", "/research-layer",
            "/assets/js/researchlayer.js", "/assets/js/app.js",
        });
        var seen = new StringBuilder();
        foreach (var c in new[] { admin, user, f.Anon() })
            foreach (var p in paths)
            {
                var r = await c.GetAsync(p);
                seen.Append(await r.Content.ReadAsStringAsync());
                foreach (var hd in r.Headers.Concat(r.Content.Headers)) seen.Append(hd.Key).Append(':').Append(string.Join(",", hd.Value)).Append('\n');
            }
        var all = seen.ToString();
        Assert.DoesNotContain("vorquil", all);
        Assert.DoesNotContain("garroway", all);
        Assert.DoesNotContain(f.Files.Store, all, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("private-miml-store", all, StringComparison.OrdinalIgnoreCase);
        await Task.Delay(300);
        var log = string.Join("\n", f.Log);
        Assert.Contains("V3 research layer ON", log);
        Assert.DoesNotContain("vorquil", log);
        Assert.DoesNotContain("garroway", log);
        Assert.DoesNotContain(f.Files.Store, log, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("private-miml-store", log, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain(f.Files.Dir, log, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("request GET /api/research/evidence/{docId} 200", log);   // route templates only
    }
}

/// Start-up fails closed, with a code and no path, when the research layer is misconfigured.
public class V3ResearchLayerStartupTests
{
    static Dictionary<string, string> Env(ResearchLayerFixtureFiles.Files f, params (string k, string v)[] over)
    {
        var e = ResearchLayerFixtureFiles.OnSettings(f);
        e["Mimamsa__RestrictedRegister"] = ServiceFixture.RegisterPath;
        foreach (var (k, v) in over) e[k] = v;
        return e;
    }

    [Fact] public async Task MisplacedPrivateStoreOrPinMismatchStopsStartUpWithACodeOnly()
    {
        var f = ResearchLayerFixtureFiles.Write();
        try
        {
            var web = Path.Combine(ServiceFixture.WebDir(), "wwwroot", "private-miml-store");
            var site = Path.Combine(Syn.Site, "private-miml-store");
            var inRepo = Repo.P("private-miml-store-probe");
            foreach (var (store, code) in new[] { (web, "MIML_PRIVATE_STORE_INSIDE_SERVED_TREE"), (site, "MIML_PRIVATE_STORE_INSIDE_SERVED_TREE"),
                                                  (inRepo, "MIML_PRIVATE_STORE_INSIDE_GIT_TREE"), ("relative/private-miml-store", "MIML_PRIVATE_STORE_PATH_NOT_ABSOLUTE") })
            {
                var (exit, output) = await ServiceFixture.StartExpectingExit(Env(f, ("Mimamsa__Miml__PrivateStorePath", store)));
                Assert.Equal(4, exit);
                Assert.Contains(code, output);
                Assert.DoesNotContain("private-miml-store", output, StringComparison.OrdinalIgnoreCase);
            }
            Assert.False(Directory.Exists(web)); Assert.False(Directory.Exists(site)); Assert.False(Directory.Exists(inRepo));   // checked, never created

            var (x, o) = await ServiceFixture.StartExpectingExit(Env(f, ("Mimamsa__Research__EvidenceStates__Sha256", new string('0', 64))));
            Assert.Equal(4, x);
            Assert.Contains("EVIDENCE_STATES_SHA256_MISMATCH", o);
            Assert.DoesNotContain(f.Dir, o, StringComparison.OrdinalIgnoreCase);
            (x, o) = await ServiceFixture.StartExpectingExit(Env(f, ("Mimamsa__Miml__Locators__RecordsPath", Path.Combine(f.Dir, "absent.json"))));
            Assert.Equal(4, x);
            Assert.Contains("MIML_LOCATORS_UNREADABLE", o);
            Assert.DoesNotContain(f.Dir, o, StringComparison.OrdinalIgnoreCase);
        }
        finally { Directory.Delete(f.Dir, true); }
    }
}

/// Unit level: the switch, the placement check and the static shape of the wiring.
public class V3ResearchSurfaceTests
{
    [Fact] public void OffReadsNothingEvenWhenEveryComponentSwitchAndPathIsSet()
    {
        var absent = Path.Combine(Path.GetTempPath(), "absent-" + Guid.NewGuid());
        var conf = new Dictionary<string, string?>
        {
            [ResearchEvidenceOptions.EnabledKey] = "true", [ResearchEvidenceOptions.PathKey] = absent, [ResearchEvidenceOptions.ShaKey] = new string('0', 64),
            [MimlLocatorOptions.EnabledKey] = "true", [MimlLocatorOptions.PathKey] = absent, [ResearchSurface.PrivateStoreKey] = "relative",
        };
        foreach (var v in new string?[] { null, "", "false", "1", "yes", "on" })
        {
            conf[ResearchSurface.EnabledKey] = v;
            Assert.Null(ResearchSurface.FromConfiguration(k => conf.GetValueOrDefault(k), []));
        }
        conf[ResearchSurface.EnabledKey] = "true";
        Assert.Equal("MIML_PRIVATE_STORE_PATH_NOT_ABSOLUTE", Assert.Throws<ResearchSurfaceRefused>(() => ResearchSurface.FromConfiguration(k => conf.GetValueOrDefault(k), [])).Code);
        conf[ResearchSurface.PrivateStoreKey] = null;
        var e = Assert.Throws<ResearchSurfaceRefused>(() => ResearchSurface.FromConfiguration(k => conf.GetValueOrDefault(k), []));
        Assert.Equal("EVIDENCE_STATES_UNREADABLE", e.Code);
        Assert.DoesNotContain(absent, e.Message);
        // master ON, components OFF: an empty surface (routes exist, each part says OFF); nothing is read
        var bare = ResearchSurface.FromConfiguration(k => k == ResearchSurface.EnabledKey ? "true" : null, [])!;
        Assert.Null(bare.Evidence); Assert.Null(bare.Locators); Assert.False(bare.PrivateStoreConfigured);
    }

    [Fact] public void PrivateStorePlacementIsCheckedWithoutEchoingThePath()
    {
        var root = Path.Combine(Path.GetTempPath(), "mimamsa-v3item7-roots-" + Guid.NewGuid().ToString("N")[..8]);
        var web = Path.Combine(root, "app", "wwwroot");
        void Refused(string store, string code)
        {
            var e = Assert.Throws<ResearchSurfaceRefused>(() => ResearchSurface.CheckPrivateStorePlacement(store, [web, Path.Combine(root, "site")]));
            Assert.Equal(code, e.Code);
            Assert.DoesNotContain(root, e.Message, StringComparison.OrdinalIgnoreCase);
        }
        Refused(Path.Combine(web, "miml"), "MIML_PRIVATE_STORE_INSIDE_SERVED_TREE");
        Refused(web, "MIML_PRIVATE_STORE_INSIDE_SERVED_TREE");
        Refused(Path.Combine(root, "app"), "MIML_PRIVATE_STORE_INSIDE_SERVED_TREE");          // a store that contains a served folder
        Refused(Path.Combine(root, "site", "x", "..", "miml"), "MIML_PRIVATE_STORE_INSIDE_SERVED_TREE");
        Refused("miml", "MIML_PRIVATE_STORE_PATH_NOT_ABSOLUTE");
        Refused(Repo.P("legal_knowledge", "miml"), "MIML_PRIVATE_STORE_INSIDE_GIT_TREE");
        if (OperatingSystem.IsWindows()) Refused(Path.Combine(web.ToUpperInvariant(), "miml"), "MIML_PRIVATE_STORE_INSIDE_SERVED_TREE");
        ResearchSurface.CheckPrivateStorePlacement(Path.Combine(root, "private", "miml"), [web, Path.Combine(root, "site")]);   // outside: accepted
        ResearchSurface.CheckPrivateStorePlacement(Path.Combine(root, "app-wwwroot-sibling"), [web]);                             // prefix is not containment
        ResearchSurface.CheckPrivateStorePlacement(null, [web]);
        Assert.False(Directory.Exists(root));   // checked, never created or opened
    }

    static IEnumerable<(string name, string src)> WebSources() =>
        Directory.EnumerateFiles(Repo.P("app", "b1", "src", "Mimamsa.Web"), "*.cs", SearchOption.AllDirectories)
            .Where(f => !f.Contains(Path.DirectorySeparatorChar + "obj" + Path.DirectorySeparatorChar) && !f.Contains(Path.DirectorySeparatorChar + "bin" + Path.DirectorySeparatorChar))
            .Select(f => (Path.GetFileName(f), File.ReadAllText(f)));

    /// Replaces the scaffolding's "not wired" test (design §9 step 4): the web host reaches the research namespace only
    /// through ResearchSurface and Api.Research, has no text path to the private store, and never opens it. The Manual
    /// text that signed-in users read (R1.1) is a separate, pinned store with its own reader: ManualReaderTests.
    [Fact] public void WebHostReachesTheResearchLayerOnlyThroughTheSurfaceAndHasNoManualTextPath()
    {
        var src = WebSources().ToList();
        // R1: Api.Agent.cs uses the claim verifier and agent (Mimamsa.Core.Research[.Agent]) but must never reach the
        // research layer itself: no surface, layer, MIML or private-store type, and no AppServices.Research.
        Assert.Equal(new[] { "Api.Agent.cs", "Api.Research.cs", "ResearchSurface.cs" },
            src.Where(s => s.src.Contains("Mimamsa.Core.Research", StringComparison.Ordinal)).Select(s => s.name).Order(StringComparer.Ordinal));
        var agent = src.Single(s => s.name == "Api.Agent.cs").src;
        foreach (var banned in new[] { "ResearchSurface", "ResearchLayer", "Miml", "PrivateStore", "s.Research." , "s.Research)" })
            Assert.DoesNotContain(banned, agent);
        foreach (var (name, s) in src)
        {
            foreach (var banned in new[] { "read_text", "PrivateTextStore", "miml_store", "MimlTextGate.Decide(" })
                Assert.DoesNotContain(banned, s);
            if (name != "ResearchSurface.cs") Assert.DoesNotContain("PrivateStoreKey", s);
        }
        var surface = src.Single(s => s.name == "ResearchSurface.cs").src;
        foreach (var io in new[] { "File.Read", "File.Open", "Directory.Enumerate", "Directory.GetFiles", "new FileStream", "StreamReader" })
            Assert.DoesNotContain(io, surface);
        var program = src.Single(s => s.name == "Program.cs").src;
        Assert.Contains("ResearchSurface.FromConfiguration(", program);
        Assert.Contains("Api.Map(app, research);", program);
        Assert.DoesNotContain("PrivateStorePath", program);
        // the private store location is never part of a log statement anywhere
        Assert.All(src, s => Assert.DoesNotMatch(@"Log\w*\([^;]*PrivateStore", s.src));
    }
}
