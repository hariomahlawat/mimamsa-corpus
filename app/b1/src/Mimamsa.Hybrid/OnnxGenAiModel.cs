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

    public OnnxGenAiModel(string modelDir)
    {
        if (!File.Exists(Path.Combine(modelDir, "genai_config.json"))) throw new FileNotFoundException("genai_config.json not found in the model directory");
        _model = new Model(modelDir);
        _tok = new Tokenizer(_model);
        ModelId = "onnx-genai:" + new DirectoryInfo(modelDir).Name;
    }

    public static string ChatPrompt(string system, string user) =>
        "<|im_start|>system\n" + system + "<|im_end|>\n<|im_start|>user\n" + user + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n";

    public string Generate(string system, string user, int maxNewTokens, CancellationToken ct = default)
    {
        using var seq = _tok.Encode(ChatPrompt(system, user));
        int promptLen = seq[0].Length;
        if (promptLen > MaxPromptTokens) throw new ArgumentException($"prompt too long ({promptLen} tokens > {MaxPromptTokens})");
        using var gp = new GeneratorParams(_model);
        gp.SetSearchOption("do_sample", false);
        gp.SetSearchOption("max_length", promptLen + maxNewTokens);
        using var gen = new Generator(_model, gp);
        gen.AppendTokenSequences(seq);
        using var stream = _tok.CreateStream();
        var sb = new StringBuilder();
        while (!gen.IsDone())
        {
            ct.ThrowIfCancellationRequested();
            gen.GenerateNextToken();
            var s = gen.GetSequence(0);
            sb.Append(stream.Decode(s[^1]));
        }
        return sb.ToString().Replace("<|im_end|>", "").Trim();
    }

    public void Dispose() { _tok.Dispose(); _model.Dispose(); }
}
