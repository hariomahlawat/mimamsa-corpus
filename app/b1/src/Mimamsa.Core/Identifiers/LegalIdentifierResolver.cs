// Legal identifier resolution (C14 WP1). One reusable resolver for the identifiers a legal researcher types:
//  - statutory abbreviations and short names (IPC, CrPC, BNS, BNSS, BSA, IEA, AA, AFA, NA, AFT Act, AR …), resolved
//    only against instruments HELD in the active generation and always disclosed as an alias chip;
//  - sections, sub-sections, neutral and reported citations, case numbers (recognised by Search.Identifiers);
//  - party / case names, resolved against judgment metadata (petitioner, respondent);
//  - ambiguity: several instruments or too many parties -> nothing is pinned, the candidates are offered.
// It also derives three deterministic, display-only document properties used by search presentation: the instrument
// group key (editions and language versions of one instrument), the variant label, and the service context.
// Nothing here is a legal conclusion: an alias says which held title the letters were read as, not that two
// instruments are equivalent.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Core.Legal;

public sealed record AliasUse(string Alias, string Expansion, string HeldTitle);

public enum ScopeKind { Any, Scoped, Ambiguous, NotHeld }

/// Result of resolving the instrument words of a provision query ("Army Act", "IPC", "Rules").
public sealed record InstrumentScope(ScopeKind Kind, IReadOnlyList<int> Docs, string Text, IReadOnlyList<AliasUse> Aliases,
                                     IReadOnlyList<string> Terms)
{
    /// V3A reference resolution: when Kind is Ambiguous, the held (not hidden) instruments that could be meant, closest
    /// first. Offered as candidates only; nothing is pinned from them.
    public IReadOnlyList<int> CandidateDocs { get; init; } = Array.Empty<int>();
}

/// Judgments whose parties match the query words. TooMany: more than MaxCaseNamePins; nothing is pinned.
public sealed record CaseNameMatch(IReadOnlyList<int> Docs, int Count, bool TooMany, IReadOnlyList<string> Terms);

public sealed partial class LegalIdentifierResolver
{
    public const int MaxCaseNamePins = 5;
    /// A query word counts as a name when it occurs among the parties of at most this many judgments.
    public const int MaxNameWordJudgments = 50;

    /// Short names and abbreviations -> title words of the instrument meant (stopwords omitted). Applied only where
    /// an instrument name is expected (after a section/rule number), and only when a held title contains every word.
    public static readonly IReadOnlyDictionary<string, string> Aliases = new Dictionary<string, string>(StringComparer.Ordinal)
    {
        ["ipc"] = "indian penal code",
        ["crpc"] = "code criminal procedure", ["cpc"] = "code civil procedure",
        ["iea"] = "indian evidence act", ["ie"] = "indian evidence act",
        ["bns"] = "bharatiya nyaya sanhita", ["bnss"] = "bharatiya nagarik suraksha sanhita", ["bsa"] = "bharatiya sakshya adhiniyam",
        ["aa"] = "army act", ["afa"] = "air force act", ["na"] = "navy act",
        ["aft"] = "armed forces tribunal", ["ar"] = "army rules", ["afr"] = "air force rules", ["nr"] = "navy rules",
    };

    static readonly HashSet<string> GenericInstrumentWords = new(StringComparer.Ordinal)
    { "act", "acts", "rule", "rules", "regulation", "regulations", "order", "orders", "notification", "notifications", "code", "manual" };

    /// Words that occur in many party names and say nothing about which case is meant.
    static readonly HashSet<string> GenericPartyWords = new(StringComparer.Ordinal)
    {
        "v", "vs", "versus", "union", "india", "state", "states", "ors", "others", "anr", "another", "govt", "government", "uoi",
        "secretary", "ministry", "defence", "chief", "army", "staff", "navy", "air", "force", "through", "general", "court",
        "martial", "high", "supreme", "tribunal", "armed", "forces", "officer", "officers", "commanding", "ex", "sepoy",
        "havildar", "naik", "lt", "col", "maj", "capt", "major", "colonel", "captain", "retd", "dr", "smt", "shri", "sri",
        "mr", "mrs", "ms", "director", "commissioner", "controller", "accounts", "pension", "pensions", "principal", "and",
        "the", "of", "petitioner", "respondent", "appellant", "applicant", "no", "lpa", "wp", "writ", "petition", "civil",
    };

