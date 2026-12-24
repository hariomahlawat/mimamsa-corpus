// V3A-03: source completeness is projected to every surface that returns source text or draws an inference from it.
// A copy known to be incomplete or damaged at source (v1 source_copy.completeness TRUNCATED_AT_SOURCE or UNOPENABLE, an
// unknown completeness value, or a source_integrity axis TRUNCATED_AT_SOURCE or MISMATCH) is served for DISCOVERY only:
//   - its text is never offered as a quotation (DocumentRecord.QuotingPermitted is false whatever the derivative says);
//   - nothing about the whole work is inferred from it (candidate outcomes are withheld; research assessments that rest
//     on it are INSUFFICIENT_INFORMATION; absence of a record in it is never evidence);
//   - search snippets, citations and exports carry the incompleteness label.
// NOT_CHECKED and COMPLETE are not proof of legal completeness (COMPLETE is byte completeness against a carrier).
// R2-B1 (owner decision B8, 2026-12-10): "Sources of undetermined or unchecked completeness shall remain discovery-only
// unless their completeness is established." Completeness is established only when every completeness signal recorded
// for the copy says COMPLETE (v1 source_copy.completeness and, for a C16-governed copy, its identity's
// representation.completeness) and the source_integrity axis is not damaged. NOT_CHECKED, a missing value and the
// classifier's UNDETERMINED (which never reaches a record: such copies keep NOT_CHECKED) are therefore discovery-only
// as well, with their own refusal and notices (DocumentRecord.DiscoveryOnly). A complete copy of the same work is never merged into an incomplete
// one: it can only be named through a separately identified copy link (CopyLink below) and does not lend the incomplete
// copy any quotability.
using System.Text.Json.Nodes;

namespace Mimamsa.Core.Generation;

public static class SourceCompleteness
{
    public const string IncompleteState = "INCOMPLETE_AT_SOURCE";
    public const string NotCheckedState = "NOT_CHECKED";
    public const string CompleteCarrierState = "COMPLETE_CARRIER_BYTES";
    public const string DiscoveryOnly = "DISCOVERY_ONLY";
    public const string RefusalIncomplete = "SOURCE_INCOMPLETE";
    public const string RefusalOcr = "OCR_TEXT";
    /// V3A-02: the derived text is not bound to the derivative its effective G06 receipt verified (DocumentRecord.DerivativeBound).
    public const string RefusalUnbound = "TEXT_NOT_BOUND";
    /// R2-B1 (owner decision B1): the permission signals recorded for the copy disagree, or one that must exist is missing
    /// or unknown (v1 derived_text quoting_permitted vs the C16 identity's research_eligibility and bound derivative).
    public const string RefusalConflict = "QUOTE_PERMISSION_CONFLICT";
    /// R2-B1 (owner decision B8): completeness is not established (NOT_CHECKED, missing, undetermined or unknown).
    public const string RefusalNotEstablished = "SOURCE_COMPLETENESS_NOT_ESTABLISHED";
    /// The fixed precedence of DocumentRecord.QuoteRefusal (first applicable reason wins).
    public static readonly IReadOnlyList<string> RefusalOrder = [RefusalIncomplete, RefusalUnbound, RefusalOcr, RefusalConflict, RefusalNotEstablished];
    /// DocumentRecord.IdentityQuoting values for a C16-governed copy (null: no identity signal exists for the copy).
    public const string IdentityPermitted = "PERMITTED";
    public const string IdentityNotPermitted = "NOT_PERMITTED";
    public const string IdentityUnknown = "UNKNOWN";

