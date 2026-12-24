// What a quoted passage leaves out. A passage is stored in pieces, so a quotation can stop in the middle of a sentence or before the
// proviso, exception or time limit printed later in the same provision. This finds those words in the held page text: it finishes the
// sentence, gives the rest of the provision when little is left, and otherwise names the later sentences that set conditions.
// It adds words after a passage and never chooses, moves or removes one. Every part is an exact slice of one held page.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Core.Statutes;

/// An exact slice of one held page.
public sealed record PagePart(int Page, int Start, int End, string Text);
/// Completes: words that follow the quotation directly. Whole: with them the provision is shown to its end. Conditions: later sentences
/// that set a condition, an exception or a time limit, each in one or more parts. NotShown: how many more there are. TimeLimits: as printed,
/// from all the words left out, shown or not, but never from wording withheld from quotation. Cut: Completes stops inside a long sentence.
public sealed record PassageEnd(IReadOnlyList<PagePart> Completes, bool Whole, IReadOnlyList<IReadOnlyList<PagePart>> Conditions, int NotShown, IReadOnlyList<string> TimeLimits, bool Cut = false);

public static partial class PassageEnds
{
    /// The rest of a provision is given whole up to WholeChars; a broken sentence is finished within SentenceChars; later conditions share ConditionChars.
    public const int WholeChars = 600, SentenceChars = 900, ConditionChars = 1500;