    /// A word that parties of many cases share ("Union", "Sepoy") and that alone names none.
    public static bool IsGenericPartyWord(string term) => GenericPartyWords.Contains(term);

    readonly IReadOnlyList<DocumentRecord> _docs;
    readonly IReadOnlyList<HashSet<string>> _titleTerms;
    readonly Dictionary<int, HashSet<string>> _petitioner = new(), _respondent = new();
    readonly Dictionary<string, int> _partyDf = new(StringComparer.Ordinal);
    readonly Dictionary<string, List<int>> _partyDocs = new(StringComparer.Ordinal);

    public LegalIdentifierResolver(IReadOnlyList<DocumentRecord> docs, IReadOnlyList<HashSet<string>> titleTerms)
    {
        _docs = docs;
        _titleTerms = docs.Select((d, i) => ServiceRegulations.Is(d) ? Text.Tokenize(InstrumentTitle(d)!).Select(t => t.Term).ToHashSet() : titleTerms[i]).ToList();
        for (int d = 0; d < docs.Count; d++)
        {
            if (docs[d].Judicial is not { } j) continue;
            var pet = Terms(j.Petitioner); var res = Terms(j.Respondent);
            if (pet.Count == 0 && res.Count == 0) continue;
            _printed[d] = (pet, res);
            pet = [.. PartyWords(j.Petitioner)]; res = [.. PartyWords(j.Respondent)];
            _petitioner[d] = pet; _respondent[d] = res;
            _names[d] = ([.. PartyWords(WithoutServiceNumber(j.Petitioner))], [.. PartyWords(WithoutServiceNumber(j.Respondent))]);
            foreach (var t in pet.Union(res).Union(_printed[d].Pet).Union(_printed[d].Res))
            {
                _partyDf[t] = _partyDf.GetValueOrDefault(t) + 1;
                (_partyDocs.TryGetValue(t, out var l) ? l : _partyDocs[t] = new()).Add(d);
            }
        }
    }

    /// The parties' words as printed, before "UOI" is read as "Union of India".
    readonly Dictionary<int, (HashSet<string> Pet, HashSet<string> Res)> _printed = new();
    /// The parties without service numbers, for a case named in a sentence.
    readonly Dictionary<int, (HashSet<string> Pet, HashSet<string> Res)> _names = new();

    [GeneratedRegex(@"(?<![\p{L}\p{N}.])U\.?\s?O\.?\s?I(?![\p{L}\p{N}])\.?", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)] private static partial Regex UoiRx();
    /// "UOI" and "U.O.I." as a whole word are "Union of India", in recorded parties and in questions. The only abbreviation read so.
    static string FullUnion(string? s) => UoiRx().Replace(s ?? "", " Union of India ");

    /// Ranks, forms before and after a name, besides the words parties of many cases share: "Hav Mohan Lal" is Mohan Lal.
    static readonly HashSet<string> RankWords = new(StringComparer.Ordinal)
    {
        "hav", "nk", "lnk", "sep", "spr", "gnr", "sub", "nb", "wo", "jwo", "mwo", "sgt", "cpl", "lac", "sigmn", "cfn", "rfn", "gdsm", "dvr", "swr", "dfr",
        "brig", "gen", "lt", "col", "wg", "gp", "cdr", "sqn", "ldr", "flt", "fg", "offr", "subedar", "lance", "sergeant", "corporal", "brigadier", "sowar", "late", "jc",
        "sh", "smti", "srimati", "shrimati", "mst", "prof",   // titles, besides the generic ones
        "etc", "retired", "vsm", "avsm", "pvsm", "uysm", "ysm",   // what a cause title prints after a name
    };
    public static bool IsRankWord(string term) => RankWords.Contains(term);
    /// Words before a personal name that are generic among parties too: after them "Th" begins a name ("Ex Sep Th Deben Singh").
    static readonly HashSet<string> Forms = new(StringComparer.Ordinal)
    { "ex", "no", "sepoy", "havildar", "naik", "maj", "capt", "major", "colonel", "captain", "officer", "general", "dr", "smt", "shri", "sri", "mr", "mrs", "ms", "hony", "ts" };

