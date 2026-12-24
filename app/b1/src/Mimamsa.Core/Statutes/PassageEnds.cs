// What a quoted passage leaves out. A passage is stored in pieces, so a quotation can stop in the middle of a sentence or before the
// proviso, exception or time limit printed later in the same provision. This finds those words in the held page text: it finishes the
// sentence, shows the later sentences that limit the rule within a fixed length, and gives the rest of the provision to be opened.
// It adds words after a passage and never chooses, moves or removes one. Every part is an exact slice of one held page.
// Words under the wrong provision's name are worse than words left out: a line that opens with any provision-like number ends the
// provision, and a number out of order means the numbering was misread and nothing is added.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Core.Statutes;

/// An exact slice of one held page.
public sealed record PagePart(int Page, int Start, int End, string Text);
/// Completes: words that follow the quotation directly. Whole: with them the provision is shown to its end. Conditions: later sentences that
/// limit the rule, in printed order. Rest: all that follows Completes, with RestMore when the provision may go on after it. TimeLimits: as
/// printed in Rest and not already shown, never from wording withheld from quotation. Cut: Completes stops inside a long sentence.
public sealed record PassageEnd(IReadOnlyList<PagePart> Completes, bool Whole, bool Cut, IReadOnlyList<IReadOnlyList<PagePart>> Conditions,
                                IReadOnlyList<PagePart> Rest, bool RestMore, IReadOnlyList<string> TimeLimits);

public static partial class PassageEnds
{
    /// Characters shown with a passage: the end of its sentence, one later limit of up to LimitChars, and more only while all of them fit in
    /// ShownChars. The rest is opened, up to RestChars.
    public const int SentenceChars = 300, LimitChars = 500, ShownChars = 250, RestChars = 6000;

    /// After a quotation from an Act, Rules or Regulations ending at `end` on `page`, inside provision `u`. Null when the provision ends there,
    /// or when its numbering cannot be trusted.
    public static PassageEnd? OfProvision(DocumentRecord d, ProvisionUnit u, int page, int end)
    {
        if (!d.QuotingPermitted) return null;
        var seg = ProvisionDossier.Segmented(d);
        int k = seg.Provisions.ToList().FindIndex(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage);
        int at = seg.Global(page, end);
        if (k < 0 || at < seg.Provisions[k].Start || at >= seg.Provisions[k].NotesStart) return null;
        var sp = seg.Provisions[k]; bool last = k + 1 == seg.Provisions.Count, ended = !last; int own = Leading(u.Number);
        if (!last && Leading(seg.Provisions[k + 1].Number) is var after && after != own && after != own + 1) ended = false;
        if (last && page != sp.StartPage) return null;      // nothing marks where the last provision ends: forms and other papers follow it
        bool notes = ended; int note = 1;                   // numbered notes 1, 2, 3 inside a provision that its own next number follows
        var left = new Left();
        for (int i = 0; i < seg.PageNumbers.Count; i++)
        {
            int n = seg.PageNumbers[i], open = seg.PageOffsets[i];
            if (last && n > page) break;
            if (!d.Pages.TryGetValue(n, out var pt)) continue;
            int a = Math.Max(at, open) - open, b = Math.Min(sp.NotesStart - open, pt.Text.Length);
            if (a >= b) continue;
            if (Footnote().Match(pt.Text, a, b - a) is { Success: true } f) b = f.Index;
            if (a == 0) a = PastHead(d, pt.Text);
            if (b == pt.Text.Length && PageFoot().Match(pt.Text) is { Success: true } foot && foot.Index >= a) b = foot.Index;
            if (a >= b) continue;
            int stop = -1;
            foreach (Match m in NumberLine().Matches(pt.Text))
            {
                if (m.Index < a || m.Index >= b) continue;
                int x = int.Parse(m.Groups["n"].Value);
                if (notes && x == note && x != own + 1) { note++; continue; }
                if (x >= 10 && x < own) return null;        // 45 before 16: the number read for this provision is wrong
                stop = m.Index; ended = x == own + 1; break;
            }
            if (NewPaper().Match(pt.Text, a, b - a) is { Success: true } paper && (stop < 0 || paper.Index < stop)) (stop, ended) = (paper.Index, false);
            if (stop >= 0) b = stop;
            if (a < b && d.RestrictedPages.ContainsKey(n)) { ended = false; break; }
            if (a < b) left.Add(n, a, pt.Text[a..b]);
            if (stop >= 0) break;
        }
        return Of(d, left, d.Pages[page].Text[..end], ended);
    }
    /// Most that the added words may lengthen a list of passages, as a share of its own length.
    public const double ListShare = 0.10;

