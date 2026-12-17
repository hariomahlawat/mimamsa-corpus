using Mimamsa.Tests.Activation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

/// R1.1: the assistant's search by meaning across start-up, generation swaps and sites (settings, guards, wiring).
public class MeaningLifecycleTests
{
    static Func<string, string?> Conf(params (string K, string V)[] kv) => k => kv.FirstOrDefault(x => MeaningSettings.Prefix + x.K == k).V;
    static readonly (string, string)[] Model = [("ModelDir", "m"), ("ModelSha256", "aa")];

    [Fact] public void OffUnlessTheImprovedAssistantHasAModel()
    {
        Assert.Null(MeaningSettings.From(Conf(Model), improvedAssistant: false));
        Assert.Null(MeaningSettings.From(Conf(("ModelSha256", "aa")), true));
    }

    [Fact] public void ASiteUsesAPinnedVectorFileWithAPinnedTokenizer()
    {
        var s = MeaningSettings.From(Conf([.. Model, ("VectorsFile", "v.mvs"), ("VectorsSha256", "bb"), ("TokenizerSha256", "cc")]), true)!;
        Assert.Equal(("v.mvs", "bb", null), (s.VectorsFile, s.VectorsSha256, s.CacheDir));
        Assert.Throws<InvalidOperationException>(() => MeaningSettings.From(Conf([.. Model, ("VectorsFile", "v.mvs"), ("VectorsSha256", "bb")]), true));   // tokenizer not pinned
        Assert.Throws<InvalidOperationException>(() => MeaningSettings.From(Conf([.. Model, ("VectorsFile", "v.mvs"), ("TokenizerSha256", "cc")]), true));  // file not pinned
    }

    [Fact] public void ExactlyOneModeIsConfigured()
    {
        Assert.NotNull(MeaningSettings.From(Conf([.. Model, ("CacheDir", "c")]), true));
        Assert.Throws<InvalidOperationException>(() => MeaningSettings.From(Conf(Model), true));
        Assert.Throws<InvalidOperationException>(() => MeaningSettings.From(Conf([.. Model, ("CacheDir", "c"), ("VectorsFile", "v"), ("VectorsSha256", "bb"), ("TokenizerSha256", "cc")]), true));
        Assert.Throws<InvalidOperationException>(() => MeaningSettings.From(Conf([.. Model.Where(x => x.Item1 != "ModelSha256"), ("CacheDir", "c")]), true));
    }

    [Fact] public void WithActivationProvisionTextIsNeverEmbeddedOnSite()
    {
        var dev = MeaningSettings.From(Conf([.. Model, ("CacheDir", "c")]), true);
        var site = MeaningSettings.From(Conf([.. Model, ("VectorsFile", "v.mvs"), ("VectorsSha256", "bb"), ("TokenizerSha256", "cc")]), true);
        Assert.StartsWith("SITE_EMBEDDING_REFUSED", Assert.Throws<InvalidOperationException>(() => MeaningSettings.RefuseSiteEmbedding(true, dev)).Message);
        MeaningSettings.RefuseSiteEmbedding(true, site);
        MeaningSettings.RefuseSiteEmbedding(false, dev);
        MeaningSettings.RefuseSiteEmbedding(true, null);
    }

    [Fact] public void StartUpAndEverySwappedInGenerationMakeTheSameChoice()
    {
        var program = File.ReadAllText(TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Program.cs"));
        Assert.Contains("IProvisionMeaning? agentMeaning = MeaningFor(provisionIndex ?? agentProvisionIndex, generation.GenerationId);", program);
        Assert.Contains("AgentMeaning = MeaningFor(pix ?? agentPix, genId),", program);
        Assert.Contains("MeaningSettings.RefuseSiteEmbedding(activationConf, meaningConf);", program);
        Assert.True(program.IndexOf("MeaningSettings.RefuseSiteEmbedding(", StringComparison.Ordinal) < program.IndexOf("meaningConf.Embedder(", StringComparison.Ordinal));
        Assert.Contains("ApplicationStopping.Register(meaningEmbedder.Dispose)", program);
    }

    [Fact] public void AVectorFileIsReadFromTheBytesThatWereHashed()
    {
        var st = new Mimamsa.Hybrid.VectorStore(2); var k = Mimamsa.Hybrid.VectorStore.Key("m", 256, "t"); st.Put(k, [1f, 0f]);
        var path = Path.Combine(Path.GetTempPath(), "mim-meaning-" + Guid.NewGuid().ToString("N") + ".mvs");
        try
        {
            st.Save(path, [k]);
            var bytes = File.ReadAllBytes(path);
            Assert.True(Mimamsa.Hybrid.VectorStore.FromBytes(bytes, 2).TryGet(k, out var v) && v[0] == 1f);
            bytes[20] ^= 1;
            Assert.NotNull(Mimamsa.Hybrid.VectorStore.FromBytes(bytes, 2).LoadIssue);
        }
        finally { File.Delete(path); }
    }
}
