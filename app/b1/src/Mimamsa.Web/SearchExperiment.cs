// R1.1 ranking experiment (development only). exp18/exp18c (19 Dec): on single-word searches BM25 orders equally frequent hits by
// passage length alone, so long vision-transcribed passages lose rank. This setting lets a development instance vary the
// passage-search length normalisation b for measurement:
//   Mimamsa:Search:Experimental:Bm25B   0.0 to 1.0 (default 0.75, the frozen value)
//   Mimamsa:Search:Experimental:Bm25AvgLen   a positive average passage length (default: the index's own), a diagnostic that
//     separates the effect of the global average from the effect of a passage's own length
// The provision and Manual indexes keep their own b. A non-default value is refused when activation is enabled.
namespace Mimamsa.Web;

public static class SearchExperiment
{
    public const string Bm25BKey = "Mimamsa:Search:Experimental:Bm25B";
    public const string Bm25AvgLenKey = "Mimamsa:Search:Experimental:Bm25AvgLen";

    public static double Bm25B(Func<string, string?> conf, bool activationEnabled)
    {
        if (conf(Bm25BKey) is not { Length: > 0 } v) return Mimamsa.Core.Search.SearchIndex.DefaultB;
        if (!double.TryParse(v.Trim(), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var b)
            || double.IsNaN(b) || b < 0 || b > 1)
            throw new InvalidOperationException($"{Bm25BKey} must be a number from 0 to 1");
        if (activationEnabled && b != Mimamsa.Core.Search.SearchIndex.DefaultB)
            throw new InvalidOperationException("SEARCH_EXPERIMENT_REFUSED: " + Bm25BKey + " is a development setting and is refused with activation enabled");
        return b;
    }

    public static double? Bm25AvgLen(Func<string, string?> conf, bool activationEnabled)
    {
        if (conf(Bm25AvgLenKey) is not { Length: > 0 } v) return null;
        if (!double.TryParse(v.Trim(), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var a)
            || double.IsNaN(a) || double.IsInfinity(a) || a <= 0)
            throw new InvalidOperationException($"{Bm25AvgLenKey} must be a positive number");
        if (activationEnabled)
            throw new InvalidOperationException("SEARCH_EXPERIMENT_REFUSED: " + Bm25AvgLenKey + " is a development setting and is refused with activation enabled");
        return a;
    }

    // R1.1 provision-lookup statistics (Opus/Fable pre-registration D2a, D2b, D3; development only):
    //   Mimamsa:Search:Experimental:ProvisionStatistics        Global (default) | Reference (D2a) | Instrument (D3)
    //   Mimamsa:Search:Experimental:ProvisionReference         absolute path of a unit-id list (one per line), for Reference and D2b
    //   Mimamsa:Search:Experimental:ProvisionMeaningReference  true: only reference units take part in the meaning ranking (D2b)
    //   Mimamsa:Search:Experimental:ProvisionUnitsDump         absolute path: write this generation's provision unit ids at start-up
    public const string ProvisionStatisticsKey = "Mimamsa:Search:Experimental:ProvisionStatistics",
        ProvisionReferenceKey = "Mimamsa:Search:Experimental:ProvisionReference",
        ProvisionMeaningReferenceKey = "Mimamsa:Search:Experimental:ProvisionMeaningReference",
        ProvisionUnitsDumpKey = "Mimamsa:Search:Experimental:ProvisionUnitsDump";

    public sealed record ProvisionSettings(Mimamsa.Core.Search.ProvisionIndex.StatisticsMode Mode, IReadOnlySet<string>? Reference,
                                           bool MeaningReference, string? UnitsDump)
    {
        public bool IsDefault => Mode == Mimamsa.Core.Search.ProvisionIndex.StatisticsMode.Global && !MeaningReference && UnitsDump is null;
    }

    public static ProvisionSettings Provision(Func<string, string?> conf, bool activationEnabled, Func<string, IEnumerable<string>>? readLines = null)
    {
        var mode = Mimamsa.Core.Search.ProvisionIndex.StatisticsMode.Global;
        if (conf(ProvisionStatisticsKey) is { Length: > 0 } m
            && !Enum.TryParse(m.Trim(), ignoreCase: true, out mode))
            throw new InvalidOperationException($"{ProvisionStatisticsKey} must be Global, Reference or Instrument");
        bool meaningRef = conf(ProvisionMeaningReferenceKey) is { Length: > 0 } mr
            && (bool.TryParse(mr.Trim(), out var b) ? b : throw new InvalidOperationException($"{ProvisionMeaningReferenceKey} must be true or false"));
        string? Abs(string key) => conf(key) is { Length: > 0 } v
            ? (Path.IsPathFullyQualified(v.Trim()) ? v.Trim() : throw new InvalidOperationException($"{key} must be an absolute file path")) : null;
        var refPath = Abs(ProvisionReferenceKey); var dump = Abs(ProvisionUnitsDumpKey);
        if ((mode == Mimamsa.Core.Search.ProvisionIndex.StatisticsMode.Reference || meaningRef) && refPath is null)
            throw new InvalidOperationException($"{ProvisionReferenceKey} is required for the Reference statistics and the meaning reference");
        IReadOnlySet<string>? reference = refPath is null ? null
            : (readLines ?? File.ReadLines)(refPath).Select(x => x.Trim()).Where(x => x.Length > 0).ToHashSet(StringComparer.Ordinal);
        if (reference is { Count: 0 }) throw new InvalidOperationException($"{ProvisionReferenceKey} lists no unit ids");
        var s = new ProvisionSettings(mode, reference, meaningRef, dump);
        if (activationEnabled && !s.IsDefault)
            throw new InvalidOperationException("SEARCH_EXPERIMENT_REFUSED: Mimamsa:Search:Experimental:Provision* are development settings and are refused with activation enabled");
        return s;
    }
}