    static readonly System.Text.RegularExpressions.Regex ServiceNumberRx = new(
        @"(?<![A-Za-z0-9])(?:(?:service|sevice|ser|no|number|ic|jc|ss|sl|ws|mr|ns|sc)\W{0,3})*\d{4,}(?:[A-Z]|\s?-\s?[A-Z]|(?<apart>\s+[A-Z](?!\.)))?(?![A-Za-z0-9])",
        System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.CultureInvariant);

    /// A party without the service number and the letters that belong to it: "IC-12345X", "No. 1234567K", "123456 N", "JC 123456Y". A letter
    /// written apart belongs to the number only where no name follows it ("123456 N Ex Sgt"): in "123456 R Mohan" it is an initial. The "v"
    /// between two parties is never taken.
    public static string WithoutServiceNumber(string? s) => s is null ? "" : ServiceNumberRx.Replace(s, m =>
    {
        var g = m.Groups["apart"];
        if (!g.Success) return " ";
        var next = Text.Tokenize(s[(m.Index + m.Length)..]).Select(t => t.Term).FirstOrDefault();
        var letter = g.Value.Trim().ToLowerInvariant();
        return letter != "v" && (next is null || IsVersus(next) || Text.Stopwords.Contains(next) || GenericPartyWords.Contains(next) || RankWords.Contains(next) || Forms.Contains(next))
            ? " " : " " + g.Value;
    });

    /// The words of one party: "UOI" in full, and without what follows "through" (TH., THR., THRU), which names only who represents
    /// the party. A name must be left before that word, and "14 th Battalion" is no representative.
    static List<string> PartyWords(string? s)
    {
        var t = Text.Tokenize(FullUnion(s)).Select(x => x.Term).ToList();
        for (int i = 1; i < t.Count; i++)
            if (t[i] is "through" or "thru" or "thr" or "th" && !char.IsDigit(t[i - 1][^1])
                && t.Take(i).Any(x => x.Length > 1 && !x.Any(char.IsDigit) && !Text.Stopwords.Contains(x) && !RankWords.Contains(x) && !Forms.Contains(x)))
                return t[..i];
        return t;
    }

    /// The words of a typed name: the two sides of the "v" as parties. Without a "v" the words may be no name, and all of them count.
    static List<string> NameWords(IReadOnlyList<string> words)
    {
        int v = -1;
        for (int i = 0; i < words.Count && v < 0; i++) if (IsVersus(words[i])) v = i;
        return v < 0 ? Text.Tokenize(FullUnion(string.Join(" ", words))).Select(t => t.Term).ToList()
            : [.. PartyWords(string.Join(" ", words.Take(v))), "v", .. PartyWords(string.Join(" ", words.Skip(v + 1)))];
    }
    static bool IsVersus(string word) => word.TrimEnd('.').ToLowerInvariant() is "v" or "vs" or "versus";

    static HashSet<string> Terms(string? s) => Text.Tokenize(s ?? "").Select(t => t.Term).ToHashSet(StringComparer.Ordinal);

    /// Party-name vocabulary (term -> number of judgments), for spelling suggestions.
    public IReadOnlyDictionary<string, int> PartyTerms => _partyDf;

    /// C16 S3-D: true when a judgment that is not hidden carries the party term (suggestions use only visible names).
    public bool PartyTermVisible(string term, Func<int, bool> hidden) =>
        _partyDocs.TryGetValue(term, out var l) && l.Any(d => !hidden(d));

