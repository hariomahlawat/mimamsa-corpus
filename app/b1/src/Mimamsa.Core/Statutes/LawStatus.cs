// R1.1: how a statutory passage in an answer stands against current law, for display beside it. Labels never remove or
// hide a passage: repealed law still governs matters its savings provisions keep alive. Each label rests on held text (the
// printed repeal and savings sections) or on the document being the original published text of an instrument also held
// separately. No label is not a statement that the passage is current law.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

/// code: repealed | repeal_enacted | original_text | commencement | commencement_excepted | status_unsettled | later_decision | names_replaced_code | mentions_omitted
public sealed record LawStatusLabel(string Code, string Label, string Text, RelationEvidence? Repeal, RelationEvidence? Savings);

public static class LawStatus
{
    /// `seen`: whether the caller may see a document (null: every document). A document the caller may not see is never named,
    /// quoted or dated: the warning stays, in general words, so a repealed code never looks current because of a withdrawal.
    /// A consolidated copy shows the law as amended up to some date; none of the held ones is checked for which.
    static string DateOfCopy(string docId) => docId.EndsWith("-consolidated", StringComparison.Ordinal)
        ? "This is a consolidated copy: the date up to which it shows the amendments is not verified. " : "";

    public static LawStatusLabel? For(string docId, StatuteRelations rel, IReadOnlyDictionary<string, DocumentRecord> docs, Func<string, bool>? seen = null)
    {
        bool Ok(RelationEvidence? e) => e is null || seen is null || seen(e.DocId);
        if (rel.FamilyOfDoc.TryGetValue(docId, out var fam) && rel.Notices.TryGetValue(fam, out var ns)
            && ns.FirstOrDefault(n => n.Kind == "repealed_by") is { } rep)
        {
            if (!Ok(rep.Evidence))
                return new LawStatusLabel("repealed", "Repealed code", "This code is recorded here as repealed. It can still matter for events before the repeal took effect: check the date of the act and the current law.", null, null);
            var sav = ns.FirstOrDefault(n => n.Kind == "savings_transitional" && Ok(n.Evidence));
            return new LawStatusLabel("repealed", "Repealed code", rep.Title + ". " + DateOfCopy(docId) + (sav is null
                ? "It can still matter for events before the repeal took effect: check the date of the act."
                : "It can still apply to earlier acts and pending proceedings under the savings provisions: check the date of the act."),
                rep.Evidence, sav?.Evidence);
        }
        if (rel.EnactedRepeals.TryGetValue(docId, out var er))
        {
            const string check = " This library does not record the date that repeal takes effect. Check for a commencement notification. The repealed Act can still matter for earlier events and under the savings provisions.";
            return Ok(er)
                ? new LawStatusLabel("repeal_enacted", "Repeal to check", $"A later Act held here, {docs.GetValueOrDefault(er.DocId)?.Title ?? "another Act"}, says this Act is repealed (page {er.Page})." + check, er, null)
                : new LawStatusLabel("repeal_enacted", "Repeal to check", "A later Act is recorded as repealing this one. It cannot be shown here." + check, null, null);
        }
        return docs.TryGetValue(docId, out var d) && IsOriginalText(d.DocType, d.Title,
                   docs.Values.Where(x => x.DocType is "act" or "rules" or "regulations").Select(x => x.Title))
            ? new LawStatusLabel("original_text", "Original wording",
                "This is the text as first published. Later amendments are not shown in it: compare the current text of the same provision.", null, null)
            : null;
    }

    const string DateSource = "(Date read from the text of the held notification, not from its record.)";

