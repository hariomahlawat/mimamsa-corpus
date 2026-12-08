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
        state = UnitState, link = Link(h.Unit, ix), open_page = ix.Passages[h.Unit.FirstPassage].Page, passage_id = ix.Passages[h.Unit.FirstPassage].PassageId,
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
        via_id = x.Via.Id, printed = x.Printed, state = RelatedState, link = Link(x.Unit, ix),
        open_page = ix.Passages[x.Unit.FirstPassage].Page, passage_id = ix.Passages[x.Unit.FirstPassage].PassageId,
    }).ToList();
}
