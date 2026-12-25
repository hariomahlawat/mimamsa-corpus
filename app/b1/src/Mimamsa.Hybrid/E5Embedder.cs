// multilingual-e5-small (XLM-R tokenizer, 384-d, mean pooling, L2-normalised) through ONNX Runtime.
// E5 convention: queries are prefixed "query: ", passages "passage: ". CPU by default; CUDA EP only when asked and
// available (falls back to CPU, and Description says which one is in use).
using System.Security.Cryptography;
using Microsoft.ML.OnnxRuntime;
using Microsoft.ML.OnnxRuntime.Tensors;
using Microsoft.ML.Tokenizers;

namespace Mimamsa.Hybrid;

public sealed class E5Embedder : IDisposable, Mimamsa.Core.ComponentVerification.IPassageEmbedder
{
    /// Output width read from the model (384 for multilingual-e5-small, 768 for -base). C15: no longer fixed.
    public int Dim { get; }
    /// E5 family convention; configurable for models of the same tokenizer family with other prefixes.
    public string QueryPrefix { get; init; } = "query: ";
    public string PassagePrefix { get; init; } = "passage: ";
    readonly InferenceSession _session;
    readonly SentencePieceTokenizer _tok;
    readonly bool _tokenTypes;
    public string Device { get; }
    public string ModelSha256 { get; }
    /// C16-RR-04: sha256 of the SentencePiece model bytes this embedder tokenizes with (the very bytes it loaded, also
    /// when Mimamsa:Hybrid:SentencePieceModel names an independent path). A served model release must record the same.
    public string TokenizerSha256 { get; }
    /// C16-RR-04: sha256 of the ONNX external-data files next to the ONNX file (named &lt;onnx file name&gt;*, e.g.
    /// model.onnx_data), by file name; empty when the graph is self-contained.
    public IReadOnlyDictionary<string, string> OnnxExternalDataSha256 { get; }
    /// C16-RR-04: the token limit of a user query (EmbedQuery).
    public const int QueryTokens = 128;
    public int? QueryMaxTokens => QueryTokens;
    /// Pad every batch to maxTokens (constant tensor shape). Set for DirectML, which recompiles on every new shape.
    public bool FixedLength { get; set; }

    // XLM-R (fairseq) vocabulary = SentencePiece ids shifted by one, with <s>=0, <pad>=1, </s>=2, <unk>=3.
    internal const long Bos = 0, Pad = 1, Eos = 2, Unk = 3;

    /// C16 S3-E: "mean" (E5 family, default) or "cls" (first-token pooling: bge-m3). Same XLM-R vocabulary either way.
    /// V3 H1 (S1): may also be given as the constructor's `pooling` argument, which is checked (mean or cls); an object
    /// initializer (C16 S3-E callers) still sets it afterwards, unchanged.
    public string Pooling { get; init; } = "mean";