    // ------------------------------------------------------------------ dotted abbreviations
    [GeneratedRegex(@"^(?:[A-Za-z]{1,2}\.){2,}[A-Za-z]{0,2}\.?$")] private static partial Regex DottedRx();

    /// "I.P.C." -> "IPC", "Cr.P.C." -> "CrPC". Only whole dotted words; "s.69" and ordinary words are unchanged.
    public static string CollapseDotted(string word) => DottedRx().IsMatch(word) ? word.Replace(".", "") : word;

    // ------------------------------------------------------------------ citation-only queries
    /// A query that is a citation such as "(2013) 7 SCC 316" or "[2013] 8 S.C.R. 1119" uses brackets as part of the
    /// citation, not as query syntax. True when the text outside recognised identifiers has no syntax at all.
    public static bool IsIdentifierQuery(string raw)
    {
        var ids = Identifiers.Recognise(raw);
        if (ids.Count == 0 || !ids.Any(i => i.Kind is IdKind.ReportedCitation or IdKind.NeutralCitation or IdKind.CaseNumber)) return false;
        var outside = new System.Text.StringBuilder();
        int last = 0;
        foreach (var id in ids) { outside.Append(raw, last, Math.Max(0, id.Start - last)).Append(' '); last = Math.Max(last, id.End); }
        if (last < raw.Length) outside.Append(raw[last..]);
        var rest = outside.ToString();
        if (rest.IndexOfAny(new[] { '(', ')', '"', '*', ':', '[', ']' }) >= 0) return false;
        return !Regex.IsMatch(rest, @"\b(AND|OR|NOT|NEAR/\d+)\b");
    }