    /// After a quotation from an Act, Rules or Regulations ending at `end` on `page`, inside provision `u`. Null when the provision ends there.
    public static PassageEnd? OfProvision(DocumentRecord d, ProvisionUnit u, int page, int end)
    {
        if (!d.QuotingPermitted) return null;
        var seg = ProvisionDossier.Segmented(d);
        var sp = seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage);
        int at = seg.Global(page, end);
        if (sp is null || at < sp.Start || at >= sp.NotesStart) return null;
        var left = new Left();
        for (int i = 0; i < seg.PageNumbers.Count; i++)
        {
            int n = seg.PageNumbers[i], open = seg.PageOffsets[i];
            if (!d.Pages.TryGetValue(n, out var pt)) continue;
            int a = Math.Max(at, open) - open, b = Math.Min(sp.NotesStart - open, pt.Text.Length);
            if (a >= b) continue;
            if (Footnote().Match(pt.Text, a, b - a) is { Success: true } f) b = f.Index;
            if (a == 0) a = PastHead(d, pt.Text);
            // a later provision the splitter did not separate: its words are not this one's
            bool other = NextNumber(pt.Text, a, b, u.Number) is { } x && (b = x) >= 0;
            if (a < b) left.Add(n, a, pt.Text[a..b]);
            if (other) break;
        }
        return Of(d, left, d.Pages[page].Text[..end]);
    }

    /// After a quotation from any other document: the end of a broken sentence, on the same page only. Null when none is broken or its end is not found.
    public static PassageEnd? OfSentence(DocumentRecord d, int page, int end)
    {
        if (!d.QuotingPermitted || !d.Pages.TryGetValue(page, out var pt) || end >= pt.Text.Length || !Broken(pt.Text[..end])) return null;
        var left = new Left(); left.Add(page, end, pt.Text[end..]);
        int stop = SentenceEnd(left.Text, 0);
        return stop < 0 || stop > SentenceChars || left.Parts(d, 0, stop) is not { Count: > 0 } p ? null : new(p, false, [], 0, []);
    }

    static PassageEnd? Of(DocumentRecord d, Left left, string before)
    {
        string t = left.Text; int stop = t.Length;
        while (true)
        {   // the title of the next chapter or part, printed in capitals, is not this provision's
            while (stop > 0 && char.IsWhiteSpace(t[stop - 1])) stop--;
            int line = stop == 0 ? 0 : t.LastIndexOf('\n', stop - 1) + 1; var last = t[line..stop];
            if (stop == 0 || last.Count(char.IsLetter) < 4 || last.Any(char.IsLower)) break;
            stop = line;
        }
        t = t[..stop];
        if (t.Count(char.IsLetterOrDigit) <= 25) return null;
        if (t.Length <= WholeChars) return left.Parts(d, 0, stop) is { Count: > 0 } all ? new(all, true, [], 0, []) : null;
        int from = 0; IReadOnlyList<PagePart> completes = []; bool cut = false;
        if (Broken(before))
        {
            int s = SentenceEnd(t, 0);
            if (s < 0 || s > SentenceChars) (s, cut) = (t.LastIndexOf(';', Math.Min(t.Length, SentenceChars) - 1) + 1, true);   // a long list: its items that fit
            if (s > 0 && left.Parts(d, 0, s) is { Count: > 0 } p) { completes = p; from = s; }
        }
        var conditions = new List<IReadOnlyList<PagePart>>(); int used = 0, missed = 0; var limits = new List<string>();
        foreach (var (a, b) in Sentences(t, from))
        {
            var words = t[a..b];
            if (!ConditionWords().IsMatch(words) && !TimeLimit().IsMatch(words)) continue;
            if (left.Parts(d, a, b) is not { Count: > 0 } p) { missed++; continue; }   // a page not for quotation: counted, never shown
            foreach (Match m in TimeLimit().Matches(string.Join(' ', p.Select(x => d.QuoteText(x.Page, x.Text, x.Start))))) if (Regex.Replace(m.Value, @"\s+", " ") is var w && !limits.Contains(w, StringComparer.OrdinalIgnoreCase)) limits.Add(w);
            if (used + (b - a) > ConditionChars) { missed++; continue; }
            used += b - a; conditions.Add(p);
        }
        return completes.Count == 0 && conditions.Count == 0 && missed == 0 ? null : new(completes, false, conditions, missed, limits, cut && completes.Count > 0);
    }

    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<DocumentRecord, HashSet<string>> Heads = new();
    static IEnumerable<(int Start, int End, string Line)> Lines(string text)
    {
        for (int i = 0; i < text.Length;) { int e = text.IndexOf('\n', i); if (e < 0) e = text.Length; yield return (i, Math.Min(e + 1, text.Length), text[i..e].Trim()); i = e + 1; }
    }
    /// Past the page number and the running title at the head of a page. A line is a running title when it stands among the first lines of five pages.
    static int PastHead(DocumentRecord d, string text)
    {
        var running = Heads.GetValue(d, x => x.Pages.Values.SelectMany(p => Lines(p.Text).Where(l => l.Line.Length > 0).Take(3).Select(l => l.Line).Distinct())
            .Where(l => l.Any(char.IsLetter)).GroupBy(l => l, StringComparer.Ordinal).Where(g => g.Count() >= 5).Select(g => g.Key).ToHashSet(StringComparer.Ordinal));
        int at = 0;
        foreach (var (_, end, line) in Lines(text).Take(8)) { if (line.Length > 0 && !line.All(char.IsDigit) && !running.Contains(line)) break; at = end; }
        return at;
    }
    /// Where a line opens with one of the next ten provision numbers. Numbered notes count from 1, so numbers below ten are left alone.
    static int? NextNumber(string text, int from, int to, string own)
    {
        if (!int.TryParse(Regex.Match(own, @"^\d+").Value, out int n) || n < 10) return null;
        return NumberLine().Matches(text).FirstOrDefault(m => m.Index >= from && m.Index < to && int.Parse(m.Groups["n"].Value) is var v && v > n && v <= n + 10)?.Index;
    }
    [GeneratedRegex(@"(?m)^[ \t]*(?<n>\d{1,4})[A-Z]{0,2}\.\s*(?:[A-Z(\[\u201c""]|\z)")] private static partial Regex NumberLine();

    /// The words left out, page after page, with the way back to each page.
    sealed class Left
    {
        readonly System.Text.StringBuilder _b = new(); readonly List<(int At, int Page, int Start, int Length)> _from = [];
        public string Text => _b.ToString();
        public void Add(int page, int start, string text)
        {
            if (text.Length == 0) return;
            if (_b.Length > 0) _b.Append('\n');
            _from.Add((_b.Length, page, start, text.Length)); _b.Append(text);
        }
        /// Empty when any page may not be quoted: part of a condition would mislead.
        public IReadOnlyList<PagePart> Parts(DocumentRecord d, int a, int b)
        {
            var r = new List<PagePart>();
            foreach (var x in _from)
            {
                int s = Math.Max(a, x.At) - x.At, e = Math.Min(b, x.At + x.Length) - x.At;
                if (s >= e) continue;
                var text = d.Pages[x.Page].Text; s += x.Start; e += x.Start;
                while (s < e && char.IsWhiteSpace(text[s])) s++;
                while (e > s && char.IsWhiteSpace(text[e - 1])) e--;
                if (s >= e) continue;
                if (d.RestrictedPages.ContainsKey(x.Page)) return [];
                r.Add(new(x.Page, s, e, text[s..e]));
            }
            return r;
        }
    }

    static bool Broken(string before)
    {
        int i = before.Length - 1;
        while (i > 0 && (char.IsWhiteSpace(before[i]) || before[i] is '"' or '\u201D' or ')' or ']' or '\'' or '\u2019')) i--;
        return i >= 0 && before[i] is not ('.' or '?' or '!' ) || i >= 0 && before[i] == '.' && Short().IsMatch(before[Math.Max(0, i - 12)..i]);
    }
    /// Just after the full stop that ends the sentence at `from`; -1 when none is found.
    static int SentenceEnd(string t, int from)
    {
        for (int i = from; i < t.Length; i++)
            if (t[i] is '.' or '?' or '!' && (i + 1 == t.Length || char.IsWhiteSpace(t[i + 1]) || t[i + 1] is '"' or '\u201D' or ']')
                && !(t[i] == '.' && Short().IsMatch(t[Math.Max(0, i - 12)..i])))
                return i + 1 < t.Length && t[i + 1] is '"' or '\u201D' or ']' ? i + 2 : i + 1;
        return -1;
    }
    /// Sentences, and what opens a line as a sub-section, proviso, exception or explanation. A lettered list stays with its sentence.
    static IEnumerable<(int A, int B)> Sentences(string t, int from)
    {
        int a = from;
        while (a < t.Length)
        {
            int b = SentenceEnd(t, a); if (b < 0) b = t.Length;
            if (Opens().Match(t, Math.Min(a + 3, t.Length)) is { Success: true } m && m.Index < b) b = m.Index;
            int s = a, e = b; while (s < e && char.IsWhiteSpace(t[s])) s++; while (e > s && char.IsWhiteSpace(t[e - 1])) e--;
            if (e - s >= 12) yield return (s, e);
            a = Math.Max(b, a + 1);
        }
    }

    /// The words of legal drafting that limit a rule. General on purpose: a sentence these miss is still behind the link to the whole provision.
    [GeneratedRegex(@"\bprovided\s+(?:that|further|also|always)\b|\bprovided,\s+however\b|\bexcept(?:ion|ing)?\b|\bunless\b|\bnotwithstanding\b|\bsubject\s+to\s+(?:the\s+(?:provisions|condition|approval|sanction|prior)|such|any|sub-|section|rule|para)|\b(?:shall|will|may)\s+not\b|\bonly\s+(?:if|when|after|with|where)\b|\bno\s+(?:person|officer|appeal|such|suit|trial|court|sentence|order)\b|\bnot\s+(?:later|earlier|less|more)\s+than\b|\bin\s+(?:computing|reckoning|calculating)\b|\bexclud(?:e|ed|es|ing)\b|\bshall\s+be\s+(?:disregarded|deemed)\b|\bsave\s+(?:as|in|that|where)\b|\botherwise\s+than\b|\bif\s+(?:he|she|it|they|the|any|such|no)\b", RegexOptions.IgnoreCase)]
    private static partial Regex ConditionWords();
    [GeneratedRegex(@"\b(?:within|beyond|up\s*to|at\s+least|not\s+(?:later|earlier|less|more)\s+than|after\s+(?:the\s+)?expir(?:y|ation)\s+of|before\s+the\s+expir(?:y|ation)\s+of|exceed(?:s|ing)?|for\s+a\s+period\s+of)\s+(?:a\s+(?:period|term)\s+of\s+)?(?:[\w()-]+\s+){1,5}?(?:hours?|days?|weeks?|months?|years?)\b", RegexOptions.IgnoreCase)]
    private static partial Regex TimeLimit();
    [GeneratedRegex(@"(?m)^[ \t]*(?:\(\d{1,2}[A-Z]?\)|Provided\b|Explanation\b|Exceptions?\b|Illustrations?\b|Note\b)")] private static partial Regex Opens();
    [GeneratedRegex(@"(?:^|[\s(])(?:Nos?|Rs|w\.e\.f|e\.g|i\.e|viz|ss?|cl|paras?|art|Govt|Dr|Mr|Mrs|Lt|Col|Gen|Maj|Capt|Brig|vs?|[A-Z]|\(?\d{1,3})$", RegexOptions.IgnoreCase)] private static partial Regex Short();
    [GeneratedRegex(@"(?m)^[ \t]*\d{1,3}\.?\s*(?:Subs\b|Ins\b|Omitted\s+by|Added\s+by|Rep\b|The\s+words?\b|Cl\b|Clause\s+\([a-z]\)\s+(?:omitted|ins|subs))")] private static partial Regex Footnote();
}
