// R1 M1: real local-model smoke test. Runs only when MIMAMSA_TEST_LLM_DIR points at an ONNX GenAI model folder
// (development host); otherwise it returns immediately (the CI suite has no model weights).
using System.Diagnostics;
using Mimamsa.Core.Research.Agent;
using Mimamsa.Hybrid;
using Xunit;
using Xunit.Abstractions;

namespace Mimamsa.Tests.Research;

public class LocalModelSmokeTests(ITestOutputHelper log)
{
    [Fact]
    public void The_local_model_plans_queries_as_strict_json_deterministically()
    {
        var dir = Environment.GetEnvironmentVariable("MIMAMSA_TEST_LLM_DIR");
        if (string.IsNullOrEmpty(dir)) return;
        var sw = Stopwatch.StartNew();
        using var m = new OnnxGenAiModel(dir);
        log.WriteLine($"load {sw.ElapsedMilliseconds} ms"); sw.Restart();
        var sys = ResearchAgent.PlanSystem;
        const string q = "Question: Can a soldier be dismissed by summary court martial for overstaying leave, and what does the Army Act say?";
        var a = m.Generate(sys, q, 120);
        log.WriteLine($"gen1 {sw.ElapsedMilliseconds} ms: {a}"); sw.Restart();
        var b = m.Generate(sys, q, 120);
        log.WriteLine($"gen2 {sw.ElapsedMilliseconds} ms");
        Assert.Equal(a, b);                                                     // greedy: deterministic
        var j = ResearchAgent.ParseJson(a);
        Assert.NotNull(j);
        Assert.True(j!["queries"] is System.Text.Json.Nodes.JsonArray arr && arr.Count >= 1);
        Assert.DoesNotContain("<think>", a);
    }
}
