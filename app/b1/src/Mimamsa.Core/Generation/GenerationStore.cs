// Loads the ACTIVE importer generation (app/importer) and exposes ONLY importer-verified evidence:
//   generations/<release>/generation.json   servable ids, served candidate anchors, page counts
//   generations/<release>/records/*.jsonl    verified documents, derived_text, candidates (materialized by the importer)
//   generations/<release>/derived/<sha>.txt  verified derivative text (re-hashed here before use)
//   generations/<release>/research/*.jsonl   signed research aids (A4 provision versions, abbreviation lexicon)
//   vault/sha256/<aa>/<sha>                  originals (re-hashed here before any byte is served)
// Anything that fails a check is left out and counted by reason code; nothing is guessed or repaired.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Mimamsa.Core.Delivery;

namespace Mimamsa.Core.Generation;

/// Python str offsets are code points; .NET strings are UTF-16. Identity when the text has no surrogate pairs.
public static class CodePoints
{
    public static bool TryMap(string s, int cpStart, int cpEnd, out int start, out int end)
    {
        start = end = -1;
        if (cpStart < 0 || cpEnd < cpStart) return false;
        if (!s.Any(char.IsSurrogate)) { start = cpStart; end = cpEnd; return cpEnd <= s.Length; }
        int cp = 0, i = 0;
        while (i <= s.Length)
        {
            if (cp == cpStart) start = i;
            if (cp == cpEnd) { end = i; break; }
            if (i == s.Length) break;
            i += char.IsHighSurrogate(s[i]) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1]) ? 2 : 1;
            cp++;
        }
        return start >= 0 && end >= 0;
    }

    public static int Length(string s) => s.Any(char.IsSurrogate) ? s.EnumerateRunes().Count() : s.Length;
}

public sealed class GenerationLoadException(string code) : Exception(code) { public string Code { get; } = code; }

public sealed partial class GenerationStore
{
    public required string SiteRoot { get; init; }
    public required string GenerationId { get; init; }
    public required ReleaseInfo Release { get; init; }
    public required IReadOnlyDictionary<string, DocumentRecord> Documents { get; init; }
    public required IReadOnlyDictionary<string, HeldCopy> HeldCopies { get; init; }
    public required IReadOnlyList<ProvisionVersion> ProvisionVersions { get; init; }
    public required IReadOnlyList<Abbreviation> Abbreviations { get; init; }
    public required IReadOnlyDictionary<string, int> LoadIssues { get; init; }
    public required JsonArray Quarantine { get; init; }
    /// C16 WP04: where page and passage text lives (memory reference or the verified disk store); numbers-only stats.
    public ITextStore Text { get; init; } = MemoryTextStore.Instance;

    Statutes.StatuteRelations? _relations;
    /// Statutory relationships derived from verified held text (C14 F03), built once on first use.
    public Statutes.StatuteRelations Relations => LazyInitializer.EnsureInitialized(ref _relations, () => Statutes.StatuteRelations.Build(this));

    Dictionary<string, Statutes.LaterDecision>? _later;
    /// Held Supreme Court judgments that a later held report prints as overruled or not correct law, built once on first use.
    public IReadOnlyDictionary<string, Statutes.LaterDecision> LaterDecisions => LazyInitializer.EnsureInitialized(ref _later, () => Statutes.LaterTreatment.Build(this));

    [GeneratedRegex(@"^\[\[page (\d+)\]\]\n", RegexOptions.Multiline)] private static partial Regex Marker();
    [GeneratedRegex(@"^corpus-v2/admissions(\.[0-9]{4})?\.jsonl$")] private static partial Regex AdmissionsFile();
    [GeneratedRegex(@"^corpus-v2/identities(\.[0-9]{4})?\.jsonl$")] private static partial Regex IdentitiesFile();

    static string Sha(byte[] b) => Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
    static string Sha(string s) => Sha(Encoding.UTF8.GetBytes(s));

    /// Importer page format: page N is the text after its marker line up to the next marker line; the single newline
    /// before the next marker (or the end of the file) is removed. Returns null when malformed (same rule as importer).
    public static Dictionary<int, string>? SplitPages(string text)
    {
        var marks = Marker().Matches(text);
        if (marks.Count == 0 || marks[0].Index != 0) return null;
        var pages = new Dictionary<int, string>();
        for (int i = 0; i < marks.Count; i++)
        {
            int start = marks[i].Index + marks[i].Length;
            int end = i + 1 < marks.Count ? marks[i + 1].Index : text.Length;
            var body = text[start..end];
            if (body.EndsWith('\n')) body = body[..^1];
            int n = int.Parse(marks[i].Groups[1].Value);
            if (!pages.TryAdd(n, body)) return null;
        }
        return pages;
    }

    static IEnumerable<JsonObject> Jsonl(string path)
    {
        if (!File.Exists(path)) yield break;
        foreach (var line in File.ReadLines(path, Encoding.UTF8))
            if (!string.IsNullOrWhiteSpace(line)) yield return JsonNode.Parse(line)!.AsObject();
    }

    static string? S(JsonNode? n) => n is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;
    static List<string> L(JsonNode? n) => n is JsonArray a ? a.Select(x => S(x)).Where(x => x is not null).Select(x => x!).ToList() : new();

