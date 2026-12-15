// C16 Stage 4 S4-08 (ACC-a, owner decision 2026-12-05): a model (intelligence) release that carries an incompatible
// model-keyed vector pack is refused AS A WHOLE, fail-closed, with MODEL_RELEASE_PACK_MODEL_MISMATCH. Before S4-08 a pack
// keyed by another model staged and was silently unused (lexical-only). For a refused release nothing is staged in the
// catalog, no MODEL_EVIDENCE.json or vectors are written, and the journal refuses to activate it (NOT_STAGED).
//
// The matrix covers every condition of the rule (ModelStaging step 6a):
//   component  - the VECTOR_PACK component declares another model than the release's embedder;
//   file_name  - the pack files are not named for (keyed by) the release's model;
//   params     - params.json names another model;
//   dimension  - params dimension differs from the self-tested model, or the pack header from params;
//   embedding  - params violate the release's embedding params (pooling, normalisation, or one release declaring two
//                different max_tokens / prefixes for the same model);
//   keys       - the declared source digest is not the digest of the pack's own keys under the release's model
//                (keys built by another model);
//   generation - the pack was built over an installed generation WITHOUT its locally excluded copies, i.e. not the
//                generation as shipped.
// A valid release (including one on a site with a local withdrawal: verification against the release as shipped) still
// stages and serves.
using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

public class C16S4ModelReleasePackTests
{
    const string Code = "MODEL_RELEASE_PACK_MODEL_MISMATCH";
    static string Sha(byte[] b) => Convert.ToHexStringLower(SHA256.HashData(b));
    static string Msha => ModelReleaseBuilder.ModelSha;
    static TrustList Trust(DevRegisterKey k) => TrustList.Parse(DevRegisterKey.TrustList((k, ["model"], false)));
    static DateOnly Today => DateOnly.FromDateTime(DateTime.UtcNow);
    static string ParamsRel(int i = 0) => $"accelerators/vectors/g{i}/{Msha}.params.json";
    static string PackRel(int i = 0) => $"accelerators/vectors/g{i}/{Msha}.mimvec";

    /// Fixture site with a full copy of the SYN generation; optionally one document withdrawn locally (marked
    /// locally_excluded and not servable, as the S3-C importer does).
    static (FixtureSite Site, string G, string? Withdrawn) Site(string label, bool withdrawOne = false)
    {
        var g = Syn.Gen.GenerationId;
        var site = new FixtureSite(label, ["L1", g], "L1", null, new Dictionary<string, (bool, string[])>(), lexicalOnly: ["L1"]);
        foreach (var f in Directory.GetFiles(Syn.Site, "*", SearchOption.AllDirectories).Where(f => !Path.GetFileName(f).Equals("ACTIVE", StringComparison.Ordinal)))
        {
            var rel = Path.GetRelativePath(Syn.Site, f);
            if (rel.StartsWith("generations", StringComparison.Ordinal) && !rel.StartsWith(Path.Combine("generations", g), StringComparison.Ordinal)) continue;
            var dst = Path.Combine(site.Root, rel);
            if (File.Exists(dst)) continue;
            Directory.CreateDirectory(Path.GetDirectoryName(dst)!); File.Copy(f, dst);
            File.SetAttributes(dst, FileAttributes.Normal);
        }
        string? withdrawn = null;
        if (withdrawOne)
        {
            // the first indexed document (so the withdrawal changes the passage set a pack is built over)
            var shipped = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
            withdrawn = Mimamsa.Core.Search.SearchIndex.IndexedDocuments(shipped).First().DocId;
            var gp = Path.Combine(site.Root, "generations", g, "generation.json");
            var o = JsonNode.Parse(File.ReadAllText(gp))!.AsObject();
            var docs = o["servable"]!["documents"]!.AsArray();
            var keep = new JsonArray(docs.Select(x => (string)x!).Where(x => x != withdrawn).Select(x => (JsonNode)x).ToArray());
            o["servable"]!["documents"] = keep;
            o["locally_excluded"] = new JsonObject { ["documents"] = new JsonArray(withdrawn), ["derived_text"] = new JsonArray(), ["candidates"] = new JsonArray() };
            File.WriteAllText(gp, o.ToJsonString());
        }
        return (site, g, withdrawn);
    }

