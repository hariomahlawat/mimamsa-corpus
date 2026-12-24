// V3A reference resolution: explicit statutory references in a query ("Army Rules 1954 rule 22", "AA 69", "proviso to
// rule 22", "ss. 75-76", "section 69 read with section 70 of the Army Act") resolved to provision records, with an
// explicit outcome for every reference typed:
//   resolved   exactly one provision record of one named held instrument;
//   ambiguous  several candidates (instrument not named, generic or several instruments/editions/copies); nothing pinned;
//   unresolved instrument not held, provision not found in the split, the instrument not split at all (segmenter
//              failure), or a provision word that does not fit the instrument (rule N of an Act).
// Rules (fixed before measurement; tested by tests/Mimamsa.Tests/fixtures/provision_reference_matrix.json):
//  1. References come from Identifiers.Recognise (Section kind). The other query words are split into the instrument
//     words of each reference and topic words. Instrument words are the run of title-like words (words of held
//     statute titles, aliases, numbers) next to the reference: after it when introduced by "of"/"under"/"in" or when
//     nothing precedes it, otherwise before it. Connectors ("read with", "and", "r/w") separate references.
//  2. A reference without instrument words of its own takes those of a neighbouring reference of the same kind joined
//     to it ("section 69 read with section 70 of the Army Act"), and says so. Otherwise the instrument is "not named".
//  3. Instrument words go through LegalIdentifierResolver.ResolveInstrument (aliases disclosed; hidden instruments
//     never named). Nothing maps one instrument onto another: IPC and BNS, CrPC and BNSS, IEA and BSA stay distinct.
//  4. A provision word must fit the instrument's split (Section -> Act, Rule -> Rules, Regulation/Paragraph/Article ->
//     Regulations). A misfit is unresolved ("kind_mismatch"), never silently mapped to the same number.
//  5. Sub-provisions, provisos and explanations are not split separately: the whole provision is the result, and the
//     outcome says the sub-provision was not resolved below it.
// Outcomes describe what the held, automatically split text contains. They state nothing about whether a provision is
// in force on any date; "omitted" is reported only as printed.
using System.Text.RegularExpressions;
using Mimamsa.Core.Legal;

namespace Mimamsa.Core.Search;

/// Split state of one English, unsuffixed Act/Rules/Regulations document. State: "split" or "not_split".
public sealed record ProvisionStructure(int Doc, string DocId, string State, int Units, SegmentationDiagnostics Diagnostics);

/// The provision records and the split state of every document the splitter was run on.
public sealed class ProvisionCatalog
{
    public IReadOnlyList<ProvisionUnit> Units { get; }
    public IReadOnlyDictionary<int, ProvisionStructure> Structure { get; }
    readonly Dictionary<int, Dictionary<string, List<ProvisionUnit>>> _byDoc = new();

    public ProvisionCatalog(IReadOnlyList<ProvisionUnit> units, IReadOnlyDictionary<int, ProvisionStructure> structure)
    {
        Units = units; Structure = structure;
        foreach (var u in units)
        {
            if (!_byDoc.TryGetValue(u.Doc, out var m)) _byDoc[u.Doc] = m = new(StringComparer.OrdinalIgnoreCase);
            (m.TryGetValue(u.Number, out var l) ? l : m[u.Number] = new()).Add(u);
        }
    }

    public IReadOnlyList<ProvisionUnit> Find(int doc, string number) =>
        _byDoc.TryGetValue(doc, out var m) && m.TryGetValue(number, out var l) ? l : Array.Empty<ProvisionUnit>();

    public IEnumerable<ProvisionUnit> WithNumber(string number) =>
        _byDoc.Values.SelectMany(m => m.TryGetValue(number, out var l) ? l : (IEnumerable<ProvisionUnit>)Array.Empty<ProvisionUnit>());
}

