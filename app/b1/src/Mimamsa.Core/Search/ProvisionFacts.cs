using System.Text.Json;

namespace Mimamsa.Core.Search;

/// PREREG_A3 (development only, never active under activation): provision-fact notes (P-notes) for shown passages.
/// The facts table (facts_table.json, built at dev time by extract_facts.py from held source text only) lives outside the repo.
/// A P-note states what the source itself says about a provision's reach: omitted or repealed (as printed), the Act repealed
/// by a held successor's repeal clause, or the provision being in another service's Act. It is true whatever the question
/// asks, never says that a provision applies or does not apply, and changes nothing in the evidence or its order.
public sealed class ProvisionFacts
{
    readonly Dictionary<string, List<string>> _doc = new(StringComparer.Ordinal);
    readonly Dictionary<(string Doc, string Number), List<string>> _unit = new();
    readonly HashSet<(string Doc, string Number, string Text)> _headingNote = new();   // type R: derived from the unit's heading
    readonly Dictionary<(string Doc, string Number, string Text), string> _quotedNote = new();   // types X and C: the words it quotes (C: the chapter heading as printed)

    public static ProvisionFacts Load(string path, bool incidental = false, bool headingAware = false)
    {
        var f = new ProvisionFacts { Incidental = incidental, HeadingAware = headingAware };
        using var t = JsonDocument.Parse(File.ReadAllBytes(path));
        foreach (var d in t.RootElement.EnumerateObject())
        {
            foreach (var n in d.Value.GetProperty("doc").EnumerateArray())
                (f._doc.TryGetValue(d.Name, out var l) ? l : f._doc[d.Name] = new()).Add(n.GetProperty("text").GetString()!);
            foreach (var u in d.Value.GetProperty("units").EnumerateObject())
                foreach (var n in u.Value.EnumerateArray())
                {
                    var text = n.GetProperty("text").GetString()!;
                    if (n.TryGetProperty("type", out var pt) && pt.GetString() == "P") { f._covers[(d.Name, u.Name)] = text; continue; }   // PREREG_PN
                    (f._unit.TryGetValue((d.Name, u.Name), out var l) ? l : f._unit[(d.Name, u.Name)] = new()).Add(text);
                    if (n.TryGetProperty("type", out var ty) && ty.GetString() == "R") f._headingNote.Add((d.Name, u.Name, text));
                    if (ty.ValueKind == JsonValueKind.String && ty.GetString() is "X" or "C" && n.TryGetProperty("anchor", out var an)
                        && an.TryGetProperty("quote", out var q) && q.GetString() is { } qs)
                        f._quotedNote[(d.Name, u.Name, text)] = qs.Replace("…", "").Trim();
                }
        }
        return f;
    }

    readonly Dictionary<(string Doc, string Number), string> _covers = new();
    /// PREREG_PN: whom the quoted provision covers, by its own printed heading. Every provision whose number is printed in the
    /// displayed text, or the only one the passage overlaps; otherwise nothing is said.
    public string? CoversFor(string docId, IReadOnlyList<string> units, string shownText)
    {
        // every class-limited provision printed in the displayed text gets its own sentence, by number
        var printed = System.Text.RegularExpressions.Regex.Matches(shownText, @"(?m)^[^\w\r\n]*(?:\d{1,2}\[)?(?<n>\d{1,3}(?:-?[A-Z]{1,2})?)\.").Select(m => m.Groups["n"].Value.Replace("-", "")).Where(units.Contains).Distinct().ToList();
        if (printed.Count == 0 && units.Count == 1) printed.Add(units[0]);
        var lines = printed.Select(n => _covers.GetValueOrDefault((docId, n))).OfType<string>().ToList();
        return lines.Count == 0 ? null : string.Join(" ", lines.SelectMany(l => System.Text.RegularExpressions.Regex.Split(l, @"(?<=\.) (?=Section|Rule)"))
            .Where(x => x.Contains(" covers only ", StringComparison.Ordinal) || !printed.Any(n => x.StartsWith($"Section {n} ", StringComparison.Ordinal) || x.StartsWith($"Rule {n} ", StringComparison.Ordinal))).Distinct(StringComparer.Ordinal));
    }

    public int Notes => _doc.Values.Sum(l => l.Count) + _unit.Values.Sum(l => l.Count);

    /// The note for one shown passage, or null. `units` are the provision units the passage overlaps; a unit note is
    /// prefixed with the unit's label when the passage overlaps more than one unit, so the reader knows which one it concerns.
    /// T' (Applicability 4; Fable K/Q finding on frozen T): when the passage also overlaps a unit that carries no note (a
    /// provision in force printed on the same page), unit notes are rendered as incidental ("The same passage also prints:
    /// …") so they are not read as concerning the provision the passage is mainly about. Document notes are unchanged.
    public bool Incidental { get; init; }
    /// R' (Applicability 5; Fable, 19 Dec): a note derived from a unit's heading adds nothing when the passage prints that
    /// heading, so it is given only when the passage text does not contain the heading (passage geometry only; no question).
    public bool HeadingAware { get; init; }

    static string Fold(string s) => new(s.Where(char.IsLetterOrDigit).Select(char.ToLowerInvariant).ToArray());

    public string? NoteFor(string docId, IReadOnlyList<(string Number, string Label)> units, string? passageText = null,
                           IReadOnlyDictionary<string, string>? headings = null)
    {
        var folded = passageText is null || !HeadingAware ? null : Fold(passageText);
        // a heading note (R) when the passage prints the heading; a quoting note (X) when the passage prints the words it quotes
        bool Printed(string num, string note) => folded is not null && (
            (_headingNote.Contains((docId, num, note)) && headings?.GetValueOrDefault(num) is { } h && Fold(h) is { Length: > 0 } fh && folded.Contains(fh, StringComparison.Ordinal))
            || (_quotedNote.TryGetValue((docId, num, note), out var qt) && Fold(qt) is { Length: > 0 } fq && folded.Contains(fq, StringComparison.Ordinal)));
        bool incidental = Incidental && units.Any(u => !_unit.TryGetValue((docId, u.Number), out var l) || l.All(n => Printed(u.Number, n)));
        var parts = new List<string>();
        if (_doc.TryGetValue(docId, out var dn)) parts.AddRange(dn);
        // identical notes on several overlapped units are given once, naming every unit they concern
        var byText = new List<(string Text, List<string> Labels)>();
        foreach (var (num, label) in units)
            if (_unit.TryGetValue((docId, num), out var un))
                foreach (var n in un.Where(n => !Printed(num, n)))
                    if (byText.FindIndex(x => x.Text == n) is var i && i >= 0) byText[i].Labels.Add(label);
                    else byText.Add((n, [label]));
        var unitParts = byText.Select(x => units.Count > 1
            ? $"{(x.Labels.Count == 1 ? x.Labels[0] : string.Join(", ", x.Labels.Take(x.Labels.Count - 1)) + " and " + x.Labels[^1])}: {x.Text}" : x.Text).ToList();
        // the incidental prefix is given once, before all the unit notes it introduces (not once per unit)
        if (unitParts.Count > 0) parts.Add((incidental ? "The same passage also prints: " : "") + string.Join(" ", unitParts));
        return parts.Count == 0 ? null : string.Join(" ", parts.Distinct(StringComparer.Ordinal));
    }
}
