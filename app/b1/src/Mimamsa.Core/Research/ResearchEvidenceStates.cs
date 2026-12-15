// V3 integration item 7 (scaffolding only; NOT wired into serving). Read-only loader for the committed C2 research
// output `legal_knowledge/audit_work/V3-C2/outputs/PROVISION_EVIDENCE_STATES.v1.jsonl` (schema evidence_state.v1),
// and its binding to served corpus copies by doc_id and sha256. Design:
// docs/architecture/V3_APP_INTEGRATION_RESEARCH_STORE_AND_MIML.md.
//
// Rules this file enforces:
//   * OFF by default. ResearchEvidenceOptions.Enabled is false unless the switch is explicitly "true"; when OFF the
//     loader is never called and nothing is read.
//   * The input file is pinned: its SHA-256 must equal the configured value or the whole load is refused.
//   * Strict reading: unknown keys, unknown enum values, a broken C2 invariant or a duplicate provision rejects the
//     WHOLE file (fail closed; nothing partial is served).
//   * A record surfaces only when bound: the binding manifest names the exact served copy (doc_id + copy sha256) the
//     research state was derived against, and that copy is the one currently visible. Otherwise nothing is returned.
//   * Research states are research leads. They map only to CANDIDATE or INSUFFICIENT_INFORMATION, never ESTABLISHED,
//     and carry a fixed "not legal authority" marker. Nothing here reads or writes AUTH-LEDGER (it stays at v0).
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Mimamsa.Core.Reasoning;

namespace Mimamsa.Core.Research;

public sealed class ResearchStoreRejected(string code, string detail) : Exception($"{code}: {detail}")
{
    public string Code { get; } = code;
}

/// Feature switch and pins. Every value defaults to OFF / absent.
public sealed record ResearchEvidenceOptions(bool Enabled, string? EvidenceStatesPath, string? EvidenceStatesSha256, string? BindingPath)
{
    public const string EnabledKey = "Mimamsa:Research:EvidenceStates:Enabled";
    public const string PathKey = "Mimamsa:Research:EvidenceStates:Path";
    public const string ShaKey = "Mimamsa:Research:EvidenceStates:Sha256";
    public const string BindingKey = "Mimamsa:Research:EvidenceStates:BindingPath";
    public static readonly ResearchEvidenceOptions Off = new(false, null, null, null);

    /// Reads from any key/value source (IConfiguration indexer in the web host). Only the literal "true" (any case)
    /// turns it on; a missing, empty or malformed value is OFF.
    public static ResearchEvidenceOptions From(Func<string, string?> get) =>
        string.Equals(get(EnabledKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase)
            ? new(true, get(PathKey), get(ShaKey), get(BindingKey))
            : Off;
}

public sealed record SourceAuthenticity(string DocumentAuthority, string CarrierProvenance, string CopyFidelity, string AmendmentChainStatus, string Basis);
public sealed record JudgmentSearch(string State, int? FilesMentioning, string SearchBasis);

public sealed record ProvisionEvidenceState(
    string InstrumentId, string Provision,
    string Instrument, string Record, string Temporal, SourceAuthenticity SourceAuthenticity, string Verification,
    string Issue, string IssueBasis, string Review, string LegalReview, string Manual, string PartOne, JudgmentSearch Judgments,
    IReadOnlyList<string> IssueRefs, string DisplayState, string DisplayLabel, IReadOnlyList<string> Qualifiers,
    string RulesVersion, string DerivationInput);

public enum ResearchBinding { BOUND, NO_BINDING, COPY_MISMATCH }

/// What a surface may show. `Authority` is a constant: these are research leads, never legal authority.
public sealed record ResearchEvidenceView(ResearchBinding Binding, string DocId, string? CopySha256, ProvisionEvidenceState? State, EvidenceState MappedState)
{
    public const string AuthorityMarker = "RESEARCH_LEAD_NOT_LEGAL_AUTHORITY";
    public const string Label = "Research candidate, not legally validated";
    public string Authority => AuthorityMarker;
}

public static class ResearchEvidenceVocabulary
{
    public const string SchemaVersion = "evidence_state.v1";
    public const string RulesVersion = "display-rules.v1";
    public const string BindingSchemaVersion = "research_binding.v1";
    public const string LegalReviewFixed = "NOT_AVAILABLE_NO_LEGAL_REVIEWER_APPOINTED";
    public const string NotVerifiable = "NOT_VERIFIABLE_RECORD_MISSING";