    /// Loads the ACTIVE generation. `text` selects the text store (default memory, the reference); `log` receives
    /// text-store build, open and verification lines (no text).
    /// `generationId` (C16 CP-1, verification only): load that staged generation instead of the ACTIVE one, so the
    /// site can verify a generation (rows, graph, text store) before the activation journal switches to it.
    public static GenerationStore Load(string siteRoot, Vault? vault = null, TextStoreOptions? text = null, Action<string>? log = null,
                                       string? generationId = null, bool includeLocallyExcluded = false)
    {
        siteRoot = Path.GetFullPath(siteRoot);
        var activePath = Path.Combine(siteRoot, "ACTIVE");
        if (generationId is null && !File.Exists(activePath)) throw new GenerationLoadException("NO_ACTIVE_GENERATION");
        var gid = generationId ?? File.ReadAllText(activePath).Trim();
        if (gid.Length == 0 || gid.Contains('/') || gid.Contains('\\') || gid.Contains("..")) throw new GenerationLoadException("ACTIVE_INVALID");
        var gdir = Path.Combine(siteRoot, "generations", gid);
        var gen = JsonNode.Parse(File.ReadAllText(Path.Combine(gdir, "generation.json")))!.AsObject();
        if (gen["materialized"]?["format"]?.GetValue<int>() != 1) throw new GenerationLoadException("GENERATION_NOT_MATERIALIZED");
        var issues = new Dictionary<string, int>();
        void Issue(string code) => issues[code] = issues.GetValueOrDefault(code) + 1;

        var servable = gen["servable"]!.AsObject();
        var okDocs = L(servable["documents"]).ToHashSet();
        var okDer = L(servable["derived_text"]).ToHashSet();
        var okCand = L(servable["candidates"]).ToHashSet();
        // C16 S3-C: copies withdrawn by the SITE at import are materialised but marked `locally_excluded` (not servable).
        // Default (false): they are not loaded - fail-closed where no response boundary applies the ExclusionStore.
        // true: the generation exactly as shipped - for staging re-derivation (B03/B04) and for a journal-managed web
        // process whose response boundary enforces the CURRENT exclusion state on every surface.
        if (includeLocallyExcluded && gen["locally_excluded"] is JsonObject lx)
        {
            okDocs.UnionWith(L(lx["documents"])); okDer.UnionWith(L(lx["derived_text"])); okCand.UnionWith(L(lx["candidates"]));
        }
        var itemDoc = gen["item_document"]!.AsObject();
        var evidence = gen["candidate_evidence"]?.AsObject() ?? new JsonObject();

        // V3A-02: a served C16 copy serves only the derivative its effective G06 receipt verified. The binding is
        // recomputed here from the materialised, digest-checked corpus-v2/admissions.jsonl (not taken from the importer's
        // report). A copy whose selected derived text is any other bytes is not loaded at all (document, text, passages,
        // candidates, held copy), exactly as the importer quarantines it (C16_SERVED_TEXT_NOT_G06_BOUND); the filtered
        // derivative set also feeds the disk text store's source digest, so no earlier store can be adopted for it.
        var c16Served = C16ServedCopies(gen);
        var g06 = c16Served is null ? null : G06Bindings(gdir, gen, c16Served, Issue);
        // R2-B1 (owner decisions B1/B8): the identity's quotation permission and completeness for every served C16 copy,
        // from the materialised, digest-checked corpus-v2/identities.jsonl; unverified = UNKNOWN for every copy.
        var identities = c16Served is null ? null : IdentityRecords(gdir, gen, c16Served, Issue);
        var unboundDocs = new HashSet<string>(StringComparer.Ordinal);
        // PD-EXP-01 (owner, 18 Dec 2026): in a -exp- release imported in development mode only, an EXPERIMENT_UNVERIFIED
        // corrected text that names exactly the copy's G06 derivative is served in its place, for discovery only
        // (TextBinding EXPERIMENT_UNVERIFIED: never quoted, never used by the agent). Production loads never take it.
        var experimentRelease = S(gen["import_mode"]) == "development" && (S(gen["release_id"]) ?? gid).Contains("-exp-", StringComparison.Ordinal);
        var experimentText = new Dictionary<string, string>(StringComparer.Ordinal);   // "doc|copy" -> corrected text sha256
        if (c16Served is not null)
        {
            foreach (var t in Jsonl(Path.Combine(gdir, "records", "derived_text.jsonl")))
            {
                var tdoc = S(t["doc_id"]); var tcopy = S(t["source_copy_sha256"]);
                var did = $"{tdoc}@{S(t["pipeline"]?["name"])}/{S(t["pipeline"]?["version"])}";
                if (tdoc is null || tcopy is null || !okDer.Contains(did) || !c16Served.Contains(tdoc + "|" + tcopy)) continue;
                if (g06!.TryGetValue(tdoc + "|" + tcopy, out var bound) && bound is not null && bound == S(t["text_sha256"])) continue;
                if (experimentRelease && bound is not null && S(t["pipeline"]?["tools"]?["c16_experiment"]) == "EXPERIMENT_UNVERIFIED"
                    && S(t["pipeline"]?["tools"]?["c16_experiment_g06"]) == bound && S(t["text_sha256"]) is { } xs
                    && !experimentText.ContainsKey(tdoc + "|" + tcopy))
                {
                    experimentText[tdoc + "|" + tcopy] = xs;
                    continue;
                }
                okDer.Remove(did);
                unboundDocs.Add(tdoc);
            }
        }

        var rel = JsonNode.Parse(File.ReadAllText(Path.Combine(gdir, "release", "RELEASE.json")))!.AsObject();
        var release = new ReleaseInfo(S(rel["release_id"]) ?? gid, rel["release_sequence"]?.GetValue<long>() ?? 0, S(rel["created_at"]) ?? "",
            S(rel["pinned"]?["hf_repo"]), S(rel["pinned"]?["hf_revision"]), S(rel["pinned"]?["tools_commit"]),
            S(rel["candidate_banner"]?["text"]) ?? "Research and candidate data. Not legally verified.",
            rel["auth_ledger_version"]?.GetValue<int>() ?? 0, S(gen["exclusion_channel"]) ?? "signed", S(rel["restricted_material"]?["config_sha256"]));

        vault ??= new Vault(siteRoot);
        var docs = new Dictionary<string, DocumentRecord>(StringComparer.Ordinal);
        foreach (var d in Jsonl(Path.Combine(gdir, "records", "documents.jsonl")))
        {
            var id = S(d["doc_id"])!;
            if (unboundDocs.Contains(id)) { Issue("C16_SERVED_TEXT_NOT_G06_BOUND"); continue; }
            if (!okDocs.Contains(id)) { Issue("DOCUMENT_NOT_SERVABLE"); continue; }
            var sc = d["source_copy"]!.AsObject();
            var sha = S(sc["sha256"])!;
            if (S(itemDoc["documents"]?[id]?[1]) != sha) { Issue("DOCUMENT_COPY_MISMATCH"); continue; }
            var j = d["judicial"] as JsonObject;
            var rec = new DocumentRecord
            {
                DocId = id, DocType = S(d["doc_type"]) ?? "other", Title = DocumentRecord.CleanTitle(S(d["title"]), S(d["number"])), Number = S(d["number"]), ParentDocId = S(d["parent_doc_id"]),
                IssuingAuthority = S(d["issuing_authority"]), IssueDate = S(d["issue_date"]), EffectiveDate = S(d["effective_date"]),
                Language = S(d["language"]), CorpusStatus = S(d["corpus_status"]) ?? "unknown", CorpusStatusNote = S(d["corpus_status_note"]),
                CorpusStatusAsOf = S(d["corpus_status_as_of"]), TextMethod = S(d["text_method"]),
                OcrConfidence = d["ocr_confidence"] is JsonValue ov && ov.TryGetValue<double>(out var oc) ? oc : null,
                CopySha = sha, CopyBytes = sc["bytes"]!.GetValue<long>(),
                PageCount = gen["page_counts"]?[sha]?.GetValue<int>() ?? sc["page_count"]?.GetValue<int>() ?? 0,
                Completeness = S(sc["completeness"]),
                Publication = S(d["status_axes"]?["publication"]?["value"]) ?? "UNKNOWN",
                AccessMarking = S(d["restriction"]?["access_marking"]),
                Judicial = j is null ? null : new Judicial(S(j["court"]), S(j["bench"]), L(j["case_numbers"]), S(j["neutral_citation"]),
                    L(j["reported_citations"]), S(j["parties"]?["petitioner"]), S(j["parties"]?["respondent"]), L(j["judges"])),
                Provenance = d["provenance"]!.DeepClone().AsObject(), StatusAxes = d["status_axes"]!.DeepClone().AsObject(),
                Restriction = d["restriction"]!.DeepClone().AsObject(), FieldOrigin = (d["field_origin"] as JsonObject)?.DeepClone().AsObject() ?? new(),
            };
            rec.OriginalVerified = vault.Verify(sha, out var len) && len == rec.CopyBytes;
            if (!rec.OriginalVerified) Issue("ORIGINAL_HASH_MISMATCH_OR_MISSING");
            docs[id] = rec;
        }

        // C16 WP04: derivative text is held in memory (reference) or persisted to and read lazily from the generation's
        // verified disk text store. Both run the same verification (ReadDerived) and attach identical pages/passages.
        text ??= TextStoreOptions.Memory;
        ITextStore textStore;
        switch (text.Store)
        {
            case "memory":
                foreach (var t in ReadDerived(gdir, okDer, docs, Issue))
                {
                    var doc = t.Doc;
                    doc.DerivativeId = t.DerivativeId; doc.DerivativeTextSha = t.TextSha; doc.PipelineName = t.PipelineName; doc.PipelineVersion = t.PipelineVersion;
                    doc.DerivativeQuotingPermitted = t.QuotingPermitted;
                    foreach (var (pg, _, _) in t.Pages) doc.Pages[pg.Page] = pg;
                    doc.Passages.AddRange(t.Passages);
                }
                textStore = MemoryTextStore.Instance;
                break;
            case "disk":
                var root = text.Dir is { Length: > 0 } tdir ? Path.GetFullPath(tdir) : Path.Combine(siteRoot, "text-store");
                var tsDigest = DiskTextStore.SourceDigest(gid, gdir, docs, okDer);
                string? shipped = null;
                if (text.AdoptShipped)
                {
                    shipped = DiskTextStore.ShippedStore(gdir, gid, tsDigest, out var shippedWhy);
                    if (shipped is null && File.Exists(Path.Combine(gdir, "KNOWLEDGE_RELEASE.json"))) log?.Invoke($"text store: no shipped store adopted ({shippedWhy})");
                }
                textStore = DiskTextStore.OpenOrBuild(root, text, gid, tsDigest, docs,
                    issue => ReadDerived(gdir, okDer, docs, issue), (code, n) => issues[code] = issues.GetValueOrDefault(code) + n, log, shipped);
                break;
            default:
                throw new ArgumentException("text store must be 'memory' or 'disk'");
        }

        // V3A-02: every loaded document's text binding; an unbound derivative (unreachable after the filter above, kept
        // as a second line for any store path) removes the document.
        foreach (var doc in docs.Values.ToList())
        {
            var key = doc.DocId + "|" + doc.CopySha;
            doc.TextBinding = doc.DerivativeTextSha is null ? null
                : c16Served is null || !c16Served.Contains(key) ? "NOT_C16_GOVERNED"
                : g06!.TryGetValue(key, out var b) && b is not null && b == doc.DerivativeTextSha ? "G06_BOUND"
                : experimentText.TryGetValue(key, out var x) && x == doc.DerivativeTextSha ? DocumentRecord.ExperimentUnverified : "UNBOUND";
            if (doc.TextBinding == "UNBOUND") { docs.Remove(doc.DocId); unboundDocs.Add(doc.DocId); Issue("C16_SERVED_TEXT_NOT_G06_BOUND"); continue; }
            // R2-B1: a served C16 copy always carries its identity signals (UNKNOWN when they cannot be read), so the
            // quotation gate (DocumentRecord.QuotingPermitted) requires them to permit; a v1 copy has none.
            if (c16Served is not null && c16Served.Contains(key))
            {
                var ident = identities!.TryGetValue(key, out var iv) ? iv : null;
                doc.IdentityQuoting = IdentityQuoting(ident, doc.DerivativeTextSha);
                doc.IdentityCompleteness = ident?["representation"]?["completeness"] is JsonValue cv && cv.TryGetValue<string>(out var cs) ? cs
                    : SourceCompleteness.IdentityUnknown;
            }
        }

        foreach (var doc in docs.Values) if (doc.TextAssessment is null) TextQuality.Apply(doc);

        foreach (var c in Jsonl(Path.Combine(gdir, "records", "candidates.jsonl")))
        {
            var cid = S(c["candidate_id"])!;
            if (!okCand.Contains(cid) || !docs.TryGetValue(S(c["source_doc_id"])!, out var doc)) { Issue("CANDIDATE_NOT_SERVABLE"); continue; }
            var served = evidence[cid]?["anchors"] as JsonArray;
            if (served is null) { Issue("CANDIDATE_NO_SERVED_EVIDENCE"); continue; }
            var raw = c["anchors"]!.AsArray();
            var anchors = new List<ServedAnchor>();
            for (int i = 0; i < served.Count; i++)
            {
                var a = served[i]!;
                bool pageOnly = a["page_only"]?.GetValue<bool>() ?? true;
                // Quotes are producer text: shown only as "quoted by extractor", never as source text.
                var quote = i < raw.Count ? S(raw[i]?["quote"]) : null;
                anchors.Add(new ServedAnchor(S(a["source_copy_sha256"])!, a["page"]!.GetValue<int>(), pageOnly,
                    pageOnly ? null : S(a["passage_id"]), pageOnly ? null : a["char_start"]?.GetValue<int>(),
                    pageOnly ? null : a["char_end"]?.GetValue<int>(), quote));
            }
            doc.Candidates.Add(new Candidate(cid, S(c["candidate_type"])!, doc.DocId, S(c["status"])!, S(c["capability_restriction"])!,
                L(c["deferred_findings"]), c["evaluation_ref"] as JsonObject is { } er ? er.DeepClone().AsObject() : null,
                c["payload"]!.DeepClone().AsObject(), c["extractor"]!.DeepClone().AsObject(), anchors));
        }

        var held = LoadHeldCopies(siteRoot, gen, vault, unboundDocs);
        var bySha = docs.Values.GroupBy(d => d.CopySha).ToDictionary(g => g.Key, g => g.OrderBy(d => d.DocId, StringComparer.Ordinal).First());
        var versions = new List<ProvisionVersion>();
        var abbrevs = new List<Abbreviation>();
        foreach (var rp in L(gen["materialized"]?["research"]))
        {
            var path = Path.Combine(gdir, rp.Replace('/', Path.DirectorySeparatorChar));
            if (!File.Exists(path)) { Issue("RESEARCH_FILE_MISSING"); continue; }
            if (rp.EndsWith("a4_provision_versions.jsonl", StringComparison.Ordinal))
                foreach (var v in Jsonl(path)) versions.Add(ToVersion(v, bySha));
            else if (rp.EndsWith("abbreviations_v1.0.jsonl", StringComparison.Ordinal))
                foreach (var a in Jsonl(path))
                    abbrevs.Add(new Abbreviation(S(a["code"])!, L(a["preferred"]), S(a["origin"]) ?? "lexicon"));
            else if (rp.EndsWith("copy_links.jsonl", StringComparison.Ordinal))
                foreach (var cl in Jsonl(path))
                    if (!AttachCopyLink(cl, docs)) Issue("COPY_LINK_REJECTED");
        }
        return new GenerationStore
        {
            SiteRoot = siteRoot, GenerationId = gid, Release = release, Documents = docs, HeldCopies = held,
            ProvisionVersions = versions, Abbreviations = abbrevs, LoadIssues = issues,
            Quarantine = gen["quarantine"] as JsonArray ?? new JsonArray(), Text = textStore,
        };
    }

