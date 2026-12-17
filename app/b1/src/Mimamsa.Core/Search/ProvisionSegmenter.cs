// V3 S1/S3: deterministic split of a held Act, Rules or Regulations document into provision units (one per section,
// rule or regulation), read from the verified derived text. Nothing is normalised or inferred: the heading is the
// printed text, an omitted provision is the printed "[Heading.] Omitted by ..." line, and the printed NOTES block of a
// rule (India Code Army Rules) is kept in a separate Notes field, never in the provision text.
//
// Method (fixed before measurement):
//  1. Candidates: lines that begin "<n>." (optionally "<k>[<n>." for an inserted provision, or "<n> to <m>." for a
//     printed range) followed, on the same or the next line, by a heading. Compilation footnotes ("1. Subs. by ...")
//     are rejected.
//  2. Dash style (India Code Acts print "69. Civil offences.—Subject to ..."): when at least ten candidates carry an
//     em dash, a candidate is body text only if an em dash follows it before the next candidate (within 400 chars) or
//     it is a printed omission ("[...] Omitted by"); arrangement-list entries ("69. Civil offences.") are dropped.
//  3. Sequence: candidates are accepted in text order only if their number increases (letter suffixes sort after the
//     bare number) by at most MaxJump. The first accepted provision must be numbered 1 to 3.
//  4. Notes: after a line reading "NOTE" or "NOTES", a candidate numbered one more than the last note number is a
//     note, not a provision. (Known limit: for very low rule numbers a rule may be read as a note; the segmentation
//     report lists every number not found.)
//  5. Gazette style: an Act as first printed in the Gazette opens each section with its words ("4. (1) The Central ...")
//     and prints the heading in the margin, which the text layer places elsewhere. When the text carries Gazette page
//     heads and reading it this way finds more sections than steps 1 to 3, sections are taken in strict sequence from 1
//     and the heading is left empty: which marginal heading belongs to which section is not guessed.
// A unit's span runs to the next accepted provision. Units are display and retrieval aids, not legal records.
using System.Text;
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Search;

public sealed record ProvisionSpan(string Number, string Heading, bool Omitted, int Start, int End, int NotesStart, int StartPage)
{
    /// What must be said beside this text (held copy of unknown completeness, draft wording); null when nothing is known.
    public string? Caution { get; init; }
}

/// V3A: what the splitter saw, so that a document it could not split (or split only in part) is reported, never
/// silently treated as having no such provision. Candidates: numbered headings after the style filter. FirstNumber:
/// the first of them. SkippedForGap: headings dropped because the number jumped by more than MaxJump. Failure: null
/// when at least one provision was accepted, else "no_numbered_headings" or "first_number_not_1_to_3".
public sealed record SegmentationDiagnostics(int Candidates, int? FirstNumber, int Accepted, int SkippedForGap, string? LastNumber, string? Failure)
{
    /// Plain-language statement of the failure or of the incompleteness (null when neither applies).
    public string? Explain() => Failure switch
    {
        "no_numbered_headings" => "the automatic splitter found no numbered provision headings in this text",
        "first_number_not_1_to_3" => $"the first numbered heading found is {FirstNumber}; the automatic splitter accepts a text only when its first provision is numbered 1 to 3 (an excerpt or an interrupted compilation is not split)",
        "no_provision_accepted" => "the automatic splitter found numbered headings but could not accept them as a provision sequence",
        _ => SkippedForGap > 0 ? $"{SkippedForGap} numbered heading(s) were not split because the numbering jumped by more than {ProvisionSegmenter.MaxJump}; the split may be incomplete"
            : Candidates >= 2 * Accepted + 5 ? $"only {Accepted} of {Candidates} numbered headings were accepted as provisions; the split may be incomplete" : null,
    };
}