    public static readonly HashSet<string> Instrument = ["INSTRUMENT_HELD_SPLIT", "INSTRUMENT_HELD_UNSPLIT", "INSTRUMENT_NOT_HELD"];
    public static readonly HashSet<string> Record = ["RECORD_HELD", "RECORD_MISSING", "PROVISION_OMITTED_OR_REPEALED"];
    public static readonly HashSet<string> Temporal = ["VERSION_HISTORY_ON_RECORD", "VERSION_UNRESOLVED", NotVerifiable];
    public static readonly HashSet<string> Verification = ["RECORD_TEXT_NOT_CHECKED_AGAINST_ISSUED", "RECORD_TEXT_CHECKED_AGAINST_ISSUED", NotVerifiable];
    public static readonly HashSet<string> Issue = ["P1_CONFLICT_RECORDED", "ISSUE_RECORDED", "NONE_RECORDED"];
    public static readonly HashSet<string> IssueBasis = ["COMPARED_WITH_HELD_RECORD", NotVerifiable];
    public static readonly HashSet<string> Review = ["NOT_REVIEWED", "RESEARCH_AUDIT_RECORDED", "MODEL_REVIEW_ONLY"];
    public static readonly HashSet<string> Manual = ["ANNOTATED_WITH_NOTES", "REPRODUCED_NO_NOTES", "NOT_LOCATED", "NOT_PROFILED"];
    public static readonly HashSet<string> PartOne = ["CITED_IN_PART_I", "NOT_CITED"];
    public static readonly HashSet<string> JudgmentState = ["MENTIONS_FOUND", "SEARCHED_NONE_FOUND", "NOT_SEARCHED"];
    public static readonly HashSet<string> DocumentAuthority = ["ENACTED_OR_NOTIFIED_PRIMARY", "OFFICIAL_JUDICIAL_DECISION", "GOVERNMENT_COMPILATION", "GOVERNMENT_ISSUED_MANUAL", "UNVERIFIED_MANUAL", "THIRD_PARTY_COMMENTARY", "UNKNOWN"];
    public static readonly HashSet<string> CarrierProvenance = ["ISSUING_AUTHORITY", "GOVERNMENT_HOSTED_COPY", "THIRD_PARTY_ARCHIVAL_FACSIMILE", "USER_SUPPLIED", "THIRD_PARTY_TRANSCRIPTION", "UNKNOWN"];
    public static readonly HashSet<string> CopyFidelity = ["NOT_CHECKED", "HASH_ONLY", "PAGE_IMAGE_CHECKED", "CUSTODIAN_AUTHENTICATED"];
    public static readonly HashSet<string> AmendmentChain = ["NOT_CHECKED", "PARTIAL", "CHECKED_FOR_RELEVANT_PERIOD", "NOT_APPLICABLE"];
    public static readonly HashSet<string> DisplayState = ["HISTORICAL_PROVISION_OMITTED", "BLOCKED_RECORDED_CONFLICT", "QUALIFIED_RECORDED_ISSUE", NotVerifiable, "UNVERIFIED_NO_ISSUE_RECORDED"];
    public static readonly HashSet<string> Qualifier = ["RECORD_MISSING_NOT_VERIFIABLE", "VERSION_UNRESOLVED", "INSTRUMENT_NOT_HELD", "AMENDMENT_CHAIN_NOT_CHECKED", "NOT_LEGALLY_REVIEWED", "JUDGMENT_SEARCH_LOWER_BOUND"];

