// Exact-identifier layer (P2: lifted exact-ID Target@1 from 0.53 to 0.82). Recognises sections/rules, neutral and
// reported citations and case numbers in the query, normalises them, and resolves them against document metadata
// (case_numbers, neutral_citation, reported_citations) and identifiers printed at the top of page 1. Matching
// passages are pinned above ranked results and are never displaced by scoring (design 03 §2 ranking rule).
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Search;

public enum IdKind { Section, NeutralCitation, ReportedCitation, CaseNumber }

public sealed record QueryIdentifier(IdKind Kind, string Raw, string Normalized, int Start, int End, string? Base = null,
                                     string? Sub = null, string? ProvisionWord = null)
{
    /// V3A reference resolution: last number of a printed range ("ss. 75-76", "rules 22 to 25"); null otherwise.
    public string? RangeEnd { get; init; }
    /// "proviso", "first proviso", "explanation" when the query names one ("proviso to rule 22"); null otherwise.
    public string? Proviso { get; init; }
    /// The instrument abbreviation that implied the provision word ("AA 69", "302 IPC"); null when a word was typed.
    /// The abbreviation is not inside [Start, End): it stays among the query words, where instrument scoping reads it.
    public string? ImpliedBy { get; init; }
    /// Span of that abbreviation in the query (ImpliedBy only); -1 otherwise.
    public int ImpliedStart { get; init; } = -1;
    public int ImpliedEnd { get; init; } = -1;
}

public static partial class Identifiers
{
    // V3A reference resolution: plural words ("sections", "rr.", "paras"), sub-clauses of up to six characters (Roman
    // "(xviii)") and a printed range ("ss. 75-76", "rules 22 to 25"). A plural instrument word followed by a year
    // ("Army Rules 1954") is a title, not "rule 1954" (Recognise).
    [GeneratedRegex(@"(?<![\w.])(?<w>sections|section|secs|sec|ss|s|rules|rule|rr|r|regulations|regulation|regs|reg|articles|article|arts|art|paragraphs|paragraph|paras|para)\s*\.?\s*(?<n>\d{1,4}[A-Z]{0,2})(?<sub>(?:\s*\([0-9a-zA-Z]{1,6}\))*)(?:\s*(?:-|–|to)\s*(?<n2>\d{1,4}[A-Z]{0,2})(?![\w/])(?:\s*\([0-9a-zA-Z]{1,6}\))*)?(?![\w/])", RegexOptions.IgnoreCase)]
    private static partial Regex SectionRx();
    // "sub-rule (2)", "clause (a)", "first proviso", "Explanation" printed after a reference ("rule 22 sub-rule (2)").
    [GeneratedRegex(@"\G\s*,?\s*(?:(?:sub-?\s?(?:section|rule|regulation|para(?:graph)?|clause)|clause|cl\.?|item)\s*(?:\((?<x>[0-9a-zA-Z]{1,6})\)|(?<x>\d{1,3}|[a-z]{1,2})(?!\w))|(?:(?<ord>first|second|third|fourth|1st|2nd|3rd|4th)\s+)?(?<pv>proviso|explanation)\b)", RegexOptions.IgnoreCase)]
    private static partial Regex SubAfterRx();
    // The same elements printed before it, outermost last: "proviso to sub-rule (2) of rule 22", "clause (a) of section 3".
    [GeneratedRegex(@"(?<![\w-])(?:(?:(?<ord>first|second|third|fourth|1st|2nd|3rd|4th)\s+)?(?<pv>proviso|explanation)\s+(?:to|of|under|in)\s+)?(?:(?:sub-?\s?(?:section|rule|regulation|para(?:graph)?|clause)|clause|cl\.?|item)\s*(?:\((?<x>[0-9a-zA-Z]{1,6})\)|(?<x>\d{1,3}|[a-z]{1,2})(?!\w))\s*,?\s*(?:of|in|to|under)\s+)*$", RegexOptions.IgnoreCase)]
    private static partial Regex SubBeforeRx();
    // An instrument abbreviation directly followed by a number ("AA 69", "AR 22", "IPC 302", "Cr.P.C. 125"), or a number
    // directly followed by one ("302 IPC"). Capitals only, so ordinary words ("na", "ar") never match.
    const string AbbrAlt = @"A\.?F\.?A|A\.?F\.?R|A\.?A|A\.?R|N\.?A|N\.?R|I\.?P\.?C|C[Rr]\.?\s?P\.?C|C\.?P\.?C|I\.?E\.?A|B\.?N\.?S\.?S|B\.?N\.?S|B\.?S\.?A";
    [GeneratedRegex(@"(?<![\w.])(?<abbr>" + AbbrAlt + @")\.?\s*,?\s*(?<n>\d{1,3}[A-Z]{0,2})(?<sub>(?:\s*\([0-9a-zA-Z]{1,6}\))*)(?:\s*(?:-|–|to)\s*(?<n2>\d{1,3}[A-Z]{0,2})(?![\w/]))?(?![\w/])")]
    private static partial Regex AbbrNumberRx();
    [GeneratedRegex(@"(?<![\w./])(?<n>\d{1,3}[A-Z]{0,2})(?<sub>(?:\s*\([0-9a-zA-Z]{1,6}\))*)\s+(?<abbr>" + AbbrAlt + @")\.?(?!\w)")]
    private static partial Regex NumberAbbrRx();

