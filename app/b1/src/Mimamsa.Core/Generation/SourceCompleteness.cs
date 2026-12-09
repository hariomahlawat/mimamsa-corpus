// V3A-03: source completeness is projected to every surface that returns source text or draws an inference from it.
// A copy known to be incomplete or damaged at source (v1 source_copy.completeness TRUNCATED_AT_SOURCE or UNOPENABLE, an
// unknown completeness value, or a source_integrity axis TRUNCATED_AT_SOURCE or MISMATCH) is served for DISCOVERY only:
//   - its text is never offered as a quotation (DocumentRecord.QuotingPermitted is false whatever the derivative says);
//   - nothing about the whole work is inferred from it (candidate outcomes are withheld; research assessments that rest
//     on it are INSUFFICIENT_INFORMATION; absence of a record in it is never evidence);
//   - search snippets, citations and exports carry the incompleteness label.
// NOT_CHECKED and COMPLETE are not proof of completeness (COMPLETE is byte completeness against a carrier, never legal
// completeness); they keep the existing behaviour. A complete copy of the same work is never merged into an incomplete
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

    public const string Notice = "This copy is incomplete as received from its source (for example truncated). It is shown for discovery only: " +
        "do not quote it, and do not infer from it what the whole document says or decides. Missing pages are not evidence that anything was or was not decided.";
    public const string QuoteNotice = "This copy is incomplete at source: its text is for discovery only and is not offered as a quotation.";
    public const string CitationQualifier = " [held copy incomplete at source: discovery only]";
    public const string OutcomesWithheld = "Candidate outcomes are withheld: the held copy is incomplete at source, so its disposition cannot be inferred from it.";
    public const string InferenceBasis = "Evidence from a copy incomplete at source: discovery only, not a basis for any finding about the whole work.";
    public const string OcrQuoteNotice = "This text includes OCR: quote from the original page.";
    public const string UnboundQuoteNotice = "This text is not bound to the derivative its admission receipt verified: it is not offered as a quotation; quote from the original page.";

    static readonly HashSet<string> KnownNotIncomplete = new(StringComparer.Ordinal) { "COMPLETE", "NOT_CHECKED" };
    static readonly HashSet<string> DamagedIntegrity = new(StringComparer.Ordinal) { "TRUNCATED_AT_SOURCE", "MISMATCH" };

    /// True when the copy is known (or must be assumed, for an unrecognised value) to be incomplete or damaged.
    public static bool IsIncomplete(string? completeness, string? sourceIntegrity) =>
        (completeness is not null && !KnownNotIncomplete.Contains(completeness))
        || (sourceIntegrity is not null && DamagedIntegrity.Contains(sourceIntegrity));

    public static string? IntegrityValue(JsonObject statusAxes) =>
        statusAxes["source_integrity"]?["value"] is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;

    public static string State(DocumentRecord d) =>
        d.SourceIncomplete ? IncompleteState : d.Completeness == "COMPLETE" ? CompleteCarrierState : NotCheckedState;

    /// Citation text for a page of `d`, qualified when the held copy is incomplete (the same text in API, Studio and export).
    public static string Qualify(string citation, DocumentRecord d) => d.SourceIncomplete ? citation + CitationQualifier : citation;

    public static string? QuoteRefusalNotice(DocumentRecord d) =>
        d.QuoteRefusal switch { RefusalIncomplete => QuoteNotice, RefusalUnbound => UnboundQuoteNotice, RefusalOcr => OcrQuoteNotice, _ => null };
}

/// A separately identified link from a copy incomplete at source to a complete copy of the same work (copy_link.schema.json,
/// relation COMPLETE_COPY_OF_SAME_WORK). Linked, never merged: the incomplete copy keeps its own identity, text and
/// refusals; the link only names where a complete copy is held.
public sealed record CopyLink(string LinkId, string TargetDocId, string TargetSha, string Relation, string Verification, string Basis);