/// Outcome of one typed reference (one per number of a range). Units: the resolved record(s) (State "resolved": one).
/// Candidates: ambiguity list or, for "kind_mismatch", the same number in the named instrument. InstrumentState:
/// "named", "abbreviation", "inherited", "narrowed_by_kind", "not_named", "ambiguous", "not_held".
public sealed record ProvisionReferenceOutcome(
    string Typed, string Word, string Number, string? Range, string? Sub, string? Proviso, string? ImpliedBy,
    IReadOnlyList<string> InstrumentWords, string InstrumentState, string? InstrumentTitle, IReadOnlyList<AliasUse> Aliases,
    string State, string? Reason, string Message, IReadOnlyList<ProvisionUnit> Units, IReadOnlyList<ProvisionUnit> Candidates,
    string? Connector, string? Detail)
{
    public string Label => $"{Word} {Number}{Sub}";
    /// Where the reference stands in the text resolved.
    public int Start { get; init; } = -1;
    public int End { get; init; } = -1;
}

public sealed record ProvisionLookup(List<ProvisionHit> Hits, IReadOnlyList<ProvisionReferenceOutcome> References, IReadOnlyList<string> TopicWords);

public static class ProvisionReferences
{
    public const int MaxRange = 16, MaxCandidates = 20;
    static readonly HashSet<string> Connectors = new(StringComparer.OrdinalIgnoreCase)
    { "and", "or", "&", "read", "with", "r/w", "rw", "vs", "versus", "see", "also", "cf", ";", "alongwith", "along", "plus" };
    static readonly HashSet<string> Leads = new(StringComparer.OrdinalIgnoreCase) { "of", "under", "in", "u/s" };

    sealed record Word(string Text, string Clean, bool Comma, IReadOnlyList<string> Terms, int Start);

    sealed class Ref
    {
        public required QueryIdentifier Id;
        public int Start, End;
        public List<Word> Pre = new(), Post = new();
        public bool PostLead;
        public string? Connector;      // connector printed between the previous reference and this one
        public List<string> Own = new();
        public string State = "not_named";
    }