    /// The ends that may be shown in a list of `chars` characters. Provisos, exceptions, prohibitions and time limits get the room
    /// first, in the order of the list; then weaker limits; then the shortest of the others. What does
    /// not fit moves to the rest, which is opened. Null where nothing is left to show or open.
    public static PassageEnd?[] Fit(IReadOnlyList<(DocumentRecord D, PassageEnd? End)> ends, int chars)
    {
        static int Size(IReadOnlyList<PagePart> p) => p.Sum(x => x.Text.Length);
        static int Rank(PassageEnd e, IReadOnlyList<PagePart> p)
        {
            string t = string.Join(' ', p.Select(x => x.Text));
            return !e.Whole && e.Rest.Count == 0 ? 2 : Strong(t) ? 0 : Limits(t) ? 1 : 2;      // the end of a judgment's sentence is no limit of a provision
        }
        double room = chars * ListShare; var kept = new HashSet<IReadOnlyList<PagePart>>(ReferenceEqualityComparer.Instance);
        var items = ends.SelectMany((x, i) => (x.End?.Conditions.Prepend(x.End.Completes) ?? []).Where(p => p.Count > 0).Select(p => (Of: i, P: p, Rank: Rank(x.End!, p), Size: Size(p))));
        foreach (var x in items.OrderBy(x => x.Rank).ThenBy(x => x.Rank == 2 ? 0 : x.Of).ThenBy(x => x.Size)) if (x.Size <= room) { kept.Add(x.P); room -= x.Size; }
        return ends.Select(x =>
        {
            if (x.End is not { } e) return null;
            bool finish = e.Completes.Count == 0 || kept.Contains(e.Completes);
            if (!finish && e.Rest.Count == 0 && !e.Whole) return null;       // a judgment: the page itself is one step away
            var dropped = e.Conditions.Where(c => !kept.Contains(c)).Concat(finish ? [] : [e.Completes]).ToList();
            var rest = finish ? e.Rest : Joined(x.D, e.Completes, e.Rest);
            return e with { Completes = finish ? e.Completes : [], Whole = e.Whole && finish, Cut = e.Cut && finish, Conditions = e.Conditions.Where(kept.Contains).ToList(), Rest = rest,
                            TimeLimits = Named(x.D, dropped).Concat(e.TimeLimits).Distinct(StringComparer.OrdinalIgnoreCase).ToList() };
        }).ToArray();
    }
    static IReadOnlyList<PagePart> Joined(DocumentRecord d, IReadOnlyList<PagePart> a, IReadOnlyList<PagePart> b) =>
        a.Count == 0 || b.Count == 0 || a[^1].Page != b[0].Page ? [.. a, .. b]
            : [.. a.Take(a.Count - 1), new(b[0].Page, a[^1].Start, b[0].End, d.Pages[b[0].Page].Text[a[^1].Start..b[0].End]), .. b.Skip(1)];
    /// The time limits printed in these words, never from wording withheld from quotation.
    static List<string> Named(DocumentRecord d, IEnumerable<IReadOnlyList<PagePart>> parts) =>
        parts.Select(p => string.Join('\n', p.Select(x => d.QuoteText(x.Page, x.Text, x.Start)))).SelectMany(t => TimeLimit().Matches(t).Where(m => !Cells(Around(t, m.Index, m.Index + m.Length))).Select(m => Regex.Replace(m.Value, @"\s+", " ")))
             .Distinct(StringComparer.OrdinalIgnoreCase).ToList();
    static int Leading(string number) => int.TryParse(Regex.Match(number, @"^\d+").Value, out int n) ? n : -1;

