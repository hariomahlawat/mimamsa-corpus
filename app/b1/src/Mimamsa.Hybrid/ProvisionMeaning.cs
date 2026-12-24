// R1.1: finds the provision an everyday question is about by meaning, and the service the question concerns from its context.
// Chosen by a controlled experiment (docs/evaluation/R11_SEMANTIC_PROVISION_RETRIEVAL.md): each clause of a provision is
// embedded with the provision's heading; the Manual's notes to an Army Act section or Army Rule, where the installation holds
// them, are embedded under the same heading. A provision scores its best text. The Manual text is used to match only: it is
// never returned or logged, and the vector file stays in the installation's private data folder. Runs a model already held
// locally; nothing is downloaded. Similarity describes wording, never legal relevance or authority.
using System.Text.RegularExpressions;
using Mimamsa.Core.Search;

namespace Mimamsa.Hybrid;

public sealed partial class ProvisionMeaning : IProvisionMeaning, IDisposable
{
    public const int MaxTokens = 256, ClauseChars = 350, MaxChars = 900, MaxClauses = 14, NoteChars = 5400;
    readonly E5Embedder _emb;
    readonly float[] _vec;
    readonly int[] _owner;
    readonly int _units;
    readonly float[][][] _service;
    readonly bool _servicesKnown;
    readonly bool _ownsEmbedder;
    (string Text, float[] Vector) _last = ("", []);
    readonly Lock _gate = new();
    public string Description { get; }
    public int Embedded { get; }
    public int Texts => _owner.Length;

    ProvisionMeaning(E5Embedder emb, float[] vec, int[] owner, int units, float[][][] service, string label, int embedded, bool ownsEmbedder)
    { _emb = emb; _ownsEmbedder = ownsEmbedder; _vec = vec; _owner = owner; _units = units; _service = service; Description = label; Embedded = embedded; _servicesKnown = emb.ModelSha256 == CentredFor; }

    [GeneratedRegex(@"(?=(?<![\w(])\((?:\d{1,2}[A-Z]?|[a-z]{1,2}|[ivx]{1,5})\)\s)")]
    private static partial Regex ClauseStart();

    /// The clauses of a provision, short ones joined, each led by the heading ("Desertion and aiding desertion. (2) Any person ...").
    public static List<string> Clauses(string heading, string unitText)
    {
        var h = heading.Trim();
        var body = h.Length > 0 && unitText.StartsWith(h, StringComparison.Ordinal) ? unitText[h.Length..].TrimStart('.', ' ') : unitText;
        var parts = new List<string>(); var cur = "";
        foreach (var p in ClauseStart().Split(body))
        {
            if (cur.Length > 0 && cur.Length + p.Length > ClauseChars) { parts.Add(cur); cur = ""; }
            cur += p;
        }
        parts.Add(cur);
        var outp = parts.Where(p => p.Trim().Length > 0).Select(p => Cut(h + ". " + p.Trim())).Take(MaxClauses).ToList();
        return outp.Count > 0 ? outp : [h];
    }
    static string Cut(string s) => s.Length > MaxChars ? s[..MaxChars] : s;

    /// The texts embedded for a provision index, in order, with the unit each belongs to.
    public static (List<string> Texts, List<int> Owner) TextsFor(ProvisionIndex pi, E5Embedder emb, IReadOnlyDictionary<string, string>? notes)
    {
        var texts = new List<string>(); var owner = new List<int>();
        for (int u = 0; u < pi.Count; u++)
        {
            var unit = pi.Units[u];
            if (unit.Omitted) continue;
            foreach (var c in Clauses(unit.Heading, pi.UnitText(u))) { texts.Add(emb.PassagePrefix + c); owner.Add(u); }
            if (notes is null || SearchService.ManualKey(unit) is not { } key || !notes.TryGetValue(key, out var n) || n.Length <= 40) continue;
            for (int i = 0; i < Math.Min(n.Length, NoteChars); i += MaxChars)
            { texts.Add(emb.PassagePrefix + unit.Heading + ". " + n.Substring(i, Math.Min(MaxChars, n.Length - i))); owner.Add(u); }
        }
        return (texts, owner);
    }

