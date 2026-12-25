// V3A corrective action ACTIVATION_LIFECYCLE (owner directives 5 and 7; Codex V3A-16). FIXTURE acceptance only: a copy of
// the SYN site (its two real generations, the B06 harness's simulation staging markers), development trust, disposable
// v3a_life_* PostgreSQL databases created and dropped here, and REAL processes: the Mimamsa.Web service with
// Mimamsa:Activation:Enabled, the production activation tool (Mimamsa.Activation, PostgreSQL advisory lock and activation
// schema through --pg-env) and the crash test host (the same CLI with named pause points). Nothing here closes a gate on
// real data, promotes legal authority or touches an operational installation.
//
//   ActivationEnabledHttpJourneys        safeguards (401/403, Admin-only mutation, CSRF, audit rows, no passage embedding
//                                        under activation) and the lifecycle journeys: activate, serve, withdraw,
//                                        reinstate, rollback, re-activate, tool killed during prepare, web killed during
//                                        prepare, tool killed during the swap, a poisoned (stuck-heartbeat) writer; each
//                                        followed by restart/recovery and a check that the web serves the journal head.
//   RepeatedSwitchesInTheRealWebHost     N (>= 20, MIMAMSA_V3A_SWITCHES) generation switches A->B->A... through the
//                                        production tool while readers run; after each switch the released slot, its
//                                        generation and its AppServices must be COLLECTED in the web process (weak
//                                        references taken by GenerationHost in a NoInlining helper, read through
//                                        /api/diag/memory?gc=1), the released generation's SQLite files must have no open
//                                        handle (Windows), and native handles, private bytes and the GC heap must plateau.
// Evidence (when MIMAMSA_V3A_EVIDENCE_DIR is set): v3a_life_journeys.json and v3a_life_switches_<config>.json.
using System.Diagnostics;
using System.Net;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Tests.Activation;
using Npgsql;

namespace Mimamsa.Tests;

/// Disposable V3A lifecycle databases: prefix v3a_life_ only (guarded); pool size 10 or less.
static class V3aLifePg
{
    static string AppDsn => Environment.GetEnvironmentVariable("MIMAMSA_TEST_DB") ?? throw new InvalidOperationException("MIMAMSA_TEST_DB is required");
    static string AdminBase => Environment.GetEnvironmentVariable("MIMAMSA_TEST_PG_ADMIN") is { Length: > 0 } a ? a : AppDsn;
    public static string OwnerDsn(string db) => new NpgsqlConnectionStringBuilder(AppDsn) { Database = db, MaxPoolSize = 10 }.ConnectionString;
    static string AdminDsn(string db) => new NpgsqlConnectionStringBuilder(AdminBase) { Database = db, MaxPoolSize = 2 }.ConnectionString;
    static void Guard(string name)
    {
        if (!name.StartsWith("v3a_life_", StringComparison.Ordinal) || name.Any(ch => !(char.IsAsciiLetterLower(ch) || char.IsAsciiDigit(ch) || ch == '_')))
            throw new InvalidOperationException("only disposable v3a_life_ databases may be created or dropped");
    }
    static async Task ExecAsync(string dsn, string sql)
    {
        await using var c = new NpgsqlConnection(dsn);
        await c.OpenAsync();
        await using var cmd = new NpgsqlCommand(sql, c);
        await cmd.ExecuteNonQueryAsync();
    }
    public static async Task CreateAsync(string name)
    {
        Guard(name);
        var owner = new NpgsqlConnectionStringBuilder(AppDsn).Username!;
        await ExecAsync(AdminDsn("postgres"), $"CREATE DATABASE \"{name}\" OWNER \"{owner}\"");
    }
    public static async Task DropAsync(string name)
    {
        Guard(name);
        NpgsqlConnection.ClearAllPools();
        await ExecAsync(AdminDsn("postgres"), $"DROP DATABASE IF EXISTS \"{name}\" WITH (FORCE)");
    }
}

public class V3aActivationLifecycleTests
{
    const string G1 = "R13-syn-fixture-20261125-00000001", G2 = "R13-syn-fixture-20261125-00000002";
    const string DocA = "syn-j-allow";
    const string ActEnv = "V3A_LIFE_ACTIVATION_DSN";   // the tool reads its connection string from this variable (never argv)

    /// One disposable activation-enabled installation: SYN site copy, web and activation databases, signed exclusion
    /// store, channel key, the web service, and the production tool / crash host bound to them.
    sealed class Install : IAsyncDisposable
    {
        public readonly string R = Convert.ToHexString(RandomNumberGenerator.GetBytes(4)).ToLowerInvariant();
        public string WebDb => "v3a_life_web_" + R;
        public string ActDb => "v3a_life_act_" + R;
        public string Site = "", Work = "", Pipe = "";
        public SiteLayout Layout = null!;
        public Cp1Web? Web;
        public readonly List<Cp1Web> Dead = new();
        public Dictionary<string, string> WebEnv = new();
        public string TextDir => Path.Combine(Work, "text");
        public string IndexDir => Path.Combine(Work, "index");

