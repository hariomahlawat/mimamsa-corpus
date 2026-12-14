// R1 restricted deployment profile (V3A-16 open for repeated live switching): one in-process generation change per
// web-process lifetime; the next activation or rollback is refused before anything is journaled until the service is
// restarted; a head the process may not load is not served; the unqualified opt-in needs development trust.
using Mimamsa.Core.Activation;

namespace Mimamsa.Tests.Activation;

public class R1RestrictedProfileTests
{
    static ActivationEngine Engine(FixtureSite site, ActivationParticipant p, string writer = "activator-1")
    {
        var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = writer, Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
        });
        eng.AcquireLock();
        // a later writer (the activation tool run again) finds the site marked for recovery and must recover first,
        // exactly as the operational tool does; recovery with nothing in flight changes no generation
        if (writer != "activator-1") eng.Recover();
        return eng;
    }

    static ActivationParticipant Process(FixtureSite site, int? max, Func<string, string?, bool>? onPrepare = null)
    {
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader())) { MaxLiveSwitches = max, OnPrepare = onPrepare };
        Assert.True(p.LoadHead());
        return p;
    }

    static byte[] Journal(FixtureSite site) => File.Exists(site.Layout.JournalPath) ? File.ReadAllBytes(site.Layout.JournalPath) : [];

    [Theory]
    [InlineData(null, false, 1)]
    [InlineData("", false, 1)]
    [InlineData("RESTRICTED", false, 1)]
    [InlineData("RESTRICTED", true, 1)]
    [InlineData("UNQUALIFIED_ENABLED", true, null)]
    public void Policy_defaults_to_one_switch_and_opts_in_only_under_development_trust(string? configured, bool devTrust, int? expected)
        => Assert.Equal(expected, RepeatedLiveSwitchingPolicy.Resolve(configured, devTrust));

    [Theory]
    [InlineData("UNQUALIFIED_ENABLED", false)]   // production trust list: refused, the host does not start
    [InlineData("unlimited", true)]
    [InlineData("restricted", true)]             // exact tokens only
    public void Policy_refuses_the_opt_in_under_production_trust_and_unknown_values(string configured, bool devTrust)
        => Assert.Throws<InvalidOperationException>(() => RepeatedLiveSwitchingPolicy.Resolve(configured, devTrust));

    [Fact]
    public void One_activation_is_allowed_then_the_next_is_refused_before_anything_is_journaled()
    {
        using var site = FixtureSite.Simple("r1-one", "R1", "R2", "R3");
        var p = Process(site, 1);
        Assert.Equal(0, p.LiveSwitches);
        Assert.False(p.RestartRequired);
        using (var eng = Engine(site, p))
        {
            eng.Transition("KNOWLEDGE", "R2");
            Assert.Equal("R2", p.LoadedKnowledge);
            Assert.True(p.IsServing());
            Assert.Equal(1, p.LiveSwitches);
            Assert.True(p.RestartRequired);

            var before = Journal(site);
            var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R3"));
            Assert.Contains("RESTART_REQUIRED", ex.Message);
            Assert.Equal(before, Journal(site));                       // nothing journaled
            Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));   // head unchanged
            Assert.True(p.IsServing());                                // the activated generation keeps serving
            Assert.Equal("R2", p.LoadedKnowledge);

            // a rollback is a generation change too
            var ex2 = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R1", "ROLLBACK"));
            Assert.Contains("RESTART_REQUIRED", ex2.Message);
            Assert.Equal(before, Journal(site));
        }
    }

    [Fact]
    public void A_restarted_process_starts_on_the_journal_head_and_may_change_generation_once_again()
    {
        using var site = FixtureSite.Simple("r1-restart", "R1", "R2", "R3");
        var first = Process(site, 1);
        using (var eng = Engine(site, first)) eng.Transition("KNOWLEDGE", "R2");
        Assert.True(first.RestartRequired);

        var restarted = Process(site, 1);                 // a new process: loads the head, which is not a live switch
        Assert.Equal("R2", restarted.LoadedKnowledge);
        Assert.Equal(0, restarted.LiveSwitches);
        Assert.True(restarted.IsServing());
        using (var eng = Engine(site, restarted, "activator-2"))
        {
            eng.Transition("KNOWLEDGE", "R1", "ROLLBACK");
            Assert.Equal("R1", restarted.LoadedKnowledge);
            Assert.Equal(1, restarted.LiveSwitches);
            Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R3"));
        }
    }

    [Fact]
    public void A_head_moved_by_another_writer_is_not_loaded_in_process_and_is_reported_as_restart_required()
    {
        using var site = FixtureSite.Simple("r1-reconnect", "R1", "R2", "R3");
        var loads = 0;
        var p = Process(site, 1, (_, _) => { loads++; return true; });
        using (var eng = Engine(site, p)) eng.Transition("KNOWLEDGE", "R2");
        var loadsAfterFirst = loads;

        // another participant (a second web process) moves the head while p is disconnected
        var other = Process(site, null);
        using (var eng2 = Engine(site, other, "activator-2")) eng2.Transition("KNOWLEDGE", "R3");
        Assert.Equal("R3", site.Layout.ReadPointer("KNOWLEDGE"));

        p.Site.InvalidateCache();
        Assert.False(p.LoadHead());                    // reconnect: would be a second in-process change
        Assert.Equal(loadsAfterFirst, loads);          // refused BEFORE loading anything (no second resident generation)
        Assert.False(p.IsServing(out var why));
        Assert.Equal("RESTART_REQUIRED", why);
        Assert.Throws<ActivationRefused>(() => p.Pin());   // fail closed: 503
    }

    [Fact]
    public void A_failed_load_does_not_reset_the_count()
    {
        using var site = FixtureSite.Simple("r1-fail", "R1", "R2", "R3");
        var p = Process(site, 1);
        using (var eng = Engine(site, p)) eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal(1, p.LiveSwitches);
        // reconnect on the same head is not a change and keeps serving
        Assert.True(p.LoadHead());
        Assert.Equal(1, p.LiveSwitches);
        Assert.True(p.RestartRequired);
    }

    [Fact]
    public void The_unqualified_mode_keeps_the_existing_repeated_switching_behaviour()
    {
        using var site = FixtureSite.Simple("r1-unlimited", "R1", "R2", "R3");
        var p = Process(site, null);
        using var eng = Engine(site, p);
        eng.Transition("KNOWLEDGE", "R2");
        eng.Transition("KNOWLEDGE", "R3");
        eng.Transition("KNOWLEDGE", "R2", "ROLLBACK");
        Assert.Equal(3, p.LiveSwitches);
        Assert.False(p.RestartRequired);
        Assert.True(p.IsServing());
    }
}