    /// Recomputes every component file sha in the manifest from disk (an edit made before signing stays validly signed).
    static void Rehash(string dir)
    {
        var km = Path.Combine(dir, "KNOWLEDGE_RELEASE.json");
        var m = JsonNode.Parse(File.ReadAllText(km))!.AsObject();
        foreach (var c in m["components"]!.AsArray())
            foreach (var f in c!["files"]!.AsArray())
                f!["sha256"] = Sha(File.ReadAllBytes(Path.Combine(dir, ((string)f["path"]!).Replace('/', Path.DirectorySeparatorChar))));
        File.WriteAllText(km, m.ToJsonString());
    }

    static void EditManifest(string dir, Action<JsonObject> edit)
    {
        var km = Path.Combine(dir, "KNOWLEDGE_RELEASE.json");
        var m = JsonNode.Parse(File.ReadAllText(km))!.AsObject();
        edit(m);
        File.WriteAllText(km, m.ToJsonString());
    }

    static void EditParams(string dir, string rel, Action<JsonObject> edit)
    {
        var pp = Path.Combine(dir, rel.Replace('/', Path.DirectorySeparatorChar));
        var o = JsonNode.Parse(File.ReadAllText(pp))!.AsObject();
        edit(o);
        File.WriteAllBytes(pp, Encoding.UTF8.GetBytes(o.ToJsonString()));
    }

    /// Adds a second VECTOR_PACK component for the same generation built with other max_tokens.
    static void AddSecondPack(string dir, GenerationStore g, int maxTokens, Action<JsonObject>? editParams = null)
    {
        var vdir = Path.Combine(dir, "accelerators", "vectors", "g1");
        Directory.CreateDirectory(vdir);
        var pack = S3b.BuildPack(g, new HashEmbedder(Msha), vdir, maxTokens);
        File.Move(pack.Path, Path.Combine(vdir, Msha + ".mimvec"));
        var prm = JsonNode.Parse(pack.Params)!.AsObject();
        editParams?.Invoke(prm);
        File.WriteAllBytes(Path.Combine(vdir, Msha + ".params.json"), Encoding.UTF8.GetBytes(prm.ToJsonString()));
        EditManifest(dir, m => m["components"]!.AsArray().Add(new JsonObject
        {
            ["component_id"] = "vectors-1", ["kind"] = "VECTOR_PACK", ["model_sha256"] = Msha, ["fallback"] = "REFUSE_RELEASE",
            ["result_digest"] = pack.ResultDigest, ["source_digest"] = pack.SourceDigest,
            ["files"] = new JsonArray(new JsonObject { ["path"] = PackRel(1), ["sha256"] = "" }, new JsonObject { ["path"] = ParamsRel(1), ["sha256"] = "" }),
        }));
        Rehash(dir);
    }

    public static IEnumerable<object[]> Matrix() =>
    [
        ["component_declares_other_model", "component"],
        ["files_named_for_other_model", "file_name"],
        ["params_name_other_model", "params"],
        ["params_dimension_differs_from_model", "dimension"],
        ["pack_header_dimension_differs_from_params", "dimension"],
        ["params_pooling_cls", "embedding"],
        ["params_not_normalised", "embedding"],
        ["second_pack_other_max_tokens", "embedding"],
        ["second_pack_other_query_prefix", "embedding"],
        ["keys_built_by_other_model_relabelled", "keys"],
        ["pack_built_without_locally_excluded_copies", "generation"],
    ];

