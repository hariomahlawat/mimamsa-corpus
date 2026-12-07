// V3 S3: provision index. One searchable unit per section, rule or regulation of every held English Act, Rules or
// Regulations document (ProvisionSegmenter over the verified derived text), with its printed heading, its text and,
// where the held publication prints one, its NOTES block as a separate field.
//
// Search returns a separate, labelled provision list beside the passage results; it never re-orders passages.
//  1. Reference tier: "section 39 Army Act", "rule 22 of the Army Rules", "AA s.69" resolve, through the same
//     identifier recogniser and instrument resolver as the passage tiers, to the provision record itself.
//  2. Ranked tier: BM25 (k1 1.2, b 0.75) over heading (counted three times) + provision text (+ notes when
//     IncludeNotes), with the index's light stemming. Constants are defaults, not tuned on any query set.
// Units are retrieval aids derived from the held compilation: a heading or an "Omitted" line is shown as printed, and a
// unit states nothing about current validity beyond what the printed text says.
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Search;

public sealed record ProvisionUnit(string Id, int Doc, string DocId, string DocTitle, string Kind, string Number, string Heading,
                                   bool Omitted, int StartPage, int FirstPassage, IReadOnlyList<int> Passages, bool HasNotes);

public sealed record ProvisionHit(ProvisionUnit Unit, string Tier, double Score, IReadOnlyList<string> Reasons);

public sealed class ProvisionIndex
{
    public const double K1 = 1.2, B = 0.75;
    public const int HeadingWeight = 3, DefaultTake = 50;
    readonly List<ProvisionUnit> _units = new();
    readonly List<Dictionary<string, int>> _tf = new();
    readonly List<int> _len = new();
    readonly Dictionary<string, List<int>> _post = new(StringComparer.Ordinal);
    double _avg = 1;

    public IReadOnlyList<ProvisionUnit> Units => _units;
    public int Count => _units.Count;
    /// Whether the printed NOTES field is searchable (off by default pending the owner's decision on serving the India
    /// Code notes, roadmap M3).
    public bool IncludeNotes { get; private set; }

    static IEnumerable<string> Terms(string s) =>
        Text.Tokenize(s).Select(t => t.Term).Where(t => !Text.Stopwords.Contains(t) && t.Length > 1).Select(Text.Stem);

    public static ProvisionIndex Build(SearchIndex ix, bool includeNotes = false)
    {
        var pi = new ProvisionIndex { IncludeNotes = includeNotes };
        for (int d = 0; d < ix.Docs.Count; d++)
        {
            var doc = ix.Docs[d];
            var kind = ProvisionSegmenter.KindOf(doc);
            if (kind is null || Legal.LegalIdentifierResolver.PrimaryRank(doc) != 0) continue;   // English, unsuffixed copy only
            var seg = ProvisionSegmenter.Segment(doc);
            if (seg.Provisions.Count == 0) continue;
            var passages = seg.Provisions.Select(_ => new List<int>()).ToArray();
            foreach (var p in ix.DocPassages[d])
            {
                var ps = ix.Passages[p];
                int a = seg.Global(ps.Page, ps.CharStart), b = seg.Global(ps.Page, ps.CharEnd);
                if (a < 0) continue;
                foreach (var i in seg.Overlapping(a, b)) passages[i].Add(p);
            }
            for (int i = 0; i < seg.Provisions.Count; i++)
            {
                var sp = seg.Provisions[i];
                if (passages[i].Count == 0) continue;   // nothing servable to open the unit at
                var unit = new ProvisionUnit($"{doc.DocId}#{kind}{sp.Number}", d, doc.DocId, doc.Title ?? doc.DocId, kind, sp.Number, sp.Heading,
                    sp.Omitted, sp.StartPage, passages[i][0], passages[i], sp.NotesStart < sp.End);
                var tf = new Dictionary<string, int>(StringComparer.Ordinal);
                void Add(string s, int w) { foreach (var t in Terms(s)) tf[t] = tf.GetValueOrDefault(t) + w; }
                Add(sp.Heading, HeadingWeight);
                Add(seg.ProvisionText(sp), 1);
                if (includeNotes) Add(seg.NotesText(sp), 1);
                int u = pi._units.Count;
                pi._units.Add(unit); pi._tf.Add(tf); pi._len.Add(tf.Values.Sum());
                foreach (var t in tf.Keys) (pi._post.TryGetValue(t, out var l) ? l : pi._post[t] = new()).Add(u);
            }
        }
        pi._avg = pi._len.Count == 0 ? 1 : pi._len.Average();
        return pi;
    }

