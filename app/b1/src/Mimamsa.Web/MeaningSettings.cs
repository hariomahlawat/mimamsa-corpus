// R1.1: settings of the assistant's search by meaning (Mimamsa:Research:Agent:Meaning:*), checked once at start-up.
// Two modes, exactly one of which is configured:
//   VectorsFile + VectorsSha256: a site. Vectors were prepared on a build machine (--build-meaning) and are pinned by SHA-256;
//                                provision text is never embedded here. Required with activation.
//   CacheDir:                    development. Missing vectors are embedded at start-up, which waits for them. Refused with activation.
// The model (ModelSha256) and, on a site, its tokenizer (TokenizerSha256) are pinned. Only the user's question is embedded at
// request time, as for the passage semantic layer.
namespace Mimamsa.Web;

public sealed record MeaningSettings(string ModelDir, string ModelSha256, string OnnxFile, string? TokenizerSha256, string? CacheDir, string? VectorsFile, string? VectorsSha256)
{
    public const string Prefix = "Mimamsa:Research:Agent:Meaning:";
    /// Every setting that names a model folder: search by meaning, reranking, and the assistant's language model.
    public static readonly string[] ModelSettings = [Prefix + "ModelDir", "Mimamsa:Hybrid:ModelDir", "Mimamsa:Hybrid:Reranker:ModelDir", "Mimamsa:Search:ProvisionHybrid:ModelDir", ResearchAgentHost.ModelPathKey];

    /// Null when the assistant does not search by meaning (improved assistant off, or no model configured).
    public static MeaningSettings? From(Func<string, string?> conf, bool improvedAssistant, bool activationEnabled = false)
    {
        if (!improvedAssistant || string.IsNullOrEmpty(conf(Prefix + "ModelDir"))) return null;
        string? Opt(string k) => conf(Prefix + k) is { Length: > 0 } v ? v : null;
        var s = new MeaningSettings(conf(Prefix + "ModelDir")!,
            Opt("ModelSha256") ?? throw new InvalidOperationException(Prefix + "ModelSha256 is required when the assistant searches by meaning"),
            Opt("OnnxFile") ?? "onnx/model_int8.onnx", Opt("TokenizerSha256"), Opt("CacheDir"), Opt("VectorsFile"), Opt("VectorsSha256"));
        bool site = s.VectorsFile is not null || s.VectorsSha256 is not null;
        if (site && (s.VectorsFile is null || s.VectorsSha256 is null))
            throw new InvalidOperationException(Prefix + "VectorsFile and VectorsSha256 are set together");
        if (activationEnabled && !site && s.CacheDir is null)
        {   // 2.2: the model alone; the vectors come with each release (ReleaseProduct)
            if (s.TokenizerSha256 is null) throw new InvalidOperationException(Prefix + "TokenizerSha256 is required with a release's vectors");
            return s;
        }
        if (site == (s.CacheDir is not null))
            throw new InvalidOperationException($"set either {Prefix}VectorsFile with VectorsSha256 (a site) or {Prefix}CacheDir (development), not both or neither");
        if (site && s.TokenizerSha256 is null)
            throw new InvalidOperationException(Prefix + "TokenizerSha256 is required with a pinned vector file");
        return s;
    }

    /// Start-up guard (owner safeguard SG, C16 S3-B): with activation, provision text is never embedded on site.
    public static void RefuseSiteEmbedding(bool activationEnabled, MeaningSettings? s)
    {
        if (activationEnabled && s?.CacheDir is not null)
            throw new InvalidOperationException("SITE_EMBEDDING_REFUSED: " + Prefix + "CacheDir embeds provision text on site; with activation enabled use a vector file prepared with --build-meaning (" + Prefix + "VectorsFile and VectorsSha256)");
    }

    /// The pinned model, or null (meaning search off, with the reason logged) when the model cannot be loaded or its
    /// tokenizer does not match the pin. The assistant then searches by words, as with a missing vector file.
    public static Mimamsa.Hybrid.E5Embedder? TryEmbedder(MeaningSettings s, int threads, Action<string> log)
    {
        try { return s.Embedder(threads); }
        catch (Exception ex) when (ex is InvalidOperationException or IOException or UnauthorizedAccessException or ArgumentException
                                      or Microsoft.ML.OnnxRuntime.OnnxRuntimeException)
        {
            log($"provision meaning OFF: meaning model unavailable ({ex.GetType().Name}: {ex.Message}); the assistant searches by words");
            return null;
        }
    }

    /// The pinned model, with its tokenizer checked where pinned.
    public Mimamsa.Hybrid.E5Embedder Embedder(int threads)
    {
        var e = new Mimamsa.Hybrid.E5Embedder(ModelDir, threads, false, ModelSha256, onnxFile: OnnxFile, pooling: "cls") { QueryPrefix = "", PassagePrefix = "" };
        if (TokenizerSha256 is not null && !string.Equals(e.TokenizerSha256, TokenizerSha256, StringComparison.OrdinalIgnoreCase))
        {
            e.Dispose();
            throw new InvalidOperationException(Prefix + "TokenizerSha256 does not match the model's tokenizer");
        }
        return e;
    }
}
