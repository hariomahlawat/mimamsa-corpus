// R1.1 MIML integration, experiment configuration 3 (owner direction 2026-12-16: MIML is authorised for use within
// Mimamsa and central to its research architecture). Military users read the Manual of Military Law before the Acts and
// Rules; its paragraphs name the operative provisions. This component holds the Manual's paragraph map at locator level
// (part, chapter, sub-heading and short heading of each paragraph, and the Army Act sections and Army Rules the paragraph
// cites) and, for a question, returns the provisions cited by the best-matching paragraphs. The research agent then
// retrieves and quotes those provisions from the held Acts and Rules: the Manual guides navigation, and the statute text
// is what is verified and shown. No Manual wording is held here beyond headings, and nothing here is legal authority
// (the Manual's edition and authenticity are unverified).
namespace Mimamsa.Core.Search;

/// One Manual paragraph: its locator, heading words and the provisions it cites ("s.39" = Army Act, "r.22" = Army Rules).
public sealed record MimlParagraph(string Locator, string Headings, IReadOnlyList<string> Sections, IReadOnlyList<string> Rules);

/// A paragraph that matched a question, with its score and the words that matched.
public sealed record MimlMatch(MimlParagraph Paragraph, double Score, IReadOnlyList<string> Matched);

public sealed class MimlNavigation
{
    public IReadOnlyList<MimlParagraph> Paragraphs { get; }
    readonly List<Dictionary<string, int>> _tf = new();
    readonly Dictionary<string, int> _df = new(StringComparer.Ordinal);
    readonly double _avg;
    const double K1 = 1.2, B = 0.75;

    public MimlNavigation(IEnumerable<MimlParagraph> paragraphs)
    {
        // only paragraphs that cite a provision can guide navigation
        Paragraphs = paragraphs.Where(p => p.Sections.Count + p.Rules.Count > 0).ToList();
        foreach (var p in Paragraphs)
        {
            var tf = new Dictionary<string, int>(StringComparer.Ordinal);
            foreach (var t in Terms(p.Headings)) tf[t] = tf.GetValueOrDefault(t) + 1;
            _tf.Add(tf);
            foreach (var t in tf.Keys) _df[t] = _df.GetValueOrDefault(t) + 1;
        }
        _avg = _tf.Count == 0 ? 1 : Math.Max(1, _tf.Average(x => x.Values.Sum()));
    }

    static IEnumerable<string> Terms(string s) =>
        Text.Tokenize(s).Select(t => t.Term).Where(t => !Text.Stopwords.Contains(t) && t.Length > 1 && !t.All(char.IsDigit)).Select(Text.Stem);

    /// Paragraphs whose headings share at least `minMatched` distinct words with the question, best first (BM25 over
    /// heading words). A withheld heading ("[MML locator ... wording withheld ...]") contributes no words.
    public List<MimlMatch> Match(string question, int take = 3, int minMatched = 2)
    {
        var q = Terms(question).Distinct().ToList();
        var outp = new List<MimlMatch>();
        for (int i = 0; i < Paragraphs.Count; i++)
        {
            double s = 0;
            var m = new List<string>();
            foreach (var t in q)
            {
                if (!_tf[i].TryGetValue(t, out var f)) continue;
                int df = _df[t];
                s += Math.Log(1 + (Paragraphs.Count - df + 0.5) / (df + 0.5)) * f * (K1 + 1) / (f + K1 * (1 - B + B * _tf[i].Values.Sum() / _avg));
                m.Add(t);
            }
            if (m.Count >= minMatched) outp.Add(new MimlMatch(Paragraphs[i], s, m));
        }
        return outp.OrderByDescending(x => x.Score).ThenBy(x => x.Paragraph.Locator, StringComparer.Ordinal).Take(take).ToList();
    }

    static readonly System.Text.RegularExpressions.Regex Withheld = new(@"\[MML locator[^\]]*\]|\[cont\.\]");

