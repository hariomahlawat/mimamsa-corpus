// C16 MKR-1: OPERATIONS AT FULL-CORPUS SCALE on an ISOLATED development install (local only; never in CI). Runs only
// when app/b1/build/c16_s3_acceptance.py mkr1-ops points MIMAMSA_MKR1_OPS_CONTEXT at a context naming two
// development-signed releases of the same pinned corpus revision: B (FULL base) and D (a DELTA on B). Otherwise a no-op.
//
//   1  install-layout (measured preflight), db-setup (disposable c16s3c_ database and roles), signed exclusion channel
//   2  B: streaming import, production `stage`, journal init, web in activation mode; small baseline
//   3  site/user data that must survive (Studio document and note, Admin upload, site config, app user rows)
//   4  D applied FROM ITS DELTA (stage-only, no comparison copy), staged, then a LIVE generation switch B -> D through the
//      running web's control pipe with reader loops and a paused request (S3Acc.SwapWithReaders); memory sampled
//   5  withdrawal of a D-only judgment (doc id) and a B statute (copy hash); every inventory route swept (SurfaceMatrix)
//   6  encrypted backup and its verification
//   7  restore onto a FRESH database and FRESH roots (append-only stores from separate media), re-import (B FULL, D from
//      its delta), stage, recover; the restored web serves D with both withdrawals and the user data intact
//   8  rollback D -> B and activation B -> D again on the restored install: rollback never resurrects withdrawn material
//   9  retention (preflight, prune keep_previous 2)
// Reuses the S3-C / S3 acceptance helpers exactly as S3AcceptanceRealSample and S3cRealRestore do; adds no product code.
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.Install;
using Npgsql;

namespace Mimamsa.Tests.Install;

