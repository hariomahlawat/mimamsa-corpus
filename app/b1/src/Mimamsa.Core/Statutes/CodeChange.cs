// R1.1: the change of the general criminal codes, shown beside an answer that concerns one of them. For each pair the answer
// names both codes, when the new one commences (from the held notification), and the printed repeal and savings text. It
// never says which code governs: that turns on dates and on the savings provisions. Everything comes from StatuteRelations.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

public sealed record CodePair(string OldDocId, string OldTitle, string NewDocId, string NewTitle, string? Commencement, RelationEvidence? CommencementEvidence,
                              RelationEvidence? Repeal, RelationEvidence? Savings, NamedProvision? OldProvision = null, NamedProvision? NewProvision = null);

/// A provision of one code whose whole printed heading is in the question. Found by words, not by a correspondence table.
public sealed record NamedProvision(string Number, string Heading, int Page);

public static class CodeChange
{
    public const string Text = "Which code applies turns on the date of the conduct or the stage of the proceeding, and on the savings provisions. This is not decided here.";

    static readonly (string Old, string New, Regex Name)[] Pairs =
    {
        ("act-ipc-1860", "act-bns-2023", R(@"\b(?:IPC|BNS|Penal\s+(?:Code|law|provisions?)|Nyaya\s+Sanhita)\b")),
        ("act-crpc-1973", "act-bnss-2023", R(@"\b(?:CrPC|Cr\.\s?P\.\s?C|BNSS|Criminal\s+Procedure|(?:Code|law)\s+of\s+Criminal\s+Procedure|Nagarik\s+Suraksha\s+Sanhita)\b")),
        ("act-evidence-1872", "act-bsa-2023", R(@"\b(?:Evidence\s+(?:Act|law)|law\s+of\s+evidence|BSA|Sakshya\s+Adhiniyam)\b")),
    };
    static bool Same(string a, string b) => string.Equals(Regex.Replace(a, @"\W+", " ").Trim(), Regex.Replace(b, @"\W+", " ").Trim(), StringComparison.OrdinalIgnoreCase);
    static Regex R(string p) => new(p, RegexOptions.IgnoreCase | RegexOptions.Compiled);

    /// Pairs the question names, or one of whose codes is among the `shown` documents. `visible`: documents the caller may see.
    public static List<CodePair> For(string question, IEnumerable<string> shown, StatuteRelations rel, Func<string, DocumentRecord?> visible,
                                     Func<string, NamedProvision?>? closest = null)
    {
        var ids = shown.ToHashSet(StringComparer.Ordinal);
        var outp = new List<CodePair>();
        foreach (var (o, n, name) in Pairs)
        {
            if (!(name.IsMatch(question) || ids.Contains(o) || ids.Contains(n)) || visible(o) is not { } od || visible(n) is not { } nd) continue;
            StatuteNotice? N(string doc, string kind) => rel.FamilyOfDoc.TryGetValue(doc, out var f) && rel.Notices.TryGetValue(f, out var l)
                ? l.FirstOrDefault(x => x.Kind == kind && (x.Evidence is null || visible(x.Evidence.DocId) is not null))?.For(id => visible(id) is not null) : null;
            RelationEvidence? E(StatuteNotice? x) => x?.Evidence is { } e ? e.Shown(visible(e.DocId)) : null;
            var c = N(n, "commencement_notification");
            // a pair is named only for a question about that code, and only when both codes print the same heading
            NamedProvision? was = name.IsMatch(question) ? closest?.Invoke(o) : null, now = was is null ? null : closest?.Invoke(n);
            if (was is null || now is null || !Same(was.Heading, now.Heading)) was = now = null;
            outp.Add(new CodePair(o, od.Title ?? o, n, nd.Title ?? n, c?.Text, E(c), E(N(o, "repealed_by")), E(N(o, "savings_transitional")), was, now));
        }
        return outp;
    }
}
