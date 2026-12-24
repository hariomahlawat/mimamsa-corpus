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
//   qualified transcription (owner PD-QUAL-ER2008, 19 Dec 2026: quotable "only on a site serving the corrected
//   transcription"): under that basis alone, an entry may also name derivative_text_sha256, the exact text that was
//   qualified against the page images. Only when the served text hashes to it does the entry also lift the OCR refusal;
//   any other text of the same copy (for example the uncorrected OCR) stays refused and is reported.
//
//   verified pages (owner, 24 Dec 2026, 2023 Entitlement Rules: "Permit quotation in evaluation builds once Astra has verified the
//   relevant pages, with the appropriate transcription notice and original-page link"): under that basis the entry names the pages
//   that passed. Every other page of the copy stays withheld, and so does a named page without a notice on it. The basis opens
//   nothing in a register bound to a signed release: an AI check is not admission to production.
//
//   page restrictions: an exact page of an exact copy with a demonstrated defect (for example numbers that differ from the
//   page image, or a negation missing against the Gazette) is not offered as a quotation; the page stays searchable and
//   openable, with the reason, so the reader goes to the original page.
//
//   passage restrictions (format /2, owner direction 18 Dec 2026: "Restrict only the demonstrably defective passage
//   wherever technically feasible. A defective passage must not suppress an otherwise useful answer or prevent quotation
//   from unaffected portions of the document."): an exact span of an exact page, pinned to that page's text by SHA-256 and
//   located by code-point offsets (no wording is stored in the register). The page stays quotable; every quotation of it
//   passes through DocumentRecord.QuoteText, which replaces only the defective span with a marker naming the reason and the
//   original page. When the page text no longer hashes to the pin, the span cannot be located safely and the entry falls
//   back to a whole-page restriction (reported).
//
//   page notices (owner PD-QUAL-ER2008, 19 Dec 2026): a fixed notice shown with every display of the named pages of an exact
//   copy (for example a printed sheet missing from the held copy). A notice restricts nothing and changes no text; it is
//   shown wherever the page is shown (research evidence, page text, search hits, citations and provisions).
//
// The register file is pinned by SHA-256; a file that does not hash to the pin, or is not well formed, refuses start-up.
using System.Security.Cryptography;
using System.Text.Json.Nodes;

namespace Mimamsa.Core.Generation;

public sealed record PageRestriction(string Reason, string Evidence);
/// A defective span of one page's text (UTF-16 indexes into PageText.Text) withheld from quotation.
public sealed record PassageRestriction(int Start, int End, string Reason, string Evidence);

public sealed class QuotationPolicy
{
    public const string Format = "mimamsa-quotation-policy/1";
    public const string FormatPassages = "mimamsa-quotation-policy/2";
    public const int MaxPassageCodePoints = 2000;
    /// Bases a document authorisation may record (each names the owner decision it rests on).
    public static readonly IReadOnlySet<string> Bases = new HashSet<string>(StringComparer.Ordinal)
    {
        "OWNER_2026-12-17_ARMY_RULES_CONDITIONAL_QUOTATION",
        "OWNER_2026-12-17_QUOTATION_BY_DEFAULT_NO_DEMONSTRATED_DEFECT",
        "OWNER_2026-12-19_PD-QUAL-ER2008",
        VerifiedPagesBasis,
    };
    /// The one basis that opens page by page, on evaluation builds only.
    public const string VerifiedPagesBasis = "OWNER_2026-12-24_ER2023_VERIFIED_PAGES_EVALUATION";
    /// Bases that may qualify an exact OCR-origin transcription (derivative_text_sha256).
    public static readonly IReadOnlySet<string> TextBases = new HashSet<string>(StringComparer.Ordinal) { "OWNER_2026-12-19_PD-QUAL-ER2008", VerifiedPagesBasis };
    public const int MaxNoticeLength = 300;
    public static readonly IReadOnlySet<string> Reasons = new HashSet<string>(StringComparer.Ordinal)
    {
        "NUMBERS_DIFFER_FROM_PAGE_IMAGE", "WORDING_DIFFERS_FROM_GAZETTE", "TEXT_DIFFERS_FROM_PAGE_IMAGE", "TABLE_STRUCTURE_LOST", "UNVERIFIED_TRANSCRIPTION",
    };

    public sealed record DocEntry(string DocId, string Sha256, string Basis, string? TextSha256 = null, IReadOnlyList<int>? VerifiedPages = null);
    public sealed record PageEntry(string DocId, string Sha256, int Page, string Reason, string Evidence);
    public sealed record PassageEntry(string DocId, string Sha256, int Page, string PageTextSha256, int Start, int End, string Reason, string Evidence);
    public sealed record NoticeEntry(string DocId, string Sha256, IReadOnlyList<int> Pages, string Notice, string Evidence);