    /// Provision word implied by an abbreviation: a Rules abbreviation implies "Rule", the others "Section".
    static string ImpliedWord(string abbr)
    {
        var a = abbr.Replace(".", "").Replace(" ", "").ToUpperInvariant();
        return a is "AR" or "AFR" or "NR" ? "Rule" : "Section";
    }
    static bool IsYear(string n) => n.Length == 4 && int.TryParse(n, out var y) && y is >= 1800 and <= 2099;
    /// Capitalised words that are provision words or instrument abbreviations, never a neutral-citation court code
    /// ("ARMY ACT 1950 SECTION 69", "Army Rules 1954 AR 22").
    static readonly HashSet<string> NotACourtCode = new(StringComparer.Ordinal)
    {
        "SECTION", "SECTIONS", "SEC", "SS", "RULE", "RULES", "RR", "REG", "REGS", "REGULATION", "REGULATIONS", "PARA", "ART", "ARTICLE",
        "AA", "AR", "AFA", "AFR", "NA", "NR", "IPC", "CRPC", "CPC", "IEA", "BNS", "BNSS", "BSA",
    };
    [GeneratedRegex(@"\b(?<y>(?:19|20)\d{2})\s+(?<r>[A-Z]{2,10})\s+(?<n>\d{1,6})\b")]
    private static partial Regex NeutralRx();
    [GeneratedRegex(@"[\[(](?<y>\d{4})[\])]\s*(?<v>\d{1,3})?\s*(?<r>SCC|S\.\s?C\.\s?R\.|SCR|SLR|AIR)\s*(?<p>\d{1,5})", RegexOptions.IgnoreCase)]
    private static partial Regex ReportedRx();
    [GeneratedRegex(@"(?<t>\b[A-Z][A-Za-z]{0,14}\.?(?:\s?\(?[A-Za-z]{1,6}\)?\.?){0,3})\s*(?:No\.?\s*)?(?<n>\d{1,6})\s*(?:/|\s+of\s+)\s*(?<y>(?:19|20)\d{2})\b")]
    private static partial Regex CaseRx();
    // C14 WP1: AIR ("AIR 1987 SC 2386") and SCALE ("2013 (7) SCALE 123") reports.
    [GeneratedRegex(@"\bAIR\s*(?<y>(?:19|20)\d{2})\s*(?<c>S\.?\s?C\.?|[A-Z][A-Za-z&]{1,14})\s*(?<p>\d{1,5})\b")]
    private static partial Regex AirRx();
    [GeneratedRegex(@"\b(?<y>(?:19|20)\d{2})\s*\(\s*(?<v>\d{1,2})\s*\)\s*SCALE\s*(?<p>\d{1,5})\b", RegexOptions.IgnoreCase)]
    private static partial Regex ScaleRx();

    static IEnumerable<Match> ReportedMatches(string q) =>
        ReportedRx().Matches(q).Concat(AirRx().Matches(q)).Concat(ScaleRx().Matches(q)).OrderBy(m => m.Index);

