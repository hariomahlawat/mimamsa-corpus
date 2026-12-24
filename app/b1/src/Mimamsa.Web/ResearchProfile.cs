// A research profile is one tracked file that fixes every setting of an evaluated retrieval candidate and pins the data
// tables it needs, so the candidate is started by name instead of by a list of settings.
//   Mimamsa:Research:Agent:Profile         path of the profile (config/research/<id>.json)
//   Mimamsa:Research:Agent:ProfileSha256   its pinned SHA-256 (required with the file; a mismatch refuses start-up)
//   Mimamsa:Research:Agent:ProfileData     folder holding the data tables the profile names
// Development instances only, like the settings it carries: AgentExperiment refuses them with activation enabled.
using System.Security.Cryptography;
using System.Text.Json;

namespace Mimamsa.Web;

public static class ResearchProfile
{
    public const string FileKey = "Mimamsa:Research:Agent:Profile", ShaKey = "Mimamsa:Research:Agent:ProfileSha256", DataKey = "Mimamsa:Research:Agent:ProfileData";
    const string Format = "mimamsa-research-profile/1";

    /// The configuration with the profile's settings laid over it; unchanged when no profile is configured. A single
    /// experimental setting given beside a profile is refused: the evaluated candidate is the whole profile or nothing.
    public static Func<string, string?> Over(Func<string, string?> conf)
    {
        var file = conf(FileKey)?.Trim(); var sha = conf(ShaKey)?.Trim(); var data = conf(DataKey)?.Trim();
        if (string.IsNullOrEmpty(file) && string.IsNullOrEmpty(sha) && string.IsNullOrEmpty(data)) return conf;
        if (string.IsNullOrEmpty(file) || string.IsNullOrEmpty(sha)) throw Bad("PIN", $"{FileKey} and {ShaKey} are set together");
        if (!File.Exists(file)) throw Bad("MISSING", "the profile file does not exist");
        var bytes = File.ReadAllBytes(file);
        if (!Same(bytes, sha)) throw Bad("SHA_MISMATCH", "the profile file is not the pinned one");
        var over = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        using var doc = JsonDocument.Parse(bytes); var r = doc.RootElement;
        if (r.GetProperty("format").GetString() != Format) throw Bad("FORMAT", $"expected {Format}");
        // what the candidate was evaluated with and these settings do not carry: without it the same profile would search differently
        if (r.TryGetProperty("requires", out var req))
            foreach (var q in req.EnumerateObject())
                if (!string.Equals(conf(q.Name)?.Trim(), q.Value.GetString(), StringComparison.OrdinalIgnoreCase)) throw Bad("REQUIRES", $"{q.Name} must be {q.Value.GetString()}");
        if (r.TryGetProperty("requires_set", out var set))
            foreach (var q in set.EnumerateArray())
                if (string.IsNullOrWhiteSpace(conf(q.GetString()!))) throw Bad("REQUIRES", $"{q.GetString()} must be set");
        foreach (var s in r.GetProperty("settings").EnumerateObject()) Add(s.Name, s.Value.GetInt32().ToString(System.Globalization.CultureInfo.InvariantCulture));
        foreach (var t in r.GetProperty("tables").EnumerateObject())
        {
            var name = t.Value.GetProperty("file").GetString()!;
            if (name != Path.GetFileName(name)) throw Bad("TABLE", $"{t.Name}: a file name, not a path");
            if (string.IsNullOrEmpty(data) || !File.Exists(Path.Combine(data, name))) throw Bad("TABLE_MISSING", $"{name} is not in {DataKey}");
            var path = Path.GetFullPath(Path.Combine(data, name));
            if (!Same(File.ReadAllBytes(path), t.Value.GetProperty("sha256").GetString()!)) throw Bad("TABLE_SHA_MISMATCH", $"{name} is not the pinned table");
            Add(t.Name, path);
        }
        return k => over.TryGetValue(k, out var v) ? conf(k) is { Length: > 0 } ? throw Bad("OVERRIDE", $"{k} is fixed by the profile") : v
            : k.StartsWith(AgentExperiment.Prefix, StringComparison.OrdinalIgnoreCase) && k != CandidateLog.Key && conf(k) is { Length: > 0 } ? throw Bad("OVERRIDE", $"{k} is set beside a profile")
            : conf(k);

        void Add(string name, string v) { if (!over.TryAdd(AgentExperiment.Prefix + name, v)) throw Bad("DUPLICATE", name); }
    }

    static bool Same(byte[] bytes, string sha) => string.Equals(Convert.ToHexString(SHA256.HashData(bytes)), sha, StringComparison.OrdinalIgnoreCase);
    static InvalidOperationException Bad(string code, string why) => new($"RESEARCH_PROFILE_{code}: {why}");
}