        public static async Task<Install> CreateAsync(string label)
        {
            var i = new Install();
            await V3aLifePg.CreateAsync(i.WebDb);
            await V3aLifePg.CreateAsync(i.ActDb);
            i.Site = Syn.CopySite();
            i.Work = Path.Combine(TestDirs.Base, $"v3a-life-{label}-" + i.R);
            Directory.CreateDirectory(i.Work);
            var layout = i.Layout = new SiteLayout(i.Site);
            Directory.CreateDirectory(layout.StateDir);
            File.WriteAllText(Path.Combine(layout.StateDir, StagingMarker.SimulationFlag), "V3A lifecycle journey (B06 harness markers)");
            var cat = new GenerationCatalog(layout);
            cat.StageGeneration(G1, 0, lexicalOnly: true);
            cat.StageGeneration(G2, 0, lexicalOnly: true);
            var key = new DevRegisterKey();
            Directory.CreateDirectory(Path.GetDirectoryName(layout.TrustListPath)!);
            File.WriteAllBytes(layout.TrustListPath, DevRegisterKey.TrustList((key, ["register"], false)));
            Directory.CreateDirectory(layout.ExclusionsDir);
            var store = new DevExclusionStore(layout.ExclusionsDir, key);
            layout.Initialise(G1, null, store.Append([]));
            new FileActivationDatabase(layout.FileDbPath).Initialise(G1);
            Directory.CreateDirectory(Path.GetDirectoryName(layout.ChannelKeyPath)!);
            File.WriteAllBytes(layout.ChannelKeyPath, RandomNumberGenerator.GetBytes(32)); if (!File.Exists(Mimamsa.Core.Activation.SiteKind.PathOf(layout))) File.WriteAllText(Mimamsa.Core.Activation.SiteKind.PathOf(layout), "development\n");   // as an installer leaves it
            i.Pipe = "mimamsa-v3a-life-" + i.R;
            i.WebEnv = new Dictionary<string, string>
            {
                ["Mimamsa__Site"] = i.Site, ["Mimamsa__Db"] = V3aLifePg.OwnerDsn(i.WebDb), ["Mimamsa__Test__Enabled"] = "true",
                ["Mimamsa__Test__Users__0"] = "reader:User:reader-password-1", ["Mimamsa__Test__Users__1"] = "admin:Admin:admin-password-1",
                ["Mimamsa__RestrictedRegister"] = ServiceFixture.RegisterPath, ["Mimamsa__Login__ThrottlePerSource"] = "1000",
                ["Mimamsa__Activation__Enabled"] = "true", ["Mimamsa__Activation__RepeatedLiveSwitching"] = "UNQUALIFIED_ENABLED", ["Mimamsa__Activation__DevelopmentTrust"] = "true",
                ["Mimamsa__Activation__Pipe"] = i.Pipe, ["Mimamsa__Activation__KeyFile"] = layout.ChannelKeyPath,
                ["Mimamsa__Text__Store"] = "disk", ["Mimamsa__Text__Dir"] = i.TextDir,
                ["Mimamsa__Search__Engine"] = "disk", ["Mimamsa__Search__IndexDir"] = i.IndexDir,
                ["Mimamsa__Diagnostics__Enabled"] = "true",
            };
            return i;
        }

        public async Task<Cp1Web> StartWebAsync(Dictionary<string, string>? extra = null)
        {
            var env = new Dictionary<string, string>(WebEnv);
            if (extra is not null) foreach (var (k, v) in extra) env[k] = v;
            var w = await Cp1Web.StartAsync(env);
            if (extra is null) Web = w;
            return w;
        }

        public async Task KillWebAsync()
        {
            if (Web is null) return;
            try { Web.Process!.Kill(entireProcessTree: true); Web.Process.WaitForExit(10_000); } catch (InvalidOperationException) { }
            Dead.Add(Web);
            Web = null;
            await Task.CompletedTask;
        }

        IDictionary<string, string> ToolEnv(IDictionary<string, string>? env)
        {
            var d = new Dictionary<string, string>(env ?? new Dictionary<string, string>()) { [ActEnv] = V3aLifePg.OwnerDsn(ActDb) };
            return d;
        }

        public string[] Common(string writer) =>
            ["--site", Site, "--pipe", Pipe, "--writer", writer, "--development", "--channel-timeout", "30", "--pg-env", ActEnv];

        /// The PRODUCTION activation tool (one JSON line, exit code).
        public (int code, JsonObject json) Tool(string cmd, string writer, params string[] extra)
        {
            using var p = Proc.Start(Proc.ToolDll, [cmd, .. Common(writer), .. extra], ToolEnv(null));
            int code = p.Exit(120);
            var last = p.All.LastOrDefault(l => l.StartsWith('{')) ?? throw new Xunit.Sdk.XunitException("no JSON from the tool; stderr: " + p.Err);
            return (code, JsonNode.Parse(last)!.AsObject());
        }

        /// The crash test host (the same CLI) paused at `step`.
        public Proc HostPausedAt(string cmd, string writer, string step, string? continueFile, params string[] extra)
        {
            var env = new Dictionary<string, string> { ["MIMAMSA_ACTIVATION_PAUSE_AT"] = step };
            if (continueFile is not null) env["MIMAMSA_ACTIVATION_CONTINUE_FILE"] = continueFile;
            var p = Proc.Start(Proc.HostDll, [cmd, .. Common(writer), .. extra], ToolEnv(env));
            p.WaitFor(l => l == "PAUSED " + step, 120);
            return p;
        }

        public JsonObject Status()
        {
            using var p = Proc.Start(Proc.ToolDll, ["status", "--site", Site, "--development"]);
            p.Exit();
            return JsonNode.Parse(p.All.Last(l => l.StartsWith('{')))!.AsObject();
        }

