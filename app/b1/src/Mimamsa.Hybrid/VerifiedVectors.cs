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

    /// Start-up guard: refuses any configuration that would embed passages on an activation site. The C15 vector cache
    /// (Mimamsa:Hybrid:CacheDir) exists only to embed missing passages, so it is refused with activation enabled.
    public static void RefuseSiteEmbedding(bool activationEnabled, bool hybridEnabled, string? cacheDir)
    {
        if (activationEnabled && hybridEnabled && !string.IsNullOrEmpty(cacheDir))
            throw new InvalidOperationException("SITE_EMBEDDING_REFUSED: Mimamsa:Hybrid:CacheDir would embed missing passages; with activation enabled vectors come only from verified vector packs (remove the setting)");
    }

    static string? S(JsonNode? n) => n is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;

    /// The verified pack for generation g and the embedder's model, as a scorer; or none, with why (content-free).
    public static Result Load(string siteRoot, GenerationStore g, SearchIndex ix, IPassageEmbedder emb, string modelLabel)
    {
        var site = new SiteLayout(siteRoot);
        var cat = new GenerationCatalog(site);
        var tried = new List<string>();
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
            if (vp is not null && pack is not null && prm is not null)
            {
                var r = Try(ix, emb, Path.Combine(gdir, pack), Path.Combine(gdir, prm), S(vp["model_sha256"]), S(vp["result_digest"]), modelLabel, "generation pack");
                if (r.Scorer is not null) return r;
                tried.Add(r.Reason);
            }
        }
        // B. an installed, verified model whose verified vectors cover this generation (intelligence release, B10)
        if (Directory.Exists(site.ModelsDir))
            foreach (var d in Directory.GetDirectories(site.ModelsDir).Order(StringComparer.Ordinal))
            {
                var id = Path.GetFileName(d);
                var evPath = Path.Combine(d, ModelStaging.EvidenceFile);
                if (!File.Exists(evPath) || cat.Model(id) is not { Verified: true } m || !m.VectorsFor.Contains(g.GenerationId)) continue;
                JsonObject ev;
                try { ev = JsonNode.Parse(File.ReadAllBytes(evPath))!.AsObject(); } catch (System.Text.Json.JsonException) { tried.Add("model evidence unreadable"); continue; }
                if (S(ev["model_sha256"]) != emb.ModelSha256) continue;
                var digest = (ev["vector_packs"] as JsonArray)?.Select(p => p as JsonObject).FirstOrDefault(p => S(p?["generation"]) == g.GenerationId) is { } pe ? S(pe["result_digest"]) : null;
                var r = Try(ix, emb, Path.Combine(d, "vectors", g.GenerationId + ".mimvec"), Path.Combine(d, "vectors", g.GenerationId + ".params.json"),
                            S(ev["model_sha256"]), digest, modelLabel, "installed model " + id);
                if (r.Scorer is not null) return r;
                tried.Add(r.Reason);
            }
        return new Result(null, tried.Count == 0 ? "no verified vector pack for this generation and model" : string.Join("; ", tried.Distinct()), null);
    }

    /// The deterministic checks again at load (the pack bytes may have changed since staging): trailer, model identity,
    /// result digest, and a vector for every indexed passage. Never embeds a passage.
    static Result Try(SearchIndex ix, IPassageEmbedder emb, string packPath, string paramsPath, string? declaredModel, string? declaredDigest, string label, string source)
    {
        if (!File.Exists(packPath) || !File.Exists(paramsPath)) return new(null, $"{source}: pack missing", null);
        VectorPackParams p;
        try { p = VectorPackParams.Parse(File.ReadAllBytes(paramsPath)); }
        catch (Exception e) when (e is FormatException or System.Text.Json.JsonException or InvalidOperationException or NullReferenceException) { return new(null, $"{source}: params unreadable", null); }
        if (declaredModel is null || p.ModelSha256 != declaredModel || emb.ModelSha256 != declaredModel || emb.Dim != p.Dim)
            return new(null, $"{source}: model and pack mismatch", null);
        var file = VectorPackFile.Open(packPath, out var why);
        if (file is null) return new(null, $"{source}: pack failed its trailer ({why})", null);
        if (declaredDigest is null || file.ResultDigest() != declaredDigest) return new(null, $"{source}: pack differs from the verified digest", null);
        try { return new(DenseIndex.FromVerifiedPack(ix, emb, file, p, label), "verified", source); }
        catch (InvalidOperationException) { return new(null, $"{source}: pack does not cover every indexed passage", null); }
    }
}
