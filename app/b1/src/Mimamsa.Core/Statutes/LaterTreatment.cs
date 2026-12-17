// R1.1: later Supreme Court decisions that the official reports record as departing from an earlier one. The Supreme Court
// Reports print a case-law table ("[2015] 4 SCR 676 – held not correct law"). Where such an entry stands in a held, later
// judgment and its citation is the one printed at the head of exactly one other held judgment, that earlier judgment is
// labelled with the printed words and a link to them. Nothing is inferred: no table entry, no label, and no label is not a
// statement that a decision is still good law.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

/// Printed: the words of the later report about the earlier decision, e.g. "held not correct law".
public sealed record LaterDecision(string LaterDocId, string LaterTitle, string? LaterDate, int Page, string Printed, string Quote);

public static partial class LaterTreatment
{
    const string Scr = @"\[(?<y>\d{4})\]\s*(?<s>Supp(?:l)?\.?)?\s*(?:\(?(?<v>\d{1,2})\)?)?\s*(?<s2>Supp(?:l)?\.?)?\s*S\.?\s?C\.?\s?R\.?\s*(?<p>\d{1,4})";
    [GeneratedRegex(Scr, RegexOptions.IgnoreCase)] private static partial Regex Cite();
    [GeneratedRegex(Scr + @"\s*[–—:,-]?\s*(?<t>held\s+(?:to\s+be\s+)?not\s+(?:to\s+be\s+)?(?:correct|good)\s+law|(?:partly\s+|impliedly\s+|stands?\s+|stood\s+)?overruled|held\s+(?:to\s+be\s+)?per\s+incuriam)\b", RegexOptions.IgnoreCase)]
    private static partial Regex Entry();

    static string Key(Match m) => $"{m.Groups["y"].Value}|{(m.Groups["s"].Success || m.Groups["s2"].Success ? "s" : "")}|{m.Groups["v"].Value.TrimStart('0')}|{m.Groups["p"].Value}";

    /// Earlier doc id -> the later decision recording its treatment. `head` is a judgment's opening text, `pages` its text.
    public static Dictionary<string, LaterDecision> Build(IEnumerable<(string DocId, string Title, string? Date, string Head, Func<IEnumerable<(int Page, string Text)>> Pages)> judgments)
    {
        var js = judgments.ToList();
        var byCite = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var j in js)
            if (Cite().Match(j.Head) is { Success: true } m) (byCite.TryGetValue(Key(m), out var l) ? l : byCite[Key(m)] = new()).Add(j.DocId);
        var date = js.ToDictionary(j => j.DocId, j => j.Date, StringComparer.Ordinal);
        var outp = new Dictionary<string, LaterDecision>(StringComparer.Ordinal);
        foreach (var j in js)
            foreach (var (page, text) in j.Pages())
                foreach (Match m in Entry().Matches(text))
                {
                    if (!byCite.TryGetValue(Key(m), out var targets) || targets.Count != 1 || targets[0] == j.DocId) continue;
                    if (j.Date is null || date[targets[0]] is not { } d || string.CompareOrdinal(d, j.Date) >= 0) continue;   // only a later decision
                    if (outp.TryGetValue(targets[0], out var had) && string.CompareOrdinal(had.LaterDate, j.Date) >= 0) continue;
                    outp[targets[0]] = new LaterDecision(j.DocId, j.Title, j.Date, page, Regex.Replace(m.Groups["t"].Value, @"\s+", " ").ToLowerInvariant(),
                                                         Regex.Replace(m.Value, @"\s+", " "));
                }
        return outp;
    }

    /// The Supreme Court judgments of a generation that are served; text is read once, on first use.
    public static Dictionary<string, LaterDecision> Build(GenerationStore g) =>
        Build(g.Documents.Values.Where(d => d.DocType == "judgment" && d.DocId.StartsWith("sc-", StringComparison.Ordinal) && d.Publication == "PUBLISHED" && d.AccessMarking is null && d.Pages.Count > 0)
            .Select(d => (d.DocId, d.Title ?? d.DocId, d.IssueDate, Head(d), (Func<IEnumerable<(int, string)>>)(() => d.Pages.OrderBy(p => p.Key).Select(p => (p.Key, p.Value.Text))))));

    static string Head(DocumentRecord d) { var t = d.Pages[d.Pages.Keys.Min()].Text; return t.Length > 400 ? t[..400] : t; }
}