        public async ValueTask DisposeAsync()
        {
            if (Web is not null) await Web.DisposeAsync();
            foreach (var d in Dead) await d.DisposeAsync();
            NpgsqlConnection.ClearAllPools();
            foreach (var db in new[] { WebDb, ActDb })
                try { await V3aLifePg.DropAsync(db); } catch (Exception e) { Console.Error.WriteLine("v3a cleanup: " + e.GetType().Name); }
            TestDirs.Delete(Site);
            TestDirs.Delete(Work);
        }
    }

    static async Task<(HttpClient c, string csrf)> Login(Cp1Web w, string user)
    {
        var c = new HttpClient(new HttpClientHandler { UseCookies = true, CookieContainer = new CookieContainer(), AllowAutoRedirect = false }) { BaseAddress = new Uri(w.Base) };
        var r = await c.PostAsJsonAsync("/api/login", new { username = user, password = $"{user}-password-1" });
        r.EnsureSuccessStatusCode();
        return (c, (string)JsonNode.Parse(await r.Content.ReadAsStringAsync())!["csrf"]!);
    }

    static async Task<HttpResponseMessage> Post(HttpClient c, string? csrf, string url, object body)
    {
        var m = new HttpRequestMessage(HttpMethod.Post, url) { Content = JsonContent.Create(body) };
        if (csrf is not null) m.Headers.Add("X-CSRF-Token", csrf);
        return await c.SendAsync(m);
    }

    static string Gen(HttpResponseMessage r) => r.Headers.TryGetValues("X-Mimamsa-Generation", out var v) ? v.Single() : "";

    /// Polls until the web serves `gen` (200 on /api/session with that generation header), up to `seconds`.
    static async Task<(bool ok, string last)> ServesAsync(HttpClient c, string gen, int seconds = 60)
    {
        string last = "";
        for (var until = DateTime.UtcNow.AddSeconds(seconds); DateTime.UtcNow < until; await Task.Delay(100))
        {
            try
            {
                var r = await c.GetAsync("/api/session");
                last = $"{(int)r.StatusCode} {Gen(r)}";
                if (r.StatusCode == HttpStatusCode.OK && Gen(r) == gen) return (true, last);
            }
            catch (HttpRequestException e) { last = e.GetType().Name; }
        }
        return (false, last);
    }

    static async Task<HttpStatusCode> StatusOf(HttpClient c, string url) => (await c.GetAsync(url)).StatusCode;