    /// "sections 38, 39 and 40 of the X Act" -> each number with its own word, so that each is read as a reference. A single "section 38 and 39"
    /// is read so only before "of" ("section 39 and 14 days" names one section). Years ("Rules 1954 and 2008") are not numbers of provisions.
    public static string EachNumbered(string question) => NumberList.Replace(ServiceNumber.Replace(question, "$1 para $2"), m =>
    {
        var numbers = new[] { m.Groups["a"].Value }.Concat(m.Groups["b"].Captures.Select(c => c.Value)).ToList();
        if (numbers.Any(n => Regex.IsMatch(n, @"^(?:18|19|20)\d\d$")) || !m.Groups["pl"].Success && !m.Groups["of"].Success) return m.Value;
        var word = m.Groups["w"].Value;
        return string.Join(" and ", numbers.Select(n => word + " " + n));
    });
    /// "DSR 364": officers cite the Regulations for the Army so, by paragraph. A year is not a paragraph.
    static readonly Regex ServiceNumber = new(@"\b(DSR)\s*,?\s*(?!(?:18|19|20)\d\d\b)(\d{1,4}[A-Z]{0,2})(?![\w/])", RegexOptions.Compiled);
    static readonly Regex NumberList = new(@"\b(?<w>section|rule|regulation|paragraph|para)(?<pl>s)?\s+(?<a>\d{1,4}[A-Z]{0,2}(?:\([0-9a-zA-Z]{1,4}\))*)(?:\s*(?:,\s*and|,|and|&|or)\s*(?<b>\d{1,4}[A-Z]{0,2}(?:\([0-9a-zA-Z]{1,4}\))*)(?![\w/]))+(?=(?<of>\s+(?:of|under|in)\b)?)", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    static string WantKind(string? word) => word switch { "Section" => "s", "Rule" => "r", _ => "reg" };
    static string KindWord(string kind) => kind switch { "s" => "section", "r" => "rule", ServiceRegulations.Kind => "paragraph", _ => "regulation" };

    /// Resolve the explicit references of a query. `hidden` (document id -> hidden now) removes documents everywhere.
    public static ProvisionLookup Resolve(string raw, LegalIdentifierResolver resolver, ProvisionCatalog cat, Func<string, bool> hidden)
    {
        var all = Identifiers.Recognise(raw);
        var ids = all.Where(i => i.Kind == IdKind.Section && i.Base is not null).ToList();
        var docs = resolver.Documents;
        bool HiddenDoc(int d) => hidden(docs[d].DocId);

        // words outside every identifier span (and outside implied abbreviations)
        var spans = all.Select(i => (s: Math.Min(i.Start, i.ImpliedStart < 0 ? i.Start : i.ImpliedStart), e: Math.Max(i.End, i.ImpliedEnd))).ToList();
        var words = new List<Word>();
        foreach (Match m in Regex.Matches(raw, @"\S+"))
        {
            int s = m.Index, e = m.Index + m.Length;
            if (spans.Any(x => s < x.e && e > x.s))
            {
                // keep the part of a word outside a span ("1950," before "section", "Act," etc. are separate words anyway)
                continue;
            }
            var t = m.Value;
            bool comma = t.EndsWith(',');
            var clean = t.Trim(',', ';', ':', '(', ')', '"', '\'', '“', '”');
            if (t == ";") clean = ";";
            var terms = Text.Tokenize(LegalIdentifierResolver.CollapseDotted(clean)).Select(x => x.Term).ToList();
            words.Add(new Word(t, clean, comma, terms, s));
        }
        if (ids.Count == 0)
            return new ProvisionLookup(new(), Array.Empty<ProvisionReferenceOutcome>(), words.Select(w => w.Clean).Where(w => w.Length > 0).ToList());

        var refs = ids.Select(i => new Ref
        {
            Id = i, Start = Math.Min(i.Start, i.ImpliedStart < 0 ? i.Start : i.ImpliedStart), End = Math.Max(i.End, i.ImpliedEnd),
        }).OrderBy(r => r.Start).ToList();
        var topic = new List<Word>();
        bool TitleLike(Word w) => w.Terms.Count > 0 && w.Terms.All(resolver.IsTitleWord);
        bool Stop(Word w) => w.Terms.Count > 0 && w.Terms.All(Text.Stopwords.Contains);
        static bool Capital(Word w) => w.Clean.Length > 0 && char.IsUpper(w.Clean[0]);
        static bool Head(Word w) => w.Terms.Count > 0 && w.Terms[^1] is "act" or "code" or "rules" or "regulations" or "adhiniyam" or "sanhita";
        static bool Year(Word w) => w.Terms.Count == 1 && w.Terms[0].Length == 4 && w.Terms[0].All(char.IsDigit);

        // Title-like run at the start of a word list (after "of"/"under"/"the"): returns (run, rest, introducedByLead).
        (List<Word> run, List<Word> rest, bool lead) Prefix(List<Word> ws)
        {
            int i = 0; bool lead = false;
            while (i < ws.Count && (Leads.Contains(ws[i].Clean) || ws[i].Clean.Equals("the", StringComparison.OrdinalIgnoreCase)))
            { if (Leads.Contains(ws[i].Clean)) lead = true; i++; }
            int startRun = i, lastGood = -1, lastHead = -1;
            bool foreign = false;
            for (int j = i; j < ws.Count; j++)
            {
                if (Stop(ws[j])) continue;                          // internal stopword ("Regulations for the Army")
                if (!TitleLike(ws[j]) && !Capital(ws[j])) break;
                if (Head(ws[j]) || (lastHead >= 0 && lastHead == j - 1 && Year(ws[j]))) lastHead = j;
                if (!TitleLike(ws[j])) foreign = true;
                else if (!foreign) lastGood = j;
                if (ws[j].Comma && !(j + 1 < ws.Count && Year(ws[j + 1]))) break;
            }
            // a capitalised name ending in an instrument word ("the Unheld Example Act") is an instrument phrase even
            // when its words are not in any held title; otherwise only held-title words count
            int end = lastHead >= 0 ? Math.Max(lastHead, lastGood) : lastGood;
            if (end < 0) return (new(), ws, false);
            return (ws.GetRange(startRun, end - startRun + 1), ws.Skip(end + 1).ToList(), lead);
        }
        // Title-like run at the end of a word list (or a capitalised name ending in an instrument word).
        (List<Word> run, List<Word> rest) Suffix(List<Word> ws)
        {
            int firstGood = -1;
            bool headAtEnd = false;
            for (int j = ws.Count - 1; j >= 0; j--)
            {
                if (Stop(ws[j]) && firstGood >= 0) continue;
                if (firstGood < 0 && (Head(ws[j]) || (Year(ws[j]) && j > 0 && Head(ws[j - 1])))) headAtEnd = true;
                if (Stop(ws[j]) || !(TitleLike(ws[j]) || (headAtEnd && Capital(ws[j])))) break;
                firstGood = j;
            }
            if (firstGood < 0) return (new(), ws);
            while (firstGood < ws.Count && Stop(ws[firstGood])) firstGood++;
            return (ws.GetRange(firstGood, ws.Count - firstGood), ws.Take(firstGood).ToList());
        }
        // Split a gap at its connectors: (left part, connector text, right part).
        (List<Word> left, string? conn, List<Word> right) SplitGap(List<Word> ws)
        {
            int first = ws.FindIndex(w => Connectors.Contains(w.Clean) || w.Text == ";");
            if (first < 0) return (ws, null, new());
            int last = ws.FindLastIndex(w => Connectors.Contains(w.Clean) || w.Text == ";");
            var conn = string.Join(" ", ws.Skip(first).Take(last - first + 1).Where(w => Connectors.Contains(w.Clean) || w.Text == ";").Select(w => w.Clean.ToLowerInvariant()));
            topic.AddRange(ws.Skip(first).Take(last - first + 1).Where(w => !Connectors.Contains(w.Clean) && w.Text != ";"));
            return (ws.Take(first).ToList(), conn, ws.Skip(last + 1).ToList());
        }
        List<Word> Gap(int from, int to) => words.Where(w => w.Start >= from && w.Start < to).ToList();

        for (int k = 0; k <= refs.Count; k++)
        {
            int from = k == 0 ? 0 : refs[k - 1].End, to = k == refs.Count ? raw.Length + 1 : refs[k].Start;
            var gap = Gap(from, to);
            if (k == 0)
            {
                var (run, rest) = Suffix(gap);
                refs[0].Pre = run; topic.AddRange(rest);
            }
            else if (k == refs.Count)
            {
                var prev = refs[k - 1];
                var (run, rest, lead) = Prefix(gap);
                if (run.Count > 0 && (lead || prev.Pre.Count == 0)) { prev.Post = run; prev.PostLead = lead; topic.AddRange(rest); }
                else topic.AddRange(gap);
            }
            else
            {
                var prev = refs[k - 1]; var cur = refs[k];
                var (left, conn, right) = SplitGap(gap);
                cur.Connector = conn;
                if (conn is null)
                {
                    bool leads = gap.Count > 0 && Leads.Contains(gap[0].Clean);
                    if (prev.Pre.Count > 0 && !leads) { var (r2, rest2) = Suffix(gap); cur.Pre = r2; topic.AddRange(rest2); }
                    else
                    {
                        var (run, rest, lead) = Prefix(gap);
                        prev.Post = run; prev.PostLead = lead;
                        var (r2, rest2) = Suffix(rest); cur.Pre = r2; topic.AddRange(rest2);
                    }
                }
                else
                {
                    var (run, rest, lead) = Prefix(left);
                    prev.Post = run; prev.PostLead = lead; topic.AddRange(rest);
                    var (r2, rest2) = Suffix(right); cur.Pre = r2; topic.AddRange(rest2);
                }
            }
        }
        foreach (var r in refs)
        {
            if (r.Id.ImpliedBy is { } ab) { r.Own = new() { ab.Replace(".", "").Replace(" ", "") }; r.State = "abbreviation"; topic.AddRange(r.Pre); topic.AddRange(r.Post); continue; }
            var use = r.Post.Count > 0 && (r.PostLead || r.Pre.Count == 0) ? r.Post : r.Pre;
            topic.AddRange(ReferenceEquals(use, r.Post) ? r.Pre : r.Post);
            r.Own = use.Select(w => w.Clean).ToList();
            if (r.Own.Count > 0) r.State = "named";
        }
        // inheritance: a reference without instrument words joined to a neighbour of the same kind
        for (int k = 0; k < refs.Count; k++)
        {
            var r = refs[k];
            if (r.Own.Count > 0) continue;
            Ref? from = null;
            for (int j = k + 1; j < refs.Count && from is null; j++)
            {
                if (refs[j].Connector is null || refs[j].Id.ProvisionWord != r.Id.ProvisionWord) break;
                if (refs[j].Own.Count > 0) from = refs[j];
            }
            for (int j = k - 1; j >= 0 && from is null; j--)
            {
                if (refs[j + 1].Connector is null || refs[j].Id.ProvisionWord != r.Id.ProvisionWord) break;
                if (refs[j].Own.Count > 0) from = refs[j];
            }
            if (from is not null) { r.Own = from.Own; r.State = "inherited"; }
        }

        var outcomes = new List<ProvisionReferenceOutcome>();
        foreach (var r in refs)
        {
            var id = r.Id;
            var numbers = new List<string> { id.Base! };
            string? range = null;
            if (id.RangeEnd is { } re)
            {
                range = $"{id.Base}-{re}";
                if (int.TryParse(id.Base, out var a) && int.TryParse(re, out var b) && b > a && b - a < MaxRange)
                    numbers = Enumerable.Range(a, b - a + 1).Select(x => x.ToString()).ToList();
                else numbers.Add(re);
            }
            foreach (var n in numbers)
                outcomes.Add(One(r, n, range, resolver, cat, HiddenDoc, hidden) with { Start = id.Start, End = id.End });
        }

        // hits: resolved records first, then ambiguity candidates; never the kind-mismatch suggestions
        var hits = new List<ProvisionHit>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var o in outcomes.Where(o => o.State == "resolved"))
            foreach (var u in o.Units)
                if (seen.Add(u.Id))
                    hits.Add(new ProvisionHit(u, "reference", 1e9, new[] { $"{o.Label} of {u.DocTitle}: provision record (split from the held text; heading as printed)" }
                        .Concat(o.Sub is { Length: > 0 } || o.Proviso is not null ? new[] { SubNote(o, u) } : Array.Empty<string>())
                        .Concat(o.InstrumentState == "inherited" ? new[] { "Instrument taken from the reference it is read with" } : Array.Empty<string>())
                        .Concat(o.InstrumentState == "narrowed_by_kind" ? new[] { o.Message } : Array.Empty<string>())
                        .Concat(u.Omitted ? new[] { "The held text prints this provision as omitted" } : Array.Empty<string>()).ToList()));
        foreach (var o in outcomes.Where(o => o.State == "ambiguous"))
            foreach (var u in o.Candidates)
                if (seen.Add(u.Id))
                    hits.Add(new ProvisionHit(u, "reference_candidate", 1e8, new[] { $"Candidate for {o.Label}: {o.Message}" }
                        .Concat(u.Omitted ? new[] { "The held text prints this provision as omitted" } : Array.Empty<string>()).ToList()));
        return new ProvisionLookup(hits, outcomes, topic.OrderBy(w => w.Start).Where(w => !Stop(w) && !Leads.Contains(w.Clean) && !Connectors.Contains(w.Clean))
            .Select(w => w.Clean).Where(w => w.Length > 0).ToList());
    }

