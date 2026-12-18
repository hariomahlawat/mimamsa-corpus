using Mimamsa.Core.Search;
using Mimamsa.Web;
using Xunit;

namespace Mimamsa.Tests;

/// R1.1 ranking experiment: the passage-search BM25 b defaults to the frozen 0.75; bad values and any experiment under activation are refused.
public class SearchExperimentTests
{
    static Func<string, string?> Conf(string? v) => k => k == SearchExperiment.Bm25BKey ? v : null;

    [Fact]
    public void Without_the_setting_the_frozen_value_applies()
    {
        Assert.Equal(0.75, SearchIndex.DefaultB);
        Assert.Equal(SearchIndex.DefaultB, SearchExperiment.Bm25B(Conf(null), activationEnabled: true));
        Assert.Equal(SearchIndex.DefaultB, SearchExperiment.Bm25B(Conf("0.75"), activationEnabled: true));   // the default written out is not an experiment
    }

    [Theory]
    [InlineData("0.5", 0.5)]
    [InlineData("0", 0.0)]
    [InlineData("1", 1.0)]
    public void A_development_instance_reads_the_value(string v, double b) => Assert.Equal(b, SearchExperiment.Bm25B(Conf(v), activationEnabled: false));

    [Theory]
    [InlineData("x")]
    [InlineData("-0.1")]
    [InlineData("1.5")]
    [InlineData("NaN")]
    public void Bad_values_are_refused(string v) => Assert.Throws<InvalidOperationException>(() => SearchExperiment.Bm25B(Conf(v), activationEnabled: false));

    [Fact]
    public void An_experiment_is_refused_with_activation()
    {
        var ex = Assert.Throws<InvalidOperationException>(() => SearchExperiment.Bm25B(Conf("0.5"), activationEnabled: true));
        Assert.StartsWith("SEARCH_EXPERIMENT_REFUSED", ex.Message);
    }
}
