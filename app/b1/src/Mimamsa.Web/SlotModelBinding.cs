// C16-IR97-01 (independent review, 2026-12-06): knowledge AND model identity binding of a served generation slot.
//
// Before this fix a slot was keyed by its knowledge id only, GenerationHost.AttachTo discarded the model argument of
// PREPARE/OPEN, LoadSlot used the process-start embedder, and VerifiedVectors took any installed model whose sha matched
// that embedder. A MODELS transition M1 -> M2 could therefore reach OPEN and hand out a semantic-enabled pin naming M2
// while every request was still scored with M1's vectors (and M1's model).
//
// Now:
//   - a slot is keyed by (knowledge id, model release id); a model-only transition PREPAREs a new slot and OPEN switches
//     to it, so a request pinned to (K, M1) keeps M1's slot and a request pinned to (K, M2) gets M2's slot;
//   - the slot's scorer is built from the vectors of exactly that model release (VerifiedVectors.Load modelRelease);
//   - a slot whose (K, M) is semantic-enabled but whose model release is not the model this process embeds queries with
//     cannot be served: its load throws MODEL_NOT_SERVABLE, so PREPARE refuses the transition (the old pair keeps
//     serving) and a process restarted onto such a pair does not serve (fail closed) rather than score with another model;
//   - a request uses the semantic path only when its pin allows it AND its slot carries a scorer bound to the pin's model;
//   - (C16-RR-04) "the model" is the FULL embedder identity the release recorded at staging: model.onnx, tokenizer bytes,
//     ONNX external data, dimension, query truncation, pooling and prefixes; any difference is MODEL_NOT_SERVABLE.
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;

namespace Mimamsa.Web;

public sealed class ModelNotServableException(string message) : InvalidOperationException(message);

public static class SlotModelBinding
{
    const char Sep = '\u001f';   // never part of a release id (SiteLayout.CheckId)

    public static string Key(string knowledge, string? models) => models is null ? knowledge : knowledge + Sep + models;

    public static (string Knowledge, string? Models) Parse(string key)
    {
        var i = key.IndexOf(Sep);
        return i < 0 ? (key, null) : (key[..i], key[(i + 1)..]);
    }

    static string Short(string? sha) => sha is { Length: >= 12 } ? sha[..12] : sha ?? "(none)";

    /// The model release whose verified vectors must score the slot (knowledge, models): null when the slot is
    /// lexical-only (no embedder, no model, or semantic search not enabled for the pair). Throws
    /// ModelNotServableException when the pair is semantic-enabled but the release's model is not `emb`'s model.
    public static string? RequiredModelRelease(SiteLayout site, string knowledge, string? models, IPassageEmbedder? emb)
    {
        if (emb is null || models is null) return null;
        if (!SiteInspector.SemanticSearchEnabled(new GenerationCatalog(site), knowledge, models)) return null;
        var sha = VerifiedVectors.InstalledModelSha(site, models);
        if (sha is null || sha != emb.ModelSha256)
            throw new ModelNotServableException(
                $"MODEL_NOT_SERVABLE: the model release {models} (model {Short(sha)}) is not the model this process embeds queries with ({Short(emb.ModelSha256)}); it is never scored with another model");
        // C16-RR-04: the ONNX sha alone is not the embedder. The release's recorded tokenizer bytes, ONNX external data and
        // embedding configuration must be the process embedder's too (an identical model.onnx with another tokenizer, a
        // wrong tokenizer override or another query configuration would embed queries outside the release's vector space).
        if (VerifiedVectors.ReleaseIdentityProblem(site, models, emb) is { } why)
            throw new ModelNotServableException(
                $"MODEL_NOT_SERVABLE: the model release {models} cannot be scored by this process's embedder ({why}); it is never scored with another tokenizer or configuration");
        return models;
    }

    /// The scorer of slot (g, models), bound to exactly that model release (null scorer: lexical-only, with a reason).
    public static VerifiedVectors.Result Scorer(SiteLayout site, GenerationStore g, SearchIndex ix, IPassageEmbedder? emb, string? models, string label,
                                                VerifiedVectors.QueryEmbedding query, bool poolingExtension = false)
    {
        var bind = RequiredModelRelease(site, g.GenerationId, models, emb);
        if (bind is null) return new VerifiedVectors.Result(null, "semantic search is not enabled for this knowledge and model (lexical-only)", null);
        return VerifiedVectors.Load(site.Root, g, ix, emb!, label, query, poolingExtension, modelRelease: bind);
    }
}
