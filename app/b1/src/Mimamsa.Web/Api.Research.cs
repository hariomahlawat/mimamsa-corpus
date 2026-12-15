// V3 integration item 7: read-only research-layer routes (C2 research evidence states, the held C2 treatment feed and
// the MIML locator layer). Mapped ONLY when Mimamsa:Research:Surface:Enabled is "true" (ResearchSurface); with the
// switch OFF these routes do not exist (the /api fallback answers 404). Admin and User see the same published material;
// nothing here mutates anything (loading a research file, binding or locator set is a release operation, not a route).
// Every value is a research lead or a locator: never legal authority, never manual text.
using Mimamsa.Core.Research;

namespace Mimamsa.Web;

public static partial class Api
{
    static readonly System.Text.RegularExpressions.Regex ProvisionId = new("^[sr]\\.[0-9]+[A-Z]*$", System.Text.RegularExpressions.RegexOptions.CultureInvariant);

    /// The visible served copy of a document for this request (single eligibility decision, plus the activation
    /// boundary when it is on), else null.
    static string? ResearchVisibleCopy(HttpContext ctx, AppServices s, string docId) =>
        s.VisibleDocument(docId) is { } d && !s.BoundaryExcluded(ctx, d.DocId, d.CopySha) ? d.CopySha : null;

    static object ProvisionStateDto(ResearchEvidenceView v, string provision)
    {
        var st = v.State;
        return new
        {
            provision, label = (provision.StartsWith("r.") ? "Rule " : "Section ") + provision[2..],
            binding = v.Binding.ToString(), binding_text = ResearchSurface.BindingText(v.Binding),
            authority = v.Authority, authority_label = ResearchEvidenceView.Label, legally_validated = false,
            // the app-level state: CANDIDATE or INSUFFICIENT_INFORMATION only (never ESTABLISHED)
            mapped_state = v.MappedState.ToString(), mapped_state_text = ResearchSurface.MappedStateText(v.MappedState),
            // withheld unless the research state was derived against exactly the copy served here
            research = st is null ? null : new
            {
                display_state = st.DisplayState, display_label = st.DisplayLabel,
                qualifiers = st.Qualifiers.Select(q => new { code = q, text = ResearchSurface.QualifierText.GetValueOrDefault(q, q) }),
                axes = new
                {
                    instrument = st.Instrument, record = st.Record, temporal = st.Temporal, verification = st.Verification,
                    issue = st.Issue, issue_basis = st.IssueBasis, review = st.Review, legal_review = st.LegalReview,
                    manual = st.Manual, part_one = st.PartOne,
                    source_authenticity = new
                    {
                        document_authority = st.SourceAuthenticity.DocumentAuthority, carrier_provenance = st.SourceAuthenticity.CarrierProvenance,
                        copy_fidelity = st.SourceAuthenticity.CopyFidelity, amendment_chain_status = st.SourceAuthenticity.AmendmentChainStatus,
                        basis = st.SourceAuthenticity.Basis,
                    },
                    judgments = new { state = st.Judgments.State, files_mentioning = st.Judgments.FilesMentioning, search_basis = st.Judgments.SearchBasis },
                },
                issue_refs = st.IssueRefs, rules_version = st.RulesVersion, derivation_input = st.DerivationInput,
            },
        };
    }

    static object TreatmentFeedDto() => new
    {
        state = ResearchSurface.TreatmentFeedState, reason = ResearchSurface.TreatmentFeedReason, notice = ResearchSurface.TreatmentFeedNotice,
    };