    [Theory]
    [MemberData(nameof(Matrix))]
    public void AnIncompatibleModelKeyedPackRefusesTheWholeRelease(string id, string condition)
    {
        var (site, g, _) = Site("s4mm" + Math.Abs(id.GetHashCode() % 10000), withdrawOne: condition == "generation");
        using var _ = site;
        var key = new DevRegisterKey();
        var shipped = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g, includeLocallyExcluded: true);
        var dir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        var rid = "M-s4-" + id.Replace('_', '-');
        try
        {
            IPassageEmbedder? packEmb = null;
            IEnumerable<GenerationStore> packsFor = [shipped];
            Action<string>? before = null;
            switch (id)
            {
                case "component_declares_other_model":
                    before = d => EditManifest(d, m => { foreach (var c in m["components"]!.AsArray()) if ((string?)c!["kind"] == "VECTOR_PACK") c["model_sha256"] = S3b.ModelB; });
                    break;
                case "files_named_for_other_model":
                    before = d =>
                    {
                        foreach (var ext in new[] { ".mimvec", ".params.json" })
                            File.Move(Path.Combine(d, "accelerators", "vectors", "g0", Msha + ext), Path.Combine(d, "accelerators", "vectors", "g0", S3b.ModelB + ext));
                        EditManifest(d, m => { foreach (var c in m["components"]!.AsArray()) foreach (var f in c!["files"]!.AsArray()) f!["path"] = ((string)f["path"]!).Replace(Msha, S3b.ModelB, StringComparison.Ordinal); });
                        // MODEL_FILE paths contain no sha, so only the pack paths changed
                    };
                    break;
                case "params_name_other_model":
                    packEmb = new HashEmbedder(S3b.ModelB);                       // the S3 acceptance `stage_wrong_model` case
                    break;
                case "params_dimension_differs_from_model":
                    packEmb = new HashEmbedder(Msha, 16);
                    break;
                case "pack_header_dimension_differs_from_params":
                    packEmb = new HashEmbedder(Msha, 16);
                    before = d => { EditParams(d, ParamsRel(), o => o["dim"] = 8); Rehash(d); };
                    break;
                case "params_pooling_cls":
                    before = d => { EditParams(d, ParamsRel(), o => o["pooling"] = "cls"); Rehash(d); };
                    break;
                case "params_not_normalised":
                    before = d => { EditParams(d, ParamsRel(), o => o["normalised"] = false); Rehash(d); };
                    break;
                case "second_pack_other_max_tokens":
                    before = d => AddSecondPack(d, shipped, 128);
                    break;
                case "second_pack_other_query_prefix":
                    before = d => AddSecondPack(d, shipped, 256, o => o["query_prefix"] = "search_query: ");
                    break;
                case "keys_built_by_other_model_relabelled":
                    packEmb = new HashEmbedder(S3b.ModelB);
                    before = d => { EditParams(d, ParamsRel(), o => o["model_sha256"] = Msha); Rehash(d); };
                    break;
                case "pack_built_without_locally_excluded_copies":
                    packsFor = [GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g, includeLocallyExcluded: false)];
                    break;
                default: throw new ArgumentException(id);
            }
            var rel = ModelReleaseBuilder.Write(dir, rid, packsFor, key.Sign, packEmbedder: packEmb, beforeSigning: before);
            var rep = ModelStaging.VerifyAndStage(site.Layout, rel, Trust(key), production: false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());