public sealed record SegmentedDocument(string Text, IReadOnlyList<int> PageOffsets, IReadOnlyList<int> PageNumbers, IReadOnlyList<ProvisionSpan> Provisions)
{
    public SegmentationDiagnostics Diagnostics { get; init; } = new(0, null, 0, 0, null, null);
    /// The section headings are printed in the margin and are not attached to their sections here.
    public bool MarginHeadings { get; init; }
    /// Paragraph numbers of a Regulations volume that the held copy prints with no text.
    public IReadOnlyList<int> Blank { get; init; } = [];
    /// Section numbers that could not be read in such a print.
    public IReadOnlyList<string> Unread { get; init; } = [];

    /// Global character offset of a page-relative offset.
    public int Global(int page, int charOffset)
    {
        int i = BinarySearchPage(page);
        return i < 0 ? -1 : PageOffsets[i] + charOffset;
    }

    int BinarySearchPage(int page)
    {
        for (int i = 0; i < PageNumbers.Count; i++) if (PageNumbers[i] == page) return i;
        return -1;
    }

    /// Indexes of provisions overlapping [start, end), in document order.
    public IEnumerable<int> Overlapping(int start, int end)
    {
        for (int i = 0; i < Provisions.Count; i++)
        {
            var p = Provisions[i];
            if (p.Start < end && start < p.End) yield return i;
            else if (p.Start >= end) yield break;
        }
    }

    public string ProvisionText(ProvisionSpan p) => Text[p.Start..p.NotesStart];
    /// The pages whose text overlaps [start, end), in order (R1.1 quotation policy: every page a quotation spans).
    public IEnumerable<int> PagesSpanned(int start, int end)
    {
        for (int i = 0; i < PageOffsets.Count; i++)
        {
            int pEnd = i + 1 < PageOffsets.Count ? PageOffsets[i + 1] : Text.Length;
            if (PageOffsets[i] < end && start < pEnd) yield return PageNumbers[i];
        }
    }
    public string NotesText(ProvisionSpan p) => Text[p.NotesStart..p.End];
}

public static partial class ProvisionSegmenter
{
    public const int MaxJump = 25;

    [GeneratedRegex(@"(?m)^[ \t]*(?:\d{1,2}\[)?(?<n>\d{1,3})-?(?<sfx>[A-Z]{0,2})(?:[ \t]+to[ \t]+(?<m>\d{1,3}))?(?:(?<dot>\.)[ \t]*(?:\r?\n[ \t]*)?|[ \t]*\r?\n[ \t]*)(?<h>\S[^\n]{0,200})")]
    private static partial Regex Candidate();
    [GeneratedRegex(@"^(?:Subs\.|Ins\.|Omitted by|Added by|Rep\.|The (?:words|word|figures|brackets|letters?)\b.*\b(?:omitted|substituted|inserted)\b)", RegexOptions.IgnoreCase)]
    private static partial Regex Footnote();
    [GeneratedRegex(@"(?m)^[ \t]*NOTES?[ \t]*\r?$")]
    private static partial Regex NotesLine();
    [GeneratedRegex(@"(?m)^[ \t]*(?:APPENDIX|THE SCHEDULE|SCHEDULE)\b")]
    private static partial Regex Annex();
    /// A ministry letter that puts rules into force prints them in an appendix, after its list of addressees ("Copy to").
    [GeneratedRegex(@"(?m)^[ \t]*Copy[ \t]+to\b")] private static partial Regex CopyTo();
    [GeneratedRegex(@"(?m)^[ \t]*(?:Appendix|Annexure)\b")] private static partial Regex LetterAppendix();

    /// Where the rules begin and end in such a letter: from its first appendix to the next one. Null for any other document.
    static (int From, int To)? LetterRules(string text, string docType)
    {
        if (docType is not ("rules" or "regulations") || CopyTo().Match(text) is not { Success: true } copy || copy.Index > 6000) return null;
        if (LetterAppendix().Match(text, copy.Index) is not { Success: true } one || one.Index > copy.Index + 3000) return null;
        return (one.Index, LetterAppendix().Match(text, one.Index + one.Length) is { Success: true } two ? two.Index : text.Length);
    }
    [GeneratedRegex(@"\[\[page \d+\]\]")]
    private static partial Regex PageMarker();

