// R1.1: what Army text still describes although the provision for it is printed as omitted. Nothing is listed by hand. For
// each Army Act section or Army Rule the held text omits, a passage is matched in three ways, all taken from that text:
//   heading   the provision's whole printed heading, as a phrase ("[Field punishment.] Omitted by ...");
//   term      a term the held notes explain by pointing to it (As to an "abstract of evidence", see AR 25(2));
//   citation  a citation of it by number in the Manual's own style (AR 25(2), AA s. 127).
// A match reports a mention, not a legal effect.
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Statutes;

public sealed record OmittedProvision(string DocId, string Number, string Heading, int Page)
{
    public bool Rule => DocId == OmittedSubjects.Rules;
    public string Label => Rule ? $"Rule {Number} of the Army Rules" : $"Section {Number} of the Army Act";
}

/// How: heading | term | citation. Subject: the words matched, for display.
public sealed record OmittedMention(OmittedProvision Provision, string How, string Subject)
{
    // a term is tied to the provision only by a note that cites it: the label speaks of the provision, not of the practice
    public string Text => (How == "term"
        ? $"A note in the text held here cites {char.ToLowerInvariant(Provision.Label[0]) + Provision.Label[1..]} for this term. That provision is printed as omitted in the text held here; whether the practice continues under another provision is not shown."
        : $"{Provision.Label} is printed as omitted in the text held here.") + " Check the current provisions before relying on this passage.";
}

public sealed partial class OmittedSubjects
{
    public const string Act = "act-army-1950", Rules = "rules-army-rules-1954";
    readonly List<(OmittedProvision P, string How, string Subject, Regex Pattern)> _items = new();

    [GeneratedRegex(@"\bAs\s+to\s+(?:an?\s+|the\s+)?[“""](?<t>[^”""]{4,60})[”""]\s*,?\s*see\s+(?<k>AR|AA)\s*,?\s*(?:s\.?\s*)?(?<n>\d{1,3}[A-Z]?)\b", RegexOptions.IgnoreCase)]
    private static partial Regex TermNote();
    [GeneratedRegex(@"[A-Za-z]+")] private static partial Regex Word();

    /// `texts`: the pages of the held Army Act and Army Rules, where the term notes are read.
    public OmittedSubjects(IEnumerable<OmittedProvision> omitted, IEnumerable<string> texts)
    {
        var all = omitted.ToList();
        foreach (var p in all)
        {
            var words = Word().Matches(p.Heading).Select(m => m.Value).Where(w => !w.Equals("omitted", StringComparison.OrdinalIgnoreCase)).ToList();
            if (words.Count(w => w.Length > 2 && !Search.Text.Stopwords.Contains(w.ToLowerInvariant())) >= 2) _items.Add((p, "heading", string.Join(' ', words).ToLowerInvariant(), Phrase(words)));
            _items.Add((p, "citation", p.Rule ? "AR " + p.Number : "AA s. " + p.Number, new Regex((p.Rule ? @"\bAR\s*" : @"\bAA\s*,?\s*(?:s\.?\s*)") + Regex.Escape(p.Number) + @"(?![\dA-Za-z])", RegexOptions.Compiled)));
        }
        foreach (var t in texts)
            foreach (Match m in TermNote().Matches(t))
            {
                var doc = m.Groups["k"].Value.Equals("AR", StringComparison.OrdinalIgnoreCase) ? Rules : Act;
                if (all.FirstOrDefault(p => p.DocId == doc && p.Number.Equals(m.Groups["n"].Value, StringComparison.OrdinalIgnoreCase)) is not { } p) continue;
                var words = Word().Matches(m.Groups["t"].Value).Select(x => x.Value).ToList();
                if (words.Count < 2 || _items.Any(i => i.How == "term" && i.Subject == string.Join(' ', words).ToLowerInvariant())) continue;
                _items.Add((p, "term", string.Join(' ', words).ToLowerInvariant(), Phrase(words)));
            }
    }

    static Regex Phrase(List<string> words) => new(@"\b" + string.Join(@"[\s,-]+(?:the\s+|an?\s+)?", words.Select(w => Regex.Escape(w) + "s?")) + @"\b", RegexOptions.IgnoreCase | RegexOptions.Compiled);

    public IReadOnlyList<(string How, string Subject, string Number)> Items => _items.Select(i => (i.How, i.Subject, i.P.Number)).ToList();

    /// One mention per provision, in the order heading, term, citation. The omission line itself is not a mention of it.
    public IEnumerable<OmittedMention> In(string text, Func<string, bool> visible, bool citations = true) =>
        _items.Where(i => (citations || i.How != "citation") && visible(i.P.DocId) && i.Pattern.IsMatch(text)
                          && !Regex.IsMatch(text, @"(?:^|\s)" + Regex.Escape(i.P.Number) + @"\.\s*(?:\[[^\]]*\]\s*)?Omitted\b", RegexOptions.IgnoreCase))
              .OrderBy(i => i.How switch { "heading" => 0, "term" => 1, _ => 2 })
              .GroupBy(i => i.P).Select(g => new OmittedMention(g.Key, g.First().How, g.First().Subject));
}