    static void MapResearch(WebApplication app, ResearchSurface rs)
    {
        // What the research layer holds that this request may see: only instruments that are visible now.
        app.MapGet("/api/research/status", async (HttpContext ctx, AppServices s) =>
        {
            if (await User(ctx, s) is null) return Json(new { error = "auth" }, 401);
            object evidence;
            if (rs.Evidence is not { } ev) evidence = new { state = "OFF" };
            else
            {
                var instruments = ev.All.Select(x => x.InstrumentId).Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal)
                    .Select(id => (id, copy: ResearchVisibleCopy(ctx, s, id))).Where(x => x.copy is not null)
                    .Select(x =>
                    {
                        var views = ev.All.Where(p => p.InstrumentId == x.id).Select(p => ev.Lookup(x.id, p.Provision, _ => x.copy)).OfType<ResearchEvidenceView>().ToList();
                        return new
                        {
                            doc_id = x.id, title = s.VisibleDocument(x.id)?.Title, provisions = views.Count,
                            binding = views.Count > 0 ? views[0].Binding.ToString() : null,
                            binding_text = views.Count > 0 ? ResearchSurface.BindingText(views[0].Binding) : null,
                            display_states = views.Where(v => v.State is not null).GroupBy(v => v.State!.DisplayState).OrderBy(g => g.Key, StringComparer.Ordinal)
                                .ToDictionary(g => g.Key, g => g.Count()),
                        };
                    }).ToList();
                evidence = new
                {
                    state = "LOADED", schema_version = ResearchEvidenceVocabulary.SchemaVersion, rules_version = ResearchEvidenceVocabulary.RulesVersion,
                    file_sha256 = ev.FileSha256, instruments,
                };
            }
            return Json(new
            {
                notice = ResearchSurface.Notice, authority = ResearchEvidenceView.AuthorityMarker, authority_label = ResearchEvidenceView.Label,
                auth_ledger_version = s.Generation.Release.AuthLedgerVersion,
                evidence_states = evidence,
                treatments = TreatmentFeedDto(),
                miml = rs.Locators is { } l
                    ? new { state = "LOADED", renditions = l.Count(x => x.PublicationMode != "WITHDRAWN"), text_path = "NOT_ENABLED", notice = ResearchSurface.MimlNotice }
                    : (object)new { state = "OFF", text_path = "NOT_ENABLED" },
            });
        });

        // Research evidence states of one visible document's provisions (optionally one provision).
        app.MapGet("/api/research/evidence/{docId}", async (HttpContext ctx, string docId, string? provision, AppServices s) =>
        {
            if (await User(ctx, s) is null) return Json(new { error = "auth" }, 401);
            if (rs.Evidence is not { } ev) return Json(new { state = "OFF", notice = "Research evidence states are not loaded in this installation." }, 404);
            var copy = ResearchVisibleCopy(ctx, s, docId);
            if (copy is null) return Json(new { state = "unavailable", notice = NotAvailable }, 404);
            if (provision is not null && !ProvisionId.IsMatch(provision)) return Json(new { error = "provision must look like s.69 or r.22" }, 400);
            var rows = ev.All.Where(p => p.InstrumentId == docId && (provision is null || p.Provision == provision))
                .Select(p => (p.Provision, v: ev.Lookup(docId, p.Provision, d => d == docId ? copy : null)))
                .Where(x => x.v is not null)
                .OrderBy(x => x.Provision[0]).ThenBy(x => int.TryParse(new string(x.Provision[2..].TakeWhile(char.IsAsciiDigit).ToArray()), out var n) ? n : int.MaxValue)
                .ThenBy(x => x.Provision, StringComparer.Ordinal)
                .Select(x => ProvisionStateDto(x.v!, x.Provision)).ToList();
            return Json(new
            {
                doc_id = docId, title = s.VisibleDocument(docId)?.Title, copy_sha256 = copy,
                notice = ResearchSurface.Notice, authority = ResearchEvidenceView.AuthorityMarker, authority_label = ResearchEvidenceView.Label,
                file_sha256 = ev.FileSha256, provisions = rows,
            });
        });

        // The C2 treatment feed: HELD (Codex V3A-04 open). No item is ever returned from here.
        app.MapGet("/api/research/treatments", async (HttpContext ctx, AppServices s) =>
        {
            if (await User(ctx, s) is null) return Json(new { error = "auth" }, 401);
            return Json(TreatmentFeedDto());
        });

        // MIML renditions as locators only. The text decision is the app's serving decision for this principal's role
        // (MimlTextGate, parity-tested against the Python store gate by a shared truth table): always "not available" in this phase.
        app.MapGet("/api/research/miml/locators", async (HttpContext ctx, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            if (MimlTextGate.RoleOf(p.Role) is not { } role) return Json(new { error = "role" }, 403);
            if (rs.Locators is not { } locs) return Json(new { state = "OFF", notice = "MIML locators are not loaded in this installation." }, 404);
            return Json(new
            {
                notice = ResearchSurface.MimlNotice, authority = MimlLocator.AuthorityMarker, authority_label = MimlLocator.Label,
                locators = locs.Where(l => l.PublicationMode != "WITHDRAWN").Select(l =>
                {
                    var (allowed, reason) = MimlTextGate.ServingDecision(role, MimlPurpose.DISPLAY, l.PublicationMode);
                    return new
                    {
                        rendition_id = l.RenditionId, work_id = l.WorkId, format = l.Format, source_sha256 = l.SourceSha256, derived_sha256 = l.DerivedSha256,
                        pages = l.Pages, lines = l.Lines, publication_mode = l.PublicationMode, document_authority = l.DocumentAuthority,
                        may_support_statement_of_law = l.MaySupportStatementOfLaw, text_available = allowed, text_reason = reason,
                    };
                }).ToList(),
            });
        });
    }
}
