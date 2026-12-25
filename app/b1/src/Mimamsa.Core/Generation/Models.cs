using System.Text.Json.Nodes;

namespace Mimamsa.Core.Generation;

/// One page of verified derived text (importer page format: text after the [[page N]] marker line).
/// C16 WP04: the text is either held (memory store, the reference) or read on demand from the generation's verified
/// disk text store through a `DocumentText` handle (disk store). Callers read `Text` either way and get identical
/// strings; `Length` needs no text read.
public sealed record PageText
{
    readonly string? _text;
    readonly DocumentText? _source;

    public PageText(int Page, string Text, string Method, bool LowConfidence, double? OcrConfidence)
    {
        this.Page = Page; _text = Text; this.Method = Method; this.LowConfidence = LowConfidence; this.OcrConfidence = OcrConfidence; Length = Text.Length;
    }

    internal PageText(int page, DocumentText source, int length, string method, bool lowConfidence, double? ocrConfidence)
    {
        Page = page; _source = source; Length = length; Method = method; LowConfidence = lowConfidence; OcrConfidence = ocrConfidence;
    }

    public int Page { get; init; }
    /// Page text (UTF-16). Disk store: verified against the derivative's text_sha256 before first use.
    public string Text => _text ?? _source!.Page(Page);
    /// Length of `Text` in UTF-16 code units, known without reading the text.
    public int Length { get; }
    public string Method { get; init; }
    public bool LowConfidence { get; init; }
    public double? OcrConfidence { get; init; }
}

/// A paragraph-sized span with an exact page anchor (contract derived_text.passages).
/// C16 WP04: the identity (DocId, PassageId, Page, CharStart, CharEnd, ParagraphLabel) is always held; `Text` is held
/// (memory store) or sliced on demand from the verified page text (disk store). Both give identical strings.
public sealed record Passage
{
    readonly string? _text;
    readonly DocumentText? _source;

    public Passage(string DocId, string PassageId, int Page, int CharStart, int CharEnd, string? ParagraphLabel, string Text)
    {
        this.DocId = DocId; this.PassageId = PassageId; this.Page = Page; this.CharStart = CharStart; this.CharEnd = CharEnd;
        this.ParagraphLabel = ParagraphLabel; _text = Text;
    }

    internal Passage(string docId, string passageId, int page, int charStart, int charEnd, string? paragraphLabel, DocumentText source)
    {
        DocId = docId; PassageId = passageId; Page = page; CharStart = charStart; CharEnd = charEnd; ParagraphLabel = paragraphLabel; _source = source;
    }

    public string DocId { get; init; }
    public string PassageId { get; init; }
    public int Page { get; init; }
    /// UTF-16 offsets into the page text.
    public int CharStart { get; init; }
    public int CharEnd { get; init; }
    public string? ParagraphLabel { get; init; }
    public string Text => _text ?? _source!.Slice(Page, CharStart, CharEnd);
    /// Length of `Text` in UTF-16 code units, known without reading the text.
    public int Length => _text?.Length ?? CharEnd - CharStart;
    public string Key => DocId + "#" + PassageId;
}

public sealed record Judicial(string? Court, string? Bench, IReadOnlyList<string> CaseNumbers, string? NeutralCitation,
                              IReadOnlyList<string> ReportedCitations, string? Petitioner, string? Respondent, IReadOnlyList<string> Judges);

/// Served candidate evidence anchor as recorded by the importer (unbound spans are already stripped to page-only).
public sealed record ServedAnchor(string CopySha, int Page, bool PageOnly, string? PassageId, int? CharStart, int? CharEnd, string? Quote);

public sealed record Candidate(string CandidateId, string Type, string SourceDocId, string Status, string CapabilityRestriction,
                               IReadOnlyList<string> DeferredFindings, JsonObject? EvaluationRef, JsonObject Payload,
                               JsonObject Extractor, IReadOnlyList<ServedAnchor> Anchors);

