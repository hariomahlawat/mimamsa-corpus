// R1 M1: local generative model through ONNX Runtime GenAI (in-process, CPU, offline). Default model: Qwen3-1.7B
// int4 (Apache-2.0; onnx-community/Qwen3-1.7B-ONNX, onnxruntime/cpu_and_mobile/cpu-int4-kld-block-128).
// Deterministic: greedy decoding (do_sample=false) whatever genai_config.json says. Qwen3 "thinking" is disabled by
// appending an empty think block to the assistant turn. Not thread-safe: the caller serialises (ResearchAgentHost).
using System.Text;
using Microsoft.ML.OnnxRuntimeGenAI;
using Mimamsa.Core.Research.Agent;

namespace Mimamsa.Hybrid;

public sealed class OnnxGenAiModel : ILocalModel, IDisposable
{
    readonly Model _model;
    readonly Tokenizer _tok;
    public string ModelId { get; }
    public int MaxPromptTokens { get; init; } = 3072;

    public const string ChecksumFile = "MODEL_SHA256SUMS";

    /// R1 packaging (application channel): when requireChecksums is true the folder must carry MODEL_SHA256SUMS
    /// ("<sha256> *<file>" lines, sha256sum format) covering every file in it, and every hash must match before load.
    public OnnxGenAiModel(string modelDir, bool requireChecksums = false)
    {
        if (!File.Exists(Path.Combine(modelDir, "genai_config.json"))) throw new FileNotFoundException("genai_config.json not found in the model directory");
        if (requireChecksums) VerifyChecksums(modelDir);
        _model = new Model(modelDir);
        _tok = new Tokenizer(_model);
        ModelId = "onnx-genai:" + new DirectoryInfo(modelDir).Name;
    }

    public static void VerifyChecksums(string dir)
    {
        var sums = Path.Combine(dir, ChecksumFile);
        if (!File.Exists(sums)) throw new InvalidDataException("MODEL_CHECKSUMS_MISSING");
        var want = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var line in File.ReadAllLines(sums).Where(l => l.Trim().Length > 0))
        {
            var m = System.Text.RegularExpressions.Regex.Match(line.Trim(), @"^([0-9a-f]{64}) [ *]([^\\/:]+)$");
            if (!m.Success) throw new InvalidDataException("MODEL_CHECKSUMS_MALFORMED");
            want[m.Groups[2].Value] = m.Groups[1].Value;
        }
        if (Directory.GetDirectories(dir).Length > 0) throw new InvalidDataException("MODEL_CHECKSUMS_INCOMPLETE: subdirectories are not allowed");
        var files = Directory.GetFiles(dir).Select(Path.GetFileName).Where(f => !string.Equals(f, ChecksumFile, StringComparison.OrdinalIgnoreCase)).ToList();
        if (files.Count != want.Count || files.Any(f => !want.ContainsKey(f!))) throw new InvalidDataException("MODEL_CHECKSUMS_INCOMPLETE");
        foreach (var f in files)
        {
            using var fs = File.OpenRead(Path.Combine(dir, f!));
            var got = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(fs)).ToLowerInvariant();
            if (got != want[f!]) throw new InvalidDataException("MODEL_CHECKSUM_MISMATCH: " + f);
        }
    }

    /// Defence in depth (review M1): control tokens are stripped from the user turn whatever the caller passed.
    public static string ChatPrompt(string system, string user) =>
        "<|im_start|>system\n" + system + "<|im_end|>\n<|im_start|>user\n" + System.Text.RegularExpressions.Regex.Replace(user, @"<\|[^|<>]{0,40}\|>|</?think>", " ") + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n";

    public string Generate(string system, string user, int maxNewTokens, CancellationToken ct = default)
        => Run(ChatPrompt(system, user), maxNewTokens, ct);

    public string GenerateWithPrefix(string system, string user, string replyPrefix, int maxNewTokens, CancellationToken ct = default)
        => replyPrefix + Run(ChatPrompt(system, user) + replyPrefix, maxNewTokens, ct);

    string Run(string prompt, int maxNewTokens, CancellationToken ct)
    {
        using var seq = _tok.Encode(prompt);
        int promptLen = seq[0].Length;
        if (promptLen > MaxPromptTokens) throw new ArgumentException($"prompt too long ({promptLen} tokens > {MaxPromptTokens})");
        using var gp = new GeneratorParams(_model);
        gp.SetSearchOption("do_sample", false);
        gp.SetSearchOption("max_length", promptLen + maxNewTokens);
        using var gen = new Generator(_model, gp);
        gen.AppendTokenSequences(seq);
        using var stream = _tok.CreateStream();
        var sb = new StringBuilder(); int produced = 0;
        while (!gen.IsDone())
        {
            ct.ThrowIfCancellationRequested();
            gen.GenerateNextToken(); produced++;
            var s = gen.GetSequence(0);
            sb.Append(stream.Decode(s[^1]));
        }
        LastUsage = (promptLen, produced, produced >= maxNewTokens);
        return sb.ToString().Replace("<|im_end|>", "").Trim();
    }

    /// Token counts of the last call (research use): prompt, generated, and whether generation stopped at the limit.
    public (int Prompt, int Output, bool HitLimit) LastUsage { get; private set; }

    public void Dispose() { _tok.Dispose(); _model.Dispose(); }
}
