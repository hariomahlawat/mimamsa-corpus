// Candidate correspondence between the 2023 criminal codes and the codes they replace (C14 F03). The pairs stand in
// Data/code_correspondence.v1.json, read at development time from the ruled columns of the comparison tables held in this library (Bureau
// of Police Research and Development, ref-bprd-comparison-*) by tools/code_correspondence_from_tables.py. An earlier version read the
// order of the text lines here, at run time, and set about forty sections against the wrong old one.
// Those tables are SECONDARY sources. Every pair is a candidate with its evidence (table, page, row as printed); nothing is verified
// or approved, and a pair never says that two provisions are legally interchangeable.
using System.Text.Json;
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

/// A held comparison table: which family is the new code and which the old (family keys as InstrumentCatalog.FamilyKey).
public sealed record CorrespondenceTable(string DocId, string NewFamily, string OldFamily, string NewName, string OldName, int NewMax);

/// NewProvision: the old-section column itself says "New". Where it shows only a dash or nothing, OldSection is null and NewProvision false.
public sealed record CorrespondenceEdge(string TableDocId, string NewFamily, string OldFamily, string NewName, string OldName,
                                        string NewSection, string NewBase, string? OldSection, IReadOnlyList<string> OldBases,
                                        bool NewProvision, int Page, string RowText);

public static class Correspondence
{
    /// Identified by document id; used only when that document is held and verified, and only for the exact copy that was read.
    public static readonly CorrespondenceTable[] KnownTables =
    {
        new("ref-bprd-comparison-bns-ipc", "no:45 of 2023", "no:45 of 1860", "BNS", "IPC", 358),
        new("ref-bprd-comparison-bnss-crpc", "no:46 of 2023", "no:2 of 1974", "BNSS", "CrPC", 531),
        new("ref-bprd-comparison-bsa-iea", "no:47 of 2023", "no:1 of 1872", "BSA", "IEA", 170),
    };

    static readonly IReadOnlyDictionary<(string Doc, string Copy), IReadOnlyList<CorrespondenceEdge>> All = Load();

    public static string Base(string sec) => Regex.Match(sec, @"^\d{1,3}[A-Z]{0,2}").Value;

    /// The pairs of one held table; null when the held copy is not the one that was read.
    public static IReadOnlyList<CorrespondenceEdge>? Of(string docId, string copySha256) => All.GetValueOrDefault((docId, copySha256));
    public static IReadOnlyList<CorrespondenceEdge>? FromDocument(CorrespondenceTable t, DocumentRecord d) => Of(t.DocId, d.CopySha);

    internal static IReadOnlyDictionary<(string Doc, string Copy), IReadOnlyList<CorrespondenceEdge>> Recorded => All;

    static Dictionary<(string, string), IReadOnlyList<CorrespondenceEdge>> Load()
    {
        using var s = typeof(Correspondence).Assembly.GetManifestResourceStream("Mimamsa.Core.Statutes.Data.code_correspondence.v1.json")
                      ?? throw new InvalidOperationException("the record of corresponding sections is missing from this build");
        using var j = JsonDocument.Parse(s);
        return j.RootElement.GetProperty("tables").EnumerateArray().ToDictionary(
            t => (t.GetProperty("doc_id").GetString()!, t.GetProperty("pdf_sha256").GetString()!),
            t =>
            {
                var k = KnownTables.Single(x => x.DocId == t.GetProperty("doc_id").GetString());
                return (IReadOnlyList<CorrespondenceEdge>)t.GetProperty("rows").EnumerateArray().Select(r =>
                {
                    string V(string n) => r.GetProperty(n).GetString()!;
                    return new CorrespondenceEdge(k.DocId, k.NewFamily, k.OldFamily, k.NewName, k.OldName, V("new"), V("base"), V("kind") == "old" ? V("old") : null,
                        r.GetProperty("old_bases").EnumerateArray().Select(b => b.GetString()!).ToList(), V("kind") == "new", r.GetProperty("page").GetInt32(),
                        string.Join(" | ", new[] { V("new"), V("subject"), V("old") is { Length: > 0 } o ? o : "(blank)", V("summary") }));
                }).ToList();
            });
    }
}
