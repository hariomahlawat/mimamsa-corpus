namespace Mimamsa.Core.Search;

/// PREREG_AG (development only): provisions that separate searches, or the word and meaning rankings, found independently.
public static class ProvisionAgreement
{
    /// mode 1: found by at least two different searches; 2: found both by words and by meaning; 3: both conditions.
    /// Order: number of agreeing (search, method) pairs, best rank, unit id.
    public static List<ProvisionUnit> Select(IEnumerable<(ProvisionUnit Unit, string Query, bool ByMeaning, int Rank)> found, int mode) =>
        found.GroupBy(f => f.Unit.Id, StringComparer.Ordinal)
             .Select(g => (g.First().Unit, Searches: g.Select(f => f.Query).Distinct(StringComparer.Ordinal).Count(), Methods: g.Select(f => f.ByMeaning).Distinct().Count(),
                           Pairs: g.Select(f => (f.Query, f.ByMeaning)).Distinct().Count(), Best: g.Min(f => f.Rank)))
             .Where(x => mode switch { 1 => x.Searches >= 2, 2 => x.Methods == 2, 3 => x.Searches >= 2 && x.Methods == 2, _ => false })
             .OrderByDescending(x => x.Pairs).ThenBy(x => x.Best).ThenBy(x => x.Unit.Id, StringComparer.Ordinal).Select(x => x.Unit).ToList();
}
