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
        (new(@"\bhand(?:ed|ing|s)?\b[^.?!]{0,40}\bover\b", RegexOptions.IgnoreCase), new[] { "delivery", "delivery of offender", "delivery to commanding officers" }),
        // "handed to a magistrate", "handed to the civil police"
        (new(@"\bhand(?:ed|ing)\s+(?:\w+\s+){0,2}to\s+(?:a|the)\s+(?:\w+\s+)?(?:magistrate|police|court|authorit)", RegexOptions.IgnoreCase), new[] { "delivery", "delivery of offender", "delivery to commanding officers" }),
        // "can pay be cut": the Army Act prints three different things, and the phrase does not say which is meant: deductions
        // (ss.90, 91, 94, 97), stoppages (ss.71, 83-85) and forfeiture of pay (ss.71, 80). All three are searched.
        (new(@"\bpay\b[^.?!]{0,15}\b(?:cut|docked|stopped|withheld)\b|\b(?:cut|dock|stop|withhold)(?:ting|ping|ing)?\s+(?:\w+\s+){0,2}pay\b", RegexOptions.IgnoreCase), new[] { "deductions from pay and allowances", "stoppages of pay and allowances", "forfeiture of pay and allowances" }),
        // the Army Act's offences and trial procedure, entry by entry from its own section headings (not from the questions that
        // failed): what a soldier or commander would say, and the words the heading prints
        (new(@"\bAWOL\b|\babsent(?:ed|s|ees?)?\b|\bover-?stay(?:ed|s|ing)?\b|\b(?:been|is|was|went|goes?|gone)\s+away\b|\b(?:(?:did|does|has|have|had)\s*(?:not|n.t)|never|fail(?:ed|s|ing)?\s+to)\s+(?:come|came|return|report|rejoin)\w*\b[^.?!]{0,30}\b(?:leave|duty|unit|battalion|regiment|camp)\b|\blate\b[^.?!]{0,20}\bleave\b|\bwithout\s+permission\b", RegexOptions.IgnoreCase), new[] { "absence without leave" }),
        (new(@"\bdesert(?:er|ers|ed|s)\b|\b(?:ran|run(?:s|ning)?)\s+away\b(?![^.?!]*\benemy\b)", RegexOptions.IgnoreCase), new[] { "desertion" }),
        (new(@"\b(?:hit|hits|hitting|struck|strikes?|striking|slap(?:s|ped|ping)?|punch(?:es|ed|ing)?|kick(?:s|ed|ing)?|beat(?:s|en|ing)?|assault(?:s|ed|ing)?|attack(?:s|ed|ing)?)\b[^.?!]{0,30}\b(?:commander|CO|officer|superior|senior|JCO|NCO|havildar|hawildar|subedar|subadar|naik|major|captain|colonel|lieutenant|brigadier)\b|\bthreaten(?:s|ed|ing)?\b[^.?!]{0,30}\b(?:commander|CO|officer|superior|senior|JCO|NCO|havildar|hawildar|subedar|subadar|naik|major|captain|colonel|lieutenant|brigadier)\b", RegexOptions.IgnoreCase), new[] { "striking or threatening superior officers" }),
        (new(@"\b(?:hit|hits|hitting|struck|strikes?|striking|slap(?:s|ped|ping)?|punch(?:es|ed|ing)?|kick(?:s|ed|ing)?|beat(?:s|en|ing)?|assault(?:s|ed|ing)?|attack(?:s|ed|ing)?)\b[^.?!]{0,30}\b(?:subordinate|junior|soldier|sepoy|jawan|recruit|rifleman|gunner|sapper|trainee)\b|\bill-?\s?treat(?:s|ed|ing|ment)?\b|\bbull(?:y|ies|ied|ying)\b|\bragging\b", RegexOptions.IgnoreCase), new[] { "ill-treating a subordinate" }),
        (new(@"\b(?:disobey(?:s|ed|ing)?|refus(?:e|es|ed|ing|al)|ignor(?:e|es|ed|ing)|(?:did|does|would|will)\s*(?:not|n.t)\s+(?:obey|follow|carry\s+out))\b[^.?!]{0,40}\b(?:orders?|commands?|instructions?)\b", RegexOptions.IgnoreCase), new[] { "disobedience to superior officer" }),
        (new(@"\b(?:drunk|drunken|drunkenness|intoxicated|under\s+the\s+influence)\b", RegexOptions.IgnoreCase), new[] { "intoxication" }),
        (new(@"\b(?:los(?:t|es?|ing)|missing|misplaced|sold|sells?|selling|pawn(?:s|ed|ing)?)\b[^.?!]{0,40}\b(?:rifle|weapons?|arms|pistol|kit|equipment|ammunition|clothing|uniform)\b", RegexOptions.IgnoreCase), new[] { "making away with equipment" }),
        (new(@"\b(?:st(?:eal|eals|ealing|ole|olen)|theft|thief|pilfer(?:s|ed|ing)?|embezzle(?:s|d|ment)?|misappropriat(?:e|es|ed|ion))\b", RegexOptions.IgnoreCase), new[] { "offences in respect of property" }),
        (new(@"\b(?:bribe(?:s|d|ry)?|kickbacks?|illegal\s+gratification)\b", RegexOptions.IgnoreCase), new[] { "extortion and corruption" }),
        (new(@"\bfalse\s+(?:complaint|accusation|allegation|charge)s?\b|\bfalsely\s+accus\w+", RegexOptions.IgnoreCase), new[] { "false accusations" }),
        (new(@"\b(?:forg(?:ed?|es|ing|ery)|fake(?:d|s)?|fudg(?:e|ed|ing)|tamper(?:ed|s|ing)?)\b[^.?!]{0,40}\b(?:documents?|records?|certificates?|registers?|reports?|bills?|vouchers?)\b", RegexOptions.IgnoreCase), new[] { "falsifying official documents and false declaration" }),
        (new(@"\b(?:conduct|misconduct|behaviou?r|act)\b[^.?!]{0,50}\b(?:against|contrary\s+to|prejudicial\s+to|affect\w*)\b[^.?!]{0,20}\bdiscipline\b|\b(?:general|residuary|catch-?all)\s+(?:section|charge|offence|provision)\b", RegexOptions.IgnoreCase), new[] { "violation of good order and discipline" }),
        (new(@"\b(?:ordinary|civil|civilian|common)\s+(?:criminal\s+)?(?:offence|crime)s?\b", RegexOptions.IgnoreCase), new[] { "civil offences" }),
        (new(@"\b(?:police|civil\s+court|criminal\s+court|magistrate|civil\s+authorit\w+)\b[^.?!]{0,60}\b(?:(?:tried|try|trial|prosecuted|court[- ]martial(?:l?ed)?)|jurisdiction)\b|\b(?:where|which\s+court|who\s+decides)\b[^.?!]{0,40}\b(?:tried|try|trial|prosecuted|court[- ]martial(?:l?ed)?)\b", RegexOptions.IgnoreCase), new[] { "choice between criminal court and court-martial" }),
        (new(@"\b(?:tried|try|trial|prosecuted|court[- ]martial(?:l?ed)?)\b[^.?!]{0,30}\b(?:twice|again|second\s+time)\b|\bdouble\s+jeopardy\b", RegexOptions.IgnoreCase), new[] { "prohibition of second trial" }),
        (new(@"\b(?:time\s*-?\s*limit|time\s*-?\s*bar(?:red)?|how\s+(?:long|late)|no\s+longer|too\s+late)\b[^.?!]{0,60}\b(?:tried|try|trial|prosecuted|court[- ]martial(?:l?ed)?)\b|\b(?:tried|try|trial|prosecuted|court[- ]martial(?:l?ed)?)\b[^.?!]{0,60}\b(?:time\s*-?\s*limit|time\s*-?\s*barred|no\s+longer|too\s+late|years?\s+later)\b", RegexOptions.IgnoreCase), new[] { "period of limitation for trial" }),
        (new(@"\b(?:retired|left\s+(?:the\s+)?(?:army|service)|released|discharged|ex-?servicem[ae]n|no\s+longer\s+(?:serving|in\s+(?:the\s+)?(?:army|service)))\b[^.?!]{0,50}\b(?:tried|try|trial|prosecuted|court[- ]martial(?:l?ed)?)\b", RegexOptions.IgnoreCase), new[] { "liability of offender who ceases to be subject to act" }),
        (new(@"\bhow\s+many\b[^.?!]{0,30}\b(?:officers?|members?)\b[^.?!]{0,50}\b(?:court|court[- ]martial)\b|\bwho\s+(?:can\s+|may\s+|must\s+)?sits?\b[^.?!]{0,30}\bcourt[- ]martial\b", RegexOptions.IgnoreCase), new[] { "composition of court-martial" }),
        (new(@"\b(?:punish\w*)\b[^.?!]{0,60}\bwithout\s+(?:a\s+|any\s+)?(?:court[- ]martial|trial)\b|\bsummar(?:y|ily)\s+(?:punish\w*|award\w*|trial|dispos\w*)\b|\b(?:CO|commanding\s+officer)\b[^.?!]{0,20}\bpunish\w*\b", RegexOptions.IgnoreCase), new[] { "punishments otherwise than by court-martial", "punishment of persons other than officers, junior commissioned officers and warrant officers" }),
        (new(@"\b(?:appeal|petition|challenge|complain)\w*\b[^.?!]{0,50}\b(?:court[- ]martial|sentence|finding|conviction)\b", RegexOptions.IgnoreCase), new[] { "remedy against order, finding or sentence of court-martial", "matters of appeal against court-martial" }),
        (new(@"\b(?:insan\w+|mad|mentally\s+ill|mental\s+illness|unsound\s+mind|psychiatric)\b[^.?!]{0,60}\b(?:(?:tried|try|trial|prosecuted|court[- ]martial(?:l?ed)?)|accused)\b|\baccused\b[^.?!]{0,60}\b(?:insan\w+|mentally\s+ill|unsound\s+mind)\b", RegexOptions.IgnoreCase), new[] { "lunacy of accused" }),
        (new(@"\bhow\s+long\b[^.?!]{0,50}\b(?:arrest|custody|detained|locked\s+up|confine\w*)\b|\b(?:held|kept|detained|locked\s+up)\b[^.?!]{0,30}\b(?:without\s+(?:a\s+)?(?:charge|trial)|in\s+custody|under\s+arrest)\b", RegexOptions.IgnoreCase), new[] { "duty of commanding officer in regard to detention", "custody of offenders" }),
        // what each kind of court-martial may award (Army Act ss.118-120)
        (new(@"\bsummary\s+court[- ]martial\b[^.?!]{0,40}\b(?:award|sentence|impose|give|pass)\w*\b", RegexOptions.IgnoreCase), new[] { "powers of summary courts-martial" }),
        (new(@"\bdistrict\s+court[- ]martial\b[^.?!]{0,40}\b(?:award|sentence|impose|give|pass)\w*\b", RegexOptions.IgnoreCase), new[] { "powers of district courts-martial" }),
        (new(@"\bgeneral\s+court[- ]martial\b[^.?!]{0,40}\b(?:award|sentence|impose|give|pass)\w*\b", RegexOptions.IgnoreCase), new[] { "powers of general and summary general courts-martial" }),
    };

    public static List<string> For(string question) => All.Where(p => p.Pattern.IsMatch(question)).SelectMany(p => p.Words).ToList();
}
