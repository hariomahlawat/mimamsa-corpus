// R1.1 annotated provision view: what the library holds about one section, rule or regulation, put in plain words.
// Everything here is read from held text or from the automated version and citation candidates; none of it is a legal
// finding. A provision is never called "in force": the view says what is printed, what is recorded, and what is missing.
using System.Runtime.CompilerServices;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Graph;
using Mimamsa.Core.Search;

namespace Mimamsa.Core.Statutes;

/// One recorded version of a provision. Change: what the instrument did; When: what is known about the date it took
/// effect, with its basis; HeldPages: held copies that print it; InstrumentHeld: false when the copy is not in the library.
public sealed record ProvisionChange(string Kind, string Change, string Instrument, string? InstrumentDate, string When, bool DateStated,
                                     bool InstrumentHeld, IReadOnlyList<ResolvedEvidence> HeldPages, IReadOnlyList<string> Savings, bool Conflicting);

public sealed record ProvisionStatus(string Code, string Label, string Text);

public sealed record ProvisionCitation(string DocId, int? Page, string? Quote, int Mentions);

public static partial class ProvisionDossier
{
    /// Kinds that change a provision. The others are editions of the same instrument, not another instrument.
    public static bool IsChange(string kind) => Changing.Contains(kind);
    static readonly string[] Changing = ["amendment_words", "substitution", "insertion", "omission", "repeal", "repeal_with_savings"];

    /// What the reader must know about the held copy before relying on its wording: incomplete or unchecked completeness,
    /// and any other reason it may not be quoted. The same statements as in the document reader. Empty for a quotable copy.
    public static List<string> SourceNotices(DocumentRecord d) =>
        new[] { SourceCompleteness.DiscoveryNotice(d),
                d.QuoteRefusal is SourceCompleteness.RefusalIncomplete or SourceCompleteness.RefusalNotEstablished ? null : SourceCompleteness.QuoteRefusalNotice(d) }
            .OfType<string>().Distinct().ToList();

    /// Shown in place of an instrument the caller may not see.
    public const string Withheld = "an instrument that cannot be shown here";

    /// The history as one caller may see it. A change made by an instrument the caller may not see keeps its place and kind,
    /// without the instrument's name, date, words or savings.
    public static List<ProvisionChange> History(GenerationStore g, ProvisionUnit u, Func<string, bool> seen)
    {
        var hidden = g.Documents.Values.Where(d => !d.IsCaseLaw && !seen(d.DocId)).ToList();
        return History(g.ProvisionVersions, GraphIds.InstrumentCode(u.DocId), u.Kind, u.Number, v => NamesHidden(v, hidden, seen));
    }

    /// True when the record comes from, or names, an instrument in `hidden`: by its own evidence, else by title or number.
    public static bool NamesHidden(ProvisionVersion v, IReadOnlyList<DocumentRecord> hidden, Func<string, bool> seen)
    {
        if (v.Evidence.Any(e => e.DocId is not null && e.Role != "government_compilation" && !seen(e.DocId))) return true;
        if (hidden.Count == 0) return false;
        static string N(string? s) => " " + Regex.Replace((s ?? "").ToLowerInvariant(), "[^a-z0-9]+", " ").Trim() + " ";
        var said = N(v.Raw["created_by"]?["instrument"]?.ToString() + " " + v.ChangeSummary + " " + v.Raw["savings_transitional"]?.ToJsonString());
        return hidden.Any(d => N(d.Title) is { Length: > 14 } t && said.Contains(t.StartsWith(" the ") ? t[4..] : t)
                            || Regex.IsMatch(d.Number ?? "", @"^\s*\d+\s+of\s+\d{4}\s*$") && said.Contains(N(d.Number)));
    }

    public static List<ProvisionChange> History(IEnumerable<ProvisionVersion> versions, string code, string kind, string number, Func<ProvisionVersion, bool>? withheld = null) =>
        versions.Where(v => GraphIds.CodeFromA4Family(v.Family) == code && v.Provision.Trim().Equals($"{kind}.{number}", StringComparison.OrdinalIgnoreCase))
                .Select((v, i) => (v, i)).OrderBy(x => x.v.VersionId, StringComparer.Ordinal).ThenBy(x => x.i).Select(x => Change(x.v, withheld?.Invoke(x.v) == true)).ToList();

