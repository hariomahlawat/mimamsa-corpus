// R1.1: every plain-English mapping the agent's provision lookup uses, in one place so it can be checked. Each entry is
// ordinary English for words the Acts print. An entry only ADDS search words: it never names a provision, so a phrase that
// may concern several provisions still reaches all of them. The wider officer vocabulary is not used (it lost provisions).
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Search;

public static class PlainWords
{
    public static readonly (Regex Pattern, string[] Words)[] All =
    {
        // "handing a soldier over to a magistrate": BNSS s.521 and Army Act s.126 print "delivery"
        (new(@"\bhand(?:ed|ing|s)?\b[^.?!]{0,40}\bover\b", RegexOptions.IgnoreCase), new[] { "delivery", "delivery of offender" }),
        // "handed to a magistrate", "handed to the civil police"
        (new(@"\bhand(?:ed|ing)\s+(?:\w+\s+){0,2}to\s+(?:a|the)\s+(?:\w+\s+)?(?:magistrate|police|court|authorit)", RegexOptions.IgnoreCase), new[] { "delivery", "delivery of offender" }),
        // "can pay be cut": the Army Act prints three different things, and the phrase does not say which is meant: deductions
        // (ss.90, 91, 94, 97), stoppages (ss.71, 83-85) and forfeiture of pay (ss.71, 80). All three are searched.
        (new(@"\bpay\b[^.?!]{0,15}\b(?:cut|docked|stopped|withheld)\b|\b(?:cut|dock|stop|withhold)(?:ting|ping|ing)?\s+(?:\w+\s+){0,2}pay\b", RegexOptions.IgnoreCase), new[] { "deductions from pay and allowances", "stoppages of pay and allowances", "forfeiture of pay and allowances" }),
    };

    public static List<string> For(string question) => All.Where(p => p.Pattern.IsMatch(question)).SelectMany(p => p.Words).ToList();
}
