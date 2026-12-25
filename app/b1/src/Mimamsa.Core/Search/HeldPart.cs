using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Search;

/// An Act that is held for one part only: the library records it under another Act, and its title has another subject (a Finance Act
/// held because one of its Parts amends the Act on the Tribunal). Only the provisions of the printed Part or Chapter that names the
/// other Act may take a place in an answer by nearness in meaning. The Act stays open to words, to numbers and to reading as a whole.
/// Division: the heading as printed, or null when the printed divisions could not be read or none of them names the other Act; then
/// nothing is left out, and the build reports it. Provisions: indexes into the segmented document.
public sealed partial record HeldPart(string DocId, string ParentId, string? Division, IReadOnlySet<int> Provisions)
{
    [GeneratedRegex(@"[A-Za-z]+")] private static partial Regex Word();
    [GeneratedRegex(@"\b(?:1[89]|20)\d\d\b")] private static partial Regex Year();
    /// A heading on a line of its own; the text layer may put a stray straight quote before it. A page head ("[PART II—") is none.
    [GeneratedRegex(@"(?m)^[ \t]*'?(?<kind>PART|CHAPTER)[ \t]*[-–—]?[ \t]*(?<n>[IVXLC]+)(?<s>[A-Z]?)[ \t]*\r?$")] private static partial Regex Heading();
    static readonly HashSet<string> NoSubject = ["the", "of", "and", "act", "in", "to", "for", "amendment", "code", "india", "indian"];

    /// Words of a title in order, without a plural s: a print that drops it ("Armed Force Tribunal") names the same Act.
    static List<string> Stems(string title) => Word().Matches(title).Select(m => m.Value.ToLowerInvariant()).Select(w => w.Length > 3 ? w.TrimEnd('s') : w).ToList();

    /// Null when the document is not of this kind.
    public static HeldPart? Of(DocumentRecord doc, DocumentRecord? parent, SegmentedDocument seg)
    {
        if (parent is null || doc.DocType != "act" || parent.DocType != "act" || seg.Provisions.Count == 0) return null;
        if (Stems(doc.Title ?? "").Where(w => !NoSubject.Contains(w)).Intersect(Stems(parent.Title ?? "")).Any()) return null;
        var names = Named(parent.Title ?? ""); var divisions = Divisions(seg);
        if (names is null || divisions.Count == 0) return new(doc.DocId, parent.DocId, null, new HashSet<int>());
        // the smallest printed division around each place that names the other Act
        var around = names.Matches(seg.Text).Select(m => divisions.Where(d => d.Start <= m.Index && m.Index < d.End).OrderBy(d => d.End - d.Start).FirstOrDefault())
            .Where(d => d.Label is not null).Distinct().ToList();
        var held = Enumerable.Range(0, seg.Provisions.Count).Where(i => around.Any(d => d.Start <= seg.Provisions[i].Start && seg.Provisions[i].Start < d.End)).ToHashSet();
        return new(doc.DocId, parent.DocId, held.Count == 0 ? null : string.Join("; ", around.Select(d => d.Label)), held);
    }

    /// The other Act as a text may print it: its words in order, each with or without the plural s, and its year.
    static Regex? Named(string title)
    {
        var words = Stems(title); if (words.FirstOrDefault() == "the") words.RemoveAt(0);
        return words.Count < 2 || Year().Match(title) is not { Success: true } y ? null
            : new Regex(@"\b" + string.Join(@"[\s,.]+", words.Select(w => Regex.Escape(w) + "s?")) + @"[\s,]+" + y.Value + @"\b", RegexOptions.IgnoreCase);
    }

    /// The printed Parts and Chapters up to the end of the last provision, so that a schedule's own Parts are none. A heading counts only
    /// when its number is the next one: a Chapter inside words to be inserted in another Act is out of order. Numbers of the inner kind
    /// begin again under each heading of the outer kind.
    internal static List<(string Label, int Start, int End)> Divisions(SegmentedDocument seg)
    {
        int end = seg.Provisions[^1].End; string? outer = null; int outerNo = 0, innerNo = 0;
        var found = new List<(string Label, bool Outer, int Start)>();
        foreach (Match m in Heading().Matches(seg.Text))
        {
            if (m.Index >= end) break;
            var kind = m.Groups["kind"].Value; int n = Roman(m.Groups["n"].Value + m.Groups["s"].Value);
            bool added = false; if (n == 0) { n = Roman(m.Groups["n"].Value); added = true; }     // "CHAPTER IVA"
            outer ??= kind; bool isOuter = kind == outer; int last = isOuter ? outerNo : innerNo;
            if (n == 0 || n != (added ? last : last + 1)) continue;
            if (isOuter) { outerNo = n; innerNo = 0; } else innerNo = n;
            found.Add(($"{kind} {m.Groups["n"].Value}{m.Groups["s"].Value}", isOuter, m.Index));
        }
        return found.Select((d, i) => (d.Label, d.Start, found.Skip(i + 1).Where(x => x.Outer || !d.Outer).Select(x => (int?)x.Start).FirstOrDefault() ?? end)).ToList();
    }

    /// 0 for letters that are no Roman number.
    static int Roman(string s)
    {
        int total = 0, before = 0;
        foreach (var c in s.Reverse())
        {
            int v = c switch { 'I' => 1, 'V' => 5, 'X' => 10, 'L' => 50, 'C' => 100, _ => 0 };
            if (v == 0) return 0;
            total += v < before ? -v : v; before = Math.Max(before, v);
        }
        return total;
    }
}