    /// The only mapping into the app's evidence states. There is deliberately no path to ESTABLISHED.
    public static EvidenceState Map(string displayState) => displayState switch
    {
        NotVerifiable or "BLOCKED_RECORDED_CONFLICT" => EvidenceState.INSUFFICIENT_INFORMATION,
        "HISTORICAL_PROVISION_OMITTED" or "QUALIFIED_RECORDED_ISSUE" or "UNVERIFIED_NO_ISSUE_RECORDED" => EvidenceState.CANDIDATE,
        _ => throw new ResearchStoreRejected("UNKNOWN_DISPLAY_STATE", "display state outside display-rules.v1"),
    };
}

/// The loaded, validated, immutable set. Holds no document text; only named states, ids and short basis strings.
public sealed class ResearchEvidenceSet
{
    readonly Dictionary<(string, string), ProvisionEvidenceState> _byKey;
    readonly Dictionary<string, string> _bindings;   // instrument_id (doc_id) -> copy sha256 the states were derived against
    public string FileSha256 { get; }
    public int Count => _byKey.Count;
    public IReadOnlyCollection<string> BoundDocIds => _bindings.Keys;

    internal ResearchEvidenceSet(string fileSha, Dictionary<(string, string), ProvisionEvidenceState> byKey, Dictionary<string, string> bindings)
    { FileSha256 = fileSha; _byKey = byKey; _bindings = bindings; }

    public IEnumerable<ProvisionEvidenceState> All => _byKey.Values;

    /// `visibleCopySha(docId)` must be the single eligibility decision (AppServices.VisibleDocument(docId)?.CopySha):
    /// null when the document is withdrawn, restricted, unpublished or excluded. Then nothing is returned at all, not
    /// even that a research record exists.
    public ResearchEvidenceView? Lookup(string docId, string provision, Func<string, string?> visibleCopySha)
    {
        var served = visibleCopySha(docId);
        if (served is null) return null;
        if (!_byKey.TryGetValue((docId, provision), out var st)) return null;
        if (!_bindings.TryGetValue(docId, out var bound))
            return new(ResearchBinding.NO_BINDING, docId, served, null, EvidenceState.INSUFFICIENT_INFORMATION);
        if (!string.Equals(bound, served, StringComparison.Ordinal))
            return new(ResearchBinding.COPY_MISMATCH, docId, served, null, EvidenceState.INSUFFICIENT_INFORMATION);
        return new(ResearchBinding.BOUND, docId, served, st, ResearchEvidenceVocabulary.Map(st.DisplayState));
    }
}

public static class ResearchEvidenceLoader
{
    const int MaxBytes = 16 << 20;
    const int MaxString = 600;   // basis strings are short; anything longer is refused as a tripwire for copied text

    public static string Sha256Hex(byte[] b) => Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
    static bool IsSha(string? s) => s is { Length: 64 } && s.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f');

    /// Loads from disk only when enabled; returns null when the switch is OFF (nothing is opened).
    public static ResearchEvidenceSet? LoadIfEnabled(ResearchEvidenceOptions o)
    {
        if (!o.Enabled) return null;
        if (string.IsNullOrWhiteSpace(o.EvidenceStatesPath) || !IsSha(o.EvidenceStatesSha256))
            throw new ResearchStoreRejected("CONFIG_INCOMPLETE", "enabled without a path and a pinned sha256");
        var bytes = File.ReadAllBytes(o.EvidenceStatesPath);
        var binding = string.IsNullOrWhiteSpace(o.BindingPath) ? null : File.ReadAllBytes(o.BindingPath);
        return Load(bytes, o.EvidenceStatesSha256!, binding);
    }

    public static ResearchEvidenceSet Load(byte[] jsonl, string expectedSha256, byte[]? bindingJson)
    {
        if (jsonl.Length == 0 || jsonl.Length > MaxBytes) throw new ResearchStoreRejected("SIZE", "file empty or too large");
        var sha = Sha256Hex(jsonl);
        if (!IsSha(expectedSha256) || sha != expectedSha256) throw new ResearchStoreRejected("SHA256_MISMATCH", "file does not match its pin");
        var text = new UTF8Encoding(false, true).GetString(jsonl);
        var map = new Dictionary<(string, string), ProvisionEvidenceState>();
        int line = 0;
        foreach (var raw in text.Split('\n'))
        {
            line++;
            if (raw.Length == 0) continue;
            ProvisionEvidenceState rec;
            try
            {
                using var doc = JsonDocument.Parse(raw);
                rec = Record(doc.RootElement);
            }
            catch (JsonException) { throw new ResearchStoreRejected("JSON", $"line {line} is not valid JSON"); }
            catch (ResearchStoreRejected e) { throw new ResearchStoreRejected(e.Code, $"line {line}: {e.Message}"); }
            if (!map.TryAdd((rec.InstrumentId, rec.Provision), rec)) throw new ResearchStoreRejected("DUPLICATE", $"line {line}: duplicate provision");
        }
        if (map.Count == 0) throw new ResearchStoreRejected("EMPTY", "no records");
        return new ResearchEvidenceSet(sha, map, bindingJson is null ? new() : Bindings(bindingJson, sha));
    }