    [GeneratedRegex(@"(?m)^[ \t]*(?<n>\d{1,3})\.[ \t]*(?:\(1\)[ \t]*)?(?=[A-Z])")]
    private static partial Regex GazetteSection();
    [GeneratedRegex(@"(?m)^[ \t]*THE GAZETTE OF INDIA\b")]
    private static partial Regex GazettePageHead();
    [GeneratedRegex(@"(?m)^[ \t]*(?:THE[ \t]+)?(?:[A-Z]+[ \t]+)?SCHEDULE\b")]
    private static partial Regex GazetteSchedule();

    /// A numbered footnote of a compilation ("2. Subs. by Act 1 of 2000, s. 2."). An amending section may open with the same
    /// words ("The words ... shall be omitted"); it orders the change, where a footnote reports it.
    static bool CompilationNote(string text, int at)
    {
        int nl = text.IndexOf('\n', at); var line = nl < 0 ? text[at..] : text[at..nl];
        return Footnote().IsMatch(line) && !Regex.IsMatch(line, @"\bshall\b");
    }

    /// The sections in printed order, up to the first schedule. A number that cannot be read (poor scan) is passed over only
    /// when it stands nowhere later in the text, and is reported: its words then stand at the end of the section before it.
    static (List<ProvisionSpan> Spans, List<string> Unread) GazetteSections(string text, Func<int, int> pageAt, IReadOnlyList<ProvisionSpan> ordinary)
    {
        var unread = new List<string>();
        if (!GazettePageHead().IsMatch(text)) return ([], unread);
        int stop = GazetteSchedule().Match(text) is { Success: true } sch ? sch.Index : text.Length;
        var found = GazetteSection().Matches(text).Where(m => !CompilationNote(text, m.Index + m.Length)).Select(m => (N: int.Parse(m.Groups["n"].Value), At: m.Groups["n"].Index))
            // a section the ordinary split read counts too, however its number and heading are laid out
            .Concat(ordinary.Where(p => int.TryParse(p.Number, out _)).Select(p => (N: int.Parse(p.Number), At: p.Start)))
            .Where(x => x.At < stop).Distinct().OrderBy(x => x.At).ToList();
        // a table or list entry can carry the next section's number: where the ordinary split established that section's start, it stands
        var known = ordinary.GroupBy(p => p.Number).ToDictionary(g => g.Key, g => g.First().Start);
        (int N, int At) Next(int n, int from) => known.TryGetValue(n.ToString(), out var k) && found.Any(x => x.N == n && x.At == k && k >= from)
            ? (n, k) : found.FirstOrDefault(x => x.N == n && x.At >= from);
        var at = new List<(int N, int At)>();
        for (int n = 1, from = 0; ; n++)
        {
            var next = Next(n, from);
            if (next.N == 0)
            {
                if (at.Count == 0 || (next = Next(n + 1, from)).N == 0) break;
                unread.Add(n.ToString()); n++;
            }
            at.Add(next); from = next.At + 1;
        }
        return (at.Select((x, i) => { int to = i + 1 < at.Count ? at[i + 1].At : stop; return new ProvisionSpan(x.N.ToString(), "", false, x.At, to, to, pageAt(x.At)); }).ToList(), unread);
    }

    /// A provision begins a paragraph: the previous line is blank, or it is the first line of a page.
    static bool ParagraphStart(string text, int at, List<int> pageOffsets)
    {
        if (at == 0 || pageOffsets.BinarySearch(at) >= 0) return true;
        int j = at - 2;                                   // text[at - 1] is the newline ending the previous line
        while (j >= 0 && text[j] is ' ' or '\t' or '\r') j--;
        return j < 0 || text[j] == (char)10;
    }

    sealed record Cand(int Pos, int Num, string Sfx, int? To, string Head, int HeadPos, bool Paragraph, bool NoDot);

    /// Kind letter for a statute document: s (Act), r (Rules), reg (Regulations); null when not split.
    public static string? KindOf(DocumentRecord d) => ServiceRegulations.Is(d) ? ServiceRegulations.Kind : d.DocType switch { "act" => "s", "rules" => "r", "regulations" => "reg", _ => null };