    /// Reported citations printed in the masthead of page 1 (the first 600 characters: report name, volume, page).
    /// Captured as candidate parallel citations of the judgment itself; later text on page 1 may cite other cases,
    /// so it is not read. Extracted, not verified.
    public static IEnumerable<string> MastheadCitations(string page1)
    {
        var head = page1.Length > 600 ? page1[..600] : page1;
        foreach (var m in ReportedMatches(head)) yield return NormCitation(m.Value);
    }

    static readonly Dictionary<string, string> CaseTypes = new()
    {
        ["civilappeal"] = "ca", ["civilappeals"] = "ca", ["criminalappeal"] = "crla", ["originalapplication"] = "oa",
        ["transferapplication"] = "ta", ["writpetition"] = "wp", ["writpetitionc"] = "wpc", ["writpetitioncivil"] = "wpc",
        ["wpcivil"] = "wpc", ["civilwritpetition"] = "cwp", ["miscellaneousapplication"] = "ma", ["specialleavepetition"] = "slp",
        ["slpc"] = "slpc", ["letterspatentappeal"] = "lpa",
    };

    /// Canonical case-type code. Text before the type ("UNION OF INDIA & ORS. (Civil Appeal No.") is dropped by
    /// matching a known long form as a suffix; short codes (OA, CWP, W.P.(C)) are kept as letters.
    public static string NormCaseType(string t)
    {
        var k = Regex.Replace(t.ToLowerInvariant(), "[^a-z]", "");
        if (k.EndsWith("no")) k = k[..^2];
        if (CaseTypes.TryGetValue(k, out var v)) return v;
        foreach (var (longForm, code) in CaseTypes.OrderByDescending(kv => kv.Key.Length))
            if (k.EndsWith(longForm, StringComparison.Ordinal)) return code;
        if (k.Length <= 8) return k;
        var words = Regex.Matches(t, "[A-Za-z]+").Select(m => m.Value.ToLowerInvariant()).ToList();
        return words.Count > 0 ? words[^1] : k;
    }

    public static string NormCitation(string s) => Regex.Replace(s.ToLowerInvariant(), "[^a-z0-9]", "");

    /// Normalised case number "<type><number><year>" or null when the string is not a case number.
    public static string? NormCase(string s)
    {
        var m = CaseRx().Match(s);
        if (!m.Success) return null;
        var t = NormCaseType(m.Groups["t"].Value);
        if (t.Length == 0 || t.Length > 24) return null;
        return t + int.Parse(m.Groups["n"].Value) + m.Groups["y"].Value;
    }