    public E5Embedder(string modelDir, int threads = 0, bool tryCuda = false, string? expectedModelSha256 = null, bool tryDirectMl = false,
                      string onnxFile = "onnx/model.onnx", string? sentencePieceModel = null, string pooling = "mean")
    {
        if (pooling is not ("mean" or "cls")) throw new ArgumentException("pooling must be mean or cls", nameof(pooling));
        Pooling = pooling;
        var onnx = Path.Combine(modelDir, onnxFile);
        var onnxBytes = File.ReadAllBytes(onnx);
        ModelSha256 = Convert.ToHexStringLower(SHA256.HashData(onnxBytes));
        if (expectedModelSha256 is not null && !string.Equals(ModelSha256, expectedModelSha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Hybrid model file does not match the pinned SHA-256 (app/b1/hybrid/MODEL_MANIFEST.json).");
        // C16 S3-E: the SentencePiece model sits in onnx/ (intfloat repos) or at the repository root (Xenova conversions)
        var spmPath = Path.Combine(modelDir, "onnx", "sentencepiece.bpe.model");
        if (!File.Exists(spmPath)) spmPath = Path.Combine(modelDir, "sentencepiece.bpe.model");
        // snowflake-arctic-embed-m-v2.0 ships only tokenizer.json; its vocabulary is XLM-R's (ids verified identical on
        // 3,000 real passages, app/b1/evidence/c16_s3e), so the pinned XLM-R SentencePiece model may be named explicitly.
        if (sentencePieceModel is not null) spmPath = sentencePieceModel;
        // C16-RR-04: hash exactly the bytes the tokenizer is built from (no second read of the path)
        var spmBytes = File.ReadAllBytes(spmPath);
        TokenizerSha256 = Convert.ToHexStringLower(SHA256.HashData(spmBytes));
        using (var spm = new MemoryStream(spmBytes, writable: false))
            _tok = SentencePieceTokenizer.Create(spm, false, false, null);
        var onnxDir = Path.GetDirectoryName(Path.GetFullPath(onnx))!;
        var onnxName = Path.GetFileName(onnx);
        var ext = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var f in Directory.GetFiles(onnxDir))
        {
            var n = Path.GetFileName(f);
            if (n.StartsWith(onnxName, StringComparison.Ordinal) && n != onnxName)
                using (var s = File.OpenRead(f)) ext[n] = Convert.ToHexStringLower(SHA256.HashData(s));
        }
        OnnxExternalDataSha256 = ext;
        var so = new SessionOptions { GraphOptimizationLevel = GraphOptimizationLevel.ORT_ENABLE_ALL };
        if (threads > 0) so.IntraOpNumThreads = threads;
        Device = "CPU";
        if (tryCuda)
        {
            try { so.AppendExecutionProvider_CUDA(0); Device = "CUDA"; }
            catch (Exception) { Device = "CPU (CUDA requested but unavailable)"; }
        }
        else if (tryDirectMl)
        {
            // DirectML (DX12 GPU, no CUDA toolkit). Needs the Microsoft.ML.OnnxRuntime.DirectML native package, used
            // by app/b1/bench only; the service's CPU package has no DML provider and falls back to CPU.
            try { so.EnableMemoryPattern = false; so.ExecutionMode = ExecutionMode.ORT_SEQUENTIAL; so.AppendExecutionProvider_DML(0); Device = "DirectML GPU"; FixedLength = true; }
            catch (Exception) { Device = "CPU (DirectML requested but unavailable)"; }
        }
        // C16-RR-04: a self-contained graph is loaded from the very bytes that were hashed (no swap between hash and load);
        // a graph with external data is loaded by path so ONNX Runtime can resolve it (those files were hashed above)
        _session = ext.Count == 0 ? new InferenceSession(onnxBytes, so) : new InferenceSession(onnx, so);
        _tokenTypes = _session.InputMetadata.ContainsKey("token_type_ids");
        Dim = _session.OutputMetadata.First().Value.Dimensions.Last();
    }

    /// Token ids in the model's vocabulary: [&lt;s&gt;] + pieces + [&lt;/s&gt;], truncated to maxTokens.
    internal long[] Encode(string text, int maxTokens)
    {
        // Input convention (also applied by app/b1/hybrid/tokenizer_vectors.py): whitespace runs collapse to one space
        // and ends are trimmed. ML.Tokenizers and HF `tokenizers` differ on raw tab/newline/trailing-space runs.
        text = System.Text.RegularExpressions.Regex.Replace(text, @"\s+", " ").Trim();
        var ids = _tok.EncodeToIds(text, false, false, true, true);
        int n = Math.Min(ids.Count, maxTokens - 2);
        var r = new long[n + 2];
        r[0] = Bos;
        for (int i = 0; i < n; i++) r[i + 1] = ids[i] == 0 ? Unk : ids[i] + 1;
        r[n + 1] = Eos;
        return r;
    }

    public float[] EmbedQuery(string q) => Embed(new[] { QueryPrefix + q }, QueryTokens)[0];

    /// C16 S3-B (B04 VECTOR_SPOT_REEMBED, B10 self-test): exactly ONE input (prefix included) per call; the verifier never
    /// embeds the corpus.
    public int TokenCount(string text, int maxTokens) => Encode(text, maxTokens).Length;
    public float[] EmbedOne(string input, int maxTokens) => Embed(new[] { input }, maxTokens)[0];

    float[][]? Core.ComponentVerification.IPassageEmbedder.EmbedTogether(IReadOnlyList<string> inputs, int maxTokens) => Embed(inputs, maxTokens);

    public float[][] Embed(IReadOnlyList<string> texts, int maxTokens)
    {
        var enc = texts.Select(t => Encode(t, maxTokens)).ToArray();
        int b = enc.Length, len = FixedLength ? maxTokens : enc.Max(e => e.Length);
        var ids = new DenseTensor<long>(new[] { b, len });
        var mask = new DenseTensor<long>(new[] { b, len });
        var types = new DenseTensor<long>(new[] { b, len });
        for (int i = 0; i < b; i++)
            for (int j = 0; j < len; j++)
            {
                bool on = j < enc[i].Length;
                ids[i, j] = on ? enc[i][j] : Pad;
                mask[i, j] = on ? 1 : 0;
            }
        var inputs = new List<NamedOnnxValue> { NamedOnnxValue.CreateFromTensor("input_ids", ids), NamedOnnxValue.CreateFromTensor("attention_mask", mask) };
        if (_tokenTypes) inputs.Add(NamedOnnxValue.CreateFromTensor("token_type_ids", types));
        using var outs = _session.Run(inputs);
        var h = outs.First().AsTensor<float>();   // [b, len, 384] last_hidden_state
        var res = new float[b][];
        for (int i = 0; i < b; i++)
        {
            var v = new float[Dim];
            int n = Pooling == "cls" ? 1 : enc[i].Length;   // C16 S3-E: CLS pooling = the first token only
            for (int j = 0; j < n; j++)
                for (int k = 0; k < Dim; k++) v[k] += h[i, j, k];
            double norm = 0;
            for (int k = 0; k < Dim; k++) { v[k] /= n; norm += v[k] * v[k]; }
            norm = Math.Sqrt(norm);
            for (int k = 0; k < Dim; k++) v[k] = (float)(v[k] / norm);
            res[i] = v;
        }
        return res;
    }

    public void Dispose() => _session.Dispose();
}
