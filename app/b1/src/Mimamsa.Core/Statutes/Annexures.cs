using System.Text.Json;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

/// What a held copy prints below its last numbered provision: an annexure, an appendix, a form, or the reasons given for the Bill.
/// Parents: the numbers of the provisions that refer to it (none when the reference is in another instrument, or there is none).
/// Notice: the line shown wherever a page of it is shown.
public sealed record Annexure(string Name, IReadOnlyList<int> Pages, IReadOnlyList<string> Parents, string Notice);

/// The record of them (Data/annexures.v1.json), read on the page images. An entry holds only for the exact copy it names, so another
/// copy of the same instrument is never labelled by it.
public static class Annexures
{
    static readonly IReadOnlyDictionary<(string Doc, string Copy), IReadOnlyList<Annexure>> All = Load();

    public static IReadOnlyList<Annexure> Of(DocumentRecord d) => All.GetValueOrDefault((d.DocId, d.CopySha)) ?? [];

    /// The lines for `pages`. Words that run over into an annexure, or out of it, are only partly of it: the line then says for which page
    /// it holds, so that the Act's own words on the page before are not called "not part of the Act".
    public static IEnumerable<string> NoticesFor(DocumentRecord d, IReadOnlyList<int> pages) =>
        from a in Of(d) let its = pages.Where(a.Pages.Contains).ToList() where its.Count > 0
        select its.Count == pages.Count ? a.Notice : $"{(its.Count == 1 ? "Page" : "Pages")} {string.Join(", ", its)} only. {a.Notice}";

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
                a.GetProperty("notice").GetString()!)).ToList());
    }
}
