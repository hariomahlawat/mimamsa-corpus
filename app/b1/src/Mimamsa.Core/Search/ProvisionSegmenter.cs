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
    /// Other matter that begins on a page of its own below the last provision, and never belongs to it: the Bill's statement of objects and
    /// reasons, an appendix, or another letter or instruction, known by its own number and its addressee ("To") near the head of the page.
    /// A printed page number or the mark of a handwritten note may stand above it.
    [GeneratedRegex(@"\G\s*(?:(?:\d{1,4}|\[handwriting\])[ \t]*\r?\n\s*)*(?:STATEMENT OF OBJECTS AND REASONS\b|(?:Appendix|Annexure|ANNEXURE)[ \t]+(?:\[\?)?[IVXA-Z0-9]{1,4}(?:\?\])?[ \t]*\r?\n|(?:[A-Z][A-Z ]{3,60}[ \t]*\r?\n\s*)?No\.[ \t]*\S[^\n]*\n(?:[^\n]*\n){1,12}?[ \t]*To[ \t]*\r?\n)")]
    private static partial Regex OtherMatter();
    static int BeforeOtherMatter(string text, List<int> pageOffsets, int start, int end)
    {
        foreach (var page in pageOffsets) if (page > start && page < end && OtherMatter().IsMatch(text, page)) return page;
        return end;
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

    /// The dash that parts a heading from its provision; some prints set it as two en dashes ("heading.––words").
    static int DashAt(string t, int from, int count, bool wide)
    {
        int em = t.IndexOf('—', from, count), en = !wide ? -1 : t.IndexOf("––", from, count, StringComparison.Ordinal);
        return em < 0 ? en : en < 0 ? em : Math.Min(em, en);
    }
    /// "7. Storing of goods. —The keeper ..." or "6. Sale of goods. (1) The keeper ...": a heading printed so opens a provision without a blank line above it.
    [GeneratedRegex(@"^[A-Z][^.\n]{2,150}\.[ \t]*(?:—|––|\(1\))")] private static partial Regex HeadingDash();

    [GeneratedRegex(@"(?m)^[ \t]*(?<n>\d{1,3})(?:\.|(?=[ \t]{2,}\(\s*a\s*\)))[ \t]*(?:\r?\n[ \t]*){0,3}(?<h>(?:\(\s*(?:a|1|I|i)\s*\)\.?(?=\s*(?:\(\s*[i1]\s*\)\s*)?[A-Z])|[A-Z])[^\n]{0,200})")] private static partial Regex FirstClause();
    /// "[F. No. 1(1)/2007-D (Cell)]": the file line under which a Gazette prints the signature. Nothing of the last rule follows it.
    [GeneratedRegex(@"(?m)^[ \t]*\[[ \t]*F\.?[ \t]*No\b[^\]\n]{2,60}\]")] private static partial Regex FileLine();
    /// The line above is a heading in capitals.
    static bool UnderCapitals(string text, int at)
    {
        int from = at < 2 ? 0 : text.LastIndexOf('\n', at - 2) + 1; var line = text[from..Math.Max(from, at - 1)];
        return line.Count(char.IsUpper) >= 8 && !line.Any(char.IsLower);
    }
    /// Where the provisions start again at 1 after a numbered preface: 1 to 5, the next five numbers printed. -1 when they do not.
    static int Restart(List<Cand> cands)
    {
        if (cands.Count(c => c.Lettered) < 10) return -1;
        for (int i = 1; i + 4 < cands.Count; i++)
            if (Enumerable.Range(0, 5).All(k => cands[i + k].Num == k + 1 && cands[i + k].Sfx.Length == 0)) return cands[i].Pos;
        return -1;
    }

    /// "1145. Heading.—": the mark of a footnote set hard against the number of section 145.
    [GeneratedRegex(@"(?m)^[ \t]*[1-9](?<n>\d{3})\.[ \t]*(?<h>[A-Z][^\n]{0,200})")] private static partial Regex MarkedNumber();
    /// "86. Heading.  The board may ...": the dash left out.
    [GeneratedRegex(@"^[A-Z][^.\n]{4,150}\.[ \t]{2,}[A-Z]")] private static partial Regex HeadingNoDash();
    /// "[Heading, on more than one line.] Rep. by ..."
    [GeneratedRegex(@"\G\[[^\]]{3,300}\]\s*(?:Rep\.|Omitted)")] private static partial Regex Repealed();

    /// NextOnly: a form that is a provision only where its number is the very next one.
    sealed record Cand(int Pos, int Num, string Sfx, int? To, string Head, int HeadPos, bool Paragraph, bool NoDot, bool Lettered = false, bool NextOnly = false);

    /// Kind letter for a statute document: s (Act), r (Rules), reg (Regulations); null when not split.
    public static string? KindOf(DocumentRecord d) => ServiceRegulations.Is(d) ? ServiceRegulations.Kind : d.DocType switch { "act" => "s", "rules" => "r", "regulations" => "reg", _ => null };

    /// The split, with the wider reading of printed forms (two en dashes, a first clause, rules without a blank line) only where it
    /// gives the document nearly whole: a document it cannot complete keeps the narrower split it had.
    public static SegmentedDocument Segment(DocumentRecord d) => Segment(d, false);
    /// The pieces the search and the assistant's choice work with. Rules and regulations keep the split that was evaluated there: the
    /// fuller division of three books took the one place a regulation has in an answer from provisions that were needed. Provision
    /// pages, labels and links use the fuller division (Segment).
    public static SegmentedDocument SegmentForSearch(DocumentRecord d) => d.DocType != "act" ? Split(d, false) : Segment(d, false);
    /// Books whose pieces are on provision pages only, until their effect on answers has been measured.
    public static bool OnPagesOnly(DocumentRecord d) => d.DocId == "ca01-cda-army-pension-part-i";
    internal static SegmentedDocument Segment(DocumentRecord d, bool rulesToo)
    {
        if (d.DocType != "act" && !rulesToo)      // rules and regulations keep their split, unless much of it is missing and the wider reading has it nearly whole
        {
            var narrow = Split(d, false); if (ServiceRegulations.Is(d)) return narrow;
            var whole = Split(d, true);
            return Complete(whole) && Share(narrow, Last(whole)) < 0.6 ? whole : narrow;
        }
        var wide = Split(d, true);
        if (ServiceRegulations.Is(d)) return wide;
        var plain = Split(d, false);
        return wide.Provisions.SequenceEqual(plain.Provisions) || !Complete(wide) ? plain : wide;
    }
    /// At least 95 in 100 of the numbers from 1 to the last are there.
    static bool Complete(SegmentedDocument s) => Share(s) >= 0.95;
    /// How many of the numbers from 1 to the last one are there; the last one another reading found, where that is given.
    internal static double Share(SegmentedDocument s, int last = 0)
    {
        var n = Numbers(s); last = Math.Max(last, Last(s)); return last == 0 ? 0 : n.Count(x => x > 0) / (double)last;
    }
    static HashSet<int> Numbers(SegmentedDocument s) => s.Provisions.Select(p => int.Parse(Regex.Match(p.Number, @"^\d+").Value)).ToHashSet();
    static int Last(SegmentedDocument s) => Numbers(s).DefaultIfEmpty(0).Max();

    /// "CHAPTER-V", "PART II", "SECTION - 2: Personnel of the depot", "Sub-Section-I: General": the title of a division of the book.
    [GeneratedRegex(@"^(?:CHAPTER|PART|(?:SUB[ \t]*[-–][ \t]*)?SECTION)[ \t]*[-–—]?[ \t]*(?:[IVX]+\d?|\d{1,2})(?=[ \t]*$|[ \t]*[-–—:]|[ \t]+(?-i:[A-Z])).{0,120}$", RegexOptions.IgnoreCase)]
    private static partial Regex DivisionLine();
    /// Such a line, and not the end of a sentence ("... as laid down in / Section-I shall apply."): no line of ordinary text stands right above it.
    static bool Division(string text, string line, int from)
    {
        if (!DivisionLine().IsMatch(line)) return false;
        if (from < 2) return true;
        var above = text[(text.LastIndexOf('\n', from - 2) + 1)..(from - 1)].Trim();
        return above.Length == 0 || DivisionLine().IsMatch(above) || !above.Any(char.IsLower);
    }

    /// What a rule book prints between two provisions: the next one's title in capitals ("GRANT OF LEAVE" above "7. (a) ..."), the titles of
    /// a chapter or section over it, and the page's running lines. Title is null when none stands there; the provision before ends at EndBefore.
    static (string? Title, int EndBefore, int TitleFrom) Between(string text, int at, IReadOnlySet<string> running)
    {
        var title = new List<string>(); bool closed = false; int end = at, titleFrom = at, to = text.LastIndexOf('\n', Math.Max(0, at - 1));
        (string Line, int From) Above(int stop) { int f = stop <= 0 ? 0 : text.LastIndexOf('\n', stop - 1) + 1; return (text[f..Math.Max(f, stop)].Trim(), f); }
        int? UnderDivision(int stop)      // at most two lines of a division's title, in small letters, below the line that names the division
        {
            for (int k = 0, words = 0; k < 6 && stop > 0; k++)
            {
                var (l, f) = Above(stop);
                if (Division(text, l, f)) return f;
                if (l.Length > 0 && (++words > 2 || l.Length > 100 || l[^1] is '.' or ';' or ':' or ',')) return null;
                stop = f - 1;
            }
            return null;
        }
        while (to > 0)
        {
            var (line, from) = Above(to); int capitals = line.Count(char.IsUpper);
            if (line.Length == 0 || running.Contains(line) || line.All(char.IsDigit)) { closed |= title.Count > 0; if (line.Length > 0) end = from; }
            else if (Division(text, line, from)) { closed = true; end = from; }
            else if (capitals >= (title.Count > 0 && !closed ? 1 : 3) && !line.Any(char.IsLower)) { if (!closed) { title.Insert(0, line); titleFrom = from; } end = from; }
            else if (UnderDivision(to) is { } top) { closed = true; end = from = top; }
            else break;
            to = from - 1;
        }
        return (title.Count == 0 ? null : Regex.Replace(string.Join(" ", title), @"\s+", " "), end, titleFrom);
    }

    /// The chapter, section and sub-section the provisions stand under, read on from what is printed between two of them.
    sealed class DivisionPath
    {
        readonly string[] _titles = ["", "", ""];
        public void Read(string between, IReadOnlySet<string> running)
        {
            int level = -1;
            foreach (var line in between.Split('\n').Select(l => Regex.Replace(l, @"\s+", " ").Trim()))
            {
                if (line.Length == 0 || running.Contains(line) || line.All(char.IsDigit)) continue;
                if (DivisionLine().IsMatch(line))
                {
                    level = Regex.IsMatch(line, "^sub", RegexOptions.IgnoreCase) ? 2 : Regex.IsMatch(line, "^section", RegexOptions.IgnoreCase) ? 1 : 0;
                    for (int k = level; k < 3; k++) _titles[k] = "";
                    _titles[level] = Regex.Replace(line, @"^\D*?[ \-–—]*\b(?:[IVX]+\d?|\d{1,2})\b[ \-–—:]*", "", RegexOptions.IgnoreCase);
                }
                else if (level >= 0) _titles[level] = (_titles[level] + " " + line).Trim();
            }
        }
        /// "Special Family Pension, Regular Officer"; the chapter only where it has no section; "General" says nothing.
        public string Name
        {
            get
            {
                var l = _titles.Skip(1).Where(x => x.Length > 0 && !x.Equals("General", StringComparison.OrdinalIgnoreCase)).ToList();
                return l.Count > 0 ? string.Join(", ", l) : _titles[0];
            }
        }
    }
    /// The lines a book prints at the head or foot of many pages. A sentence that recurs in the text is not one of them.
    static HashSet<string> RunningLines(DocumentRecord d) =>
        d.Pages.Values.SelectMany(p => { var l = p.Text.Split('\n').Select(x => x.Trim()).Where(x => x.Length > 0).ToList(); return l.Take(2).Concat(l.TakeLast(2)).Where(x => x.Length > 8).Distinct(); })
            .GroupBy(l => l).Where(g => g.Count() >= Math.Max(5, d.Pages.Count / 4)).Select(g => g.Key).ToHashSet(StringComparer.Ordinal);

    /// The first English page of a document that opens in another language (a Gazette prints the Hindi text first), or null. A scanner turns Hindi
    /// into Latin letters and numbers that look like rules, and the rules printed in English were then passed over. The pages stay in the document.
    public static int? EnglishFrom(DocumentRecord d) => Opening(d)?.English;
    /// The same page when what stands before it is Hindi read as Latin letters: a statute's pages, hardly a Devanagari sign on them.
    public static int? EnglishAfterMisreadHindi(DocumentRecord d) => d.IsStatute && Opening(d) is { Script: false } o ? o.English : null;
    /// Few small words alone do not make a page Hindi: a contents list or tersely worded rules have few too. The opening pages must hold Hindi in its
    /// own script, or long words of which fewer than one in four are found again in the English text (a contents list returns in the headings).
    static (int English, bool Script)? Opening(DocumentRecord d)
    {
        var pages = d.Pages.Values.OrderBy(p => p.Page).ToList(); int i = 0;
        while (i < pages.Count && Small(pages[i].Text) is { Words: >= 20, Share: < 0.10 }) i++;
        if (i == 0 || i == pages.Count || Small(pages[i].Text) is not { Words: >= 20, Share: >= 0.15 }) return null;
        var before = string.Join('\n', pages.Take(i).Select(p => p.Text));
        if (before.Count(c => c is >= '\u0900' and <= '\u097F') * 10 >= before.Count(char.IsLetter)) return (pages[i].Page, true);
        var english = pages.Skip(i).SelectMany(p => LongWords(p.Text)).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var words = LongWords(before).ToList();
        return words.Count(english.Contains) * 4 < words.Count ? (pages[i].Page, false) : null;
    }
    static IEnumerable<string> LongWords(string text) => Regex.Matches(text, @"\p{L}{4,}").Select(m => m.Value);
    static (int Words, double Share) Small(string text)
    {
        var w = Regex.Matches(text, @"\p{L}+"); return (w.Count, w.Count == 0 ? 0 : w.Count(m => SmallWords.Contains(m.Value)) / (double)w.Count);
    }
    static readonly HashSet<string> SmallWords = new("the of and to in or by for a be shall is on any such an as with at from may under which this that not who his has have been it are was".Split(' '), StringComparer.OrdinalIgnoreCase);

    static SegmentedDocument Split(DocumentRecord d, bool wide)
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
            if (paras.Count > 0 && BeforeOtherMatter(text, offsets, paras[^1].Start, paras[^1].End) is var to && to < paras[^1].End) paras[^1] = paras[^1] with { End = to, NotesStart = Math.Min(paras[^1].NotesStart, to) };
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
            if (PageMarker().IsMatch(h) || Footnote().IsMatch(h) || wide && (GazettePageHead().IsMatch(h) || h.StartsWith("Cf.", StringComparison.Ordinal))) continue;
            var hs = h.TrimStart('[', '‘', '“', '\'', '"');
            if (hs.Length == 0) continue;
            char c0 = hs[0];
            if (!char.IsLetter(c0) || !char.IsUpper(c0)) continue;
            cands.Add(new Cand(m.Index + (m.Value.Length - m.Value.TrimStart().Length), int.Parse(m.Groups["n"].Value), m.Groups["sfx"].Value,
                m.Groups["m"].Success ? int.Parse(m.Groups["m"].Value) : null, h, m.Groups["h"].Index,
                ParagraphStart(text, m.Index, offsets), !m.Groups["dot"].Success));
        }
        if (wide && d.DocType is ("rules" or "regulations"))   // "22.\n(a) If the list is lost ...": a provision that opens with its first clause
        {
            bool habit = FirstClause().Matches(text).Count(m => m.Groups["h"].Value[0] == '(') >= 10;   // most of its provisions open so
            foreach (Match m in FirstClause().Matches(text))
                if ((m.Groups["h"].Value[0] == '(' || habit) && (ParagraphStart(text, m.Index, offsets) || habit && UnderCapitals(text, m.Index)) && cands.FindIndex(c => c.Pos == m.Groups["n"].Index && c.Paragraph) < 0)
                    cands.Add(new Cand(m.Groups["n"].Index, int.Parse(m.Groups["n"].Value), "", null, m.Groups["h"].Value.Trim(), m.Groups["h"].Index, true, false, true));
        }
        cands = cands.OrderBy(c => c.Pos).ToList();
        var letter = LetterRules(text, d.DocType);
        if (letter is { } lr) cands = cands.Where(c => c.Pos >= lr.From && c.Pos < lr.To).ToList();
        if (EnglishFrom(d) is { } english && cands.Where(c => c.Pos >= offsets[numbers.IndexOf(english)]).ToList() is var own && own.Any(c => c.Num == 1))
            cands = own;   // both languages carry the same numbers: an English part that does not begin at 1 continues the pages before it
        bool Omission(Cand c) => c.NextOnly && c.Head.StartsWith('[') || c.Head.StartsWith('[') && Regex.IsMatch(c.Head, @"\]\s*(Omitted|Rep\.)") || c.Head.Contains("Omitted by", StringComparison.Ordinal)
                                 || Regex.IsMatch(c.Head, @"^\[?(Omitted|Cancelled|Deleted)\b", RegexOptions.IgnoreCase);
        bool dash = cands.Count(c => DashAt(text, c.Pos, Math.Min(400, text.Length - c.Pos), wide) >= 0) >= 10 && d.DocType == "act";
        if (dash)
        {
            var kept = new List<Cand>();
            for (int i = 0; i < cands.Count; i++)
            {
                int next = i + 1 < cands.Count ? cands[i + 1].Pos : text.Length;
                int lim = Math.Min(next, cands[i].Pos + 400);
                bool body = DashAt(text, cands[i].Pos, lim - cands[i].Pos, wide) >= 0 || Omission(cands[i]);
                if (body) kept.Add(cands[i]);
                else if (wide && cands[i].Sfx.Length == 0 && cands[i].To is null && (Repealed().IsMatch(text, cands[i].HeadPos) || cands[i].Paragraph && HeadingNoDash().IsMatch(cands[i].Head)))
                    kept.Add(cands[i] with { NextOnly = true });
            }
            if (wide)
                foreach (Match m in MarkedNumber().Matches(text))
                    if (DashAt(text, m.Index, Math.Min(400, text.Length - m.Index), true) >= 0)
                        kept.Add(new Cand(m.Groups["n"].Index, int.Parse(m.Groups["n"].Value), "", null, m.Groups["h"].Value.Trim(), m.Groups["h"].Index, true, false, NextOnly: true));
            kept = kept.OrderBy(c => c.Pos).ToList();
            cands = kept.Where(c => !c.NoDot).ToList();
        }
        else cands = cands.Where(c => c.Paragraph || wide && (HeadingDash().IsMatch(c.Head)
                || HeadingDash().IsMatch(Regex.Replace(text[c.HeadPos..Math.Min(text.Length, c.HeadPos + 240)], @"[ \t]*\r?\n[ \t]*", " ")))).ToList();   // Rules style: a provision begins a paragraph
        var notesLines = NotesLine().Matches(text).Select(m => m.Index).ToList();
        var accepted = new List<Cand>();
        int curNum = 0; string curSfx = ""; bool any = false;
        int noteCounter = 0, notesIdx = 0, lastAcceptedPos = -1, skippedForGap = 0;
        bool inNotes = false;
        int restart = Restart(cands);
        foreach (var c in cands)
        {
            if (c.Pos == restart && accepted.Count is > 0 and < 10) { accepted.Clear(); curNum = 0; curSfx = ""; any = false; inNotes = false; }   // the preface numbered its own paragraphs
            if ((c.Lettered || c.NextOnly) && c.Num != curNum + 1) continue;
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
        // a rule book read the wider way: its titles stand above the numbers when nearly every provision has one there
        var before = new Dictionary<int, (string? Title, int EndBefore, int TitleFrom)>(); bool titlesAbove = false; IReadOnlySet<string> running = new HashSet<string>();
        if (wide && d.DocType is ("rules" or "regulations"))
        {
            running = RunningLines(d);
            foreach (var c in accepted) before[c.Pos] = Between(text, c.Pos, running);
            titlesAbove = accepted.Count >= 10 && before.Values.Count(b => b.Title is not null) * 100 >= accepted.Count * 90;
            if (titlesAbove)
            {
                // "WHEN ADMISSIBLE" says nothing by itself: a title that stands more than once in the book, or has at most three words, is shown under its section
                var often = before.Values.GroupBy(b => b.Title).Where(g => g.Count() > 1).Select(g => g.Key).ToHashSet(); var path = new DivisionPath();
                foreach (var c in accepted)
                {
                    var b = before[c.Pos]; path.Read(text[b.EndBefore..b.TitleFrom], running);
                    if (b.Title is { } printedTitle && path.Name is { Length: > 0 } under && (often.Contains(printedTitle) || printedTitle.Split(' ').Length <= 3)) before[c.Pos] = b with { Title = $"{printedTitle} ({under})" };
                }
            }
        }
        var spans = new List<ProvisionSpan>();
        for (int i = 0; i < accepted.Count; i++)
        {
            var c = accepted[i];
            int end = i + 1 < accepted.Count ? before.TryGetValue(accepted[i + 1].Pos, out var next) && next.EndBefore > c.Pos ? next.EndBefore : accepted[i + 1].Pos : text.Length;
            if (i + 1 == accepted.Count && Annex().Match(text, c.Pos + 1) is { Success: true } ax) end = ax.Index;   // last unit stops at the appendices/schedule
            if (i + 1 == accepted.Count && d.DocType == "act" && GazetteSchedule().Match(text, c.Pos + 1) is { Success: true } gs) end = Math.Min(end, gs.Index);   // "THE FIRST SCHEDULE"
            // below the signature a Gazette may print the forms, the Hindi text or the next notification: none of it is part of the last rule.
            // A printer's line or two stays with it, because the approved search data was made so
            if (i + 1 == accepted.Count && FileLine().Match(text, c.Pos + 1) is { Success: true } fl && (wide || text.Length - fl.Index > 1000)) end = Math.Min(end, fl.Index);
            if (i + 1 == accepted.Count) end = BeforeOtherMatter(text, offsets, c.Pos, end);
            if (letter is { } l2) end = Math.Min(end, l2.To);
            if (i + 1 == accepted.Count && running.Count > 0 && Between(text, end, running) is { Title: null } foot && foot.EndBefore > c.Pos) end = foot.EndBefore;
            int notes = end;
            foreach (var nl in notesLines) if (nl > c.Pos && nl < end) { notes = nl; break; }
            if (d.DocType == "act") notes = end;   // India Code Acts print no NOTES blocks; nothing is moved
            var h = c.Head;
            int dashAt = DashAt(h, 0, h.Length, wide);
            var heading = (dashAt > 0 ? h[..dashAt] : h);
            if (!dash || c.NextOnly && dashAt < 0)
            {
                if (!c.Paragraph && dashAt < 0 && heading.IndexOf(".") is > 0 and var stop) heading = heading[..stop];   // "Sale of goods. (1) ..."
                int two = heading.IndexOf(".  ", StringComparison.Ordinal);   // "Short title.  These rules ..." (Rules style)
                if (two > 0) heading = heading[..(two + 1)];
            }
            if (heading.StartsWith('[') && heading.IndexOf(']') is var rb && rb > 0) heading = heading[..(rb + 1)];
            heading = heading.Trim().TrimEnd('.', ' ', ':', '-');
            if (heading.Length > 160) heading = heading[..160] + "…";
            if (titlesAbove && before[c.Pos].Title is { } printed) heading = printed;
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
