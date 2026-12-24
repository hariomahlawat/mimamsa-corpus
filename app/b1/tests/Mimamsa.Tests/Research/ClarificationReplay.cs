using System.Text.Json; using System.Text.Json.Nodes; using Mimamsa.Core.Search; using Xunit;
namespace Mimamsa.Tests.Research;
/// Development measurement: recomputes the placements of a finished run with another clarification table. Runs only when CLAR_REPLAY=SRC|CANDLOG|TABLE|OUT.
public class ClarificationReplay
{
    static readonly JsonSerializerOptions J = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    [Fact]
    public void Replay()
    {
        if (Environment.GetEnvironmentVariable("CLAR_REPLAY") is not { Length: > 0 } a) return;
        var p = a.Split('|'); var c = Clarification.Load(p[2]); Directory.CreateDirectory(p[3]);
        static List<string> L(JsonNode? n) => n is JsonArray x ? x.Select(v => v!.GetValue<string>()).ToList() : [];
        var log = File.ReadLines(p[1]).Select(l => JsonNode.Parse(l)!).ToDictionary(r => r["question"]!.GetValue<string>());
        foreach (var f in Directory.GetFiles(p[0], "*.json"))
        {
            var r = JsonNode.Parse(File.ReadAllText(f))!; var g = log[r["question"]!.GetValue<string>()];
            var shown = g["shown"]!.AsArray().SelectMany(e => L(e!["units"])).ToHashSet(StringComparer.OrdinalIgnoreCase);
            var further = (g["further"] as JsonArray ?? []).Select(e => (e!["Ref"]!.GetValue<string>(), (IReadOnlyList<string>)L(e["units"]))).ToList();
            var o = c.For(shown, further);
            r["clarification"] = o is null ? null : new JsonObject { ["id"] = o.Id, ["question"] = o.Question,
                ["choices"] = new JsonArray(o.Choices.Select(x => (JsonNode)new JsonObject { ["value"] = x.Value, ["label"] = x.Label }).ToArray()),
                ["placements"] = new JsonObject(o.Placements.Select(x => KeyValuePair.Create(x.Key, (JsonNode?)new JsonObject {
                    ["promote"] = new JsonArray(x.Value.Promote.Select(v => (JsonNode)v).ToArray()), ["withhold"] = new JsonArray(x.Value.Withhold.Select(v => (JsonNode)v).ToArray()) }))) };
            File.WriteAllText(Path.Combine(p[3], Path.GetFileName(f)), r.ToJsonString(J));
        }
    }
}
