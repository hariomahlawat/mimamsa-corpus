// V3 integration item 7 (scaffolding only; NOT wired into serving). The application's view of the Manual of Military
// Law (MIML) layer: rendition ids, hashes and locators ONLY. Design:
// docs/architecture/V3_APP_INTEGRATION_RESEARCH_STORE_AND_MIML.md.
//
//   * MimlLocator has no field that can hold wording (no text, snippet, quote, heading or excerpt). A test pins the
//     exact property set; adding a field fails it.
//   * The loader maps an allowlisted set of fields from the committed C4 rendition records
//     (legal_knowledge/audit_work/V3-C4/MIML_ADMITTED_RENDITION_RECORDS.json) and drops everything else. It refuses a
//     record that carries a wording-shaped key anywhere, a record whose authority is raised above the C4 defaults, and
//     any over-long string (a tripwire for copied text). Refusal messages carry codes and id prefixes, never values.
//   * The app never reads MIML text. MimlTextGate mirrors tools/legal_audit/miml_store.py may_read_text (the single
//     access-checked path read_text(rendition, role, purpose)) so a surface can refuse early; the parity is pinned by
//     the shared truth table app/b1/tests/Mimamsa.Tests/fixtures/miml_access_matrix.v1.json, checked by both the C#
//     and the Python test suites. Under LOCATOR_ONLY no DISPLAY or LOCAL_MODEL_CONTEXT read is allowed for any role.
//   * OFF by default (MimlLocatorOptions.Enabled).
using System.Text.Json;

namespace Mimamsa.Core.Research;

public sealed class MimlRecordRefused(string code, string detail) : Exception($"{code}: {detail}")
{
    public string Code { get; } = code;
}

public sealed record MimlLocatorOptions(bool Enabled, string? RecordsPath)
{
    public const string EnabledKey = "Mimamsa:Miml:Locators:Enabled";
    public const string PathKey = "Mimamsa:Miml:Locators:RecordsPath";
    public static readonly MimlLocatorOptions Off = new(false, null);
    public static MimlLocatorOptions From(Func<string, string?> get) =>
        string.Equals(get(EnabledKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase) ? new(true, get(PathKey)) : Off;
}

/// Locator-only published view of one manual rendition. Deliberately carries no wording and no filename.
public sealed record MimlLocator(
    string RenditionId,          // mml-rend-<12 hex>
    string WorkId,               // mml-work-...
    string Format,               // PDF | DOC
    string SourceSha256,         // sha256 of the original bytes
    string? DerivedSha256,       // sha256 of the derived text rendition, if admitted (the text itself never leaves the private store)
    int? Pages,
    int? Lines,
    string PublicationMode,      // LOCATOR_ONLY | TEXT_ADMIN | TEXT_ALL_USERS | WITHDRAWN (as recorded; the app still reads no text)
    string DocumentAuthority)    // always UNVERIFIED_MANUAL
{
    public const string AuthorityMarker = "UNVERIFIED_MANUAL_NOT_A_SOURCE_OF_LAW";
    public const string Label = "Manual of Military Law (unverified edition): locator only";
    /// A manual can never support a statement of law (C4 schema `may_support_statement_of_law: false`).
    public bool MaySupportStatementOfLaw => false;
}

/// A unit-level hit (for the future separate manual index, M4): rendition id, a locator and an optional hash of the
/// occurrence's text. The locator admits no spaces, so it cannot carry a sentence; it is never a snippet.
public sealed record MimlUnitLocator
{
    static readonly System.Text.RegularExpressions.Regex LocatorShape = new("^[A-Za-z0-9:._#/-]{1,64}$");
    public string RenditionId { get; }
    public string Locator { get; }
    public string? OccurrenceTextSha256 { get; }

    MimlUnitLocator(string renditionId, string locator, string? occurrenceTextSha256)
    { RenditionId = renditionId; Locator = locator; OccurrenceTextSha256 = occurrenceTextSha256; }