    // ------------------------------------------------------------------ instruments
    /// Resolve the instrument words of a provision query. Rules (unchanged from review F05/F14, plus aliases):
    ///  - no instrument words: provision in any Act/Rules/Regulations;
    ///  - only generic words ("Rules", "Act"): ambiguous; candidates offered; nothing pinned;
    ///  - words matching no held title (after alias expansion): not held; nothing pinned;
    ///  - otherwise the closest titles (fewest extra words); distinct closest titles are ambiguous.
    /// C16 S3-D: `hidden` (index document -> hidden now: withdrawn, restricted, excluded by the response boundary)
    /// removes those instruments from every rule, so no alias, scope or candidate list names one. With nothing hidden
    /// (or null) the result is exactly as before.
    public InstrumentScope ResolveInstrument(IReadOnlyList<string> rawWords, Func<int, bool>? hidden = null)
    {
        bool Statute(int d) => _docs[d].IsStatute && (hidden is null || !hidden(d));
        var words = rawWords.Select(CollapseDotted).ToList();
        var terms = words.SelectMany(w => Text.Tokenize(w)).Select(t => t.Term).Where(t => !Text.Stopwords.Contains(t)).ToList();
        var aliases = new List<AliasUse>();
        var expanded = new List<string>();
        foreach (var t in terms)
        {
            if (Aliases.TryGetValue(t, out var exp))
            {
                var e = exp.Split(' ');
                var held = Enumerable.Range(0, _docs.Count).Where(d => Statute(d) && e.All(_titleTerms[d].Contains)).ToList();
                if (held.Count > 0)
                {
                    expanded.AddRange(e);
                    aliases.Add(new AliasUse(t, exp, _docs[held.OrderBy(d => _titleTerms[d].Count).ThenBy(d => _docs[d].DocId, StringComparer.Ordinal).First()].Title ?? exp));
                    continue;
                }
            }
            expanded.Add(t);
        }
        expanded = expanded.Distinct().ToList();
        if (expanded.Count == 0)
            return new InstrumentScope(ScopeKind.Any, Enumerable.Range(0, _docs.Count).Where(Statute).ToList(),
                "any Act, Rules or Regulations in the library", aliases, expanded);

        var specific = expanded.Where(w => !GenericInstrumentWords.Contains(w) && !w.All(char.IsDigit)).ToList();
        if (specific.Count == 0)
        {
            var kinds = expanded.Where(GenericInstrumentWords.Contains).ToHashSet();
            var years = expanded.Where(IsYear).ToList();
            var docsOfKind = Enumerable.Range(0, _docs.Count)
                .Where(d => Statute(d) && kinds.All(k => _titleTerms[d].Contains(k) || _titleTerms[d].Contains(k + "s") || _titleTerms[d].Contains(k.TrimEnd('s')))
                            && years.All(y => YearMatches(d, y)))
                .OrderBy(d => _titleTerms[d].Count(t => !kinds.Contains(t) && !Text.Stopwords.Contains(t) && !t.All(char.IsDigit)))
                .ThenBy(d => _docs[d].Title, StringComparer.OrdinalIgnoreCase).ToList();
            var all = docsOfKind.Select(d => _docs[d].Title).Distinct().ToList();
            var text = all.Count == 0 ? "no instrument of that kind is held"
                : $"{all.Count} candidate instrument(s): " + string.Join("; ", all.Take(8)) + (all.Count > 8 ? $"; +{all.Count - 8} more" : "");
            return new InstrumentScope(ScopeKind.Ambiguous, Array.Empty<int>(), text, aliases, expanded) { CandidateDocs = docsOfKind };
        }
        var cands = new List<(int d, int extra)>();
        for (int d = 0; d < _docs.Count; d++)
            if (Statute(d) && expanded.All(w => _titleTerms[d].Contains(w) || (IsYear(w) && YearMatches(d, w))))
                cands.Add((d, _titleTerms[d].Count(t => !expanded.Contains(t) && !Text.Stopwords.Contains(t) && !t.All(char.IsDigit))));
        // V3A: a held title with many more distinctive words than were typed is a different instrument ("Air Force Rules"
        // is not the "Army and Air Force (Disposal of Private Property) Rules"): at most max(2, typed distinctive words).
        cands = cands.Where(c => c.extra <= Math.Max(2, specific.Count)).ToList();
        if (cands.Count == 0)
            return new InstrumentScope(ScopeKind.NotHeld, Array.Empty<int>(), string.Join(" ", rawWords), aliases, expanded);
        int best = cands.Min(c => c.extra);
        var top = cands.Where(c => c.extra == best).Select(c => c.d).ToList();
        var titles = top.Select(d => NormTitle(InstrumentTitle(_docs[d]))).Distinct().ToList();
        if (titles.Count == 1)
            return new InstrumentScope(ScopeKind.Scoped, top, (_docs[top.OrderBy(d => PrimaryRank(_docs[d])).First()] is var one && ServiceRegulations.Is(one) ? ServiceRegulations.SetName(one.Title) : one.Title) ?? string.Join(" ", rawWords), aliases, expanded);
        return new InstrumentScope(ScopeKind.Ambiguous, Array.Empty<int>(), string.Join("; ", top.Select(d => _docs[d].Title).Distinct().Take(6)), aliases, expanded)
        { CandidateDocs = cands.OrderBy(c => c.extra).ThenBy(c => _docs[c.d].Title, StringComparer.OrdinalIgnoreCase).Select(c => c.d).ToList() };
    }

    /// The volumes of one set of service Regulations are one instrument: volume and copy words are not part of its name.
    static string? InstrumentTitle(DocumentRecord d) => ServiceRegulations.Is(d) ? ServiceRegulations.SetTitle(d.Title) : d.Title;

    static bool IsYear(string t) => t.Length == 4 && t.All(char.IsDigit) && int.Parse(t) is >= 1800 and <= 2099;

    /// V3A: a year typed with an instrument name ("IPC 1860", "Army Act, 1950") matches a held instrument whose title
    /// prints that year or, when the title prints none, whose recorded issue date or number ("45 of 1860") carries it.
    /// A title that prints a different year never matches ("Tribunals Reforms Act 2021" is not the 2026 Act).
    bool YearMatches(int d, string year)
    {
        if (_titleTerms[d].Contains(year)) return true;
        if (_titleTerms[d].Any(IsYear)) return false;
        var doc = _docs[d];
        // the typed Regulations print no edition year; the inferred edition is recorded in the document id
        if (ServiceRegulations.Is(doc) && doc.DocId.Contains($"-{year}-", StringComparison.Ordinal)) return true;
        return doc.Year?.ToString() == year || (doc.Number is { } n && Regex.IsMatch(n, @"\b" + year + @"\b"));
    }

