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
}
