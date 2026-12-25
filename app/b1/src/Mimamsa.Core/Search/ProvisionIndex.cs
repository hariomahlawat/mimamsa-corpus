// V3 S3: provision index. One searchable unit per section, rule or regulation of every held English Act, Rules or
// Regulations document (ProvisionSegmenter over the verified derived text), with its printed heading, its text and,
// where the held publication prints one, its NOTES block as a separate field.
//
// Search returns a separate, labelled provision list beside the passage results; it never re-orders passages.
//  1. Reference tier: "section 39 Army Act", "rule 22 of the Army Rules", "AA s.69" resolve, through the same
//     identifier recogniser and instrument resolver as the passage tiers, to the provision record itself.
//  2. Ranked tier: BM25 (k1 1.2, b 0.75) over heading (counted three times) + provision text (+ notes when
//     IncludeNotes), with the index's light stemming. Constants are defaults, not tuned on any query set.
//     Optional, each behind its own flag (off by default):
//       - S7 glossary expansion: terms from LegalGlossary are added to the query words (ProvisionQuery.Expansion);
//       - H1 embedding fusion (Tier B experiment): reciprocal rank fusion (constant 60) of the BM25 order with an
//         IProvisionSemantic order (ProvisionQuery.Semantic).
//  3. Q14 completion (Related): provisions linked to the top results by a PRINTED cross-reference ("section 102",
//     "rules 22 to 25", "AA s. 69"), labelled by relation type and shown as a separate "related provisions to check"
//     list. Never fused into the ranking (research: fusing graph neighbours lowers primary recall).
// Units are retrieval aids derived from the held compilation: a heading or an "Omitted" line is shown as printed, and a
// unit states nothing about current validity beyond what the printed text says.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Search;

public sealed record ProvisionUnit(string Id, int Doc, string DocId, string DocTitle, string Kind, string Number, string Heading,
                                   bool Omitted, int StartPage, int FirstPassage, IReadOnlyList<int> Passages, bool HasNotes)
{
    public string? Caution { get; init; }
    /// A provision of an Act held for one part only, outside that part (HeldPart): it is not shown for its nearness in meaning alone.
    public bool OutsideHeldPart { get; init; }
    /// The first of Passages ends with this provision's heading and holds no word of its text: it is opened at the next one (FirstPassage).
    public bool HeadingCutOff { get; init; }
    /// The passages a reader is shown for this provision, in order. Passages also lists the one that only prints its heading.
    public IEnumerable<int> Opens => HeadingCutOff ? Passages.Skip(1) : Passages;
}

public sealed record ProvisionHit(ProvisionUnit Unit, string Tier, double Score, IReadOnlyList<string> Reasons);

/// A printed cross-reference from one unit to another. Relation: "refers_to" (the unit's own text prints it) or
/// "notes_refer_to" (its printed NOTES block does). Printed: the reference as printed, e.g. "section 102".
public sealed record ProvisionCrossRef(int From, int To, string Relation, string Printed);

/// One entry of the "related provisions to check" list. Relation is seen from the listed result `Via`:
/// "refers_to" (Via's text cites this provision), "notes_refer_to", "referred_to_by" (this provision's text cites Via),
/// "notes_referred_to_by".
public sealed record RelatedProvision(ProvisionUnit Unit, string Relation, ProvisionUnit Via, string Printed, double Score);

/// Semantic order over provision units (H1, Tier B experiment; implemented outside Core).
public interface IProvisionSemantic
{
    string Description { get; }
    IReadOnlyList<(int Unit, double Score)> TopK(string query, int k);
}

/// R1.1: provisions nearest in meaning to an everyday question (implemented outside Core).
public interface IProvisionMeaning
{
    string Description { get; }
    IReadOnlyList<(int Unit, double Score)> TopK(string question, int k, Func<int, bool>? include = null);
}

/// Per-query options. Expansion: extra query words (glossary). Semantic: embedding order fused with BM25.
public sealed record ProvisionQuery(IReadOnlyList<string>? Expansion = null, IProvisionSemantic? Semantic = null);