    public static MimlUnitLocator Create(string renditionId, string locator, string? occurrenceTextSha256)
    {
        if (!System.Text.RegularExpressions.Regex.IsMatch(renditionId, "^mml-rend-[0-9a-f]{12}$")) throw new MimlRecordRefused("RENDITION_ID", "unit locator");
        if (!LocatorShape.IsMatch(locator)) throw new MimlRecordRefused("LOCATOR_SHAPE", "unit locator");
        if (occurrenceTextSha256 is not null && !(occurrenceTextSha256.Length == 64 && occurrenceTextSha256.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f')))
            throw new MimlRecordRefused("OCCURRENCE_SHA", "unit locator");
        return new(renditionId, locator, occurrenceTextSha256);
    }
}

public enum MimlRole { ADMIN, USER }
public enum MimlPurpose { LOCAL_BUILD, DISPLAY, LOCAL_MODEL_CONTEXT }

public static class MimlTextGate
{
    public static readonly string[] Publications = ["LOCATOR_ONLY", "TEXT_ADMIN", "TEXT_ALL_USERS", "WITHDRAWN"];

    /// Exactly the two app roles; anything else is refused (no third role, no default).
    public static MimlRole? RoleOf(string principalRole) => principalRole switch { "Admin" => MimlRole.ADMIN, "User" => MimlRole.USER, _ => null };

    /// Pure mirror of miml_store.may_read_text. Returns (allowed, reason code). Reason codes carry no content.
    /// An unknown publication value fails closed.
    public static (bool Allowed, string Reason) Decide(MimlRole role, MimlPurpose purpose, string publication)
    {
        if (Array.IndexOf(Publications, publication) < 0) return (false, "UNKNOWN_PUBLICATION");
        if (publication == "WITHDRAWN") return (false, "WITHDRAWN");
        if (purpose == MimlPurpose.LOCAL_BUILD) return role == MimlRole.ADMIN ? (true, "OK_LOCAL_BUILD") : (false, "BUILD_REQUIRES_ADMIN");
        if (publication == "LOCATOR_ONLY") return (false, "LOCATOR_ONLY");
        if (publication == "TEXT_ADMIN") return role == MimlRole.ADMIN ? (true, "OK_TEXT_ADMIN") : (false, "TEXT_ADMIN_ONLY");
        return (true, "OK_TEXT_ALL_USERS");
    }

    /// What the web app may do in this phase: LOCAL_BUILD is a private Admin job outside the serving process, and the
    /// serving process has no text path at all. So the app-side answer is always "no", whatever the gate says,
    /// until the owner's access decisions (directive §12) and a reviewed text path exist.
    public static (bool Allowed, string Reason) ServingDecision(MimlRole role, MimlPurpose purpose, string publication)
    {
        var (ok, reason) = Decide(role, purpose, publication);
        return ok ? (false, "APP_TEXT_PATH_NOT_ENABLED") : (false, reason);
    }
}

public static class MimlLocatorLoader
{
    const int MaxBytes = 4 << 20;
    const int MaxString = 200;   // the C4 ledger refuses strings over 200 characters; do the same
    static readonly string[] WordingKeys = ["text", "snippet", "quote", "quotation", "excerpt", "content", "wording", "passage", "body", "heading", "context"];

    public static IReadOnlyList<MimlLocator>? LoadIfEnabled(MimlLocatorOptions o)
    {
        if (!o.Enabled) return null;
        if (string.IsNullOrWhiteSpace(o.RecordsPath)) throw new MimlRecordRefused("CONFIG_INCOMPLETE", "enabled without a records path");
        return Load(File.ReadAllBytes(o.RecordsPath));
    }

    public static IReadOnlyList<MimlLocator> Load(byte[] json)
    {
        if (json.Length == 0 || json.Length > MaxBytes) throw new MimlRecordRefused("SIZE", "file empty or too large");
        using var doc = JsonDocument.Parse(json);
        if (doc.RootElement.ValueKind != JsonValueKind.Array) throw new MimlRecordRefused("TYPE", "expected an array of rendition records");
        var o = new List<MimlLocator>(); var seen = new HashSet<string>(StringComparer.Ordinal);
        int i = 0;
        foreach (var r in doc.RootElement.EnumerateArray())
        {
            i++;
            Tripwire(r, $"record {i}");
            var loc = Map(r, i);
            if (!seen.Add(loc.RenditionId)) throw new MimlRecordRefused("DUPLICATE", $"record {i}");
            o.Add(loc);
        }
        return o;
    }

    static MimlLocator Map(JsonElement r, int i)
    {
        string w = $"record {i}";
        if (S(r, "record_kind", w) != "manual_rendition") throw new MimlRecordRefused("KIND", w);
        if (!S(r, "schema_version", w).StartsWith("miml-1.", StringComparison.Ordinal)) throw new MimlRecordRefused("SCHEMA_VERSION", w);
        var id = S(r, "rendition_id", w);
        if (!System.Text.RegularExpressions.Regex.IsMatch(id, "^mml-rend-[0-9a-f]{12}$")) throw new MimlRecordRefused("RENDITION_ID", w);
        var work = S(r, "work_id", w);
        if (!work.StartsWith("mml-work-", StringComparison.Ordinal)) throw new MimlRecordRefused("WORK_ID", w);
        var fmt = S(r, "format", w);
        if (fmt is not ("PDF" or "DOC")) throw new MimlRecordRefused("FORMAT", w);
        var src = O(r, "source", w);
        var sha = S(src, "sha256", w);
        if (!IsSha(sha) || !id.EndsWith(sha[..12], StringComparison.Ordinal)) throw new MimlRecordRefused("SOURCE_SHA", w);
        string? derived = null;
        if (r.TryGetProperty("derived", out var d) && d.ValueKind == JsonValueKind.Object)
        {
            derived = d.TryGetProperty("derived_sha256", out var ds) && ds.ValueKind == JsonValueKind.String ? ds.GetString() : null;
            if (derived is not null && !IsSha(derived)) throw new MimlRecordRefused("DERIVED_SHA", w);
        }
        var auth = O(r, "authority", w);
        if (S(auth, "document_authority", w) != "UNVERIFIED_MANUAL") throw new MimlRecordRefused("AUTHORITY_RAISED", w);
        if (!auth.TryGetProperty("may_support_statement_of_law", out var ms) || ms.ValueKind != JsonValueKind.False) throw new MimlRecordRefused("AUTHORITY_RAISED", w);
        if (S(auth, "legal_review", w) != "NONE") throw new MimlRecordRefused("AUTHORITY_RAISED", w);
        var pub = O(r, "publication", w);
        var mode = S(pub, "mode", w);
        if (Array.IndexOf(MimlTextGate.Publications, mode) < 0) throw new MimlRecordRefused("PUBLICATION", w);
        if (mode is "TEXT_ADMIN" or "TEXT_ALL_USERS" && !(pub.TryGetProperty("decision_ref", out var dr) && dr.ValueKind == JsonValueKind.String))
            throw new MimlRecordRefused("PUBLICATION_WITHOUT_DECISION", w);
        return new MimlLocator(id, work, fmt, sha, derived, N(r, "pages"), N(r, "lines"), mode, "UNVERIFIED_MANUAL");
    }

    /// Refuses wording-shaped keys anywhere in the record, and any string longer than the ledger limit.
    static void Tripwire(JsonElement e, string w)
    {
        switch (e.ValueKind)
        {
            case JsonValueKind.Object:
                foreach (var p in e.EnumerateObject())
                {
                    var k = p.Name.ToLowerInvariant();
                    if (WordingKeys.Any(x => k == x || k.EndsWith("_" + x, StringComparison.Ordinal) || k.StartsWith(x + "_", StringComparison.Ordinal)))
                        throw new MimlRecordRefused("WORDING_FIELD", w);
                    Tripwire(p.Value, w);
                }
                break;
            case JsonValueKind.Array:
                foreach (var x in e.EnumerateArray()) Tripwire(x, w);
                break;
            case JsonValueKind.String:
                if (e.GetString()!.Length > MaxString) throw new MimlRecordRefused("STRING_TOO_LONG", w);
                break;
        }
    }

    static bool IsSha(string? s) => s is { Length: 64 } && s.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f');
    static JsonElement O(JsonElement e, string k, string w) =>
        e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Object ? v : throw new MimlRecordRefused("MISSING", w);
    static string S(JsonElement e, string k, string w) =>
        e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String && v.GetString() is { Length: > 0 } s ? s : throw new MimlRecordRefused("MISSING", w);
    static int? N(JsonElement e, string k) => e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetInt32() : null;
}
