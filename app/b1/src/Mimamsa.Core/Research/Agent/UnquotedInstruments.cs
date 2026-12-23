// R1.1: matching Acts, Rules, Regulations, notifications and executive orders that the reply could not quote, named so the
// officer can open them. The reply already said how many documents were left out; an officer asking about disability
// pension could not tell that one of them was the Entitlement Rules. Nothing is quoted or summarised, no relevance is
// claimed beyond the search match, and a document with an access marking is never named (it stays in the count).
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Research.Agent;

public sealed class UnquotedInstruments
{
    public const int Max = 3;
    public const string Note = "These official documents also matched. Their text cannot be quoted here, so read the page itself.";
    public sealed record Item(string DocId, string Title, string? IssueDate, int Page, string Why);

    readonly Dictionary<string, (int Page, int First, HashSet<int> Queries)> _seen = new(StringComparer.Ordinal);
    int _order, _query;

    public int Count => _seen.Count;
    public void NextQuery() => _query++;

    /// A matching passage refused for quotation. The first page met (best ranked for the first query that found it) is kept.
    public void Refused(string docId, int page)
    {
        if (!_seen.TryGetValue(docId, out var x)) _seen[docId] = x = (page, _order++, new HashSet<int>());
        x.Queries.Add(_query);
    }

    static string? Why(DocumentRecord d) => d.QuoteRefusal switch
    {
        SourceCompleteness.RefusalOcr => "read from a scan; the text has not been checked for quotation",
        SourceCompleteness.RefusalIncomplete => "the held copy is incomplete",
        _ => null,
    };

    /// The instruments to name: found by most of the question's searches first, then in the order met; at most Max.
    /// `document` returns null for anything the caller may not see now.
    public List<Item> Named(Func<string, DocumentRecord?> document) =>
        _seen.OrderByDescending(x => x.Value.Queries.Count).ThenBy(x => x.Value.First)
            .Select(x => (Doc: document(x.Key), x.Value.Page))
            .Where(x => x.Doc is { IsStatute: true, AccessMarking: null, QuotingPermitted: false } && Why(x.Doc) is not null)
            .Take(Max).Select(x => new Item(x.Doc!.DocId, x.Doc.Title ?? x.Doc.DocId, x.Doc.IssueDate, x.Page, Why(x.Doc)!)).ToList();
}
