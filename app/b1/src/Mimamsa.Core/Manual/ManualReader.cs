// R1.1: the Manual of Military Law as a searchable, browsable reference for every signed-in user (owner decision,
// 16 December 2026). OFF by default. The text is read once at start-up from a private folder outside the site, the app
// and any Git tree, and kept in memory; it is never written, indexed on disk or logged, and errors carry codes only.
//
//   * A manifest (hashes and the recorded access decision, no text) pins the store. A missing decision, an unknown access
//     value or any hash mismatch refuses start-up.
//   * Access is decided for each request by the same table as the private store's own gate (MimlTextGate.Decide).
//   * The Manual explains the law; it is not a source of law. Nothing here feeds evidence, quotations or the answer agent.
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using Mimamsa.Core.Research;
using Mimamsa.Core.Search;

namespace Mimamsa.Core.Manual;

public sealed class ManualRefused(string code) : Exception("Manual reader refused to start: " + code)
{
    public string Code { get; } = code;
}

/// One readable unit: a Part I paragraph, or the Manual's page on one section or rule (printed text and notes).
/// Refs are provision keys ("s.39" Army Act, "r.22" Army Rules). StatuteStatus: the held Act's recorded status, if any.
public sealed record ManualUnit(string Id, string Kind, string Group, string GroupTitle, string Number, string Heading,
                                string Text, string Notes, IReadOnlyList<string> Refs, string? StatuteStatus)
{
    public const string Paragraph = "paragraph", Provision = "provision";
}

public sealed record ManualHit(ManualUnit Unit, double Score, string Snippet);

public sealed partial class ManualReader
{
    public const string EnabledKey = "Mimamsa:Manual:Reader:Enabled", StoreKey = "Mimamsa:Manual:Reader:StorePath", ManifestKey = "Mimamsa:Manual:Reader:ManifestPath";
    public const string Schema = "manual-reader-1";
    const string ParasFile = "part1_paras.private.json", RefsFile = "part1_refs_v2.private.json", ProvisionsFile = "provision_units.private.json";

    public IReadOnlyList<ManualUnit> Units { get; }
    public string Publication { get; }
    readonly Dictionary<string, ManualUnit> _byId;
    readonly List<Dictionary<string, int>> _tf; readonly List<int> _len; readonly Dictionary<string, int> _df = new(StringComparer.Ordinal); readonly double _avg;
    readonly Dictionary<string, List<ManualUnit>> _regs = new(StringComparer.Ordinal);