    /// V3A-02: "doc_id|sha256" of every copy the generation's C16 section serves; null when the generation is not C16-governed.
    static HashSet<string>? C16ServedCopies(JsonObject gen)
    {
        if (gen["c16"] is not JsonObject c16) return null;
        var s = new HashSet<string>(StringComparer.Ordinal);
        foreach (var k in c16["served_copies"] as JsonArray ?? new JsonArray())
            if (k is JsonArray pair && pair.Count == 2) s.Add(S(pair[0]) + "|" + S(pair[1]));
        return s;
    }

    /// V3A-02: "doc_id|sha256" -> the derivative_sha256 named by the effective admission's G06 receipt (null: none named),
    /// for the served C16 copies, read from the materialised corpus-v2/admissions.jsonl after re-hashing it against the
    /// generation's c16.files digest. Absent, altered or unreadable: no binding at all (every served C16 copy that serves
    /// text then fails closed), counted C16_ADMISSIONS_UNVERIFIED.
    static Dictionary<string, string?> G06Bindings(string gdir, JsonObject gen, HashSet<string> served, Action<string> issue)
    {
        var map = new Dictionary<string, string?>(StringComparer.Ordinal);
        var files = gen["c16"]?["files"] as JsonObject ?? new JsonObject();
        // contract FILE_NAME: admissions.jsonl or numbered shards admissions.NNNN.jsonl; every one must re-hash
        var rels = files.Select(kv => kv.Key).Where(k => AdmissionsFile().IsMatch(k)).OrderBy(k => k, StringComparer.Ordinal).ToList();
        var adms = new List<JsonObject>();
        foreach (var rel in rels)
        {
            var path = Path.Combine(gdir, rel.Replace('/', Path.DirectorySeparatorChar));
            if (!File.Exists(path) || Sha(File.ReadAllBytes(path)) != S(files[rel])) { rels.Clear(); break; }
            try { adms.AddRange(Jsonl(path)); }
            catch (Exception e) when (e is JsonException or InvalidOperationException) { rels.Clear(); break; }
        }
        if (rels.Count == 0) { if (served.Count > 0) issue("C16_ADMISSIONS_UNVERIFIED"); return map; }
        var superseded = adms.Select(a => S(a["supersedes_admission_id"])).Where(x => x is not null).ToHashSet(StringComparer.Ordinal);
        foreach (var a in adms)
        {
            if (superseded.Contains(S(a["admission_id"]) ?? "")) continue;
            var key = S(a["subject"]?["doc_id"]) + "|" + S(a["subject"]?["source_copy_sha256"]);
            if (!served.Contains(key)) continue;
            string? der = null;
            foreach (var g in a["gates"] as JsonArray ?? new JsonArray())
                if (S(g?["gate_id"]) == "G06_TEXT_DERIVATIVE_VERIFIED") der = ServingState.CanonicalSha(S(g?["receipt"]?["derivative_sha256"]));
            if (map.ContainsKey(key)) { map[key] = null; continue; }   // two effective admissions for one copy: no binding
            map[key] = der;
        }
        return map;
    }

