using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Search;

/// Which held instrument the words beside a provision number name ("the Entitlement Rules 2008", "AFT (Practice) Rules 2009", "DSR Volume I").
/// Names come from the held titles: a shorter form is accepted only when it fits one held instrument, and a year, part or volume in the
/// question must agree with the copy held. Used only for provisions a question names; ordinary search does not use it.
public sealed class InstrumentNames
{
    public enum Fit { None, Held, Differs, Several, Other }
    /// Held: the documents of the one instrument named. Differs: the same name is held only with another year, part or volume. Several: more than
    /// one held instrument fits. Other: the words beside the name make it another instrument ("the X Act of Pakistan", "the X Act (Leave) Rules");
    /// Docs is the held one it must not be taken for. Phrase: the words read as the name.
    public sealed record Reading(Fit Fit, IReadOnlyList<DocumentRecord> Docs, string Phrase)
    {
        /// The reference names no instrument itself: this is the one beside its neighbour ("section 45 of the X Act and rule 22").
        public bool Neighbours { get; init; }
        /// Words stand before the name that may or may not belong to it ("GCM Army Act", "Foreign-sounding Army Act"). The held instrument is
        /// used and the officer is told how the name was read: guessing either way without a word is the fault.
        public bool Unexplained { get; init; }
    }

    /// "part": parts and volumes as numbers; a set printed in volumes is one instrument.
    sealed record Name(HashSet<string> Words, string? Kind, HashSet<int> Years, int? Part, int? Volume);
    sealed record Token(string Text, int Start, int End);

    static readonly HashSet<string> Joining = new(StringComparer.Ordinal) { "the", "of", "for", "to", "and", "on", "by" };
    static readonly Dictionary<string, string> Kinds = new(StringComparer.Ordinal)
    {
        ["act"] = "act", ["rule"] = "rules", ["rules"] = "rules", ["regulation"] = "regulations", ["regulations"] = "regulations", ["regs"] = "regulations",
        ["code"] = "code", ["sanhita"] = "sanhita", ["adhiniyam"] = "adhiniyam",
    };
    /// Short forms no held title prints. The owner designated the held Regulations for the Army as the Defence Service Regulations (16 Dec 2026).
    static readonly Dictionary<string, string> Short = Legal.LegalIdentifierResolver.Aliases.Concat(new Dictionary<string, string> { ["dsr"] = "regulations army", ["ra"] = "regulations army" })
        .ToDictionary(x => x.Key, x => x.Value, StringComparer.Ordinal);

    readonly List<(DocumentRecord Doc, Name Name)> _held;
    readonly HashSet<string> _titleWords;

    public InstrumentNames(IEnumerable<DocumentRecord> docs)
    {
        _held = docs.Where(d => d.DocType is "act" or "rules" or "regulations").Select(d => (d, OfTitle(d))).Where(x => x.Item2.Kind is not null).ToList();
        _titleWords = _held.SelectMany(x => x.Name.Words).ToHashSet(StringComparer.Ordinal);
    }

    static Name OfTitle(DocumentRecord d)
    {
        var t = Regex.Replace(d.Title ?? "", @"\((?:act\s+)?no\b[^)]*\)|\(paragraphs[^)]*\)|,?\s*typed copy|,\s*with the .*$", "", RegexOptions.IgnoreCase | RegexOptions.Singleline);
        var n = Read(t);
        if (n.Years.Count == 0)
        {
            if (ServiceRegulations.Is(d) && Regex.Match(d.DocId, @"-((?:18|19|20)\d\d)-") is { Success: true } y) n.Years.Add(int.Parse(y.Groups[1].Value));
            if (d.Year is { } issued) n.Years.Add(issued);
            foreach (Match m in Regex.Matches(d.Number ?? "", @"\b(?:18|19|20)\d\d\b")) n.Years.Add(int.Parse(m.Value));   // "45 of 1860"
        }
        return n;
    }

