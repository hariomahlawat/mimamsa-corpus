// R1.1: rules that exist in several editions where which one applies is not settled. The facts come from the library's own
// status notes ("Three editions are known (1982, 2008, 2023); ..."), never from a list here. The answer names each held
// edition with its dates and each known edition that is not held, and labels none as governing.
// Also: the pages of a held document whose text is not served (poor recognition), so silence is not read as absence.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

public sealed record HeldEdition(string DocId, string Title, string Year, string? IssueDate, string? EffectiveDate, string? Note, bool TextUsed = true);
/// TextUsed false: the copy's text may not be quoted or excerpted here, so an answer holds no passage from it.
/// Source: whose recorded status note names the editions; nothing is inferred from titles or citations.
public sealed record EditionSet(string Name, IReadOnlyList<HeldEdition> Held, IReadOnlyList<string> NotHeld, string Source)
{
    public const string Text = "Which edition applies turns on the dates of the case. Links between the editions are recorded here only as proposals awaiting legal review, and no edition is marked as governing.";
}
public sealed record UnreadPages(string DocId, string Title, string Pages);

public static partial class Editions
{
    [GeneratedRegex(@"\beditions are known \((?<y>\d{4}(?:,\s*\d{4})+)\)", RegexOptions.IgnoreCase)] private static partial Regex Known();

    /// Sets whose name ("Entitlement Rules") is in the question or one of whose editions is among `shown`.
    public static List<EditionSet> For(string question, IEnumerable<string> shown, IEnumerable<DocumentRecord> visible, Func<DocumentRecord, bool>? usable = null)
    {
        var ids = shown.ToHashSet(StringComparer.Ordinal);
        return visible.Where(d => d.DocType is "rules" or "regulations" && d.Title is not null && d.CorpusStatusNote is not null)
            .Select(d => (d, m: Known().Match(d.CorpusStatusNote!))).Where(x => x.m.Success)
            .GroupBy(x => (Name: Name(x.d.Title!), Years: Regex.Replace(x.m.Groups["y"].Value, @"\s", "")))
            .Where(g => g.Any(x => ids.Contains(x.d.DocId)) || Regex.IsMatch(question, @"\b" + Regex.Escape(g.Key.Name) + @"\b", RegexOptions.IgnoreCase)
                        || g.Any(x => Part(x.d.Title!) is var part && part.Contains(' ') && question.Contains(part, StringComparison.OrdinalIgnoreCase)))
            .Select(g =>
            {
                var years = g.Key.Years.Split(',');
                var held = g.Select(x => new HeldEdition(x.d.DocId, x.d.Title!, years.LastOrDefault(y => x.d.Title!.Contains(y)) ?? "", x.d.IssueDate, x.d.EffectiveDate, x.d.CorpusStatusNote, usable?.Invoke(x.d) ?? true))
                            .OrderByDescending(h => h.Year, StringComparer.Ordinal).ToList();
                return new EditionSet(g.Key.Name, held, years.Where(y => held.All(h => h.Year != y)).ToList(),
                    "The list of editions comes from this library's recorded status note on " + string.Join(" and ", held.Select(h => $"the {h.Year} edition")) + ".");
            }).ToList();
    }

    /// A second work printed with an edition ("..., with the Guide to Medical Officers, 2023"), without its year.
    static string Part(string title) => Regex.Match(title, @"\bwith the (?<p>[A-Z][^,]+)").Groups["p"].Value.Trim();
    static string Name(string title) { int i = title.IndexOf(" for ", StringComparison.OrdinalIgnoreCase); return i > 0 ? title[..i] : title; }

    /// Acts, Rules and Regulations among `docs` with pages that have no served text.
    public static List<UnreadPages> Unread(IEnumerable<DocumentRecord> docs) =>
        docs.Where(d => d.DocType is "act" or "rules" or "regulations" && d.Pages.Count > 0 && d.PageCount > d.Pages.Count)
            .Select(d => new UnreadPages(d.DocId, d.Title ?? d.DocId, Ranges(Enumerable.Range(1, d.PageCount).Where(p => !d.Pages.ContainsKey(p))))).Where(u => u.Pages.Length > 0).ToList();

    /// "20-35, 62, 63" style list of ascending page numbers.
    public static string Ranges(IEnumerable<int> pages)
    {
        var outp = new List<string>(); int a = -1, b = -1;
        void Close() { if (a > 0) outp.Add(b == a ? $"{a}" : $"{a}–{b}"); }
        foreach (var p in pages) { if (p == b + 1 && a > 0) b = p; else { Close(); a = b = p; } }
        Close();
        return string.Join(", ", outp);
    }
}