    static ProvisionChange Change(ProvisionVersion v, bool withheld)
    {
        var c = v.Raw["created_by"]; string? Str(JsonNode? n) => n is JsonValue x && x.TryGetValue<string>(out var s) && s.Length > 0 ? s : null;
        var what = v.VersionKind switch
        {
            "as_enacted" => "As first enacted", "as_notified" => "As first notified", "amendment_words" => "Words changed", "substitution" => "Replaced",
            "insertion" => "Inserted", "omission" => "Omitted", "repeal" => "Repealed", "repeal_with_savings" => "Repealed, with savings",
            "commencement" => "Brought into force", _ => "Recorded edition",
        };
        if (withheld) return new(v.VersionKind, what, Withheld, null, "The date it took effect cannot be shown here.", false, true, [], [], false);
        // the record's own wording, without its notes to checkers ("wording as printed in ..., not reproduced here")
        var detail = Changing.Contains(v.VersionKind) ? Regex.Replace(v.ChangeSummary ?? "", @"\s+-\s+wording as printed.*$|:\s*not seen\s*$", "", RegexOptions.Singleline).Trim() : "";
        var retro = Str(v.Raw["retrospective_deemed_effect_from"]);
        string D(string? iso) => DateOnly.TryParseExact(iso, "yyyy-MM-dd", out var d) ? d.ToString("d MMMM yyyy", System.Globalization.CultureInfo.InvariantCulture) : iso ?? "a date not recorded";
        var (when, stated) = v.EffectiveFromStatus switch
        {
            "STATED_IN_INSTRUMENT" when v.EffectiveFromDate is not null => ($"From {D(v.EffectiveFromDate)}, as the instrument states.", true),
            "STATED_IN_INSTRUMENT_DATE_FROM_INFERRED_MASTHEAD" when v.EffectiveFromDate is not null => ($"From {D(v.EffectiveFromDate)}, taken from the date printed on the Gazette issue.", false),
            "STATED_DEEMED_IN_INSTRUMENT" => ($"Treated as having effect from {(retro is null ? "an earlier date" : D(retro))}, as the instrument states.", true),
            "REPORTED_IN_COMPILATION_ONLY" => ($"From {D(v.ReportedDate)} according to the printed compilation. The instrument fixing that date is not confirmed here.", false),
            "NOT_STATED_PENDING_ADVICE" => ("The held text of the instrument does not state when this took effect.", false),
            "INSTRUMENT_NOT_HELD" => ("The instrument is not held, so the date is not confirmed.", false),
            "DISPUTED_PRESERVE_BOTH" => ("Sources disagree about the date.", false),
            _ => ("The date it took effect is not established.", false),
        };
        var held = v.Evidence.Where(e => e.DocId is not null).ToList();
        // the amending instrument itself; for the first version, the principal text
        bool own = held.Any(e => Changing.Contains(v.VersionKind) ? e.Role == "amending_instrument" : e.Role is "principal_as_notified" or "principal_as_enacted");
        var sav = (v.Raw["savings_transitional"] as JsonArray ?? []).Select(s => Str(s?["summary"])).Where(s => s is not null).Select(s => s!).ToList();
        return new(v.VersionKind, detail.Length > 0 ? what + ": " + detail : what, Str(c?["instrument"]) ?? "Instrument not recorded",
                   Str(c?["instrument_date"]), when, stated, own, held, sav, (v.Raw["conflicts"] as JsonArray)?.Count > 0);
    }

    /// What the top line says. Never "in force": absence of a recorded change is stated as exactly that.
    public static ProvisionStatus Status(bool printedOmitted, IReadOnlyList<ProvisionChange> history, LawStatusLabel? code, string? caution = null, string? printed = null)
    {
        if (caution is not null) return new("unverified", "Amendments not verified", caution);
        if (code is { Code: "repealed" }) return new("repealed", "Repealed code", code.Text);
        if (code is { Code: "repeal_enacted" }) return new("repeal_enacted", code.Label, code.Text);
        var omission = history.LastOrDefault(h => h.Kind is "omission" or "repeal" or "repeal_with_savings");
        if (printedOmitted)
            return new("omitted", "Omitted", omission is null
                ? "The held text prints this provision as omitted. The instrument that removed it is not recorded here. Earlier events may still be governed by it."
                : $"Removed by {omission.Instrument}. {omission.When} {(omission.DateStated || PrintedDate(printed) is not { } on ? "" : $"The held compilation prints {on} as the date. ")}Earlier events may still be governed by it.");
        if (omission is not null && history[^1] == omission)
            return new("conflict", "Records disagree", $"{omission.Instrument} is recorded as removing this provision, but the held text still prints it. Check both before relying on it.");
        var last = history.LastOrDefault(h => Changing.Contains(h.Kind));
        if (last is not null)
            return new("amended", last.Kind == "insertion" ? "Added by amendment" : "Amended", $"Latest change recorded here: {last.Instrument}. {last.When}");
        return new("no_change", "No amendment recorded", "The library records no amendment to this provision. Its amendment history may be incomplete, so this does not confirm it is unchanged.");
    }