    static Name Read(string text)
    {
        var words = new HashSet<string>(StringComparer.Ordinal); var years = new HashSet<int>(); string? kind = null; int? part = null, volume = null;
        text = Regex.Replace(text, @"\b(?<w>part|pt|volume|vol)\.?[\s\-]*(?<n>[IVX]{1,4}|\d{1,2})\b", m =>
        {
            int n = Number(m.Groups["n"].Value); if (char.ToLowerInvariant(m.Groups["w"].Value[0]) == 'p') part = n; else volume = n;
            return " ";
        }, RegexOptions.IgnoreCase);
        void Add(string w)
        {
            if (Kinds.TryGetValue(w, out var k)) { kind = k; if (k is "sanhita" or "adhiniyam") words.Add(w); return; }
            if (!Joining.Contains(w)) words.Add(w.Length > 3 && w.EndsWith('s') && !w.EndsWith("ss", StringComparison.Ordinal) ? w[..^1] : w);
        }
        foreach (Match m in Regex.Matches(text, @"[A-Za-z]+|\d+"))
        {
            var w = m.Value.ToLowerInvariant();
            if (char.IsDigit(w[0])) { if (Regex.IsMatch(w, @"^(?:18|19|20)\d\d$")) years.Add(int.Parse(w)); continue; }
            if (m.Value.Skip(1).Any(char.IsUpper) && Short.TryGetValue(w, out var full)) foreach (var x in full.Split(' ')) Add(x);
            else Add(w);
        }
        if (kind == "regulations" && words.SetEquals(["defence", "service"])) words = new(StringComparer.Ordinal) { "army" };
        return new Name(words, kind, years, part, volume);
    }
    static int Number(string n) => int.TryParse(n, out var i) ? i : n.ToUpperInvariant() switch { "I" => 1, "II" => 2, "III" => 3, "IV" => 4, "V" => 5, "VI" => 6, "VII" => 7, "VIII" => 8, "IX" => 9, "X" => 10, _ => 0 };

    /// Words that say whose instrument it is, never which one.
    static readonly HashSet<string> Bodies = new(StringComparer.Ordinal) { "army", "navy", "naval", "air", "force", "armed", "defence", "service", "military", "indian", "india", "central", "government" };

    /// Whether a shortened name holds a word that sets the instrument apart: one that no held title on another subject prints. "Entitlement Rules" does;
    /// "Air Force Rules" is not short for the Army and Air Force (Disposal of Private Property) Rules, whatever else is held.
    bool SetsApart(Name q, List<(DocumentRecord Doc, Name Name)> all) => q.Words.Any(w => !Bodies.Contains(w)
        && _held.Where(h => h.Name.Words.Contains(w) && (q.Words.Contains("amendment") || !h.Name.Words.Contains("amendment"))).All(h => all.Any(a => a.Name.Words.SetEquals(h.Name.Words))));

    /// "Compare X Act" is a request about the X Act: the capital opens the sentence. "Foreign X Act" keeps its first word.
    public static string WithoutVerb(string name) => Regex.Replace(name, @"^(?:Compare|Explain|Show|Quote|Read|See|Give|Tell|Summarise|Summarize|Describe|Discuss|State|Find|Please|Define|Interpret|List|Open|Print)\s+", "");

    Reading Fits(string phrase)
    {
        var q = Read(phrase);
        if (q.Kind is null || q.Words.Count == 0) return new(Fit.None, [], phrase);
        var all = _held.Where(h => h.Name.Kind == q.Kind && q.Words.IsSubsetOf(h.Name.Words) && (q.Words.Contains("amendment") || !h.Name.Words.Contains("amendment"))).ToList();
        if (all.Any(h => h.Name.Words.Count == q.Words.Count)) all = all.Where(h => h.Name.Words.Count == q.Words.Count).ToList();   // the full name, before any longer one
        if (all.Count == 0) return new(Fit.None, [], phrase);
        bool named = all[0].Name.Words.Count == q.Words.Count || SetsApart(q, all);
        var fit = all.Where(h => (q.Years.Count == 0 || q.Years.Overlaps(h.Name.Years)) && (q.Part is null || q.Part == h.Name.Part) && (q.Volume is null || q.Volume == h.Name.Volume)).ToList();
        if (fit.Count == 0) return !named ? new(Fit.None, [], phrase) : new(Fit.Differs, all.Select(h => h.Doc).ToList(), phrase);
        bool one = fit.Select(h => string.Join(' ', h.Name.Words.Order(StringComparer.Ordinal))).Distinct().Count() == 1
                   && (fit.All(h => h.Name.Part is not null || h.Name.Volume is not null) || fit.Select(h => string.Join(',', h.Name.Years.Order())).Distinct().Count() == 1);
        if (one && !named) return new(Fit.None, [], phrase);
        return new(one ? Fit.Held : Fit.Several, fit.Select(h => h.Doc).ToList(), phrase);
    }