    static void WriteEvidence(string name, JsonNode o)
    {
        if (Environment.GetEnvironmentVariable("MIMAMSA_V3A_EVIDENCE_DIR") is not { Length: > 0 } dir) return;
        Directory.CreateDirectory(dir);
        File.WriteAllText(Path.Combine(dir, name), o.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }) + "\n");
    }

    static string Config => new DirectoryInfo(AppContext.BaseDirectory).Parent!.Name;   // bin/<Config>/net10.0

    // ======================================================================= R1 restricted profile at the web host
    // Fable review of the R1 enforcement, finding 5: the DEFAULT wiring (no RepeatedLiveSwitching key) through the real
    // Program, control pipe, GenerationHost and production tool.
    [Fact]
    public async Task R1DefaultProfileAllowsOneInProcessChangeAndRefusesTheNextUntilRestart()
    {
        await using var inst = await Install.CreateAsync("r1-default");
        inst.WebEnv.Remove("Mimamsa__Activation__RepeatedLiveSwitching");   // default = RESTRICTED (one change)
        var web = await inst.StartWebAsync();
        Assert.True(web.Logged("live switches per process: 1"), string.Join("\n", web.LogSnapshot()));
        var (rc, _) = await Login(web, "reader");
        var s0 = await ServesAsync(rc, G1, 30);
        Assert.True(s0.ok, s0.last);

        var (c1, j1) = inst.Tool("activate", "r1-writer-1", "--to", G2);
        Assert.True(c1 == 0 && (bool)j1["ok"]!, j1.ToJsonString());
        var s1 = await ServesAsync(rc, G2);
        Assert.True(s1.ok, s1.last);

        var st = inst.Status();
        int steps = st["journal_steps"]!.AsArray().Count;
        var (c2, j2) = inst.Tool("rollback", "r1-writer-1", "--to", G1);
        Assert.True(c2 != 0 && !(bool)j2["ok"]!, j2.ToJsonString());
        Assert.Equal("RESTART_REQUIRED", (string?)j2["code"]);
        var st2 = inst.Status();
        Assert.Equal(steps, st2["journal_steps"]!.AsArray().Count);         // nothing journaled
        Assert.True((string?)st2["state"] == "OPEN" && (string?)st2["knowledge"] == G2 && st2["in_flight"] is null, st2.ToJsonString());
        var still = await ServesAsync(rc, G2, 5);                            // the activated generation keeps serving
        Assert.True(still.ok, still.last);

        // controlled restart: the new process starts on the journal head and may change generation once again
        await inst.KillWebAsync();
        web = await inst.StartWebAsync();
        (rc, _) = await Login(web, "reader");
        var s3 = await ServesAsync(rc, G2, 30);
        Assert.True(s3.ok, s3.last);
        var (c4, j4) = inst.Tool("rollback", "r1-writer-1", "--to", G1);
        Assert.True(c4 == 0 && (bool)j4["ok"]!, j4.ToJsonString());
        var s4 = await ServesAsync(rc, G1);
        Assert.True(s4.ok, s4.last);
    }

    [Theory]
    [InlineData("UNQUALIFIED_ENABLED", "false", "is refused under the production trust list")]
    [InlineData("unlimited", "true", "must be RESTRICTED or UNQUALIFIED_ENABLED")]
    public async Task R1TheHostRefusesToStartWithTheUnqualifiedOptInUnderProductionTrustOrAnUnknownValue(string value, string devTrust, string expected)
    {
        await using var inst = await Install.CreateAsync("r1-refuse");
        inst.WebEnv["Mimamsa__Activation__RepeatedLiveSwitching"] = value;
        inst.WebEnv["Mimamsa__Activation__DevelopmentTrust"] = devTrust;
        var ex = await Assert.ThrowsAsync<InvalidOperationException>(() => inst.StartWebAsync());
        Assert.Contains(expected, ex.Message);
    }

    // =================================================================================================== (b) journeys
    [Fact]
    public async Task ActivationEnabledHttpJourneys()
    {
        var journeys = new JsonArray();
        var evidence = new JsonObject
        {
            ["acceptance_level"] = "FIXTURE (SG-5): SYN site copy, simulation-unbound staging markers, development trust, disposable v3a_life_* databases; no gate closed on real data",
            ["config"] = Config, ["journeys"] = journeys,
        };
        JsonObject? current = null;
        void Journey(string name) { current = new JsonObject { ["journey"] = name, ["checks"] = new JsonArray(), ["pass"] = true }; journeys.Add(current); }
        void Check(string name, bool ok, string? detail = null)
        {
            current!["checks"]!.AsArray().Add(new JsonObject { ["check"] = name, ["ok"] = ok, ["detail"] = detail });
            if (!ok) current["pass"] = false;
            Assert.True(ok, $"{current["journey"]}: {name}" + (detail is null ? "" : ": " + detail));
        }
        await using var inst = await Install.CreateAsync("journeys");
        try
        {
            var web = await inst.StartWebAsync();
            var (rc, rcsrf) = await Login(web, "reader");
            var (ac, acsrf) = await Login(web, "admin");
            var anon = new HttpClient { BaseAddress = new Uri(web.Base) };

            // ------------------------------------------------------------------ safeguards under activation
            Journey("safeguards_access");
            Check("anonymous_search_401", await StatusOf(anon, "/api/search?q=decision") == HttpStatusCode.Unauthorized);
            Check("anonymous_document_401", await StatusOf(anon, $"/api/documents/{DocA}") == HttpStatusCode.Unauthorized);
            Check("anonymous_admin_overview_401", await StatusOf(anon, "/api/admin/overview") == HttpStatusCode.Unauthorized);
            Check("user_admin_overview_403", await StatusOf(rc, "/api/admin/overview") == HttpStatusCode.Forbidden);
            Check("user_admin_audit_403", await StatusOf(rc, "/api/admin/audit") == HttpStatusCode.Forbidden);
            Check("user_admin_accounts_403", await StatusOf(rc, "/api/admin/accounts") == HttpStatusCode.Forbidden);
            var uw = await Post(rc, rcsrf, "/api/admin/withdraw", new { doc_id = DocA, reason = "user attempt (must be refused)" });
            Check("user_withdraw_403", uw.StatusCode == HttpStatusCode.Forbidden, $"{(int)uw.StatusCode}");
            var ur = await Post(rc, rcsrf, "/api/admin/reinstate", new { doc_id = DocA, reason = "user attempt (must be refused)" });
            Check("user_reinstate_403", ur.StatusCode == HttpStatusCode.Forbidden, $"{(int)ur.StatusCode}");
            var nocsrf = await Post(ac, null, "/api/admin/withdraw", new { doc_id = DocA, reason = "no CSRF token (must be refused)" });
            Check("admin_withdraw_without_csrf_403", nocsrf.StatusCode == HttpStatusCode.Forbidden, $"{(int)nocsrf.StatusCode}");
            Check("nothing_withdrawn_by_refused_attempts", await StatusOf(rc, $"/api/documents/{DocA}") == HttpStatusCode.OK);
            Check("admin_overview_200", await StatusOf(ac, "/api/admin/overview") == HttpStatusCode.OK);

            // ------------------------------------------------------------------ serve G1
            Journey("serve_initial_generation");
            var s0 = await ServesAsync(rc, G1, 10);
            Check("serves_g1", s0.ok, s0.last);
            var se = await rc.GetAsync("/api/search?q=decision");
            Check("search_200_on_g1", se.StatusCode == HttpStatusCode.OK && Gen(se) == G1, $"{(int)se.StatusCode} {Gen(se)}");
            Check("route_inventory_complete", web.Logged("route inventory complete"));

            // ------------------------------------------------------------------ activate G1 -> G2 (production tool, PG lock)
            Journey("activate_prepare_and_swap_to_second_generation");
            var (c1, j1) = inst.Tool("activate", "v3a-writer-1", "--to", G2);
            Check("tool_activate_ok", c1 == 0 && (bool)j1["ok"]!, j1.ToJsonString());
            var s1 = await ServesAsync(rc, G2);
            Check("serves_g2_in_process", s1.ok && web.Logged("target loaded and verified beside the serving generation"), s1.last);
            for (int i = 0; i < 100 && !web.Logged("previous generation released"); i++) await Task.Delay(50);
            Check("g1_released_after_swap", web.Logged("previous generation released"));
            var st1 = inst.Status();
            Check("journal_open_on_g2", (string?)st1["state"] == "OPEN" && (string?)st1["knowledge"] == G2 && st1["in_flight"] is null, st1.ToJsonString());

            // ------------------------------------------------------------------ withdraw / reinstate (Admin) + audit rows
            Journey("withdraw");
            var wd = await Post(ac, acsrf, "/api/admin/withdraw", new { doc_id = DocA, reason = "V3A lifecycle withdrawal journey" });
            Check("admin_withdraw_200", wd.StatusCode == HttpStatusCode.OK, $"{(int)wd.StatusCode}");
            Check("withdrawn_document_404", await StatusOf(rc, $"/api/documents/{DocA}") == HttpStatusCode.NotFound);
            var sr = await rc.GetStringAsync("/api/search?q=decision&page_size=50");
            Check("withdrawn_document_not_in_search", !(JsonNode.Parse(sr)!["documents"]?.AsObject().ContainsKey(DocA) ?? false));
            Journey("reinstate");
            var rs = await Post(ac, acsrf, "/api/admin/reinstate", new { doc_id = DocA, reason = "V3A lifecycle reinstatement journey" });
            var rsBody = await rs.Content.ReadAsStringAsync();
            Check("admin_reinstate_200", rs.StatusCode == HttpStatusCode.OK && (string?)JsonNode.Parse(rsBody)!["status"] == "reinstated", $"{(int)rs.StatusCode} {rsBody[..Math.Min(rsBody.Length, 160)]}");
            Check("reinstated_document_200", await StatusOf(rc, $"/api/documents/{DocA}") == HttpStatusCode.OK);
            Journey("audit_rows");
            var audit = JsonNode.Parse(await ac.GetStringAsync("/api/admin/audit"))!["rows"]!.AsArray();
            Check("audit_withdraw_row", audit.Any(x => (string?)x!["action"] == "withdraw" && (string?)x["object"] == DocA));
            Check("audit_reinstate_row", audit.Any(x => (string?)x!["action"] == "reinstate" && (string?)x["object"] == DocA));
            Check("audit_rows_attributed", audit.Where(x => (string?)x!["action"] is "withdraw" or "reinstate").All(x => x!["actor"] is not null));

            // ------------------------------------------------------------------ rollback G2 -> G1, re-activate G1 -> G2
            Journey("rollback");
            var (c2, j2) = inst.Tool("rollback", "v3a-writer-1", "--to", G1);
            Check("tool_rollback_ok", c2 == 0 && (bool)j2["ok"]!, j2.ToJsonString());
            var s2 = await ServesAsync(rc, G1);
            Check("serves_g1_after_rollback", s2.ok, s2.last);
            Check("reinstated_document_still_served_after_rollback", await StatusOf(rc, $"/api/documents/{DocA}") == HttpStatusCode.OK);
            Journey("reactivate");
            var (c3, j3) = inst.Tool("activate", "v3a-writer-1", "--to", G2);
            Check("tool_activate_again_ok", c3 == 0 && (bool)j3["ok"]!, j3.ToJsonString());
            var s3 = await ServesAsync(rc, G2);
            Check("serves_g2_again", s3.ok, s3.last);

            // ------------------------------------------------------------------ tool killed during prepare (PREPARED + ACK, no BEGIN)
            Journey("tool_killed_during_prepare_then_recover");
            int entries0 = inst.Status()["journal_steps"]!.AsArray().Count;
            using (var tool = inst.HostPausedAt("activate", "v3a-writer-2", "PRE_BEGIN", null, "--to", G1))
            {
                var during = await rc.GetAsync("/api/session");
                Check("admission_stopped_after_ack", during.StatusCode == HttpStatusCode.ServiceUnavailable, $"{(int)during.StatusCode}");
                tool.Kill();
            }
            var (c4, j4) = inst.Tool("recover", "v3a-writer-3");
            Check("production_recover_ok", c4 == 0 && (bool)j4["ok"]!, j4.ToJsonString());
            var st4 = inst.Status();
            Check("nothing_journaled_for_the_killed_prepare", st4["journal_steps"]!.AsArray().Count == entries0 && (string?)st4["knowledge"] == G2
                  && (string?)st4["state"] == "OPEN" && st4["in_flight"] is null, st4.ToJsonString());
            var s4 = await ServesAsync(rc, G2);
            Check("serves_unchanged_head_g2", s4.ok, s4.last);

            // ------------------------------------------------------------------ web killed during prepare (target prepared beside)
            Journey("web_killed_during_prepare_then_restart");
            var cont = Path.Combine(inst.Work, "continue-web-kill");
            using (var tool = inst.HostPausedAt("activate", "v3a-writer-4", "PRE_BEGIN", cont, "--to", G1))
            {
                await inst.KillWebAsync();                     // TerminateProcess while G1 is prepared beside G2
                File.WriteAllText(cont, "go");                 // the tool carries on: BEGIN .. OPEN; the participant is gone
                int code = tool.Exit(120);
                var last = tool.All.LastOrDefault(l => l.StartsWith('{')) ?? "{}";
                Check("tool_completes_without_participant", code == 0 && (bool?)JsonNode.Parse(last)!["ok"] == true, $"exit {code} {last}");
            }
            web = await inst.StartWebAsync();
            (rc, rcsrf) = await Login(web, "reader");
            (ac, acsrf) = await Login(web, "admin");
            var s5 = await ServesAsync(rc, G1);
            Check("restarted_web_serves_the_journal_head_g1", s5.ok, s5.last);
            var st5 = inst.Status();
            Check("journal_open_on_g1", (string?)st5["state"] == "OPEN" && (string?)st5["knowledge"] == G1 && st5["in_flight"] is null, st5.ToJsonString());

            // ------------------------------------------------------------------ tool killed during the swap (POINTER_WRITTEN)
            Journey("tool_killed_during_swap_then_recover");
            using (var tool = inst.HostPausedAt("activate", "v3a-writer-5", "POINTER_WRITTEN", null, "--to", G2))
            {
                Check("not_serving_mid_swap", (await rc.GetAsync("/api/session")).StatusCode == HttpStatusCode.ServiceUnavailable);
                tool.Kill();
            }
            var mid = await rc.GetAsync("/api/session");
            Check("refuses_while_in_flight", mid.StatusCode == HttpStatusCode.ServiceUnavailable, $"{(int)mid.StatusCode}");
            var (c6, j6) = inst.Tool("recover", "v3a-writer-6");
            Check("production_recover_rolls_forward", c6 == 0 && (bool)j6["ok"]! && (string?)j6["knowledge"] == G2, j6.ToJsonString());
            var s6 = await ServesAsync(rc, G2);
            Check("serves_g2_after_recovery", s6.ok, s6.last);

            // ------------------------------------------------------------------ web killed during the swap (DECIDED), restart, recover
            Journey("web_killed_during_swap_then_restart_and_recover");
            using (var tool = inst.HostPausedAt("rollback", "v3a-writer-7", "DECIDED", null, "--to", G1))
            {
                await inst.KillWebAsync();
                tool.Kill();                                   // both processes gone mid-switch
            }
            web = await inst.StartWebAsync();
            var anon2 = new HttpClient { BaseAddress = new Uri(web.Base) };
            var mid2 = await anon2.GetAsync("/api/session");   // pinned before authentication: 503 while in flight
            Check("restarted_web_refuses_while_in_flight", mid2.StatusCode == HttpStatusCode.ServiceUnavailable, $"{(int)mid2.StatusCode}");
            var (c7, j7) = inst.Tool("recover", "v3a-writer-8");
            Check("production_recover_after_double_kill", c7 == 0 && (bool)j7["ok"]! && (string?)j7["knowledge"] == G1, j7.ToJsonString());
            (rc, rcsrf) = await Login(web, "reader");
            var s7 = await ServesAsync(rc, G1);
            Check("serves_g1_after_recovery", s7.ok, s7.last);

            // ------------------------------------------------------------------ poisoned writer (stuck heartbeat), takeover and recovery
            Journey("writer_poisoned_then_recover");
            using (var stuck = Proc.Start(Proc.HostDll, ["stuck-heartbeat", "--site", inst.Site]))
            {
                var line = stuck.WaitFor(l => l.StartsWith("STUCK ", StringComparison.Ordinal), 120);
                Check("stuck_writer_poisoned", line.EndsWith(" WRITER_POISONED", StringComparison.Ordinal), line);
                // no transaction was begun: the head is unchanged, so the web keeps serving it (the marker stays OPEN) ...
                var during = await rc.GetAsync("/api/session");
                Check("serving_continues_no_transaction_begun", during.StatusCode == HttpStatusCode.OK && Gen(during) == G1, $"{(int)during.StatusCode} {Gen(during)}");
                // ... and no other writer may act while the poisoned writer's lease is live (single writer)
                var (cc, jc) = inst.Tool("activate", "v3a-writer-contender", "--to", G2);
                Check("second_writer_refused_lock_contended", cc == 2 && (string?)jc["code"] == "LOCK_CONTENDED", jc.ToJsonString());
                Check("head_unchanged_while_contended", (string?)inst.Status()["knowledge"] == G1);
                stuck.Kill();
            }
            var (c8, j8) = inst.Tool("recover", "v3a-writer-9");
            Check("takeover_recovery_ok", c8 == 0 && (bool)j8["ok"]!, j8.ToJsonString());
            var s8 = await ServesAsync(rc, G1);
            Check("serves_g1_after_takeover", s8.ok, s8.last);
            var (c9, j9) = inst.Tool("activate", "v3a-writer-9", "--to", G2);
            Check("activation_after_takeover_ok", c9 == 0 && (bool)j9["ok"]!, j9.ToJsonString());
            var s9 = await ServesAsync(rc, G2);
            Check("serves_g2_after_takeover_activation", s9.ok, s9.last);

            // ------------------------------------------------------------------ no passage embedding under activation (start-up refusals)
            Journey("no_passage_embedding_under_activation");
            foreach (var (name, extra) in new[]
            {
                ("hybrid_cache_dir", new Dictionary<string, string> { ["Mimamsa__Hybrid__Enabled"] = "true", ["Mimamsa__Hybrid__CacheDir"] = Path.Combine(inst.Work, "embcache"),
                                                                       ["Mimamsa__Activation__Pipe"] = inst.Pipe + "-refusal" }),
                ("provision_hybrid", new Dictionary<string, string> { ["Mimamsa__Search__ProvisionHybrid__Enabled"] = "true", ["Mimamsa__Activation__Pipe"] = inst.Pipe + "-refusal" }),
            })
            {
                string msg;
                try { var w = await inst.StartWebAsync(extra); await w.DisposeAsync(); msg = "started"; }
                catch (InvalidOperationException e) { msg = e.Message; }
                Check("refused_" + name, msg.Contains("SITE_EMBEDDING_REFUSED", StringComparison.Ordinal), msg[..Math.Min(msg.Length, 200)]);
            }
            Check("serving_web_never_embedded_passages", !web.Logged("embedding passages") && !web.Logged("passages embedded on site:"));
            Check("cache_dir_not_created", !Directory.Exists(Path.Combine(inst.Work, "embcache")));
        }
        finally
        {
            evidence["all_pass"] = journeys.All(j => (bool)j!["pass"]!);
            WriteEvidence($"v3a_life_journeys_{Config}.json", evidence);
        }
    }

    // =================================================================================================== (c) lifecycle
    static JsonObject Diag(HttpClient c) => JsonNode.Parse(c.GetStringAsync("/api/diag/memory?gc=1").GetAwaiter().GetResult())!.AsObject();

    /// SQLite files of `gen` under the text and index directories that cannot be opened exclusively (an open handle in the
    /// web process). Windows only (POSIX has no mandatory share modes).
    static (int files, List<string> locked) OpenHandlesOn(Install inst, string gen)
    {
        var files = new[] { inst.TextDir, inst.IndexDir }.Where(Directory.Exists)
            .SelectMany(d => Directory.EnumerateFiles(d, "*", SearchOption.AllDirectories))
            .Where(f => f.Contains(gen, StringComparison.Ordinal) && (f.EndsWith(".sqlite", StringComparison.Ordinal) || f.EndsWith(".db", StringComparison.Ordinal)))
            .ToList();
        var locked = new List<string>();
        foreach (var f in files)
        {
            try { using var fs = new FileStream(f, FileMode.Open, FileAccess.ReadWrite, FileShare.None); }
            catch (IOException) { locked.Add(Path.GetFileName(Path.GetDirectoryName(f)!) + "/" + Path.GetFileName(f)); }
        }
        return (files.Count, locked);
    }

    [Fact]
    public async Task RepeatedSwitchesInTheRealWebHostReleaseEverySlotAndPlateau()
    {
        int n = int.TryParse(Environment.GetEnvironmentVariable("MIMAMSA_V3A_SWITCHES"), out var ns) && ns >= 20 ? ns : 20;
        var samples = new JsonArray();
        var evidence = new JsonObject
        {
            ["acceptance_level"] = "FIXTURE (SG-5): real Mimamsa.Web process with activation, real GenerationHost slots (AppServices, ActivationBoundary, disk text store, disk index, graph); SYN generations",
            ["config"] = Config, ["switches"] = n, ["samples"] = samples,
        };
        await using var inst = await Install.CreateAsync("switches");
        var web = await inst.StartWebAsync();
        var (rc, _) = await Login(web, "reader");
        var proc = web.Process!;
        var stop = new CancellationTokenSource();
        long ok = 0, notServing = 0, other = 0;
        var mixed = 0;
        var readers = Enumerable.Range(0, 2).Select(k => Task.Run(async () =>
        {
            var urls = new[] { "/api/search?q=decision", "/api/library", "/api/session", "/api/statutes" };
            int i = k;
            while (!stop.IsCancellationRequested)
            {
                try
                {
                    var r = await rc.GetAsync(urls[i++ % urls.Length]);
                    if (r.StatusCode == HttpStatusCode.OK) { Interlocked.Increment(ref ok); if (Gen(r) is not (G1 or G2)) Interlocked.Increment(ref mixed); }
                    else if (r.StatusCode == HttpStatusCode.ServiceUnavailable) Interlocked.Increment(ref notServing);
                    else Interlocked.Increment(ref other);
                }
                catch (HttpRequestException) { Interlocked.Increment(ref other); }
                await Task.Delay(10);
            }
        })).ToList();
        try
        {
            var d0 = Diag(rc);
            proc.Refresh();
            evidence["baseline"] = new JsonObject
            {
                ["handles_external"] = proc.HandleCount, ["private_mb"] = Math.Round(proc.PrivateMemorySize64 / 1048576.0, 1),
                ["gc_heap_size_mb"] = d0["gc_heap_size_mb"]!.DeepClone(), ["managed_heap_mb"] = d0["managed_heap_mb"]!.DeepClone(),
            };
            var sw = Stopwatch.StartNew();
            var retained = new List<string>();
            var handleProblems = new List<string>();
            for (int i = 1; i <= n; i++)
            {
                var to = i % 2 == 1 ? G2 : G1;
                var from = i % 2 == 1 ? G1 : G2;
                var t0 = sw.ElapsedMilliseconds;
                var (code, j) = inst.Tool(i % 2 == 1 ? "activate" : "rollback", "v3a-switcher", "--to", to);
                Assert.True(code == 0 && (bool)j["ok"]!, $"switch {i}: {j.ToJsonString()}");
                var sv = await ServesAsync(rc, to);
                Assert.True(sv.ok, $"switch {i}: {sv.last}");
                var switchMs = sw.ElapsedMilliseconds - t0;
                // the previous slot is released when its last request lease goes (readers are short)
                JsonObject d = Diag(rc);
                for (int w = 0; w < 200 && (long)d["released_slots"]!["releases_total"]! < i; w++) { await Task.Delay(50); d = Diag(rc); }
                var rel = d["released_slots"]!.AsObject();
                Assert.True((long)rel["releases_total"]! >= i, $"switch {i}: only {rel["releases_total"]} releases");
                // Diag(?gc=1) ran a full blocking compacting collection and waited for finalizers before reading these
                int slotsAlive = (int)rel["slots_alive"]!, payloadsAlive = (int)rel["payloads_alive"]!, servicesAlive = (int)rel["services_alive"]!;
                var (files, locked) = OperatingSystem.IsWindows() ? OpenHandlesOn(inst, from) : (0, new List<string>());
                proc.Refresh();
                samples.Add(new JsonObject
                {
                    ["switch"] = i, ["to"] = to == G1 ? "G1" : "G2", ["switch_ms"] = switchMs,
                    ["releases_total"] = rel["releases_total"]!.DeepClone(), ["tracked"] = rel["tracked"]!.DeepClone(),
                    ["slots_alive"] = slotsAlive, ["payloads_alive"] = payloadsAlive, ["services_alive"] = servicesAlive,
                    ["released_generation_sqlite_files"] = files, ["released_generation_files_locked"] = locked.Count,
                    ["handles_external"] = proc.HandleCount, ["handles_diag"] = d["handles"]!.DeepClone(),
                    ["private_mb_external"] = Math.Round(proc.PrivateMemorySize64 / 1048576.0, 1), ["private_mb"] = d["private_mb"]!.DeepClone(),
                    ["working_set_mb"] = d["working_set_mb"]!.DeepClone(), ["gc_heap_size_mb"] = d["gc_heap_size_mb"]!.DeepClone(),
                    ["managed_heap_mb"] = d["managed_heap_mb"]!.DeepClone(), ["gc_committed_mb"] = d["gc_committed_mb"]!.DeepClone(),
                    ["threads"] = d["threads"]!.DeepClone(),
                });
                samples[^1]!["alive_mask"] = rel["alive_mask"]!.DeepClone();
                if (slotsAlive + payloadsAlive + servicesAlive > 0) retained.Add($"switch {i}: slots {slotsAlive}, generations {payloadsAlive}, services {servicesAlive} (mask {rel["alive_mask"]})");
                if (OperatingSystem.IsWindows() && (files == 0 || locked.Count > 0)) handleProblems.Add($"switch {i}: {files} files, open: {string.Join(",", locked)}");
            }
            stop.Cancel();
            await Task.WhenAll(readers);
            // ----- plateau: cycles after a warm-up of 4; the last window must not exceed the first window by more than a
            // small tolerance (a leaked generation per cycle would add its handles and memory every cycle)
            double V(int i, string k) => double.Parse(samples[i - 1]![k]!.ToJsonString(), System.Globalization.CultureInfo.InvariantCulture);
            int w0 = 5, mid = (n + w0) / 2;
            double Max(string k, int a, int b) => Enumerable.Range(a, b - a + 1).Max(i => V(i, k));
            double Slope(string k)
            {
                var xs = Enumerable.Range(w0, n - w0 + 1).Select(i => (double)i).ToList();
                var ys = xs.Select(x => V((int)x, k)).ToList();
                double mx = xs.Average(), my = ys.Average();
                return xs.Zip(ys).Sum(p => (p.First - mx) * (p.Second - my)) / xs.Sum(x => (x - mx) * (x - mx));
            }
            var plateau = new JsonObject();
            foreach (var (k, tol) in new[] { ("handles_external", 24.0), ("private_mb_external", 24.0), ("gc_heap_size_mb", 8.0) })
            {
                double first = Max(k, w0, mid), last = Max(k, mid + 1, n), slope = Slope(k);
                bool pass = last <= first + tol;
                plateau[k] = new JsonObject { ["first_window_max"] = first, ["last_window_max"] = last, ["tolerance"] = tol, ["slope_per_switch"] = Math.Round(slope, 3), ["pass"] = pass };
            }
            evidence["plateau"] = plateau;
            evidence["readers"] = new JsonObject { ["ok"] = ok, ["not_serving_503"] = notServing, ["other"] = other, ["unknown_generation_header"] = mixed };
            evidence["wall_ms"] = sw.ElapsedMilliseconds;
            WriteEvidence($"v3a_life_switches_{Config}.json", evidence);
            // opt-in diagnosis (local only): a heap dump of the web process when a released slot is still reachable
            if (retained.Count > 0 && Environment.GetEnvironmentVariable("MIMAMSA_V3A_DUMP_DIR") is { Length: > 0 } dumpDir
                && Environment.GetEnvironmentVariable("MIMAMSA_V3A_DUMP_EXE") is { Length: > 0 } dumpExe)
            {
                Directory.CreateDirectory(dumpDir);
                var psi = new ProcessStartInfo(dumpExe, $"collect -p {proc.Id} --type Heap -o \"{Path.Combine(dumpDir, $"web_{Config}.dmp")}\"") { UseShellExecute = false };
                using var dp = Process.Start(psi)!;
                dp.WaitForExit(300_000);
            }
            evidence["retained"] = new JsonArray(retained.Select(x => (JsonNode?)x).ToArray());
            evidence["released_file_handle_problems"] = new JsonArray(handleProblems.Select(x => (JsonNode?)x).ToArray());
            WriteEvidence($"v3a_life_switches_{Config}.json", evidence);
            // every released slot, its generation and its services were collected (weak references, after a full GC)
            Assert.True(retained.Count == 0, "released generation slots still reachable: " + string.Join("; ", retained));
            Assert.True(handleProblems.Count == 0, "released generation files: " + string.Join("; ", handleProblems));
            Assert.Equal(0, mixed);
            Assert.Equal(0, other);
            Assert.True(ok > 4 * n, $"readers served {ok}");
            foreach (var (k, v) in plateau) Assert.True((bool)v!["pass"]!, $"{k} did not plateau: {v.ToJsonString()}");
        }
        finally
        {
            stop.Cancel();
            try { await Task.WhenAll(readers); } catch { }
            if (!evidence.ContainsKey("plateau")) WriteEvidence($"v3a_life_switches_{Config}.json", evidence);
        }
    }
}
