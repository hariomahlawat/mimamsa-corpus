using System.Text.Json;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

/// What a held copy prints below its last numbered provision: an annexure, an appendix, a form, or the reasons given for the Bill.
/// Parents: the numbers of the provisions that refer to it (none when the reference is in another instrument, or there is none).
/// Notice: the line shown wherever a page of it is shown. Beside: said beside the link at the provisions that refer to it, where the link alone would mislead.
/// Elsewhere: provisions of another held book that refer to it ("document#number").
public sealed record Annexure(string Name, IReadOnlyList<int> Pages, IReadOnlyList<string> Parents, string Notice, string? Beside = null, IReadOnlyList<string>? Elsewhere = null);

/// The record of them (Data/annexures.v1.json), read on the page images. An entry holds only for the exact copy it names, so another
/// copy of the same instrument is never labelled by it.
public static class Annexures
{
    static readonly IReadOnlyDictionary<(string Doc, string Copy), IReadOnlyList<Annexure>> All = Load();

    public static IReadOnlyList<Annexure> Of(DocumentRecord d) => KindHasProvisions(d) ? All.GetValueOrDefault((d.DocId, d.CopySha)) ?? [] : [];
    /// A library that holds the book as another kind of document (an older one lists Part I of the Pension Regulations among the judgments) has no provisions to return to.
    /// What a provision refers to in another held book: the book, and the entry of its record.
    public static IEnumerable<(DocumentRecord Book, Annexure Entry)> InOtherBooks(IReadOnlyDictionary<string, DocumentRecord> held, string doc, string number) =>
        from id in All.Keys.Select(k => k.Doc).Distinct() where id != doc && held.ContainsKey(id) let book = held[id]
        from a in Of(book) where a.Elsewhere?.Contains($"{doc}#{number}", StringComparer.OrdinalIgnoreCase) == true select (book, a);
    static bool KindHasProvisions(DocumentRecord d) => d.DocType is not ("judgment" or "order");

    /// The lines for `pages`. Words that run over into an annexure, or out of it, are only partly of it: the line then says for which page
    /// it holds, so that the Act's own words on the page before are not called "not part of the Act".
    public static IEnumerable<string> NoticesFor(DocumentRecord d, IReadOnlyList<int> pages) =>
        from a in Of(d) let its = pages.Where(a.Pages.Contains).ToList() where its.Count > 0
        select its.Count == pages.Count ? a.Notice : $"{(its.Count == 1 ? "Page" : "Pages")} {string.Join(", ", its)} only. {a.Notice}";

    /// The provisions that refer to what stands on this page, to go back to them from it.
    public static IEnumerable<(string Label, string Number)> ParentsAt(DocumentRecord d, int page) =>
        Of(d).Where(a => a.Pages.Contains(page)).SelectMany(a => a.Parents).Distinct().Select(n => ((d.DocType == "rules" ? "Rule " : "Regulation ") + n, n));

    /// What the record says that this library does not bear out: a parent that is not a provision of the held copy (its link would be
    /// missing without a word), or a page the copy does not have. Asked when an evaluation build is made.
    public static IReadOnlyList<string> Unresolved(IEnumerable<DocumentRecord> docs, IEnumerable<(string Doc, string Number)> provisions)
    {
        var units = provisions.ToHashSet();
        return (from d in docs from a in Of(d)
                from w in a.Parents.Where(p => !units.Contains((d.DocId, p))).Select(p => $"no provision {p}").Concat(a.Pages.Where(p => p < 1 || p > d.PageCount).Select(p => $"no page {p}"))
                select $"{d.DocId}: {a.Name}: {w}")
            .Concat(from d in docs from a in Of(d) from e in a.Elsewhere ?? [] let at = e.Split('#') where units.Any(u => u.Doc == at[0]) && !units.Contains((at[0], at[1])) select $"{d.DocId}: {a.Name}: no provision {e}").ToList();
    }

    internal static IReadOnlyDictionary<(string Doc, string Copy), IReadOnlyList<Annexure>> Recorded => All;

    static Dictionary<(string, string), IReadOnlyList<Annexure>> Load()
    {
        using var s = typeof(Annexures).Assembly.GetManifestResourceStream("Mimamsa.Core.Statutes.Data.annexures.v1.json")
                      ?? throw new InvalidOperationException("the record of annexures is missing from this build");
        using var j = JsonDocument.Parse(s);
        return j.RootElement.GetProperty("documents").EnumerateArray().ToDictionary(
            d => (d.GetProperty("doc_id").GetString()!, d.GetProperty("copy_sha256").GetString()!),
            d => (IReadOnlyList<Annexure>)d.GetProperty("annexures").EnumerateArray().Select(a => new Annexure(a.GetProperty("name").GetString()!,
                a.GetProperty("pages").EnumerateArray().Select(p => p.GetInt32()).ToList(), a.GetProperty("parents").EnumerateArray().Select(p => p.GetString()!).ToList(),
                a.GetProperty("notice").GetString()!, a.TryGetProperty("beside", out var b) ? b.GetString() : null,
                a.TryGetProperty("elsewhere", out var o) ? o.EnumerateArray().Select(x => x.GetString()!).ToList() : null)).ToList());
    }
}