    /// `notes`: the Manual's notes by provision ("s.39" = Army Act, "r.22" = Army Rules); null when none are held.
    /// `cacheDir`: embeds what the cache lacks (development; start-up waits for it). Use Load on a site.
    public static ProvisionMeaning Build(ProvisionIndex pi, E5Embedder emb, IReadOnlyDictionary<string, string>? notes, string? cacheDir, string modelLabel, int batch = 16, Action<string>? log = null)
    {
        string? path = cacheDir is null ? null : Path.Combine(cacheDir, $"meaning-{emb.ModelSha256[..12]}.mvs");
        if (path is not null) Directory.CreateDirectory(cacheDir!);
        return Embed(pi, emb, notes, path, keepOthers: false, modelLabel, batch, log, ownsEmbedder: true);
    }

    /// Writes (or extends) a vector file for this index on a build machine, keeping vectors already in it, so one file can serve
    /// the current generation and the next. Returns the file's SHA-256, which a site pins (Meaning:VectorsSha256).
    public static string WriteVectors(ProvisionIndex pi, E5Embedder emb, IReadOnlyDictionary<string, string>? notes, string path, int batch = 16, Action<string>? log = null)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        Embed(pi, emb, notes, path, keepOthers: true, "build", batch, log, ownsEmbedder: false);
        using var f = File.OpenRead(path);
        return Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(f));
    }

    /// For a site: never embeds provision text. The vector file must match its pinned SHA-256 and hold every text of this index;
    /// otherwise null and why (the assistant then searches by words only). The embedder is shared and is not disposed here.
    public static (ProvisionMeaning? Meaning, string? Why) Load(ProvisionIndex pi, E5Embedder emb, IReadOnlyDictionary<string, string>? notes, string path, string pinnedSha256, string modelLabel)
    {
        if (!File.Exists(path)) return (null, "vector file missing");
        var bytes = File.ReadAllBytes(path);
        if (!string.Equals(Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(bytes)), pinnedSha256, StringComparison.OrdinalIgnoreCase))
            return (null, "vector file does not match its pinned SHA-256");
        var store = VectorStore.FromBytes(bytes, emb.Dim);
        if (store.LoadIssue is { } issue) return (null, "vector file " + issue);
        var (texts, owner) = TextsFor(pi, emb, notes);
        var keys = texts.Select(t => VectorStore.Key(emb.ModelSha256, MaxTokens, t)).ToArray();
        int lacking = keys.Count(k => !store.TryGet(k, out _));
        if (lacking > 0) return (null, $"vector file lacks {lacking} of {texts.Count} texts of this generation");
        return (Assemble(emb, store, keys, owner, pi.Count, modelLabel, 0, ownsEmbedder: false), null);
    }

    static ProvisionMeaning Embed(ProvisionIndex pi, E5Embedder emb, IReadOnlyDictionary<string, string>? notes, string? path, bool keepOthers, string modelLabel, int batch, Action<string>? log, bool ownsEmbedder)
    {
        var (texts, owner) = TextsFor(pi, emb, notes);
        var store = path is null ? new VectorStore(emb.Dim) : VectorStore.Load(path, emb.Dim);
        var keys = texts.Select(t => VectorStore.Key(emb.ModelSha256, MaxTokens, t)).ToArray();
        var missing = Enumerable.Range(0, texts.Count).Where(i => !store.TryGet(keys[i], out _)).DistinctBy(i => keys[i]).OrderBy(i => texts[i].Length).ToList();
        log?.Invoke($"provision meaning: {texts.Count} texts, {missing.Count} to embed");
        IEnumerable<UInt128> Kept() => keepOthers ? store.Keys().Concat(keys).Distinct().ToList() : keys.Where(k => store.TryGet(k, out _)).Distinct();
        for (int s = 0, since = 0; s < missing.Count; s += batch)
        {
            var idx = missing.Skip(s).Take(batch).ToList();
            var e = emb.Embed(idx.Select(i => texts[i]).ToList(), MaxTokens);
            for (int j = 0; j < idx.Count; j++) store.Put(keys[idx[j]], e[j]);
            if (path is not null && (since += idx.Count) >= 1000) { store.Save(path, Kept()); since = 0; log?.Invoke($"provision meaning: {s + idx.Count}/{missing.Count} embedded"); }
        }
        if (path is not null && (missing.Count > 0 || !File.Exists(path))) store.Save(path, keepOthers ? Kept() : keys.Distinct());
        return Assemble(emb, store, keys, owner, pi.Count, modelLabel, missing.Count, ownsEmbedder);
    }

    static ProvisionMeaning Assemble(E5Embedder emb, VectorStore store, UInt128[] keys, List<int> owner, int units, string modelLabel, int embedded, bool ownsEmbedder)
    {
        var vec = new float[(long)keys.Length * emb.Dim];
        for (int i = 0; i < keys.Length; i++) { store.TryGet(keys[i], out var v); Array.Copy(v, 0, vec, (long)i * emb.Dim, emb.Dim); }
        var service = ServiceScenes.Select(g => emb.Embed(g.Select(t => emb.QueryPrefix + t).ToList(), MaxTokens)).ToArray();
        return new ProvisionMeaning(emb, vec, owner.ToArray(), units, service, $"{modelLabel} ({emb.Device})", embedded, ownsEmbedder);
    }

    float[] Query(string text)
    {
        lock (_gate) if (_last.Text == text) return _last.Vector;
        var v = _emb.Embed(new[] { _emb.QueryPrefix + text }, MaxTokens)[0];
        lock (_gate) _last = (text, v);
        return v;
    }

    public IReadOnlyList<(int Unit, double Score)> TopK(string question, int k, Func<int, bool>? include = null)
    {
        if (string.IsNullOrWhiteSpace(question) || k <= 0) return [];
        var q = Query(question);
        var best = new float[_units]; Array.Fill(best, float.NegativeInfinity);
        for (int i = 0; i < _owner.Length; i++)
        {
            float s = System.Numerics.Tensors.TensorPrimitives.Dot(q, _vec.AsSpan(i * q.Length, q.Length));
            if (s > best[_owner[i]]) best[_owner[i]] = s;
        }
        return Enumerable.Range(0, _units).Where(u => !float.IsNegativeInfinity(best[u]) && (include is null || include(u)))
            .OrderByDescending(u => best[u]).ThenBy(u => u).Take(k).Select(u => (u, (double)best[u])).ToList();
    }

    // ---------------------------------------------------------------- service from context
    /// Everyday scenes of each service. A question nearer to the scenes of one service than to all others, by a margin, concerns
    /// that service: "our frigate" or "the glider pilot" names neither the Navy nor the Air Force.
    static readonly (string? Service, string[] Scenes)[] Scenes =
    [
        ("navy", ["a sailor serving in a ship of the Navy", "a naval officer commanding a warship at sea", "life on board a naval vessel: crew, deck, captain of the ship", "a naval dockyard, shore establishment or submarine"]),
        ("airforce", ["an airman serving in a squadron of the Air Force", "an Air Force officer, pilot of a military aircraft", "life at an air force station: hangar, airfield, flying", "an air force wing, flight crew or aircraft technician"]),
        ("army", ["a soldier serving in a battalion of the Army", "an Army officer commanding an infantry company", "life in an army unit: barracks, regiment, commanding officer", "an army brigade, jawan or junior commissioned officer"]),
        (null, ["a person serving in the armed forces", "a man under my command", "a service member charged with an offence", "a military trial or punishment"]),
    ];
    static IEnumerable<string[]> ServiceScenes => Scenes.Select(s => s.Scenes);
    /// Mean nearness of ordinary service-neutral questions to each group, measured for one model; with another model no service is inferred.
    const string CentredFor = "a206e10e995aa2a833924bcd725ba5dd6c3425cd34bac3cf2b5677cd2a1c51d6";
    static readonly double[] Centre = [0.3924, 0.4015, 0.4308, 0.5168];
    public const double ServiceMargin = 0.04;

    /// "navy" or "airforce" (as the index names services) when the question's context shows it; null otherwise (including the Army, which is the default).
    public string? ServiceOf(string question)
    {
        if (!_servicesKnown || string.IsNullOrWhiteSpace(question)) return null;
        var q = Query(WithAbbreviationsSpelt(question));
        var near = _service.Select((g, i) => g.Select(v => (double)System.Numerics.Tensors.TensorPrimitives.Dot<float>(q, v)).OrderDescending().Take(2).Average() - Centre[i]).ToArray();
        int top = Array.IndexOf(near, near.Max());
        return Scenes[top].Service is "navy" or "airforce" && near[top] - near.Where((_, i) => i != top).Max() >= ServiceMargin ? Scenes[top].Service : null;
    }

    /// General service abbreviations, fixed before the abbreviated development questions were seen (experiment of 17 December 2026).
    /// Used ONLY to decide the service from context: terse text such as "Hav", "Capt" or "Bde Cdr" otherwise read as another service
    /// (11 of 90 abbreviated Army questions called Navy or Air Force; 4 with this; the original wording unchanged). Not used for ranking.
    static readonly Dictionary<string, string> Abbreviations = new(StringComparer.Ordinal)
    {
        ["AWL"] = "absent without leave",
        ["C of I"] = "court of inquiry",
        ["CoI"] = "court of inquiry",
        ["COI"] = "court of inquiry",
        ["S of E"] = "summary of evidence",
        ["SoE"] = "summary of evidence",
        ["HOC"] = "hearing of the charge",
        ["HoC"] = "hearing of the charge",
        ["AofE"] = "abstract of evidence",
        ["A of E"] = "abstract of evidence",
        ["SCM"] = "summary court martial",
        ["GCM"] = "general court martial",
        ["DCM"] = "district court martial",
        ["SGCM"] = "summary general court martial",
        ["FGCM"] = "field general court martial",
        ["CO"] = "commanding officer",
        ["OC"] = "officer commanding",
        ["JCO"] = "junior commissioned officer",
        ["NCO"] = "non-commissioned officer",
        ["OR"] = "other ranks",
        ["ORs"] = "other ranks",
        ["FP"] = "field punishment",
        ["AA"] = "Army Act",
        ["AR"] = "Army Rules",
        ["DSR"] = "Defence Service Regulations Regulations for the Army",
        ["RA"] = "Regulations for the Army",
        ["Bn"] = "battalion",
        ["Coy"] = "company",
        ["Bde"] = "brigade",
        ["Div"] = "division",
        ["Regt"] = "regiment",
        ["Unit"] = "unit",
        ["JAG"] = "Judge Advocate General",
        ["DJAG"] = "Deputy Judge Advocate General",
        ["JA"] = "judge advocate",
        ["PO"] = "presiding officer",
        ["COAS"] = "Chief of the Army Staff",
        ["GOC"] = "general officer commanding",
        ["GOC-in-C"] = "general officer commanding-in-chief",
        ["Comd"] = "commander",
        ["Offr"] = "officer",
        ["Sep"] = "sepoy",
        ["Hav"] = "havildar",
        ["Nk"] = "naik",
        ["L/Nk"] = "lance naik",
        ["Sub"] = "subedar",
        ["Nb Sub"] = "naib subedar",
        ["MO"] = "medical officer",
        ["RMB"] = "release medical board",
        ["IMB"] = "invaliding medical board",
        ["AFT"] = "Armed Forces Tribunal",
        ["OA"] = "original application",
        ["DP"] = "disability pension",
        ["PCDA"] = "Principal Controller of Defence Accounts",
        ["PPO"] = "pension payment order",
        ["ESM"] = "ex-serviceman",
        ["TA"] = "Territorial Army",
        ["MP"] = "military police",
        ["QM"] = "quartermaster",
        ["Adjt"] = "adjutant",
        ["2IC"] = "second-in-command",
        ["IO"] = "investigating officer",
        ["BNS"] = "Bharatiya Nyaya Sanhita",
        ["BNSS"] = "Bharatiya Nagarik Suraksha Sanhita",
        ["BSA"] = "Bharatiya Sakshya Adhiniyam",
        ["IPC"] = "Indian Penal Code",
        ["CrPC"] = "Code of Criminal Procedure"
    };
    static readonly (string Key, Regex Pattern)[] AbbreviationPatterns = Abbreviations.Keys.OrderByDescending(k => k.Length)
        .Select(k => (k, new Regex(@"(?<![A-Za-z0-9])" + Regex.Escape(k) + @"(?![A-Za-z0-9])", RegexOptions.CultureInvariant))).ToArray();

    /// The question with the expansions of the abbreviations it uses appended once each, longest abbreviation first (exactly as in
    /// the experiment): "... (court of inquiry; absent without leave)".
    /// PREREG_VOC (dev only): the expansions of the abbreviations a text uses, longest abbreviation first, once each.
    public static IReadOnlyList<string> AbbreviationsSpelt(string text)
    {
        var found = new List<string>();
        foreach (var (k, re) in AbbreviationPatterns)
            if (re.IsMatch(text) && !found.Contains(Abbreviations[k])) found.Add(Abbreviations[k]);
        return found;
    }
    public static string WithAbbreviationsSpelt(string question)
    {
        var found = new List<string>();
        foreach (var (k, re) in AbbreviationPatterns)
            if (re.IsMatch(question) && !found.Contains(Abbreviations[k])) found.Add(Abbreviations[k]);
        return found.Count == 0 ? question : question + " (" + string.Join("; ", found) + ")";
    }

    public void Dispose() { if (_ownsEmbedder) _emb.Dispose(); }
}
