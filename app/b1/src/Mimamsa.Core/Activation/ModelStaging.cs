// C16 Stage 3 S3-B (B10, DEVELOPMENT PATH ONLY): staging of an intelligence (model) release on a site.
//
// An intelligence release (arch §2 row 3, §8.3; decision D3) ships an embedding model and the FULL vector packs built
// for it upstream, signed under the separate `model` purpose. Until the owner authorises that purpose and its keys
// (FG-MODEL-TRUST-PURPOSE, OPEN) and calibrates the spot re-embed (FG-CALIBRATED-SAMPLES, OPEN), PRODUCTION REFUSES
// every model release before reading it (MODEL_TRUST_PURPOSE_NOT_AUTHORISED). No operational trust list carries the
// purpose: the v1 trust-list schema does not even allow it, so the only trust list that can name it is a DEVELOPMENT one.
//
// Development staging, in order (nothing is installed unless every step passes; fallback REFUSE_RELEASE):
//   1. signature: SHA256SUMS.sig over SHA256SUMS verifies with a key trusted for purpose `model` (never `release`);
//   2. inventory: every file listed hashes as listed, nothing unlisted, safe relative paths;
//   3. manifest: release_class INTELLIGENCE, signing_purpose model, one MODEL_FILE embedder whose model.onnx sha256 is the
//      declared model_sha256 and a required EMBEDDER model with that sha;
//   3a. (S4-08) every VECTOR_PACK is compatible with the release's model, or the WHOLE release is refused with
//      MODEL_RELEASE_PACK_MODEL_MISMATCH before anything is written: component model, file naming, params model,
//      2.1 embedding params (pooling, normalisation, one configuration per release), header dimension, keys built by
//      the release's model; after the self-test, dimension against the model; in step 6, a pack built over an installed
//      generation without its locally excluded copies (not the generation as shipped). Vector files are copied only
//      once every pack has passed;
//   4. install: the model files (and the vector packs) are copied into a PRIVATE staging directory and hashed again
//      (C16-IR97-04 / IR101-04: models/ is untouched until every check passed; release ids are immutable);
//   5. ONNX load self-test: the model loads, reports the pinned sha, and embeds a probe query to a finite unit vector;
//   6. vector packs: each pack whose 2.1 source digest equals an installed generation's is verified against it
//      (VectorPackVerifier with this model: trailer, keys, digests, spot re-embed); any pack that fails refuses the release;
//   7. MODEL_EVIDENCE.json (bound file hashes, key id, checks) then MODEL_VERIFIED.json {verified, vectors_for}, both
//      inside the private directory, which is then renamed into models/<release id>/ (the single commit point).
// The MODELS journal transition (M1/M2) and KNOWLEDGE transitions (K1) then consult MODEL_VERIFIED.json as before.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Activation;

public sealed record ModelStagingReport(bool Ok, string? ModelId, string? ModelSha256, IReadOnlyList<string> Issues, IReadOnlyList<string> VectorsFor, JsonObject Evidence);

public static class ModelStaging
{
    public const string Purpose = "model";
    public const string EvidenceFile = "MODEL_EVIDENCE.json";
    public const string Sums = "SHA256SUMS", Sig = "SHA256SUMS.sig", Manifest = "KNOWLEDGE_RELEASE.json";

    /// Test seam (RR-01 barrier tests): invoked with (point, site root) at fixed decision points. Null in production.
    internal static Action<string, string>? TestHook;
    static void Hook(SiteLayout site, string point) => TestHook?.Invoke(point, site.Root);

    static string Sha(string p) { using var f = File.OpenRead(p); return Convert.ToHexStringLower(SHA256.HashData(f)); }

    static ModelStagingReport Refuse(string code, string why, JsonObject? ev = null) =>
        new(false, null, null, [$"{code}: {why}"], [], ev ?? new JsonObject { ["refusal"] = code });