    public static List<QueryIdentifier> Recognise(string q)
    {
        var ids = new List<QueryIdentifier>();
        bool Overlaps(int s, int e) => ids.Any(x => s < x.End && e > x.Start);
        // Reported citations first, so "AIR 1987 SC 2386" is not read as the neutral citation "1987 SC 2386".
        foreach (Match m in ReportedMatches(q))
            if (!Overlaps(m.Index, m.Index + m.Length))
                ids.Add(new QueryIdentifier(IdKind.ReportedCitation, m.Value, NormCitation(m.Value), m.Index, m.Index + m.Length));
        foreach (Match m in NeutralRx().Matches(q))
            if (m.Groups["r"].Value is not ("AND" or "OR" or "NOT" or "NEAR") && !NotACourtCode.Contains(m.Groups["r"].Value) && !Overlaps(m.Index, m.Index + m.Length))
                ids.Add(new QueryIdentifier(IdKind.NeutralCitation, m.Value, NormCitation(m.Value), m.Index, m.Index + m.Length));
        foreach (Match m in CaseRx().Matches(q))
        {
            if (Overlaps(m.Index, m.Index + m.Length)) continue;
            var t = NormCaseType(m.Groups["t"].Value);
            if (t.Length == 0 || t.Length > 24 || Regex.IsMatch(t, "^(s|sec|section|r|rule|rules|reg|regulation|art|article|para|act|acts|ordinance|notification|order|and|or|not)$")) continue;
            ids.Add(new QueryIdentifier(IdKind.CaseNumber, m.Value.Trim(), t + int.Parse(m.Groups["n"].Value) + m.Groups["y"].Value,
                                        m.Index, m.Index + m.Length));
        }
        foreach (Match m in SectionRx().Matches(q))
        {
            if (Overlaps(m.Index, m.Index + m.Length)) continue;
            var w = m.Groups["w"].Value.ToLowerInvariant();
            var n = m.Groups["n"].Value.ToUpperInvariant();
            // "Army Rules 1954", "Regulations 1987": a plural instrument word followed by a year is a title, not a provision.
            if (w is "rules" or "regulations" or "regs" && IsYear(n) && !m.Groups["n2"].Success) continue;
            // the "rule 2" of "sub-rule 2 of rule 22" is a sub-element of the reference that follows it
            if (Regex.IsMatch(q[..m.Index], @"sub-?\s?$", RegexOptions.IgnoreCase)) continue;
            var word = w.StartsWith('r') && !w.StartsWith("reg") ? "Rule" : w.StartsWith("reg") ? "Regulation"
                     : w.StartsWith("art") ? "Article" : w.StartsWith("para") ? "Paragraph" : "Section";
            ids.Add(Provision(q, m, word, null, -1, -1));
        }
        foreach (Match m in AbbrNumberRx().Matches(q))
        {
            var g = m.Groups["n"]; var a = m.Groups["abbr"];
            if (Overlaps(g.Index, m.Index + m.Length) || Overlaps(a.Index, a.Index + a.Length)) continue;
            ids.Add(Provision(q, m, ImpliedWord(a.Value), a.Value, a.Index, a.Index + a.Length, g.Index));
        }
        foreach (Match m in NumberAbbrRx().Matches(q))
        {
            var a = m.Groups["abbr"];
            int end = m.Groups["sub"].Index + m.Groups["sub"].Length;
            if (Overlaps(m.Index, end) || Overlaps(a.Index, a.Index + a.Length)) continue;
            ids.Add(Provision(q, m, ImpliedWord(a.Value), a.Value, a.Index, a.Index + a.Length, m.Index, end));
        }
        return ids.OrderBy(x => x.Start).ToList();
    }

    /// One provision identifier from a SectionRx or abbreviation match, with the sub-elements and proviso printed
    /// around it ("proviso to sub-rule (2) of rule 22", "rule 22 sub-rule (2)"). Sub is outermost first: "(1)(a)".
    static QueryIdentifier Provision(string q, Match m, string word, string? implied, int impliedStart, int impliedEnd, int start = -1, int end = -1)
    {
        if (start < 0) start = m.Index;
        if (end < 0) end = m.Index + m.Length;
        var raw = q[start..end];   // the reference as typed (labels, highlighting); [Start, End) also covers its sub-elements
        var n = m.Groups["n"].Value.ToUpperInvariant();
        var subs = Regex.Matches(m.Groups["sub"].Value, @"\(([0-9a-zA-Z]{1,6})\)").Select(x => x.Groups[1].Value).ToList();
        string? proviso = null;
        string Pv(Match x) => (x.Groups["ord"].Success ? x.Groups["ord"].Value.ToLowerInvariant() + " " : "") + x.Groups["pv"].Value.ToLowerInvariant();
        for (var a = SubAfterRx().Match(q, end); a.Success && a.Length > 0; a = SubAfterRx().Match(q, end))
        {
            if (a.Groups["pv"].Success) proviso ??= Pv(a);
            else subs.Add(a.Groups["x"].Value);
            end = a.Index + a.Length;
        }
        var before = SubBeforeRx().Match(q[..start]);
        if (before.Success && before.Length > 0)
        {
            subs.AddRange(before.Groups["x"].Captures.Select(c => c.Value).Reverse());
            if (before.Groups["pv"].Success) proviso ??= Pv(before);
            start = before.Index;
        }
        var sub = string.Concat(subs.Select(x => "(" + x + ")"));
        string? n2 = m.Groups["n2"].Success ? m.Groups["n2"].Value.ToUpperInvariant() : null;
        return new QueryIdentifier(IdKind.Section, raw, (n + sub).ToLowerInvariant(), start, end, n, sub, word)
        { RangeEnd = n2, Proviso = proviso, ImpliedBy = implied, ImpliedStart = impliedStart, ImpliedEnd = impliedEnd };
    }