    /// The part and volume a held title prints: the same number in two parts of a set is two provisions.
    public (int? Part, int? Volume) PartOf(DocumentRecord d) => _held.FirstOrDefault(h => ReferenceEquals(h.Doc, d)).Name is { } n ? (n.Part, n.Volume) : (null, null);

    /// The instrument each reference names; one joined to its neighbour ("sections 38 and 39 of the X Act") takes the neighbour's.
    public IReadOnlyList<Reading> Beside(string question, IReadOnlyList<(int Start, int End)> references)
    {
        var got = references.Select((r, i) => Beside(question, r.Start, r.End, i > 0 ? references[i - 1].End : 0, i + 1 < references.Count ? references[i + 1].Start : question.Length)).ToList();
        bool Joined(int i) => Regex.IsMatch(question[references[i].End..Math.Max(references[i].End, references[i + 1].Start)], @"^[\s,]*(?:and|or|&|read with|r/w)?[\s,]*$", RegexOptions.IgnoreCase);
        for (int i = got.Count - 2; i >= 0; i--) if (got[i].Phrase.Length == 0 && Joined(i)) got[i] = got[i + 1] with { Neighbours = true };
        for (int i = 1; i < got.Count; i++) if (got[i].Phrase.Length == 0 && Joined(i - 1)) got[i] = got[i - 1] with { Neighbours = true };
        return got;
    }

    /// The instrument named after ("rule 5 of the X Rules") or else before ("X Rules rule 5") a reference at [start, end); the text looked at
    /// stops at the neighbouring references.
    public Reading Beside(string question, int start, int end, int previousEnd, int nextStart)
    {
        var after = Regex.Match(question[end..nextStart], @"^\s*(?:,\s*)?(?:(?:of|under|in)\s+)?(?:the\s+)?", RegexOptions.IgnoreCase);
        int from = end + after.Length;
        // "section 39 and the X Rules rule 22": what follows "and" belongs to the next reference
        var tail = Regex.IsMatch(question[end..nextStart], @"^\s*,?\s*(?:and|or|&)\s", RegexOptions.IgnoreCase) ? [] : Tokens(question, from, nextStart, false);
        Reading? Named(List<Token> t) => t.Count == 0 ? null : Best(question, Enumerable.Range(1, t.Count).Reverse().Select(n => (t[0].Start, t[n - 1].End, n == t.Count || MayDrop(question, t, n) ? Extra.None : Extra.Another)), t[0].Start, nextStart);
        var best = Named(tail);
        // "the Indian X Act 1950" for a held "X Act 1950": read so, and said, since an older Act may have had that very name
        if (best is null or { Fit: Fit.None } && tail.Count > 1 && tail[0].Text.Equals("Indian", StringComparison.OrdinalIgnoreCase) && Named(tail.Skip(1).ToList()) is { Fit: not Fit.None } without)
            best = Indian(tail[0].Text, without);
        // "X Act section 39, X Rules rule 22": the name after the comma leads to the next reference, when section 39 has one before it
        bool leads = tail.Count > 0 && nextStart < question.Length && !Regex.IsMatch(after.Value, @"\b(?:of|under|in)\b", RegexOptions.IgnoreCase) && string.IsNullOrWhiteSpace(question[tail[^1].End..nextStart]);
        if (!leads && best is { Fit: not Fit.None }) return best;
        nextStart = Math.Max(nextStart, end);
        var lead = Tokens(question, previousEnd, start, true);
        bool shared = previousEnd > 0 && Regex.IsMatch(question[previousEnd..start], @"(?:\band|\bor|&|,)\s*$", RegexOptions.IgnoreCase);   // the words before belong to the reference before
        var before = Best(question, Enumerable.Range(0, lead.Count).Select(n => (lead[n].Start, lead[^1].End, n == 0 ? Extra.None : Before(question, lead[0].Start, lead[n].Start))), previousEnd, start);
        // the same with the name first: "Indian X Act section 5"
        if (before is { Fit: not Fit.None } && Enumerable.Range(1, Math.Max(0, lead.Count - 1)).FirstOrDefault(n => question.AsSpan(lead[n].Start).StartsWith(before.Phrase)) is > 0 and var at
            && lead[at - 1].Text.Equals("Indian", StringComparison.OrdinalIgnoreCase)) before = Indian(lead[at - 1].Text, before);
        if (leads && shared && best is { Fit: not Fit.None }) return best;
        return before is { Fit: not Fit.None } ? before with { Neighbours = shared } : best ?? before ?? new(Fit.None, [], "");
    }

