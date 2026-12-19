using Mimamsa.Core.Search;
using Mimamsa.Web;
using Xunit;

namespace Mimamsa.Tests;

/// R1.1 provision-lookup statistics experiments (D2a, D2b, D3): parsing and refusal rules.
public class ProvisionStatisticsSettingsTests
{
    static Func<string, string?> Conf(params (string k, string v)[] kv) => k => kv.FirstOrDefault(x => x.k == k).v;
    static readonly string RefPath = Path.Combine(Path.GetTempPath(), "units.txt");
    static IEnumerable<string> Lines(string _) => new[] { "act-army-1950#s.90", "", " act-army-1950#s.91 " };

    [Fact]
    public void Without_settings_the_frozen_global_statistics_apply()
    {
        var s = SearchExperiment.Provision(Conf(), activationEnabled: true);
        Assert.True(s.IsDefault);
        Assert.Equal(ProvisionIndex.StatisticsMode.Global, s.Mode);
    }

    [Fact]
    public void Reference_mode_reads_the_unit_list()
    {
        var s = SearchExperiment.Provision(Conf((SearchExperiment.ProvisionStatisticsKey, "reference"), (SearchExperiment.ProvisionReferenceKey, RefPath)), false, Lines);
        Assert.Equal(ProvisionIndex.StatisticsMode.Reference, s.Mode);
        Assert.Equal(new[] { "act-army-1950#s.90", "act-army-1950#s.91" }, s.Reference!.OrderBy(x => x, StringComparer.Ordinal));
    }

    [Fact]
    public void Instrument_mode_needs_no_reference() =>
        Assert.Equal(ProvisionIndex.StatisticsMode.Instrument, SearchExperiment.Provision(Conf((SearchExperiment.ProvisionStatisticsKey, "Instrument")), false).Mode);

    [Theory]
    [InlineData("Reference", null, null)]            // no reference list
    [InlineData("Global", "true", null)]             // meaning reference without a list
    [InlineData("Sometimes", null, null)]            // unknown mode
    [InlineData("Reference", null, "units.txt")]     // relative path
    public void Incomplete_or_bad_settings_are_refused(string mode, string? meaning, string? path)
    {
        var kv = new List<(string, string)> { (SearchExperiment.ProvisionStatisticsKey, mode) };
        if (meaning is not null) kv.Add((SearchExperiment.ProvisionMeaningReferenceKey, meaning));
        if (path is not null) kv.Add((SearchExperiment.ProvisionReferenceKey, path));
        Assert.Throws<InvalidOperationException>(() => SearchExperiment.Provision(Conf(kv.ToArray()), false, Lines));
    }

    [Theory]
    [InlineData("Instrument", null)]
    [InlineData("Global", "dump")]
    public void Any_experiment_is_refused_with_activation(string mode, string? dump)
    {
        var kv = new List<(string, string)> { (SearchExperiment.ProvisionStatisticsKey, mode) };
        if (dump is not null) kv.Add((SearchExperiment.ProvisionUnitsDumpKey, Path.Combine(Path.GetTempPath(), "dump.txt")));
        var ex = Assert.Throws<InvalidOperationException>(() => SearchExperiment.Provision(Conf(kv.ToArray()), true, Lines));
        Assert.StartsWith("SEARCH_EXPERIMENT_REFUSED", ex.Message);
    }
}

/// D2a and D3 arithmetic on a small two-instrument index: the frozen global statistics let units added to one instrument
/// reorder another's; the reference and per-instrument statistics do not.
public class ProvisionStatisticsScoringTests
{
    sealed record Mini(List<string> Ids, List<string> Docs, List<IReadOnlyDictionary<string, int>> Tf, List<int> Len, Dictionary<string, List<int>> Post)
    {
        public static Mini Of(params (string id, string doc, string text)[] units)
        {
            var m = new Mini(new(), new(), new(), new(), new(StringComparer.Ordinal));
            foreach (var (id, doc, text) in units)
            {
                var tf = text.Split(' ').GroupBy(w => w).ToDictionary(g => g.Key, g => g.Count(), StringComparer.Ordinal);
                int u = m.Ids.Count; m.Ids.Add(id); m.Docs.Add(doc); m.Tf.Add(tf); m.Len.Add(tf.Values.Sum());
                foreach (var w in tf.Keys) (m.Post.TryGetValue(w, out var l) ? l : m.Post[w] = new()).Add(u);
            }
            return m;
        }
        public Dictionary<string, double> Scores(string q, ProvisionIndex.StatisticsMode mode, IReadOnlySet<string>? reference = null) =>
            ProvisionIndex.Score(q.Split(' '), Post, Tf, Len, Docs, Ids, mode, reference).ToDictionary(x => Ids[x.Key], x => x.Value);
    }