    /// R2-B1: "doc_id|sha256" -> the C16 document identity for the served C16 copies (null: two identities for one copy),
    /// read from the materialised corpus-v2/identities.jsonl (or its shards) after re-hashing every file against the
    /// generation's c16.files digest. Absent, altered or unreadable: an empty map (every served copy's identity signals
    /// are then UNKNOWN, so none of its text is quotable), counted C16_IDENTITIES_UNVERIFIED.
    static Dictionary<string, JsonObject?> IdentityRecords(string gdir, JsonObject gen, HashSet<string> served, Action<string> issue)
    {
        var map = new Dictionary<string, JsonObject?>(StringComparer.Ordinal);
        var files = gen["c16"]?["files"] as JsonObject ?? new JsonObject();
        var rels = files.Select(kv => kv.Key).Where(k => IdentitiesFile().IsMatch(k)).OrderBy(k => k, StringComparer.Ordinal).ToList();
        var recs = new List<JsonObject>();
        foreach (var rel in rels)
        {
            var path = Path.Combine(gdir, rel.Replace('/', Path.DirectorySeparatorChar));
            if (!File.Exists(path) || Sha(File.ReadAllBytes(path)) != S(files[rel])) { rels.Clear(); break; }
            try { recs.AddRange(Jsonl(path)); }
            catch (Exception e) when (e is JsonException or InvalidOperationException) { rels.Clear(); break; }
        }
        if (rels.Count == 0) { if (served.Count > 0) issue("C16_IDENTITIES_UNVERIFIED"); return map; }
        foreach (var r in recs)
        {
            var key = S(r["doc_id"]) + "|" + S(r["source_copy"]?["sha256"]);
            if (!served.Contains(key)) continue;
            map[key] = map.ContainsKey(key) ? null : r;   // two identities for one copy: no signal (UNKNOWN)
        }
        return map;
    }