    /// C16 S4-08 (ACC-a; owner decision 2026-12-05): a model release that carries ANY incompatible model-keyed vector pack
    /// is refused as a whole (REFUSE_RELEASE, fail-closed). Before S4-08 such a pack staged and was silently unused.
    public const string PackModelMismatch = "MODEL_RELEASE_PACK_MODEL_MISMATCH";

    static string Short(string? sha) => sha is { Length: >= 12 } ? sha[..12] : sha ?? "(none)";

    /// The release-level conditions that need no installed model and no generation (dimension against the model and the
    /// generation target are checked later in VerifyAndStage). Returns (condition, content-free reason) or null when the
    /// pack is compatible; `p` is null when the params are unreadable for another reason (MODEL_VECTOR_PACK).
    ///   component  the VECTOR_PACK component declares another model than the release's embedder;
    ///   file_name  the pack files are not named for the release's model (accelerators/vectors/.../<model sha>.*: B04 §6);
    ///   params     params.json names another model;
    ///   embedding  params violate the release's embedding parameters: the 2.1 format's pooling "mean" and normalised
    ///              vectors, and ONE configuration per model release (every pack of the release records the same
    ///              max_tokens and prefixes; a model embeds one way);
    ///   dimension  the pack header's dimension differs from params;
    ///   (trailer)  the pack file is not a verifying MIMVEC01 store: refused as MODEL_VECTOR_PACK, not as a mismatch;
    ///   keys       the declared source digest is not the digest of the pack's OWN keys under the release's model (keys
    ///              computed with another model, or a digest that does not describe the pack).
    static (string Condition, string Why)? PackMismatch(string releaseDir, JsonObject vp, string packRel, string prmRel, string modelSha,
                                                        VectorPackParams? first, bool poolingExtension, out byte[]? prmBytes, out VectorPackParams? p)
    {
        prmBytes = null; p = null;
        var vpModel = (string?)vp["model_sha256"];
        if (vpModel != modelSha) return ("component", $"the component declares model {Short(vpModel)}, the release's embedder is {Short(modelSha)}");
        if (Path.GetFileName(packRel) != modelSha + ".mimvec" || Path.GetFileName(prmRel) != modelSha + ".params.json")
            return ("file_name", "the pack files are not keyed by the release's model sha");
        prmBytes = File.ReadAllBytes(Path.Combine(releaseDir, prmRel));
        JsonObject raw;
        try { raw = JsonNode.Parse(prmBytes)!.AsObject(); }
        catch (Exception e) when (e is System.Text.Json.JsonException or InvalidOperationException or NullReferenceException) { return null; }
        if ((string?)raw["format"] == VectorPackParams.Format)
        {
            string? pooling = raw["pooling"] is JsonValue pv && pv.TryGetValue<string>(out var ps) ? ps : null;
            bool? normalised = raw["normalised"] is JsonValue nv && nv.TryGetValue<bool>(out var nb) ? nb : null;
            if (!VectorPackParams.PoolingAllowed(pooling, poolingExtension))
                return ("embedding", poolingExtension ? $"params record pooling '{pooling}', which the pooling-extension proposal does not admit"
                                                      : $"params record pooling '{pooling}', the 2.1 format admits only '{VectorPackParams.Pooling}'");
            if (normalised != true) return ("embedding", "params do not record normalised vectors");
        }
        try { p = VectorPackParams.Parse(prmBytes, poolingExtension); }
        catch (Exception e) when (e is FormatException or System.Text.Json.JsonException or InvalidOperationException or NullReferenceException) { p = null; return null; }
        if (p.ModelSha256 != modelSha) return ("params", $"params name model {Short(p.ModelSha256)}, the release's embedder is {Short(modelSha)}");
        if (first is not null && (first.MaxTokens != p.MaxTokens || first.PassagePrefix != p.PassagePrefix || first.QueryPrefix != p.QueryPrefix || first.Dim != p.Dim
                                  || first.PoolingMode != p.PoolingMode))
            return ("embedding", "packs of one model release record different embedding parameters (max_tokens, prefixes or dimension)");
        var packPath = Path.Combine(releaseDir, packRel);
        var hdim = VectorPackFile.HeaderDim(packPath);
        if (hdim is null) return ("trailer", "not a MIMVEC01 vector store");
        if (hdim != p.Dim) return ("dimension", $"pack header dimension {hdim} differs from params dimension {p.Dim}");
        var file = VectorPackFile.Open(packPath, out var why);
        if (file is null) return ("trailer", why ?? "the pack does not verify");
        if (VectorPackVerifier.SourceDigest(modelSha, p.MaxTokens, file.Keys) != (string?)vp["source_digest"])
            return ("keys", "the declared source digest is not the digest of the pack's own keys under the release's model (keys built by another model)");
        return null;
    }

