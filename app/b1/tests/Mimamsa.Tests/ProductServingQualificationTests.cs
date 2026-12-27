// Contract 2.2 step 6: the real library, served in activation mode with the register, profile, tables and vectors of its own release,
// must answer as the evaluated development instance does; and a live swap to the same library without them, and back, must change the
// replies and restore them exactly. Runs only when MIMAMSA_PRODUCT_QUALIFICATION names a context file (app/b1/build/c22_product_qualification.py);
// otherwise it does nothing. Development trust and development keys: it qualifies the loading path, not a release.
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

public class ProductServingQualificationTests
{
    static string Sha(string p) { using var f = File.OpenRead(p); return Convert.ToHexStringLower(SHA256.HashData(f)); }

    [Fact]
    public async Task TheRealLibraryAnswersFromItsOwnReleaseFiles()
    {
        if (Environment.GetEnvironmentVariable("MIMAMSA_PRODUCT_QUALIFICATION") is not { Length: > 0 } ctxPath) return;
        var ctx = JsonNode.Parse(File.ReadAllText(ctxPath))!.AsObject();
        string S(string k) => (string)ctx[k]!;
        string site = S("site"), work = S("work"), full = S("full"), outDir = S("out");
        string? plain = (string?)ctx["plain"], product = (string?)ctx["product"];   // both null: the library carries the parts itself, and they are checked and served as they came
        var settings = ctx["settings"]!.AsObject().ToDictionary(kv => kv.Key, kv => (string)kv.Value!);
        var layout = new SiteLayout(site); var cat = new GenerationCatalog(layout);
        var gdir = Path.Combine(layout.GenerationsDir, full);
        var results = new JsonObject();

        // ---- the release's own files, checked as staging checks them, with the real model
        var g = GenerationStore.Load(site, null, new TextStoreOptions { Store = "disk", Dir = Path.Combine(work, "verify-text") }, null, full);
        var units = ProvisionIndex.Build(SearchIndex.Build(g));
        using var model = new Mimamsa.Hybrid.E5Embedder(S("model"), 0, false, S("model_sha256"), onnxFile: "onnx/model_int8.onnx", pooling: "cls") { QueryPrefix = "", PassagePrefix = "" };
        var km = Path.Combine(gdir, "KNOWLEDGE_RELEASE.json"); var manifest = JsonNode.Parse(File.ReadAllText(km))!;
        JsonObject register, profile, meaning;
        if (product is null)
        {
            JsonObject Carried(string kind) => manifest["components"]!.AsArray().Select(c => c!.AsObject()).Single(c => (string?)c["kind"] == kind);
            (register, profile, meaning) = (Carried(ProductComponents.Register), Carried(ProductComponents.Profile), Carried(ActivationOutcome.Meaning));
            results["parts"] = "carried by the library"; results["register_entries_not_applied"] = register["not_applied"]?.DeepClone();
        }
        else
        {
            JsonObject Put(string rel, string from)
            {
                var p = Path.Combine(gdir, rel.Replace('/', Path.DirectorySeparatorChar)); Directory.CreateDirectory(Path.GetDirectoryName(p)!); File.Copy(from, p, true);
                return new JsonObject { ["path"] = rel, ["sha256"] = Sha(p), ["bytes"] = new FileInfo(p).Length };
            }
            register = new JsonObject { ["kind"] = ProductComponents.Register, ["authority"] = "AUTHORITATIVE", ["files"] = new JsonArray(Put(ProductComponents.RegisterPath, Path.Combine(product, "register.json"))) };
            var policy = QuotationPolicy.Parse(File.ReadAllBytes(Path.Combine(product, "register.json")), "x");
            register["result_count"] = policy.Documents.Count + policy.Pages.Count + policy.Passages.Count;
            register["not_applied"] = JsonSerializer.SerializeToNode(policy.Apply(GenerationStore.Load(site, null, new TextStoreOptions { Store = "disk", Dir = Path.Combine(work, "verify-text") }, null, full).Documents).Refused);
            results["register_entries_not_applied"] = register["not_applied"]!.DeepClone();
            var prof = JsonNode.Parse(File.ReadAllText(Path.Combine(product, "profile.json")))!;
            profile = new JsonObject { ["kind"] = ProductComponents.Profile, ["authority"] = "AUTHORITATIVE", ["files"] = new JsonArray(
                [Put(ProductComponents.ProfilePath, Path.Combine(product, "profile.json")), .. prof["tables"]!.AsObject().Select(t => (string)t.Value!["file"]!).Select(f => Put(ProductComponents.ProfileDir + "/" + f, Path.Combine(product, f)))]) };
            var prm = Path.Combine(work, "params.json");
            File.WriteAllText(prm, new JsonObject { ["format"] = MeaningPackParams.Format, ["model_sha256"] = model.ModelSha256, ["tokenizer_sha256"] = model.TokenizerSha256, ["dim"] = model.Dim, ["max_tokens"] = 256,
                ["passage_prefix"] = "", ["query_prefix"] = "", ["pooling"] = "cls", ["normalised"] = true }.ToJsonString());
            var pack = VectorPackFile.Open(Path.Combine(product, "meaning.mvs"), out var bad) ?? throw new InvalidOperationException(bad);
            meaning = new JsonObject { ["kind"] = ActivationOutcome.Meaning, ["authority"] = "ACCELERATOR", ["model_sha256"] = model.ModelSha256, ["result_digest"] = pack.ResultDigest(),
                ["source_digest"] = VectorPackVerifier.SourceDigest(model.ModelSha256, 256, pack.Keys),
                ["files"] = new JsonArray(Put(ProductComponents.MeaningPath, Path.Combine(product, "meaning.mvs")), Put(ProductComponents.MeaningParamsPath, prm)) };
        }
        var notes = settings.GetValueOrDefault("Mimamsa:Manual:Reader:StorePath") is { } store ? MimlNavigation.NotesByProvision(store) : null;
        var size = B04Sampling.DevelopmentDefaults[VectorPackVerifier.Spot];
        var ev = ProductComponents.VerifyMeaning(units, notes, gdir, meaning, full, model, B04Sampling.Override(VectorPackVerifier.Spot, size.Size, size.Tolerance));
        results["vectors"] = ev.ToJson(VectorPackVerifier.Required);
        var issues = ProductComponents.VerifyRegister(g, gdir, register).Concat(ProductComponents.VerifyProfile(g, units, gdir, profile, true, true)).ToList();
        results["issues"] = JsonSerializer.SerializeToNode(issues);
        void Save() => File.WriteAllText(S("results"), results.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        Save();
        Assert.Empty(issues);
        var state = ProductComponents.MeaningState(ev, true, production: false);
        results["vectors_state"] = state;
        // a diagnostic of the loading path alone: serve vectors that failed their check, and say so in the results
        if (ctx["diagnostic_serve_unverified_vectors"]?.GetValue<bool>() == true && state != "VERIFIED") { results["DIAGNOSTIC"] = "vectors served although their check failed: " + string.Join("; ", ev.Issues); state = "VERIFIED"; }
        Assert.True(state == "VERIFIED", string.Join("; ", ev.Issues));

        // ---- both generations staged with real bound markers; the full one carries the three components
        if (product is not null)
        {
            foreach (var c in new[] { register, profile, meaning }) manifest["components"]!.AsArray().Add(c);
            File.Delete(km); File.WriteAllText(km, manifest.ToJsonString());   // deleted first: the file is a hard link to the source site's
        }
        foreach (var gid in new[] { plain, full }.OfType<string>())
            StagingMarker.Write(Path.Combine(layout.GenerationsDir, gid, GenerationCatalog.Marker), StagingMarker.Build(layout, gid, new StagingEvidence(true, false, 1,
                gid == full ? new Dictionary<string, string> { ["state:" + ActivationOutcome.Meaning] = state } : new(), new Dictionary<string, string>(), "a", "b", [])));
        Assert.Null(cat.MarkerProblem(full, full: true)); if (plain is not null) Assert.Null(cat.MarkerProblem(plain, full: true));

        // ---- activation site: the full release active
        var key = new DevRegisterKey();
        Directory.CreateDirectory(Path.GetDirectoryName(layout.TrustListPath)!); File.WriteAllBytes(layout.TrustListPath, DevRegisterKey.TrustList((key, ["register"], false)));
        Directory.CreateDirectory(layout.StateDir); Directory.CreateDirectory(layout.ExclusionsDir);
        layout.Initialise(full, null, new DevExclusionStore(layout.ExclusionsDir, key).Append([]));
        var fdb = new FileActivationDatabase(layout.FileDbPath); fdb.Initialise(full);
        Directory.CreateDirectory(Path.GetDirectoryName(layout.ChannelKeyPath)!); File.WriteAllBytes(layout.ChannelKeyPath, RandomNumberGenerator.GetBytes(32)); if (!File.Exists(Mimamsa.Core.Activation.SiteKind.PathOf(layout))) File.WriteAllText(Mimamsa.Core.Activation.SiteKind.PathOf(layout), "development\n");   // as an installer leaves it
        var r = Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(4)); string db = "c16s3d_qual_" + r, pipe = "mimamsa-qual-" + r;
        await S3dPg.CreateAsync(db);
        try
        {
            var env = settings.ToDictionary(kv => kv.Key.Replace(":", "__"), kv => kv.Value);
            foreach (var (k, v) in new Dictionary<string, string>
            {
                ["Mimamsa__Site"] = site, ["Mimamsa__Db"] = S3dPg.OwnerDsn(db), ["Mimamsa__Test__Enabled"] = "true", ["Mimamsa__Test__Users__0"] = "admin:Admin:admin-password-1", ["Mimamsa__Activation__Enabled"] = "true",
                ["Mimamsa__Activation__RepeatedLiveSwitching"] = "UNQUALIFIED_ENABLED", ["Mimamsa__Activation__DevelopmentTrust"] = "true",
                ["Mimamsa__Activation__Pipe"] = pipe, ["Mimamsa__Activation__KeyFile"] = layout.ChannelKeyPath,
                ["Mimamsa__Text__Store"] = "disk", ["Mimamsa__Text__Dir"] = Path.Combine(work, "text"), ["Mimamsa__Search__Engine"] = "disk", ["Mimamsa__Search__IndexDir"] = Path.Combine(work, "index"),
            }) env[k] = v;
            await using var web = await Cp1Web.StartAsync(env, TimeSpan.FromMinutes(8));
            void Transition(string to, string action)   // a writer each time: its lock goes stale while the questions are asked
            {
                using var eng = new ActivationEngine(new ActivationEngineOptions { Site = layout, WriterId = "product-qualification-" + action, Database = fdb, Exclusions = ActivationCli.Reader(layout, production: false), Production = false, Log = _ => { } });
                eng.AcquireLock(); if (eng.NeedsRecovery()) eng.Recover();
                eng.Options.Participant = new PipeParticipantLink(new ControlChannelOptions { PipeName = pipe, Secret = ControlChannelOptions.LoadSecret(layout.ChannelKeyPath) });
                eng.Transition("KNOWLEDGE", to, action);
            }
            var http = await web.LoginAsync("admin");
            async Task Ask(string folder, IEnumerable<KeyValuePair<string, JsonNode?>> questions, string? generation, HttpClient? other = null)
            {
                var client = other ?? http; var csrf = (string)JsonNode.Parse(await client.GetStringAsync("/api/session"))!["csrf"]!;
                Directory.CreateDirectory(Path.Combine(outDir, folder));
                foreach (var (id, q) in questions)
                {
                    using var m = new HttpRequestMessage(HttpMethod.Post, "/api/research/ask") { Content = JsonContent.Create(new { question = (string)q!, nonce = Guid.NewGuid().ToString("N") }) };
                    m.Headers.Add("X-CSRF-Token", csrf);
                    using var resp = await client.SendAsync(m); var body = await resp.Content.ReadAsStringAsync();
                    Assert.True(resp.IsSuccessStatusCode, $"{folder}/{id}: {(int)resp.StatusCode}"); if (generation is not null) Assert.Equal(generation, resp.Headers.GetValues("X-Mimamsa-Generation").Single());
                    File.WriteAllText(Path.Combine(outDir, folder, id + ".json"), body, new UTF8Encoding(false));
                }
            }
            async Task<JsonNode?> Product() => JsonNode.Parse(await http.GetStringAsync("/api/admin/overview"))!["product"]?.DeepClone();
            var questions = ctx["questions"]!.AsObject(); var some = questions.Take((int)ctx["swap_questions"]!).ToList();
            results["product_at_start"] = await Product();
            await Ask("full", questions, full);
            if (ctx["phrases"] is JsonObject groups)   // texts the package carries only to repeat an embedding group: the search must not know them
            {
                var found = new JsonObject();
                foreach (var (kind, list) in groups)
                {
                    var counts = new JsonObject();
                    foreach (var (id, words) in list!.AsObject())
                        counts[id] = (int)JsonNode.Parse(await http.GetStringAsync("/api/search?q=" + Uri.EscapeDataString($"\"{(string)words!}\"")))!["total_passages"]!;
                    found[kind] = counts;
                }
                results["phrases"] = found;
            }
            Save();
            if (plain is not null && some.Count > 0)
            {
                Transition(plain, "ACTIVATE"); results["product_after_swap"] = await Product();
                await Ask("plain", some, plain);
                Transition(full, "ROLLBACK"); results["product_after_return"] = await Product();
                await Ask("full_again", some, full);
            }
            results["log"] = new JsonArray(web.LogSnapshot().Where(l => l.Contains("quotation policy") || l.Contains("provision meaning") || l.Contains("generation released")).Select(l => (JsonNode)l).ToArray());
            Save();
            await web.DisposeAsync();
            // the evaluated development instance itself, for questions whose stored replies are of an older build
            if (ctx["reference_settings"] is JsonObject rs)
            {
                var renv = rs.ToDictionary(kv => kv.Key.Replace(":", "__"), kv => (string)kv.Value!);
                foreach (var k in new[] { "Mimamsa__Db", "Mimamsa__Test__Enabled", "Mimamsa__Test__Users__0" }) renv[k] = env[k];
                await using var dev = await Cp1Web.StartAsync(renv, TimeSpan.FromMinutes(8));
                await Ask("reference", ctx["reference_questions"]!.AsObject(), null, await dev.LoginAsync("admin"));
            }
        }
        finally { await S3dPg.DropAsync(db); }
    }
}
