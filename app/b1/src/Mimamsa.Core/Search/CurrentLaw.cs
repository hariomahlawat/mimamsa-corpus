// R1.1 current-law handling for the research agent (Fable staleness set, 2026-12-16). Each rule only changes which held
// passages are looked up or ordered; none states what law applies, which depends on the date of the conduct and on the
// savings provisions. A repealed code is never removed: it still governs earlier offences.
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Search;

public static partial class CurrentLaw
{
    /// The general criminal codes replaced on 1 July 2024: names in a question, held id, successor id and name.
    static readonly (Regex Name, string OldDoc, string NewDoc, string NewName)[] Codes =
    {
        (Ipc(), "act-ipc-1860", "act-bns-2023", "Bharatiya Nyaya Sanhita"),
        (Crpc(), "act-crpc-1973", "act-bnss-2023", "Bharatiya Nagarik Suraksha Sanhita"),
        (Iea(), "act-evidence-1872", "act-bsa-2023", "Bharatiya Sakshya Adhiniyam"),
    };

    [GeneratedRegex(@"\b(?:Indian\s+Penal\s+Code|(?<!\bRanbir\s+)Penal\s+Code|IPC|I\.P\.C\.?)(?:,?\s+1860)?", RegexOptions.IgnoreCase)] private static partial Regex Ipc();
    [GeneratedRegex(@"\b(?:Code\s+of\s+Criminal\s+Procedure|Criminal\s+Procedure\s+Code|CrPC|Cr\.\s?P\.\s?C\.?)(?:,?\s+(?:1898|1973))?", RegexOptions.IgnoreCase)] private static partial Regex Crpc();
    [GeneratedRegex(@"\b(?<!Books?\s+)(?:Indian\s+)?Evidence\s+Act(?:,?\s+1872)?|\bIEA\b", RegexOptions.IgnoreCase)] private static partial Regex Iea();
    [GeneratedRegex(@"\b(?:today|now|currently|at present|this (?:year|month|week)|nowadays)\b", RegexOptions.IgnoreCase)] private static partial Regex Present();
    [GeneratedRegex(@"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s*,?\s+(20\d\d)\b", RegexOptions.IgnoreCase)] private static partial Regex MonthYear();
    [GeneratedRegex(@"(?<!\b(?:act|rules|regulations|code|sanhita|adhiniyam|of|no\.?),?\s+)\b(20\d\d)\b", RegexOptions.IgnoreCase)] private static partial Regex Year();
    [GeneratedRegex(@"\b(?:sections?|sec\.?|ss?\.)\s*\d+[A-Z]?(?:\s*\(\w+\))*\s*(?:of\s+the\s*)?", RegexOptions.IgnoreCase)] private static partial Regex OldSection();

    /// A cached copy of the date the three held commencement notifications appoint (S.O. 848, 849 and 850(E)); tests and the
    /// corpus run fail when it differs from their text. It only decides whether a successor code is ALSO put forward: it never
    /// decides which code governs, and a question with an earlier date, or none, is left in its ordinary order.
    public static readonly DateOnly Commencement = new(2024, 7, 1);

    /// True when the question places the matter on or after 1 July 2024: a present-tense cue, a month from July 2024, or
    /// a year from 2025. Any earlier date, or 2024 without a month, is not enough.
    public static bool AfterCommencement(string question)
    {
        var my = MonthYear().Matches(question);
        if (my.Count > 0)
            return my.All(m => int.Parse(m.Groups[2].Value) is var y && (y > 2024 || y == 2024 &&
                "january february march april may june".IndexOf(m.Groups[1].Value.ToLowerInvariant(), StringComparison.Ordinal) < 0));
        var ys = Year().Matches(question).Select(m => int.Parse(m.Groups[1].Value)).ToList();
        return ys.Count > 0 ? ys.All(y => y >= 2025) : Present().IsMatch(question);
    }

    /// For a question about the present position that names a replaced code: the successor's id and the query restated in
    /// its name. The old section number is dropped: numbering differs between the codes.
    public static List<(string NewDoc, string Query)> Successors(string query, string question)
    {
        var outp = new List<(string, string)>();
        if (!AfterCommencement(question)) return outp;
        foreach (var (name, _, newDoc, newName) in Codes)
            if (name.IsMatch(question))
                outp.Add((newDoc, name.Replace(OldSection().Replace(query, " "), newName)));
        return outp;
    }