    public const string Notice = "This copy is incomplete as received from its source (for example truncated). It is shown for discovery only: " +
        "do not quote it, and do not infer from it what the whole document says or decides. Missing pages are not evidence that anything was or was not decided.";
    public const string QuoteNotice = "This copy is incomplete at source: its text is for discovery only and is not offered as a quotation.";
    public const string CitationQualifier = " [held copy incomplete at source: discovery only]";
    public const string OutcomesWithheld = "Candidate outcomes are withheld: the held copy is incomplete at source, so its disposition cannot be inferred from it.";
    public const string InferenceBasis = "Evidence from a copy incomplete at source: discovery only, not a basis for any finding about the whole work.";
    public const string OcrQuoteNotice = "This text includes OCR: quote from the original page.";
    public const string ConflictQuoteNotice = "The quotation permissions recorded for this text disagree or are incomplete: it is not offered as a quotation " +
        "until they are reconciled; quote from the original page.";
    public const string NotEstablishedNotice = "The completeness of this copy has not been established (it was not checked or could not be determined). " +
        "It is shown for discovery only: do not quote it, and do not infer from it what the whole document says or decides.";
    public const string NotEstablishedQuoteNotice = "The completeness of this copy has not been established: its text is for discovery only and is not offered as a quotation.";
    public const string NotEstablishedCitationQualifier = " [completeness of held copy not established: discovery only]";
    public const string NotEstablishedOutcomesWithheld = "Candidate outcomes are withheld: the completeness of the held copy has not been established, so its disposition cannot be inferred from it.";
    public const string NotEstablishedInferenceBasis = "Evidence from a copy whose completeness has not been established: discovery only, not a basis for any finding about the whole work.";
    /// R1.1 owner policy 2026-12-17: compact indicators for a copy quoted under a QuotationPolicy authorisation and for a
    /// restricted page.
    public const string NotVerifiedCitationQualifier = " [completeness not verified]";
    public const string NotVerifiedNotice = "Completeness of this copy not verified: quotations are exact from the held copy; nothing about the whole document is inferred from it.";
    /// The same for a copy with pages read from their picture, by an AI or a scanner: their words are not claimed to be exact.
    public const string NotVerifiedReadNotice = "Completeness of this copy not verified. Pages marked as AI transcription or scanner text may differ from the printed page: read their original page image. Nothing about the whole document is inferred from this copy.";
    /// A page notice that says the text is a scanner's reading of the page picture (same tool; ui.js reads the same words).
    public static bool SaysScannerText(string notice) => notice.StartsWith("Unverified scanner text (OCR).", StringComparison.Ordinal);
    public const string AiTranscriptionMethod = "ai_transcription";
    /// A page notice that says the text is an AI transcription (tools/quotation/add_transcription_notices.py; ui.js reads the same words).
    public static bool SaysAiTranscribed(string notice) => notice.StartsWith("Unverified AI transcription.", StringComparison.Ordinal) || notice.StartsWith("AI transcription, ", StringComparison.Ordinal);
    public const string PassageWithheldNotice = "A passage of this page has a recorded text defect and is withheld from the quotation (marked in the text): read the original page for it. The rest of the page is quoted.";
    /// Plain words for a recorded defect reason, used in the withheld-passage marker.
    public static string PassageReason(string reason) => reason switch
    {
        "NUMBERS_DIFFER_FROM_PAGE_IMAGE" => "numbers in the stored text differ from the page image",
        "WORDING_DIFFERS_FROM_GAZETTE" => "wording differs from the Gazette",
        "TEXT_DIFFERS_FROM_PAGE_IMAGE" => "stored text differs from the page image",
        "UNVERIFIED_TRANSCRIPTION" => "AI transcription not checked by a person",
        "TABLE_STRUCTURE_LOST" => "table structure lost in the stored text",
        _ => "recorded text defect",
    };
    /// The note beside text read from a scan (Codex PR 170): it says "search only" exactly where the page may not be quoted.
    public const string OcrSearchOnlyNote = "OCR text: for search only. Quote from the original page.";
    public const string OcrQuotableNote = "Text read from a scan. Check it against the original page before relying on it.";
    public static string OcrNote(bool quotable) => quotable ? OcrQuotableNote : OcrSearchOnlyNote;
    public const string RestrictedPageNotice = "This page is not offered as a quotation, because its stored text has a recorded defect or has not been checked: read the original page.";
    public const string UnboundQuoteNotice = "This text is not bound to the derivative its admission receipt verified: it is not offered as a quotation; quote from the original page.";

