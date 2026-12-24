using System.Text.Json;

namespace Mimamsa.Core.Search;

/// PREREG_RL lane 2 (development only): provisions granting a petition, application or appeal against the outcome of a
/// proceeding, found by a rule over their own enacting words (table built outside the app, provision side only). A shown
/// statutory unit whose own text names that proceeding (a trigger) brings the remedies for it. Nothing reads the question.
public sealed class RemedyLane
{
    /// Words: the words the row's own text uses for its link (its quote span may use them); null = the host's default.
    public sealed record Remedy(string DocId, string Number, string Object, string? Words = null, string Kind = "operative", bool Link = false);
    /// PREREG_IL_X: the clauses of a rule (by unit number) that are exceptions or provisos citing an Army Act section.
    public sealed record ExceptionClause(string Section, string Clause);
    readonly Dictionary<string, List<ExceptionClause>> _exceptions = new(StringComparer.Ordinal);
    public IReadOnlyDictionary<string, List<ExceptionClause>> Exceptions => _exceptions;
    /// PREREG_IL_X: only rows whose citation is operative (not an exception, proviso or incidental pointer) bring a rule.
    public bool OperativeOnly { get; set; }

    readonly List<Remedy> _remedies = new();
    readonly Dictionary<(string Doc, string Number), HashSet<string>> _objectsOf = new();
    /// "remedy" (PREREG_RL) or "implementing" (PREREG_IL); OrderByShown: rows follow the order of the shown units that call
    /// for them (lane 1) rather than table order (lane 2).
    public string Kind { get; private set; } = "remedy";
    public bool OrderByShown { get; private set; }

    public IReadOnlyList<Remedy> Remedies => _remedies;

    public static RemedyLane Load(string path)
    {
        var lane = new RemedyLane();
        using var j = JsonDocument.Parse(File.ReadAllText(path));
        if (j.RootElement.TryGetProperty("kind", out var k)) lane.Kind = k.GetString()!;
        lane.OrderByShown = j.RootElement.TryGetProperty("order", out var o) && o.GetString() == "shown";
        foreach (var r in j.RootElement.GetProperty("remedies").EnumerateArray())
            lane._remedies.Add(new Remedy(r.GetProperty("doc").GetString()!, r.GetProperty("number").GetString()!, r.GetProperty("object").GetString()!,
                                          r.TryGetProperty("words", out var w) ? w.GetString() : null,
                                          r.TryGetProperty("kind", out var rk) ? rk.GetString()! : "operative", r.TryGetProperty("link", out var lk) && lk.GetBoolean()));
        if (j.RootElement.TryGetProperty("exceptions", out var ex))
            foreach (var e in ex.EnumerateObject())
                lane._exceptions[e.Name] = e.Value.EnumerateArray().Select(c => new ExceptionClause(c.GetProperty("section").GetString()!, c.GetProperty("clause").GetString()!)).ToList();
        foreach (var t in j.RootElement.GetProperty("triggers").EnumerateObject())
            foreach (var u in t.Value.EnumerateArray())
            {
                var key = (u.GetProperty("doc").GetString()!, u.GetProperty("number").GetString()!);
                (lane._objectsOf.TryGetValue(key, out var s) ? s : lane._objectsOf[key] = new(StringComparer.Ordinal)).Add(t.Name);
            }
        return lane;
    }

    /// PREREG_ILS2: 0 main (its section bears directly and the rule ranks by words and by meaning), 1 collapsed (it ranks by one measure,
    /// or by both without the section), 2 not shown (it ranks by neither).
    public static int Place(bool sectionDirect, int words, int meaning, int rank) =>
        words > rank && meaning > rank ? 2 : sectionDirect && words <= rank && meaning <= rank ? 0 : 1;

    /// PREREG_ILS: whether this unit is one that brings the row in.
    public bool Brings((string DocId, string Number) unit, string rowDoc, string rowNumber) =>
        _objectsOf.TryGetValue(unit, out var os) && _remedies.Any(r => r.DocId == rowDoc && r.Number == rowNumber && os.Contains(r.Object));

    /// The remedies the shown units call for, in table order, without those already shown. Shown: (document, unit number).
    public IReadOnlyList<Remedy> For(IEnumerable<(string DocId, string Number)> shown)
    {
        var order = shown.Distinct().ToList();
        var shownSet = order.ToHashSet();
        if (OrderByShown)
        {   // each shown unit in turn brings its rows in table order; a row comes once
            var outList = new List<Remedy>(); var seen = new HashSet<(string, string)>();
            foreach (var u in order)
                if (_objectsOf.TryGetValue(u, out var os))
                    foreach (var r in _remedies.Where(r => os.Contains(r.Object) && !shownSet.Contains((r.DocId, r.Number)) && (!OperativeOnly || r.Kind == "operative")))
                        if (seen.Add((r.DocId, r.Number))) outList.Add(r);
            return outList;
        }
        var objects = new HashSet<string>(StringComparer.Ordinal);
        foreach (var u in shownSet) if (_objectsOf.TryGetValue(u, out var o)) objects.UnionWith(o);
        return _remedies.Where(r => objects.Contains(r.Object) && !shownSet.Contains((r.DocId, r.Number)) && (!OperativeOnly || r.Kind == "operative")).ToList();
    }
}
