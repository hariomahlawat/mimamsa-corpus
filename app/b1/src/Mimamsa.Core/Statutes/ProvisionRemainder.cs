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
        if (!d.QuotingPermitted || Misread(d, u)) return null;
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
                if (notes && x == note && m.Groups["s"].Length == 0) { note++; continue; }      // the next provision was read further on: "2." here is a note, even in provision 1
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
    /// Whether the words from `start` to `end` lie wholly inside provision `u`. A passage whose number stands just above the shown words, or
    /// that also touches the provision before, is placed by this and not by its number.
    public static bool Holds(DocumentRecord d, ProvisionUnit u, int startPage, int start, int endPage, int end)
    {
        var seg = ProvisionDossier.Segmented(d);
        return seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage) is { } p
            && seg.Global(startPage, start) >= p.Start && seg.Global(endPage, end) <= p.NotesStart;
    }
    /// Whether another provision's heading, or another paper, may stand between the start of this provision and the end of the quotation: the splitter then
    /// put two provisions under one number, and what follows belongs to the second. Its own notes 1, 2, 3 and amendment footnotes do not count.
    /// `note`: the number its next note would have after the quotation.
    static bool OtherHeading(DocumentRecord d, SegmentedDocument seg, ProvisionSpan sp, int at, bool notes, ref int note)
    {
        if (PaperBefore(d, seg, sp, at)) return true;
        for (int i = 0; i < seg.PageNumbers.Count; i++)
        {
            int open = seg.PageOffsets[i];
            if (!d.Pages.TryGetValue(seg.PageNumbers[i], out var pt)) continue;
            int a = Math.Max(sp.Start, open) - open, b = Math.Min(at - open, pt.Text.Length);
            if (a >= b) continue;
            if (NoteAt(pt.Text, a, b) is >= 0 and var f) b = f;
            foreach (Match m in Numbers(d, pt.Text))
            {
                if (m.Index < a || m.Index >= b || m.Index <= sp.Start - open) continue;      // the last: its own heading
                int x = int.Parse(m.Groups["n"].Value);
                if (notes && x == note && m.Groups["s"].Length == 0) { note++; continue; }
                return true;
            }
        }
        return false;
    }
    /// Whether the words at `at` on `page` stand after the heading of a provision that the split passed over: a number missing between this
    /// provision's and the next one found (19, then 21) opens a line before them, or another paper does. They are then not this provision's words, whatever its span says.
    public static bool PastMissedHeading(DocumentRecord d, ProvisionUnit u, int page, int at)
    {
        var seg = ProvisionDossier.Segmented(d);
        int k = seg.Provisions.ToList().FindIndex(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage);
        if (k < 0) return false;
        if (Misread(d, u)) return true;
        int before = seg.Global(page, at);
        return PaperBefore(d, seg, seg.Provisions[k], before) || k + 1 < seg.Provisions.Count && Missed(d, seg, k, before).Any();
    }
    /// Whether a letter, a form or a schedule bound after the provision opens before `before`.
    static bool PaperBefore(DocumentRecord d, SegmentedDocument seg, ProvisionSpan sp, int before)
    {
        for (int i = 0; i < seg.PageNumbers.Count; i++)
        {
            int open = seg.PageOffsets[i];
            if (!d.Pages.TryGetValue(seg.PageNumbers[i], out var pt)) continue;
            int a = Math.Max(sp.Start, open) - open, b = Math.Min(before - open, pt.Text.Length);
            if (a < b && NewPaper().IsMatch(pt.Text[a..b])) return true;
        }
        return false;
    }
    /// The numbers the split passed over inside provision `k`, with where each stands, up to `before`.
    public static IEnumerable<(string Number, int Page, int Start)> Missed(DocumentRecord d, SegmentedDocument seg, int k, int before)
    {
        var sp = seg.Provisions[k]; int own = Leading(sp.Number), next = Leading(seg.Provisions[k + 1].Number);
        for (int i = 0; i < seg.PageNumbers.Count && next > own + 1; i++)
        {
            int open = seg.PageOffsets[i];
            if (!d.Pages.TryGetValue(seg.PageNumbers[i], out var pt) || ListPages(d).Contains(seg.PageNumbers[i])) continue;
            int a = Math.Max(sp.Start, open) - open, b = Math.Min(Math.Min(before, sp.NotesStart) - open, pt.Text.Length);
            if (a >= b) continue;
            if (NoteAt(pt.Text, a, b) is >= 0 and var f) b = f;      // "2. Subs. by Act ..." at the foot of a page is not rule 2
            foreach (Match m in Numbers(d, pt.Text).Concat(DashedNumber().Matches(pt.Text)).OrderBy(m => m.Index))
                if (m.Index >= a && m.Index < b && int.Parse(m.Groups["n"].Value) is var x && (x == own + 1 || x > own && x < Math.Max(next, own + 10) && HeadedAt(pt.Text, m)))
                {
                    var letter = m.Groups["s"].Value;      // 19A is not 19, which may still follow
                    if (letter.Length == 0) own = x;
                    yield return (x + letter, seg.PageNumbers[i], m.Index);
                }
        }
    }
    /// "868. Handing and Taking Over. —": a heading printed as the provisions' own are. Only such a one is taken when numbers before it are missing too, or when it is misprinted a little too high (868 for 866).
    static bool HeadedAt(string text, Match m)
    {
        int from = m.Index + m.Length, to = Math.Min(text.Length, from + 120), para = text.IndexOf("\n\n", from, to - from, StringComparison.Ordinal);
        return HeadingEnd().IsMatch(text.AsSpan(from, (para < 0 ? to : para) - from));
    }
    /// "217- Reservists": the full stop read as a dash. Taken only for the very next number.
    [GeneratedRegex(@"(?m)^[ \t]*(?<n>\d{1,4})(?<s>[A-Z]{0,2})[ \t]*[-\u2013\u2014][ \t]*(?=[A-Z][a-z])")] private static partial Regex DashedNumber();
    /// Said on a provision's own page when its text also holds the provisions after it, whose headings the split passed over.
    public static string? MissedNotice(DocumentRecord d, ProvisionUnit u)
    {
        if (ListPages(d).Contains(u.StartPage))
            return $"These words are from a list of headings on page {u.StartPage}, such as a table of contents. The text of the provision itself was not separated when the document was read. Open the document and look for it there.";
        var seg = ProvisionDossier.Segmented(d);
        int k = seg.Provisions.ToList().FindIndex(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage);
        if (k < 0 || k + 1 >= seg.Provisions.Count || Missed(d, seg, k, int.MaxValue).ToList() is not { Count: > 0 } found) return null;
        var at = found.Count == 1 ? $"Number {found[0].Number} (page {found[0].Page}) was" : $"Numbers {found[0].Number} (page {found[0].Page}) to {found[^1].Number} (page {found[^1].Page}) were";
        return at + " not separated from this provision when the document was read. " + (found.Count == 1 ? "Its text" : "Their text") + " appears below as if it were part of this one. Check the number on the original page.";
    }
    /// The one page where a number the split passed over opens a line. Null when it was not passed over, or stands in more than one place.
    public static int? PageOfMissed(DocumentRecord d, string number)
    {
        var seg = ProvisionDossier.Segmented(d);
        var at = Enumerable.Range(0, Math.Max(0, seg.Provisions.Count - 1)).SelectMany(k => Missed(d, seg, k, int.MaxValue)).Where(m => m.Number.Equals(number, StringComparison.OrdinalIgnoreCase)).Take(2).ToList();
        return at.Count == 1 ? at[0].Page : null;
    }
    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<DocumentRecord, HashSet<int>> Lists = new();
    /// Pages that only list headings, as a table of contents does: ten or more numbers with a few words after each. A page of provisions has at
    /// least one long entry, or prints "Heading.\u2014" before the words of each.
    static HashSet<int> ListPages(DocumentRecord d) => Lists.GetValue(d, x => x.Pages.Where(p =>
    {
        var at = Entry().Matches(p.Value.Text).Select(m => m.Index).ToList();     // the figures of a table are not entries
        if (at.Count < 10) return false;
        int end = NewPaper().Match(p.Value.Text, at[^1]) is { Success: true } schedule ? schedule.Index : p.Value.Text.Length;      // a contents page goes on with its schedules
        var entries = at.Zip(at.Skip(1).Append(end), (a, b) => p.Value.Text[a..b]).ToList();
        if (entries.Count(e => HeadingThenWords().IsMatch(e)) * 2 > entries.Count) return false;
        var words = entries.Select(e => e.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Length).Order().ToList();
        return words[words.Count / 2] <= 13 && words[^1] <= 45;
    }).Select(p => p.Key).ToHashSet());
    [GeneratedRegex(@"(?m)^[ \t]*(?:\d{0,2}\[)?(?<n>\d{1,4})[A-Z]{0,2}[ \t]*[.,:]\s*[A-Z(\[]")] private static partial Regex Entry();
    [GeneratedRegex(@"\.[ \t]*[\u2013\u2014-]\s*[A-Z(\[\u201c""]")] private static partial Regex HeadingThenWords();
    /// The page whose list of headings names a number that is not separated anywhere in the document. Null when no list names it.
    public static int? PageOfListed(DocumentRecord d, string number) =>
        ListPages(d).Order().Where(p => NumberedLine().Matches(d.Pages[p].Text).Any(m => m.Groups["n"].Value.Equals(number, StringComparison.OrdinalIgnoreCase))).Select(p => (int?)p).FirstOrDefault();
    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<DocumentRecord, Dictionary<string, int>> Printed = new();
    /// The page on which a provision's heading is printed ("51. Grounds of opinion.\u2014"), read from the pages and not from the split. Null when no page
    /// or more than one prints it, or when its page does not fit the order of the others: an annexure numbers its own items from 1.
    /// Checked on the 50 held Acts, Rules and Regulations: the same page as the split for every provision that both find, but for one the split had wrong.
    public static int? PageOfPrinted(DocumentRecord d, string number) => Printed.GetValue(d, x =>
    {
        var at = new Dictionary<string, HashSet<int>>(StringComparer.OrdinalIgnoreCase);
        foreach (var (page, pt) in x.Pages)
        {
            if (ListPages(x).Contains(page)) continue;
            foreach (Match m in NumberedLine().Matches(pt.Text))
            {   // the heading ends in ".\u2014" within its own paragraph
                int from = m.Index + m.Length, to = Math.Min(pt.Text.Length, from + 300), para = pt.Text.IndexOf("\n\n", from, to - from, StringComparison.Ordinal);
                if (!HeadingEnd().IsMatch(pt.Text.AsSpan(from, (para < 0 ? to : para) - from))) continue;
                if (at.TryGetValue(m.Groups["n"].Value, out var on)) on.Add(page); else at[m.Groups["n"].Value] = [page];
            }
        }
        var one = at.Where(e => e.Value.Count == 1).Select(e => (Number: e.Key, Page: e.Value.First())).OrderBy(e => Leading(e.Number)).ThenBy(e => e.Number, StringComparer.OrdinalIgnoreCase).ToList();
        // the longest run of numbers whose pages never go back
        var run = new int[one.Count]; var before = new int[one.Count]; int best = -1;
        for (int i = 0; i < one.Count; i++)
        {
            (run[i], before[i]) = (1, -1);
            for (int j = 0; j < i; j++) if (one[j].Page <= one[i].Page && run[j] + 1 > run[i]) (run[i], before[i]) = (run[j] + 1, j);
            if (best < 0 || run[i] > run[best]) best = i;
        }
        var kept = new HashSet<int>(); for (int i = best; i >= 0; i = before[i]) kept.Add(i);
        if (kept.Count < 10) return [];      // this document does not print its headings so
        return one.Where((_, i) => kept.Contains(i)).ToDictionary(e => e.Number, e => e.Page, StringComparer.OrdinalIgnoreCase);
    }).TryGetValue(number, out int p) ? p : null;
    [GeneratedRegex(@"(?m)^[ \t]*(?:\d{0,2}\[)?(?<n>\d{1,4}[A-Z]{0,2})[ \t]*[.,:]\s*[A-Z(\[\u2018\u201c""]")] private static partial Regex NumberedLine();
    [GeneratedRegex(@"\.\]?[ \t]*(?:[\u2013\u2014]|--)")] private static partial Regex HeadingEnd();
    /// Whether `c` is another English copy of the document `doc`: its consolidated text or another print.
    public static bool IsCopyOf(DocumentRecord c, string doc) => c.DocId.StartsWith(doc + "-", StringComparison.Ordinal) && Legal.LegalIdentifierResolver.PrimaryRank(c) == 2
        && (c.DocId.Length == doc.Length + "-consolidated".Length && c.DocId.EndsWith("-consolidated", StringComparison.Ordinal) || c.DocId.Length == doc.Length + "-alt-".Length + 6 && c.DocId[doc.Length..].StartsWith("-alt-", StringComparison.Ordinal));
    /// Documents whose split lies mostly on their own contents pages, each with the held copy of the same instrument that divides properly.
    public static IReadOnlyDictionary<string, string> ReadableCopies(IReadOnlyList<DocumentRecord> docs)
    {
        var r = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var c in docs.Where(c => Legal.LegalIdentifierResolver.PrimaryRank(c) == 2 && ProvisionSegmenter.KindOf(c) is not null).OrderBy(c => c.DocId, StringComparer.Ordinal))
            if (docs.FirstOrDefault(d => IsCopyOf(c, d.DocId)) is { } d && !r.ContainsKey(d.DocId) && SplitFromContents(d) && ProvisionDossier.Segmented(c).Provisions.Count >= 10 && !SplitFromContents(c))
                r[d.DocId] = c.DocId;
        return r;
    }
    static bool SplitFromContents(DocumentRecord d) =>
        ListPages(d) is { Count: > 0 } lists && ProvisionDossier.Segmented(d).Provisions is var all && all.Count(x => lists.Contains(x.StartPage)) * 2 > all.Count;

    /// Where a provision's own words stand on the page it begins on, and, when they end on the next page, where. They end
    /// at the latest where the split passed over the next heading, or where another paper is bound in. Null when the split took other words for it.
    public static (int Start, int End, bool GoesOn, int? NextEnd)? OnItsPage(DocumentRecord d, ProvisionUnit u)
    {
        var seg = ProvisionDossier.Segmented(d); int i = seg.PageNumbers.ToList().IndexOf(u.StartPage);
        if (i < 0 || Misread(d, u) || seg.Provisions.FirstOrDefault(p => p.Number == u.Number && p.StartPage == u.StartPage) is not { } sp) return null;
        int at = seg.PageOffsets[i], leaf = i + 1 < seg.PageOffsets.Count ? seg.PageOffsets[i + 1] : seg.Text.Length;
        int after = i + 2 < seg.PageOffsets.Count ? seg.PageOffsets[i + 2] : seg.Text.Length;
        bool next = i + 1 < seg.PageNumbers.Count && seg.PageNumbers[i + 1] == u.StartPage + 1;
        int k = seg.Provisions.ToList().IndexOf(sp), end = sp.NotesStart;
        if (k + 1 < seg.Provisions.Count)
            foreach (var m in Missed(d, seg, k, int.MaxValue).Take(1)) end = Math.Min(end, seg.Global(m.Page, m.Start));
        for (int j = i; j < seg.PageNumbers.Count && seg.PageOffsets[j] < end; j++)
        {
            int open = seg.PageOffsets[j], a = Math.Max(sp.Start, open) - open;
            if (!d.Pages.TryGetValue(seg.PageNumbers[j], out var pt) || a >= pt.Text.Length) continue;
            if (NewPaper().Match(pt.Text, a) is { Success: true } paper) { end = Math.Min(end, open + paper.Index); break; }
        }
        if (end <= sp.Start) return null;
        return (sp.Start - at, Math.Min(end, leaf) - at, end > leaf, end > leaf && end < after && next ? end - leaf : null);
    }
    /// Whether the split took other words for the provision: a line of a table of contents (then also the rest of a document split mostly from
    /// one), or words on another page than the one that prints its heading.
    public static bool Misread(DocumentRecord d, ProvisionUnit u)
    {
        var lists = ListPages(d);
        return lists.Contains(u.StartPage) || PageOfPrinted(d, u.Number) is { } p && p != u.StartPage
            || SplitFromContents(d);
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
    [GeneratedRegex(@"(?m)^[ \t]*(?:\d{0,2}\[)?(?<n>\d{1,4})(?<s>[A-Z]{0,2})[ \t]*[.,:]\s*(?:[A-Z(\[\u201c\u2018""_\u2014-]|\d{1,4}[ \t]*[.,]|\z)|^[ \t]*(?<n>\d{1,4})(?<s>[A-Z]{0,2})(?<bare>[ \t]*\r?\n)\s*[A-Z(\[\u201c\u2018""]|^[ \t]*(?<n>\d{1,4})(?<s>[A-Z]{0,2})[ \t]+[A-Z][^\n]{2,120}?[\u2013\u2014]")] private static partial Regex NumberLine();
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

    [GeneratedRegex(@"(?m)^[ \t]*\d{1,3}\.?\s*(?:Subs\b|Ins\b|Omitted\s+by|Added\s+by|Rep\b|The\s+words?\b(?=[\s\S]{0,300}?\b(?:omitted|subs|substituted|ins|inserted|added|rep|repealed|replaced|deleted)\b)|Cl\b|Clause\s+\([a-z]\)\s+(?:omitted|ins|subs))")] private static partial Regex Footnote();
}