    /// The date a compilation prints beside a removed provision ("(w.e.f. 6-9-1992)"), in words. Null when it prints none, or more than one.
    public static string? PrintedDate(string? text)
    {
        var all = WithEffect().Matches(text ?? "").Select(m => (D: int.Parse(m.Groups["d"].Value), M: int.Parse(m.Groups["m"].Value), Y: int.Parse(m.Groups["y"].Value))).Distinct().ToList();
        return all.Count == 1 && all[0] is var (d, m, y) && m is >= 1 and <= 12 && y >= 1 && d >= 1 && d <= DateTime.DaysInMonth(y, m)
            ? new DateOnly(y, m, d).ToString("d MMMM yyyy", System.Globalization.CultureInfo.InvariantCulture) : null;
    }
    [GeneratedRegex(@"w\.\s*e\.\s*f\.\s*(?<d>\d{1,2})[-./](?<m>\d{1,2})[-./](?<y>\d{4})", RegexOptions.IgnoreCase)] private static partial Regex WithEffect();

    /// In a scan, numbers missing between this provision and the next were not read: their text stands under this one. Null otherwise.
    public static string? GapNotice(DocumentRecord d, string number, string? next)
    {
        static int N(string? s) => int.TryParse(Regex.Match(s ?? "", @"^\d+").Value, out var n) ? n : 0;
        int a = N(number), b = N(next);
        if (a == 0 || b - a < 2 || ServiceRegulations.Is(d) || !d.Pages.Values.Any(p => p.Method == "ocr")) return null;
        return (b - a == 2 ? $"Number {a + 1} was" : $"Numbers {a + 1} to {b - 1} were") + " not found when this scan was read. That text may appear below as part of this provision. Check the original page.";
    }

    /// The held Regulations volume prints this paragraph number with no text.
    public static bool PrintedBlank(DocumentRecord d, string number) =>
        ServiceRegulations.Is(d) && int.TryParse(number, out var n) && Split.GetValue(d, ProvisionSegmenter.Segment).Blank.Contains(n);

    // ---- held text
    static readonly ConditionalWeakTable<DocumentRecord, SegmentedDocument> Split = new();
    internal static SegmentedDocument Segmented(DocumentRecord d) => Split.GetValue(d, ProvisionSegmenter.Segment);