    /// V3A: the year an instrument carries (title year, else issue-date year, else number year); null when none.
    public string? InstrumentYear(int d)
    {
        var t = _titleTerms[d].Where(IsYear).OrderBy(x => x, StringComparer.Ordinal).FirstOrDefault();
        if (t is not null) return t;
        if (_docs[d].Year is { } y) return y.ToString();
        return _docs[d].Number is { } n && Regex.Match(n, @"\b(18|19|20)\d{2}\b") is { Success: true } m ? m.Value : null;
    }

    /// V3A: the documents this resolver reads (index order), for callers that must map an index to its document id.
    public IReadOnlyList<DocumentRecord> Documents => _docs;

    HashSet<string>? _titleVocabulary;
    /// V3A: true when the term occurs in the title of a held Act, Rules or Regulations, is an alias, or is a number.
    /// Used to tell the instrument words of a reference ("Army Rules 1954") from topic words ("punishment").
    public bool IsTitleWord(string term)
    {
        _titleVocabulary ??= Enumerable.Range(0, _docs.Count).Where(d => _docs[d].IsStatute).SelectMany(d => _titleTerms[d]).ToHashSet(StringComparer.Ordinal);
        return term.All(char.IsDigit) || Aliases.ContainsKey(term) || _titleVocabulary.Contains(term);
    }

    public static string NormTitle(string? t) =>
        string.Join(" ", Text.Tokenize(t ?? "").Select(x => x.Term).Where(x => !x.All(char.IsDigit) && !Text.Stopwords.Contains(x)));

    // ------------------------------------------------------------------ case names
    /// Judgments whose parties contain every name word of the query ("Dharamvir Singh", "Ranjit Thakur v Union of
    /// India"). Requires at least one name-like word that is uncommon among parties (≤ 50 judgments), so generic
    /// words ("court martial", "union of india") never pin; more than 5 matching judgments are reported, not pinned.
    /// "X v Y" constrains X to one side and Y to the other.
    /// C16 S3-D: `hidden` judgments never match (nor count), so the chip neither names nor counts them.
    /// "UOI" is read as "Union of India" on both sides. When that alone makes the judgments too many to pin, those that match as printed
    /// are pinned as before; the same when a name matches only with the words that follow "through".
    public CaseNameMatch? ResolveCaseName(IReadOnlyList<string> words, Func<int, bool>? hidden = null, int pins = MaxCaseNamePins)
    {
        var full = Resolve(NameWords(words), hidden, pins, printed: false);
        return full is not { TooMany: false } && Resolve(words, hidden, pins, printed: true) is { TooMany: false } asPrinted ? asPrinted : full;
    }

    /// Judgments of "X v Y" whose name words are all common among parties ("Mohan Singh"), which ResolveCaseName leaves alone. Such a name
    /// counts only where it is the whole name of a party: "Mohan Singh Rawat" is another man. `ignored` as in PartyExactness.
    public IReadOnlyList<int> ResolveWholeNames(IReadOnlyList<string> words, Func<int, bool>? hidden, Func<string, bool> ignored)
    {
        var toks = NameWords(words); int vs = toks.IndexOf("v");
        if (vs < 0) return [];
        bool Named(IEnumerable<string> side) => side.Any(t => !Text.Stopwords.Contains(t) && !GenericPartyWords.Contains(t) && !ignored(t));
        int least = Named(toks.Take(vs)) && Named(toks.Skip(vs + 1)) ? 2 : 1;   // two names must both be whole
        return Resolve(toks, hidden, int.MaxValue, printed: false, common: true) is { } m ? m.Docs.Where(d => PartyExactness(d, words, ignored) >= least).ToList() : [];
    }

