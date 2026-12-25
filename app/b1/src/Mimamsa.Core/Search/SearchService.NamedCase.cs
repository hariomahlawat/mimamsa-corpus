using Mimamsa.Core.Generation;
using Mimamsa.Core.Research.Agent;

namespace Mimamsa.Core.Search;

/// A held judgment that a question names by its parties. Docs: best match first; every held judgment of the same two parties, also with
/// the parties in the other order, of which the first Best match the question best. Name: the parties as recorded. Rest: the question
/// without the words that name it.
public sealed record NamedCase(IReadOnlyList<int> Docs, int Best, string Name, string Rest);

public sealed partial class SearchService
{
    /// Words of a question about any judgment; they say nothing about what is asked.
    static readonly HashSet<string> AskWords = new(StringComparer.Ordinal)
    {
        "decide", "decided", "decides", "decision", "held", "hold", "holding", "holds", "say", "said", "says", "judgment", "judgement", "case", "court",
        "supreme", "high", "tribunal", "ruling", "ruled", "rule", "lay", "laid", "down", "find", "found", "finding", "outcome", "result", "happened", "conclude",
        "concluded", "explain", "summarise", "summary", "tell", "please", "why", "main", "point", "points", "mean", "give", "law",
    };
    static readonly HashSet<string> OutcomeWords = new(StringComparer.Ordinal)
    { "allowed", "dismissed", "quashed", "upheld", "aside", "disposed", "remanded", "restored", "rejected", "entitled", "directed" };

    readonly System.Collections.Concurrent.ConcurrentDictionary<string, bool> _ordinary = new(StringComparer.Ordinal);

    /// Whether the library writes this word in small letters, as ordinary words are written and names are not. Measured in the first library:
    /// surnames on at most 5 of 100 pages that have them, ordinary words on 50 and more. A word the library does not have may be a name.
    bool Ordinary(string term) => AskWords.Contains(term) || Text.Stopwords.Contains(term) || _ordinary.GetOrAdd(term, t =>
    {
        const int Read = 60;
        if (!_ix.Postings.TryGetValue(t, out var list) || list.Count == 0) return false;
        int step = Math.Max(1, list.Count / Read), read = 0, small = 0;
        for (int k = 0; k < list.Count && read < Read; k += step, read++)
        {
            var text = _ix.Passages[list[k].P].Text;
            if (Text.Tokenize(text).Any(x => x.Term == t && !text[x.Start..x.End].Any(char.IsUpper))) small++;
        }
        return small * 4 >= read;
    });

    /// A word that is no part of a name: a rank, a form, a service number, or one that parties of many cases share.
    public static bool NoName(string t) => Text.Stopwords.Contains(t) || Legal.LegalIdentifierResolver.IsGenericPartyWord(t) || Legal.LegalIdentifierResolver.IsRankWord(t) || t.Any(char.IsDigit);

    /// The words of a case name as typed that say which case it is: no service number, and no "& Ors.", "and another". Judgments with the same
    /// parties are recorded with "ORS", "OTHERS" or neither; asked for "Ors", another man's case that prints "ORS" would be found instead.
    public static string[] TypedName(IEnumerable<string> typed) => Legal.LegalIdentifierResolver.WithoutServiceNumber(string.Join(" ", typed))
        .Split(' ', StringSplitOptions.RemoveEmptyEntries)
        .Where(x => Words(x).Any(t => t is not ("and" or "ors" or "others" or "anr" or "another")) && !x.Any(char.IsDigit)).ToArray();

