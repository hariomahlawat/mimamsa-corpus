// C16 S3-B (owner safeguard SG: missing semantic vectors never trigger silent embedding at the deployment site).
// With activation enabled, the web service obtains passage vectors ONLY here: from a vector pack that staging VERIFIED
// for this generation (B04 VECTOR_PACK, B10), through DenseIndex.FromVerifiedPack. Nothing here embeds a passage. A
// missing, unverified, tampered or mismatched pack gives no scorer: the generation is served lexical-only
// (DEGRADED_LEXICAL_ONLY) and a content-free reason is logged. Query-time embedding of the user's single query stays
// (bounded), and is further gated per request by the pin's semantic-search availability (M1/M2/K1; SearchService.SemanticAllowed).
// Default mode (activation off) does not use this: the C15 DenseIndex.Build path is unchanged and development-only.
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Hybrid;

public static class VerifiedVectors
{
    public sealed record Result(DenseIndex? Scorer, string Reason, string? Source);

    /// C16 S3 acceptance (fail-closed fix): how the site would embed the user's query and how it believes passages were
    /// embedded (the S3-E settings Pooling, QueryPrefix, PassagePrefix, PassageContext), taken from the constructed
    /// embedder and the configuration. A verified pack records its own parameters (params.json: pooling, prefixes; its
    /// keys are prefix + passage text, i.e. PassageContext "none"). If any of these differ, the query vectors would not
    /// live in the pack's space: the generation is served lexical-only (QUERY_EMBEDDING_PARAMS_MISMATCH), never silently
    /// mismatched. The defaults equal the C15/C16 pack parameters, so default behaviour is unchanged.
    public sealed record QueryEmbedding(string Pooling, string QueryPrefix, string PassagePrefix, string PassageContext)
    {
        public static readonly QueryEmbedding Default = new(VectorPackParams.Pooling, "query: ", "passage: ", "none");

        /// Content-free list of the parameters that differ from the pack's (empty when compatible).
        public List<string> Mismatches(VectorPackParams p)
        {
            var m = new List<string>();
            // p.PoolingMode is always "mean" unless the off-by-default pooling-extension proposal switch admitted another
            if (!string.Equals(Pooling, p.PoolingMode, StringComparison.Ordinal)) m.Add("pooling");
            if (!string.Equals(QueryPrefix, p.QueryPrefix, StringComparison.Ordinal)) m.Add("query_prefix");
            if (!string.Equals(PassagePrefix, p.PassagePrefix, StringComparison.Ordinal)) m.Add("passage_prefix");
            if (!string.Equals(PassageContext, "none", StringComparison.Ordinal)) m.Add("passage_context");
            return m;
        }
    }

    public const string QueryParamsMismatch = "QUERY_EMBEDDING_PARAMS_MISMATCH";

    /// Start-up guard: refuses any configuration that would embed passages on an activation site. The C15 vector cache
    /// (Mimamsa:Hybrid:CacheDir) exists only to embed missing passages, so it is refused with activation enabled.
    public static void RefuseSiteEmbedding(bool activationEnabled, bool hybridEnabled, string? cacheDir)
    {
        if (activationEnabled && hybridEnabled && !string.IsNullOrEmpty(cacheDir))
            throw new InvalidOperationException("SITE_EMBEDDING_REFUSED: Mimamsa:Hybrid:CacheDir would embed missing passages; with activation enabled vectors come only from verified vector packs (remove the setting)");
    }

    /// V3 integration (S1 x C16 S3-B, owner decision "Narrow the check"): the V3 H1 provision hybrid
    /// (Mimamsa:Search:ProvisionHybrid:Enabled) embeds provision text on site, so it is refused with activation enabled.
    public static void RefuseProvisionSiteEmbedding(bool activationEnabled, bool provisionHybridEnabled)
    {
        if (activationEnabled && provisionHybridEnabled)
            throw new InvalidOperationException("SITE_EMBEDDING_REFUSED: Mimamsa:Search:ProvisionHybrid:Enabled embeds provision text on site; with activation enabled vectors come only from verified vector packs (remove the setting)");
    }

