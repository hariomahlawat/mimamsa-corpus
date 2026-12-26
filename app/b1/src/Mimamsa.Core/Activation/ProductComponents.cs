// Contract 2.2: what an evaluated product adds to a knowledge release, checked against the generation it travels with
// (docs/release/R11_SIGNED_PRODUCT_BINDING_PROPOSAL.md, section 3). GenerationStaging calls this; any issue from the register or
// the profile refuses the release, because without them a site would quote, or choose passages, differently and look normal.
//   QUOTATION_REGISTER      every entry applies to a copy, page and text this generation holds; entries the application refuses are
//                           counted by reason and must equal the declared count (a change of the library then shows itself);
//   RESEARCH_PROFILE        closed settings within their limits; tables equal their pins; every provision a table names exists here and
//                           every quoted passage is found in its document; what the profile needs is shipped;
//   PROVISION_MEANING_PACK  as the passage vectors, over the provision texts (the site's own Manual notes included, where held).
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Core.Activation;

/// How the provision-meaning vectors were made (accelerators/provision-meaning/params.json), as measured by the build.
public sealed record MeaningPackParams(string ModelSha256, string TokenizerSha256, int Dim, int MaxTokens, string Pooling, string PassagePrefix, string QueryPrefix)
{
    public const string Format = "mimamsa-provision-meaning-params/2.2";
    public static MeaningPackParams Parse(byte[] json)
    {
        var o = JsonNode.Parse(json)!.AsObject();
        if ((string?)o["format"] != Format || o["normalised"]?.GetValue<bool>() != true) throw new FormatException("provision-meaning params format");
        var p = new MeaningPackParams((string)o["model_sha256"]!, (string)o["tokenizer_sha256"]!, (int)o["dim"]!, (int)o["max_tokens"]!, (string)o["pooling"]!, (string)o["passage_prefix"]!, (string)o["query_prefix"]!);
        return p.Pooling is "mean" or "cls" && p.PassagePrefix is not null && p.QueryPrefix is not null && p.TokenizerSha256 is not null ? p : throw new FormatException("provision-meaning params incomplete");
    }

    /// Why `e` is not the embedder these vectors were made with; null when it is.
    public string? Mismatch(IPassageEmbedder e) =>
        e.ModelSha256 != ModelSha256 || e.Dim != Dim ? "model" : !string.Equals(e.TokenizerSha256, TokenizerSha256, StringComparison.OrdinalIgnoreCase) ? "tokenizer"
        : e.Pooling != Pooling ? "pooling" : e.PassagePrefix != PassagePrefix || e.QueryPrefix != QueryPrefix ? "prefixes" : null;
}

public static class ProductComponents
{
    public const string Register = "QUOTATION_REGISTER", Profile = "RESEARCH_PROFILE";
    public const string RegisterPath = "quotation-register/register.json", ProfileDir = "research-profile", ProfilePath = ProfileDir + "/profile.json",
                        MeaningPath = "accelerators/provision-meaning/meaning.mvs", MeaningParamsPath = "accelerators/provision-meaning/params.json",
                        MeaningBatchesPath = "accelerators/provision-meaning/batches.json";   // optional: see EmbeddingBatches
    public const string ProfileFormat = "mimamsa-research-profile/1";

    /// Every setting a release's profile may carry, with its limits. The web project's AgentExperiment reads the same settings (a test
    /// holds the two together). The question length is not here: it changes what a site accepts, not how passages are chosen.
    public static readonly IReadOnlyDictionary<string, (int Min, int Max)> Settings = new Dictionary<string, (int, int)>(StringComparer.Ordinal)
    {
        ["LaneDivisor"] = (1, 10), ["LaneMin"] = (0, 20), ["ReserveJudgments"] = (0, 6), ["Pool"] = (0, 48), ["ClauseCap"] = (0, 10), ["Annexe"] = (0, 1),
        ["MeaningAdmissible"] = (0, 1), ["Applicability"] = (0, 5), ["ClauseFusion"] = (0, 9), ["ServiceDemote"] = (0, 1), ["LaneAppend"] = (0, 1),
        ["ServiceNote"] = (0, 1), ["ServiceNamed"] = (0, 1), ["Carry"] = (0, 2), ["ImplementKinds"] = (0, 3), ["Vocab"] = (0, 3), ["Rel"] = (0, 4),
        ["Xr"] = (0, 15), ["VocabAdd"] = (0, 7), ["Further"] = (0, 1), ["QuestionSplit"] = (0, 4000), ["Agree"] = (0, 3), ["IlSplit"] = (0, 3), ["IlRank"] = (1, 200),
        ["RemSplit"] = (0, 3), ["RemRank"] = (1, 500), ["LaneStart"] = (0, 3), ["NextPage"] = (0, 1), ["OwnProvision"] = (0, 1), ["Opening"] = (0, 1), ["AskFirst"] = (0, 2), ["JudgmentsApart"] = (0, 1),
    };
    /// The tables a release may carry: only those whose content is checked below. Any other is refused, not trusted unread.
    public static readonly IReadOnlyList<string> Tables = ["FactsTable", "RemedyTable"];