    /// After a quotation from any other document: the end of a broken sentence, on the same page only. Null when none is broken or its end is not found.
    public static PassageEnd? OfSentence(DocumentRecord d, int page, int end)
    {
        if (!d.QuotingPermitted || !d.Pages.TryGetValue(page, out var pt) || end >= pt.Text.Length || !Broken(pt.Text[..end])) return null;
        var left = new Left(); left.Add(page, end, pt.Text[end..]);
        int stop = SentenceEnd(left.Text, 0);
        return stop < 0 || stop > SentenceChars || left.Parts(d, 0, stop) is not { Count: > 0 } p ? null : new(p, false, false, [], [], false, []);
    }

    static PassageEnd? Of(DocumentRecord d, Left left, string before, bool ended)
    {
        string t = left.Text; int stop = NextPart().Match(t) is { Success: true } part ? part.Index : t.Length;
        while (true)
        {   // the title of the next chapter or part, printed in capitals, is not this provision's
            while (stop > 0 && char.IsWhiteSpace(t[stop - 1])) stop--;
            int line = stop == 0 ? 0 : t.LastIndexOf('\n', stop - 1) + 1; var last = t[line..stop];
            if (stop == 0 || last.Count(char.IsLetter) < 4 || last.Any(char.IsLower)) break;
            stop = line;
        }
        t = t[..stop];
        if (t.Count(char.IsLetterOrDigit) <= 25) return null;
        if (ended && t.Length <= SentenceChars) return new(left.Parts(d, 0, stop), true, false, [], [], false, []);
        int from = 0; IReadOnlyList<PagePart> completes = []; bool cut = false;
        if (Broken(before))
        {
            int s = SentenceEnd(t, 0);
            if (s < 0 || s > SentenceChars) (s, cut) = (t.LastIndexOfAny([';', ':'], Math.Min(t.Length, SentenceChars) - 1) + 1, true);   // a long list: its items that fit
            if (s > 0) (completes, from) = (left.Parts(d, 0, s), s);
        }
        // provisos, exceptions, prohibitions and time limits before weaker wording, then the shortest; shown in printed order
        var limits = Sentences(t, from).Where(x => Limits(t[x.A..x.B]) && !Cells(t[x.A..x.B])).OrderBy(x => Strong(t[x.A..x.B]) ? 0 : 1).ThenBy(x => x.B - x.A).ToList();
        var shown = new List<(int A, int B)>(); int used = 0; bool have = from > 0 && Strong(t[..from]);
        foreach (var x in limits)
            if (x.B - x.A <= LimitChars && (shown.Count == 0 && !have || from + used + (x.B - x.A) <= ShownChars)) { shown.Add(x); used += x.B - x.A; }
        shown.Sort();
        int close = t.Length;
        if (close - from > RestChars) { close = t.LastIndexOfAny(['.', ';', ':'], from + RestChars - 1, RestChars) + 1; if (close <= from) close = from + RestChars; }
        var rest = left.Parts(d, from, close); var named = Named(d, Sentences(t, from).Where(x => !shown.Contains(x)).Select(x => left.Parts(d, x.A, x.B)));
        return new(completes, false, cut && completes.Count > 0, shown.Select(x => left.Parts(d, x.A, x.B)).ToList(), rest, !ended || close < t.Length, named);
    }
    /// Three or more very short lines are the cells of a table: read alone they do not say whose power or limit it is.
    static bool Cells(string s) => s.Split('\n').Select(l => l.Trim().Length).Where(n => n > 0).ToList() is { Count: >= 3 } n && n.Average() < 20;
    /// The lines the words stand on, with the line before and the line after.
    static string Around(string t, int a, int b)
    {
        for (int k = 0; k < 2 && a > 0; k++) a = t.LastIndexOf('\n', a - 1) is var i and >= 0 ? i : 0;
        for (int k = 0; k < 2 && b < t.Length; k++) b = t.IndexOf('\n', Math.Min(b + 1, t.Length)) is var i and >= 0 ? i : t.Length;
        return t[a..b];
    }
    static bool Strong(string s) => StrongWords().IsMatch(s) || TimeLimit().IsMatch(s);
    static bool Limits(string s) => Strong(s) || WeakWords().IsMatch(s);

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
        foreach (var (_, end, line) in Lines(text).Take(8)) { if (line.Length > 0 && !line.All(char.IsDigit) && !PageFoot().IsMatch(line) && !running.Contains(line)) break; at = end; }
        return at;
    }
    /// A line that opens with a number as a provision does; scans read the full stop as a comma, or put the heading on the next line.
    [GeneratedRegex(@"(?m)^[ \t]*(?<n>\d{1,4})[A-Z]{0,2}[ \t]*[.,]\s*(?:[A-Z(\[\u201c\u2018""_\u2014-]|\d{1,4}[ \t]*[.,]|\z)")] private static partial Regex NumberLine();
    /// The opening of another paper bound in the same file.
    [GeneratedRegex(@"(?m)^[ \t]*(?:GOVERNMENT OF INDIA|MINISTRY OF|ANNEXURE|APPENDIX|(?:THE )?(?:[A-Z]+ )?SCHEDULE|FORMS?\b|To[ \t]*,?[ \t]*\r?$|Copy to)")] private static partial Regex NewPaper();

    /// A printed page number between dashes at the foot or head of a page.
    [GeneratedRegex(@"(?m)^[ \t]*[-\u2013\u2014][ \t]*\d{1,4}[ \t]*[-\u2013\u2014]\s*\z")] private static partial Regex PageFoot();
    /// The number and title of the next chapter or part at the end of the text.
    [GeneratedRegex(@"(?m)^[ \t]*(?:CHAPTER|Chapter|PART|Part)[ \t]+(?:[IVXLC]+|\d{1,2})[A-Z]?\b[^\n.;]*(?:\s*\n[^\n.;]+){0,3}\s*\z")] private static partial Regex NextPart();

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
    [GeneratedRegex(@"\bprovided\s+(?:that|further|also|always)\b|\bprovided,\s+however\b|\bexcept(?:ion|ing)?\b|\bunless\b|\bnotwithstanding\b|\bsubject\s+to\s+(?:the\s+(?:provisions|condition|approval|sanction|prior)|such|any|sub-|section|rule|para)|\b(?:shall|will|may)\s+not\b|\bonly\s+(?:if|when|after|with|where)\b|\bno\s+(?:person|officer|appeal|such|suit|trial|court|sentence|order)\b|\bnot\s+(?:later|earlier|less|more)\s+than\b", RegexOptions.IgnoreCase)]
    private static partial Regex StrongWords();
    [GeneratedRegex(@"\bin\s+(?:computing|reckoning|calculating)\b|\bexclud(?:e|ed|es|ing)\b|\bshall\s+be\s+(?:disregarded|deemed)\b|\bsave\s+(?:as|in|that|where)\b|\botherwise\s+than\b|\bif\s+(?:he|she|it|they|the|no)\b", RegexOptions.IgnoreCase)] private static partial Regex WeakWords();
    [GeneratedRegex(@"\b(?:within|beyond|up\s*to|at\s+least|not\s+(?:later|earlier|less|more)\s+than|after\s+(?:the\s+)?expir(?:y|ation)\s+of|before\s+the\s+expir(?:y|ation)\s+of|exceed(?:s|ing)?|for\s+a\s+period\s+of)\s+(?:a\s+(?:period|term)\s+of\s+)?(?:[\w()-]+\s+){1,5}?(?:hours?|days?|weeks?|months?|years?)\b", RegexOptions.IgnoreCase)]
    private static partial Regex TimeLimit();
    [GeneratedRegex(@"(?m)^[ \t]*(?:\(\d{1,2}[A-Z]?\)|Provided\b|Explanation\b|Exceptions?\b|Illustrations?\b|Note\b)")] private static partial Regex Opens();
    [GeneratedRegex(@"(?:^|[\s(])(?:Nos?|Rs|w\.e\.f|e\.g|i\.e|viz|ss?|cl|paras?|art|Govt|Dr|Mr|Mrs|Lt|Col|Gen|Maj|Capt|Brig|vs?|[A-Z]|\(?\d{1,3})$", RegexOptions.IgnoreCase)] private static partial Regex Short();
    [GeneratedRegex(@"(?m)^[ \t]*\d{1,3}\.?\s*(?:Subs\b|Ins\b|Omitted\s+by|Added\s+by|Rep\b|The\s+words?\b|Cl\b|Clause\s+\([a-z]\)\s+(?:omitted|ins|subs))")] private static partial Regex Footnote();
}
