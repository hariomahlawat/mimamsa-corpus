using System.Text.RegularExpressions;

namespace Mimamsa.Core.Search;

/// A numbered heading cut off from its rule: the held passages can end right after it, so that the heading closes the passage before
/// and the rule begins in the next one. Decided by the form of the text alone, never by book or number.
public static partial class HeadingAlone
{
    public const int MaxHeading = 200, MaxSubHeading = 90;
    [GeneratedRegex(@"\A\s*(?:\d{1,2}\[)?\d{1,4}-?[A-Z]{0,2}\.[\s\-\u2014\u2013]*(?=[A-Z\[(\u201c""])")] private static partial Regex Number();
    [GeneratedRegex(@"\A(?:\(?[A-Za-z0-9]{1,4}[).]\s*){0,3}[A-Z][^.;]*:[\-\u2014\u2013]*\z")] private static partial Regex SubHeading();

    /// Words of a rule, not of its heading; a number printed without a rule; and what opens another division or repeats the page's number.
    [GeneratedRegex(@"\b(?:shall|may|must|will|is|are|was|were|means?|requires?)\b", RegexOptions.IgnoreCase)] private static partial Regex Sentence();
    [GeneratedRegex(@"\A\W*(?:blank|omitted|deleted|reserved|repealed|cancelled)\W*\z", RegexOptions.IgnoreCase)] private static partial Regex Empty();
    [GeneratedRegex(@"\A(?:CHAPTER|PART|SECTION|SCHEDULE|APPENDIX|ANNEXURE)\b|\A\d+\s*\n")] private static partial Regex Division();

    [GeneratedRegex(@"\b(?:has|have|had|can|cannot|does|do|appl(?:y|ies)|includes?|extends?|ceases?)\b", RegexOptions.IgnoreCase)] private static partial Regex OtherVerb();
    /// Whether a numbered line reads as a rule of one sentence ("3. These rules apply to all drivers."). In doubt it counts as a rule.
    public static bool IsSentence(string line) => Sentence().IsMatch(line) || OtherVerb().IsMatch(line);

    /// What a provision prints in a passage, from its number to the end of the passage, is its heading and no word of the rule.
    /// `heading`: as the splitter read it. `after`: the provision's own text behind it, which must begin like a text of its own.
    public static bool Is(string printed, string heading, string after)
    {
        if (Number().Match(printed) is not { Success: true } n || Letters(heading) is not { Length: > 2 } head) return false;
        var next = after.AsSpan().TrimStart();
        if (next.IsEmpty || char.IsLower(next[0]) || next[0] is ',' or ';' or '.' or ')') return false;     // the sentence goes on: that was no heading
        if (Sentence().IsMatch(heading) || Empty().IsMatch(heading) || Division().IsMatch(next)) return false;
        var lines = printed[n.Length..].Split('\n').Select(l => l.Trim()).Where(l => l.Length > 0).ToList();
        string so = ""; int i = 0;
        while (i < lines.Count && so.Length < head.Length) so += Letters(lines[i++]);
        if (so != head || lines.Take(i).Sum(l => l.Length) > MaxHeading) return false;
        return lines.Skip(i).All(l => l.Length <= MaxSubHeading && SubHeading().IsMatch(l));
    }
    static string Letters(string s) => new(s.Where(char.IsLetterOrDigit).Select(char.ToLowerInvariant).ToArray());
}