    CaseNameMatch? Resolve(IReadOnlyList<string> words, Func<int, bool>? hidden, int pins, bool printed, bool common = false)
    {
        var toks = words.SelectMany(w => Text.Tokenize(w)).Select(t => t.Term).ToList();
        if (toks.Count == 0 || toks.Count > 10 || toks.Any(t => t.Any(char.IsDigit))) return null;
        int vs = toks.FindIndex(t => t is "v" or "vs" or "versus");
        List<string> Name(IEnumerable<string> ts) => ts.Where(t => !Text.Stopwords.Contains(t) && t is not ("v" or "vs" or "versus")).Distinct().ToList();
        var all = Name(toks);
        var nameLike = all.Where(t => !GenericPartyWords.Contains(t)).ToList();
        if (nameLike.Count == 0 || !common && !nameLike.Any(t => _partyDf.GetValueOrDefault(t) is >= 1 and <= MaxNameWordJudgments)) return null;
        if (all.Count < 2 && all[0].Length < 6) return null;
        if (all.Any(t => !_partyDf.ContainsKey(t))) return null;
        var left = vs >= 0 ? Name(toks.Take(vs)) : null;
        var right = vs >= 0 ? Name(toks.Skip(vs + 1)) : null;
        var hits = new List<int>();
        foreach (var d in _petitioner.Keys)
        {
            var (pet, res) = printed ? _printed[d] : (_petitioner[d], _respondent[d]);
            bool ok = vs >= 0
                ? (left!.All(pet.Contains) && right!.All(res.Contains)) || (left!.All(res.Contains) && right!.All(pet.Contains))
                : all.All(t => pet.Contains(t) || res.Contains(t)) && (all.All(pet.Contains) || all.All(res.Contains) || all.Count > 2);
            if (ok && (hidden is null || !hidden(d))) hits.Add(d);
        }
        if (hits.Count == 0) return null;
        hits.Sort((a, b) => string.CompareOrdinal(_docs[b].IssueDate ?? "", _docs[a].IssueDate ?? "") is var c && c != 0 ? c : string.CompareOrdinal(_docs[a].DocId, _docs[b].DocId));
        return new CaseNameMatch(hits.Count > pins ? Array.Empty<int>() : hits, hits.Count, hits.Count > pins, all);
    }

    /// V3 S2: how exactly a judgment's recorded parties equal the query's party words. Name-like words only (generic
    /// words such as "Union", "India", "Ors" are ignored on both sides). 3 = "X v Y" with X the recorded petitioner and Y
    /// the respondent (the case name as printed); 2 = both sides equal in the reverse order (e.g. a later appeal by the
    /// other party), or a query without "v" equals one party; 1 = one side of an "X v Y" query equals one party; 0 = otherwise.
    /// `alsoIgnored`: further words that are no part of a name, on both sides (ranks and service numbers for a case named in a sentence).
    public int PartyExactness(int d, IReadOnlyList<string> words, Func<string, bool>? alsoIgnored = null)
    {
        if (!_petitioner.TryGetValue(d, out var pet)) return 0;
        var res = _respondent[d];
        if (alsoIgnored is not null) (pet, res) = _names[d];
        var toks = NameWords(words);
        int vs = toks.FindIndex(t => t is "v" or "vs" or "versus");
        HashSet<string> N(IEnumerable<string> ts) => ts.Where(t => !Text.Stopwords.Contains(t) && !GenericPartyWords.Contains(t) && alsoIgnored?.Invoke(t) != true).ToHashSet(StringComparer.Ordinal);
        var p = N(pet); var r = N(res);
        if (vs < 0) { var all = N(toks); return all.Count > 0 && (all.SetEquals(p) || all.SetEquals(r)) ? 2 : 0; }
        var left = N(toks.Take(vs)); var right = N(toks.Skip(vs + 1));
        bool Eq(HashSet<string> q, HashSet<string> s) => q.Count == 0 ? s.Count == 0 : q.SetEquals(s);
        if (Eq(left, p) && Eq(right, r)) return 3;
        if (Eq(left, r) && Eq(right, p)) return 2;
        return (left.Count > 0 && (left.SetEquals(p) || left.SetEquals(r))) || (right.Count > 0 && (right.SetEquals(p) || right.SetEquals(r))) ? 1 : 0;
    }

