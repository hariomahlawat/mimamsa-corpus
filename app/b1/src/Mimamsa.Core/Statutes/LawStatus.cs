// R1.1: how a statutory passage in an answer stands against current law, for display beside it. Labels never remove or
// hide a passage: repealed law still governs matters its savings provisions keep alive. Each label rests on held text (the
// printed repeal and savings sections) or on the document being the original published text of an instrument also held
// separately. No label is not a statement that the passage is current law.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

/// code: repealed | original_text | later_decision | names_replaced_code | mentions_omitted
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

    /// The label for one shown passage: the document's own label, or else what held text says about the decision or about the
    /// law the passage names. `omitted`: keys ("s.75", "r.25") of Army Act sections and Army Rules the held text prints as omitted.
    public static LawStatusLabel? ForPassage(string docId, string text, StatuteRelations rel, IReadOnlyDictionary<string, DocumentRecord> docs,
                                             IReadOnlyDictionary<string, LaterDecision> later, Func<string, bool> omitted)
    {
        if (For(docId, rel, docs) is { } own) return own;
        if (later.TryGetValue(docId, out var l))
            return new LawStatusLabel("later_decision", "Later decision to read", $"A later Supreme Court decision held here, {l.LaterTitle}" +
                (l.LaterDate is { Length: >= 4 } ld ? $" ({ld[..4]})" : "") + $", is printed as recording this one: “{l.Printed}”. Read it before relying on this passage.",
                new RelationEvidence(l.LaterDocId, l.Page, l.Quote), null);
        var type = docs.TryGetValue(docId, out var d) ? d.DocType : null;
        if (type is "judgment" or "order")
            foreach (var code in Search.CurrentLaw.ReplacedCodesNamed(text))
                if (For(code, rel, docs) is { Code: "repealed" } r)
                    return new LawStatusLabel("names_replaced_code", "Names a replaced code", $"This passage refers to {docs[code].Title}. " + r.Text, r.Repeal, r.Savings);
        // only Army instruments: the same words in another force's rules are about that force's own provision
        if (docId is "act-army-1950" or "rules-army-rules-1954" || type == "regulations" && (docs[docId].Title ?? "").Contains("for the Army", StringComparison.OrdinalIgnoreCase))
            foreach (var m in OmittedMentions(text, omitted))
                if (!Regex.IsMatch(text, @"omitted", RegexOptions.IgnoreCase))
                    return new LawStatusLabel("mentions_omitted", $"Mentions {m.Subject}", m.Text, null, null);
        return null;
    }

    static readonly (string Subject, string Pattern, string Key, string Where)[] OmittedSubjects =
    {
        ("field punishment", @"\bfield\s+punishments?\b", "s.75", "Sections 75 and 76 of the Army Act are printed as omitted"),
        ("the abstract of evidence", @"\babstracts?\s+of\s+(?:the\s+)?evidence\b", "r.25", "Rule 25 of the Army Rules, which provided for an abstract in cases against officers, is printed as omitted"),
    };

    /// Subjects a text mentions whose provision the held Act or Rules print as omitted (nothing is said when that text is not
    /// held). It reports a mention, not a legal effect.
    public static IEnumerable<(string Subject, string Text)> OmittedMentions(string text, Func<string, bool> omitted) =>
        OmittedSubjects.Where(o => omitted(o.Key) && Regex.IsMatch(text, o.Pattern, RegexOptions.IgnoreCase))
                       .Select(o => (o.Subject, $"{o.Where} in the text held here. Check the current provisions before relying on this passage."));

    /// A notification that is the first publication of an instrument also held as an Act, Rules or Regulations: its title
    /// says "as enacted", or is the same as that instrument's.
    public static bool IsOriginalText(string docType, string? title, IEnumerable<string?> instrumentTitles)
    {
        if (docType != "notification" || string.IsNullOrWhiteSpace(title)) return false;
        return Regex.IsMatch(title, @"\bas\s+enacted\b", RegexOptions.IgnoreCase) || instrumentTitles.Any(t => t is not null && Norm(t) == Norm(title));
    }

    static string Norm(string s) => Regex.Replace(Regex.Replace(s.ToLowerInvariant(), @"[^a-z0-9]+", " ").Trim(), @"^the ", "");
}
