// R1.1: split of a held "Regulations for the Army / Navy / Air Force" text into its numbered paragraphs. These volumes
// differ from Acts and Rules: numbering may start anywhere (Volume II starts at 551), a number may stand alone above its
// heading, unused numbers are printed with no text, and lists inside a paragraph use small numbers of their own.
// Same method as legal_knowledge/audit_work/R11-REGS-ARMY/regs_paragraphs.py, which made the dataset's records:
// candidate paragraph starts in text order, then the longest run of increasing numbers. Nothing is invented: a number
// printed without text gives no unit and is listed in Blank.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Search;

public static partial class ServiceRegulations
{
    public const string Kind = "para";
    /// Shown with a paragraph whose printed introduction calls its wording a draft or proposed amendment.
    public const string DraftCaution = "The held copy says this wording comes from a draft amendment. Whether it was issued is not known here, so check the issued Regulations.";
    /// Shown with every paragraph: the held copies are compilations whose later amendments are not established.
    public const string CopyCaution = "The library cannot confirm which amendments this copy includes. Check the current Regulations before relying on it.";

    [GeneratedRegex(@"^\s*Regulations\s+for\s+the\s+(Army|Navy|Air\s+Force)\b", RegexOptions.IgnoreCase)] private static partial Regex Named();
    [GeneratedRegex(@"^[\s\d.,\-–]+$")] private static partial Regex OnlyNumbers();
    [GeneratedRegex(@"^\s*\[?\s*(?<n>\d{1,4})\s*(?<s>[A-Z](?![A-Za-z]))?\s*(?<dot>\.?)\s*(?=\S)(?<r>.*)$")] private static partial Regex StartLine();
    [GeneratedRegex(@"^\s*(?:CHAPTER|SECTION|APPENDIX|PART)\b|^[^a-z]{6,}$")] private static partial Regex TitleLine();
    /// The line that opens the matter printed after the last paragraph.
    [GeneratedRegex(@"^\W{0,3}(?:APPENDI(?:X|CES)|SCHEDULE\s+[IVX\d]+)\b[^a-z(]*(?:\(.*)?$")] private static partial Regex AfterMatter();
    [GeneratedRegex(@"^(?<lead>\s*(?:\d{1,4}\s*\.\s*)+)\d{1,4}\s*\..*$")] private static partial Regex RunTogether();
    [GeneratedRegex(@"\(?The following Para", RegexOptions.IgnoreCase)] private static partial Regex Above();
    [GeneratedRegex(@"\b(?:draft|proposed)\s+amendments?\b", RegexOptions.IgnoreCase)] private static partial Regex Draft();
    [GeneratedRegex(@"<<\s*Previous|Next\s*>>")] private static partial Regex Viewer();
    [GeneratedRegex(@"^\[?\s*\d{1,4}\s*(?:[A-Z](?![A-Za-z]))?\s*\.?\s*(?<h>.{3,200}?)\s*(?:\.\s*[—–\-\ufffd]|[—–\ufffd]|\.(?=\s*\(a\)|\s+[A-Z])|-\s*(?=\(?[A-Z])(?![^.—–]{0,120}\.?\s*[—–]|[^.—–]{0,120}\.\s*-))")] private static partial Regex HeadingOf();   // "Black-Listing of ....—": the hyphen of a word does not end the heading
    [GeneratedRegex(@"^[A-Z(\[].{2,160}?(?:\.|—|–|-)")] private static partial Regex HeadingLike();

    /// The title without its volume, so the volumes of one set compare equal. Titles naming no volume keep their full text.
    public static string SetTitle(string? title) => SetName(title).ToLowerInvariant();
    /// The same, as printed ("Regulations for the Army").
    public static string SetName(string? title) => VolumeOn().Replace(title ?? "", "").Trim();
    [GeneratedRegex(@"[,\s]*\bvol(?:ume|\.)?\s*(?:[IVX]+|\d+)\b.*$", RegexOptions.IgnoreCase | RegexOptions.Singleline)] private static partial Regex VolumeOn();

    public static bool Is(DocumentRecord d) => d.DocType == "regulations" && Named().IsMatch(d.Title ?? "");

    readonly record struct Line(int Start, int End, string Text);
    readonly record struct Found(double Key, int Line, string Number);