    static string? S(JsonNode? n) => n is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;

    /// The verified pack for generation g and the embedder's model, as a scorer; or none, with why (content-free).
    /// The model sha of an installed, verified model release (MODEL_EVIDENCE.json), or null.
    public static string? InstalledModelSha(SiteLayout site, string modelRelease)
    {
        try
        {
            if (new GenerationCatalog(site).Model(modelRelease) is not { Verified: true }) return null;
            var ev = JsonNode.Parse(File.ReadAllBytes(Path.Combine(site.ModelsDir, SiteLayout.CheckId(modelRelease), ModelStaging.EvidenceFile)))!.AsObject();
            return S(ev["model_sha256"]);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or System.Text.Json.JsonException or InvalidOperationException or NullReferenceException or ArgumentException or FormatException)
        { return null; }
    }

    /// C16-RR-04: null when the installed, verified model release `modelRelease` may be scored with `emb`: its recorded
    /// full embedder identity (MODEL_EVIDENCE.json `embedder_identity`: model, tokenizer bytes, ONNX external data,
    /// dimension, query truncation, pooling, prefixes) equals the embedder's. Otherwise a content-free reason.
    public static string? ReleaseIdentityProblem(SiteLayout site, string modelRelease, IPassageEmbedder emb)
    {
        JsonObject ev;
        try
        {
            if (new GenerationCatalog(site).Model(modelRelease) is not { Verified: true }) return "the model release is not installed and verified";
            ev = JsonNode.Parse(File.ReadAllBytes(Path.Combine(site.ModelsDir, SiteLayout.CheckId(modelRelease), ModelStaging.EvidenceFile)))!.AsObject();
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or System.Text.Json.JsonException or InvalidOperationException or NullReferenceException or ArgumentException or FormatException or ActivationRefused)
        { return "the model release's record or evidence is unreadable"; }
        return ModelStaging.ServingIdentityProblem(ev[ModelStaging.IdentityKey] as JsonObject, emb);
    }