    static Reading Indian(string word, Reading m) => m with { Unexplained = m.Fit == Fit.Held, Phrase = word + " " + m.Phrase };

    /// The longest form that fits an instrument; else the longest that nearly does; else, when a kind of instrument is named, the words themselves.
    Reading? Best(string question, IEnumerable<(int Start, int End, Extra Before)> forms, int from, int to)
    {
        var got = new List<Reading>();
        foreach (var f in forms)
        {
            string name = question[f.Start..f.End].Trim(' ', ',', '\n', '\r'); var m = Fits(name);
            if (m.Fit is Fit.Held or Fit.Differs or Fit.Several && AnotherIn(question, f.Start, f.End, from, to, name, m) is { } another) m = new(Fit.Other, m.Docs, another);
            else if (f.Before == Extra.Another) continue;      // a year, part or volume would be left off: looked at only for "the X Act of Pakistan 1952"
            // words that may belong to the name: only the whole title is read past them ("X Tribunal Act" is not short for a held "Y Tribunal Act")
            else if (f.Before == Extra.Unexplained)
            {
                string whole = Unexplained(question[from..f.Start]) + question[f.Start..f.End].Trim(); int words = Read(name).Words.Count;
                m = m.Fit is Fit.Held or Fit.Differs && m.Docs.All(d => _held.First(h => ReferenceEquals(h.Doc, d)).Name.Words.Count == words)
                    ? m with { Unexplained = m.Fit == Fit.Held, Phrase = m.Fit == Fit.Held ? whole : name } : new(Fit.None, [], whole);
            }
            if (m is { Fit: Fit.Held, Unexplained: false })
            {
                string bare = Regex.Replace(question[f.Start..f.End], @"(?:[\s,]+(?:of|for|in|and|or|the))+$", "", RegexOptions.IgnoreCase);
                if (After(question[(f.Start + bare.Length)..Math.Max(f.End, to)], m) is { Length: > 0 } more) m = m with { Unexplained = true, Phrase = (bare + more).Trim() };
            }
            got.Add(m);
        }
        return got.FirstOrDefault(m => m.Fit == Fit.Other) ?? got.FirstOrDefault(m => m.Fit == Fit.Held) ?? got.FirstOrDefault(m => m.Fit != Fit.None) ?? got.FirstOrDefault(m => Read(m.Phrase) is { Kind: not null, Words.Count: > 0 });
    }

    /// Words may be left off the end of a name, but not its year, part or volume; what follows "and", "or" or a comma may be another name.
    static bool MayDrop(string q, List<Token> t, int keep)
    {
        var next = t[keep].Text.ToLowerInvariant();
        if (next is "and" or "or" or "&" || q[t[keep - 1].End..t[keep].Start].Contains(',') && !Regex.IsMatch(next, @"^\(?(?:\d|part|pt|vol)")) return true;
        return !Regex.IsMatch(q[t[keep].Start..t[^1].End], @"\b(?:(?:18|19|20)\d\d|part|pt|volume|vol)\b", RegexOptions.IgnoreCase);
    }

