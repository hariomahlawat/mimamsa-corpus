using System.Text.Json;

namespace Mimamsa.Core.Search;

/// PREREG_PCB (development only; owner PD-PC-01): one optional question offered beside a complete reply. A clarification is
/// data: a question, its choices and the class of each provision. It places ADDED provisions only and never the passages of
/// the reply itself; without a choice nothing changes.
public sealed class Clarification
{
    public sealed record Choice(string Value, string Label);
    /// Promote: at most one further item for the main list. Withhold: further items set aside, always openable by the reader.
    public sealed record Placement(IReadOnlyList<string> Promote, IReadOnlyList<string> Withhold);
    public sealed record Offer(string Id, string Question, IReadOnlyList<Choice> Choices, IReadOnlyDictionary<string, Placement> Placements);

    public required string Id { get; init; }
    public required string Question { get; init; }
    public required IReadOnlyList<Choice> Choices { get; init; }
    /// the classes that follow one another; a class outside it is a separate track and is never set aside
    public required IReadOnlyList<string> Order { get; init; }
    /// classes never set aside (remedies)
    public required IReadOnlySet<string> AlwaysKept { get; init; }
    public required IReadOnlyDictionary<string, string> Units { get; init; }
    /// exception, proviso and limitation links, both ways: a linked provision is never set aside while its partner is shown
    public required IReadOnlyDictionary<string, IReadOnlySet<string>> Links { get; init; }

    /// provisions limited to a class of person (or not known to be general): listed as before, never brought forward
    public IReadOnlySet<string> NoPromote { get; init; } = new HashSet<string>();

    public static Clarification Load(string path)
    {
        using var j = JsonDocument.Parse(File.ReadAllText(path)); var r = j.RootElement;
        if (r.GetProperty("kind").GetString() != "clarification") throw new InvalidOperationException("not a clarification table: " + path);
        static List<string> List(JsonElement e) => e.EnumerateArray().Select(x => x.GetString()!).ToList();
        return new Clarification
        {
            Id = r.GetProperty("id").GetString()!, Question = r.GetProperty("question").GetString()!,
            Choices = r.GetProperty("choices").EnumerateArray().Select(c => new Choice(c[0].GetString()!, c[1].GetString()!)).ToList(),
            Order = List(r.GetProperty("order")), AlwaysKept = List(r.GetProperty("always_kept")).ToHashSet(StringComparer.Ordinal),
            Units = r.GetProperty("units").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetString()!, StringComparer.OrdinalIgnoreCase),
            NoPromote = r.TryGetProperty("no_promote", out var np) ? List(np).ToHashSet(StringComparer.OrdinalIgnoreCase) : new HashSet<string>(),
            Links = r.GetProperty("links").EnumerateObject().ToDictionary(p => p.Name, p => (IReadOnlySet<string>)List(p.Value).ToHashSet(StringComparer.OrdinalIgnoreCase), StringComparer.OrdinalIgnoreCase),
        };
    }

    public Placement Place(string choice, IReadOnlyCollection<string> shownUnits, IReadOnlyList<(string Ref, IReadOnlyList<string> Units)> further)
    {
        var promote = new List<string>(); var withhold = new List<string>();
        if (Choices.All(c => c.Value != choice)) return new(promote, withhold);
        int at = IndexOf(choice);
        foreach (var (reference, units) in further)
        {
            var classes = units.Select(u => Units.GetValueOrDefault(u)).ToList();
            if (classes.Contains(choice)) { if (promote.Count == 0 && !units.Any(NoPromote.Contains)) promote.Add(reference); continue; }
            // set aside only when every unit of the passage is known, is two or more steps later, and none is a remedy or linked
            if (at >= 0 && units.Count > 0 && classes.All(c => c is not null && !AlwaysKept.Contains(c) && IndexOf(c) >= at + 2)
                && !units.Any(u => Links.GetValueOrDefault(u) is { } l && shownUnits.Any(l.Contains)))
                withhold.Add(reference);
        }
        return new(promote, withhold);
    }

    /// Null when no choice would change what is shown: the question is then not asked.
    public Offer? For(IReadOnlyCollection<string> shownUnits, IReadOnlyList<(string Ref, IReadOnlyList<string> Units)> further)
    {
        var p = Choices.Select(c => (c.Value, Placement: Place(c.Value, shownUnits, further))).Where(x => x.Placement.Promote.Count + x.Placement.Withhold.Count > 0)
                       .ToDictionary(x => x.Value, x => x.Placement, StringComparer.Ordinal);
        return p.Count == 0 ? null : new Offer(Id, Question, Choices, p);
    }

    int IndexOf(string c) { for (int i = 0; i < Order.Count; i++) if (Order[i] == c) return i; return -1; }
}
