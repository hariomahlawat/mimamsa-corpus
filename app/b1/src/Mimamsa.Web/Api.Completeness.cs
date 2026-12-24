// V3A-03: one projection of source completeness, attached to every route that returns source text, a citation, an
// export or an inference (search snippets, document detail, text, citation, cite resolution, Studio and Commander,
// graph and assessments). A copy incomplete at source is DISCOVERY_ONLY: quotation_permitted and
// whole_work_inference_permitted are false. A complete copy of the same work is named only through a separately
// identified copy link (CopyLink) whose target is itself available to this request; the link never makes the
// incomplete copy quotable.
using Mimamsa.Core.Generation;

namespace Mimamsa.Web;

public static partial class Api
{
    public const string CompletenessLabel = "Byte-level completeness of the held copy as received. Not a determination that the legal text is complete or correct.";
    /// For a copy whose completeness was established by a qualification record (CQ-1 / Fable SC rules): the claim is that
    /// every page of the print is present, judged by the print's own numbering, and nothing more.
    public const string QualifiedCompleteLabel = "All pages of this copy are present, checked against its own printed page numbering. " +
        "Not a determination that the legal text is current, authentic or correct.";
    public const string CopyLinkLabel = "A complete copy of the same work is held in this library. Linked, not merged: quote and cite that copy. " +
        "The link rests on automated byte and identity checks, not legal review; this copy stays discovery-only.";

    /// The copy links of `d` whose target is available to this request (eligible, not withdrawn, not boundary-excluded).
    static IEnumerable<object> CompleteCopiesDto(DocumentRecord d, AppServices s, HttpContext? ctx) =>
        d.CompleteCopies
            .Where(l => s.VisibleDocument(l.TargetDocId) is { } t && t.CopySha == l.TargetSha && !t.SourceIncomplete
                        && (ctx is null || !s.BoundaryExcluded(ctx, t.DocId, t.CopySha)))
            .Select(l => (object)new
            {
                link_id = l.LinkId, doc_id = l.TargetDocId, copy = l.TargetSha[..12], title = s.VisibleDocument(l.TargetDocId)!.Title,
                relation = l.Relation, verification = l.Verification, basis = l.Basis, label = CopyLinkLabel,
                link = $"/d/{Uri.EscapeDataString(l.TargetDocId)}?p=1",
            });

    static object CompletenessDto(DocumentRecord d, AppServices s, HttpContext? ctx) => new
    {
        state = SourceCompleteness.State(d),
        completeness = d.Completeness ?? "NOT_CHECKED",
        source_integrity = SourceCompleteness.IntegrityValue(d.StatusAxes),
        // R2-B1 (B8): discovery-only also when completeness is not established
        use = d.DiscoveryOnly ? SourceCompleteness.DiscoveryOnly : "QUOTE_AND_CITE_SUBJECT_TO_OTHER_LABELS",
        completeness_established = d.CompletenessEstablished,
        // R1.1 owner policy 2026-12-17: quotable under a QuotationPolicy authorisation, completeness not verified
        completeness_not_verified = d.CompletenessNotVerified,
        identity_completeness = d.IdentityCompleteness,
        quotation_permitted = d.QuotingPermitted,
        quotable_pages = d.Pages.Keys.Count(d.PageQuotable),
        quote_refusal = d.QuoteRefusal,
        // R2-B1 (B1): the C16 identity's quotation permission (null: no identity governs the copy) and whether it conflicts
        identity_quoting = d.IdentityQuoting,
        quote_permission_conflict = d.QuotePermissionConflict,
        whole_work_inference_permitted = d.WholeWorkInferencePermitted,
        notice = SourceCompleteness.DiscoveryNotice(d),
        complete_copies = d.SourceIncomplete ? CompleteCopiesDto(d, s, ctx).ToList() : new List<object>(),
        label = d.CompletenessEstablished && d.Completeness == "COMPLETE" ? QualifiedCompleteLabel : CompletenessLabel,
    };

    /// Legal citation for a page, qualified when the held copy is incomplete at source (API, Studio, notes, export).
    public static string QualifiedCitationFor(DocumentRecord d, int page, string? para) => SourceCompleteness.Qualify(CitationFor(d, page, para), d);
}