/// Verified document in the active generation, bound to exactly one verified source copy.
public sealed class DocumentRecord
{
    public required string DocId { get; init; }
    public required string DocType { get; init; }
    public string? Title { get; init; }
    /// The document this one is held under, as the library records it (rules under their Act).
    public string? ParentDocId { get; init; }
    public string? Number { get; init; }
    public string? IssuingAuthority { get; init; }
    public string? IssueDate { get; init; }
    public string? EffectiveDate { get; init; }
    public string? Language { get; init; }
    public string CorpusStatus { get; init; } = "unknown";
    public string? CorpusStatusNote { get; init; }
    public string? CorpusStatusAsOf { get; init; }
    public string? TextMethod { get; init; }
    public double? OcrConfidence { get; init; }
    public required string CopySha { get; init; }
    public long CopyBytes { get; init; }
    public int PageCount { get; init; }
    public string? Completeness { get; init; }
    public string Publication { get; init; } = "PUBLISHED";
    public string? AccessMarking { get; init; }
    public Judicial? Judicial { get; init; }
    public required JsonObject Provenance { get; init; }
    public required JsonObject StatusAxes { get; init; }
    public required JsonObject Restriction { get; init; }
    public required JsonObject FieldOrigin { get; init; }
    public string? DerivativeId { get; set; }
    public string? DerivativeTextSha { get; set; }
    public string? PipelineName { get; set; }
    public string? PipelineVersion { get; set; }
    /// Quoting permission recorded on the verified derivative (false for OCR text). Not the serving decision.
    public bool DerivativeQuotingPermitted { get; set; } = true;
    /// V3A-02: how the served derivative is bound. G06_BOUND: a served C16 copy whose derivative is exactly the one its
    /// effective G06 receipt verified; NOT_C16_GOVERNED: a v1 copy without C16 governance; null: no derivative loaded;
    /// UNBOUND: never served (GenerationStore removes the document); EXPERIMENT_UNVERIFIED (PD-EXP-01, -exp- development
    /// generations only): an unverified experimental correction of the G06 derivative, served for discovery, never quoted.
    public string? TextBinding { get; set; }
    public const string ExperimentUnverified = "EXPERIMENT_UNVERIFIED";
    /// V3A-02: the served derived text is the bound derivative (or there is no derived text, so nothing of it is offered).
    public bool DerivativeBound => DerivativeTextSha is null || TextBinding is "G06_BOUND" or "NOT_C16_GOVERNED";
    /// V3A-03: the copy is known to be incomplete or damaged at source (SourceCompleteness.IsIncomplete).
    public bool SourceIncomplete => SourceCompleteness.IsIncomplete(Completeness, SourceCompleteness.IntegrityValue(StatusAxes));
    /// R2-B1 (B1): the C16 identity's quotation permission for this copy (GenerationStore.IdentitySignals): PERMITTED only
    /// when its research_eligibility AND its declared derivative equal to the bound text both permit quoting;
    /// NOT_PERMITTED; UNKNOWN (identity missing, duplicated, unverified, or naming no such derivative). Null: no C16
    /// identity governs the copy.
    public string? IdentityQuoting { get; set; }
    /// R2-B1 (B8): the C16 identity's representation.completeness (UNKNOWN when it cannot be read); null: no identity.
    public string? IdentityCompleteness { get; set; }
    /// A G06-bound copy is C16-governed, so its identity signals must exist (fail closed when they were not attached).
    bool IdentityRequired => TextBinding == "G06_BOUND" || IdentityQuoting is not null || IdentityCompleteness is not null;
    /// R2-B1 (B1): the identity signal, where one must exist, affirmatively permits quotation.
    bool IdentityPermitsQuoting => !IdentityRequired || IdentityQuoting == SourceCompleteness.IdentityPermitted;
    /// R2-B1 (B1): the v1 derivative flag permits quotation but the identity signal does not (it denies, is missing or is
    /// unknown). Uncertainty never confers permission. (When the v1 flag already refuses, the reason stays OCR_TEXT.)
    public bool QuotePermissionConflict => TextPermitsQuoting && !IdentityPermitsQuoting;
    /// R2-B1 (B8): completeness is established (SourceCompleteness.IsEstablished over every completeness signal).
    public bool CompletenessEstablished => SourceCompleteness.IsEstablished(Completeness, SourceCompleteness.IntegrityValue(StatusAxes),
        IdentityCompleteness, IdentityRequired);
    /// V3A-03 + R2-B1 (B8): the copy is served for discovery only: incomplete at source, or completeness not established.
    public bool DiscoveryOnly => SourceIncomplete || (!CompletenessEstablished && QuotationAuthorisation is null);
    /// R1.1 owner policy 2026-12-17 (QuotationPolicy): the recorded basis on which this exact copy is quoted although its
    /// completeness is not established; null when none. It never lifts any other refusal, and whole-work inference still
    /// needs established completeness.
    public string? QuotationAuthorisation { get; set; }
    /// Owner PD-QUAL-ER2008 (19 Dec 2026): the served text is, by SHA-256, the exact transcription a recorded owner decision
    /// qualified for quotation (QuotationPolicy derivative_text_sha256), so its OCR origin no longer refuses quotation. Never
    /// set for any other text; every other refusal is unaffected.
    public bool OcrTextQualified { get; set; }
    /// The text itself may be quoted: the derivative's own flag, or an exactly pinned qualified transcription.
    bool TextPermitsQuoting => DerivativeQuotingPermitted || OcrTextQualified;
    /// Quoted under a QuotationPolicy authorisation: completeness not verified (shown as a compact indicator).
    public bool CompletenessNotVerified => QuotationAuthorisation is not null && !CompletenessEstablished && !SourceIncomplete;
    /// R1.1 owner policy 2026-12-17: pages of this exact copy with a demonstrated defect; not offered as quotations.
    public Dictionary<int, PageRestriction> RestrictedPages { get; } = new();
    /// R1.1 owner direction 18 Dec 2026: defective spans of otherwise quotable pages (QuotationPolicy passage restrictions).
    /// The page stays quotable; QuoteText withholds only these spans.
    public Dictionary<int, List<PassageRestriction>> RestrictedPassages { get; } = new();
    /// Owner PD-QUAL-ER2008 (19 Dec 2026): fixed notices shown with every display of these pages (QuotationPolicy page notices).
    public Dictionary<int, List<string>> PageNotices { get; } = new();
    /// The notices for the given pages, each once, in page order (empty when none).
    public IReadOnlyList<string> NoticesFor(IEnumerable<int> pages)
    {
        var on = pages.Distinct().Order().ToList();
        return on.SelectMany(p => PageNotices.TryGetValue(p, out var l) ? l : []).Concat(Statutes.Annexures.NoticesFor(this, on)).Distinct().ToList();
    }
    /// The served text of this page was read from the page image by an AI model: it is not the text printed in the file, whatever
    /// method the file's own text has.
    public bool AiTranscribed(int page) => PageNotices.TryGetValue(page, out var l) && l.Any(SourceCompleteness.SaysAiTranscribed);
    /// The served text of this page is a scanner's reading of its picture, also where the file carries it as its own text.
    public bool ScannerText(int page) => PageNotices.TryGetValue(page, out var l) && l.Any(SourceCompleteness.SaysScannerText);
    /// How the text shown for the page was obtained. For display only: search and quotation follow PageText.Method and the register.
    public string MethodShown(PageText p) => AiTranscribed(p.Page) ? SourceCompleteness.AiTranscriptionMethod : ScannerText(p.Page) ? "ocr" : p.Method;
    /// The page has a withheld passage (shown with SourceCompleteness.PassageWithheldNotice when a quote touches it).
    public bool PageHasWithheldPassage(int page) => RestrictedPassages.ContainsKey(page);
    /// Text of `page` fit to offer as a quotation: `text` (the page text, or an excerpt of it) with every restricted span
    /// replaced by a marker naming the reason and the original page, including a span cut by the excerpt's edges. An excerpt
    /// is located in the page text by its first occurrence; text that cannot be located is masked by the defective
    /// wording itself wherever it occurs (fail closed). Unaffected wording is returned unchanged.
    public string QuoteText(int page, string text, int? sourceStart = null)
    {
        if (!RestrictedPassages.TryGetValue(page, out var spans) || spans.Count == 0 || string.IsNullOrEmpty(text)) return text;
        var full = Pages.TryGetValue(page, out var pt) ? pt.Text : null;
        // Codex PR 157: locate the excerpt by its source offset when the caller has one; otherwise only when it occurs
        // exactly once on the page. An ambiguous or reformatted excerpt (collapsed whitespace, joined hard wraps) is
        // masked by the withheld wording itself, whitespace-insensitively, wherever it occurs.
        int at = -1;
        if (full is not null && sourceStart is int s0 && s0 >= 0 && s0 + text.Length <= full.Length
            && string.CompareOrdinal(full, s0, text, 0, text.Length) == 0) at = s0;
        else if (full is not null)
        {
            int first = full.IndexOf(text, StringComparison.Ordinal);
            if (first >= 0 && full.IndexOf(text, first + 1, StringComparison.Ordinal) < 0) at = first;
        }
        if (at >= 0)
        {
            var sb = new System.Text.StringBuilder(text);
            foreach (var sp in spans.OrderByDescending(x => x.Start))
            {
                int a = Math.Max(sp.Start, at) - at, b = Math.Min(sp.End, at + text.Length) - at;
                if (a < b) { sb.Remove(a, b - a); sb.Insert(a, Marker(page, sp.Reason)); }
            }
            return sb.ToString();
        }
        // Codex PR 157: not located verbatim (by verified offset or a single occurrence); a stored quotation truncated with
        // "…" (graph, dossier rows) is then masked without its truncation marks, so a withheld span cut at the excerpt's
        // edge is still recognised, and the marks are restored. Text that is itself located is never reinterpreted.
        if (text.Length > 1 && (text[0] == '…' || text[^1] == '…'))
        {
            bool lead = text[0] == '…', trail = text[^1] == '…';
            var core = text[(lead ? 1 : 0)..(trail ? ^1 : ^0)];
            if (core.Length > 0) return (lead ? "…" : "") + QuoteText(page, core, null) + (trail ? "…" : "");
        }
        var outText = text;
        foreach (var sp in spans)
        {
            if (full is null || sp.End > full.Length) continue;
            var bad = full[sp.Start..sp.End];
            var words = bad.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
            if (words.Length == 0) continue;
            var marker = Marker(page, sp.Reason);
            outText = System.Text.RegularExpressions.Regex.Replace(outText,
                string.Join(@"\s+", words.Select(System.Text.RegularExpressions.Regex.Escape)), _ => marker);
            // a span cut by the excerpt's start or end (compared with whitespace collapsed)
            var nb = Collapse(bad);
            int head = EdgeCut(Collapse(outText), nb, fromStart: true), tail = EdgeCut(Collapse(outText), nb, fromStart: false);
            if (head > 0) outText = marker + outText[RawLength(outText, head, fromStart: true)..];
            if (tail > 0) outText = outText[..^RawLength(outText, tail, fromStart: false)] + marker;
        }
        return outText;
    }
    static string Collapse(string s) => System.Text.RegularExpressions.Regex.Replace(s, @"\s+", " ");
    /// Longest cut (at least 4 non-space characters) of the withheld wording that the excerpt starts with (its tail
    /// cut) or ends with (its head cut), in collapsed-whitespace characters; 0 when none.
    static int EdgeCut(string ne, string nb, bool fromStart)
    {
        for (int k = Math.Min(nb.Length - 1, ne.Length); k >= 4; k--)
        {
            var cut = fromStart ? nb[^k..] : nb[..k];
            if (cut.Count(c => c != ' ') < 4) continue;
            if (fromStart ? ne.StartsWith(cut, StringComparison.Ordinal) : ne.EndsWith(cut, StringComparison.Ordinal)) return k;
        }
        return 0;
    }
    /// Raw characters of s covering n collapsed-whitespace characters from its start (or end).
    static int RawLength(string s, int n, bool fromStart)
    {
        int raw = 0, norm = 0; bool inWs = false;
        for (int i = 0; i < s.Length && norm < n; i++, raw++)
        {
            char c = fromStart ? s[i] : s[s.Length - 1 - i];
            bool ws = char.IsWhiteSpace(c);
            if (!(ws && inWs)) norm++;
            inWs = ws;
        }
        if (fromStart) while (raw < s.Length && inWs && char.IsWhiteSpace(s[raw])) raw++;
        return raw;
    }
    /// The whole page text fit for quotation (QuoteText) and a map from an offset in the stored page text to the same
    /// place in the returned text, so passage anchors stay aligned after a withheld span is replaced by its marker.
    public (string Text, Func<int, int> Map) QuotePage(int page)
    {
        var text = Pages[page].Text;
        if (!RestrictedPassages.TryGetValue(page, out var spans) || spans.Count == 0) return (text, x => x);
        var ordered = spans.OrderBy(x => x.Start).ToList();
        var shifts = new List<(int End, int Delta)>(); int delta = 0;
        foreach (var sp in ordered) { delta += Marker(page, sp.Reason).Length - (sp.End - sp.Start); shifts.Add((sp.End, delta)); }
        int Map(int x)
        {
            int d = 0;
            foreach (var (sp, (end, dl)) in ordered.Zip(shifts))
            {
                if (x >= end) d = dl;
                else if (x > sp.Start) return sp.Start + (d) ;   // inside a withheld span: its marker's start
                else break;
            }
            return x + d;
        }
        return (QuoteText(page, text), Map);
    }
    /// A stored quotation of this document (citation anchor, graph edge, assessment evidence) fit to return: null when the
    /// document is not quotable or the page is restricted whole; a withheld passage is masked (QuoteText). Without a page
    /// the passage cannot be placed, so a document with passage restrictions returns null (fail closed). Codex PR 157.
    public string? QuotableExcerpt(int? page, string? quote)
    {
        if (quote is null || !QuotingPermitted) return null;
        if (page is not int p) return RestrictedPassages.Count == 0 && RestrictedPages.Count == 0 ? quote : null;
        return PageQuotable(p) ? QuoteText(p, quote) : null;
    }
    static string Marker(int page, string reason) => $"[passage withheld: {SourceCompleteness.PassageReason(reason)}; read page {page} of the original]";
    /// The page may be offered as a quotation: the document is quotable and the page is not restricted.
    public bool PageQuotable(int page) => QuotingPermitted && !RestrictedPages.ContainsKey(page);
    /// Every page of a span may be offered as a quotation (a quotation spanning a restricted page is refused).
    public bool PagesQuotable(IEnumerable<int> pages) => QuotingPermitted && pages.All(p => !RestrictedPages.ContainsKey(p));
    /// The quotable copy is refused here only because a page is restricted (shown with RestrictedPageNotice).
    public bool PageRestrictedOnly(IEnumerable<int> pages) => QuotingPermitted && pages.Any(RestrictedPages.ContainsKey);
    /// The serving decision (V3A-02 + V3A-03 + R2-B1, fail closed): text may be offered as a quotation only when every
    /// permission signal that exists permits it (the derivative flag AND, for a C16 copy, the identity) AND the copy is
    /// not discovery-only (incomplete at source, or completeness not established) AND the derivative is bound. Every
    /// surface (snippet, detail, citation, export, graph, API) reads this.
    public bool QuotingPermitted => TextPermitsQuoting && IdentityPermitsQuoting && !DiscoveryOnly && DerivativeBound;
    /// V3A-02 name for the same single quotation gate.
    public bool QuotableText => QuotingPermitted;
    /// Whole-work inference (disposition, absence of a provision or record) may rest on this copy only when it is not
    /// discovery-only. Discovery (search, navigation) is unaffected.
    public bool WholeWorkInferencePermitted => !SourceIncomplete && CompletenessEstablished;
    /// Why quotation is refused, or null when it is permitted. Non-null exactly when QuotingPermitted is false. Fixed
    /// precedence (SourceCompleteness.RefusalOrder): SOURCE_INCOMPLETE, TEXT_NOT_BOUND, OCR_TEXT,
    /// QUOTE_PERMISSION_CONFLICT, SOURCE_COMPLETENESS_NOT_ESTABLISHED.
    public string? QuoteRefusal => SourceIncomplete ? SourceCompleteness.RefusalIncomplete
        : !DerivativeBound ? SourceCompleteness.RefusalUnbound
        : !TextPermitsQuoting ? SourceCompleteness.RefusalOcr
        : QuotePermissionConflict ? SourceCompleteness.RefusalConflict
        // Codex PR 150: a QuotationPolicy authorisation lifts exactly this refusal, so the reason agrees with QuotingPermitted
        : !CompletenessEstablished && QuotationAuthorisation is null ? SourceCompleteness.RefusalNotEstablished : null;
    /// Verified copy links from this incomplete copy to complete copies of the same work (never merged; never quotable here).
    public List<CopyLink> CompleteCopies { get; } = new();
    public Dictionary<int, PageText> Pages { get; } = new();
    public List<Passage> Passages { get; } = new();
    public List<Candidate> Candidates { get; } = new();
    public bool OriginalVerified { get; set; }
    /// Detected language and extracted-text reliability (C14 F07); null until the derivative is loaded.
    public TextAssessment? TextAssessment { get; set; }
    /// Unreliable extracted text is not indexed for search (the document stays openable and labelled).
    public bool TextExcludedFromSearch => TextAssessment?.Reliability == Generation.TextQuality.Unreliable;
    public int? Year => IssueDate is { Length: >= 4 } d && int.TryParse(d[..4], out var y) ? y : null;
    /// R1-D012: a tribunal's or court's order is a judicial order, not a statutory instrument (AFT orders are recorded with
    /// doc_type "order"); only an executive order (e.g. Ministry of Defence) counts as a statute.
    public bool IsStatute => DocType is "act" or "rules" or "regulations" or "notification"
                             || (DocType == "order" && (Judicial is null || (Judicial.Court is null && IssuingAuthority is { Length: > 0 })) && !DocId.StartsWith("aft-", StringComparison.Ordinal)
                                 && (IssuingAuthority ?? "").IndexOf("Tribunal", StringComparison.OrdinalIgnoreCase) < 0
                                 && (IssuingAuthority ?? "").IndexOf("Court", StringComparison.OrdinalIgnoreCase) < 0);
    /// A judgment or an order of a court or tribunal. A statutory order of the Government is not case law.
    public bool IsCaseLaw => DocType is "judgment" || (DocType is "order" && !IsStatute);