    /// `text`: the document's pages joined, as ProvisionSegmenter joins them. Blank: numbers printed with no text.
    public static (List<ProvisionSpan> Spans, List<int> Blank) Split(string text, Func<int, int> pageAt)
    {
        var breaks = new SortedSet<int>();
        (List<ProvisionSpan> spans, List<int> blank, List<(int Number, int Start)> starts) = Pass(text, breaks, pageAt);
        if (starts.Count == 0) return (spans, blank);
        // a paragraph that starts in the middle of a line ("... Travel Regulations, 456.Witness ...") gets a line of its own
        var known = blank.Concat(starts.Select(x => x.Number)).ToHashSet();
        for (int n = starts[0].Number; n <= starts[^1].Number; n++)
        {
            if (known.Contains(n)) continue;
            int lo = starts.Last(x => x.Number < n).Start, hi = starts.First(x => x.Number > n).Start;
            var m = Regex.Match(text[lo..hi], $@"(?<=[\s,.;)\]])(?<!paras? |sections? )\[?{n}\s*\.\s*(?=[A-Za-z]{{2,}}[^\n]{{2,120}}?(?:\.|—|\ufffd|-))", RegexOptions.IgnoreCase);
            if (m.Success && m.Index > 0 && text[lo + m.Index - 1] != '\n') breaks.Add(lo + m.Index);
        }
        if (breaks.Count > 0) (spans, blank, _) = Pass(text, breaks, pageAt);
        return (spans, blank);
    }

    static (List<ProvisionSpan> Spans, List<int> Blank, List<(int Number, int Start)> Starts) Pass(string text, SortedSet<int> breaks, Func<int, int> pageAt)
    {
        var lines = new List<Line>();
        for (int at = 0; at < text.Length;)
        {
            int nl = text.IndexOf('\n', at), end = nl < 0 ? text.Length : nl, next = nl < 0 ? text.Length : nl + 1;
            foreach (var b in breaks.GetViewBetween(at + 1, Math.Max(at + 1, end))) { if (b >= end) break; lines.Add(new(at, b, text[at..b])); at = b; }
            lines.Add(new(at, end, text[at..end].TrimEnd('\r'))); at = next;
        }
        var cand = new List<Found>(); var numeric = new List<(int N, int Line)>();
        for (int i = 0; i < lines.Count; i++)
        {
            var ln = lines[i].Text;
            if (OnlyNumbers().IsMatch(ln) && ln.Any(char.IsAsciiDigit))
            {
                var nums = Regex.Matches(ln, @"\d{1,4}").Select(m => int.Parse(m.Value)).ToList();
                var below = lines.Skip(i + 1).Take(3).Select(l => l.Text).FirstOrDefault(t => t.Trim().Length > 0) ?? "";
                if (nums.Count == 1 && nums[0] > 0 && Regex.IsMatch(below, @"^\s*\.?\s*[\[(]?[A-Za-z(]") && !TitleLine().IsMatch(below) && !StartLine().IsMatch(below))
                    cand.Add(new(nums[0], i, nums[0].ToString()));
                else numeric.AddRange(nums.Select(n => (n, i)));
                continue;
            }
            if (RunTogether().Match(ln) is { Success: true } rt)
            {
                var lead = rt.Groups["lead"];
                numeric.AddRange(Regex.Matches(lead.Value, @"\d{1,4}").Select(m => (int.Parse(m.Value), i)));
                lines[i] = new(lines[i].Start + lead.Length, lines[i].End, ln = ln[lead.Length..]);
            }
            var s = StartLine().Match(ln);
            if (!s.Success || s.Groups["n"].Value is "0") continue;
            // without a full stop only a printed heading counts ("57 Appointments to ... .-Permanent")
            if (s.Groups["dot"].Length == 0 && !HeadingLike().IsMatch(s.Groups["r"].Value + " " + (i + 1 < lines.Count ? lines[i + 1].Text : ""))) continue;
            int num = int.Parse(s.Groups["n"].Value); var sfx = s.Groups["s"].Value;
            cand.Add(new(sfx.Length > 0 ? num + (sfx[0] - 64) / 100.0 : num, i, num + sfx));
        }
        var run = LongestRun(cand);
        // list numbers before or after the volume's own range (1, 2, 3 ahead of 551) are cut off at the jump, and the run is
        // taken again without them, so that they cannot displace the volume's first or last paragraph
        for (int cut; (cut = Enumerable.Range(1, Math.Max(0, run.Count - 1)).FirstOrDefault(k => run[k].Key - run[k - 1].Key > 60)) > 0;)
        {
            double lo = run[cut - 1].Key, hi = run[cut].Key; bool tail = cut * 2 >= run.Count;
            cand = cand.Where(c => tail ? c.Key < hi : c.Key > lo).ToList();
            run = LongestRun(cand);
        }
        static int N(string number) => int.Parse(Regex.Match(number, @"^\d+").Value);
        var starts = run.Select(r => (Number: N(r.Number), r.Line)).ToList();
        var have = starts.Select(x => x.Number).ToHashSet();
        var blank = numeric.Where(x => !have.Contains(x.N) && starts.Count > 0 && x.N >= starts[0].Number && x.N <= starts[^1].Number + 1
                && x.Line >= starts.LastOrDefault(a => a.Number < x.N, (Number: 0, Line: -1)).Line && x.Line <= starts.FirstOrDefault(a => a.Number > x.N, (Number: 0, Line: lines.Count)).Line)
            .Select(x => x.N).ToHashSet();
        var spans = new List<ProvisionSpan>();
        int prevEnd = 0;
        for (int o = 0; o < run.Count; o++)
        {
            int i = run[o].Line, end = o + 1 < run.Count ? run[o + 1].Line : lines.Count;
            // a note printed just above a paragraph belongs to that paragraph, not the one before it
            if (o + 1 < run.Count) { for (int k = Math.Max(i + 1, end - 8); k < end; k++) if (Above().IsMatch(lines[k].Text)) { end = k; break; } }
            else if (Enumerable.Range(i + 1, end - i - 1).FirstOrDefault(q => AfterMatter().IsMatch(lines[q].Text)) is > 0 and var after) end = after;      // the last paragraph is not the appendices
            int above = Math.Max(prevEnd, i - 8);
            prevEnd = end;
            while (end > i + 1 && (lines[end - 1].Text.Trim().Length == 0 || OnlyNumbers().IsMatch(lines[end - 1].Text) || Viewer().IsMatch(lines[end - 1].Text))) end--;
            int from = lines[i].Start + (lines[i].Text.Length - lines[i].Text.TrimStart().Length), to = lines[end - 1].End;
            var body = text[from..to];
            if (Regex.Replace(body, @"[\W\d]+", "").Length < 3) { blank.Add(N(run[o].Number)); continue; }
            var flat = Regex.Replace(body, @"\s+", " ").Trim();
            var h = HeadingOf().Match(flat);
            var head = h.Success ? h.Groups["h"].Value.Trim() : "";
            if (head.Length > 160) head = head[..160] + "…";
            var before = string.Join("\n", lines.Skip(above).Take(i - above).Select(l => l.Text));
            bool draft = Draft().IsMatch(body) || (Above().IsMatch(before) && Draft().IsMatch(before));
            spans.Add(new ProvisionSpan(run[o].Number, head, false, from, to, to, pageAt(from)) { Caution = draft ? DraftCaution + " " + CopyCaution : CopyCaution });
        }
        return (spans, blank.Except(spans.Select(x => N(x.Number))).Order().ToList(), starts.Select(x => (x.Number, lines[x.Line].Start)).ToList());
    }