    static string Local(string gdir, string rel) => Path.Combine(gdir, rel.Replace('/', Path.DirectorySeparatorChar));
    static string Sha(byte[] b) => Convert.ToHexStringLower(SHA256.HashData(b));

    /// The files of a component whose bytes equal the signed inventory; null and why otherwise. `expected`: the path the kind must have.
    static Dictionary<string, byte[]>? Files(string gdir, JsonObject comp, string expected, out string? why)
    {
        var files = new Dictionary<string, byte[]>(StringComparer.Ordinal); why = null;
        foreach (var f in comp["files"]!.AsArray().Select(f => f!.AsObject()))
        {
            var rel = (string)f["path"]!; var p = Local(gdir, rel);
            if (!File.Exists(p)) { why = $"{rel} is missing"; return null; }
            var bytes = File.ReadAllBytes(p);
            if (Sha(bytes) != (string?)f["sha256"]) { why = $"{rel} differs from the signed inventory"; return null; }
            files[rel] = bytes;
        }
        if (!files.ContainsKey(expected)) { why = $"{expected} is not in the signed inventory"; return null; }
        return files;
    }

    /// The register against the generation it travels with. Applies it to `g` (staging's own in-memory copy).
    public static List<string> VerifyRegister(GenerationStore g, string gdir, JsonObject comp)
    {
        static string I(string s) => Register + ": " + s;
        if (Files(gdir, comp, RegisterPath, out var why) is not { } files) return [I(why!)];
        QuotationPolicy policy;
        try { policy = QuotationPolicy.Parse(files[RegisterPath], Sha(files[RegisterPath])); }
        catch (Exception e) when (e is InvalidOperationException or JsonException or FormatException) { return [I(e.Message)]; }
        var issues = new List<string>();
        int entries = policy.Documents.Count + policy.Pages.Count + policy.Passages.Count;
        if (comp["result_count"]?.GetValue<int>() != entries) issues.Add(I($"holds {entries} entries, not the declared number"));
        var o = policy.Apply(g.Documents);
        // an entry that finds no such copy, page or text was written for another library: the register does not belong to this release
        foreach (var (reason, n) in o.Unbound.OrderBy(x => x.Key, StringComparer.Ordinal)) issues.Add(I($"{n} entries do not fit this generation ({reason})"));
        var declared = (comp["not_applied"] as JsonObject ?? []).Where(kv => (int)kv.Value! > 0).Select(kv => $"{kv.Key}={(int)kv.Value!}").Order(StringComparer.Ordinal);
        var found = o.Refused.Select(kv => $"{kv.Key}={kv.Value}").Order(StringComparer.Ordinal).ToList();
        if (!declared.SequenceEqual(found)) issues.Add(I($"entries the application refuses ({string.Join(", ", found)}) differ from the declared count"));
        return issues;
    }

    /// The profile and its tables against the generation they travel with.
    public static List<string> VerifyProfile(GenerationStore g, ProvisionIndex units, string gdir, JsonObject comp, bool shipsRegister, bool shipsMeaning)
    {
        static string I(string s) => Profile + ": " + s;
        if (Files(gdir, comp, ProfilePath, out var why) is not { } files) return [I(why!)];
        var issues = new List<string>();
        try
        {
            using var doc = JsonDocument.Parse(files[ProfilePath]); var r = doc.RootElement;
            if (r.GetProperty("format").GetString() != ProfileFormat) return [I("unknown format")];
            foreach (var s in r.GetProperty("settings").EnumerateObject())
                if (!Settings.TryGetValue(s.Name, out var lim)) issues.Add(I($"{s.Name} is not a setting a release may carry"));
                else if (!s.Value.TryGetInt32(out var v) || v < lim.Min || v > lim.Max) issues.Add(I($"{s.Name} is outside its limits"));
            if (r.TryGetProperty("requires_set", out var set))
                foreach (var name in set.EnumerateArray().Select(x => x.GetString()!))
                    if (name == "Mimamsa:Quotation:PolicyFile" && !shipsRegister) issues.Add(I("needs a quotation register, which the release does not ship"));
                    else if (name.StartsWith("Mimamsa:Research:Agent:Meaning:Vectors", StringComparison.Ordinal) && !shipsMeaning) issues.Add(I("needs provision-meaning vectors, which the release does not ship"));
            var used = new HashSet<string>(StringComparer.Ordinal) { ProfilePath };
            foreach (var t in r.GetProperty("tables").EnumerateObject())
            {
                var rel = ProfileDir + "/" + t.Value.GetProperty("file").GetString();
                if (!Tables.Contains(t.Name)) { issues.Add(I($"{t.Name} is not a table a release may carry")); continue; }
                if (!files.TryGetValue(rel, out var bytes) || Sha(bytes) != t.Value.GetProperty("sha256").GetString()) { issues.Add(I($"{t.Name} is not the table the profile pins")); continue; }
                used.Add(rel);
                using var table = JsonDocument.Parse(bytes);
                issues.AddRange(TableIssues(g, units, t.Name, table.RootElement).Select(x => I($"{t.Name}: {x}")));
            }
            foreach (var extra in files.Keys.Where(f => !used.Contains(f)).Order(StringComparer.Ordinal)) issues.Add(I($"{extra} is not named by the profile"));
        }
        catch (Exception e) when (e is JsonException or InvalidOperationException or KeyNotFoundException or FormatException) { issues.Add(I("unreadable: " + e.GetType().Name)); }
        return issues;
    }