    static readonly HashSet<string> KnownNotIncomplete = new(StringComparer.Ordinal) { "COMPLETE", "NOT_CHECKED" };
    static readonly HashSet<string> DamagedIntegrity = new(StringComparer.Ordinal) { "TRUNCATED_AT_SOURCE", "MISMATCH" };

    /// True when the copy is known (or must be assumed, for an unrecognised value) to be incomplete or damaged.
    public static bool IsIncomplete(string? completeness, string? sourceIntegrity) =>
        (completeness is not null && !KnownNotIncomplete.Contains(completeness))
        || (sourceIntegrity is not null && DamagedIntegrity.Contains(sourceIntegrity));

    /// R2-B1 (B8): completeness is established only when every completeness signal that exists says COMPLETE and none
    /// says the copy is damaged. `identityCompleteness` is null when no C16 identity signal was attached; it is then
    /// required (and its absence fails closed) whenever `identityRequired`.
    public static bool IsEstablished(string? completeness, string? sourceIntegrity, string? identityCompleteness, bool identityRequired) =>
        !IsIncomplete(completeness, sourceIntegrity) && completeness == "COMPLETE"
        && (identityCompleteness is null ? !identityRequired : identityCompleteness == "COMPLETE");

    public static string? IntegrityValue(JsonObject statusAxes) =>
        statusAxes["source_integrity"]?["value"] is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;

    public static string State(DocumentRecord d) =>
        d.SourceIncomplete ? IncompleteState : d.Completeness == "COMPLETE" ? CompleteCarrierState : NotCheckedState;

    /// Citation text for a page of `d`, qualified when the held copy is incomplete (the same text in API, Studio and export).
    /// R2-B1: a copy whose completeness is not established carries its own qualifier.
    public static string Qualify(string citation, DocumentRecord d) =>
        d.SourceIncomplete ? citation + CitationQualifier : d.DiscoveryOnly ? citation + NotEstablishedCitationQualifier
        : d.CompletenessNotVerified ? citation + NotVerifiedCitationQualifier : citation;

    /// The discovery-only notice for `d` (incomplete at source, or completeness not established), or null.
    public static string? DiscoveryNotice(DocumentRecord d) => d.SourceIncomplete ? Notice : d.DiscoveryOnly ? NotEstablishedNotice
        : d.CompletenessNotVerified ? d.PageNotices.Keys.Any(p => d.AiTranscribed(p) || d.ScannerText(p)) ? NotVerifiedReadNotice : NotVerifiedNotice : null;

    /// The outcomes-withheld notice for `d`, or null when whole-work inference is permitted.
    public static string? OutcomesWithheldNotice(DocumentRecord d) =>
        d.SourceIncomplete ? OutcomesWithheld : !d.WholeWorkInferencePermitted ? NotEstablishedOutcomesWithheld : null;

    public static string? QuoteRefusalNotice(DocumentRecord d) =>
        d.QuoteRefusal switch { RefusalIncomplete => QuoteNotice, RefusalUnbound => UnboundQuoteNotice, RefusalOcr => OcrQuoteNotice,
                                RefusalConflict => ConflictQuoteNotice, RefusalNotEstablished => NotEstablishedQuoteNotice, _ => null };
}

/// A separately identified link from a copy incomplete at source to a complete copy of the same work (copy_link.schema.json,
/// relation COMPLETE_COPY_OF_SAME_WORK). Linked, never merged: the incomplete copy keeps its own identity, text and
/// refusals; the link only names where a complete copy is held.
public sealed record CopyLink(string LinkId, string TargetDocId, string TargetSha, string Relation, string Verification, string Basis);