public sealed partial class ProvisionIndex
{
    public const double K1 = 1.2, B = 0.75;
    public const int HeadingWeight = 3, DefaultTake = 50, FusionDepth = 200, RrfConstant = 60;
    readonly List<ProvisionUnit> _units = new();
    readonly List<Dictionary<string, int>> _tf = new();
    readonly List<int> _len = new();
    readonly List<string> _text = new();
    readonly Dictionary<string, List<int>> _post = new(StringComparer.Ordinal);
    // PREREG_A (dev only): the units each indexed passage overlaps, by (document, page, passage start)
    readonly Dictionary<(string Doc, int Page, int Start), List<int>> _unitsAt = new();
    /// The provision units a passage overlaps (empty when it lies outside every unit).
    public IReadOnlyList<ProvisionUnit> UnitsAt(string docId, int page, int charStart) =>
        _unitsAt.TryGetValue((docId, page, charStart), out var l) ? l.Select(i => _units[i]).ToList() : [];
    readonly List<ProvisionCrossRef> _refs = new();
    List<ProvisionCrossRef>[] _out = Array.Empty<List<ProvisionCrossRef>>(), _in = Array.Empty<List<ProvisionCrossRef>>();

    /// R1.1 provision-lookup statistics experiments (development only; Opus/Fable pre-registration D2a and D3, 19 Dec 2026).
    /// The lexical lookup weights words by BM25 statistics taken over every unit (unit count, unit document frequency,
    /// average unit length), so units added to one instrument (better-split corrected Rules) reorder another's sections.
    ///   Global      the frozen behaviour: statistics over all units.
    ///   Reference   D2a, a diagnostic: statistics over a fixed reference set of unit ids (another generation's units);
    ///               every unit is still scored.
    ///   Instrument  D3: statistics within each unit's own instrument, so no instrument's units change another's order.
    public enum StatisticsMode { Global, Reference, Instrument }
    public static StatisticsMode ExperimentalStatistics { get; private set; } = StatisticsMode.Global;
    public static IReadOnlySet<string>? ExperimentalReference { get; private set; }
    public static void SetExperimentalStatistics(StatisticsMode mode, IReadOnlySet<string>? reference)
    {
        if (mode == StatisticsMode.Reference && reference is null) throw new ArgumentException("the Reference mode needs a reference unit set");
        ExperimentalStatistics = mode; ExperimentalReference = reference;
    }
    /// BM25 scores of the units holding any query term. Global is the frozen arithmetic; Reference and Instrument take the
    /// unit count, unit document frequency and average length over the reference units or over the unit's own instrument.
    internal static Dictionary<int, double> Score(IReadOnlyList<string> terms, IReadOnlyDictionary<string, List<int>> post,
        IReadOnlyList<IReadOnlyDictionary<string, int>> tf, IReadOnlyList<int> len, IReadOnlyList<string> docOf, IReadOnlyList<string> ids,
        StatisticsMode mode, IReadOnlySet<string>? reference, Action<int, string>? matched = null)
    {
        int n = len.Count; double avg = n == 0 ? 1 : len.Average();
        bool[]? inRef = null; Dictionary<string, (int N, double Avg)>? byDoc = null;
        if (mode == StatisticsMode.Reference)
        {
            inRef = ids.Select(id => reference!.Contains(id)).ToArray();
            var l0 = len.Where((_, i) => inRef[i]).ToList(); n = l0.Count; avg = l0.Count == 0 ? 1 : l0.Average();
        }
        else if (mode == StatisticsMode.Instrument)
            byDoc = Enumerable.Range(0, len.Count).GroupBy(i => docOf[i], StringComparer.Ordinal)
                              .ToDictionary(g => g.Key, g => (g.Count(), g.Average(i => (double)len[i])), StringComparer.Ordinal);
        static double Idf(int count, int df) => Math.Log(1 + (count - df + 0.5) / (df + 0.5));
        var sc = new Dictionary<int, double>();
        foreach (var t in terms)
        {
            if (!post.TryGetValue(t, out var l)) continue;
            double idf = Idf(n, inRef is null ? l.Count : l.Count(u => inRef[u]));
            var dfByDoc = byDoc is null ? null : l.GroupBy(u => docOf[u], StringComparer.Ordinal).ToDictionary(g => g.Key, g => g.Count(), StringComparer.Ordinal);
            foreach (var u in l)
            {
                double w = idf, a = avg;
                if (byDoc is not null) { var (dn, da) = byDoc[docOf[u]]; w = Idf(dn, dfByDoc![docOf[u]]); a = da; }
                int f = tf[u][t];
                sc[u] = sc.GetValueOrDefault(u) + w * f * (K1 + 1) / (f + K1 * (1 - B + B * len[u] / a));
                matched?.Invoke(u, t);
            }
        }
        return sc;
    }