    enum Extra { None, Unexplained, Another }
    /// What the words before a name mean for it. A part, volume or year there belongs to it ("Volume III of DSR"), whatever volumes are held.
    /// The words a question opens with, a date, ordinary words in small letters and another instrument do not.
    static Extra Before(string q, int from, int to)
    {
        if (Read(q[from..to]).Kind is not null) return Extra.None;
        if (!Regex.Matches(q[from..to], @"\b(?:part|pt|volume|vol)\b\.?[\s\-]*(?:[IVX]{1,4}|\d{1,2})\b|\b(?:18|19|20)\d\d\b", RegexOptions.IgnoreCase)
            .All(m => char.IsDigit(m.Value[0]) && InDate.IsMatch(q[..(from + m.Index)]))) return Extra.Another;
        return Unexplained(q[from..to]).Length > 0 ? Extra.Unexplained : Extra.None;
    }
    /// The capitalised words right before a name that nothing explains: "GCM ", "Major Sharma ".
    static string Unexplained(string before)
    {
        var run = Regex.Match(before, @"(?:\p{Lu}[\p{L}'’\-]*\s+)+$").Value; var words = Regex.Matches(run, @"\S+").ToList();
        var first = words.FirstOrDefault(w => !Opening.IsMatch(w.Value));
        return first is null ? "" : run[first.Index..];
    }

    /// The same behind a name: "of Uganda", "(Uganda)". Whose it is or what it is about is left to the reader; the words of the title itself, a date and
    /// another instrument are explained.
    static string After(string rest, Reading held)
    {
        var m = Regex.Match(rest, @"^\s*(?:,\s*)?(?:(?:of|for)\s+(?:the\s+)?(?<w>\p{Lu}[\p{L}'’\-]*(?:\s+\p{Lu}[\p{L}'’\-]*)*)|\(\s*(?<w>\p{Lu}\p{Ll}[\p{L}\s\-]*)\)|(?<w>\p{Lu}\p{Ll}[\p{L}\-]*)\s*(?=[?.!,;]|$))");
        if (!m.Success || Read(m.Groups["w"].Value).Kind is not null) return "";
        bool Explained(string w) => Bodies.Contains(w.ToLowerInvariant()) || w is "Parliament" || Opening.IsMatch(w) || held.Docs.Any(d => Read(d.Title).Words.Contains(w.ToLowerInvariant()));
        return m.Groups["w"].Value.Split(' ', StringSplitOptions.RemoveEmptyEntries).All(Explained) ? "" : m.Value.TrimEnd();
    }