            Assert.False(rep.Ok, $"{id}: staged (vectors for [{string.Join(",", rep.VectorsFor)}])");
            Assert.StartsWith(Code, rep.Issues[0]);
            Assert.Contains($"[{condition}]", rep.Issues[0]);
            Assert.Empty(rep.VectorsFor);
            // nothing staged, no evidence, no vectors; the journal refuses to activate it
            Assert.Null(new GenerationCatalog(site.Layout).Model(rid));
            var mdir = Path.Combine(site.Layout.ModelsDir, rid);
            Assert.False(File.Exists(Path.Combine(mdir, ModelStaging.EvidenceFile)));
            Assert.False(File.Exists(Path.Combine(mdir, "MODEL_VERIFIED.json")));
            Assert.False(Directory.Exists(Path.Combine(mdir, "vectors")));
            var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
            Assert.True(p.LoadHead());
            using var eng = new ActivationEngine(new ActivationEngineOptions
            {
                Site = site.Layout, WriterId = "activator-1", Database = site.Db, Exclusions = site.NewReader(),
                Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40), Production = false,
            });
            eng.AcquireLock();
            Assert.Equal("NOT_STAGED", Assert.Throws<ActivationRefused>(() => eng.Transition("MODELS", rid)).Code);
        }
        finally { TestDirs.Delete(dir); }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void AValidReleaseStillStagesIncludingOnASiteWithALocalWithdrawal(bool withdraw)
    {
        var (site, g, withdrawn) = Site(withdraw ? "s4okw" : "s4ok", withdrawOne: withdraw);
        using var _ = site;
        var key = new DevRegisterKey();
        // the pack is built centrally over the generation AS SHIPPED (withdrawn copies included)
        var shipped = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g, includeLocallyExcluded: true);
        if (withdraw)
        {
            Assert.Contains(withdrawn!, shipped.Documents.Keys);
            Assert.DoesNotContain(withdrawn!, GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g).Documents.Keys);   // fail-closed default load
        }
        var dir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            // two packs for one model with identical embedding params are compatible
            var rel = ModelReleaseBuilder.Write(dir, "M-s4-ok", [shipped], key.Sign, beforeSigning: d => AddSecondPack(d, shipped, 256));
            var rep = ModelStaging.VerifyAndStage(site.Layout, rel, Trust(key), production: false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.True(rep.Ok, string.Join("; ", rep.Issues));
            Assert.Equal([g], rep.VectorsFor);
            Assert.True(new GenerationCatalog(site.Layout).Model("M-s4-ok")!.Verified);
        }
        finally { TestDirs.Delete(dir); }
    }

    [Fact]
    public void APackForAGenerationNotInstalledHereIsStillStagedButNotUsed()
    {
        // A model release legitimately carries packs for generations this site has not installed. Such a pack is keyed by
        // the release's model, self-consistent and compatible, so it does NOT refuse the release; it is recorded as not
        // used. (Undetectable from the site: a pack keyed by another model whose digest was recomputed under the release
        // model's label looks exactly like this - it is never served, because no generation's key set matches it.)
        var (site, g, _) = Site("s4other", withdrawOne: false);
        using var _ = site;
        var key = new DevRegisterKey();
        var shipped = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g, includeLocallyExcluded: true);
        var dir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel");
        try
        {
            // a pack over a different passage set: the generation with max_tokens 256 but keyed over passages with a
            // different prefix basis is not possible without another generation, so use a strict subset of the passages
            var rel = ModelReleaseBuilder.Write(dir, "M-s4-other", [shipped], key.Sign, beforeSigning: d =>
            {
                var vdir = Path.Combine(d, "accelerators", "vectors", "g0");
                var p = new VectorPackParams(Msha, 8, 256, "passage: ", "query: ");
                var emb = new HashEmbedder(Msha);
                var inputs = VectorPackVerifier.Inputs(shipped, p).Skip(1).ToList();          // "another generation": one passage fewer
                var entries = new Dictionary<UInt128, float[]>();
                foreach (var (_, input) in inputs) entries.TryAdd(VectorPackVerifier.Key(Msha, 256, input), emb.EmbedOne(input, 256));
                var path = Path.Combine(vdir, Msha + ".mimvec");
                VectorPackFile.Write(path, 8, entries.Select(e => (e.Key, e.Value)));
                var file = VectorPackFile.Open(path, out var _why)!;
                EditManifest(d, m =>
                {
                    var vp = m["components"]!.AsArray().First(c => (string?)c!["kind"] == "VECTOR_PACK")!;
                    vp["result_digest"] = file.ResultDigest();
                    vp["source_digest"] = VectorPackVerifier.SourceDigest(Msha, 256, entries.Keys);
                });
                Rehash(d);
            });
            var rep = ModelStaging.VerifyAndStage(site.Layout, rel, Trust(key), production: false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.True(rep.Ok, string.Join("; ", rep.Issues));
            Assert.Empty(rep.VectorsFor);
            Assert.Null((string?)rep.Evidence["vector_packs"]![0]!["generation"]);
        }
        finally { TestDirs.Delete(dir); }
    }

    [Fact]
    public void ThePackHeaderDimensionIsReadWithoutLoadingThePack()
    {
        var dir = S3b.NewDir("hdr");
        try
        {
            var path = Path.Combine(dir, "x.mimvec");
            VectorPackFile.Write(path, 12, [((UInt128)1, new float[12])]);
            Assert.Equal(12, VectorPackFile.HeaderDim(path));
            File.WriteAllBytes(path, "NOTAPACK0000000000000"u8.ToArray());
            Assert.Null(VectorPackFile.HeaderDim(path));
            var b = new byte[20]; VectorPackFile.Magic.CopyTo(b, 0); BinaryPrimitives.WriteInt32LittleEndian(b.AsSpan(8), 7);
            File.WriteAllBytes(path, b);
            Assert.Equal(7, VectorPackFile.HeaderDim(path));
        }
        finally { S3b.Delete(dir); }
    }
}