    /// Whether the words before the "v" are the petitioner's and those after it the respondent's.
    public bool InTypedOrder(int d, IReadOnlyList<string> words)
    {
        var toks = NameWords(words); int vs = toks.IndexOf("v");
        return vs >= 0 && _petitioner.TryGetValue(d, out var pet) && toks.Take(vs).All(t => Text.Stopwords.Contains(t) || pet.Contains(t))
            && toks.Skip(vs + 1).All(t => Text.Stopwords.Contains(t) || _respondent[d].Contains(t));
    }

    /// V3 S2: court level for ordering among judgments that match a case name equally: 0 Supreme Court, 1 High Court,
    /// 2 other or unrecorded. An ordering aid between exact matches, not a statement of precedential weight.
    public static int CourtLevel(DocumentRecord d) =>
        d.Judicial?.Court is not { } c ? 2 : c.Contains("Supreme Court", StringComparison.OrdinalIgnoreCase) ? 0
        : c.Contains("High Court", StringComparison.OrdinalIgnoreCase) ? 1 : 2;

    public string CaseLabel(int d)
    {
        var j = _docs[d].Judicial!;
        return j.Petitioner is { } p && j.Respondent is { } r ? $"{p} v. {r}" : _docs[d].Title ?? _docs[d].DocId;
    }

    // ------------------------------------------------------------------ editions and language versions
    [GeneratedRegex(@"(-hi|-alt-[0-9a-f]{6}|-consolidated)$")] private static partial Regex VariantSuffixRx();

    /// Documents that are editions or language versions of one instrument share a key (the doc id without the
    /// importer's "-hi", "-alt-xxxxxx" or "-consolidated" suffix). Other documents are their own group.
    public static string GroupKey(DocumentRecord d) => d.IsStatute ? VariantSuffixRx().Replace(d.DocId, "") : d.DocId;

    /// Lower ranks are preferred as the group's representative: English first, then the plain id, then the id.
    public static int PrimaryRank(DocumentRecord d) =>
        (d.Language is null or "en" ? 0 : 4) + (VariantSuffixRx().IsMatch(d.DocId) ? 2 : 0);

    public static string VariantLabel(DocumentRecord d) =>
        d.Language == "hi" ? "Hindi text"
        : d.DocId.EndsWith("-consolidated", StringComparison.Ordinal) ? "Consolidated text"
        : d.DocId.Contains("-alt-", StringComparison.Ordinal) ? "Alternate print"
        : d.Language is { } l && l != "en" ? $"Text in '{l}'" : "Other copy";

    // ------------------------------------------------------------------ service context
    public static readonly IReadOnlyDictionary<string, string> ServiceLabels = new Dictionary<string, string>
    { ["army"] = "Army", ["navy"] = "Navy", ["airforce"] = "Air Force" };

    /// Service a document belongs to, for an optional ranking preference. Statutes: from the title (an instrument
    /// naming several services, or none, is general). Other documents: the dominant service in their text
    /// (≥ 5 mentions and at least twice the next). Null = general. Display and ranking only, never a filter.
    public static string? ServiceOf(DocumentRecord d, int army, int navy, int airForce)
    {
        if (d.IsStatute)
        {
            var t = " " + NormTitle(d.Title) + " ";
            var s = new List<string>();
            if (t.Contains(" army ")) s.Add("army");
            if (t.Contains(" navy ") || t.Contains(" naval ")) s.Add("navy");
            if (t.Contains(" air force ")) s.Add("airforce");
            return s.Count == 1 ? s[0] : null;
        }
        var c = new[] { ("army", army), ("navy", navy), ("airforce", airForce) }.OrderByDescending(x => x.Item2).ToArray();
        return c[0].Item2 >= 5 && c[0].Item2 >= 2 * c[1].Item2 ? c[0].Item1 : null;
    }
}
