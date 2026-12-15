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

    [Fact]
    public void Diagnostic_the_local_model_selection_output_parses()
    {
        var dir = Environment.GetEnvironmentVariable("MIMAMSA_TEST_LLM_DIR");
        if (string.IsNullOrEmpty(dir)) return;
        using var m = new OnnxGenAiModel(dir);
        var sb = new System.Text.StringBuilder("Question: Can a soldier be dismissed by a summary court martial for overstaying leave?\n\n");
        string[] texts = [
            "was his mistake that he had overstayed his leave. 25. During the Summary Court Martial, petitioner had not produced any evidence that he tried to contact his unit for extension of leave.",
            "The petitioner was tried by Summary Court Martial for the offence of absence without leave under Section 39(b) of the Army Act and sentenced to be dismissed from service.",
            "The pension regulations provide that disability pension is payable where the disability is attributable to or aggravated by military service.",
            "However, the punishment of dismissal for a short period of overstayal of leave was held to be disproportionate and the matter was remitted for reconsideration of sentence.",
            "The Tribunal was constituted under the Armed Forces Tribunal Act, 2007 to adjudicate disputes regarding service matters.",
            "Section 39 of the Army Act provides that any person subject to this Act who absents himself without leave, or overstays leave granted to him, shall on conviction by court-martial be liable to suffer imprisonment."];
        var file = Environment.GetEnvironmentVariable("MIMAMSA_TEST_SELECT_FILE");
        if (!string.IsNullOrEmpty(file)) texts = System.Text.Json.JsonSerializer.Deserialize<string[]>(File.ReadAllText(file))!.Select(x => x.Length > 360 ? x[..360] : x).ToArray();
        for (int i = 0; i < texts.Length; i++)
            sb.Append("<<<PASSAGE ").Append(i + 1).Append(">>>\n").Append(texts[i % texts.Length]).Append("\n<<<END ").Append(i + 1).Append(">>>\n");
        var sw = Stopwatch.StartNew();
        var raw = m.GenerateWithPrefix(ResearchAgent.SelectSystem, sb.ToString(), "{\"R\":[", 120);
        log.WriteLine($"select {sw.ElapsedMilliseconds} ms");
        log.WriteLine("RAW<<" + raw + ">>");
        Assert.NotNull(ResearchAgent.ParseSelection(raw, texts.Length));
    }
}