    /// R2-B1 (owner decision B1): the identity's quotation permission for the served text. PERMITTED only when
    /// research_eligibility.quoting_permitted is true AND every declared derivative whose derivative_text_sha256 is the
    /// served text (at least one) has quoting_permitted true; NOT_PERMITTED when either says false; otherwise UNKNOWN
    /// (no identity, a non-boolean flag, or no declared derivative for the served text). Uncertainty never permits.
    internal static string IdentityQuoting(JsonObject? ident, string? servedTextSha)
    {
        if (ident is null) return SourceCompleteness.IdentityUnknown;
        static bool? Flag(JsonNode? n) => n is JsonValue v && v.TryGetValue<bool>(out var b) ? b : null;
        var re = Flag(ident["research_eligibility"]?["quoting_permitted"]);
        if (re is null) return SourceCompleteness.IdentityUnknown;
        if (re == false) return SourceCompleteness.IdentityNotPermitted;
        if (servedTextSha is null) return SourceCompleteness.IdentityPermitted;   // no text: nothing of it is offered
        var ders = (ident["text_derivatives"] as JsonArray ?? new JsonArray())
            .Where(d => ServingState.CanonicalSha(S(d?["derivative_text_sha256"])) is { } h && h == servedTextSha).ToList();
        if (ders.Count == 0) return SourceCompleteness.IdentityUnknown;
        var flags = ders.Select(d => Flag(d?["quoting_permitted"])).ToList();
        return flags.Any(f => f is null) ? SourceCompleteness.IdentityUnknown
            : flags.All(f => f == true) ? SourceCompleteness.IdentityPermitted : SourceCompleteness.IdentityNotPermitted;
    }