    /// Both codes of each pair whose replaced code the question names: the successor first for a question about the present
    /// position (AfterCommencement), otherwise the code named.
    public static List<string> CodePairNamed(string question) => Codes.Where(c => c.Name.IsMatch(question))
        .SelectMany(c => AfterCommencement(question) ? new[] { c.NewDoc, c.OldDoc } : [c.OldDoc, c.NewDoc]).ToList();

    /// Held ids of the replaced criminal codes a text names.
    /// A Code of Criminal Procedure named with the year 1898 is the earlier code, which the 1973 code replaced: not reported.
    public static List<string> ReplacedCodesNamed(string text) =>
        Codes.Where(c => c.Name.Matches(text).Any(m => !Of1898().IsMatch(text[m.Index..Math.Min(text.Length, m.Index + m.Length + 14)]))).Select(c => c.OldDoc).ToList();

    [GeneratedRegex(@"\b1898\b")] private static partial Regex Of1898();

    [GeneratedRegex(@"\b(Rules|Regulations)\s+for\s+the\s+(Army|Navy|Air\s+Force)\b(?:,?\s+(\d{4}))?", RegexOptions.IgnoreCase)] private static partial Regex ForTheService();

    /// "Regulations for the Army" style names, which put the service after the keyword.
    public static List<string> ServiceRegulationsNamed(string question) =>
        ForTheService().Matches(question).Select(m => $"{Cap(m.Groups[1].Value)} for the {Regex.Replace(m.Groups[2].Value, @"\s+", " ")}").Distinct(StringComparer.OrdinalIgnoreCase).ToList();

    static string Cap(string s) => char.ToUpperInvariant(s[0]) + s[1..].ToLowerInvariant();

    /// Words of a question that look like the name of a scheme, rank or body: capitalised, not opening the sentence, with lower
    /// case after ("Agniveer"), and used as a term: after "a", "an", "every" and the like, or before a word such as "scheme".
    /// A person's name is not used that way, so the people in a question are never looked up in the library.
    /// Used only to say that no held Act, Rules or Regulations print the word.
    public static List<string> NamedWords(string question) =>
        CapitalisedWord().Matches(question).Where(m => m.Index > 0 && !SentenceStart().IsMatch(question[..m.Index])
                && (TermBefore().IsMatch(question[..m.Index]) && !NameAfter().IsMatch(question[(m.Index + m.Length)..]) || SchemeAfter().IsMatch(question[(m.Index + m.Length)..]))).Select(m => m.Value)
            .Distinct(StringComparer.OrdinalIgnoreCase).ToList();

    [GeneratedRegex(@"\b[A-Z][a-z]{4,}\b")] private static partial Regex CapitalisedWord();
    [GeneratedRegex(@"(?:^|[.?!:]\s+)[""'“(]*$")] private static partial Regex SentenceStart();
    [GeneratedRegex(@"\b(?:an?|every|each|any|all|no|other|these|those)\s+[""'“]?$", RegexOptions.IgnoreCase)] private static partial Regex TermBefore();
    [GeneratedRegex(@"^\s+[A-Z][a-z]")] private static partial Regex NameAfter();
    [GeneratedRegex(@"^[""'”]?\s+(?:scheme|yojana|policy|programme|entry|cadre|recruit(?:s|ment)?|soldiers?|personnel)\b", RegexOptions.IgnoreCase)] private static partial Regex SchemeAfter();

    /// True when the question sets the Manual of Military Law against the rule or Act itself.
    public static bool ComparesManual(string question) => ManualName().IsMatch(question) && LawWord().IsMatch(question);
    [GeneratedRegex(@"\b(?:MIML|MML|Manual\s+of\s+(?:Indian\s+)?Military\s+Law)\b", RegexOptions.IgnoreCase)] private static partial Regex ManualName();
    [GeneratedRegex(@"\b(?:rules?|act|section|law|provision)\b(?!\s*of\s+evidence)", RegexOptions.IgnoreCase)] private static partial Regex LawWord();

    /// An omitted provision whose whole printed subject is in the question ("field punishment"): its omission line is an
    /// answer to the question even when it is asked in the present tense. At least two subject words are required.
    public static bool AsksAboutOmitted(string heading, string question)
    {
        static HashSet<string> T(string s) => Text.Tokenize(s).Select(t => t.Term).Where(t => t.Length > 2 && !Text.Stopwords.Contains(t) && !t.All(char.IsDigit))
                                                  .Select(Text.Stem).ToHashSet(StringComparer.Ordinal);
        var h = T(heading);
        h.ExceptWith(T("omitted repealed"));
        return h.Count >= 2 && h.IsSubsetOf(T(question));
    }
}
