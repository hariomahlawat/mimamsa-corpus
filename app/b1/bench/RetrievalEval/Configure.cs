// Search configuration under test. S1 baseline: exactly Mimamsa.Web's defaults (memory engine; provision-heading
// boost on; semantic, reranker and service preference off).
using System.Text.Json.Nodes;
using Mimamsa.Core.Search;

static class Configure
{
    public static SearchService Service(SearchIndex ix, ISet<string> flags) =>
        new(ix, _ => false) { Headings = ProvisionHeadings.Build(ix) };

    public static JsonObject Describe(SearchService s) => new()
    {
        ["provision_headings"] = s.Headings is not null, ["semantic"] = s.Semantic is not null, ["reranker"] = s.Reranker is not null,
        ["service_preference"] = null,
    };

    public static bool HasProvisions(SearchService s) => false;
    public static int? ProvisionUnitCount(SearchService s) => null;
    public static (List<string> All, List<string> ArmyOnly)? ProvisionKeys(SearchService s, SearchResult r, string act, string rules) => null;
}