    /// `modelRelease` (C16-IR97-01): when given, the scorer is built ONLY from vectors bound to that model release (its
    /// installed verified vectors, or the generation's own pack built for that release's model), and only when that
    /// release's model is `emb`'s model; otherwise null (never another installed model's vectors).
    public static Result Load(string siteRoot, GenerationStore g, SearchIndex ix, IPassageEmbedder emb, string modelLabel, QueryEmbedding query,
                              bool poolingExtension = false, string? modelRelease = null)
    {
        ArgumentNullException.ThrowIfNull(query);
        var site = new SiteLayout(siteRoot);
        var cat = new GenerationCatalog(site);
        var tried = new List<string>();
        string? boundSha = null;
        if (modelRelease is not null)
        {
            boundSha = InstalledModelSha(site, modelRelease);
            if (boundSha is null || boundSha != emb.ModelSha256)
                return new Result(null, $"model release {modelRelease} is not installed and verified for the embedder's model", null);
            // C16-RR-04: and for the embedder's tokenizer, external data and query configuration
            if (ReleaseIdentityProblem(site, modelRelease, emb) is { } why)
                return new Result(null, $"model release {modelRelease}: {why}", null);
        }
        // A. the generation's own VECTOR_PACK, staged VERIFIED (bound by the staging marker)
        var gdir = Path.Combine(site.GenerationsDir, g.GenerationId);
        if (cat.MarkerProblem(g.GenerationId, full: false, out var marker) is null && S(marker?["components"]?["state:VECTOR_PACK"]) == "VERIFIED"
            && File.Exists(Path.Combine(gdir, "KNOWLEDGE_RELEASE.json")))
        {
            var km = JsonNode.Parse(File.ReadAllBytes(Path.Combine(gdir, "KNOWLEDGE_RELEASE.json")))!.AsObject();
            var vp = km["components"]!.AsArray().Select(c => c!.AsObject()).FirstOrDefault(c => S(c["kind"]) == "VECTOR_PACK");
            var files = vp?["files"]?.AsArray().Select(f => S(f?["path"])).Where(f => f is not null).ToList() ?? [];
            var pack = files.FirstOrDefault(f => f!.EndsWith(".mimvec", StringComparison.Ordinal));
            var prm = files.FirstOrDefault(f => f!.EndsWith(".params.json", StringComparison.Ordinal));
            if (vp is not null && pack is not null && prm is not null && (boundSha is null || S(vp["model_sha256"]) == boundSha))
            {
                var r = Try(ix, emb, query, Path.Combine(gdir, pack), Path.Combine(gdir, prm), S(vp["model_sha256"]), S(vp["result_digest"]), modelLabel, "generation pack", poolingExtension);
                if (r.Scorer is not null) return r;
                tried.Add(r.Reason);
            }
        }
        // B. an installed, verified model whose verified vectors cover this generation (intelligence release, B10)
        if (Directory.Exists(site.ModelsDir))
            foreach (var d in Directory.GetDirectories(site.ModelsDir).Order(StringComparer.Ordinal))
            {
                var id = Path.GetFileName(d);
                if (modelRelease is not null && id != modelRelease) continue;   // C16-IR97-01: only the bound release
                var evPath = Path.Combine(d, ModelStaging.EvidenceFile);
                if (!File.Exists(evPath) || cat.Model(id) is not { Verified: true } m || !m.VectorsFor.Contains(g.GenerationId)) continue;
                JsonObject ev;
                try { ev = JsonNode.Parse(File.ReadAllBytes(evPath))!.AsObject(); } catch (System.Text.Json.JsonException) { tried.Add("model evidence unreadable"); continue; }
                if (S(ev["model_sha256"]) != emb.ModelSha256) continue;
                var digest = (ev["vector_packs"] as JsonArray)?.Select(p => p as JsonObject).FirstOrDefault(p => S(p?["generation"]) == g.GenerationId) is { } pe ? S(pe["result_digest"]) : null;
                var r = Try(ix, emb, query, Path.Combine(d, "vectors", g.GenerationId + ".mimvec"), Path.Combine(d, "vectors", g.GenerationId + ".params.json"),
                            S(ev["model_sha256"]), digest, modelLabel, "installed model " + id, poolingExtension);
                if (r.Scorer is not null) return r;
                tried.Add(r.Reason);
            }
        return new Result(null, tried.Count == 0 ? "no verified vector pack for this generation and model" : string.Join("; ", tried.Distinct()), null);
    }

    /// The deterministic checks again at load (the pack bytes may have changed since staging): trailer, model identity,
    /// result digest, and a vector for every indexed passage. Never embeds a passage.
    static Result Try(SearchIndex ix, IPassageEmbedder emb, QueryEmbedding query, string packPath, string paramsPath, string? declaredModel, string? declaredDigest, string label, string source,
                      bool poolingExtension)
    {
        if (!File.Exists(packPath) || !File.Exists(paramsPath)) return new(null, $"{source}: pack missing", null);
        VectorPackParams p;
        try { p = VectorPackParams.Parse(File.ReadAllBytes(paramsPath), poolingExtension); }
        catch (Exception e) when (e is FormatException or System.Text.Json.JsonException or InvalidOperationException or NullReferenceException) { return new(null, $"{source}: params unreadable", null); }
        if (declaredModel is null || p.ModelSha256 != declaredModel || emb.ModelSha256 != declaredModel || emb.Dim != p.Dim)
            return new(null, $"{source}: model and pack mismatch", null);
        // the query must be embedded exactly as the pack's passages were (pooling, prefixes, passage context)
        if (query.Mismatches(p) is { Count: > 0 } mm)
            return new(null, $"{source}: {QueryParamsMismatch} ({string.Join(", ", mm)})", null);
        var file = VectorPackFile.Open(packPath, out var why);
        if (file is null) return new(null, $"{source}: pack failed its trailer ({why})", null);
        if (declaredDigest is null || file.ResultDigest() != declaredDigest) return new(null, $"{source}: pack differs from the verified digest", null);
        try { return new(DenseIndex.FromVerifiedPack(ix, emb, file, p, label), "verified", source); }
        catch (InvalidOperationException) { return new(null, $"{source}: pack does not cover every indexed passage", null); }
    }
}