    /// V3A-03: attach one copy link (schema/copy_link.schema.json, a signed research file the importer copies verbatim)
    /// to the incomplete copy it names. Accepted only when every check holds against THIS generation's verified records:
    /// the link kind, relation and automated verification are the known ones; the named incomplete copy is loaded, has the
    /// named sha256 and is itself incomplete at source; the link's byte-prefix and re-hash evidence is recorded true and
    /// the complete copy's tail class COMPLETE_TAIL; and the target doc_id is loaded with the complete copy's sha256, is
    /// not itself incomplete, and carries the identity basis (case number in its text, date in its metadata). The link
    /// never changes either record; quotability is not transferred.
    public static bool AttachCopyLink(JsonObject cl, IReadOnlyDictionary<string, DocumentRecord> docs)
    {
        try
        {
            if (S(cl["record_kind"]) != "copy_link" || S(cl["schema_version"]) != "1.0.0") return false;
            if (S(cl["relation"]) != "COMPLETE_COPY_OF_SAME_WORK" || S(cl["verification"]) != "EXTRACTED_BYTE_AND_IDENTITY_CHECKED") return false;
            var t = cl["truncated_copy"] as JsonObject; var c = cl["complete_copy"] as JsonObject; var ev = cl["evidence"] as JsonObject;
            if (t is null || c is null || ev is null) return false;
            string? tId = S(t["doc_id"]), tSha = S(t["sha256"]), cSha = S(c["sha256"]);
            if (tId is null || tSha is null || cSha is null || tSha == cSha || S(cl["link_id"]) != tSha + "->" + cSha) return false;
            if (!docs.TryGetValue(tId, out var td) || td.CopySha != tSha || !td.SourceIncomplete) return false;
            static bool True(JsonNode? n) => n is JsonValue v && v.TryGetValue<bool>(out var b) && b;
            if (!True(ev["byte_prefix"]) || !True(ev["truncated_sha256_recomputed"]) || !True(ev["complete_sha256_recomputed"])) return false;
            if (S(ev["complete_copy_f2"]?["class"]) != "COMPLETE_TAIL") return false;
            var basis = (ev["identity_basis"] as JsonArray)?.OfType<JsonObject>()
                .Where(x => S(x["case_number_source"]) == "text" && S(x["date_source"]) == "metadata" && S(x["doc_id"]) is not null)
                .ToDictionary(x => S(x["doc_id"])!, x => x, StringComparer.Ordinal) ?? new();
            bool any = false;
            foreach (var target in L(c["doc_ids"]))
            {
                if (target == tId || !basis.ContainsKey(target) || !docs.TryGetValue(target, out var cd) || cd.CopySha != cSha || cd.SourceIncomplete) continue;
                if (td.CompleteCopies.Any(x => x.TargetDocId == target)) continue;
                var b = basis[target];
                td.CompleteCopies.Add(new CopyLink(S(cl["link_id"])!, target, cSha, "COMPLETE_COPY_OF_SAME_WORK", "EXTRACTED_BYTE_AND_IDENTITY_CHECKED",
                    $"The held incomplete copy's bytes are a strict prefix of this copy's bytes; case number {S(b["case_number"])} found in this copy's text and date {S(b["issue_date"])} in its metadata (automated checks, not legal review)."));
                any = true;
            }
            return any;
        }
        catch (Exception e) when (e is InvalidOperationException or FormatException or ArgumentException) { return false; }
    }