    /// `load(modelDir)` opens the installed model (Mimamsa.Hybrid.E5Embedder in the service; a test embedder in tests).
    public static ModelStagingReport VerifyAndStage(SiteLayout site, string releaseDir, TrustList trust, bool production, DateOnly today,
                                                    Func<string, IPassageEmbedder> load, IReadOnlyDictionary<string, JsonObject?> contracts,
                                                    Action<string>? log = null, Func<string, GenerationStore>? loadGeneration = null,
                                                    Func<string, GenerationStore>? loadFilteredGeneration = null, bool poolingExtension = false)
    {
        // C16 S3 acceptance (S3-B x S3-C, as integration decision 2.2 for GenerationStaging): a vector pack is built
        // centrally over the release AS SHIPPED, so it is verified against the release as shipped, withdrawn copies
        // included (they are only marked locally_excluded; the response boundary keeps them out of service). Loading
        // without them made every pack of a site with a local withdrawal "built for no generation" (lexical-only).
        loadGeneration ??= gen => GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, gen, includeLocallyExcluded: true);
        if (production)
            return Refuse("MODEL_TRUST_PURPOSE_NOT_AUTHORISED",
                "intelligence releases are refused in production until the owner authorises the `model` signing purpose and its keys (FG-MODEL-TRUST-PURPOSE open) and the spot re-embed is calibrated (FG-CALIBRATED-SAMPLES open)");
        var ev = new JsonObject { ["mode"] = "development", ["purpose"] = Purpose };
        // 1. signature
        var sumsPath = Path.Combine(releaseDir, Sums); var sigPath = Path.Combine(releaseDir, Sig);
        if (!File.Exists(sumsPath) || !File.Exists(sigPath)) return Refuse("MODEL_SIGNATURE", "SHA256SUMS or its signature is missing");
        var sums = File.ReadAllBytes(sumsPath);
        var key = trust.VerifyDetached(sums, File.ReadAllBytes(sigPath), Purpose, production: false, today);
        if (key is null) return Refuse("MODEL_SIGNATURE", "no key trusted for purpose `model` verifies SHA256SUMS (a `release` key never signs models)");
        ev["key_id"] = key.KeyId; ev["key_holder"] = key.Holder;
        // 2. inventory
        var listed = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var line in Encoding.UTF8.GetString(sums).Split('\n'))
        {
            if (line.Length == 0) continue;
            var parts = line.Split("  ", 2);
            if (parts.Length != 2 || parts[0].Length != 64 || parts[1].Contains('\\') || parts[1].StartsWith('/') || parts[1].Split('/').Any(x => x is "" or "." or ".."))
                return Refuse("MODEL_INVENTORY", "malformed or unsafe SHA256SUMS line");
            if (!listed.TryAdd(parts[1], parts[0])) return Refuse("MODEL_INVENTORY", "duplicate SHA256SUMS entry");
        }
        var present = Directory.EnumerateFiles(releaseDir, "*", SearchOption.AllDirectories)
            .Select(f => Path.GetRelativePath(releaseDir, f).Replace('\\', '/')).Where(r => r is not (Sums or Sig)).ToHashSet(StringComparer.Ordinal);
        if (!present.SetEquals(listed.Keys)) return Refuse("MODEL_INVENTORY", "files differ from SHA256SUMS (missing or unlisted)");
        foreach (var (rel, sha) in listed)
            if (Sha(Path.Combine(releaseDir, rel)) != sha) return Refuse("MODEL_INVENTORY", $"{rel} does not hash to SHA256SUMS");
        // 3. manifest
        JsonObject m;
        try { m = JsonNode.Parse(File.ReadAllBytes(Path.Combine(releaseDir, Manifest)))!.AsObject(); }
        catch (Exception e) when (e is System.Text.Json.JsonException or InvalidOperationException or IOException) { return Refuse("MODEL_MANIFEST", "manifest unreadable"); }
        if ((string?)m["release_class"] != "INTELLIGENCE" || (string?)m["signing_purpose"] != Purpose)
            return Refuse("MODEL_MANIFEST", "not an intelligence release signed under the `model` purpose");
        var id = SiteLayout.CheckId((string)m["release_id"]!);
        var comps = m["components"]!.AsArray().Select(c => c!.AsObject()).ToList();
        var modelComp = comps.Where(c => (string?)c["kind"] == "MODEL_FILE").ToList();
        if (modelComp.Count != 1) return Refuse("MODEL_MANIFEST", "exactly one MODEL_FILE component (the embedder) is required");
        var modelSha = (string?)modelComp[0]["model_sha256"];
        var mfiles = modelComp[0]["files"]!.AsArray().Select(f => f!.AsObject()).ToList();
        var onnx = mfiles.FirstOrDefault(f => ((string?)f["path"])?.EndsWith("/onnx/model.onnx", StringComparison.Ordinal) == true);
        if (modelSha is null || onnx is null || (string?)onnx["sha256"] != modelSha)
            return Refuse("MODEL_MANIFEST", "the embedder's model.onnx does not hash to the declared model_sha256");
        if (!(m["compatibility"]?["required_models"] as JsonArray ?? []).Any(r => (string?)r?["role"] == "EMBEDDER" && (string?)r?["sha256"] == modelSha))
            return Refuse("MODEL_MANIFEST", "the release does not require its own embedder");
        foreach (var f in comps.SelectMany(c => c["files"]!.AsArray()).Select(f => f!.AsObject()))
            if (listed.GetValueOrDefault((string)f["path"]!) != (string?)f["sha256"]) return Refuse("MODEL_MANIFEST", $"{(string?)f["path"]} differs from the signed inventory");
        var onnxPath = (string)onnx["path"]!;
        var root = onnxPath[..^"/onnx/model.onnx".Length];
        if (mfiles.Any(f => !((string)f["path"]!).StartsWith(root + "/", StringComparison.Ordinal))) return Refuse("MODEL_MANIFEST", "model files outside the embedder directory");
        ev["release_id"] = id; ev["model_sha256"] = modelSha;
        // 3a. release-level compatibility of every model-keyed pack (S4-08, ACC-a; before anything is written)
        var vpacks = new List<(JsonObject Vp, string PackRel, byte[] PrmBytes, VectorPackParams P)>();
        foreach (var vp in comps.Where(c => (string?)c["kind"] == "VECTOR_PACK"))
        {
            var vfiles = vp["files"]!.AsArray().Select(f => f!.AsObject()).ToList();
            var pack = vfiles.FirstOrDefault(f => ((string?)f["path"])?.EndsWith(".mimvec", StringComparison.Ordinal) == true);
            var prm = vfiles.FirstOrDefault(f => ((string?)f["path"])?.EndsWith(".params.json", StringComparison.Ordinal) == true);
            if (pack is null || prm is null) return Refuse("MODEL_VECTOR_PACK", "a vector pack lacks its .mimvec or its params");
            var bad = PackMismatch(releaseDir, vp, (string)pack["path"]!, (string)prm["path"]!, modelSha, vpacks.Count > 0 ? vpacks[0].P : null, poolingExtension, out var prmBytes, out var p);
            if (bad is { Condition: "trailer" }) return Refuse("MODEL_VECTOR_PACK", $"{(string?)vp["component_id"]}: {bad.Value.Why}");
            if (bad is not null) return Refuse(PackModelMismatch, $"[{bad.Value.Condition}] {(string?)vp["component_id"]}: {bad.Value.Why}; the whole model release is refused");
            if (p is null) return Refuse("MODEL_VECTOR_PACK", "vector pack params unreadable");
            vpacks.Add((vp, (string)pack["path"]!, prmBytes!, p));
        }
        // 4.-7. (C16-IR97-04 / IR101-04) everything below is written into a PRIVATE staging directory under scratch/; the
        // site's models/ tree is not touched until EVERY check has passed. Release ids are immutable: an id already
        // installed and verified may be restaged only with byte-identical model files (to add vectors for generations
        // installed since), otherwise it is refused before anything is written. The commit is one directory rename for a
        // new id; for an identical restage only new vector files are added and the evidence/record are replaced atomically.
        var cat = new GenerationCatalog(site);
        var finalDir = Path.Combine(site.ModelsDir, id);
        var expectedFiles = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var f in mfiles) expectedFiles[((string)f["path"]!)[(root.Length + 1)..]] = (string)f["sha256"]!;
        foreach (var (vp, packRel, prmBytes, _) in vpacks)
            if (Convert.ToHexStringLower(SHA256.HashData(prmBytes)) != listed.GetValueOrDefault(vp["files"]!.AsArray().Select(x => (string)x!["path"]!).First(x => x.EndsWith(".params.json", StringComparison.Ordinal))))
                return Refuse("MODEL_INVENTORY", $"{(string?)vp["component_id"]}: params changed after the inventory check");
        StagedModel? existing;
        try { existing = cat.Model(id); }
        catch (Exception e) when (e is System.Text.Json.JsonException or FormatException or InvalidOperationException or NullReferenceException or IOException)
        { return Refuse("MODEL_RELEASE_ID_CONFLICT", $"release id {id} has an unreadable installed record; it is never replaced automatically"); }
        JsonObject? priorEv = null;
        bool identicalRestage = false;
        if (Directory.Exists(finalDir) && existing is { Verified: true })
        {
            try { priorEv = JsonNode.Parse(File.ReadAllBytes(Path.Combine(finalDir, EvidenceFile)))!.AsObject(); }
            catch (Exception e) when (e is System.Text.Json.JsonException or IOException or InvalidOperationException or NullReferenceException) { priorEv = null; }
            var priorFiles = priorEv?["files"] as JsonObject;
            bool same = priorEv is not null && (string?)priorEv["model_sha256"] == modelSha && priorFiles is not null && priorFiles.Count == expectedFiles.Count
                        && expectedFiles.All(kv => (string?)priorFiles[kv.Key] == kv.Value);
            if (!same)
                return Refuse("MODEL_RELEASE_ID_CONFLICT", $"release id {id} is already installed and verified with different model files; release ids are immutable (nothing was changed)");
            identicalRestage = true;
        }

        Hook(site, "before-lease");
        var stagingRoot = Path.Combine(site.ScratchDir, "model-staging");
        Directory.CreateDirectory(stagingRoot);
        FileStream lease;
        try { lease = new FileStream(Path.Combine(stagingRoot, ".lease"), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None); }
        catch (IOException) { return Refuse("MODEL_STAGING_LEASE_HELD", "another model staging is in progress on this site"); }
        IPassageEmbedder? emb = null;
        var stagedDir = Path.Combine(stagingRoot, id + "." + Guid.NewGuid().ToString("N")[..12]);
        try
        {
            foreach (var stale in Directory.GetDirectories(stagingRoot)) TryDeleteDir(stale);   // abandoned by a crashed staging
            var modelDir = Path.Combine(stagedDir, "embedder");
            // 4. install (copy, hash again) into the private directory
            var installed = new JsonObject();
            foreach (var f in mfiles)
            {
                var rel = ((string)f["path"]!)[(root.Length + 1)..];
                var dst = Path.Combine(modelDir, rel.Replace('/', Path.DirectorySeparatorChar));
                Directory.CreateDirectory(Path.GetDirectoryName(dst)!);
                File.Copy(Path.Combine(releaseDir, (string)f["path"]!), dst, overwrite: false);
                if (Sha(dst) != (string?)f["sha256"]) return Refuse("MODEL_INSTALL", $"{rel} changed while being installed");
                installed[rel] = (string)f["sha256"]!;
            }
            ev["files"] = installed;
            // the vector packs are copied into the private directory and hash-checked against the signed inventory; every
            // later check reads the private copy (a release directory changed after the inventory check cannot be used)
            var incoming = Path.Combine(stagedDir, "incoming");
            Directory.CreateDirectory(incoming);
            var packCopies = new List<string>();
            for (int i = 0; i < vpacks.Count; i++)
            {
                var dst = Path.Combine(incoming, i + ".mimvec");
                File.Copy(Path.Combine(releaseDir, vpacks[i].PackRel), dst, overwrite: false);
                if (Sha(dst) != listed.GetValueOrDefault(vpacks[i].PackRel)) return Refuse("MODEL_INSTALL", $"{vpacks[i].PackRel} changed while being installed");
                packCopies.Add(dst);
            }
            // 5. ONNX load self-test (of the private copy)
            try { emb = load(modelDir); }
            catch (Exception e) when (e is not OutOfMemoryException) { return Refuse("MODEL_SELFTEST", "the model does not load: " + e.GetType().Name); }
            var probe = emb.EmbedOne("query: mimamsa model self-test", 128);
            double norm = Math.Sqrt(probe.Sum(x => (double)x * x));
            if (emb.ModelSha256 != modelSha || probe.Length != emb.Dim || probe.Any(x => !float.IsFinite(x)) || Math.Abs(norm - 1) > 1e-3)
                return Refuse("MODEL_SELFTEST", "the loaded model is not the pinned model or does not embed a probe to a finite unit vector");
            ev["self_test"] = new JsonObject { ["dim"] = emb.Dim, ["norm"] = norm };
            // 3a (continued): every pack's dimension is the installed model's (needs the self-tested model)
            foreach (var (vp, _, _, p) in vpacks)
                if (p.Dim != emb.Dim)
                    return Refuse(PackModelMismatch, $"[dimension] {(string?)vp["component_id"]}: pack dimension {p.Dim} differs from the model's {emb.Dim}; the whole model release is refused");
            // 6. vector packs for installed generations
            var vectorsFor = new List<string>();
            var packs = new JsonArray();
            var copies = new List<(string Gen, string Src, byte[] Params)>();
            loadFilteredGeneration ??= gen => GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, gen, includeLocallyExcluded: false);
            for (int i = 0; i < vpacks.Count; i++)
            {
                var (vp, packRel, prmBytes, p) = vpacks[i];
                string? target = null;
                foreach (var gen in cat.Installed())
                {
                    GenerationStore g;
                    try { g = loadGeneration(gen); }
                    catch (Exception e) when (e is GenerationLoadException or IOException or UnauthorizedAccessException or System.Text.Json.JsonException or InvalidOperationException or NullReferenceException)
                    { continue; }   // not a loadable generation (simulated or damaged): no pack can be verified for it
                    var keys = VectorPackVerifier.Inputs(g, p).Select(x => VectorPackVerifier.Key(modelSha, p.MaxTokens, x.Input));
                    if (VectorPackVerifier.SourceDigest(modelSha, p.MaxTokens, keys) != (string?)vp["source_digest"]) continue;
                    target = gen;
                    var spot = B04Sampling.Effective(contracts.GetValueOrDefault("VECTOR_PACK"), VectorPackVerifier.Spot, production: false);
                    var vev = VectorPackVerifier.Verify(g, packCopies[i], prmBytes, modelSha, (string)vp["result_digest"]!,
                        (string)vp["source_digest"]!, id, emb, spot, poolingExtension);
                    packs.Add(new JsonObject { ["generation"] = gen, ["result_digest"] = (string)vp["result_digest"]!, ["evidence"] = vev.ToJson(VectorPackVerifier.Required) });
                    if (!vev.Verified(VectorPackVerifier.Required))
                        return Refuse("MODEL_VECTOR_PACK", $"the vector pack for {gen} does not verify (REFUSE_RELEASE): {string.Join("; ", vev.Issues.Take(3))}", ev);
                    copies.Add((gen, packCopies[i], prmBytes));
                    if (!vectorsFor.Contains(gen, StringComparer.Ordinal)) vectorsFor.Add(gen);
                    break;
                }
                // a pack built over an installed generation WITHOUT its locally excluded copies targets a generation that is
                // not the release as shipped: refuse (it would otherwise be silently unused)
                if (target is null)
                    foreach (var gen in cat.Installed())
                    {
                        GenerationStore g;
                        try { g = loadFilteredGeneration(gen); }
                        catch (Exception e) when (e is GenerationLoadException or IOException or UnauthorizedAccessException or System.Text.Json.JsonException or InvalidOperationException or NullReferenceException)
                        { continue; }
                        var keys = VectorPackVerifier.Inputs(g, p).Select(x => VectorPackVerifier.Key(modelSha, p.MaxTokens, x.Input));
                        if (VectorPackVerifier.SourceDigest(modelSha, p.MaxTokens, keys) == (string?)vp["source_digest"])
                            return Refuse(PackModelMismatch, $"[generation] {(string?)vp["component_id"]}: built over generation {gen} without its locally excluded copies, not over the generation as shipped; the whole model release is refused");
                    }
                if (target is null) packs.Add(new JsonObject { ["component_id"] = (string?)vp["component_id"], ["generation"] = null, ["note"] = "built for no generation installed on this site; not used" });
            }
            (emb as IDisposable)?.Dispose(); emb = null;
            // every check passed: assemble the private directory exactly as it will be installed
            var vdir = Path.Combine(stagedDir, "vectors");
            Directory.CreateDirectory(vdir);
            foreach (var (gen, src, prmBytes) in copies)
            {
                if (!File.Exists(Path.Combine(vdir, gen + ".mimvec"))) File.Copy(src, Path.Combine(vdir, gen + ".mimvec"));
                File.WriteAllBytes(Path.Combine(vdir, gen + ".params.json"), prmBytes);   // for VerifiedVectors (serving)
            }
            TryDeleteDir(incoming);
            var prior = existing?.Verified == true ? existing.VectorsFor : new HashSet<string>();
            var allFor = vectorsFor.Concat(identicalRestage ? prior : []).Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToList();
            if (identicalRestage)
            {
                // keep the evidence of generations verified earlier and not re-verified now (VerifiedVectors reads their digests)
                foreach (var old in (priorEv!["vector_packs"] as JsonArray ?? []).OfType<JsonObject>())
                    if ((string?)old["generation"] is { } og && !vectorsFor.Contains(og, StringComparer.Ordinal) && prior.Contains(og))
                        packs.Add(old.DeepClone());
            }
            ev["vector_packs"] = packs;
            ev["vectors_for"] = new JsonArray(vectorsFor.Select(v => (JsonNode)v).ToArray());
            // 7. evidence (not a hashed record: it carries measured doubles), then the verified record (canonical as before)
            var evBytes = Encoding.UTF8.GetBytes(ev.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
            // COMMIT
            Hook(site, "before-commit");
            if (!identicalRestage)
            {
                DurableFile.WriteAtomic(Path.Combine(stagedDir, EvidenceFile), evBytes);
                GenerationCatalog.WriteModelRecord(stagedDir, true, allFor);
                Directory.CreateDirectory(site.ModelsDir);
                if (Directory.Exists(finalDir))
                {
                    // an earlier, never-verified attempt (crash before its record): it was never usable; set it aside
                    var aside = Path.Combine(site.ScratchDir, "model-staging", id + ".replaced." + Guid.NewGuid().ToString("N")[..8]);
                    Directory.Move(finalDir, aside);
                    Directory.Move(stagedDir, finalDir);
                    TryDeleteDir(aside);
                }
                else Directory.Move(stagedDir, finalDir);
                DurableFile.SyncDirectory(site.ModelsDir);
            }
            else
            {
                // identical model files: the installed embedder stays as it is; existing vector files must be identical
                var fdir = Path.Combine(finalDir, "vectors");
                foreach (var (gen, _, _) in copies)
                {
                    var have = Path.Combine(fdir, gen + ".mimvec");
                    if (File.Exists(have) && Sha(have) != Sha(Path.Combine(vdir, gen + ".mimvec")))
                        return Refuse("MODEL_RELEASE_ID_CONFLICT", $"release id {id} already carries different verified vectors for {gen}; release ids are immutable (nothing was changed)");
                }
                Directory.CreateDirectory(fdir);
                foreach (var (gen, _, prmBytes) in copies)
                {
                    var have = Path.Combine(fdir, gen + ".mimvec");
                    if (File.Exists(have)) continue;
                    DurableFile.WriteAtomic(Path.Combine(fdir, gen + ".params.json"), prmBytes);
                    File.Move(Path.Combine(vdir, gen + ".mimvec"), have);
                }
                Hook(site, "restage:vectors-written");
                DurableFile.WriteAtomic(Path.Combine(finalDir, EvidenceFile), evBytes);
                Hook(site, "restage:evidence-written");
                GenerationCatalog.WriteModelRecord(finalDir, true, allFor);
            }
            log?.Invoke($"model staging: {id} staged (development; model {modelSha[..12]}; vectors for {string.Join(",", vectorsFor)})");
            return new(true, id, modelSha, [], vectorsFor, ev);
        }
        finally
        {
            (emb as IDisposable)?.Dispose();
            if (Directory.Exists(stagedDir)) TryDeleteDir(stagedDir);
            lease.Dispose();
        }
    }

    static void TryDeleteDir(string d)
    {
        try { Directory.Delete(d, recursive: true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }

    /// Installed, verified models by model sha (for GenerationStaging's vector-pack verification). Only models whose
    /// MODEL_EVIDENCE.json and MODEL_VERIFIED.json both exist, verified, and whose installed model.onnx still hashes to
    /// the recorded sha.
    public static Func<string, InstalledModel?> Installed(SiteLayout site, Func<string, IPassageEmbedder> load)
    {
        var cache = new Dictionary<string, InstalledModel?>(StringComparer.Ordinal);
        return sha =>
        {
            if (cache.TryGetValue(sha, out var hit)) return hit;
            InstalledModel? found = null;
            var cat = new GenerationCatalog(site);
            if (Directory.Exists(site.ModelsDir))
                foreach (var d in Directory.GetDirectories(site.ModelsDir).Order(StringComparer.Ordinal))
                {
                    var evPath = Path.Combine(d, EvidenceFile);
                    if (!File.Exists(evPath)) continue;
                    var ev = JsonNode.Parse(File.ReadAllBytes(evPath))!.AsObject();
                    var id = Path.GetFileName(d);
                    if ((string?)ev["model_sha256"] != sha || cat.Model(id) is not { Verified: true }) continue;
                    var onnx = Path.Combine(d, "embedder", "onnx", "model.onnx");
                    if (!File.Exists(onnx) || Sha(onnx) != sha) continue;
                    found = new InstalledModel(id, load(Path.Combine(d, "embedder")));
                    break;
                }
            cache[sha] = found;
            return found;
        };
    }
}