    /// The provisions a table names that this generation lacks, and the quotations it does not print. Numbers only: no text is reported.
    static List<string> TableIssues(GenerationStore g, ProvisionIndex units, string name, JsonElement table)
    {
        var have = units.Units.Select(u => (u.DocId, u.Number)).ToHashSet();
        var quotes = new List<(string Doc, string Quote)>(); var named = new List<(string Doc, string Number)>(); var docs = new HashSet<string>(StringComparer.Ordinal);
        void Unit(JsonElement x) => named.Add((x.GetProperty("doc").GetString()!, x.GetProperty("number").GetString()!));
        if (name == "RemedyTable")
        {
            foreach (var x in table.GetProperty("remedies").EnumerateArray()) { Unit(x); quotes.Add((x.GetProperty("doc").GetString()!, x.GetProperty("quote").GetString()!)); }
            foreach (var t in table.GetProperty("triggers").EnumerateObject()) foreach (var x in t.Value.EnumerateArray()) Unit(x);
        }
        else
            foreach (var d in table.EnumerateObject())
            {
                docs.Add(d.Name);
                void Note(JsonElement n) { var a = n.GetProperty("anchor"); quotes.Add((a.GetProperty("doc").GetString()!, a.GetProperty("quote").GetString()!)); }
                foreach (var n in d.Value.GetProperty("doc").EnumerateArray()) Note(n);
                foreach (var u in d.Value.GetProperty("units").EnumerateObject()) { named.Add((d.Name, u.Name)); foreach (var n in u.Value.EnumerateArray()) Note(n); }
            }
        var issues = new List<string>();
        int noDoc = docs.Concat(named.Select(x => x.Doc)).Concat(quotes.Select(x => x.Doc)).Distinct().Count(d => !g.Documents.ContainsKey(d));
        if (noDoc > 0) issues.Add($"names {noDoc} documents this generation does not hold");
        int noUnit = named.Distinct().Count(x => !have.Contains(x));
        if (noUnit > 0) issues.Add($"names {noUnit} provisions this generation does not hold");
        int noQuote = 0;
        foreach (var byDoc in quotes.Where(q => g.Documents.ContainsKey(q.Doc)).GroupBy(q => q.Doc, StringComparer.Ordinal))
        {
            // a provision's own text joins its pages without the running heads between them; the whole document has the chapter headings
            var text = Fold(string.Join(" ", g.Documents[byDoc.Key].Pages.OrderBy(p => p.Key).Select(p => p.Value.Text)));
            var own = Enumerable.Range(0, units.Count).Where(u => units.Units[u].DocId == byDoc.Key).Select(u => Fold(units.UnitText(u))).ToList();
            noQuote += byDoc.Select(q => Fold(q.Quote.Replace("…", ""))).Distinct(StringComparer.Ordinal)
                .Count(q => q.Length == 0 || !text.Contains(q, StringComparison.Ordinal) && !own.Any(t => t.Contains(q, StringComparison.Ordinal)));
        }
        if (noQuote > 0) issues.Add($"{noQuote} quotations are not found in the text of this generation");
        return issues;
    }
    static string Fold(string s) => new(s.Where(char.IsLetterOrDigit).Select(char.ToLowerInvariant).ToArray());

    /// VERIFIED only with an installed model: a sample not run for want of calibration in production is the outcome rule's to refuse
    /// (UNCALIBRATED_IN_PRODUCTION), but vectors that nothing here can re-embed are never accepted.
    public static string MeaningState(ComponentEvidence ev, bool modelInstalled, bool production) =>
        modelInstalled && ev.Verified(VectorPackVerifier.Required.Where(r => !(r == VectorPackVerifier.Spot && production && ev.Checks.GetValueOrDefault(r) == "NOT_RUN"))) ? "VERIFIED" : "FAILED";