    public IReadOnlyList<ProvisionUnit> Units => _units;
    readonly HashSet<string> _fuller = new(StringComparer.Ordinal);
    /// Books this list for pages divides otherwise than the search does: a passage found there is labelled with every provision printed in it.
    public IReadOnlySet<string> DividedOtherwiseThanSearch => _fuller;
    /// Held documents that are not divided because another held copy of the same Act is (document → copy).
    public IReadOnlyDictionary<string, string> ReadInstead { get; private set; } = new Dictionary<string, string>();
    public int Count => _units.Count;
    /// Whether the printed NOTES field is searchable and its cross-references used (off by default pending the owner's
    /// decision on serving the India Code notes, roadmap M3).
    public bool IncludeNotes { get; private set; }
    public IReadOnlyList<ProvisionCrossRef> References => _refs;
    /// Printed references from and to one unit.
    public (IReadOnlyList<ProvisionCrossRef> From, IReadOnlyList<ProvisionCrossRef> To) ReferencesOf(int u) => u < _out.Length ? (_out[u], _in[u]) : ([], []);
    /// Printed references that named an instrument not held as an English Act/Rules/Regulations, or were ambiguous.
    public int UnresolvedReferences { get; private set; }
    /// Heading and provision text of a unit (whitespace collapsed); the input an embedding model sees.
    public string UnitText(int u) => _text[u];

    static IEnumerable<string> Terms(string s) =>
        Text.Tokenize(s).Select(t => t.Term).Where(t => !Text.Stopwords.Contains(t) && t.Length > 1).Select(Text.Stem);

    /// V3A: provision records with the split state of every document the splitter ran on (reference resolution).
    public ProvisionCatalog Catalog { get; private set; } = new(Array.Empty<ProvisionUnit>(), new Dictionary<int, ProvisionStructure>());

    /// forPages: the provisions as provision pages, labels and links show them; such an index is never searched.
    /// The Acts held for one part only, with the part found (search list only).
    public List<HeldPart> HeldParts { get; } = [];

