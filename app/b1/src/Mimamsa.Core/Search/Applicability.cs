using System.Text.Json;
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Search;

/// PREREG_A (development only, never active under activation): personnel applicability of shown provisions.
/// The scope table (scope_table.json, built at dev time from each unit's own heading or enacting words; the category of the
/// person AFFECTED, never of the authority) and the rank term file (l3_terms.json, source-transcribed) live outside the repo.
/// The person in question is taken only from a printed rank title with a name, or an indefinite introduction ("a sepoy who");
/// role appositions are functionaries; persons of different categories, or none, give no person (no label, no demotion).
/// A provision is marked only when its scope and the person's categories are DISJOINT. The note is conditional and anchored
/// to the provision's own words; it never says that a provision applies or does not apply.
public sealed class Applicability
{
    public sealed record Scope(string[] Categories, string Words);
    public sealed record Person(string[] Categories, bool Army, string Words);

    readonly Dictionary<(string Doc, string Number), Scope> _scope = new();
    readonly Dictionary<string, string> _byAct = new(StringComparer.Ordinal);
    readonly List<(string Title, string[] Cats, bool Army)> _titles = new();

    static readonly Dictionary<string, string[]> Group = new()
    {
        ["officer"] = ["officer"], ["junior commissioned officer"] = ["jco"], ["warrant officer"] = ["wo"],
        ["non-commissioned officer"] = ["nco"], ["enrolled (group D)"] = ["other_ranks"],
    };
    static readonly Dictionary<string, string[]> Ambiguous = new() { ["Lance Naik"] = ["nco", "other_ranks"], ["Acting Lance Dafadar"] = ["nco", "other_ranks"] };
    static readonly string[] Below = ["jco", "wo", "nco", "other_ranks"];
    static readonly (string Pat, string[] Cats)[] Generic =
    [
        (@"junior commissioned officer|(?-i:\bJCO\b)", ["jco"]), (@"non-commissioned officer|(?-i:\bNCO\b)", ["nco"]),
        (@"warrant officer", ["wo"]), (@"(?<![\w-])officer", ["officer"]), (@"other rank|(?-i:\bOR\b)|enrolled person", Below),
    ];
    static readonly Regex Role = new(@"(?i)(commanding officer|\bC\.?O\.?\b|\bO\.?C\.?\b|officer commanding|adjutant|presiding officer|president|member|convening|superior|his|her|their|brigade commander|area commander|judge.advocate|defending officer|prosecutor|inquiring officer|witness|court)\W{0,3}$", RegexOptions.Compiled);
    // v2 (Fable A5 audit, general rules; identical to person_category.py v2, sha c7e8efd3)
    const string Prefix = @"(?:(?:Ex-|Ex\s|Late\s|Retd\.?\s|Retired\s)\s*)?";
    const string Trade = @"(?:\s*\([A-Za-z ./&-]{2,30}\))?";
    static readonly Regex VerbAfter = new(@"(?i)^(?:\s*,[^,]{0,60},|\s*(?:of|from|in|at|with|aged)\s+[^,.;:?!]{0,50}?)?\s*(?:who\s+)?(?:(?:was|is|were|has\s+been|had\s+been|have\s+been|being)\s+(?:(?:not|never|also|then|later|duly|properly|ever|wrongly|allegedly|subsequently|eventually)\s+)*(?:charged|tried|convicted|sentenced|found|discharged|dismissed|released|invalided|boarded|removed|retired|posted|granted|denied|injured|hurt|admitted|arrested|detained|placed|reduced|awarded|enrolled|cashiered|punished|court-martialled|recorded|declared|brought|handed|apprehended|summoned|refused|paid|deducted|stopped|transferred|attached|suspended|reverted|superseded|\w+ed\b|\w+en\b)|(?:has\s+|had\s+|then\s+|later\s+|allegedly\s+|also\s+)?(?:absent\w*|deserted|left|went|overstay\w*|overstayed|failed|refused|refuses|disobey\w*|struck|assaulted|stole|lost|sold|misused|misbehav\w*|claim\w*|appl(?:y|ies|ied)|seek\w*|sought|wants?|wish\w*|died|suffered|appeal\w*|petition\w*|complain\w*|contend\w*|says|said|admit\w*|pleaded|joined|served|serves|reported|returned|surrendered|overslept|slept|drank|faces|quarrel\w*|fought|abused|threatened|fired|shot|ran|fled|married|resigned|requested|sought|got|became|developed|fell)\b)", RegexOptions.Compiled);
    static readonly Regex RoleAfter = new(@"(?i)^(?:\s*,)?\s*(?:who\s+(?:was|is)\s+)?(?:the\s+|his\s+|as\s+)?(?:commanding officer|\bC\.?O\b|adjutant|presiding officer|president|counsel|convening|defending officer|prosecutor|judge|member|officer commanding|inquiring officer)", RegexOptions.Compiled);
    static readonly Regex ObjectBefore = new(@"(?i)\b(?:against|trial of|case of|claim of|discharge of|dismissal of|petition of|appeal of|widow of|wife of|son of|daughter of|on behalf of|tried|charged|discharged|dismissed|punished|court-martialled)\s+$", RegexOptions.Compiled);
    static readonly HashSet<string> NotName = new(StringComparer.Ordinal) { "Army", "Act", "Rules", "Regulations", "Court" };

