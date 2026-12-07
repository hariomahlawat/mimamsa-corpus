// V3 S7 (roadmap Track 1): fixed, versioned colloquial-to-statutory search glossary. Deterministic query expansion
// for the provision list: an entry fires when every word of its key occurs in the query (application tokenizer, stop
// words dropped, light stemming); its terms are ADDED to the query, nothing is removed. Each entry carries its own
// provenance (Data/military_glossary.v1.json, ported unchanged from the research file by
// legal_knowledge/audit_work/V3-S1/port_glossary.py). A search aid: it states no law and is not legally reviewed.
using System.Text.Json;
using System.Text.Json.Nodes;

namespace Mimamsa.Core.Search;

public sealed record GlossaryEntry(string Id, string Key, IReadOnlyList<string> Terms, string Source, string ReviewState);

/// Entries that fired for one query, with the terms they added (what the result page shows).
public sealed record GlossaryUse(string GlossaryId, string Version, IReadOnlyList<GlossaryEntry> Matches)
{
    public IReadOnlyList<string> Terms => Matches.SelectMany(m => m.Terms).ToList();
}

public sealed class LegalGlossary
{
    public string GlossaryId { get; }
    public string Version { get; }
    public string SourceSha256 { get; }
    public IReadOnlyList<GlossaryEntry> Entries { get; }
    readonly List<HashSet<string>> _keys;

    LegalGlossary(string id, string version, string sha, List<GlossaryEntry> entries)
    {
        GlossaryId = id; Version = version; SourceSha256 = sha; Entries = entries;
        _keys = entries.Select(e => Terms(e.Key).ToHashSet(StringComparer.Ordinal)).ToList();
    }

    static IEnumerable<string> Terms(string s) =>
        Text.Tokenize(s).Select(t => t.Term).Where(t => !Text.Stopwords.Contains(t) && t.Length > 1).Select(Text.Stem);

    public static LegalGlossary Parse(string json)
    {
        var o = JsonNode.Parse(json)!.AsObject();
        var entries = o["entries"]!.AsArray().Select(e => new GlossaryEntry(
            e!["id"]!.GetValue<string>(), e["key"]!.GetValue<string>(),
            e["terms"]!.AsArray().Select(t => t!.GetValue<string>()).ToList(),
            e["provenance"]?["source"]?.GetValue<string>() ?? "not recorded",
            e["provenance"]?["review_state"]?.GetValue<string>() ?? "not recorded")).ToList();
        if (entries.Count == 0) throw new InvalidDataException("glossary has no entries");
        if (entries.Select(e => e.Id).Distinct().Count() != entries.Count) throw new InvalidDataException("glossary entry ids are not unique");
        return new LegalGlossary(o["glossary_id"]!.GetValue<string>(), o["version"]!.GetValue<string>(),
            o["source"]?["blob_sha256"]?.GetValue<string>() ?? "", entries);
    }

    /// The glossary built into this build (version 1).
    public static LegalGlossary LoadBuiltIn()
    {
        using var s = typeof(LegalGlossary).Assembly.GetManifestResourceStream("Mimamsa.Core.Search.Data.military_glossary.v1.json")
                      ?? throw new InvalidOperationException("built-in glossary resource missing");
        using var r = new StreamReader(s);
        return Parse(r.ReadToEnd());
    }

    /// Entries whose key words all occur in the query, in table order. Empty when none fires.
    public GlossaryUse Match(string query)
    {
        var qt = Terms(query).ToHashSet(StringComparer.Ordinal);
        var hits = new List<GlossaryEntry>();
        for (int i = 0; i < Entries.Count; i++)
            if (_keys[i].Count > 0 && _keys[i].IsSubsetOf(qt)) hits.Add(Entries[i]);
        return new GlossaryUse(GlossaryId, Version, hits);
    }
}