    /// R1-D013: internal acquisition labels in recorded titles ("(C5-ACQ-01)", "(C5C-007)", "PR #23 archive_acq03: ") are
    /// project bookkeeping, not part of the document's title; they are removed for display and search. The record is unchanged.
    public static string? CleanTitle(string? t, string? number = null)
    {
        if (string.IsNullOrWhiteSpace(t)) return t;
        // PE-09: a placeholder recorded for a missing title is not a title; the document's number stands in for it
        if (t.Trim().StartsWith("(untitled", StringComparison.OrdinalIgnoreCase))
            return string.IsNullOrWhiteSpace(number) ? "Untitled document" : number.Trim() + " (title not recorded)";
        var c = System.Text.RegularExpressions.Regex.Replace(t, @"^\s*PR\s*#\d+\s+archive_acq\d+\s*:\s*", "");
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\s*\((?:C5-ACQ-\d+|C5C-\d+)\)\s*$", "");
        return c.Length > 0 ? c : t;
    }
    public string CourtOrIssuer => Judicial?.Court ?? IssuingAuthority ?? "Not recorded";
}

/// A copy held by an activated generation (current or earlier): what citation resolution may open (ASR-E06).
/// Keyed by (sha, doc_id): byte-identical twins are separate held copies. `Published` is the copy's publication value
/// in the generation that held it (from that generation's materialized records; false when unknown: fail closed).
public sealed record HeldCopy(string Sha, string DocId, int PageCount, string FirstRelease, string GenerationId, long Bytes, bool Published)
{
    public string Key => Sha + "|" + DocId;
}

/// Release identity shown in the banner, footer and provenance (from the importer-written release/RELEASE.json).
public sealed record ReleaseInfo(string ReleaseId, long Sequence, string CreatedAt, string? HfRepo, string? HfRevision,
                                 string? ToolsCommit, string BannerText, int AuthLedgerVersion, string ExclusionChannel, string? RegisterSha256);

/// A4 provision-version research aid with its evidence resolved against verified copies (never authority).
public sealed record ProvisionVersion(string VersionId, string Family, string Provision, string VersionKind, string? ChangeSummary,
                                      string? EffectiveFromStatus, string? EffectiveFromDate, string? ReportedDate,
                                      string? EffectiveToStatus, string? CurrencyStatus, string DeterminationState,
                                      IReadOnlyList<ResolvedEvidence> Evidence, JsonObject Raw);

public sealed record ResolvedEvidence(string Role, string? Sha, string? DocId, int? Page, string? Edition, string Resolution);

public sealed record Abbreviation(string Code, IReadOnlyList<string> Preferred, string Origin);