    static readonly (string, string, string)[] Act =
    [
        ("act#s.90", "act", "deductions from pay of officers pay penal"),
        ("act#s.36", "act", "offences on active service punishable more severely"),
        ("act#s.42", "act", "insubordination obstruction officer"),
    ];
    // a second instrument whose corrected text later splits into many more units, all using "pay"; the units already
    // held are unchanged, as in a reference generation
    static readonly (string, string, string)[] RulesFew = [("rules#r.1", "rules", "pension award")];
    static readonly (string, string, string)[] RulesMany = [.. RulesFew, .. Enumerable.Range(2, 12).Select(i => ($"rules#r.{i}", "rules", $"pension pay award clause{i}"))];
    const string Q = "pay officers active service";

    static List<string> ActOrder(Dictionary<string, double> s) =>
        s.Where(x => x.Key.StartsWith("act#")).OrderByDescending(x => x.Value).ThenBy(x => x.Key, StringComparer.Ordinal).Select(x => x.Key).ToList();

    [Fact]
    public void A_reference_of_every_unit_is_the_frozen_arithmetic()
    {
        var m = Mini.Of([.. Act, .. RulesMany]);
        Assert.Equal(m.Scores(Q, ProvisionIndex.StatisticsMode.Global),
                     m.Scores(Q, ProvisionIndex.StatisticsMode.Reference, m.Ids.ToHashSet(StringComparer.Ordinal)));
    }

    [Fact]
    public void Global_statistics_let_another_instruments_units_reorder_the_act()
    {
        // the effect D1 found: the order changes with the other instrument's unit count alone
        Assert.Equal(["act#s.90", "act#s.36"], ActOrder(Mini.Of([.. Act, .. RulesFew]).Scores(Q, ProvisionIndex.StatisticsMode.Global)));
        Assert.NotEqual(ActOrder(Mini.Of([.. Act, .. RulesFew]).Scores(Q, ProvisionIndex.StatisticsMode.Global)),
                        ActOrder(Mini.Of([.. Act, .. RulesMany]).Scores(Q, ProvisionIndex.StatisticsMode.Global)));
    }

    [Fact]
    public void Reference_statistics_reproduce_the_reference_generation_scores()
    {
        var before = Mini.Of([.. Act, .. RulesFew]); var after = Mini.Of([.. Act, .. RulesMany]);
        var refSet = before.Ids.ToHashSet(StringComparer.Ordinal);
        var a = after.Scores(Q, ProvisionIndex.StatisticsMode.Reference, refSet);
        foreach (var (id, s) in before.Scores(Q, ProvisionIndex.StatisticsMode.Global).Where(x => x.Key.StartsWith("act#")))
            Assert.Equal(s, a[id], 9);
    }

    [Fact]
    public void Per_instrument_statistics_keep_each_instruments_scores_independent_of_the_others()
    {
        var few = Mini.Of([.. Act, .. RulesFew]).Scores(Q, ProvisionIndex.StatisticsMode.Instrument);
        var many = Mini.Of([.. Act, .. RulesMany]).Scores(Q, ProvisionIndex.StatisticsMode.Instrument);
        var actOnly = Mini.Of(Act).Scores(Q, ProvisionIndex.StatisticsMode.Instrument);
        foreach (var id in Act.Select(x => x.Item1).Where(actOnly.ContainsKey))
        {
            Assert.Equal(actOnly[id], few[id], 9);
            Assert.Equal(actOnly[id], many[id], 9);
        }
    }
}