    static string SubNote(ProvisionReferenceOutcome o, ProvisionUnit u)
    {
        var part = string.Join(" and ", new[] { o.Sub is { Length: > 0 } s ? $"{(u.Kind == "s" ? "sub-section" : u.Kind == "r" ? "sub-rule" : "sub-provision")} {s}" : null, o.Proviso }.Where(x => x is not null));
        return $"{part} is not split separately: the whole {KindWord(u.Kind)} {u.Number} is shown; read the sub-provision in its text";
    }

    static ProvisionReferenceOutcome One(Ref r, string number, string? range, LegalIdentifierResolver resolver, ProvisionCatalog cat,
                                        Func<int, bool> hiddenDoc, Func<string, bool> hidden)
    {
        var id = r.Id;
        string want = WantKind(id.ProvisionWord);
        // service Regulations are split into paragraphs; "paragraph 348" and "regulation 348" both mean one
        bool KindOk(ProvisionUnit u) => u.Kind == want || (want == "reg" && u.Kind == ServiceRegulations.Kind);
        bool Visible(ProvisionUnit u) => !hidden(u.DocId);
        var label = $"{id.ProvisionWord} {number}{id.Sub}";
        List<ProvisionUnit> Sorted(IEnumerable<ProvisionUnit> us) =>
            us.Where(Visible).DistinctBy(u => u.Id).OrderBy(u => u.DocTitle, StringComparer.OrdinalIgnoreCase).ThenBy(u => u.DocId, StringComparer.Ordinal).ToList();
        ProvisionReferenceOutcome Make(string instState, string? title, IReadOnlyList<AliasUse> aliases, string state, string? reason, string message,
                                       IReadOnlyList<ProvisionUnit> units, IReadOnlyList<ProvisionUnit> cands, string? detail = null) =>
            new(id.Raw.Trim(), id.ProvisionWord ?? "Section", number, range, string.IsNullOrEmpty(id.Sub) ? null : id.Sub, id.Proviso, id.ImpliedBy,
                r.Own, instState, title, aliases, state, reason, message, units, cands.Take(MaxCandidates).ToList(), r.Connector, detail);

        if (r.Own.Count == 0)
        {
            var c = Sorted(cat.WithNumber(number).Where(KindOk));
            return c.Count == 0
                ? Make("not_named", null, Array.Empty<AliasUse>(), "unresolved", "no_split_instrument_has_it",
                    $"No instrument was named, and no split Act, Rules or Regulations in the library has {label}. Add the instrument's title. Absence here is not evidence that the provision does not exist.", Array.Empty<ProvisionUnit>(), c)
                : Make("not_named", null, Array.Empty<AliasUse>(), "ambiguous", "instrument_not_named",
                    $"No instrument was named; {c.Count} held instrument(s) have {label}. Add the instrument's title (and year).", Array.Empty<ProvisionUnit>(), c);
        }
        var scope = resolver.ResolveInstrument(r.Own, hiddenDoc);
        var instState = r.State;
        if (scope.Kind == ScopeKind.Any)
        {
            var c = Sorted(cat.WithNumber(number).Where(KindOk));
            return Make("not_named", null, scope.Aliases, c.Count == 0 ? "unresolved" : "ambiguous", c.Count == 0 ? "no_split_instrument_has_it" : "instrument_not_named",
                $"The words around {label} name no instrument. Add the instrument's title (and year).", Array.Empty<ProvisionUnit>(), c);
        }
        if (scope.Kind == ScopeKind.NotHeld)
            return Make("not_held", null, scope.Aliases, "unresolved", "instrument_not_held",
                $"No held instrument is titled “{string.Join(" ", r.Own)}”. {label} was not looked up in any other instrument. Absence here is not evidence that the instrument or provision does not exist.",
                Array.Empty<ProvisionUnit>(), Array.Empty<ProvisionUnit>());
        if (scope.Kind == ScopeKind.Ambiguous)
        {
            var c = Sorted(scope.CandidateDocs.SelectMany(d => cat.Find(d, number)).Where(KindOk));
            bool genericOnly = scope.Terms.All(t => t.All(char.IsDigit) || t is "act" or "acts" or "rule" or "rules" or "regulation" or "regulations" or "code" or "order" or "orders" or "manual" or "notification" or "notifications");
            // Narrowing by kind only when every other candidate instrument is of another kind (an Act has sections, not
            // rules); another Rules instrument without that number may simply be incompletely split, so it blocks.
            var winnerKey = c.Count == 1 ? (LegalIdentifierResolver.NormTitle(c[0].DocTitle), resolver.InstrumentYear(c[0].Doc)) : default;
            bool othersOtherKind = c.Count == 1 && scope.CandidateDocs
                .Where(d => (LegalIdentifierResolver.NormTitle(resolver.Documents[d].Title), resolver.InstrumentYear(d)) != winnerKey)
                .All(d => ProvisionSegmenter.KindOf(resolver.Documents[d]) != want);
            if (!genericOnly && othersOtherKind)
                return Make("narrowed_by_kind", c[0].DocTitle, scope.Aliases, "resolved", null,
                    $"“{string.Join(" ", r.Own)}” fits several held titles; only {c[0].DocTitle} is split into {KindWord(want)}s with {label}, so it was read as that instrument",
                    c, Array.Empty<ProvisionUnit>());
            return Make("ambiguous", null, scope.Aliases, c.Count == 0 ? "unresolved" : "ambiguous", c.Count == 0 ? "instrument_ambiguous_none_has_it" : "instrument_ambiguous",
                $"“{string.Join(" ", r.Own)}” could mean several instruments ({scope.Text}). Add the full title or year." + (c.Count == 0 ? $" None of them has a split {label}." : ""),
                Array.Empty<ProvisionUnit>(), c);
        }
        // Scoped: one title (possibly several held documents: language versions, copies, editions of different years)
        var held = scope.Docs.Where(d => cat.Structure.ContainsKey(d)).ToList();
        var split = held.Where(d => cat.Structure[d].State == "split").ToList();
        var title = scope.Text;
        var editions = held.Select(d => resolver.InstrumentYear(d)).Distinct().ToList();
        if (editions.Count > 1)
        {
            var c = Sorted(split.SelectMany(d => cat.Find(d, number)).Where(KindOk));
            return Make(instState, title, scope.Aliases, "ambiguous", "several_editions",
                $"Several held instruments are titled like “{title}” with different years ({string.Join(", ", editions.Select(e => e ?? "no year"))}). Add the year.",
                Array.Empty<ProvisionUnit>(), c);
        }
        var matches = Sorted(split.SelectMany(d => cat.Find(d, number)));
        var fit = matches.Where(KindOk).ToList();
        if (fit.Count == 1) return Make(instState, title, scope.Aliases, "resolved", null, $"{label} of {fit[0].DocTitle}", fit, Array.Empty<ProvisionUnit>());
        if (fit.Count > 1)
            return Make(instState, title, scope.Aliases, "ambiguous", "several_copies",
                $"{fit.Count} held copies of “{title}” each have a split {label}; they are listed, none is pinned.", Array.Empty<ProvisionUnit>(), fit);
        var splitKinds = split.SelectMany(d => cat.Units.Where(u => u.Doc == d).Select(u => u.Kind).Take(1)).Distinct().ToList();
        if (matches.Count > 0 || (splitKinds.Count > 0 && !splitKinds.Contains(want) && !(want == "reg" && splitKinds.Contains(ServiceRegulations.Kind))))
        {
            // "Did you mean": the same number in this instrument (other kind) and, for the requested kind, in held
            // instruments whose title shares a specific word with the one named ("Army Act" -> "Army Rules"). Offered,
            // never pinned; the reference stays unresolved.
            var specific = scope.Terms.Where(t => !t.All(char.IsDigit) && t is not ("act" or "acts" or "rule" or "rules" or "regulation" or "regulations" or "code")).ToHashSet();
            var related = Sorted(cat.WithNumber(number).Where(u => KindOk(u) && !split.Contains(u.Doc)
                && Text.Tokenize(u.DocTitle).Any(t => specific.Contains(t.Term))));
            var have = splitKinds.Count > 0 ? splitKinds[0] : matches[0].Kind;
            var meant = matches.Select(u => $"{KindWord(u.Kind)} {u.Number} of {u.DocTitle}").Concat(related.Select(u => $"{KindWord(u.Kind)} {u.Number} of {u.DocTitle}")).ToList();
            return Make(instState, title, scope.Aliases, "unresolved", "kind_mismatch",
                $"{title} is split into {KindWord(have)}s, not {KindWord(want)}s: it has no {label}, and {label} was not mapped to any {KindWord(have)}."
                + (meant.Count > 0 ? " Did you mean " + string.Join(" or ", meant) + "?" : ""),
                Array.Empty<ProvisionUnit>(), matches.Concat(related).ToList());
        }
        if (split.Count == 0)
        {
            var why = held.Select(d => cat.Structure[d].Diagnostics.Explain()).FirstOrDefault(x => x is not null);
            return Make(instState, title, scope.Aliases, "unresolved", "structure_unavailable",
                $"{title} is held, but its text has not been split into provision records{(why is null ? "" : ": " + why)}. Search its text instead; passage results are discovery aids, not a resolved provision.",
                Array.Empty<ProvisionUnit>(), Array.Empty<ProvisionUnit>(), why ?? (held.Count == 0 ? "no English copy of this instrument is split" : null));
        }
        var incomplete = split.Select(d => cat.Structure[d].Diagnostics.Explain()).FirstOrDefault(x => x is not null);
        return Make(instState, title, scope.Aliases, "unresolved", "provision_not_found",
            $"No {label} was found in the automatic split of {title}{(incomplete is null ? "" : " (" + incomplete + ")")}. Absence here is not evidence that the provision does not exist.",
            Array.Empty<ProvisionUnit>(), Array.Empty<ProvisionUnit>(), incomplete);
    }
}