    public static Applicability Load(string scopeTablePath, string termsPath)
    {
        var a = new Applicability();
        using (var st = JsonDocument.Parse(File.ReadAllBytes(scopeTablePath)))
        {
            foreach (var u in st.RootElement.GetProperty("units").EnumerateArray())
            {
                if (u.GetProperty("scope").ValueKind != JsonValueKind.Array) continue;   // "GENERAL"
                var cats = u.GetProperty("scope").EnumerateArray().Select(x => x.GetString()!).ToArray();
                var ev = u.GetProperty("evidence").EnumerateArray().FirstOrDefault();
                string words = ev.ValueKind == JsonValueKind.Object ? ev.GetProperty("words").GetString() ?? "" : "";
                a._scope[(u.GetProperty("doc_id").GetString()!, u.GetProperty("number").GetString()!)] = new Scope(cats, words);
            }
            foreach (var p in st.RootElement.GetProperty("by_act").EnumerateObject()) a._byAct[p.Name] = p.Value.GetString()!;
        }
        using (var tt = JsonDocument.Parse(File.ReadAllBytes(termsPath)))
            foreach (var g in tt.RootElement.GetProperty("wide").GetProperty("rank_titles").EnumerateObject())
                foreach (var t in g.Value.GetProperty("titles").EnumerateArray())
                {
                    var title = t.GetString()!;
                    a._titles.Add((title, Ambiguous.GetValueOrDefault(title) ?? Group[g.Name], g.Name != "officer"));
                }
        a._titles.Add(("Recruit", ["other_ranks"], true));   // v2: an enrolled person under training
        a._titles.Sort((x, y) => y.Title.Length.CompareTo(x.Title.Length));
        return a;
    }

    public int ScopedUnits => _scope.Count;