    /// Importer page format with offsets: page number -> (start, length) of its body in `text` (UTF-16), same rule as
    /// SplitPages. Null when malformed.
    static List<(int Page, int Start, int Length)>? PageSpans(string text)
    {
        var marks = Marker().Matches(text);
        if (marks.Count == 0 || marks[0].Index != 0) return null;
        var spans = new List<(int, int, int)>(marks.Count);
        var seen = new HashSet<int>();
        for (int i = 0; i < marks.Count; i++)
        {
            int start = marks[i].Index + marks[i].Length;
            int end = i + 1 < marks.Count ? marks[i + 1].Index : text.Length;
            if (end > start && text[end - 1] == '\n') end--;
            int n = int.Parse(marks[i].Groups[1].Value);
            if (!seen.Add(n)) return null;
            spans.Add((n, start, end - start));
        }
        return spans;
    }

    /// The verified derivatives of the generation, one per accepted document, in derived_text.jsonl order. Every check
    /// is the B1 load rule: servable derivative of a loaded document's copy, canonical hash, file present and re-hashed,
    /// well-formed page markers, first derivative per document only, passage offsets in range and passage text hashed.
    /// Pages carry their UTF-8 byte range in the derivative (for the disk store). Yields one document at a time.
    static IEnumerable<DerivedText> ReadDerived(string gdir, HashSet<string> okDer, Dictionary<string, DocumentRecord> docs, Action<string> issue)
    {
        var taken = new HashSet<string>(StringComparer.Ordinal);
        foreach (var t in Jsonl(Path.Combine(gdir, "records", "derived_text.jsonl")))
        {
            var docId = S(t["doc_id"])!;
            var pname = S(t["pipeline"]?["name"])!; var pver = S(t["pipeline"]?["version"])!;
            var did = $"{docId}@{pname}/{pver}";
            if (!okDer.Contains(did) || !docs.TryGetValue(docId, out var doc) || S(t["source_copy_sha256"]) != doc.CopySha)
            { issue("DERIVATIVE_NOT_SERVABLE"); continue; }
            var tsha = S(t["text_sha256"])!;
            if (ServingState.CanonicalSha(tsha) is null) { issue("DERIVATIVE_BAD_HASH"); continue; }
            var path = Path.Combine(gdir, "derived", tsha + ".txt");
            if (!File.Exists(path)) { issue("DERIVATIVE_TEXT_MISSING"); continue; }
            var bytes = File.ReadAllBytes(path);
            if (Sha(bytes) != tsha) { issue("DERIVATIVE_TEXT_HASH_MISMATCH"); continue; }
            var all = Encoding.UTF8.GetString(bytes);
            var spans = PageSpans(all);
            if (spans is null) { issue("DERIVATIVE_MARKERS_MALFORMED"); continue; }
            if (!taken.Add(docId)) { issue("DERIVATIVE_DUPLICATE_IGNORED"); continue; }
            // UTF-8 byte offset of every page body (markers are ASCII, so body boundaries are character boundaries).
            var byteRange = new Dictionary<int, (int start, int len)>(spans.Count);
            int charPos = 0, bytePos = 0;
            foreach (var (n, start, len) in spans.OrderBy(x => x.Start))
            {
                bytePos += Encoding.UTF8.GetByteCount(all.AsSpan(charPos, start - charPos));
                int bl = Encoding.UTF8.GetByteCount(all.AsSpan(start, len));
                byteRange[n] = (bytePos, bl);
                charPos = start + len; bytePos += bl;
            }
            var bodies = spans.ToDictionary(x => x.Page, x => all.Substring(x.Start, x.Length));
            var pages = new List<(PageText, int, int)>();
            var byPage = new Dictionary<int, PageText>();
            foreach (var pg in t["pages"]!.AsArray())
            {
                int n = pg!["page"]!.GetValue<int>();
                if (!bodies.TryGetValue(n, out var body)) continue;
                var p = new PageText(n, body, S(pg["method"]) ?? "pdf_text", pg["low_confidence"]?.GetValue<bool>() ?? false,
                    pg["ocr_mean_confidence"] is JsonValue cv && cv.TryGetValue<double>(out var c) ? c : null);
                // A repeated page entry replaces the earlier one in its original position (the B1 dictionary rule).
                int at = byPage.ContainsKey(n) ? pages.FindIndex(x => x.Item1.Page == n) : -1;
                byPage[n] = p;
                if (at >= 0) pages[at] = (p, byteRange[n].start, byteRange[n].len); else pages.Add((p, byteRange[n].start, byteRange[n].len));
            }
            var passages = new List<Passage>();
            foreach (var ps in t["passages"]!.AsArray())
            {
                int n = ps!["page"]!.GetValue<int>(), cps = ps["char_start"]!.GetValue<int>(), cpe = ps["char_end"]!.GetValue<int>();
                // Contract offsets count Unicode code points (producer and importer are Python); map to UTF-16 indexes.
                if (!byPage.TryGetValue(n, out var body) || !CodePoints.TryMap(body.Text, cps, cpe, out var cs, out var ce))
                { issue("PASSAGE_OUT_OF_RANGE"); continue; }
                var ptext = body.Text[cs..ce];
                if (Sha(ptext) != S(ps["text_sha256"])) { issue("PASSAGE_HASH_MISMATCH"); continue; }
                passages.Add(new Passage(docId, S(ps["passage_id"])!, n, cs, ce, S(ps["paragraph_label"]), ptext));
            }
            yield return new DerivedText(doc, did, tsha, pname, pver, t["quoting_permitted"]?.GetValue<bool>() ?? false, bytes, pages, passages);
        }
    }