    static Dictionary<string, string> Bindings(byte[] json, string fileSha)
    {
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        Keys(r, "binding", "schema_version", "evidence_states_sha256", "bindings");
        if (Str(r, "schema_version") != ResearchEvidenceVocabulary.BindingSchemaVersion) throw new ResearchStoreRejected("BINDING_SCHEMA", "unknown binding schema");
        if (Str(r, "evidence_states_sha256") != fileSha) throw new ResearchStoreRejected("BINDING_FOR_OTHER_FILE", "binding names a different evidence-state file");
        var o = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var b in Arr(r, "bindings"))
        {
            Keys(b, "binding entry", "instrument_id", "copy_sha256");
            var id = Str(b, "instrument_id"); var cs = Str(b, "copy_sha256");
            if (!IsSha(cs)) throw new ResearchStoreRejected("BINDING_SHA", "copy_sha256 is not a lowercase sha256");
            if (!o.TryAdd(id, cs)) throw new ResearchStoreRejected("BINDING_DUPLICATE", "instrument bound twice");
        }
        return o;
    }

    static ProvisionEvidenceState Record(JsonElement r)
    {
        Keys(r, "record", "schema_version", "provision", "instrument_id", "axes", "display", "derivation", "issue_refs");
        if (Str(r, "schema_version") != ResearchEvidenceVocabulary.SchemaVersion) throw new ResearchStoreRejected("SCHEMA_VERSION", "not evidence_state.v1");
        var prov = Str(r, "provision");
        if (!System.Text.RegularExpressions.Regex.IsMatch(prov, "^[sr]\\.[0-9]+[A-Z]*$")) throw new ResearchStoreRejected("PROVISION", "bad provision id");
        var inst = Str(r, "instrument_id");
        var a = Obj(r, "axes");
        Keys(a, "axes", "instrument", "record", "temporal", "source_authenticity", "verification", "issue", "issue_basis", "review", "legal_review", "manual", "part_one", "judgments");
        var sa = Obj(a, "source_authenticity");
        Keys(sa, "source_authenticity", "document_authority", "carrier_provenance", "copy_fidelity", "amendment_chain_status", "basis");
        var j = Obj(a, "judgments");
        Keys(j, "judgments", "state", "files_mentioning", "search_basis");
        var d = Obj(r, "display");
        Keys(d, "display", "state", "label", "qualifiers");
        var dv = Obj(r, "derivation");
        Keys(dv, "derivation", "rules_version", "input");
        int? files = j.TryGetProperty("files_mentioning", out var fm) && fm.ValueKind == JsonValueKind.Number ? fm.GetInt32()
            : fm.ValueKind == JsonValueKind.Null ? null : throw new ResearchStoreRejected("TYPE", "files_mentioning");
        if (files < 0) throw new ResearchStoreRejected("TYPE", "files_mentioning negative");
        var quals = Arr(d, "qualifiers").Select(q => q.GetString() ?? "").ToList();
        var refs = r.TryGetProperty("issue_refs", out _) ? Arr(r, "issue_refs").Select(q => Short(q.GetString() ?? "")).ToList() : new List<string>();

        var s = new ProvisionEvidenceState(inst, prov,
            Enum(a, "instrument", ResearchEvidenceVocabulary.Instrument), Enum(a, "record", ResearchEvidenceVocabulary.Record),
            Enum(a, "temporal", ResearchEvidenceVocabulary.Temporal),
            new SourceAuthenticity(Enum(sa, "document_authority", ResearchEvidenceVocabulary.DocumentAuthority),
                Enum(sa, "carrier_provenance", ResearchEvidenceVocabulary.CarrierProvenance), Enum(sa, "copy_fidelity", ResearchEvidenceVocabulary.CopyFidelity),
                Enum(sa, "amendment_chain_status", ResearchEvidenceVocabulary.AmendmentChain), Str(sa, "basis")),
            Enum(a, "verification", ResearchEvidenceVocabulary.Verification), Enum(a, "issue", ResearchEvidenceVocabulary.Issue),
            Enum(a, "issue_basis", ResearchEvidenceVocabulary.IssueBasis), Enum(a, "review", ResearchEvidenceVocabulary.Review),
            Str(a, "legal_review"), Enum(a, "manual", ResearchEvidenceVocabulary.Manual), Enum(a, "part_one", ResearchEvidenceVocabulary.PartOne),
            new JudgmentSearch(Enum(j, "state", ResearchEvidenceVocabulary.JudgmentState), files, Str(j, "search_basis")),
            refs, Enum(d, "state", ResearchEvidenceVocabulary.DisplayState), Str(d, "label"), quals,
            Str(dv, "rules_version"), Str(dv, "input"));
        Invariants(s);
        return s;
    }