    /// The paragraph index (legal_knowledge/audit_work/WS-C-MML/mml1_para_index.csv): columns chapter, chapter_title,
    /// sub_heading, para, para_heading_short, aa_sections_cited, ar_rules_cited (provisions separated by ';').
    public static MimlNavigation FromParagraphIndexCsv(string csvText)
    {
        var rows = Csv(csvText);
        var head = rows[0];
        int C(string n) => Array.IndexOf(head, n) is var i && i >= 0 ? i : throw new InvalidDataException($"column {n} missing");
        int part = Array.IndexOf(head, "part"), ch = C("chapter"), ct = C("chapter_title"), sh = C("sub_heading"), pa = C("para"),
            ph = C("para_heading_short"), aa = C("aa_sections_cited"), ar = C("ar_rules_cited");
        static List<string> Split(string s) => s.Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).ToList();
        var paras = rows.Skip(1).Where(r => r.Length == head.Length).Select(r => new MimlParagraph(
            $"MML vol 1{(part >= 0 && r[part].Length > 0 ? " part " + r[part] : "")} ch {r[ch]} para {r[pa]}",
            Withheld.Replace(string.Join(" ", r[ct], r[sh], r[ph]), " "),
            Split(r[aa]), Split(r[ar])));
        return new MimlNavigation(paras);
    }

    /// The Manual's own text, from the private store's derived units (owner direction 2026-12-16: MIML is authorised for
    /// use within Mimamsa). Path = the "units" folder holding provision_units.private.json (Army Act / Army Rules notes,
    /// keyed "s.39" / "r.22") and part1_paras.private.json (vol 1 Part I paragraphs with the provisions they cite). The
    /// text is used only to match questions; it is never returned, logged or stored by this component.
    public static MimlNavigation FromPrivateUnits(string unitsDir, bool includeNotes = true, bool includePart1 = true)
    {
        var paras = new List<MimlParagraph>();
        static string S(System.Text.Json.JsonElement e, string n) =>
            e.TryGetProperty(n, out var v) && v.ValueKind == System.Text.Json.JsonValueKind.String ? v.GetString()! : "";
        static List<string> L(System.Text.Json.JsonElement e, string n) =>
            e.TryGetProperty(n, out var v) && v.ValueKind == System.Text.Json.JsonValueKind.Array
                ? v.EnumerateArray().Select(x => x.GetString() ?? "").Where(x => x.Length > 0).ToList() : new List<string>();
        if (includeNotes)
            using (var d = System.Text.Json.JsonDocument.Parse(File.ReadAllText(Path.Combine(unitsDir, "provision_units.private.json"))))
                foreach (var kv in d.RootElement.EnumerateObject())
                {
                    var key = kv.Name;
                    var text = string.Join(" ", S(kv.Value, "heading"), S(kv.Value, "manual_notes"), S(kv.Value, "manual_reproduced_text"));
                    bool aa = key.StartsWith("s.", StringComparison.Ordinal);
                    paras.Add(new MimlParagraph($"MML vol 2 ({(aa ? "Army Act" : "Army Rules")}) {key} notes", text,
                        aa ? new[] { key } : Array.Empty<string>(), aa ? Array.Empty<string>() : new[] { key }));
                }
        // part1_refs_v2.private.json (when present): merged Part I references (index + pattern, ranges expanded), keyed by unit_id
        var refs = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        var refsPath = Path.Combine(unitsDir, "part1_refs_v2.private.json");
        if (includePart1 && File.Exists(refsPath))
            using (var d = System.Text.Json.JsonDocument.Parse(File.ReadAllText(refsPath)))
                foreach (var kv in d.RootElement.EnumerateObject()) refs[kv.Name] = L(kv.Value, "provisions");
        if (includePart1)
            using (var d = System.Text.Json.JsonDocument.Parse(File.ReadAllText(Path.Combine(unitsDir, "part1_paras.private.json"))))
                foreach (var e in d.RootElement.EnumerateArray())
                    // the Evidence chapter's section numbers are the 1872 Evidence Act's, not the Army Act's: never guide from it
                    if (!S(e, "chapter_title").Contains("evidence", StringComparison.OrdinalIgnoreCase))
                    paras.Add(new MimlParagraph($"MML vol 1 part I ch {S(e, "chapter")} para {S(e, "para")}",
                        string.Join(" ", S(e, "chapter_title"), S(e, "sub_heading"), S(e, "heading"), S(e, "text")),
                        refs.TryGetValue(S(e, "unit_id"), out var rv) ? rv.Where(x => x.StartsWith("s.", StringComparison.Ordinal)).ToList() : L(e, "aa"),
                        refs.TryGetValue(S(e, "unit_id"), out var rr) ? rr.Where(x => x.StartsWith("r.", StringComparison.Ordinal)).ToList() : L(e, "ar")));
        return new MimlNavigation(paras);
    }

    /// The Manual's notes by provision ("s.39", "r.22") from the same private folder, for matching by meaning only.
    public static IReadOnlyDictionary<string, string> NotesByProvision(string unitsDir)
    {
        using var d = System.Text.Json.JsonDocument.Parse(File.ReadAllText(Path.Combine(unitsDir, "provision_units.private.json")));
        return d.RootElement.EnumerateObject()
            .Select(kv => (kv.Name, Notes: kv.Value.TryGetProperty("manual_notes", out var v) && v.ValueKind == System.Text.Json.JsonValueKind.String ? v.GetString()! : ""))
            .Where(x => x.Notes.Length > 0).ToDictionary(x => x.Name, x => x.Notes, StringComparer.Ordinal);
    }

    // RFC 4180 reader (quoted fields, doubled quotes, newlines inside quotes)
    static List<string[]> Csv(string s)
    {
        var rows = new List<string[]>();
        var row = new List<string>();
        var f = new System.Text.StringBuilder();
        bool q = false;
        for (int i = 0; i < s.Length; i++)
        {
            char c = s[i];
            if (q)
            {
                if (c == '"') { if (i + 1 < s.Length && s[i + 1] == '"') { f.Append('"'); i++; } else q = false; }
                else f.Append(c);
            }
            else if (c == '"') q = true;
            else if (c == ',') { row.Add(f.ToString()); f.Clear(); }
            else if (c == '\n' || c == '\r')
            {
                if (c == '\r' && i + 1 < s.Length && s[i + 1] == '\n') i++;
                row.Add(f.ToString()); f.Clear(); rows.Add(row.ToArray()); row.Clear();
            }
            else f.Append(c);
        }
        if (f.Length > 0 || row.Count > 0) { row.Add(f.ToString()); rows.Add(row.ToArray()); }
        return rows;
    }
}