    public static bool SwitchOn(Func<string, string?> get) => string.Equals(get(EnabledKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);

    ManualReader(List<ManualUnit> units, string publication)
    {
        Units = units; Publication = publication;
        _byId = new(StringComparer.Ordinal);
        foreach (var u in units) if (!_byId.TryAdd(u.Id, u)) throw new ManualRefused("DUPLICATE_UNIT");
        _tf = units.Select(u =>
        {
            var d = new Dictionary<string, int>(StringComparer.Ordinal);
            foreach (var t in Terms(u.Heading)) d[t] = d.GetValueOrDefault(t) + 3;      // a heading word counts three times
            foreach (var t in Terms(u.Text).Concat(Terms(u.Notes))) d[t] = d.GetValueOrDefault(t) + 1;
            return d;
        }).ToList();
        foreach (var u in Units)
            foreach (var n in RegulationsParas(u.Text + "\n" + u.Notes).SelectMany(ServiceRegulations.NumbersIn).Distinct())
                (_regs.TryGetValue(n, out var l) ? l : _regs[n] = []).Add(u);
        _len = _tf.Select(d => d.Values.Sum()).ToList();
        _avg = Math.Max(1, _len.DefaultIfEmpty(1).Average());
        foreach (var t in _tf.SelectMany(d => d.Keys)) _df[t] = _df.GetValueOrDefault(t) + 1;
    }

    public ManualUnit? Find(string id) => _byId.GetValueOrDefault(id);

    /// Whether this app role may read the text now. Unknown roles and unknown access values are refused.
    public bool MayRead(string principalRole) =>
        MimlTextGate.RoleOf(principalRole) is { } role && MimlTextGate.Decide(role, MimlPurpose.DISPLAY, Publication).Allowed;

    public static ManualReader Load(string? store, string? manifestPath)
    {
        if (string.IsNullOrWhiteSpace(store) || string.IsNullOrWhiteSpace(manifestPath)) throw new ManualRefused("CONFIG_INCOMPLETE");
        try
        {
            using var m = JsonDocument.Parse(File.ReadAllBytes(manifestPath));
            var r = m.RootElement;
            if (Str(r, "schema") != Schema) throw new ManualRefused("MANIFEST_SCHEMA");
            var pub = Str(r, "publication");
            if (pub is not ("TEXT_ALL_USERS" or "TEXT_ADMIN")) throw new ManualRefused("PUBLICATION");
            if (string.IsNullOrWhiteSpace(Str(r, "decision_ref"))) throw new ManualRefused("NO_ACCESS_DECISION");
            byte[] File_(string name)
            {
                var want = r.GetProperty("files").TryGetProperty(name, out var h) ? h.GetString() : null;
                if (want is not { Length: 64 }) throw new ManualRefused("FILE_NOT_PINNED");
                var b = File.ReadAllBytes(Path.Combine(store, name));      // hashed and parsed from the same bytes
                if (!string.Equals(Convert.ToHexString(SHA256.HashData(b)), want, StringComparison.OrdinalIgnoreCase)) throw new ManualRefused("HASH_MISMATCH");
                return b;
            }
            return Parse(File_(ParasFile), File_(RefsFile), File_(ProvisionsFile), pub!);
        }
        catch (ManualRefused) { throw; }
        catch (JsonException) { throw new ManualRefused("JSON"); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException) { throw new ManualRefused("UNREADABLE"); }
        catch (Exception e) when (e is KeyNotFoundException or InvalidOperationException) { throw new ManualRefused("SHAPE"); }
    }

    public static ManualReader Parse(byte[] paras, byte[] refs, byte[] provisions, string publication)
    {
        var units = new List<ManualUnit>();
        using var pj = JsonDocument.Parse(paras); using var rj = JsonDocument.Parse(refs); using var uj = JsonDocument.Parse(provisions);
        foreach (var p in pj.RootElement.EnumerateArray())
        {
            var id = Str(p, "unit_id") ?? throw new ManualRefused("SHAPE");
            var cited = rj.RootElement.TryGetProperty(id, out var rr) ? rr.GetProperty("provisions").EnumerateArray().Select(x => x.GetString()!).Distinct().ToList() : [];
            units.Add(new(id, ManualUnit.Paragraph, "Chapter " + Str(p, "chapter"), Str(p, "chapter_title") ?? "", Str(p, "para") ?? "", Str(p, "heading") ?? "",
                          Str(p, "text") ?? "", "", cited, null));
        }
        foreach (var e in uj.RootElement.EnumerateObject())
        {
            var u = e.Value; var instrument = Str(u, "instrument") ?? "";
            units.Add(new(e.Name, ManualUnit.Provision, instrument, "", e.Name[(e.Name.IndexOf('.') + 1)..], Str(u, "heading") ?? "",
                          Str(u, "manual_reproduced_text") ?? "", Str(u, "manual_notes") ?? "", [e.Name], Str(u, "statute_status")));
        }
        if (units.Count == 0) throw new ManualRefused("EMPTY");
        return new(units, publication);
    }

    static string? Str(JsonElement e, string k) => e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    static IEnumerable<string> Terms(string s) => Mimamsa.Core.Search.Text.Tokenize(s).Select(t => t.Term).Where(t => t.Length > 1 && !Mimamsa.Core.Search.Text.Stopwords.Contains(t)).Select(Mimamsa.Core.Search.Text.Stem);

    [GeneratedRegex(@"\b(?<k>sections?|sec\.?|s\.|rules?|r\.)\s*(?<n>\d{1,3}[A-Z]{0,2})\b", RegexOptions.IgnoreCase)] private static partial Regex Cited();

    /// Ranked units for a query. A cited section or rule number ("section 39", "rule 22") puts that provision's page first,
    /// then the paragraphs that refer to it. Other results share at least half of the query's words.
    public List<ManualHit> Search(string query, int take = 30)
    {
        var q = Terms(Cited().Replace(query, " ")).Distinct().ToList();     // "section 39" is looked up as a provision, not as words
        var keys = Cited().Matches(query).Select(m => (char.ToLowerInvariant(m.Groups["k"].Value[0]) == 's' ? "s." : "r.") + m.Groups["n"].Value.ToUpperInvariant())
                          .ToHashSet(StringComparer.OrdinalIgnoreCase);
        if (q.Count == 0 && keys.Count == 0) return [];
        int need = Math.Max(1, (q.Count + 1) / 2);
        var hits = new List<ManualHit>();
        for (int i = 0; i < Units.Count; i++)
        {
            var u = Units[i]; double s = 0; int matched = 0;
            foreach (var t in q)
                if (_tf[i].TryGetValue(t, out var f))
                {
                    matched++;
                    s += Math.Log(1 + (Units.Count - _df[t] + 0.5) / (_df[t] + 0.5)) * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * _len[i] / _avg));
                }
            bool own = u.Kind == ManualUnit.Provision && keys.Contains(u.Id), refers = !own && u.Refs.Any(keys.Contains);
            if (own) s += 1000; else if (refers) s += 100; else if (q.Count == 0 || matched < need) continue;
            hits.Add(new(u, s, Snippet(u, q)));
        }
        return hits.OrderByDescending(h => h.Score).ThenBy(h => h.Unit.Id, StringComparer.Ordinal).Take(take).ToList();
    }

    /// Army Act sections and Army Rules a note names in its own short form ("AA s. 69", "AR 22 to 24"), in printed order.
    public static List<string> ProvisionsNamed(string notes) =>
        ProvisionIndex.ParseReferences(notes).Where(r => r.Word is "AA" or "AR").SelectMany(r => r.Numbers.Select(n => (r.Word == "AA" ? "s." : "r.") + n)).Distinct().ToList();

    [GeneratedRegex(@"\bRegs?\.?\s+(?:for\s+the\s+)?Army,?\s+paras?\.?\s*(?<l>\d{1,4}[A-Z]?(?:\s*\(\w{1,3}\))*(?:\s*(?:,|and|to|&|-)\s*\d{1,4}[A-Z]?(?:\s*\(\w{1,3}\))*)*)", RegexOptions.IgnoreCase)]
    private static partial Regex RegsParas();

    /// Paragraph numbers of the Regulations for the Army a text cites, as printed.
    public static List<string> RegulationsParas(string text) =>
        RegsParas().Matches(text).Select(m => Regex.Replace(m.Groups["l"].Value, @"\s+", " ").Trim()).Distinct().ToList();

    /// Manual entries whose text or notes cite a paragraph of the Regulations for the Army.
    public IReadOnlyList<ManualUnit> CitingRegulations(string para) => _regs.GetValueOrDefault(para.ToUpperInvariant()) ?? [];

    static string Snippet(ManualUnit u, List<string> q)
    {
        var body = Regex.Replace(u.Text + (u.Notes.Length > 0 ? " " + u.Notes : ""), @"\s+", " ").Trim();
        int at = 0;
        foreach (Match w in Regex.Matches(body, @"[\p{L}\d]+"))
            if (q.Contains(Mimamsa.Core.Search.Text.Stem(w.Value.ToLowerInvariant()))) { at = w.Index; break; }
        int start = Math.Max(0, at - 80);
        if (start > 0 && body.IndexOf(' ', start) is var sp and > 0 && sp < at) start = sp + 1;
        int end = Math.Min(body.Length, start + 240);
        if (end < body.Length && body.LastIndexOf(' ', end) is var ep && ep > start) end = ep;
        return (start > 0 ? "… " : "") + body[start..end] + (end < body.Length ? " …" : "");
    }
}