    public static ProvisionIndex Build(SearchIndex ix, bool includeNotes = false, bool forPages = false)
    {
        var pi = new ProvisionIndex { IncludeNotes = includeNotes };
        var raw = new List<(int Unit, string Body, bool Notes)>();
        var structure = new Dictionary<int, ProvisionStructure>();
        var instead = Statutes.ProvisionRemainder.ReadableCopies(ix.Docs);
        pi.ReadInstead = instead;
        for (int d = 0; d < ix.Docs.Count; d++)
        {
            var doc = ix.Docs[d];
            var kind = ProvisionSegmenter.KindOf(doc);
            if (kind is null || !forPages && ProvisionSegmenter.OnPagesOnly(doc) || instead.ContainsKey(doc.DocId) || Legal.LegalIdentifierResolver.PrimaryRank(doc) != 0 && !instead.Values.Contains(doc.DocId)) continue;   // English, one copy: the unsuffixed one unless its split is of its contents pages
            var seg = forPages ? ProvisionSegmenter.Segment(doc) : ProvisionSegmenter.SegmentForSearch(doc);
            if (forPages && !seg.Provisions.Select(p => p.Number).SequenceEqual(ProvisionSegmenter.OnPagesOnly(doc) ? [] : ProvisionSegmenter.SegmentForSearch(doc).Provisions.Select(p => p.Number))) pi._fuller.Add(doc.DocId);
            int before = pi._units.Count;
            structure[d] = new ProvisionStructure(d, doc.DocId, "not_split", 0, seg.Diagnostics);
            if (seg.Provisions.Count == 0) continue;
            var part = forPages || doc.ParentDocId is null ? null : HeldPart.Of(doc, ix.Docs.FirstOrDefault(x => x.DocId == doc.ParentDocId), seg);
            if (part is not null) pi.HeldParts.Add(part);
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
                var lead = ix.Passages[passages[i][0]]; int leadEnd = seg.Global(lead.Page, lead.CharEnd);
                bool cut = passages[i].Count > 1 && !sp.Omitted && leadEnd > sp.Start && leadEnd < sp.NotesStart && HeadingAlone.Is(seg.Text[sp.Start..leadEnd], sp.Heading, seg.Text[leadEnd..sp.NotesStart]);
                var unit = new ProvisionUnit($"{doc.DocId}#{kind}{sp.Number}", d, doc.DocId, doc.Title ?? doc.DocId, kind, sp.Number, sp.Heading,
                    sp.Omitted, sp.StartPage, passages[i][cut ? 1 : 0], passages[i], sp.NotesStart < sp.End) { HeadingCutOff = cut, Caution = sp.Caution, OutsideHeldPart = part?.Division is not null && !part.Provisions.Contains(i) };
                var tf = new Dictionary<string, int>(StringComparer.Ordinal);
                void Add(string s, int w) { foreach (var t in Terms(s)) tf[t] = tf.GetValueOrDefault(t) + w; }
                var body = seg.ProvisionText(sp);
                Add(sp.Heading, HeadingWeight);
                Add(body, 1);
                if (includeNotes) Add(seg.NotesText(sp), 1);
                int u = pi._units.Count;
                pi._units.Add(unit); pi._tf.Add(tf); pi._len.Add(tf.Values.Sum());
                foreach (var pp in passages[i]) { var ps2 = ix.Passages[pp]; var key = (doc.DocId, ps2.Page, ps2.CharStart); (pi._unitsAt.TryGetValue(key, out var ul) ? ul : pi._unitsAt[key] = new()).Add(u); }
                pi._text.Add(Regex.Replace((sp.Heading.Length > 0 ? sp.Heading + ". " : "") + body, @"\s+", " ").Trim());
                if (!forPages) foreach (var t in tf.Keys) (pi._post.TryGetValue(t, out var l) ? l : pi._post[t] = new()).Add(u);
                raw.Add((u, body, false));
                if (sp.NotesStart < sp.End) raw.Add((u, seg.NotesText(sp), true));
            }
            if (pi._units.Count > before) structure[d] = structure[d] with { State = "split", Units = pi._units.Count - before };
        }
        pi.Catalog = new ProvisionCatalog(pi._units, structure);
        pi.LinkReferences(ix, raw, forPages);
        return pi;
    }

    // ------------------------------------------------------------------ search
    /// Provision list for a plain query. `hidden` withdraws a document's units (serving fence).
    public List<ProvisionHit> Search(string raw, Legal.LegalIdentifierResolver resolver, Func<string, bool> hidden, int take = DefaultTake,
                                     ProvisionQuery? options = null) => Lookup(raw, resolver, hidden, take, options).Hits;

    /// Provision list plus the explicit outcome of every provision reference typed (V3A: resolved, ambiguous or
    /// unresolved with a reason; see ProvisionReferences). The ranked tier reads only the topic words: instrument
    /// words of a reference ("Army Rules 1954") never become ranking words, so an unresolved reference is reported,
    /// not silently replaced by provisions that merely share those words.
    public ProvisionLookup Lookup(string raw, Legal.LegalIdentifierResolver resolver, Func<string, bool> hidden, int take = DefaultTake,
                                  ProvisionQuery? options = null)
    {
        var refs = ProvisionReferences.Resolve(raw, resolver, Catalog, hidden);
        var hits = refs.Hits;
        var index = _units.Select((u, i) => (u.Id, i)).ToDictionary(x => x.Id, x => x.i, StringComparer.Ordinal);
        var seen = hits.Select(h => index.GetValueOrDefault(h.Unit.Id, -1)).Where(i => i >= 0).ToHashSet();
        var rest = refs.TopicWords.ToList();
        var own = rest.SelectMany(Terms).Distinct().ToList();
        if (own.Count == 0) return refs;   // expansion only ever adds to words the user typed
        var expansion = options?.Expansion ?? Array.Empty<string>();
        var added = expansion.SelectMany(Terms).Distinct().Where(t => !own.Contains(t)).ToList();
        var qt = own.Concat(added).ToList();
        var matched = new Dictionary<int, List<string>>();
        var sc = Score(qt, _post, _tf, _len, _units.Select(u => u.DocId).ToList(), _units.Select(u => u.Id).ToList(),
                       ExperimentalStatistics, ExperimentalReference, (u, t) => (matched.TryGetValue(u, out var m) ? m : matched[u] = new()).Add(t));
        var lexical = sc.OrderByDescending(x => x.Value).ThenBy(x => x.Key).Select(x => x.Key).ToList();
        var order = lexical.Select(u => (u, s: sc[u])).ToList();
        Dictionary<int, int>? semRank = null;
        var semantic = options?.Semantic;
        if (semantic is not null)
        {
            var text = string.Join(" ", rest) + (expansion.Count > 0 ? " " + string.Join(" ; ", expansion) : "");
            var sem = semantic.TopK(text, FusionDepth).Where(x => !hidden(_units[x.Unit].DocId)).Select(x => x.Unit).ToList();
            semRank = sem.Select((u, r) => (u, r)).ToDictionary(x => x.u, x => x.r + 1);
            var fused = new Dictionary<int, double>();
            foreach (var (u, r) in lexical.Take(FusionDepth).Select((u, r) => (u, r))) fused[u] = fused.GetValueOrDefault(u) + 1.0 / (RrfConstant + r + 1);
            foreach (var (u, r) in sem.Select((u, r) => (u, r))) fused[u] = fused.GetValueOrDefault(u) + 1.0 / (RrfConstant + r + 1);
            order = fused.OrderByDescending(x => x.Value).ThenBy(x => x.Key).Select(x => (x.Key, x.Value)).ToList();
        }
        foreach (var (u, s) in order)
        {
            if (hits.Count >= take) break;
            if (seen.Contains(u) || hidden(_units[u].DocId)) continue;
            seen.Add(u);
            var why = new List<string>();
            var m = matched.GetValueOrDefault(u) ?? new();
            var mOwn = m.Where(own.Contains).ToList();
            var mAdd = m.Where(t => !own.Contains(t)).ToList();
            if (mOwn.Count > 0) why.Add($"Words in the provision's heading or text: {string.Join(", ", mOwn)}");
            if (mAdd.Count > 0) why.Add($"Glossary search terms in the provision's heading or text: {string.Join(", ", mAdd)}");
            if (semRank is not null && semRank.TryGetValue(u, out var sr))
                why.Add($"Embedding similarity rank {sr} ({semantic!.Description}; experimental, not a legal relevance judgment)");
            if (_units[u].Omitted) why.Add("The held text prints this provision as omitted");
            hits.Add(new ProvisionHit(_units[u], "ranked", s, why));
        }
        return refs;
    }

    // ------------------------------------------------------------------ Q14: related provisions from printed references
    /// Provisions one printed cross-reference away from the top `seeds` results, not already in the first `keep`
    /// results, best first (score: sum over seeds of 1/(seed rank) damped by how often the provision is referred to).
    /// Uses NOTES references only when IncludeNotes.
    public List<RelatedProvision> Related(IReadOnlyList<ProvisionHit> list, Func<string, bool> hidden, int seeds = 5, int keep = 10, int add = 10, bool outgoingOnly = false)
    {
        if (_out.Length == 0 || list.Count == 0) return new();
        var index = _units.Select((u, i) => (u.Id, i)).ToDictionary(x => x.Id, x => x.i);
        var head = list.Take(keep).Select(h => index.GetValueOrDefault(h.Unit.Id, -1)).Where(i => i >= 0).ToHashSet();
        var sc = new Dictionary<int, double>();
        var best = new Dictionary<int, (double c, string rel, int via, string printed)>();
        int r = 0;
        foreach (var h in list.Take(seeds))
        {
            r++;
            if (!index.TryGetValue(h.Unit.Id, out var s)) continue;
            var links = _out[s].Where(e => IncludeNotes || e.Relation == "refers_to").Select(e => (x: e.To, rel: e.Relation, e.Printed))
                .Concat(_in[s].Where(e => !outgoingOnly && (IncludeNotes || e.Relation == "refers_to"))
                    .Select(e => (x: e.From, rel: e.Relation == "refers_to" ? "referred_to_by" : "notes_referred_to_by", e.Printed)));
            foreach (var g in links.GroupBy(l => l.x))
            {
                int x = g.Key;
                if (x == s || head.Contains(x) || hidden(_units[x].DocId)) continue;
                double c = (1.0 / r) / Math.Log(2 + _in[x].Count(e => IncludeNotes || e.Relation == "refers_to"));
                sc[x] = sc.GetValueOrDefault(x) + c;
                var first = g.OrderBy(l => l.rel == "refers_to" ? 0 : l.rel == "referred_to_by" ? 1 : 2).First();
                if (!best.TryGetValue(x, out var b) || c > b.c) best[x] = (c, first.rel, s, first.Printed);
            }
        }
        return sc.OrderByDescending(x => x.Value).ThenBy(x => x.Key).Take(add)
            .Select(x => new RelatedProvision(_units[x.Key], best[x.Key].rel, _units[best[x.Key].via], best[x.Key].printed, x.Value)).ToList();
    }

    // "section 102", "sections 101 and 102", "rules 22 to 25", "regulation 7"; "AA s. 69", "AR 22" (service manuals).
    [GeneratedRegex(@"\b(?<w>[Ss]ections?|[Rr]ules?|[Rr]egulations?)\s+(?<list>\d{1,3}-?[A-Z]{0,2}(?:\s*\(\w{1,5}\))*(?:\s*(?:,|and|or|to|&)\s*\d{1,3}-?[A-Z]{0,2}(?:\s*\(\w{1,5}\))*)*)")]
    private static partial Regex RefWord();
    [GeneratedRegex(@"\b(?<abbr>AA|AR)\.?\s*(?:ss?\.|rr?\.|[Ss]ections?|[Rr]ules?)?\s*(?<list>\d{1,3}-?[A-Z]{0,2}(?:\s*\(\w{1,5}\))*(?:\s*(?:,|and|or|to|&)\s*\d{1,3}-?[A-Z]{0,2}(?:\s*\(\w{1,5}\))*)*)")]
    private static partial Regex RefAbbr();
    [GeneratedRegex(@"^\s*,?\s*(?:of|under)\s+(?<name>this\s+Act|these\s+[Rr]ules|these\s+[Rr]egulations|the\s+[A-Z][A-Za-z()'\- ]{1,80}?(?:Act|Code|Rules|Regulations|Adhiniyam|Sanhita)\b)")]
    private static partial Regex RefTail();
    // the book named after the number, also without "the", and with its part: "of Pension Regulations for the Army, Part-I (2008)"
    [GeneratedRegex(@"^\s*,?\s*(?:of|under|in)\s+(?:the\s+)?(?<name>(?!This|These|Any|Such|Every)[A-Z][A-Za-z()'\u2019,\-\s]{0,100}?(?:Act|Code|Rules|Regulations|Adhiniyam|Sanhita)\b(?:\s+for\s+the\s+(?:Army|Navy|Air\s+Force)\b)?(?<part>\s*,?\s*\(?Part[\s\-\u2013]*(?:[IVX]+|\d)\b)?)")]
    private static partial Regex RefBook();
    // "Regulation 8 of Part-1 of these Regulations": another part of the same work
    [GeneratedRegex(@"^\s*,?\s*(?:of|under|in)\s+(?<part>Part[\s\-\u2013]*(?:[IVX]+|\d)\b)\s*,?\s*of\s+these\s+(?:Rules|Regulations)\b")]
    private static partial Regex RefOtherPart();
    // "Regulation 86 or Regulation 92 of ...": nothing but the joining word between two references
    [GeneratedRegex(@"^\s*(?:,|,?\s*(?:or|and)\b)\s*$")] private static partial Regex RefJoined();
    [GeneratedRegex(@"^\s*above\b")] private static partial Regex RefAbove();
    [GeneratedRegex(@"\bPart[\s\-\u2013]*(?<n>[IVX]+|\d)\b", RegexOptions.IgnoreCase)] private static partial Regex PartNumber();
    static string RomanPart(string s) => PartNumber().Replace(s, m => "Part " + (m.Groups["n"].Value switch { "1" => "I", "2" => "II", "3" => "III", "4" => "IV", var n => n }));
    [GeneratedRegex(@"(?<a>\d{1,3})-?(?<s>[A-Z]{0,2})(?:\s*\(\w{1,5}\))*(?:\s*to\s*(?<b>\d{1,3})(?![\dA-Z]))?")]
    private static partial Regex RefNumber();

    /// One printed reference: Word "section" | "rule" | "regulation" | "AA" | "AR"; Numbers as printed (ranges such as
    /// "22 to 25" expanded, at most 16 numbers); Instrument the following "of the ... Act/Code/Rules" or "of this Act",
    /// when printed. Resolution to units happens in LinkReferences.
    public sealed record PrintedReference(string Word, IReadOnlyList<string> Numbers, string? Instrument, string Printed)
    {
        /// The book named after the number as printed, with its part; Part: whether a part is named.
        public string? Book { get; init; }
        public bool Part { get; init; }
        /// Book is only a part ("Part-1") of the work the reference stands in.
        public bool SameWork { get; init; }
    }

    public static List<PrintedReference> ParseReferences(string body)
    {
        var res = new List<PrintedReference>();
        var found = new List<(int pos, int end, string word, string list, string printed)>();
        foreach (Match m in RefWord().Matches(body))
        {
            var w = m.Groups["w"].Value.ToLowerInvariant().TrimEnd('s');
            found.Add((m.Index, m.Index + m.Length, w, m.Groups["list"].Value, m.Value));
        }
        foreach (Match m in RefAbbr().Matches(body)) found.Add((m.Index, m.Index + m.Length, m.Groups["abbr"].Value, m.Groups["list"].Value, m.Value));
        var spans = new List<(int Pos, int End)>();
        foreach (var (pos, end, word, list, printed) in found.OrderBy(f => f.pos))
        {
            spans.Add((pos, end));
            var tail = RefTail().Match(body[end..Math.Min(body.Length, end + 120)]);
            var book = RefBook().Match(body[end..Math.Min(body.Length, end + 160)]);
            var part = RefOtherPart().Match(body[end..Math.Min(body.Length, end + 160)]);
            var nums = new List<string>();
            foreach (Match n in RefNumber().Matches(list))
            {
                if (n.Groups["b"].Success && n.Groups["s"].Value.Length == 0)
                {
                    int a = int.Parse(n.Groups["a"].Value), b = int.Parse(n.Groups["b"].Value);
                    if (b > a && b - a <= 15) for (int k = a; k <= b; k++) nums.Add(k.ToString());
                    else nums.Add(a.ToString());
                }
                else nums.Add(n.Groups["a"].Value + n.Groups["s"].Value);
            }
            res.Add(new PrintedReference(word, nums.Distinct().ToList(), tail.Success ? Regex.Replace(tail.Groups["name"].Value, @"\s+", " ") : null,
                Regex.Replace(printed, @"\s+", " ").Trim()) { Book = part.Success ? part.Groups["part"].Value : book.Success ? Regex.Replace(book.Groups["name"].Value, @"\s+", " ") : null, Part = part.Success || book.Groups["part"].Success, SameWork = part.Success });
        }
        // numbers joined with the word repeated share the book printed after the last of them
        for (int i = res.Count - 2; i >= 0; i--)
            if (res[i].Book is null && res[i].Instrument is null && res[i + 1].Book is not null && res[i].Word == res[i + 1].Word
                && spans[i + 1].Pos >= spans[i].End && RefJoined().IsMatch(body[spans[i].End..spans[i + 1].Pos]))
                res[i] = res[i] with { Book = res[i + 1].Book, Part = res[i + 1].Part, SameWork = res[i + 1].SameWork };
        // "Regulation 66 above": the book that number was given earlier in the same provision
        for (int i = 1; i < res.Count; i++)
            if (res[i].Book is null && res[i].Instrument is null && res[i].Numbers.Count == 1 && RefAbove().IsMatch(body[spans[i].End..Math.Min(body.Length, spans[i].End + 20)])
                && res.Take(i).LastOrDefault(e => e.Word == res[i].Word && e.Numbers.Contains(res[i].Numbers[0])) is { Book: not null } named)
                res[i] = res[i] with { Book = named.Book, Part = named.Part, SameWork = named.SameWork };
        return res;
    }

    internal static string Letters(string s) => Regex.Replace(Regex.Replace(RomanPart(s), @"\b[Tt]he\b|\d{4}", ""), @"[^A-Za-z0-9]", "").ToLowerInvariant();
    /// forPages: a reference follows the book printed after its number, and has no link when that book is not held as such. The search
    /// list keeps the earlier reading, which it was evaluated with.
    void LinkReferences(SearchIndex ix, List<(int Unit, string Body, bool Notes)> raw, bool forPages)
    {
        var byDoc = _units.Select((u, i) => (u, i)).GroupBy(x => x.u.Doc)
            .ToDictionary(g => g.Key, g => g.GroupBy(x => x.u.Number, StringComparer.OrdinalIgnoreCase).ToDictionary(n => n.Key, n => n.First().i, StringComparer.OrdinalIgnoreCase));
        var held = byDoc.Keys.ToHashSet();
        var nameCache = new Dictionary<string, int?>(StringComparer.OrdinalIgnoreCase);
        int? Named(string name)
        {
            if (nameCache.TryGetValue(name, out var c)) return c;
            var scope = ix.Resolver.ResolveInstrument(name.Split(' ', StringSplitOptions.RemoveEmptyEntries));
            var hit = scope.Kind == Legal.ScopeKind.Scoped ? scope.Docs.Where(held.Contains).Cast<int?>().FirstOrDefault() : null;
            return nameCache[name] = hit;
        }
        var titled = !forPages ? null : held.OrderBy(d => d).GroupBy(d => Letters(ix.Docs[d].Title ?? "")).ToDictionary(g => g.Key, g => g.First());
        int? Book(PrintedReference r, int own) => titled!.TryGetValue(Letters(r.SameWork ? PartNumber().Replace(ix.Docs[own].Title ?? "", r.Book!) : r.Book!), out var d) ? d : r.Part ? null : Named(r.Book!);
        int? Parent(int doc)
        {
            var t = Regex.Replace(ix.Docs[doc].Title ?? "", @"\b(Rules|Regulations)\b", "Act", RegexOptions.IgnoreCase);
            t = Regex.Replace(t, @"[\d,.]+", " ");
            return Named(t);
        }
        var seen = new HashSet<(int, int, string)>();
        foreach (var (u, body, notes) in raw)
        {
            var unit = _units[u];
            foreach (var r in ParseReferences(body))
            {
                int? target;
                if (r.Word is "AA") target = Named("Army Act");
                else if (r.Word is "AR") target = Named("Army Rules");
                else if (titled is not null && r.Book is not null && (r.Part || r.Instrument is null)) target = Book(r, unit.Doc);
                else if (r.Instrument is { } name)
                    target = name.StartsWith("this", StringComparison.OrdinalIgnoreCase) || name.StartsWith("these", StringComparison.OrdinalIgnoreCase)
                        ? unit.Doc : Named(Regex.Replace(name, @"^the\s+", "", RegexOptions.IgnoreCase));
                else if (r.Word == "section") target = unit.Kind == "s" ? unit.Doc : Parent(unit.Doc);
                else if (r.Word == "rule") target = unit.Kind == "r" ? unit.Doc : null;
                else target = unit.Kind == "reg" ? unit.Doc : null;
                if (target is null || !byDoc.TryGetValue(target.Value, out var numbers)) { UnresolvedReferences++; continue; }
                foreach (var num in r.Numbers)
                    if (numbers.TryGetValue(num, out var to) && to != u && seen.Add((u, to, notes ? "n" : "t")))
                        _refs.Add(new ProvisionCrossRef(u, to, notes ? "notes_refer_to" : "refers_to", r.Printed));
            }
        }
        _out = _units.Select(_ => new List<ProvisionCrossRef>()).ToArray();
        _in = _units.Select(_ => new List<ProvisionCrossRef>()).ToArray();
        foreach (var e in _refs) { _out[e.From].Add(e); _in[e.To].Add(e); }
    }
}