    public static SegmentedDocument Segment(DocumentRecord d)
    {
        var sb = new StringBuilder();
        var offsets = new List<int>(); var numbers = new List<int>();
        foreach (var pg in d.Pages.Values.OrderBy(p => p.Page))
        {
            offsets.Add(sb.Length); numbers.Add(pg.Page);
            sb.Append(pg.Text);
            if (sb.Length == 0 || sb[^1] != '\n') sb.Append('\n');
        }
        var text = sb.ToString();
        if (ServiceRegulations.Is(d))
        {
            var (paras, empty) = ServiceRegulations.Split(text, at => numbers[Math.Max(0, offsets.FindLastIndex(o => o <= at))]);
            return new SegmentedDocument(text, offsets, numbers, paras)
            {
                Blank = empty,
                Diagnostics = new(paras.Count, paras.Count > 0 ? int.Parse(Regex.Match(paras[0].Number, @"^\d+").Value) : null, paras.Count, 0,
                                  paras.Count > 0 ? paras[^1].Number : null, paras.Count > 0 ? null : "no_numbered_headings"),
            };
        }
        var cands = new List<Cand>();
        foreach (Match m in Candidate().Matches(text))
        {
            var h = m.Groups["h"].Value.Trim();
            if (PageMarker().IsMatch(h) || Footnote().IsMatch(h)) continue;
            var hs = h.TrimStart('[', '‘', '“', '\'', '"');
            if (hs.Length == 0) continue;
            char c0 = hs[0];
            if (!char.IsLetter(c0) || !char.IsUpper(c0)) continue;
            cands.Add(new Cand(m.Index + (m.Value.Length - m.Value.TrimStart().Length), int.Parse(m.Groups["n"].Value), m.Groups["sfx"].Value,
                m.Groups["m"].Success ? int.Parse(m.Groups["m"].Value) : null, h, m.Groups["h"].Index,
                ParagraphStart(text, m.Index, offsets), !m.Groups["dot"].Success));
        }
        var letter = LetterRules(text, d.DocType);
        if (letter is { } lr) cands = cands.Where(c => c.Pos >= lr.From && c.Pos < lr.To).ToList();
        bool Omission(Cand c) => c.Head.StartsWith('[') && Regex.IsMatch(c.Head, @"\]\s*(Omitted|Rep\.)") || c.Head.Contains("Omitted by", StringComparison.Ordinal)
                                 || Regex.IsMatch(c.Head, @"^\[?(Omitted|Cancelled|Deleted)\b", RegexOptions.IgnoreCase);
        bool dash = cands.Count(c => text.IndexOf('—', c.Pos, Math.Min(400, text.Length - c.Pos)) >= 0) >= 10 && d.DocType == "act";
        if (dash)
        {
            var kept = new List<Cand>();
            for (int i = 0; i < cands.Count; i++)
            {
                int next = i + 1 < cands.Count ? cands[i + 1].Pos : text.Length;
                int lim = Math.Min(next, cands[i].Pos + 400);
                bool body = text.IndexOf('—', cands[i].Pos, lim - cands[i].Pos) >= 0 || Omission(cands[i]);
                if (body) kept.Add(cands[i]);
            }
            cands = kept.Where(c => !c.NoDot).ToList();
        }
        else cands = cands.Where(c => c.Paragraph).ToList();   // Rules style: a provision begins a paragraph
        var notesLines = NotesLine().Matches(text).Select(m => m.Index).ToList();
        var accepted = new List<Cand>();
        int curNum = 0; string curSfx = ""; bool any = false;
        int noteCounter = 0, notesIdx = 0, lastAcceptedPos = -1, skippedForGap = 0;
        bool inNotes = false;
        foreach (var c in cands)
        {
            while (notesIdx < notesLines.Count && notesLines[notesIdx] < c.Pos)
            {
                if (notesLines[notesIdx] > lastAcceptedPos && any) { inNotes = true; noteCounter = 0; }
                notesIdx++;
            }
            if (inNotes && c.Num == noteCounter + 1 && c.Sfx.Length == 0 && c.To is null) { noteCounter++; continue; }
            bool greater = !any ? c.Num <= 3 : c.Num > curNum || (c.Num == curNum && string.CompareOrdinal(c.Sfx, curSfx) > 0);
            if (greater && any && c.Num > curNum + MaxJump) skippedForGap++;
            if (!greater || (any && c.Num > curNum + MaxJump)) continue;
            if (c.NoDot && (c.Num != curNum + 1 || c.Sfx.Length > 0 || c.To is not null)) continue;   // "84" alone on its line: next number only
            accepted.Add(c);
            curNum = c.To ?? c.Num; curSfx = c.To is null ? c.Sfx : ""; any = true; lastAcceptedPos = c.Pos; inNotes = false;
        }
        var spans = new List<ProvisionSpan>();
        for (int i = 0; i < accepted.Count; i++)
        {
            var c = accepted[i];
            int end = i + 1 < accepted.Count ? accepted[i + 1].Pos : text.Length;
            if (i + 1 == accepted.Count && Annex().Match(text, c.Pos + 1) is { Success: true } ax) end = ax.Index;   // last unit stops at the appendices/schedule
            if (i + 1 == accepted.Count && d.DocType == "act" && GazetteSchedule().Match(text, c.Pos + 1) is { Success: true } gs) end = Math.Min(end, gs.Index);   // "THE FIRST SCHEDULE"
            if (letter is { } l2) end = Math.Min(end, l2.To);
            int notes = end;
            foreach (var nl in notesLines) if (nl > c.Pos && nl < end) { notes = nl; break; }
            if (d.DocType == "act") notes = end;   // India Code Acts print no NOTES blocks; nothing is moved
            var h = c.Head;
            int dashAt = h.IndexOf('—');
            var heading = (dashAt > 0 ? h[..dashAt] : h);
            if (!dash)
            {
                int two = heading.IndexOf(".  ", StringComparison.Ordinal);   // "Short title.  These rules ..." (Rules style)
                if (two > 0) heading = heading[..(two + 1)];
            }
            if (heading.StartsWith('[') && heading.IndexOf(']') is var rb && rb > 0) heading = heading[..(rb + 1)];
            heading = heading.Trim().TrimEnd('.', ' ', ':', '-');
            if (heading.Length > 160) heading = heading[..160] + "…";
            bool omitted = Omission(c);
            int page = numbers[Math.Max(0, offsets.FindLastIndex(o => o <= c.Pos))];
            if (c.To is { } to)
                for (int n = c.Num; n <= to; n++) spans.Add(new ProvisionSpan(n.ToString(), heading, omitted, c.Pos, end, notes, page));
            else spans.Add(new ProvisionSpan(c.Num + c.Sfx, heading, omitted, c.Pos, end, notes, page));
        }
        // an inserted (1A) or omitted section shows a compilation, not the Gazette's first print: the Gazette pass would lose both
        if (d.DocType == "act" && !spans.Any(x => x.Omitted || char.IsLetter(x.Number[^1])) && GazetteSections(text, at => numbers[Math.Max(0, offsets.FindLastIndex(o => o <= at))], spans) is var (gz, unread) && gz.Count > spans.Count)
            return new SegmentedDocument(text, offsets, numbers, gz) { MarginHeadings = true, Unread = unread, Diagnostics = new(gz.Count, 1, gz.Count, 0, gz[^1].Number, null) };
        string? failure = spans.Count > 0 ? null : cands.Count == 0 ? "no_numbered_headings"
            : cands.All(c => c.Num > 3) ? "first_number_not_1_to_3" : "no_provision_accepted";
        return new SegmentedDocument(text, offsets, numbers, spans)
        {
            Diagnostics = new SegmentationDiagnostics(cands.Count, cands.Count > 0 ? cands[0].Num : null, accepted.Count, skippedForGap,
                spans.Count > 0 ? spans[^1].Number : null, failure),
        };
    }
}
