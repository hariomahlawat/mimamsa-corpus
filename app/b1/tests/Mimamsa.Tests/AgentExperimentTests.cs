using Mimamsa.Web;
using Xunit;

namespace Mimamsa.Tests;

/// R1.1 retrieval experiment settings: defaults equal the frozen values; bad values and any experiment under activation are refused.
public class AgentExperimentTests
{
    static Func<string, string?> Conf(params (string K, string V)[] kv) =>
        k => kv.FirstOrDefault(x => AgentExperiment.Prefix + x.K == k).V;

    [Fact]
    public void Without_settings_the_frozen_values_apply()
    {
        var e = AgentExperiment.From(Conf(), activationEnabled: true);
        Assert.True(e.IsDefault);
        Assert.Equal((3, 2, ResearchAgentHost.ImprovedJudgments), (e.LaneDivisor, e.LaneMin, e.ReserveJudgments));
        // the agent options built without an override are the same as before
        Assert.Equal(ResearchAgentHost.ImprovedJudgments, ResearchAgentHost.OptionsFor(false, true, null).ReserveJudgments);
    }

    [Fact]
    public void Settings_are_read_on_a_development_instance()
    {
        var e = AgentExperiment.From(Conf(("LaneDivisor", "2"), ("ReserveJudgments", "0")), activationEnabled: false);
        Assert.False(e.IsDefault);
        Assert.Equal((2, 2, 0), (e.LaneDivisor, e.LaneMin, e.ReserveJudgments));
        Assert.Equal(0, ResearchAgentHost.OptionsFor(false, true, null, reserveJudgments: e.ReserveJudgments).ReserveJudgments);
    }

    [Theory]
    [InlineData("LaneDivisor", "0")]
    [InlineData("LaneDivisor", "x")]
    [InlineData("ReserveJudgments", "7")]
    [InlineData("LaneMin", "-1")]
    public void Bad_values_are_refused(string key, string value) =>
        Assert.Throws<InvalidOperationException>(() => AgentExperiment.From(Conf((key, value)), activationEnabled: false));

    [Fact]
    public void An_experiment_is_refused_with_activation()
    {
        var ex = Assert.Throws<InvalidOperationException>(() => AgentExperiment.From(Conf(("ReserveJudgments", "1")), activationEnabled: true));
        Assert.StartsWith("AGENT_EXPERIMENT_REFUSED", ex.Message);
        // the default values written out explicitly are not an experiment
        Assert.True(AgentExperiment.From(Conf(("LaneDivisor", "3"), ("LaneMin", "2"), ("ReserveJudgments", "2")), activationEnabled: true).IsDefault);
    }

    /// PD-JB-01 covers evaluation builds: a site without the option shows one open list, as before.
    [Fact]
    public void Court_passages_stand_apart_only_with_the_option_and_only_when_no_judgment_is_named()
    {
        (string, bool)[] shown = [("E1", false), ("E2", true), ("E3", true)];
        var on = AgentExperiment.From(Conf(("JudgmentsApart", "1")), activationEnabled: false);
        Assert.Null(Api.CourtPassagesApart(AgentExperiment.From(Conf(), activationEnabled: true), () => false, shown));
        Assert.Equal(["E2", "E3"], Api.CourtPassagesApart(on, () => false, shown));
        Assert.Null(Api.CourtPassagesApart(on, () => true, shown));
        Assert.Null(Api.CourtPassagesApart(on, () => false, shown[..1]));
        Assert.StartsWith("AGENT_EXPERIMENT_REFUSED",
            Assert.Throws<InvalidOperationException>(() => AgentExperiment.From(Conf(("JudgmentsApart", "1")), activationEnabled: true)).Message);
    }
}