    /// Identifiers printed near the top of page 1 (cover). Extracted, not verified; used only for the identifier tier.
    public static IEnumerable<string> CoverCaseNumbers(string page1)
    {
        var head = page1.Length > 1500 ? page1[..1500] : page1;
        foreach (Match m in CaseRx().Matches(head))
        {
            var t = NormCaseType(m.Groups["t"].Value);
            if (t.Length is > 0 and <= 24) yield return t + int.Parse(m.Groups["n"].Value) + m.Groups["y"].Value;
        }
        foreach (Match m in NeutralRx().Matches(head)) yield return NormCitation(m.Value);
    }

    /// Raw case-number strings printed near the top of page 1 (for display as unverified candidates).
    public static IEnumerable<string> CoverCaseNumberStrings(string page1)
    {
        var head = page1.Length > 1500 ? page1[..1500] : page1;
        foreach (Match m in CaseRx().Matches(head))
        {
            var t = NormCaseType(m.Groups["t"].Value);
            if (t.Length is > 0 and <= 24 && !Regex.IsMatch(t, "^(s|sec|section|r|rule|rules|act|acts|order|and|or|not)$"))
            {
                var v = Regex.Replace(m.Value.Trim(), @"\s+", " ");
                var lf = Regex.Match(v, @"\b(?:Civil|Criminal|Writ|Original|Special|Transfer|Miscellaneous|Letters)\b.*", RegexOptions.IgnoreCase);
                yield return lf.Success ? lf.Value : v;
            }
        }
    }

    /// Does a passage state or refer to provision `base(sub)`? Returns 0 (no), 1 (a reference such as "section 69"),
    /// 2 (a heading line "69. Civil offences." in a statute) or 3 (a heading followed by the provision text "69. ...—").
    /// Headings count only in statute documents; "Section 117" never matches 17; a sub-clause, when given, must match.
    // C15 WP1: the two patterns depend only on (base, sub); they were rebuilt for every passage examined. Cached here
    // (bounded) and guarded by a necessary condition: both patterns contain the base number literally, so a passage
    // without it (case-insensitively) cannot match. Results are unchanged.
    static readonly System.Collections.Concurrent.ConcurrentDictionary<(string, string?), (Regex head, Regex refRx)> ProvisionPatterns = new();

    static (Regex head, Regex refRx) Patterns(string baseNo, string? sub)
    {
        if (ProvisionPatterns.TryGetValue((baseNo, sub), out var p)) return p;
        var b = Regex.Escape(baseNo);
        var s = string.IsNullOrEmpty(sub) ? "" : string.Concat(Regex.Matches(sub, @"\(([0-9a-zA-Z]{1,6})\)").Select(x => @"\s*\(" + Regex.Escape(x.Groups[1].Value) + @"\)"));
        p = (new Regex(@"(?m)^\s*\[?(?:(?:Section|Rule|Regulation|Article)\s+)?" + b + (s.Length > 0 ? s : @"(?![0-9A-Za-z])(?:\s*\([0-9a-zA-Z]{1,4}\))*") + @"\s*[.\-–—]\s*(?<rest>[^\n]*)"),
             new Regex(@"(?<![\w])(?:sections?|secs?\.?|ss?\.|rules?|r\.|regulations?|regs?\.|articles?|arts?\.)\s*" + b + @"(?![0-9A-Za-z])" + s, RegexOptions.IgnoreCase));
        if (ProvisionPatterns.Count > 2000) ProvisionPatterns.Clear();
        ProvisionPatterns[(baseNo, sub)] = p;
        return p;
    }

    public static int ProvisionStrength(string text, string baseNo, string? sub, bool statute)
    {
        if (!text.Contains(baseNo, StringComparison.OrdinalIgnoreCase)) return 0;
        var (head, refRx) = Patterns(baseNo, sub);
        int best = 0;
        if (statute)
        {
            foreach (Match m in head.Matches(text))
            {
                var rest = m.Groups["rest"].Value;
                if (rest.Length == 0) continue;
                best = Math.Max(best, rest.Contains('—') || rest.Contains("Omitted", StringComparison.OrdinalIgnoreCase) || rest.Length > 90 ? 3 : 2);
            }
        }
        if (best == 0 && refRx.IsMatch(text)) best = 1;
        return best;
    }

    public static bool PassageHasProvision(string text, string baseNo, string? sub, bool statute) =>
        ProvisionStrength(text, baseNo, sub, statute) > 0;
}