    public string Sha256 { get; }
    public IReadOnlyList<DocEntry> Documents { get; }
    public IReadOnlyList<PageEntry> Pages { get; }
    public IReadOnlyList<PassageEntry> Passages { get; }
    public IReadOnlyList<NoticeEntry> Notices { get; }

    QuotationPolicy(string sha, List<DocEntry> docs, List<PageEntry> pages, List<PassageEntry> passages, List<NoticeEntry> notices)
    { Sha256 = sha; Documents = docs; Pages = pages; Passages = passages; Notices = notices; }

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
        var format = root["format"]?.GetValue<string>();
        if (format != Format && format != FormatPassages) throw Bad($"format must be {Format} or {FormatPassages}");
        if (root["owner_decision"]?.GetValue<string>() is not { Length: > 0 }) throw Bad("owner_decision is required");
        static string Str(JsonNode? n, string k, int i) => n?[k] is JsonValue v && v.TryGetValue<string>(out var s) && s.Length > 0 ? s : throw Bad($"{k} missing at {i}");
        static string Sha(JsonNode? n, int i) { var s = Str(n, "sha256", i); return s.Length == 64 && s.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f') ? s : throw Bad($"sha256 at {i} must be lower-case 64-hex"); }
        var docs = new List<DocEntry>(); var seen = new HashSet<(string, string)>();
        int i = 0;
        foreach (var n in root["document_authorisations"] as JsonArray ?? throw Bad("document_authorisations must be a list"))
        {
            var e = new DocEntry(Str(n, "doc_id", i), Sha(n, i), Str(n, "basis", i));
            if (!Bases.Contains(e.Basis)) throw Bad($"basis {e.Basis} at {i} is not a recorded owner basis");
            if ((n as JsonObject)!.ContainsKey("derivative_text_sha256"))
            {
                var ts = Str(n, "derivative_text_sha256", i);
                if (ts.Length != 64 || !ts.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f')) throw Bad($"derivative_text_sha256 at {i} must be lower-case 64-hex");
                if (!TextBases.Contains(e.Basis)) throw Bad($"basis {e.Basis} at {i} may not qualify a transcription");
                e = e with { TextSha256 = ts };
            }
            bool named = (n as JsonObject)!.ContainsKey("verified_pages");
            if (named != (e.Basis == VerifiedPagesBasis)) throw Bad($"verified_pages at {i} belong to basis {VerifiedPagesBasis}, which needs them");
            if (named)
            {
                if (e.TextSha256 is null) throw Bad($"derivative_text_sha256 missing at {i}: pages are verified in one exact text");
                var vp = (n!["verified_pages"] as JsonArray ?? throw Bad($"verified_pages at {i} must be a list"))
                    .Select(x => x is JsonValue v && v.TryGetValue<int>(out var p) && p > 0 ? p : throw Bad($"verified_pages at {i} must be positive integers")).ToList();
                if (vp.Count == 0 || vp.Distinct().Count() != vp.Count) throw Bad($"verified_pages at {i} must name each page once");
                e = e with { VerifiedPages = vp };
            }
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
        var passages = new List<PassageEntry>(); i = 0;
        if (root["passage_restrictions"] is not null && format != FormatPassages) throw Bad("passage_restrictions need format " + FormatPassages);
        static int Int(JsonNode? n, string k, int i) => n?[k] is JsonValue v && v.TryGetValue<int>(out var x) ? x : throw Bad($"{k} at {i} must be an integer");
        foreach (var n in root["passage_restrictions"] as JsonArray ?? (format == FormatPassages ? throw Bad("passage_restrictions must be a list") : new JsonArray()))
        {
            int page = Int(n, "page", i), start = Int(n, "start", i), end = Int(n, "end", i);
            if (page < 1) throw Bad($"page at {i} must be a positive integer");
            if (start < 0 || end <= start || end - start > MaxPassageCodePoints) throw Bad($"span at {i} must satisfy 0 <= start < end and end - start <= {MaxPassageCodePoints}");
            var pts = Str(n, "page_text_sha256", i);
            if (pts.Length != 64 || !pts.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f')) throw Bad($"page_text_sha256 at {i} must be lower-case 64-hex");
            var e = new PassageEntry(Str(n, "doc_id", i), Sha(n, i), page, pts, start, end, Str(n, "reason", i), Str(n, "evidence", i));
            if (!Reasons.Contains(e.Reason)) throw Bad($"reason {e.Reason} at {i} is not recognised");
            if (seenP.Contains((e.DocId, e.Sha256, e.Page))) throw Bad($"passage at {i} is on a page the register already restricts whole");
            passages.Add(e); i++;
        }
        var notices = new List<NoticeEntry>(); i = 0;
        foreach (var n in root["page_notices"] as JsonArray ?? (root["page_notices"] is null ? new JsonArray() : throw Bad("page_notices must be a list")))
        {
            var ps = n?["pages"] as JsonArray ?? throw Bad($"pages at {i} must be a list");
            var list = ps.Select(x => x is JsonValue v && v.TryGetValue<int>(out var p) && p > 0 ? p : throw Bad($"pages at {i} must be positive integers")).Distinct().OrderBy(p => p).ToList();
            if (list.Count == 0) throw Bad($"pages at {i} must not be empty");
            var e = new NoticeEntry(Str(n, "doc_id", i), Sha(n, i), list, Str(n, "notice", i), Str(n, "evidence", i));
            if (e.Notice.Length > MaxNoticeLength) throw Bad($"notice at {i} is longer than {MaxNoticeLength} characters");
            notices.Add(e); i++;
        }
        return new QuotationPolicy(sha, docs, pages, passages, notices);
    }

    /// UTF-16 index of a code-point offset in `text` (-1 when the offset is past the end).
    static int Utf16Index(string text, int codePoints)
    {
        int cp = 0, k = 0;
        while (cp < codePoints && k < text.Length) { k += char.IsHighSurrogate(text[k]) && k + 1 < text.Length && char.IsLowSurrogate(text[k + 1]) ? 2 : 1; cp++; }
        return cp == codePoints ? k : -1;
    }

    public sealed record Outcome(int Authorised, int Restricted, IReadOnlyList<string> NotApplied, int PassagesRestricted = 0)
    {
        static readonly HashSet<string> NoSuchThing = ["NOT_IN_GENERATION", "SOURCE_COPY_DIFFERS", "QUALIFIED_TEXT_DIFFERS", "NO_SUCH_PAGE", "PAGE_ALREADY_RESTRICTED", "EVALUATION_BUILDS_ONLY",
                                                       "PAGE_TEXT_DIFFERS_WHOLE_PAGE_RESTRICTED", "SPAN_OUTSIDE_TEXT_WHOLE_PAGE_RESTRICTED"];
        IReadOnlyDictionary<string, int> Count(bool unbound) => NotApplied.Select(n => n[(n.LastIndexOf(": ", StringComparison.Ordinal) + 2)..])
            .Where(r => NoSuchThing.Contains(r) == unbound).GroupBy(r => r, StringComparer.Ordinal).ToDictionary(x => x.Key, x => x.Count(), StringComparer.Ordinal);
        /// Entries written for a copy, page or text this generation does not hold, by reason (the register is another library's).
        public IReadOnlyDictionary<string, int> Unbound => Count(true);
        /// Entries that name a held copy which the application still refuses to quote, by its refusal code.
        public IReadOnlyDictionary<string, int> Refused => Count(false);
    }

    /// Applies the register to the documents of one generation. An entry applies only to the exact copy it names; a
    /// document authorisation applies only where completeness is the sole refusal. Returns what was and was not applied.
    /// `evaluation`: the register is a setting of a development instance, not part of a signed release.
    public Outcome Apply(IReadOnlyDictionary<string, DocumentRecord> documents, bool evaluation = false)
    {
        var notApplied = new List<string>(); int a = 0, r = 0;
        foreach (var e in Documents)
        {
            if (!documents.TryGetValue(e.DocId, out var d)) { notApplied.Add($"{e.DocId}: NOT_IN_GENERATION"); continue; }
            if (d.CopySha != e.Sha256) { notApplied.Add($"{e.DocId}: SOURCE_COPY_DIFFERS"); continue; }
            if (e.TextSha256 is not null && d.DerivativeTextSha != e.TextSha256) { notApplied.Add($"{e.DocId}: QUALIFIED_TEXT_DIFFERS"); continue; }
            if (e.VerifiedPages is not null && !evaluation) { notApplied.Add($"{e.DocId}: EVALUATION_BUILDS_ONLY"); continue; }
            if (e.VerifiedPages?.FirstOrDefault(p => !d.Pages.ContainsKey(p)) is > 0 and var none) { notApplied.Add($"{e.DocId} p{none}: NO_SUCH_PAGE"); continue; }
            bool qualified = e.TextSha256 is not null && d.QuoteRefusal == SourceCompleteness.RefusalOcr;
            if (qualified) d.OcrTextQualified = true;   // the pinned text only; what else refuses is checked next
            if (!(qualified && d.QuoteRefusal is null) && d.QuoteRefusal != SourceCompleteness.RefusalNotEstablished) { notApplied.Add($"{e.DocId}: {d.QuoteRefusal ?? "ALREADY_QUOTABLE"}"); continue; }
            d.QuotationAuthorisation = e.Basis; a++;
            if (e.VerifiedPages is not null)
                foreach (var p in d.Pages.Keys)
                    if (!e.VerifiedPages.Contains(p) || !Notices.Any(x => x.DocId == e.DocId && x.Sha256 == e.Sha256 && x.Pages.Contains(p)))
                    { d.RestrictedPages[p] = new PageRestriction("UNVERIFIED_TRANSCRIPTION", "no accepted check of this page's text, or no notice on it"); r++; }
        }
        foreach (var e in Pages)
        {
            if (!documents.TryGetValue(e.DocId, out var d)) { notApplied.Add($"{e.DocId} p{e.Page}: NOT_IN_GENERATION"); continue; }
            if (d.CopySha != e.Sha256) { notApplied.Add($"{e.DocId} p{e.Page}: SOURCE_COPY_DIFFERS"); continue; }
            if (!d.Pages.ContainsKey(e.Page)) { notApplied.Add($"{e.DocId} p{e.Page}: NO_SUCH_PAGE"); continue; }
            d.RestrictedPages[e.Page] = new PageRestriction(e.Reason, e.Evidence); r++;
        }
        foreach (var e in Notices)
        {
            if (!documents.TryGetValue(e.DocId, out var d)) { notApplied.Add($"{e.DocId} notice: NOT_IN_GENERATION"); continue; }
            if (d.CopySha != e.Sha256) { notApplied.Add($"{e.DocId} notice: SOURCE_COPY_DIFFERS"); continue; }
            foreach (var p in e.Pages)
            {
                if (!d.Pages.ContainsKey(p)) { notApplied.Add($"{e.DocId} p{p} notice: NO_SUCH_PAGE"); continue; }
                if (!d.PageNotices.TryGetValue(p, out var l)) d.PageNotices[p] = l = new List<string>();
                if (!l.Contains(e.Notice)) l.Add(e.Notice);
            }
        }
        int pr = 0;
        var touched = new HashSet<DocumentRecord>();
        foreach (var e in Passages)
        {
            var where = $"{e.DocId} p{e.Page} [{e.Start},{e.End})";
            if (!documents.TryGetValue(e.DocId, out var d)) { notApplied.Add($"{where}: NOT_IN_GENERATION"); continue; }
            if (d.CopySha != e.Sha256) { notApplied.Add($"{where}: SOURCE_COPY_DIFFERS"); continue; }
            if (!d.Pages.TryGetValue(e.Page, out var pt)) { notApplied.Add($"{where}: NO_SUCH_PAGE"); continue; }
            if (d.RestrictedPages.ContainsKey(e.Page)) { notApplied.Add($"{where}: PAGE_ALREADY_RESTRICTED"); continue; }
            var text = pt.Text;
            var textSha = Convert.ToHexString(SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(text))).ToLowerInvariant();
            int s0 = textSha == e.PageTextSha256 ? Utf16Index(text, e.Start) : -1, s1 = s0 < 0 ? -1 : Utf16Index(text, e.End);
            if (s0 < 0 || s1 < 0)
            {   // the span cannot be located in this text: the safe side is the whole page (reported, never silent)
                d.RestrictedPages[e.Page] = new PageRestriction(e.Reason, e.Evidence + " (passage pin did not match the page text: whole page restricted)");
                d.RestrictedPassages.Remove(e.Page);
                notApplied.Add($"{where}: {(textSha != e.PageTextSha256 ? "PAGE_TEXT_DIFFERS" : "SPAN_OUTSIDE_TEXT")}_WHOLE_PAGE_RESTRICTED"); r++;
                continue;
            }
            if (!d.RestrictedPassages.TryGetValue(e.Page, out var list)) d.RestrictedPassages[e.Page] = list = new List<PassageRestriction>();
            list.Add(new PassageRestriction(s0, s1, e.Reason, e.Evidence)); pr++;
            touched.Add(d);
        }
        // Codex PR 157: masking and the QuotePage offset map assume disjoint spans; merge overlapping entries per page
        // (the union is withheld; the first reason is shown, every evidence kept)
        foreach (var d in touched)
            foreach (var page in d.RestrictedPassages.Keys.ToList())
            {
                var merged = new List<PassageRestriction>();
                foreach (var sp in d.RestrictedPassages[page].OrderBy(x => x.Start).ThenBy(x => x.End))
                {
                    if (merged.Count > 0 && sp.Start < merged[^1].End)
                    {
                        var m = merged[^1];
                        merged[^1] = m with { End = Math.Max(m.End, sp.End),
                                              Evidence = m.Evidence.Contains(sp.Evidence) ? m.Evidence : m.Evidence + " | " + sp.Evidence };
                    }
                    else merged.Add(sp);
                }
                d.RestrictedPassages[page] = merged;
            }
        return new Outcome(a, r, notApplied, pr);
    }
}