    /// The schema's allOf rules, re-checked in the app (a file that breaks them is not served).
    internal static void Invariants(ProvisionEvidenceState s)
    {
        const string nv = ResearchEvidenceVocabulary.NotVerifiable;
        void Fail(string why) => throw new ResearchStoreRejected("INVARIANT", why);
        if (s.LegalReview != ResearchEvidenceVocabulary.LegalReviewFixed) Fail("legal_review must be the fixed v1 value");
        if (s.RulesVersion != ResearchEvidenceVocabulary.RulesVersion) Fail("unknown display rules version");
        if (s.Qualifiers.Count != s.Qualifiers.Distinct().Count() || s.Qualifiers.Any(q => !ResearchEvidenceVocabulary.Qualifier.Contains(q))) Fail("qualifiers");
        if (!s.Qualifiers.Contains("NOT_LEGALLY_REVIEWED")) Fail("every record must carry NOT_LEGALLY_REVIEWED");
        if (s.Record == "RECORD_MISSING")
        {
            if (s.Temporal != nv || s.IssueBasis != nv || s.Verification != nv) Fail("missing record must be not verifiable on every record axis");
            if (s.DisplayState == "UNVERIFIED_NO_ISSUE_RECORDED") Fail("missing record can never display 'no issue'");
            if (!s.Qualifiers.Contains("RECORD_MISSING_NOT_VERIFIABLE")) Fail("missing record must carry its qualifier");
            if (s.Issue == "NONE_RECORDED" && s.DisplayState != nv) Fail("missing record with no issue must display NOT_VERIFIABLE_RECORD_MISSING");
        }
        else
        {
            if (s.Temporal == nv || s.IssueBasis != "COMPARED_WITH_HELD_RECORD" || s.Verification == nv) Fail("not-verifiable value without a missing record");
        }
        if (s.DisplayState == "UNVERIFIED_NO_ISSUE_RECORDED" && (s.Record != "RECORD_HELD" || s.Issue != "NONE_RECORDED")) Fail("'no issue' needs a held record and no recorded issue");
    }

    static void Keys(JsonElement e, string where, params string[] allowed)
    {
        if (e.ValueKind != JsonValueKind.Object) throw new ResearchStoreRejected("TYPE", where + " is not an object");
        foreach (var p in e.EnumerateObject())
            if (Array.IndexOf(allowed, p.Name) < 0) throw new ResearchStoreRejected("UNKNOWN_FIELD", $"{where} has a field outside the schema");
    }
    static JsonElement Obj(JsonElement e, string k) =>
        e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Object ? v : throw new ResearchStoreRejected("MISSING", k);
    static JsonElement.ArrayEnumerator Arr(JsonElement e, string k) =>
        e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Array ? v.EnumerateArray() : throw new ResearchStoreRejected("MISSING", k);
    static string Str(JsonElement e, string k) =>
        e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String && v.GetString() is { Length: > 0 } s ? Short(s) : throw new ResearchStoreRejected("MISSING", k);
    static string Short(string s) => s.Length <= MaxString ? s : throw new ResearchStoreRejected("STRING_TOO_LONG", "a field exceeds the length limit");
    static string Enum(JsonElement e, string k, HashSet<string> allowed) =>
        Str(e, k) is var s && allowed.Contains(s) ? s : throw new ResearchStoreRejected("UNKNOWN_VALUE", k);
}