    /// The person whose conduct or rights are in question, or null when none or more than one category is identified.
    public Person? PersonOf(string q)
    {
        var claimed = new bool[q.Length];
        var found = new List<(string[] Cats, bool Army, string Words, int At)>();
        bool Free(int s, int e) { for (int k = s; k < e; k++) if (claimed[k]) return false; return true; }
        void Claim(int s, int e) { for (int k = s; k < e; k++) claimed[k] = true; }
        foreach (var (title, cats, army) in _titles)
        {
            foreach (Match m in Regex.Matches(q, @"(?<![\w-])" + Prefix + Regex.Escape(title) + @"s?" + Trade + @"\s+(?:[A-Z][a-z]+\.?\s*){1,3}"))
            {
                int s = m.Index, e = m.Index + m.Length;
                if (!Free(s, e) || Role.IsMatch(q[Math.Max(0, s - 30)..s])) continue;
                var after = q[e..Math.Min(q.Length, e + 120)];
                if (RoleAfter.IsMatch(after)) continue;
                if (!VerbAfter.IsMatch(after) && !ObjectBefore.IsMatch(q[Math.Max(0, s - 30)..s])) continue;   // v2: not subject or object of conduct
                var next = q[(s + m.Value.IndexOf(title, StringComparison.Ordinal) + title.Length)..].TrimStart().Split(' ', 2)[0].TrimEnd(',', '.');
                if (NotName.Contains(next)) continue;
                Claim(s, e); found.Add((cats, army, m.Value.Trim(), s));
            }
            foreach (Match m in Regex.Matches(q, @"(?i)\b(?:a|an)\s+(?:serving\s+|retired\s+|young\s+)?" + Regex.Escape(title) + @"\b(?=\s+(?:who|was|is|has|had|of|in|with|named|called)\b)"))
            {
                if (!Free(m.Index, m.Index + m.Length)) continue;
                Claim(m.Index, m.Index + m.Length); found.Add((cats, army, m.Value.Trim(), m.Index));
            }
        }
        foreach (var (pat, cats) in Generic)
            foreach (Match m in Regex.Matches(q, @"(?i)\b(?:a|an)\s+(?:serving\s+|retired\s+)?(?:" + pat + @")\b(?=\s+(?:who|was|is|has|had|of|in|with)\b)"))
            {
                if (!Free(m.Index, m.Index + m.Length)) continue;
                Claim(m.Index, m.Index + m.Length); found.Add((cats, false, m.Value.Trim(), m.Index));
            }
        if (found.Count == 0) return null;
        var sets = found.Select(f => string.Join("/", f.Cats.OrderBy(c => c, StringComparer.Ordinal))).Distinct().ToList();
        if (sets.Count > 1) return null;
        var first = found.OrderBy(f => f.At).First();
        bool armyQ = found.Any(f => f.Army) || Regex.IsMatch(q, @"\b(?:Indian )?Army\b");
        return new Person(first.Cats, armyQ, first.Words);
    }

    static string Plural(string c) => c switch
    {
        "officer" => "officers", "jco" => "junior commissioned officers", "wo" => "warrant officers",
        "nco" => "non-commissioned officers", _ => "other ranks",
    };
    static string Names(IEnumerable<string> cats)
    {
        var l = cats.Select(Plural).ToList();
        return l.Count <= 1 ? string.Concat(l) : string.Join(", ", l.Take(l.Count - 1)) + " and " + l[^1];
    }

    /// The conditional note for one shown passage, or null. `units` are the provision units the passage overlaps; a note is
    /// given only when every overlapping unit carries the same incompatible scope (an ambiguous passage gets none).
    public string? NoteFor(Person? person, string docId, IReadOnlyList<(string Number, string Label)> units)
    {
        if (person is null) return null;
        if (_byAct.TryGetValue(docId, out var service))
            return person.Army ? $"This provision is from the {(service == "navy" ? "Navy Act" : "Air Force Act")}. The person in the question appears to be {person.Words} (Army)." : null;
        if (units.Count == 0) return null;
        var scopes = units.Select(u => _scope.GetValueOrDefault((docId, u.Number))).ToList();
        if (scopes.Any(s => s is null)) return null;   // a GENERAL unit among them: no note
        var keys = scopes.Select(s => string.Join("/", s!.Categories)).Distinct().ToList();
        if (keys.Count != 1) return null;
        var sc = scopes[0]!;
        if (sc.Categories.Intersect(person.Categories).Any()) return null;
        var words = string.Join(" ", sc.Words.Split(' ', StringSplitOptions.RemoveEmptyEntries).Take(8));
        return $"This provision is expressed to apply to {Names(sc.Categories)} ({units[0].Label}: '{words}'). The person in the question appears to be {person.Words} ({Names(person.Categories)}).";
    }

    /// A1 demotion (A6): marked items among the first `head` move to just after the items that replace them; nothing leaves the
    /// shown list. With more than `head` shown items, the next unmarked items move up into the first `head`; otherwise marked
    /// items move to the end of the list.
    public static List<T> Demote<T>(List<T> shown, int head, Func<T, bool> marked)
    {
        int h = Math.Min(head, shown.Count);
        var top = shown.Take(h).ToList(); var rest = shown.Skip(h).ToList();
        var down = top.Where(marked).ToList();
        if (down.Count == 0) return shown;
        var keep = top.Where(x => !marked(x)).ToList();
        var up = rest.Where(x => !marked(x)).Take(down.Count).ToList();
        var restLeft = rest.Where(x => !up.Contains(x)).ToList();
        return keep.Concat(up).Concat(down).Concat(restLeft).ToList();
    }
}