    /// Other countries, and bodies with an Act or Rules of their own: with one of these the name is another instrument's, in capitals or not.
    const string Elsewhere = @"(?i:pakistan(?:i)?|bangladesh(?:i)?|nepal(?:ese|i)?|bhutan(?:ese)?|sri\s+lankan?|myanmar|burmese|china|chinese|british|american|australian?|canadian|canada|russian?|israeli?|united\s+kingdom|united\s+states|england|great\s+britain)|UK|U\.K\.|USA?|U\.S\.";
    static readonly Regex Preceded = new(@"\b(?:" + Elsewhere + @"|(?i:foreign|territorial))\s+$", RegexOptions.CultureInvariant);
    static readonly Regex Followed = new(@"^\s*(?:,\s*|\(\s*)?(?i:of\s+)?(?i:the\s+)?(?:" + Elsewhere + @")\b\)?", RegexOptions.CultureInvariant);
    static readonly Regex LongerName = new(@"^\s*(?:\(?\p{Lu}[\p{L}\-]*\)?\s+){0,4}?(?:Rules?|Act|Regulations?|Code|Bill|Order|Ordinance)\b(?!\s*(?:No\.?\s*)?\d)", RegexOptions.CultureInvariant);
    static readonly Regex OtherService = new(@"^\s*(?:\(\s*)?for\s+(?:the\s+)?(?:navy|naval|air\s+force|coast\s+guard)\b", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    /// The name as written when the words around it make it another instrument than the held one it fits; null when they do not.
    string? AnotherIn(string q, int start, int end, int from, int to, string name, Reading held)
    {
        if (Preceded.Match(q[from..start]) is { Success: true } b) return q[(from + b.Index)..end].Trim();
        string rest = q[end..Math.Max(end, to)];
        if (Followed.Match(rest) is { Success: true } a) return q[start..(end + a.Length)].Trim();
        if (LongerName.Match(rest) is { Success: true } l && Fits(l.Value.Trim()).Fit == Fit.None) return q[start..(end + l.Length)].Trim();
        // "Defence Service Regulations for the Navy": the short name says no service, the words after it do
        return !Regex.IsMatch(name, "army", RegexOptions.IgnoreCase) && held.Docs.Any(d => ServiceRegulations.Is(d)) && OtherService.Match(rest) is { Success: true } o ? q[start..(end + o.Length)].Trim() : null;
    }

    static readonly Regex Opening = new(@"^(?:indian?|what|which|who|whom|whose|when|where|why|how|is|are|was|were|does|do|did|can|could|may|might|must|shall|should|will|would|has|have|had|if|whether|under|in|on|at|by|for|from|with|as|per|and|or|but|the|a|an|any|of|to|his|her|their|my|our|it|this|that|both|also|then|please|kindly|tell|me|about|regarding|concerning|vide|refer|compare|explain|show|quote|read|see|give|summari[sz]e|describe|discuss|state|find|define|interpret|list|open|print|section|rule|regulation|para|paragraph|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|(?:mon|tues|wednes|thurs|fri|satur|sun)day)$",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    static readonly Regex InDate = new(@"(?:\b(?:in|on|since|until|till|before|after|during|dated|year|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?)\s+|\d{1,2}[./-]\d{1,2}[./-])$",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    /// "on 3 March 2025", "in 2026": when something happened, not part of a name. A year straight after the name is ("the X Act 1950").
    static readonly Regex When = new(@"\s(?:on|in|by|from|since|until|till|before|after|during|dated|w\.?e\.?f\.?)\s+(?:the\s+|about\s+|early\s+|late\s+|mid[-\s])?(?:\d{1,2}(?:st|nd|rd|th)?\b[\s./-]|(?:18|19|20)\d\d\b|year\b|(?:last|next|this)\s|(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b)",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    /// The run of name-like words from (or, backwards, up to) the reference: capitals, title words, years, parts and the small words between them.
    List<Token> Tokens(string q, int from, int to, bool backwards)
    {
        if (!backwards && from < to && When.Match(q, from, to - from) is { Success: true } date) to = date.Index;
        var all = Regex.Matches(q[from..to], @"[^\s]+").Select(m => new Token(m.Value, from + m.Index, from + m.Index + m.Length)).ToList();
        if (backwards) all.Reverse();
        var run = new List<Token>();
        foreach (var t in all)
        {
            bool stop = Regex.IsMatch(t.Text, @"[?;:!]$|(?<=[a-z)\d])\.$") && !Regex.IsMatch(t.Text, @"^\(?(?:vol|pt|regs)\.$", RegexOptions.IgnoreCase);
            if (backwards && stop && run.Count + 1 > 0) break;
            var bare = t.Text.Trim('(', ')', ',', '.', '"', '\'', '“', '”', '’', '‘', '?', ';', ':', '!');
            var low = bare.ToLowerInvariant();
            bool like = bare.Length > 0 && (char.IsUpper(bare[0]) || char.IsDigit(bare[0]) && Regex.IsMatch(bare, @"^(?:18|19|20)\d\d$|^\d{1,2}$") || bare == "&" || Joining.Contains(low) || Kinds.ContainsKey(low)
                        || low is "or" or "part" or "volume" or "vol" or "pt" || Regex.Matches(low, "[a-z]+").Select(x => x.Value) is var p && p.Any() && p.All(x => _titleWords.Contains(x) || _titleWords.Contains(x.TrimEnd('s'))));
            if (!like) break;
            run.Add(new Token(t.Text, t.Start, t.Start + t.Text.TrimEnd('?', ';', ':', '!').Length));
            if (stop) break;
        }
        while (run.Count > 0 && (Joining.Contains(run[^1].Text.ToLowerInvariant()) || run[^1].Text is "&" or "or")) run.RemoveAt(run.Count - 1);
        if (backwards) run.Reverse();
        return run;
    }
}