    /// The provision as printed in the held copy, as paragraphs. Page markers and hard line wraps are removed; no words are.
    /// Every page the printed text of a provision spans (its start page when it cannot be segmented).
    public static IReadOnlyList<int> ProvisionPages(DocumentRecord d, ProvisionUnit u)
    {
        var seg = Split.GetValue(d, ProvisionSegmenter.Segment);
        var sp = seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage)
                 ?? seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase));
        var pages = sp is null ? [] : seg.PagesSpanned(sp.Start, sp.NotesStart).ToList();
        return pages.Count == 0 ? [u.StartPage] : pages;
    }

    public static List<string> Paragraphs(DocumentRecord d, ProvisionUnit u)
    {
        var seg = Split.GetValue(d, ProvisionSegmenter.Segment);
        var sp = seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage)
                 ?? seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase));
        return sp is null ? [] : Paragraphs(seg.ProvisionText(sp));
    }

    /// The provision's paragraphs fit to offer as a quotation: each page's slice of the held text is masked by its exact
    /// source offset on that page (DocumentRecord.QuoteText) before paragraphs are merged, so a withheld passage on one
    /// page never masks wording on another (Codex PR 157). Unaffected text is identical to Paragraphs(d, u).
    public static List<string> QuotableParagraphs(DocumentRecord d, ProvisionUnit u)
    {
        var seg = Split.GetValue(d, ProvisionSegmenter.Segment);
        var sp = seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase) && p.StartPage == u.StartPage)
                 ?? seg.Provisions.FirstOrDefault(p => p.Number.Equals(u.Number, StringComparison.OrdinalIgnoreCase));
        if (sp is null) return [];
        if (d.RestrictedPassages.Count == 0) return Paragraphs(seg.ProvisionText(sp));
        var sb = new System.Text.StringBuilder();
        for (int i = 0; i < seg.PageOffsets.Count; i++)
        {
            int pStart = seg.PageOffsets[i], pEnd = i + 1 < seg.PageOffsets.Count ? seg.PageOffsets[i + 1] : seg.Text.Length;
            int a = Math.Max(sp.Start, pStart), b = Math.Min(sp.NotesStart, pEnd);
            if (a >= b) continue;
            int page = seg.PageNumbers[i], textEnd = pStart + (d.Pages.TryGetValue(page, out var pt) ? pt.Text.Length : 0);
            int c = Math.Min(b, textEnd);   // the segmenter appends a newline after a page: it is not page text
            sb.Append(c > a ? d.QuoteText(page, seg.Text[a..c], a - pStart) : "").Append(seg.Text[Math.Max(a, c)..b]);
        }
        return Paragraphs(sb.ToString());
    }

    /// A Gazette print of an Act that starts on a date still to be notified when it was printed. Null otherwise.
    public static string? CommencementNotice(DocumentRecord d) => Split.GetValue(d, ProvisionSegmenter.Segment) is { MarginHeadings: true } seg
        && seg.Provisions.FirstOrDefault(p => p.Number == "1") is { } one && NotifiedStart().IsMatch(seg.ProvisionText(one))
        ? "Section 1 leaves the starting date of this Act to a Government notification, and this first print cannot show it. Check that the Act and this provision are in force, and from what date."
        : null;
    [GeneratedRegex(@"\bcome\s+into\s+force\s+on\s+such\s+dates?\s+as\s+the\s+Central\s+Government\s+may\b", RegexOptions.IgnoreCase)] private static partial Regex NotifiedStart();

    /// A copy whose section headings are printed in the margin: what that does to the text shown. Null otherwise.
    public static string? LayoutNotice(DocumentRecord d) => Split.GetValue(d, ProvisionSegmenter.Segment) is { MarginHeadings: true } seg
        ? (seg.Unread.Count == 0 ? "" : $"The number of section {string.Join(", ", seg.Unread)} could not be read, so its words stand at the end of the section before it. ") + "This copy is the Gazette print, which puts section headings in the margin. Headings and page lines may appear out of place in the text below, and a heading there may belong to another section. Check the original page."
        : null;

    public static List<string> Paragraphs(string text)
    {
        var outp = new List<string>();
        foreach (var raw in PageMark().Replace(text, "\n").Replace("\r", "").Split('\n'))
        {
            var line = Regex.Replace(raw, @"\s+", " ").Trim();
            if (line.Length == 0) { if (outp.Count > 0 && outp[^1].Length > 0) outp.Add(""); continue; }
            bool starts = outp.Count == 0 || outp[^1].Length == 0 || Clause().IsMatch(line);
            if (starts) { if (outp.Count > 0 && outp[^1].Length == 0) outp[^1] = line; else outp.Add(line); }
            else outp[^1] += " " + line;
        }
        // a blank line inside a sentence is a page or column break, not a paragraph
        for (int i = outp.Count - 1; i > 0; i--)
            if (outp[i].Length == 0) outp.RemoveAt(i);
            else if (char.IsLower(outp[i][0]) && !".:;".Contains(outp[i - 1].LastOrDefault('.'))) { outp[i - 1] += " " + outp[i]; outp.RemoveAt(i); }
        return outp;
    }

    [GeneratedRegex(@"\[\[page \d+\]\]")] private static partial Regex PageMark();
    [GeneratedRegex(@"^(?:\((?:\d{1,2}[A-Z]?|[a-z]{1,3}|[ivx]{1,5})\)|Provided\b|Explanation\b|Illustrations?\b|Note\b)")] private static partial Regex Clause();

    // ---- judgments citing a provision
    static readonly ConditionalWeakTable<GenerationStore, Dictionary<string, List<ProvisionCitation>>> Cited = new();

    /// Judgments whose text was found to cite or quote the provision (automated candidates), one entry per judgment at its
    /// first mention. A citation says nothing about how the judgment treated the provision.
    public static IReadOnlyList<ProvisionCitation> CitedBy(GenerationStore g, ProvisionUnit u) =>
        Cited.GetValue(g, x => Index(x.Documents.Values)).GetValueOrDefault(GraphIds.Provision(GraphIds.InstrumentCode(u.DocId), u.Kind, u.Number)) ?? [];

    public static Dictionary<string, List<ProvisionCitation>> Index(IEnumerable<DocumentRecord> docs)
    {
        var found = new Dictionary<string, List<ProvisionCitation>>(StringComparer.OrdinalIgnoreCase);
        foreach (var d in docs.Where(d => d.IsCaseLaw))
            foreach (var grp in d.Candidates.Where(c => c.Type == "graph_edge" && c.Payload["relation"]?.GetValue<string>() is EdgeType.CitesProvision or EdgeType.QuotesProvision)
                                 .Select(c => (Node: c.Payload["target"]?["node_id"]?.GetValue<string>(), Anchor: c.Anchors.FirstOrDefault()))
                                 .Where(x => x.Node?.StartsWith("PROV:", StringComparison.Ordinal) == true).GroupBy(x => x.Node!))
            {
                var first = grp.OrderBy(x => x.Anchor?.Page ?? int.MaxValue).First().Anchor;
                (found.TryGetValue(grp.Key, out var l) ? l : found[grp.Key] = []).Add(new(d.DocId, first?.Page, first?.Quote, grp.Count()));
            }
        return found;
    }
}
