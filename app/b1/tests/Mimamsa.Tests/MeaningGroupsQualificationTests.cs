// The provision-meaning vectors of a real library checked by repeating the groups they were embedded in (EmbeddingBatches).
// Runs only when MIMAMSA_MEANING_GROUPS names a context file; otherwise it does nothing. The listing holds provision texts and may hold
// private notes: it stays on this machine. Development sample and tolerance: it qualifies the check, not a release.
//   { "site": …, "notes": …|null, "listing": …|null, "model": …, "model_sha256": …, "pack": …, "batches": …|null, "sample": 20, "seed": …|null, "result": … }
// "seed": another sample than the one the release's own name gives.
// With "listing" the texts are written there and nothing else is done (input of tools/meaning/embedding_batches.py).
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Tests;

public class MeaningGroupsQualificationTests
{
    [Fact]
    public void TheRealVectorsAreCheckedByRepeatingTheirGroups()
    {
        if (Environment.GetEnvironmentVariable("MIMAMSA_MEANING_GROUPS") is not { Length: > 0 } ctxPath) return;
        var ctx = JsonNode.Parse(File.ReadAllText(ctxPath))!.AsObject();
        string? S(string k) => (string?)ctx[k];
        var g = GenerationStore.Load(S("site")!, null, TextStoreOptions.Memory, null);
        var index = SearchIndex.OpenForVerification(g, Path.Combine(S("site")!, "generations", g.GenerationId, "accelerators", "search-index", IndexStore.DbFile));
        var units = ProvisionIndex.Build(index); index.Release();
        var notes = S("notes") is { } store ? MimlNavigation.NotesByProvision(store) : null;
        if (S("listing") is { } listing)
        {
            using var o = new StreamWriter(listing);
            var (texts, owner) = ProvisionTexts.For(units, "", notes);
            for (int i = 0; i < texts.Count; i++) o.WriteLine(JsonSerializer.Serialize(new { t = texts[i], doc = units.Units[owner[i]].DocId }));
            return;
        }
        var dir = S3b.NewDir("groups");
        try
        {
            using var model = new Mimamsa.Hybrid.E5Embedder(S("model")!, 4, false, S("model_sha256")!, onnxFile: "onnx/model_int8.onnx", pooling: "cls") { QueryPrefix = "", PassagePrefix = "" };
            JsonObject Put(string rel, byte[] bytes)
            {
                var p = Path.Combine(dir, rel.Replace('/', Path.DirectorySeparatorChar)); Directory.CreateDirectory(Path.GetDirectoryName(p)!); File.WriteAllBytes(p, bytes);
                return new JsonObject { ["path"] = rel, ["sha256"] = Convert.ToHexStringLower(SHA256.HashData(bytes)) };
            }
            var files = new JsonArray(Put(ProductComponents.MeaningPath, File.ReadAllBytes(S("pack")!)),
                Put(ProductComponents.MeaningParamsPath, JsonSerializer.SerializeToUtf8Bytes(new { format = MeaningPackParams.Format, model_sha256 = model.ModelSha256, tokenizer_sha256 = model.TokenizerSha256,
                    dim = model.Dim, max_tokens = 256, passage_prefix = "", query_prefix = "", pooling = "cls", normalised = true })));
            if (S("batches") is { } b) files.Add(Put(ProductComponents.MeaningBatchesPath, File.ReadAllBytes(b)));
            var pack = VectorPackFile.Open(S("pack")!, out var why) ?? throw new InvalidOperationException(why);
            var comp = new JsonObject { ["files"] = files, ["model_sha256"] = model.ModelSha256, ["result_digest"] = pack.ResultDigest(), ["source_digest"] = VectorPackVerifier.SourceDigest(model.ModelSha256, 256, pack.Keys) };
            var ev = ProductComponents.VerifyMeaning(units, notes, dir, comp, S("seed") ?? g.GenerationId, model,
                B04Sampling.Override(VectorPackVerifier.Spot, (int)ctx["sample"]!, B04Sampling.DevelopmentDefaults[VectorPackVerifier.Spot].Tolerance));
            File.WriteAllText(S("result")!, ev.ToJson(VectorPackVerifier.Required).ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        }
        finally { S3b.Delete(dir); }
    }
}