    /// Provision list for a plain query. `hidden` withdraws a document's units (serving fence).
    public List<ProvisionHit> Search(string raw, Legal.LegalIdentifierResolver resolver, Func<string, bool> hidden, int take = DefaultTake)
    {
        var hits = new List<ProvisionHit>();
        var seen = new HashSet<int>();
        var ids = Identifiers.Recognise(raw);
        var outside = new System.Text.StringBuilder();
        int last = 0;
        foreach (var id in ids) { outside.Append(raw, last, id.Start - last).Append(' '); last = id.End; }
        outside.Append(raw[last..]);
        var rest = outside.ToString().Split(' ', StringSplitOptions.RemoveEmptyEntries).ToList();
        var sections = ids.Where(i => i.Kind == IdKind.Section && i.Base is not null).ToList();
        if (sections.Count > 0)
        {
            var scope = resolver.ResolveInstrument(rest);
            var docs = scope.Kind == Legal.ScopeKind.NotHeld ? new HashSet<int>() : scope.Docs.ToHashSet();
            foreach (var id in sections)
            {
                string? want = id.ProvisionWord switch { "Section" => "s", "Rule" => "r", "Regulation" => "reg", _ => null };
                var match = _units.Select((u, i) => (u, i))
                    .Where(x => x.u.Number.Equals(id.Base, StringComparison.OrdinalIgnoreCase) && docs.Contains(x.u.Doc)
                                && (scope.Kind == Legal.ScopeKind.Scoped || want is null || x.u.Kind == want))
                    .ToList();
                foreach (var (u, i) in match)
                    if (!hidden(u.DocId) && seen.Add(i))
                        hits.Add(new ProvisionHit(u, "reference", 1e9, new[]
                        {
                            $"{id.ProvisionWord} {id.Base}{id.Sub} of {u.DocTitle}: provision record (split from the held text; heading as printed)",
                        }.Concat(u.Omitted ? new[] { "The held text prints this provision as omitted" } : Array.Empty<string>()).ToList()));
            }
            if (scope.Kind == Legal.ScopeKind.Scoped) rest = new List<string>();
        }
        var qt = rest.SelectMany(Terms).Distinct().ToList();
        if (qt.Count > 0)
        {
            var sc = new Dictionary<int, double>();
            var matched = new Dictionary<int, List<string>>();
            foreach (var t in qt)
            {
                if (!_post.TryGetValue(t, out var l)) continue;
                double idf = Math.Log(1 + (_units.Count - l.Count + 0.5) / (l.Count + 0.5));
                foreach (var u in l)
                {
                    int f = _tf[u][t];
                    sc[u] = sc.GetValueOrDefault(u) + idf * f * (K1 + 1) / (f + K1 * (1 - B + B * _len[u] / _avg));
                    (matched.TryGetValue(u, out var m) ? m : matched[u] = new()).Add(t);
                }
            }
            foreach (var (u, s) in sc.OrderByDescending(x => x.Value).ThenBy(x => x.Key))
            {
                if (hits.Count >= take) break;
                if (seen.Contains(u) || hidden(_units[u].DocId)) continue;
                seen.Add(u);
                var why = new List<string> { $"Words in the provision's heading or text: {string.Join(", ", matched[u])}" };
                if (_units[u].Omitted) why.Add("The held text prints this provision as omitted");
                hits.Add(new ProvisionHit(_units[u], "ranked", s, why));
            }
        }
        return hits;
    }
}
