// The rest of the provision that a quoted passage stops inside, to be opened under it. A passage is stored in pieces, so a quotation can
// stop before the proviso, exception or time limit printed later. Nothing is picked out of the rest: two readers found that limits chosen by
// drafting words and printed with the passage misled as often as their absence (24 December 2026, blind reading of PR 198).
// Every part is an exact slice of one held page. Words under the wrong provision's name are worse than words left out: a line that opens
// with any provision-like number ends the provision, and a number out of order means the numbering was misread and nothing is given.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Core.Statutes;

/// An exact slice of one held page.
public sealed record PagePart(int Page, int Start, int End, string Text);
/// All that follows the quotation in its provision, in printed order. More: the provision may go on after these words.
public sealed record ProvisionRest(IReadOnlyList<PagePart> Parts, bool More);

public static partial class ProvisionRemainder
{
    public const int RestChars = 6000;

    /// After a quotation from an Act, Rules or Regulations ending at `end` on `page`, inside provision `u`. Null when the provision ends there,
    /// or when its numbering cannot be trusted.
    public static ProvisionRest? After(DocumentRecord d, ProvisionUnit u, int page, int end)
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
        if (OtherHeading(d, seg, sp, at, notes, ref note)) return null;
        var left = new Left();
        for (int i = 0; i < seg.PageNumbers.Count; i++)
        {
            int n = seg.PageNumbers[i], open = seg.PageOffsets[i];
            if (last && n > page) break;
            if (!d.Pages.TryGetValue(n, out var pt)) continue;
            int a = Math.Max(at, open) - open, b = Math.Min(sp.NotesStart - open, pt.Text.Length);
            if (a >= b) continue;
            int first = Math.Max(sp.Start, open) - open;           // the quotation ends in the footnotes of its page: the provision goes on overleaf
            if (first < a && NoteAt(pt.Text, first, a) >= 0) continue;
            if (NoteAt(pt.Text, a, b) is >= 0 and var f) b = f;
            if (a == 0) a = PastHead(d, pt.Text);
            if (b == pt.Text.Length && PageFoot().Match(pt.Text) is { Success: true } foot && foot.Index >= a) b = foot.Index;
            if (a >= b) continue;
            int stop = -1;
            foreach (Match m in Numbers(d, pt.Text))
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
        return Of(d, left, ended);
    }
    /// Whether another provision's heading, or another paper, may stand between the start of this provision and the end of the quotation: the splitter then
    /// put two provisions under one number, and what follows belongs to the second. Its own notes 1, 2, 3 and amendment footnotes do not count.
    /// `note`: the number its next note would have after the quotation.
    static bool OtherHeading(DocumentRecord d, SegmentedDocument seg, ProvisionSpan sp, int at, bool notes, ref int note)
    {
        for (int i = 0; i < seg.PageNumbers.Count; i++)
        {
            int open = seg.PageOffsets[i];
            if (!d.Pages.TryGetValue(seg.PageNumbers[i], out var pt)) continue;
            int a = Math.Max(sp.Start, open) - open, b = Math.Min(at - open, pt.Text.Length);
            if (a >= b) continue;
            if (NewPaper().IsMatch(pt.Text[a..b])) return true;      // another paper bound after it: a letter, a form, a schedule
            if (NoteAt(pt.Text, a, b) is >= 0 and var f) b = f;
            foreach (Match m in Numbers(d, pt.Text))
            {
                if (m.Index < a || m.Index >= b || m.Index <= sp.Start - open) continue;      // the last: its own heading
                int x = int.Parse(m.Groups["n"].Value);
                if (notes && x == note) { note++; continue; }
                return true;
            }
        }
        return false;
    }
    /// Lines that may open a provision: "16." with words after it, or 16 alone on its line with words on the next. A bare number at the head
    /// of a page is the page's own.
    static IEnumerable<Match> Numbers(DocumentRecord d, string text)
    {
        int head = PastHead(d, text);
        return NumberLine().Matches(text).Where(m => !m.Groups["bare"].Success || m.Index >= head);
    }
    /// Where the page's amendment footnotes open between `a` and `b`; -1 when they do not. "3. The words ... shall be omitted" is a section of an
    /// amending Act: it orders the change, where a footnote reports it.
    static int NoteAt(string text, int a, int b)
    {
        for (var m = Footnote().Match(text, a, b - a); m.Success; m = m.NextMatch())
        {
            int e = text.IndexOf('\n', m.Index + m.Length); e = e < 0 ? text.Length : Math.Min(text.Length, e + 200);
            if (!Orders().IsMatch(text[m.Index..e])) return m.Index;
        }
        return -1;
    }
    [GeneratedRegex(@"\A[^.]*\.?[^.]*\bshall\s+be\s+(?:omitted|substituted|inserted|added)\b")] private static partial Regex Orders();
    static int Leading(string number) => int.TryParse(Regex.Match(number, @"^\d+").Value, out int n) ? n : -1;

    static ProvisionRest? Of(DocumentRecord d, Left left, bool ended)
    {
        string t = left.Text; int stop = NextPart().Match(t) is { Success: true } part ? part.Index : t.Length;
        while (true)
        {   // the title of the next group of provisions, printed in capitals, is not this provision's. Words in capitals that end as a sentence
            // does stay; and since a line without a full stop can still be the provision's own, leaving one out is never said to be the end.
            while (stop > 0 && char.IsWhiteSpace(t[stop - 1])) stop--;
            int line = stop == 0 ? 0 : t.LastIndexOf('\n', stop - 1) + 1; var last = t[line..stop];
            if (stop == 0 || last.Count(char.IsLetter) < 4 || last.Any(char.IsLower) || last.TrimEnd()[^1] is '.' or ';' or ':' or ',') break;
            stop = line; ended = false;
        }
        t = t[..stop];
        if (t.Count(char.IsLetterOrDigit) <= 25) return null;
        int close = t.Length;
        if (close > RestChars) { close = t.LastIndexOfAny(['.', ';', ':'], RestChars - 1, RestChars) + 1; if (close == 0) close = RestChars; }
        return new(left.Parts(d, 0, close), !ended || close < t.Length);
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
        foreach (var (_, end, line) in Lines(text).Take(8)) { if (line.Length > 0 && !line.All(char.IsDigit) && !PageFoot().IsMatch(line) && !running.Contains(line)) break; at = end; }
        return at;
    }
    /// A line that opens with a number as a provision does; scans read the full stop as a comma or lose it, or put
    /// the heading on the next line. An inserted section opens with its footnote number: "1[19A."
    [GeneratedRegex(@"(?m)^[ \t]*(?:\d{0,2}\[)?(?<n>\d{1,4})[A-Z]{0,2}[ \t]*[.,:]\s*(?:[A-Z(\[\u201c\u2018""_\u2014-]|\d{1,4}[ \t]*[.,]|\z)|^[ \t]*(?<n>\d{1,4})[A-Z]{0,2}(?<bare>[ \t]*\r?\n)\s*[A-Z(\[\u201c\u2018""]|^[ \t]*(?<n>\d{1,4})[A-Z]{0,2}[ \t]+[A-Z][^\n]{2,120}?[\u2013\u2014]")] private static partial Regex NumberLine();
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

    [GeneratedRegex(@"(?m)^[ \t]*\d{1,3}\.?\s*(?:Subs\b|Ins\b|Omitted\s+by|Added\s+by|Rep\b|The\s+words?\b|Cl\b|Clause\s+\([a-z]\)\s+(?:omitted|ins|subs))")] private static partial Regex Footnote();
}
