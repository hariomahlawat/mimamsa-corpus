// R1.1 owner policy (17 Dec 2026): "Quotation by default, restriction by demonstrated exception, and transparency of source
// and authority throughout." A source-pinned register applied to a loaded generation (development instance only until it
// is bound into the signed release; see docs/release/R11_SIGNED_MEANING_VECTORS_PROPOSAL.md for the binding pattern):
//
//   document authorisations: an exact copy (doc_id + sha256) whose completeness is not established is quoted, with a
//   compact "completeness not verified" indicator, under a recorded basis. It lifts ONLY the not-established restriction:
//   a copy incomplete or damaged at source, OCR text, an unbound derivative, a permission conflict and an access marking
//   all still refuse quotation, and nothing about the whole work is inferred from the copy (WholeWorkInferencePermitted
//   still needs established completeness). An entry for another copy of the same doc_id applies to nothing.
//
//   page restrictions: an exact page of an exact copy with a demonstrated defect (for example numbers that differ from the
//   page image, or a negation missing against the Gazette) is not offered as a quotation; the page stays searchable and
//   openable, with the reason, so the reader goes to the original page.
//
// The register file is pinned by SHA-256; a file that does not hash to the pin, or is not well formed, refuses start-up.
using System.Security.Cryptography;
using System.Text.Json.Nodes;

namespace Mimamsa.Core.Generation;

public sealed record PageRestriction(string Reason, string Evidence);

public sealed class QuotationPolicy
{
    public const string Format = "mimamsa-quotation-policy/1";
    /// Bases a document authorisation may record (each names the owner decision it rests on).
    public static readonly IReadOnlySet<string> Bases = new HashSet<string>(StringComparer.Ordinal)
    {
        "OWNER_2026-12-17_ARMY_RULES_CONDITIONAL_QUOTATION",
        "OWNER_2026-12-17_QUOTATION_BY_DEFAULT_NO_DEMONSTRATED_DEFECT",
    };
    public static readonly IReadOnlySet<string> Reasons = new HashSet<string>(StringComparer.Ordinal)
    {
        "NUMBERS_DIFFER_FROM_PAGE_IMAGE", "WORDING_DIFFERS_FROM_GAZETTE", "TEXT_DIFFERS_FROM_PAGE_IMAGE", "TABLE_STRUCTURE_LOST",
    };

    public sealed record DocEntry(string DocId, string Sha256, string Basis);
    public sealed record PageEntry(string DocId, string Sha256, int Page, string Reason, string Evidence);

    public string Sha256 { get; }
    public IReadOnlyList<DocEntry> Documents { get; }
    public IReadOnlyList<PageEntry> Pages { get; }

    QuotationPolicy(string sha, List<DocEntry> docs, List<PageEntry> pages) { Sha256 = sha; Documents = docs; Pages = pages; }

    public static QuotationPolicy Load(string path, string expectedSha256)
    {
        var bytes = File.ReadAllBytes(path);
        var sha = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        if (!string.Equals(sha, expectedSha256?.Trim(), StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"QUOTATION_POLICY_PIN: {Path.GetFileName(path)} hashes to {sha}, not the pinned value");
        return Parse(bytes, sha);
    }

    public static QuotationPolicy Parse(byte[] bytes, string sha)
    {
        static InvalidOperationException Bad(string m) => new("QUOTATION_POLICY_INVALID: " + m);
        var root = JsonNode.Parse(bytes) as JsonObject ?? throw Bad("not an object");
        if (root["format"]?.GetValue<string>() != Format) throw Bad("format must be " + Format);
        if (root["owner_decision"]?.GetValue<string>() is not { Length: > 0 }) throw Bad("owner_decision is required");
        static string Str(JsonNode? n, string k, int i) => n?[k] is JsonValue v && v.TryGetValue<string>(out var s) && s.Length > 0 ? s : throw Bad($"{k} missing at {i}");
        static string Sha(JsonNode? n, int i) { var s = Str(n, "sha256", i); return s.Length == 64 && s.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f') ? s : throw Bad($"sha256 at {i} must be lower-case 64-hex"); }
        var docs = new List<DocEntry>(); var seen = new HashSet<(string, string)>();
        int i = 0;
        foreach (var n in root["document_authorisations"] as JsonArray ?? throw Bad("document_authorisations must be a list"))
        {
            var e = new DocEntry(Str(n, "doc_id", i), Sha(n, i), Str(n, "basis", i));
            if (!Bases.Contains(e.Basis)) throw Bad($"basis {e.Basis} at {i} is not a recorded owner basis");
            if (n?["evidence"] is not JsonValue) throw Bad($"evidence missing at {i}");
            if (!seen.Add((e.DocId, e.Sha256))) throw Bad($"duplicate copy {e.DocId} at {i}");
            docs.Add(e); i++;
        }
        var pages = new List<PageEntry>(); var seenP = new HashSet<(string, string, int)>(); i = 0;
        foreach (var n in root["page_restrictions"] as JsonArray ?? throw Bad("page_restrictions must be a list"))
        {
            int page = n?["page"] is JsonValue pv && pv.TryGetValue<int>(out var p) && p > 0 ? p : throw Bad($"page at {i} must be a positive integer");
            var e = new PageEntry(Str(n, "doc_id", i), Sha(n, i), page, Str(n, "reason", i), Str(n, "evidence", i));
            if (!Reasons.Contains(e.Reason)) throw Bad($"reason {e.Reason} at {i} is not recognised");
            if (!seenP.Add((e.DocId, e.Sha256, e.Page))) throw Bad($"duplicate page {e.DocId} p{e.Page} at {i}");
            pages.Add(e); i++;
        }
        return new QuotationPolicy(sha, docs, pages);
    }

    public sealed record Outcome(int Authorised, int Restricted, IReadOnlyList<string> NotApplied);

    /// Applies the register to the documents of one generation. An entry applies only to the exact copy it names; a
    /// document authorisation applies only where completeness is the sole refusal. Returns what was and was not applied.
    public Outcome Apply(IReadOnlyDictionary<string, DocumentRecord> documents)
    {
        var notApplied = new List<string>(); int a = 0, r = 0;
        foreach (var e in Documents)
        {
            if (!documents.TryGetValue(e.DocId, out var d)) { notApplied.Add($"{e.DocId}: NOT_IN_GENERATION"); continue; }
            if (d.CopySha != e.Sha256) { notApplied.Add($"{e.DocId}: SOURCE_COPY_DIFFERS"); continue; }
            if (d.QuoteRefusal != SourceCompleteness.RefusalNotEstablished) { notApplied.Add($"{e.DocId}: {d.QuoteRefusal ?? "ALREADY_QUOTABLE"}"); continue; }
            d.QuotationAuthorisation = e.Basis; a++;
        }
        foreach (var e in Pages)
        {
            if (!documents.TryGetValue(e.DocId, out var d)) { notApplied.Add($"{e.DocId} p{e.Page}: NOT_IN_GENERATION"); continue; }
            if (d.CopySha != e.Sha256) { notApplied.Add($"{e.DocId} p{e.Page}: SOURCE_COPY_DIFFERS"); continue; }
            if (!d.Pages.ContainsKey(e.Page)) { notApplied.Add($"{e.DocId} p{e.Page}: NO_SUCH_PAGE"); continue; }
            d.RestrictedPages[e.Page] = new PageRestriction(e.Reason, e.Evidence); r++;
        }
        return new Outcome(a, r, notApplied);
    }
}
