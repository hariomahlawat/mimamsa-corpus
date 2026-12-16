// R1.1: how a statutory passage in an answer stands against current law, for display beside it. Labels never remove or
// hide a passage: repealed law still governs matters its savings provisions keep alive. Each label rests on held text (the
// printed repeal and savings sections) or on the document being the original published text of an instrument also held
// separately. No label is not a statement that the passage is current law.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

/// code: repealed | original_text
public sealed record LawStatusLabel(string Code, string Label, string Text, RelationEvidence? Repeal, RelationEvidence? Savings);

public static class LawStatus
{
    public static LawStatusLabel? For(string docId, StatuteRelations rel, IReadOnlyDictionary<string, DocumentRecord> docs)
    {
        if (rel.FamilyOfDoc.TryGetValue(docId, out var fam) && rel.Notices.TryGetValue(fam, out var ns)
            && ns.FirstOrDefault(n => n.Kind == "repealed_by") is { } rep)
        {
            var sav = ns.FirstOrDefault(n => n.Kind == "savings_transitional");
            return new LawStatusLabel("repealed", "Repealed code", rep.Title + ". " + (sav is null
                ? "It can still matter for events before the repeal took effect: check the date of the act."
                : "It can still apply to earlier acts and pending proceedings under the savings provisions: check the date of the act."),
                rep.Evidence, sav?.Evidence);
        }
        return docs.TryGetValue(docId, out var d) && IsOriginalText(d.DocType, d.Title,
                   docs.Values.Where(x => x.DocType is "act" or "rules" or "regulations").Select(x => x.Title))
            ? new LawStatusLabel("original_text", "Original wording",
                "This is the text as first published. Later amendments are not shown in it: compare the current text of the same provision.", null, null)
            : null;
    }

    /// A notification that is the first publication of an instrument also held as an Act, Rules or Regulations: its title
    /// says "as enacted", or is the same as that instrument's.
    public static bool IsOriginalText(string docType, string? title, IEnumerable<string?> instrumentTitles)
    {
        if (docType != "notification" || string.IsNullOrWhiteSpace(title)) return false;
        return Regex.IsMatch(title, @"\bas\s+enacted\b", RegexOptions.IgnoreCase) || instrumentTitles.Any(t => t is not null && Norm(t) == Norm(title));
    }

    static string Norm(string s) => Regex.Replace(Regex.Replace(s.ToLowerInvariant(), @"[^a-z0-9]+", " ").Trim(), @"^the ", "");
}