    /// The judgment a question names as "X v Y" inside a sentence, found by the parties recorded for held judgments, as in the search
    /// (ResolveCaseName), tried on the words on both sides of the "v". The longest run of words that names a held judgment counts, and
    /// only when it does not cut a name short: "Mohan Lal v State of Punjab" is not "Lal v State". A party named alone is not taken
    /// for a case: it may be the officer's own man. Null when there is no such name.
    public NamedCase? NamedCaseOf(string question)
    {
        bool Hidden(int d) => _docHidden(_ix.Docs[d].DocId);
        var w = question.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        for (int v = 1; v < w.Length - 1; v++)
        {
            if (!IsVersus(w[v])) continue;
            for (int size = 16; size >= 2; size--)
                for (int l = Math.Min(8, size - 1); l >= 1; l--)
                {
                    int r = size - l;
                    if (r > 8 || v - l < 0 || v + r >= w.Length || !HasName(w[(v - l)..v]) || !HasName(w[(v + 1)..(v + r + 1)])) continue;
                    // "Union of India through the Secretary, Ministry of Defence": the words after "through" belong to the name only while
                    // they are of that kind; what follows is the question
                    if (Array.FindIndex(w, v + 1, r, x => x.TrimEnd('.').ToLowerInvariant() is "through" or "thru" or "thr" or "th") is >= 0 and var th
                        && w[(th + 1)..(v + r + 1)].Any(x => !Words(x).All(NoName))) continue;
                    if (IsStop(w[v - l]) || IsStop(w[v + r])) continue;   // the run starts and ends with a word of a name
                    var name = TypedName(w[(v - l)..(v + r + 1)]);
                    if (Array.FindIndex(name, IsVersus) is var at && (at < 1 || at == name.Length - 1)) continue;
                    // a name of common words only ("Mohan Singh") counts where it is a party's whole name
                    var held = _ix.Resolver.ResolveCaseName(name, Hidden, 50) is { TooMany: false } m ? m.Docs : null;
                    bool whole = held is null;
                    held ??= _ix.Resolver.ResolveWholeNames(name, Hidden, NoName);
                    if (held.Count == 0 || CutShort(w, v - l, v + r)) continue;
                    var docs = OrderedByParties(held, name, NoName);
                    int Exact(int d) => _ix.Resolver.PartyExactness(d, name, NoName);
                    int best = Exact(docs[0]);
                    // words that are not a party's whole name must at least be written as names: "discharge v. police" is no case
                    if (best == 0 && name.Any(x => Words(x).Any(t => !NoName(t)) && !(x.FirstOrDefault(char.IsLetter) is var c && char.IsUpper(c)) && !IsVersus(x))) continue;
                    if (best < 2 && !whole && docs.Count > Legal.LegalIdentifierResolver.MaxCaseNamePins) continue;
                    // the same judgment is sometimes held twice, under the year of the decision and of the report
                    // a later appeal has the same parties in the other order (2)
                    var same = docs.Where(d => Exact(d) >= Math.Min(best, 2)).DistinctBy(d => _ix.Docs[d].Judicial?.NeutralCitation ?? _ix.Docs[d].CopySha).ToList();
                    // equally inexact: the parties in the typed order first
                    bool typed = best < 2 && _ix.Resolver.InTypedOrder(docs[0], name);
                    return new NamedCase(same, same.TakeWhile(d => Exact(d) == best && (!typed || _ix.Resolver.InTypedOrder(d, name))).Count(), _ix.Resolver.CaseLabel(docs[0]),
                                         string.Join(" ", w[..(v - l)].Concat(w[(v + r + 1)..])));
                }
        }
        return null;
    }

    /// Words that name a law, not a party, though the library often prints them with a capital.
    static readonly HashSet<string> LawWords = new(StringComparer.Ordinal) { "act", "acts", "rule", "rules", "section", "sections", "regulation", "regulations", "code", "article", "constitution", "para", "order", "orders" };

    static IEnumerable<string> Words(string w) => Text.Tokenize(w).Select(t => t.Term);
    static bool IsVersus(string w) => w.TrimEnd('.').ToLowerInvariant() is "v" or "vs" or "versus";
    static bool IsStop(string w) => Words(w).All(Text.Stopwords.Contains);
    static bool HasName(string[] side) => side.SelectMany(Words).Any(t => !Text.Stopwords.Contains(t));

    /// Whether the word before or after the run [from, to] still belongs to a party's name.
    bool CutShort(string[] w, int from, int to)
    {
        static bool Ends(string s) => s.Length > 0 && s[^1] is ',' or ';' or ':' or '?' or '!' or ')' or '"' or '\u201d';
        bool NameLike(int i)
        {
            var t = Words(w[i]).ToList();
            if (t.Count == 0 || t.All(NoName)) return false;
            return w[i].FirstOrDefault(char.IsLetter) is var c && char.IsUpper(c) && i > 0 || t.Any(x => _ix.Resolver.PartyTerms.GetValueOrDefault(x) >= 5 && !Ordinary(x));
        }
        // Capitals tell nothing at the start of a question, nor beside a name typed in small letters: "mohan vale v. lark" is not
        // "Vale v. Lark", nor is "vale v. lark mohan". There the way the library writes the word decides.
        bool MayBeName(int i) => Words(w[i]).Any(t => !NoName(t) && !Ordinary(t));
        static bool Small(string s) => !s.Any(char.IsUpper);
        if (from > 0 && !Ends(w[from - 1]) && NameLike(from - 1)) return true;
        if (from > 0 && !Ends(w[from - 1]) && (from == 1 || Small(w[from - 1]) && Small(w[from])) && MayBeName(from - 1)) return true;
        // "Vale v. Lark and Kumar" names two parties on one side; but "... and Kumar v. State" is a second case, and "... and Rule 14" the question
        static bool And(string s) => s.ToLowerInvariant() is "and" or "&";
        bool Joined(int i, int next) => i >= 0 && i < w.Length && MayBeName(i) && !Words(w[i]).Any(LawWords.Contains)
            && !(next < w.Length && w[next].Any(char.IsDigit));
        if (from > 1 && And(w[from - 1]) && !Ends(w[from - 2]) && !w[Math.Max(0, from - 10)..(from - 1)].Any(IsVersus) && Joined(from - 2, w.Length)) return true;
        if (to + 1 >= w.Length || Ends(w[to])) return false;
        if (And(w[to + 1]) && !Words(w[to]).All(NoName) && !w[(to + 2)..Math.Min(w.Length, to + 11)].Any(IsVersus) && Joined(to + 2, to + 3)) return true;
        // "v State | of Punjab": what follows "of" belongs to the name; after a complete "Union of India" the next word does not
        if (w[to + 1].Equals("of", StringComparison.OrdinalIgnoreCase)) return to + 2 < w.Length && Words(w[to + 2]).Any(x => !Text.Stopwords.Contains(x));
        return !Words(w[to]).All(NoName) && (NameLike(to + 1) || Small(w[to]) && Small(w[to + 1]) && MayBeName(to + 1));
    }

