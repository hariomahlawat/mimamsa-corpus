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
        // "can pay be cut": Army Act ss.90-91 print "deductions from pay and allowances"
        (new(@"\bpay\b[^.?!]{0,15}\b(?:cut|docked|stopped|withheld)\b|\b(?:cut|dock|stop|withhold)(?:ting|ping|ing)?\s+(?:\w+\s+){0,2}pay\b", RegexOptions.IgnoreCase), new[] { "deductions from pay and allowances" }),
    };

    public static List<string> For(string question) => All.Where(p => p.Pattern.IsMatch(question)).SelectMany(p => p.Words).ToList();
}