    /// The label for one shown passage: the document's own label, or else what held text says about the decision or about the
    /// law the passage names. `omitted`: the omitted provisions an Army text mentions (OmittedSubjects).
    /// `provisions`: the numbers of the provisions the passage belongs to, when known.
    public static LawStatusLabel? ForPassage(string docId, string text, StatuteRelations rel, IReadOnlyDictionary<string, DocumentRecord> docs,
                                             IReadOnlyDictionary<string, LaterDecision> later, Func<string, IEnumerable<OmittedMention>> omitted,
                                             IReadOnlyCollection<string>? provisions = null, Func<string, bool>? seen = null)
    {
        bool Seen(string id) => seen is null || seen(id);
        // the notification is read for the code itself and for the code it replaced; the source of the date is always stated
        StatuteNotice? Commencement(string family) => rel.Notices.TryGetValue(family, out var l0) ? l0.FirstOrDefault(n => n.Kind == "commencement_notification" && (n.Evidence is null || Seen(n.Evidence.DocId)))?.For(seen) : null;
        if (For(docId, rel, docs, seen) is { } own)
            return own is { Code: "repealed", Repeal: { } by } && rel.FamilyOfDoc.TryGetValue(by.DocId, out var nf) && Commencement(nf) is { } cn
                ? own with { Text = own.Text + " " + cn.Text + " " + DateSource } : own;
        if (rel.FamilyOfDoc.TryGetValue(docId, out var fam) && Commencement(fam) is { } own2)
        {
            // a passage of a section the notification excepts is never labelled as in force from its date. Sections are matched
            // within this Act only: `provisions` are this document's own numbers, and "106(2)" as a schedule entry is another Act's
            var ex = rel.Commencements.TryGetValue(fam, out var c0) ? c0.Excepted.FirstOrDefault(n => n.Contains('(')
                ? Regex.IsMatch(text, @"(?<![\d.])(?<!\bsections?\s+)" + Regex.Escape(n).Replace(@"\(", @"\s*\("))
                : provisions is { Count: > 0 } ? provisions.Contains(n) : Regex.IsMatch(text, @"(?:^|\n)\s*" + n + @"\.\s")) : null;
            if (ex is not null)
                return new LawStatusLabel("commencement_excepted", "Not covered by the commencement date", $"This passage concerns section {ex}, which the commencement notification excepts in part. " + own2.Text +
                    " " + DateSource + " This library's reading of that notification does not show when the excepted part comes into force: check for a later notification.", own2.Evidence, null);
            return new LawStatusLabel("commencement", "Commencement", own2.Text + " " + DateSource + " Which code governs a matter depends on its dates and the savings provisions.", own2.Evidence, null);
        }
        if (docs.TryGetValue(docId, out var rec) && !rec.IsCaseLaw && rec.CorpusStatus == "unknown" && rec.CorpusStatusNote is { Length: > 0 } note)
            return new LawStatusLabel("status_unsettled", "Status not settled", note, null, null);
        if (later.TryGetValue(docId, out var hid) && !Seen(hid.LaterDocId))
            return new LawStatusLabel("later_decision", "Later decision to check", "A later decision is recorded as departing from this one. It cannot be shown here: check the current position before relying on this passage.", null, null);
        if (later.TryGetValue(docId, out var l))
            return new LawStatusLabel("later_decision", "Later decision to read", $"A later Supreme Court decision held here, {l.LaterTitle}" +
                (l.LaterDate is { Length: >= 4 } ld ? $" ({ld[..4]})" : "") + (RelationEvidence.MayQuote(docs.GetValueOrDefault(l.LaterDocId)) ? $", is printed as recording this one: “{l.Printed}”." : ", is recorded as departing from this one.") + " Read it before relying on this passage.",
                new RelationEvidence(l.LaterDocId, l.Page, l.Quote), null);
        var type = docs.TryGetValue(docId, out var d) ? d.DocType : null;
        // only Army instruments: the same words in another force's rules are about that force's own provision
        if (docId is OmittedSubjects.Act or OmittedSubjects.Rules || type == "regulations" && (docs[docId].Title ?? "").Contains("for the Army", StringComparison.OrdinalIgnoreCase))
            if (omitted(text).FirstOrDefault(x => Seen(x.Provision.DocId)) is { } m)
                return new LawStatusLabel("mentions_omitted", $"Mentions “{m.Subject}”", m.Text, new RelationEvidence(m.Provision.DocId, m.Provision.Page, m.Provision.Heading), null);
        // the successor codes name the code they repeal; that is not a use of it
        if (docId is not ("act-bns-2023" or "act-bnss-2023" or "act-bsa-2023"))
            foreach (var code in Search.CurrentLaw.ReplacedCodesNamed(text))
                if (For(code, rel, docs, seen) is { Code: "repealed" } r)
                    return new LawStatusLabel("names_replaced_code", "Names a replaced code", (Seen(code) ? $"This passage refers to {docs[code].Title}. " : "This passage refers to a code that has been replaced. ") + r.Text, r.Repeal, r.Savings);
        return null;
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