    /// Judgments with the same party words: exact parties first (inexact ones of a name in a sentence: in the typed order), then how often held judgments cite them, court level, date.
    List<int> OrderedByParties(IReadOnlyList<int> docs, IReadOnlyList<string> words, Func<string, bool>? alsoIgnored = null) =>
        docs.Select((d, i) => (d, i, ex: _ix.Resolver.PartyExactness(d, words, alsoIgnored), typed: alsoIgnored is not null && _ix.Resolver.InTypedOrder(d, words), cited: CitedBy(d), court: Legal.LegalIdentifierResolver.CourtLevel(_ix.Docs[d])))
            .OrderByDescending(x => x.ex).ThenByDescending(x => x.ex < 2 && x.typed).ThenByDescending(x => x.cited).ThenBy(x => x.court).ThenBy(x => x.i).Select(x => x.d).ToList();

    /// Up to `max` passages of the named judgment for an answer, best first, with the words to look for in them: those on which the
    /// rest of the question scores highest (the parties' names left out; the title page last); where the rest asks nothing
    /// in particular ("What was decided in ..."), the last passages that print an outcome. Only passages that `may` be shown. Of several
    /// judgments with these parties the first two are shown, a passage of each before a second one of the first: the better match of the
    /// parties first, then the more often cited, then the one that fits the question better.
    public IReadOnlyList<(Passage Passage, IReadOnlySet<string> Terms)> NamedCasePassages(NamedCase named, int max, Func<Passage, bool> may)
    {
        var own = named.Rest.Split(' ', StringSplitOptions.RemoveEmptyEntries).Where(x => Words(x).Any(t => !AskWords.Contains(t) && !Text.Stopwords.Contains(t))).ToList();
        var terms = ResearchAgent.Terms(string.Join(" ", own));
        var scores = terms.Count == 0 ? Scored.Empty : PlainScores(own, new Ctx { Hidden = d => _docHidden(_ix.Docs[d].DocId) });
        var found = new List<List<(Passage, IReadOnlySet<string>)>>();
        var open = named.Docs.Select((d, i) => (d, other: i >= named.Best, pages: _ix.DocPassages[d].Where(p => may(_ix.Passages[p])).ToList())).Where(x => x.pages.Count > 0)
                        .OrderBy(x => x.other).ThenByDescending(x => CitedBy(x.d)).ThenByDescending(x => x.pages.Max(scores.ScoreOf));
        foreach (var (_, _, pages) in open.Take(Math.Min(max, 2)))
        {
            var asked = pages.Where(p => scores.ScoreOf(p) > 0 && ResearchAgent.BestSpanScored(_ix.Passages[p].Text, terms, 700).hits > 0)
                             .OrderBy(p => p == pages[0]).ThenByDescending(scores.ScoreOf).ThenBy(p => p).Select(p => (_ix.Passages[p], (IReadOnlySet<string>)terms));
            var outcome = Enumerable.Reverse(pages).Select(p => (p, n: ResearchAgent.Terms(_ix.Passages[p].Text).Count(OutcomeWords.Contains))).Where(x => x.n > 0)
                               .Take(6).OrderByDescending(x => x.n).Select(x => (_ix.Passages[x.p], (IReadOnlySet<string>)OutcomeWords));
            // neither the question's words nor an outcome: the text that follows the title page
            var any = pages.Skip(1).Take(1).Concat(pages.Take(1)).Select(p => (_ix.Passages[p], (IReadOnlySet<string>)terms));
            var chosen = asked.Concat(outcome).ToList();
            found.Add((chosen.Count > 0 ? chosen : any.Take(1)).DistinctBy(x => x.Item1.PassageId).OrderBy(x => x.Item1.PassageId == _ix.Passages[pages[0]].PassageId).Take(max).ToList());
        }
        return Enumerable.Range(0, max).SelectMany(i => found.Where(f => i < f.Count).Select(f => f[i])).Take(max).ToList();
    }
}