    /// The provision-meaning vectors, as VectorPackVerifier checks the passage vectors: trailer, every key recomputed from this
    /// generation's provision texts, digests, and a seeded spot re-embedding (not run without the installed model).
    public static ComponentEvidence VerifyMeaning(ProvisionIndex units, IReadOnlyDictionary<string, string>? notes, string gdir, JsonObject comp, string releaseId,
                                                  IPassageEmbedder? embedder, EffectiveSample? spot)
    {
        var ev = new ComponentEvidence(ActivationOutcome.Meaning);
        var sw = Stopwatch.StartNew();
        const string Keys = "VECTOR_KEYS_RECOMPUTED";
        foreach (var f in comp["files"]!.AsArray().Select(f => f!.AsObject()))
        {
            var p = Local(gdir, (string)f["path"]!);
            bool same = false;
            if (File.Exists(p)) { using var s = File.OpenRead(p); same = Convert.ToHexStringLower(SHA256.HashData(s)) == (string?)f["sha256"]; }
            if (!same) { ev.Fail("VECTOR_TRAILER", "a provision-meaning file is missing or differs from the signed inventory"); return ev; }
        }
        MeaningPackParams prm;
        try { prm = MeaningPackParams.Parse(File.ReadAllBytes(Local(gdir, MeaningParamsPath))); }
        catch (Exception e) when (e is IOException or FormatException or JsonException or InvalidOperationException or NullReferenceException or ArgumentNullException)
        { ev.Fail(Keys, "provision-meaning params unreadable"); return ev; }
        if (prm.ModelSha256 != (string?)comp["model_sha256"]) ev.Fail(Keys, "the vectors' model is not the model the release names");
        var file = VectorPackFile.Open(Local(gdir, MeaningPath), out var why);
        if (file is null) { ev.Fail("VECTOR_TRAILER", why!); return ev; }
        ev.Pass("VECTOR_TRAILER");
        if (file.Dim != prm.Dim) ev.Fail(Keys, "vector dimension differs from the params");
        var texts = new Dictionary<UInt128, string>();
        foreach (var t in ProvisionTexts.For(units, prm.PassagePrefix, notes).Texts) texts.TryAdd(VectorPackVerifier.Key(prm.ModelSha256, prm.MaxTokens, t), t);
        int foreign = file.Keys.Count(k => !texts.ContainsKey(k)), missing = texts.Keys.Count(k => !file.Contains(k));
        if (foreign > 0) ev.Fail(Keys, $"{foreign} vectors belong to no provision text of this site");
        if (missing > 0) ev.Fail(Keys, $"{missing} provision texts have no vector");
        ev.Pass(Keys);
        if (VectorPackVerifier.SourceDigest(prm.ModelSha256, prm.MaxTokens, texts.Keys) == (string?)comp["source_digest"]) ev.Pass("SOURCE_DIGEST_EQUALS_SITE");
        else ev.Fail("SOURCE_DIGEST_EQUALS_SITE", "the vectors were not built for this site's provision texts");
        if (file.ResultDigest() == (string?)comp["result_digest"]) ev.Pass("RESULT_DIGEST"); else ev.Fail("RESULT_DIGEST", "the digest differs from the declared one");
        ev.Facts["texts"] = texts.Count; ev.Facts["entries"] = file.Count; ev.TimingsMs["keys_and_digests"] = sw.ElapsedMilliseconds;
        if (embedder is null) { ev.NotRun(VectorPackVerifier.Spot, "no installed model to re-embed with: provisions are found by words only"); return ev; }
        if (prm.Mismatch(embedder) is { } diff) { ev.Fail(VectorPackVerifier.Spot, $"the installed embedder is not the one the vectors were made with ({diff})"); return ev; }
        if (ev.Checks.Values.Contains("FAIL")) return ev;
        if (spot is null) { ev.NotRun(VectorPackVerifier.Spot, GraphVerifier.NotRunInProduction); return ev; }
        EmbeddingBatches? batches = null;
        if (comp["files"]!.AsArray().Any(f => (string?)f!["path"] == MeaningBatchesPath))
            try { batches = EmbeddingBatches.Parse(File.ReadAllBytes(Local(gdir, MeaningBatchesPath)), prm.ModelSha256, prm.MaxTokens, texts, units.Units.Select(u => u.DocId).Concat(units.ReadInstead.Keys).ToHashSet(StringComparer.Ordinal)); }
            catch (FormatException e) { ev.Fail(VectorPackVerifier.Spot, e.Message); return ev; }
        VectorPackVerifier.SpotCheck(ev, file, texts, prm.MaxTokens, embedder, spot, releaseId,
                                     batches is null ? "provision text (one query-sized embed each)" : "provision text (its whole recorded group embedded again)", batches);
        return ev;
    }
}
