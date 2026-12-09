// V3 S3/S7/Q14: JSON shape of the provision list, the glossary terms used and the related-provisions list in
// /api/search. Every item states what it is (an automatic split of the held text; a printed cross-reference; a search
// glossary entry) and that it is not verified. Null when the corresponding feature is off.
using Mimamsa.Core.Search;

namespace Mimamsa.Web;

public static class ProvisionView
{
    public const string UnitState = "Provision record split automatically from the held text; heading as printed; not verified";
    public const string RelatedState = "Linked by a cross-reference printed in the held text; a lead to check, not a legal requirement";
    public const int MaxListed = 20;

    static string Link(ProvisionUnit u, SearchIndex ix) =>
        $"/d/{Uri.EscapeDataString(u.DocId)}?p={ix.Passages[u.FirstPassage].Page}&a={ix.Passages[u.FirstPassage].PassageId}&copy={ix.Docs[u.Doc].CopySha[..12]}";

    public static string Label(ProvisionUnit u) => u.Kind switch { "s" => "Section", "r" => "Rule", _ => "Regulation" } + " " + u.Number;

    public static object? List(SearchResult r, SearchIndex ix) => r.Provisions?.Take(MaxListed).Select(h => new
    {
        id = h.Unit.Id, doc_id = h.Unit.DocId, title = h.Unit.DocTitle, kind = h.Unit.Kind, number = h.Unit.Number, label = Label(h.Unit),
        heading = h.Unit.Heading, omitted_as_printed = h.Unit.Omitted, page = h.Unit.StartPage, tier = h.Tier, reasons = h.Reasons,
        role = h.Tier switch { "reference" => "resolved_reference", "reference_candidate" => "ambiguous_candidate_not_pinned", _ => "ranked_lead" },
        state = UnitState, qualification = Qualification(h.Unit, ix), link = Link(h.Unit, ix),
        open_page = ix.Passages[h.Unit.FirstPassage].Page, passage_id = ix.Passages[h.Unit.FirstPassage].PassageId,
    }).ToList();

    public const string ApplicabilityNote =
        "Text as printed in this held copy. Whether it applied, or applies, on any particular date has not been established.";
    public const string AmendmentNote =
        "The record is split automatically from one held compilation. Amendments made after that compilation, and amendment notes not split out with the text, may not be reflected; check the amendment history before relying on it.";

    /// V3A-10: source edition, recorded as-of status and amendment uncertainty carried with every provision record. The
    /// recorded corpus status is shown as recorded (with its date); it is not a statement of current law.
    public static object Qualification(ProvisionUnit u, SearchIndex ix)
    {
        var d = ix.Docs[u.Doc];
        string? Axis(string k) => d.StatusAxes[k]?["value"]?.GetValue<string>();
        return new
        {
            source_doc_id = d.DocId, source_title = d.Title, source_copy_sha256 = d.CopySha, instrument_number = d.Number,
            issue_date = d.IssueDate, effective_date = d.EffectiveDate,
            recorded_status = d.CorpusStatus, recorded_status_note = d.CorpusStatusNote, recorded_status_as_of = d.CorpusStatusAsOf,
            copy_completeness = d.Completeness, text_method = d.TextMethod,
            legal_applicability = Axis("legal_applicability") ?? "NOT_ESTABLISHED", evidence_fidelity = Axis("evidence_fidelity") ?? "NOT_RECORDED",
            record_kind = "AUTOMATED_SPLIT_NOT_VERIFIED", applicability_note = ApplicabilityNote, amendment_note = AmendmentNote,
        };
    }

    /// V3A: the explicit outcome of every provision reference in the query (resolved / ambiguous / unresolved with a
    /// reason). Null when the provision list is off; an empty list when the query typed no reference.
    public static object? References(SearchResult r) => r.ProvisionReferences?.Select(o => new
    {
        typed = o.Typed, provision_word = o.Word, number = o.Number, range = o.Range, sub = o.Sub, proviso = o.Proviso, implied_by = o.ImpliedBy,
        instrument_words = o.InstrumentWords, instrument_state = o.InstrumentState, instrument_title = o.InstrumentTitle,
        aliases = o.Aliases.Select(a => new { alias = a.Alias, held_title = a.HeldTitle }).ToList(),
        state = o.State, reason = o.Reason, message = o.Message, detail = o.Detail, read_with = o.Connector,
        sub_resolved = o.Sub is null && o.Proviso is null ? (bool?)null : false,
        units = o.Units.Select(u => u.Id).ToList(), candidates = o.Candidates.Select(u => u.Id).ToList(),
    }).ToList();

    public static object? Glossary(SearchResult r) => r.ProvisionGlossary is not { } g ? null : new
    {
        glossary_id = g.GlossaryId, version = g.Version,
        state = "Search terms added from a fixed glossary (not legally reviewed). They widen the provision list only; your words are kept.",
        entries = g.Matches.Select(m => new { id = m.Id, key = m.Key, terms = m.Terms, source = m.Source, review_state = m.ReviewState }).ToList(),
    };

    public static readonly IReadOnlyDictionary<string, string> RelationLabels = new Dictionary<string, string>
    {
        ["refers_to"] = "referred to in the text of",
        ["notes_refer_to"] = "referred to in the printed notes to",
        ["referred_to_by"] = "its text refers to",
        ["notes_referred_to_by"] = "its printed notes refer to",
    };

    public static object? Related(SearchResult r, SearchIndex ix) => r.RelatedProvisions?.Select(x => new
    {
        id = x.Unit.Id, doc_id = x.Unit.DocId, title = x.Unit.DocTitle, kind = x.Unit.Kind, number = x.Unit.Number, label = Label(x.Unit),
        heading = x.Unit.Heading, omitted_as_printed = x.Unit.Omitted, relation = x.Relation,
        relation_text = $"{RelationLabels[x.Relation]} {Label(x.Via)} of {x.Via.DocTitle} (printed: “{x.Printed}”)",
        via_id = x.Via.Id, printed = x.Printed, state = RelatedState, role = "related_lead_not_a_requirement",
        qualification = Qualification(x.Unit, ix), link = Link(x.Unit, ix),
        open_page = ix.Passages[x.Unit.FirstPassage].Page, passage_id = ix.Passages[x.Unit.FirstPassage].PassageId,
    }).ToList();
}