    static ProvisionVersion ToVersion(JsonObject v, Dictionary<string, DocumentRecord> bySha)
    {
        var ev = new List<ResolvedEvidence>();
        foreach (var e in v["text_evidence"] as JsonArray ?? new JsonArray())
        {
            var sha = ServingState.CanonicalSha(S(e?["sha256"]));
            int? page = int.TryParse(S(e?["pdf_page"]), out var p) ? p : null;
            string res; string? doc = null;
            if (sha is null) res = "NO_COPY_NAMED";
            else if (!bySha.TryGetValue(sha, out var d)) res = "COPY_NOT_HELD_IN_THIS_INSTALLATION";
            else if (page is null) { res = "PAGE_NOT_STATED"; doc = d.DocId; }
            else if (page < 1 || page > d.PageCount) { res = "PAGE_NOT_IN_COPY"; doc = d.DocId; }
            else { res = "RESOLVED_TO_VERIFIED_COPY"; doc = d.DocId; }
            ev.Add(new ResolvedEvidence(S(e?["role"]) ?? "unknown", sha, doc, res == "RESOLVED_TO_VERIFIED_COPY" ? page : null, S(e?["edition"]), res));
        }
        return new ProvisionVersion(S(v["version_id"]) ?? "", S(v["family"]) ?? "", S(v["provision"]) ?? "", S(v["version_kind"]) ?? "",
            S(v["change_summary"]), S(v["effective_from"]?["status"]), S(v["effective_from"]?["date"]), S(v["effective_from"]?["reported_date"]),
            S(v["effective_to"]?["status"]), S(v["currency"]?["status"]), S(v["determination_state"]) ?? "AUTOMATED_CANDIDATE_NOT_VERIFIED",
            ev, v);
    }

    /// Copies held by activated generations (release_sequence at or below the ACTIVE one), as importer.held_copies(),
    /// keyed by (sha, doc_id), with the publication value each copy had in the generation that held it.
    static Dictionary<string, HeldCopy> LoadHeldCopies(string siteRoot, JsonObject active, Vault vault, IReadOnlySet<string>? deniedDocs = null)
    {
        var held = new Dictionary<string, HeldCopy>();
        long activeSeq = active["release_sequence"]?.GetValue<long>() ?? 0;
        // C16 (SG-1, consumer I7): a copy the ACTIVE generation governs and does not serve (held, withdrawn, quarantined,
        // or a v1 copy not independently established) is never held from an earlier generation either.
        var denied = new HashSet<string>(StringComparer.Ordinal);
        foreach (var k in active["c16"]?["denied"] as JsonArray ?? new JsonArray())
            if (k is JsonArray pair && pair.Count == 2) denied.Add(S(pair[1]) + "|" + S(pair[0]));
        var gens = new List<(long seq, string id, JsonObject g)>();
        foreach (var dir in Directory.EnumerateDirectories(Path.Combine(siteRoot, "generations")))
        {
            var name = Path.GetFileName(dir);
            if (name.StartsWith('.')) continue;
            var f = Path.Combine(dir, "generation.json");
            if (!File.Exists(f)) continue;
            var g = JsonNode.Parse(File.ReadAllText(f))!.AsObject();
            long seq = g["release_sequence"]?.GetValue<long>() ?? 0;
            if (seq <= activeSeq) gens.Add((seq, name, g));
        }
        foreach (var (_, id, g) in gens.OrderBy(x => x.seq))
        {
            var published = new HashSet<string>();
            foreach (var d in Jsonl(Path.Combine(siteRoot, "generations", id, "records", "documents.jsonl")))
                if (S(d["status_axes"]?["publication"]?["value"]) == "PUBLISHED" && S(d["restriction"]?["eligibility"]) == "ELIGIBLE_ALL_USERS")
                    published.Add(S(d["source_copy"]?["sha256"]) + "|" + S(d["doc_id"]));
            foreach (var (_, v) in g["item_document"]?["documents"]?.AsObject() ?? new JsonObject())
            {
                var docId = S(v![0])!; var sha = S(v[1])!;
                var key = sha + "|" + docId;
                if (held.ContainsKey(key) || denied.Contains(key) || (deniedDocs?.Contains(docId) ?? false)) continue;
                int pc = g["page_counts"]?[sha]?.GetValue<int>() ?? 0;
                long len = File.Exists(vault.PathFor(sha)) ? new FileInfo(vault.PathFor(sha)).Length : 0;
                held[key] = new HeldCopy(sha, docId, pc, S(g["release_id"]) ?? id, id, len, published.Contains(key));
            }
        }
        return held;
    }
}