    /// Longest strictly increasing run of paragraph numbers, in text order.
    static List<Found> LongestRun(List<Found> cand)
    {
        var tails = new List<double>(); var idx = new List<int>(); var prev = new int[cand.Count];
        for (int j = 0; j < cand.Count; j++)
        {
            int k = tails.BinarySearch(cand[j].Key); if (k < 0) k = ~k;
            if (k == tails.Count) { tails.Add(cand[j].Key); idx.Add(j); } else { tails[k] = cand[j].Key; idx[k] = j; }
            prev[j] = k > 0 ? idx[k - 1] : -1;
        }
        var run = new List<Found>();
        for (int j = idx.Count > 0 ? idx[^1] : -1; j >= 0; j = prev[j]) run.Add(cand[j]);
        run.Reverse();
        return run;
    }

    /// Single paragraph numbers in a citation as printed: "364 (b), 456 and 494 to 496" names 364, 456, 494, 495 and 496.
    public static List<string> NumbersIn(string cited)
    {
        var o = new List<string>();
        foreach (Match m in Regex.Matches(Regex.Replace(cited, @"\([^)]*\)", " "), @"(?<a>\d{1,4})(?<s>[A-Z]?)(?:\s*(?:to|-|–)\s*(?<b>\d{1,4}))?", RegexOptions.IgnoreCase))
        {
            int a = int.Parse(m.Groups["a"].Value);
            if (m.Groups["b"].Success && int.Parse(m.Groups["b"].Value) is var b && b > a && b - a <= 30) for (int n = a; n <= b; n++) o.Add(n.ToString());
            else { o.Add(a + m.Groups["s"].Value.ToUpperInvariant()); if (m.Groups["b"].Success) o.Add(m.Groups["b"].Value); }
        }
        return o.Distinct().ToList();
    }
}