public partial class S3cRestoreJourneyTests
{
    [Fact]
    public async Task Mkr1ScaleOperations()
    {
        var ctxPath = Environment.GetEnvironmentVariable("MIMAMSA_MKR1_OPS_CONTEXT");
        if (string.IsNullOrEmpty(ctxPath)) return;   // only the MKR-1 operations driver runs this journey
        var ctx = Obj(ctxPath);
        string S(string k) => (string)ctx[k]!;
        string work = S("work");
        var rel = ctx["releases"]!.AsObject();
        string idB = (string)rel["B"]!["release_id"]!, idD = (string)rel["D"]!["release_id"]!;
        var checks = new JsonObject();
        var timings = new JsonObject();
        var memory = new JsonObject();
        var sizes = new JsonObject();
        void Check(string name, bool ok, string? detail = null)
        {
            checks[name] = detail is null ? ok : new JsonObject { ["ok"] = ok, ["detail"] = detail.Length > 600 ? detail[..600] : detail };
            Assert.True(ok, name + (detail is null ? "" : ": " + detail));
        }
        string level = (string?)ctx["acceptance_level"] ?? "FULL-CORPUS";
        var swaps = new JsonObject();
        var matrix = new JsonObject();
        var results = new JsonObject
        {
            ["acceptance_level"] = level, ["checks"] = checks, ["timings_ms"] = timings, ["memory"] = memory, ["sizes_bytes"] = sizes,
            ["swaps"] = swaps, ["surface_matrix"] = matrix,
            ["releases"] = new JsonObject { ["B"] = idB, ["D"] = idD },
        };
        var r = S3cPg.Rand();
        string prefixA = $"c16s3c_mk{r}_", prefixB = $"c16s3c_mk{r}b_", dbA = prefixA + "a", dbB = prefixB + "b";
        var rolesA = SiteRoles.For(prefixA); var rolesB = SiteRoles.For(prefixB);
        // the application runs on the default schema: its site tables (users, Studio) are backed up there too; graph
        // accelerator tables excluded; knowledge (kr_, knowledge) is never backed up (re-imported from media)
        string[] exclude = ["public.graph_generation", "public.graph_nodes", "public.graph_edges"];
        var cfgA = S3cDirs.Config(Path.Combine(work, "siteA"), db: dbA, prefix: prefixA, backupSchemas: ["public", "site"], exclude: exclude);
        var cfgB = S3cDirs.Config(Path.Combine(work, "siteB"), db: dbB, prefix: prefixB, backupSchemas: ["public", "site"], exclude: exclude);
        string cfA = Path.Combine(work, "install-A.json"), cfB = Path.Combine(work, "install-B.json");
        File.WriteAllBytes(cfA, cfgA.SourceBytes); File.WriteAllBytes(cfB, cfgB.SourceBytes);
        string secretsA = Path.Combine(work, "secrets-A"), secretsB = Path.Combine(work, "secrets-B");
        string Env(string label, string value) { var n = $"S3MK_{label}_{r}".ToUpperInvariant(); Environment.SetEnvironmentVariable(n, value); return n; }
        var adminEnv = Env("admin", S3cPg.AdminDsn("postgres"));
        var ownerEnv = Env("owner", S3cPg.OwnerDsn("postgres"));
        var pauseDir = Path.Combine(work, "pause");
        var health = TimeSpan.FromMinutes(20);   // full-corpus start-up (generation load, disk text store and index)
        const string ChannelTimeout = "900";      // seconds; the participant loads the target generation during PREPARE
        var webs = new List<Cp1Web>();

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
        static JsonObject LastJson(string output) => JsonNode.Parse(output.Split('\n').Last(l => l.TrimStart().StartsWith('{')))!.AsObject();
        string LoaderEnv(string secrets, SiteRoles roles, string db) =>
            Env("loader_" + db, S3cPg.RoleDsn(db, roles.Loader, File.ReadAllText(Path.Combine(secrets, roles.Loader + ".pw")).Trim()));
        static long DirBytes(string d) => Directory.Exists(d) ? new DirectoryInfo(d).EnumerateFiles("*", SearchOption.AllDirectories).Sum(f => f.Length) : 0;
        Dictionary<string, string> WebEnv(InstallConfig cfg, string db, string pipe)
        {
            var env = new Dictionary<string, string>
            {
                ["Mimamsa__Site"] = cfg.Root("site"), ["Mimamsa__Db"] = new NpgsqlConnectionStringBuilder(S3cPg.OwnerDsn(db)) { MaxPoolSize = 8 }.ConnectionString,
                ["Mimamsa__Test__Enabled"] = "true", ["Mimamsa__Test__Users__0"] = "reader:User:reader-password-1", ["Mimamsa__RestrictedRegister"] = S("register"),
                ["Mimamsa__Activation__Enabled"] = "true", ["Mimamsa__Activation__RepeatedLiveSwitching"] = "UNQUALIFIED_ENABLED", ["Mimamsa__Activation__DevelopmentTrust"] = "true", ["Mimamsa__Activation__Pipe"] = pipe,
                ["Mimamsa__Activation__KeyFile"] = cfg.Site.ChannelKeyPath,
                // one text-store and one index directory per install: generation-scoped, so a restart reuses what was built
                ["Mimamsa__Text__Store"] = "disk", ["Mimamsa__Text__Dir"] = Path.Combine(cfg.Root("text_store"), "web"),
                ["Mimamsa__Search__Engine"] = "disk", ["Mimamsa__Search__IndexDir"] = Path.Combine(cfg.Root("search_index"), "web"),
            };
            S3Acc.AddWebEnv(env, pauseDir);
            return env;
        }
        async Task<Cp1Web> Web(InstallConfig cfg, string db, string pipe, string timing)
        {
            var sw = Stopwatch.StartNew();
            var w = await Cp1Web.StartAsync(WebEnv(cfg, db, pipe), health);
            timings[timing] = sw.ElapsedMilliseconds;
            webs.Add(w);
            return w;
        }
        int webLogs = 0;
        // Diagnostics (C16 RR re-run): every web process's output is kept next to the results file (the in-memory log is
        // otherwise lost when the process stops), so a server-side failure can be traced to its exception.
        async Task StopAll()
        {
            foreach (var w in webs)
            {
                try { File.WriteAllLines(S("results") + $".web{++webLogs}.log", w.LogSnapshot()); } catch (IOException) { }
                await w.DisposeAsync();
            }
            webs.Clear();
        }
        static JsonObject GenJson(SiteLayout site, string id) => JsonNode.Parse(File.ReadAllText(Path.Combine(site.GenerationsDir, id, "generation.json")))!.AsObject();
        static HashSet<string> Servable(JsonObject g) => g["servable"]!["documents"]!.AsArray().Select(x => (string)x!).ToHashSet(StringComparer.Ordinal);
        static string E(string s) => Uri.EscapeDataString(s);
        string[] Act(SiteLayout site, string pipe, string cmd, string to) => [cmd, "--site", site.Root, "--to", to, "--pg-env", ownerEnv, "--knowledge-rows", "--development",
                                                                            "--pipe", pipe, "--key", site.ChannelKeyPath, "--keep-previous", "2", "--channel-timeout", ChannelTimeout];
        void Exclude(SiteLayout site, string[] what)
        {
            var reader = ActivationCli.Reader(site, production: false);
            var seq = reader.Read().Sequence!.Value + 1;
            ActivationEngine.AcceptExclusion(site, new SiteInspector(site, reader), () =>
            {
                var (c, outp) = Py(["exclude", "--site", site.Root, "--sequence", seq.ToString(), .. what]);
                if (c != 0) throw new InvalidOperationException("exclusion append failed: " + outp);
            });
        }
        async Task<JsonObject?> Diag(HttpClient h, bool gc)
        {
            try
            {
                var resp = await h.GetAsync("/api/diag/memory" + (gc ? "?gc=1" : ""));
                return resp.IsSuccessStatusCode ? JsonNode.Parse(await resp.Content.ReadAsStringAsync())!.AsObject() : null;
            }
            catch (Exception e) when (e is HttpRequestException or TaskCanceledException or System.Text.Json.JsonException) { return null; }
        }
        static JsonObject MemPick(JsonObject? d) => d is null ? new JsonObject { ["unavailable"] = true } : new JsonObject
        {
            ["working_set_mb"] = d["working_set_mb"]?.DeepClone(), ["private_mb"] = d["private_mb"]?.DeepClone(), ["managed_heap_mb"] = d["managed_heap_mb"]?.DeepClone(),
            ["gc_heap_size_mb"] = d["gc_heap_size_mb"]?.DeepClone(), ["gc_committed_mb"] = d["gc_committed_mb"]?.DeepClone(),
        };
        // a live switch through the running web's control pipe, with readers and a paused request (S3Acc.SwapWithReaders),
        // while /api/diag/memory is sampled every 250 ms (working set, managed heap) before, during and after it
        async Task<(int code, JsonObject o)> Swap(Cp1Web web, string label, string from, string to, string[] args, string journal)
        {
            using var h = new HttpClient { BaseAddress = new Uri(web.Base), Timeout = TimeSpan.FromSeconds(60) };
            var before = await Diag(h, true);
            var samples = new ConcurrentQueue<JsonObject>();
            using var stop = new CancellationTokenSource();
            var clock = Stopwatch.StartNew();
            var sampler = Task.Run(async () =>
            {
                while (!stop.IsCancellationRequested)
                {
                    var d = await Diag(h, false);
                    if (d is not null) { var m = MemPick(d); m["t_ms"] = clock.ElapsedMilliseconds; samples.Enqueue(m); }
                    try { await Task.Delay(250, stop.Token); } catch (TaskCanceledException) { }
                }
            });
            (int, JsonObject) res = default;
            long cliMs = 0;
            var ev = await S3Acc.SwapWithReaders(web, pauseDir, label, from, to, () => { var sw = Stopwatch.StartNew(); res = Cli(args); cliMs = sw.ElapsedMilliseconds; return res; }, journal, Check);
            await Task.Delay(1000);
            stop.Cancel();
            await sampler;
            var afterNoGc = await Diag(h, false);
            var afterGc = await Diag(h, true);
            var all = samples.ToList();
            double Peak(string k) => all.Select(s => (double?)s[k] ?? 0).DefaultIfEmpty(0).Max();
            var mem = new JsonObject
            {
                ["before_gc"] = MemPick(before), ["after_no_gc"] = MemPick(afterNoGc), ["after_gc"] = MemPick(afterGc),
                ["samples"] = all.Count, ["peak_working_set_mb"] = Peak("working_set_mb"), ["peak_private_mb"] = Peak("private_mb"),
                ["peak_managed_heap_mb"] = Peak("managed_heap_mb"), ["series"] = new JsonArray(all.Select(x => (JsonNode)x).ToArray()),
            };
            memory[label] = mem;
            ev["cli_ms"] = cliMs;
            swaps[label] = ev;
            timings["switch_" + label] = (long)ev["transition_ms"]!;
            return res;
        }

        try
        {
            // ================================================================ 1 INSTALL (isolated, disposable)
            var sw = Stopwatch.StartNew();
            var (code, o) = Cli("install-layout", "--config", cfA, "--payload", $"B=import={(string)rel["B"]!["bundle"]!}", "--payload", $"D=import={(string)rel["D"]!["bundle"]!}");
            Check("mk_install_layout_with_measured_preflight", code == 0 && (string?)o["record"]!["preflight"]!["result"] == "PASS", o.ToJsonString());
            results["install_preflight"] = o["record"]!["preflight"]!.DeepClone();
            (code, o) = Cli("db-setup", "--config", cfA, "--admin-env", adminEnv, "--owner-env", ownerEnv, "--secrets", secretsA, "--create-db");
            Check("mk_db_setup_hardened_probe_matrix", code == 0 && (bool)o["probe"]!["all_ok"]!, o.ToJsonString());
            timings["install"] = sw.ElapsedMilliseconds;
            var siteA = cfgA.Site;
            var (pc, po) = Py("setup-site", "--site", siteA.Root);
            Check("mk_signed_exclusion_channel", pc == 0, po);
            Directory.CreateDirectory(Path.GetDirectoryName(siteA.ChannelKeyPath)!);
            File.WriteAllBytes(siteA.ChannelKeyPath, RandomNumberGenerator.GetBytes(32)); if (!File.Exists(Mimamsa.Core.Activation.SiteKind.PathOf(siteA))) File.WriteAllText(Mimamsa.Core.Activation.SiteKind.PathOf(siteA), "development\n");   // as an installer leaves it
            foreach (var g in new[] { "B", "D" })
            {
                (code, o) = Cli("release-check", "--dir", (string)rel[g]!["bundle"]!);
                Check($"mk_release_media_path_safe_{g}", code == 0, o.ToJsonString());
                sizes["bundle_" + g] = DirBytes((string)rel[g]!["bundle"]!);
            }

            // ================================================================ 2 B: import, stage, init, serve
            sw.Restart();
            (pc, po) = Py("import", "--site", siteA.Root, "--release", "B", "--context", ctxPath);
            timings["streaming_import_B"] = sw.ElapsedMilliseconds;
            Check("mk_b01_streaming_import_B", pc == 0, po);
            Environment.SetEnvironmentVariable(ownerEnv, S3cPg.OwnerDsn(dbA));
            var loaderA = LoaderEnv(secretsA, rolesA, dbA);
            void StageChecked(string cf, string loader, string id, string label, string timing)
            {
                var ssw = Stopwatch.StartNew();
                var (sc, so) = Cli("stage", "--config", cf, "--generation", id, "--pg-env", ownerEnv, "--loader-env", loader, "--contracts", S("contracts"), "--development");
                timings[timing] = ssw.ElapsedMilliseconds;
                var inp = so["inputs"]?.AsObject() ?? new JsonObject();
                Check($"mk_stage_{label}", sc == 0 && (bool?)so["staged"] == true && (string?)inp["KNOWLEDGE_ROWS"] == "VERIFIED" && (string?)inp["LEXICAL_INDEX"] == "VERIFIED"
                      && (string?)inp["TEXT_STORE"] == "VERIFIED" && (string?)inp["GRAPH"] == "VERIFIED" && (string?)so["outcome"]?["result"] == "ACTIVE_DEGRADED", so.ToJsonString());
                (results["stage"] ??= new JsonObject()).AsObject()[label] = new JsonObject { ["inputs"] = inp.DeepClone(), ["outcome"] = so["outcome"]?["result"]?.DeepClone(),
                                                                                             ["loaded_tables"] = so["loaded_tables"]?.AsArray().Count };
            }
            StageChecked(cfA, loaderA, idB, "B", "stage_B");
            Check("mk_staging_marker_bound_B", new GenerationCatalog(siteA).MarkerProblem(idB, full: true) is null);
            (code, o) = Cli("init", "--site", siteA.Root, "--knowledge", idB, "--development");
            Check("mk_journal_init_on_B", code == 0, o.ToJsonString());
            var pipeA = "mimamsa-s3mk-a-" + r;
            var w = await Web(cfgA, dbA, pipeA, "web_start");
            Check("mk_web_adopted_shipped_lexical_index_B", w.Logged($"search index: adopted the shipped index for {idB}"),
                  string.Join("\n", w.LogSnapshot().Where(l => l.Contains("search index") || l.Contains("text store")).Take(5)));
            var gB = GenJson(siteA, idB);
            var servB = Servable(gB);
            var docsB = File.ReadLines(Path.Combine(siteA.GenerationsDir, idB, "records", "documents.jsonl")).Where(l => l.Trim().Length > 0)
                            .Select(l => JsonNode.Parse(l)!.AsObject()).Where(d => servB.Contains((string)d["doc_id"]!))
                            .OrderBy(d => (string)d["doc_id"]!, StringComparer.Ordinal).ToList();
            var rc0 = await w.LoginAsync("reader");
            async Task<JsonNode?> J(HttpClient c, string u) { var resp = await c.GetAsync(u); return resp.IsSuccessStatusCode ? JsonNode.Parse(await resp.Content.ReadAsStringAsync()) : null; }
            async Task<bool> Pdf(HttpClient c, string d) => (await c.GetAsync($"/api/v2/documents/{E(d)}/pdf-meta")).StatusCode == HttpStatusCode.OK
                                                           && (await c.GetAsync($"/api/documents/{E(d)}/relations")).StatusCode == HttpStatusCode.OK;
            sw.Restart();
            var lib0 = (await J(rc0, "/api/library"))!;
            Check("mk_baseline_B_library_counts_servable", (int)lib0["documents"]! == servB.Count, $"library {lib0["documents"]}, servable {servB.Count}");
            var search0 = (await J(rc0, "/api/search?q=" + E(S3Acc.Query)))!;
            Check("mk_baseline_B_search_works", (int?)search0["total_documents"] > 0, search0["total_documents"]?.ToJsonString());
            var legacyCandidates = docsB.Where(d => (string?)d["doc_type"] == "judgment").Select(d => (string)d["doc_id"]!).ToList();
            string? legacy = null;
            foreach (var d in legacyCandidates.Take(60)) if (await Pdf(rc0, d)) { legacy = d; break; }
            Check("mk_baseline_B_control_judgment_found", legacy is not null);
            var txt0 = await rc0.GetAsync($"/api/documents/{E(legacy!)}/text");
            Check("mk_baseline_B_served_document_text", txt0.StatusCode == HttpStatusCode.OK, $"{(int)txt0.StatusCode}");
            var gs0 = (await J(rc0, "/api/graph/stats"))!;
            Check("mk_baseline_B_graph_stats", (int?)gs0["nodes"] > 0, gs0.ToJsonString());
            results["baseline_B"] = new JsonObject
            {
                ["servable_documents"] = servB.Count, ["library_documents"] = lib0["documents"]?.DeepClone(), ["search_total"] = search0["total_documents"]?.DeepClone(),
                ["graph_nodes"] = gs0["nodes"]?.DeepClone(), ["graph_edges"] = gs0["edges"]?.DeepClone(), ["control"] = legacy,
            };
            timings["baseline_B"] = sw.ElapsedMilliseconds;
            using (var dh = new HttpClient { BaseAddress = new Uri(w.Base), Timeout = TimeSpan.FromSeconds(60) }) memory["serving_B_after_gc"] = MemPick(await Diag(dh, true));

            // ================================================================ 3 site/user data that must survive
            // owned by Admin, not the reader: the surface matrix asserts that EVERY reader note references withdrawn
            // material after the withdrawals; a preserved note citing a still-served document must not be the reader's
            var (ucli, ucsrf) = await S3Acc.Login(w, "admin");
            var sd = JsonNode.Parse(await (await S3Acc.Post(ucli, ucsrf, "/api/studio/documents", new { title = "MKR-1 preserved brief", template = "blank" })).Content.ReadAsStringAsync())!;
            var userDoc = (string)sd["id"]!;
            var shaL = (string)docsB.First(d => (string)d["doc_id"]! == legacy)["source_copy"]!["sha256"]!;
            var saved = await S3Acc.Post(ucli, ucsrf, $"/api/studio/documents/{userDoc}/save", new
            {
                base_version = (int)sd["version"]!, title = "MKR-1 preserved brief", state = "draft",
                blocks = new object[] { new { type = "text", origin = "user", text = "Preserved working notes (test data)." }, new { type = "citation", doc_id = legacy, copy = shaL[..12], page = 1 } },
            });
            Check("mk_user_data_studio_document_saved", saved.StatusCode == HttpStatusCode.OK, $"{(int)saved.StatusCode}");
            var nr = await S3Acc.Post(ucli, ucsrf, "/api/studio/notes", new { text = "MKR-1 preserved note", ref_doc = legacy, ref_copy = shaL[..12], ref_page = 1 });
            var userNote = (string?)JsonNode.Parse(await nr.Content.ReadAsStringAsync())?["id"];
            Check("mk_user_data_note_saved", nr.StatusCode == HttpStatusCode.Created && userNote is not null, $"{(int)nr.StatusCode}");
            Directory.CreateDirectory(Path.Combine(cfgA.Root("uploads"), "admin"));
            File.WriteAllText(Path.Combine(cfgA.Root("uploads"), "admin", "local-order.txt"), "local Admin upload (MKR-1 test data)");
            File.WriteAllText(Path.Combine(cfgA.Root("config"), "appsettings.site.json"), "{\"site\":\"MKR-1 operations test site A\"}");
            results["user_data"] = new JsonObject { ["studio_document"] = userDoc, ["note"] = userNote };

            // ================================================================ 4 D from its DELTA, staged, LIVE switch B -> D
            Environment.SetEnvironmentVariable(ownerEnv, S3cPg.OwnerDsn("postgres"));
            sw.Restart();
            (pc, po) = Py("import-delta", "--site", siteA.Root, "--release", "D", "--context", ctxPath, "--stage-only", "--policy", "active");
            timings["delta_import_D"] = sw.ElapsedMilliseconds;
            Check("mk_s4_delta_import_D_stage_only", pc == 0, po);
            var di = LastJson(po);
            Check("mk_s4_delta_applied_from_delta_D", (bool?)di["applied_from_delta"] == true && (bool?)di["staged"] == true && (string?)di["release_id"] == idD, po);
            results["delta_import_D"] = di.DeepClone();
            var gD = GenJson(siteA, idD);
            Check("mk_s4_delta_generation_records_base_B", (string?)gD["delta"]?["base_release_id"] == idB, gD["delta"]?.ToJsonString());
            Environment.SetEnvironmentVariable(ownerEnv, S3cPg.OwnerDsn(dbA));
            StageChecked(cfA, loaderA, idD, "D", "stage_D");
            var servD = Servable(gD);
            var docsD = File.ReadLines(Path.Combine(siteA.GenerationsDir, idD, "records", "documents.jsonl")).Where(l => l.Trim().Length > 0)
                            .Select(l => JsonNode.Parse(l)!.AsObject()).Where(d => servD.Contains((string)d["doc_id"]!))
                            .OrderBy(d => (string)d["doc_id"]!, StringComparer.Ordinal).ToList();
            var dOnly = docsD.Where(d => (string?)d["doc_type"] == "judgment" && !servB.Contains((string)d["doc_id"]!)).Select(d => (string)d["doc_id"]!)
                             .OrderBy(d => d.Contains("2026", StringComparison.Ordinal) ? 0 : 1).ThenBy(d => d, StringComparer.Ordinal).Take(20).ToList();
            results["population"] = new JsonObject { ["servable_B"] = servB.Count, ["servable_D"] = servD.Count, ["d_only_servable"] = servD.Count(x => !servB.Contains(x)),
                                                     ["expected_activation_D"] = rel["D"]!["expected_activation"]?.DeepClone() };
            var before = new JsonObject();
            foreach (var d in dOnly) before[d] = (int)(await rc0.GetAsync($"/api/documents/{E(d)}")).StatusCode;
            Check("mk_d_only_judgments_404_while_B_serves", dOnly.Count > 0 && dOnly.All(d => (int)before[d]! == 404), before.ToJsonString());
            sizes["siteA_after_stage_D"] = DirBytes(siteA.Root);
            sizes["generation_B"] = DirBytes(Path.Combine(siteA.GenerationsDir, idB));
            sizes["generation_D"] = DirBytes(Path.Combine(siteA.GenerationsDir, idD));
            sizes["vault"] = DirBytes(Path.Combine(siteA.Root, "vault"));
            (code, o) = await Swap(w, "mk-b-to-d", idB, idD, Act(siteA, pipeA, "activate", idD), siteA.JournalPath);
            Check("mk_live_switch_B_to_D", code == 0 && (string?)o["knowledge"] == idD, o.ToJsonString());
            results["switch_peak_working_set_mb"] = memory["mk-b-to-d"]!["peak_working_set_mb"]!.DeepClone();
            var rc1 = await w.LoginAsync("reader");
            var lib1 = (await J(rc1, "/api/library"))!;
            Check("mk_served_documents_equal_D_servable", (int)lib1["documents"]! == servD.Count, $"library {lib1["documents"]}, servable D {servD.Count}");
            string? docA = null;
            foreach (var d in dOnly) if (await Pdf(rc1, d)) { docA = d; break; }
            Check("mk_d_only_judgment_served_after_switch_and_404_before", docA is not null && (await rc1.GetAsync($"/api/documents/{E(docA)}")).StatusCode == HttpStatusCode.OK, docA);
            var st = docsD.FirstOrDefault(d => (string?)d["doc_type"] == "act" && servB.Contains((string)d["doc_id"]!));
            Check("mk_b_statute_found", st is not null);
            string statute = (string)st!["doc_id"]!;
            string shaA = (string)docsD.First(d => (string)d["doc_id"]! == docA)["source_copy"]!["sha256"]!;
            var shaS = (string)JsonNode.Parse(await rc1.GetStringAsync($"/api/documents/{E(statute)}/text"))!["copy_sha256"]!;
            results["subjects"] = new JsonObject { ["e1_doc_id_d_only"] = docA, ["e2_copy_hash_b_statute"] = statute, ["control_b_judgment"] = legacy };
            sw.Restart();
            var subj = await S3Acc.CaptureBaseline(w, docA!, shaA, statute, shaS, legacy!, shaL, (string?)st["title"], Check, "mkr1-D", docsD.Select(d => (string)d["doc_id"]!));
            timings["baseline_D"] = sw.ElapsedMilliseconds;
            results["baseline_subjects"] = subj.Baseline["subjects"]!.DeepClone();

            // ================================================================ 5 WITHDRAWAL: D-only (doc id) and B statute (copy hash)
            sw.Restart();
            Exclude(siteA, ["--doc", docA!]);
            Exclude(siteA, ["--sha", shaS]);
            timings["exclusions"] = sw.ElapsedMilliseconds;
            Check("mk_exclusions_accepted", ActivationCli.Reader(siteA, production: false).Read().Sequence >= 3);
            sw.Restart();
            await S3Acc.SurfaceMatrix(w, "D-withdrawn", subj, Check, matrix);
            timings["surface_matrix_D_withdrawn"] = sw.ElapsedMilliseconds;
            await StopAll();
            // V3 successor: the research routes under the ON contract (one web on the same site, started after the
            // journey's web stopped), bound to D's served judgments
            sw.Restart();
            var researchCandidates = docsD.Where(d => (string?)d["doc_type"] == "judgment" && servD.Contains((string)d["doc_id"]!))
                                          .Select(d => ((string)d["doc_id"]!, (string)d["source_copy"]!["sha256"]!)).Take(50).ToList();
            await S3Acc.ResearchOnPhase(WebEnv(cfgA, dbA, pipeA), async e => { var wr = await Cp1Web.StartAsync(e, health); webs.Add(wr); return wr; },
                                        "D-withdrawn-research-on", subj, researchCandidates, Check, matrix);
            timings["research_on_D_withdrawn"] = sw.ElapsedMilliseconds;
            await StopAll();

            // ================================================================ 6 BACKUP (encrypted) and verification
            (code, o) = Cli("db-probe", "--config", cfA, "--owner-env", ownerEnv, "--secrets", secretsA);   // grants on tables the web created
            Check("mk_db_probe_regrant_before_backup", code == 0 && (bool)o["probe"]!["all_ok"]!, o.ToJsonString());
            async Task<JsonObject> UserCounts(string db)
            {
                await using var c = new NpgsqlConnection(S3cPg.OwnerDsn(db));
                await c.OpenAsync();
                var res = new JsonObject();
                foreach (var t in new[] { "app_users", "studio_documents", "studio_notes" })
                {
                    await using var q = new NpgsqlCommand($"SELECT count(*) FROM {t}", c) { CommandTimeout = 600 };
                    res[t] = (long)(await q.ExecuteScalarAsync())!;
                }
                return res;
            }
            var countsAtBackup = await UserCounts(dbA);
            results["user_counts_at_backup"] = countsAtBackup.DeepClone();
            var key = Path.Combine(work, "keys", "backup-test.key");
            Check("mk_test_backup_key", Cli("new-key", "--out", key).code == 0);
            var backupEnv = Env("backup", S3cPg.RoleDsn(dbA, rolesA.Backup, File.ReadAllText(Path.Combine(secretsA, rolesA.Backup + ".pw")).Trim()));
            var media = Path.Combine(work, "offline-media");
            var journalA = File.ReadAllBytes(siteA.JournalPath);
            var exclA = File.ReadAllBytes(Path.Combine(siteA.ExclusionsDir, "ACCEPTED.json"));
            sw.Restart();
            (code, o) = Cli("backup", "--config", cfA, "--key", key, "--db-env", backupEnv, "--dest", Path.Combine(media, "main"));
            timings["backup"] = sw.ElapsedMilliseconds;
            Check("mk_encrypted_backup_written_verified_and_copied_to_media", code == 0 && o["copied_to_media"] is JsonObject, o.ToJsonString());
            var mainDir = (string)o["copied_to_media"]!["path"]!;
            sizes["backup_media"] = DirBytes(mainDir);
            sizes["backup_site_root"] = DirBytes(cfgA.Root("backup"));
            results["backup"] = new JsonObject { ["site_entries"] = o["site"]?["entries"]?.DeepClone(), ["appendonly_entries"] = o["appendonly"]?["entries"]?.DeepClone() };
            sw.Restart();
            (code, o) = Cli("verify-backup", "--backup", mainDir, "--key", key);
            timings["verify_backup"] = sw.ElapsedMilliseconds;
            Check("mk_backup_verified", code == 0, o.ToJsonString());
            // the append-only stores kept on their OWN media (restored with --appendonly-from, as the fixture journey does)
            var aoMedia = Path.Combine(media, "appendonly");
            Directory.CreateDirectory(aoMedia);
            File.Copy(Path.Combine(mainDir, "appendonly.mbk"), Path.Combine(aoMedia, "appendonly.mbk"));
            BackupRepack.UpdateSums(aoMedia);

            // ================================================================ 7 RESTORE onto a FRESH database and FRESH roots
            sw.Restart();
            (code, o) = Cli("install-layout", "--config", cfB);
            Check("mk_install_site_b", code == 0, o.ToJsonString());
            Environment.SetEnvironmentVariable(ownerEnv, S3cPg.OwnerDsn("postgres"));
            (code, o) = Cli("db-setup", "--config", cfB, "--admin-env", adminEnv, "--owner-env", ownerEnv, "--secrets", secretsB, "--create-db");
            Check("mk_db_setup_site_b_fresh_roles", code == 0 && (bool)o["probe"]!["all_ok"]!, o.ToJsonString());
            timings["restore_install"] = sw.ElapsedMilliseconds;
            var siteB = cfgB.Site;
            sw.Restart();
            (code, o) = Cli("restore", "--config", cfB, "--key", key, "--backup", mainDir, "--appendonly-from", aoMedia, "--db-env", ownerEnv, "--secrets", secretsB);
            timings["restore_command"] = sw.ElapsedMilliseconds;
            Check("mk_restore_succeeds", code == 0, o.ToJsonString());
            Check("mk_restore_follows_journal_head_D", (string?)o["journal_head"]?["knowledge"] == idD, o["journal_head"]?.ToJsonString());
            var retained = o["retained_set"]?.AsArray().Select(x => (string)x!).ToList() ?? [];
            results["restore"] = new JsonObject { ["retained_set"] = o["retained_set"]?.DeepClone(), ["reimport_required"] = o["reimport_required"]?.DeepClone(), ["appendonly"] = o["appendonly"]?.DeepClone() };
            Check("mk_restore_retained_set_D_and_B", retained.Contains(idD) && retained.Contains(idB), string.Join(",", retained));
            Check("mk_restore_probe_matrix_holds", (bool?)o["probe"]?["all_ok"] == true);
            Check("mk_restored_journal_equals_original", File.ReadAllBytes(siteB.JournalPath).SequenceEqual(journalA));
            Check("mk_restored_exclusions_equal_original", File.ReadAllBytes(Path.Combine(siteB.ExclusionsDir, "ACCEPTED.json")).SequenceEqual(exclA));
            var countsRestored = await UserCounts(dbB);
            Check("mk_restored_user_rows_equal_backup", JsonNode.DeepEquals(countsRestored, countsAtBackup), $"{countsRestored.ToJsonString()} vs {countsAtBackup.ToJsonString()}");
            Check("mk_restored_local_upload_and_config", File.ReadAllText(Path.Combine(cfgB.Root("uploads"), "admin", "local-order.txt")) == "local Admin upload (MKR-1 test data)"
                  && File.Exists(Path.Combine(cfgB.Root("config"), "appsettings.site.json")));
            Check("mk_nothing_serves_before_recovery", siteB.ReadMarker() == SiteState.RECOVERING);
            // re-import from media: B (FULL) first, so that D can be applied from its delta against the retained B
            var loaderB = LoaderEnv(secretsB, rolesB, dbB);
            var swRe = Stopwatch.StartNew();
            sw.Restart();
            (pc, po) = Py("import", "--site", siteB.Root, "--release", "B", "--context", ctxPath, "--stage-only");
            timings["reimport_B"] = sw.ElapsedMilliseconds;
            Check("mk_reimport_B_from_media_stage_only", pc == 0, po);
            sw.Restart();
            (pc, po) = Py("import-delta", "--site", siteB.Root, "--release", "D", "--context", ctxPath, "--stage-only", "--policy", "retained");
            timings["reimport_D_delta"] = sw.ElapsedMilliseconds;
            Check("mk_reimport_D_from_delta_stage_only", pc == 0 && (bool?)LastJson(po)["applied_from_delta"] == true, po);
            var gDb = GenJson(siteB, idD);
            var lxDb = gDb["locally_excluded"]?["documents"]?.AsArray().Select(x => (string)x!).ToHashSet() ?? [];
            Check("mk_restored_D_withdrawn_copies_marked_not_servable", lxDb.Contains(docA!) && lxDb.Contains(statute) && !Servable(gDb).Contains(docA!) && !Servable(gDb).Contains(statute),
                  gDb["locally_excluded"]?.ToJsonString());
            Environment.SetEnvironmentVariable(ownerEnv, S3cPg.OwnerDsn(dbB));
            StageChecked(cfB, loaderB, idB, "B_restored", "stage_B_restored");
            StageChecked(cfB, loaderB, idD, "D_restored", "stage_D_restored");
            sw.Restart();
            (code, o) = Cli("recover", "--site", siteB.Root, "--pg-env", ownerEnv, "--knowledge-rows", "--development");
            timings["recover"] = sw.ElapsedMilliseconds;
            timings["reimport_stage_recover"] = swRe.ElapsedMilliseconds;
            timings["restore_total"] = (long)timings["restore_command"]! + swRe.ElapsedMilliseconds;
            Check("mk_recover_to_D", code == 0 && (string?)o["state"] == "OPEN" && (string?)o["knowledge"] == idD && (string?)o["exclusion_reader"] == "HEALTHY", o.ToJsonString());
            Check("mk_applied_exclusions_latest_on_restored", siteB.ReadApplied()[idD] == (long)JsonNode.Parse(exclA)!["sequence"]!);
            var pipeB = "mimamsa-s3mk-b-" + r;
            Directory.CreateDirectory(Path.GetDirectoryName(siteB.ChannelKeyPath)!);
            File.WriteAllBytes(siteB.ChannelKeyPath, RandomNumberGenerator.GetBytes(32)); if (!File.Exists(Mimamsa.Core.Activation.SiteKind.PathOf(siteB))) File.WriteAllText(Mimamsa.Core.Activation.SiteKind.PathOf(siteB), "development\n");   // as an installer leaves it   // per-install secret: never backed up
            var wb = await Web(cfgB, dbB, pipeB, "web_start_restored");
            var rcB = await wb.LoginAsync("reader");
            var sess = await rcB.GetAsync("/api/session");
            Check("mk_restored_serves_D", sess.StatusCode == HttpStatusCode.OK && sess.Headers.TryGetValues("X-Mimamsa-Generation", out var gv) && gv.Single() == idD, $"{(int)sess.StatusCode}");
            var libR = (await J(rcB, "/api/library"))!;
            Check("mk_restored_served_documents_D_minus_withdrawn", (int)libR["documents"]! == servD.Count - 2, $"library {libR["documents"]}, servable D {servD.Count}");
            var acB = await wb.LoginAsync("admin");   // Studio data is per user (own-session access): read it back as its owner
            var udoc = await J(acB, $"/api/studio/documents/{userDoc}");
            Check("mk_restored_user_studio_document_present", (string?)udoc?["title"] == "MKR-1 preserved brief", udoc?["title"]?.ToJsonString());
            var notes = await J(acB, "/api/studio/notes");
            Check("mk_restored_user_note_present", notes?["notes"]?.AsArray().Any(n => (string?)n!["id"] == userNote) == true);
            sw.Restart();
            await S3Acc.SurfaceMatrix(wb, "restored-D", subj, Check, matrix);
            timings["surface_matrix_restored_D"] = sw.ElapsedMilliseconds;
            sizes["siteB_after_recover"] = DirBytes(siteB.Root);

            // ================================================================ 8 ROLLBACK D -> B, then ACTIVATE B -> D, on the restored install
            async Task Withheld(Cp1Web web, string label)
            {
                var c = await web.LoginAsync("reader");
                async Task One(string u, bool served)
                {
                    var resp = await c.GetAsync(u);
                    var body = await resp.Content.ReadAsStringAsync();
                    bool ok = served ? resp.StatusCode == HttpStatusCode.OK && subj.ContentFree(body) : resp.StatusCode == HttpStatusCode.NotFound && subj.ContentFree(body);
                    Check($"mk_withheld {label} {u}", ok, $"{(int)resp.StatusCode}{subj.Leak(body)}");
                }
                foreach (var d in new[] { docA!, statute })
                {
                    foreach (var suffix in new[] { "", "/text", "/sections", "/citation?page=1", "/relations" }) await One($"/api/documents/{E(d)}{suffix}", false);
                    await One($"/api/v2/documents/{E(d)}/pdf-meta", false);
                    await One($"/api/graph/resolve?doc={E(d)}", false);
                }
                await One($"/api/cite?doc={E(docA!)}&sha={shaA}&page=1", false);
                await One($"/api/cite?doc={E(statute)}&sha={shaS}&page=1", false);
                foreach (var u in new[] { "/api/library", "/api/statutes", "/api/graph/stats", "/api/commander/domains", "/api/search?q=" + E(subj.SearchQuery) + "&page_size=50" })
                    await One(u, true);
                await One($"/api/documents/{E(legacy!)}", true);
            }
            (code, o) = await Swap(wb, "mk-rb-d-to-b", idD, idB, Act(siteB, pipeB, "rollback", idB), siteB.JournalPath);
            Check("mk_rollback_D_to_B_restored", code == 0 && (string?)o["knowledge"] == idB, o.ToJsonString());
            await Withheld(wb, "rolled-back-B-in-process");
            var libRb = (await J(await wb.LoginAsync("reader"), "/api/library"))!;
            Check("mk_rolled_back_B_served_documents", (int)libRb["documents"]! == servB.Count - 1, $"library {libRb["documents"]}, servable B {servB.Count} (B statute withdrawn)");
            await StopAll();
            wb = await Web(cfgB, dbB, pipeB, "web_start_rolled_back_B");
            await Withheld(wb, "rolled-back-B-fresh-web");
            (code, o) = await Swap(wb, "mk-re-b-to-d", idB, idD, Act(siteB, pipeB, "activate", idD), siteB.JournalPath);
            Check("mk_reactivate_B_to_D_restored", code == 0 && (string?)o["knowledge"] == idD, o.ToJsonString());
            sw.Restart();
            await S3Acc.SurfaceMatrix(wb, "reactivated-D", subj, Check, matrix);
            timings["surface_matrix_reactivated_D"] = sw.ElapsedMilliseconds;

            // ================================================================ 9 RETENTION
            sw.Restart();
            (code, o) = Cli("preflight", "--site", siteB.Root, "--to", idB, "--pg-env", ownerEnv, "--knowledge-rows", "--development", "--pipe", pipeB, "--key", siteB.ChannelKeyPath,
                            "--keep-previous", "2", "--channel-timeout", ChannelTimeout);
            timings["preflight"] = sw.ElapsedMilliseconds;
            results["preflight_rollback_to_B"] = o.DeepClone();
            Check("mk_preflight_rollback_target_B", code == 0, o.ToJsonString());
            sw.Restart();
            (code, o) = Cli("prune", "--site", siteB.Root, "--pg-env", ownerEnv, "--knowledge-rows", "--development", "--pipe", pipeB, "--key", siteB.ChannelKeyPath,
                            "--keep-previous", "2", "--channel-timeout", ChannelTimeout);
            timings["prune"] = sw.ElapsedMilliseconds;
            var installed = new GenerationCatalog(siteB).Installed();
            Check("mk_prune_keep_previous_2_keeps_active_D_and_previous_B", code == 0 && o["removed"]!.AsArray().Count == 0
                  && installed.Order(StringComparer.Ordinal).SequenceEqual(new[] { idB, idD }.Order(StringComparer.Ordinal)), o.ToJsonString() + " installed=" + string.Join(",", installed));
            results["retention"] = new JsonObject
            {
                ["keep_previous"] = 2, ["installed_after_prune"] = new JsonArray(installed.Select(x => (JsonNode)x).ToArray()),
                ["delta_base_protection"] = "not exercised: with keep_previous 2 the delta's base B is also the one previous release, so its protection as a delta base cannot be told apart here",
            };
            results["journal_steps_restored"] = new JsonArray(ActivationJournal.Read(siteB.JournalPath).Entries.Select(e => (JsonNode)e.Step).ToArray());
        }
        finally
        {
            await StopAll();
            File.WriteAllText(S("results"), results.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
            NpgsqlConnection.ClearAllPools();
            foreach (var d in new[] { dbB, dbA }) try { await S3cPg.DropDbAsync(d); } catch (Exception e) { Console.Error.WriteLine($"mkr1 cleanup db: {e.GetType().Name}"); }
            foreach (var role in rolesA.All.Concat(rolesB.All)) try { await S3cPg.DropRoleAsync(role); } catch (Exception e) { Console.Error.WriteLine($"mkr1 cleanup role: {e.GetType().Name}"); }
        }
    }
}
