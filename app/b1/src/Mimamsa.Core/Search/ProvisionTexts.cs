// The texts embedded for a provision index, moved here from Mimamsa.Hybrid so that a site can recompute the keys of the vectors a
// release ships (contract 2.2, PROVISION_MEANING_PACK) without an embedding model. Each clause of a provision stands under the
// provision's heading; the Manual's notes to an Army Act section or Army Rule, where the installation holds them, stand under the
// same heading. The Manual text is used to match only: it is never returned or logged.
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Search;

public static partial class ProvisionTexts
{
    public const int ClauseChars = 350, MaxChars = 900, MaxClauses = 14, NoteChars = 5400;

    [GeneratedRegex(@"(?=(?<![\w(])\((?:\d{1,2}[A-Z]?|[a-z]{1,2}|[ivx]{1,5})\)\s)")]
    private static partial Regex ClauseStart();

    /// The clauses of a provision, short ones joined, each led by the heading ("Desertion and aiding desertion. (2) Any person ...").
    public static List<string> Clauses(string heading, string unitText)
    {
        var h = heading.Trim();
        var body = h.Length > 0 && unitText.StartsWith(h, StringComparison.Ordinal) ? unitText[h.Length..].TrimStart('.', ' ') : unitText;
        var parts = new List<string>(); var cur = "";
        foreach (var p in ClauseStart().Split(body))
        {
            if (cur.Length > 0 && cur.Length + p.Length > ClauseChars) { parts.Add(cur); cur = ""; }
            cur += p;
        }
        parts.Add(cur);
        var outp = parts.Where(p => p.Trim().Length > 0).Select(p => Cut(h + ". " + p.Trim())).Take(MaxClauses).ToList();
        return outp.Count > 0 ? outp : [h];
    }
    static string Cut(string s) => s.Length > MaxChars ? s[..MaxChars] : s;

    /// The texts of an index, in order, each led by the model's passage prefix, with the unit each belongs to. `notes`: the Manual's
    /// notes by provision ("s.39" = Army Act, "r.22" = Army Rules); null when none are held.
    public static (List<string> Texts, List<int> Owner) For(ProvisionIndex pi, string passagePrefix, IReadOnlyDictionary<string, string>? notes)
    {
        var texts = new List<string>(); var owner = new List<int>();
        for (int u = 0; u < pi.Count; u++)
        {
            var unit = pi.Units[u];
            if (unit.Omitted) continue;
            foreach (var c in Clauses(unit.Heading, pi.UnitText(u))) { texts.Add(passagePrefix + c); owner.Add(u); }
            if (notes is null || SearchService.ManualKey(unit) is not { } key || !notes.TryGetValue(key, out var n) || n.Length <= 40) continue;
            for (int i = 0; i < Math.Min(n.Length, NoteChars); i += MaxChars)
            { texts.Add(passagePrefix + unit.Heading + ". " + n.Substring(i, Math.Min(MaxChars, n.Length - i))); owner.Add(u); }
        }
        return (texts, owner);
    }
}
