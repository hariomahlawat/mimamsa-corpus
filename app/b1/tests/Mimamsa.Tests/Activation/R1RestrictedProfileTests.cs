// R1 restricted deployment profile (V3A-16 open for repeated live switching): one in-process generation change per
// web-process lifetime; the next activation or rollback is refused before anything is journaled until the service is
// restarted; a head the process may not load is not served; the unqualified opt-in needs development trust.
using Mimamsa.Core.Activation;
using Mimamsa.Web;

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
            Assert.Equal("RESTART_REQUIRED", ex.Code);
            Assert.Equal(before, Journal(site));                       // nothing journaled
            Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));   // head unchanged
            Assert.Equal(SiteState.OPEN, p.Site.State());               // marker untouched: no recovery needed
            Assert.True(p.IsServing());                                // the activated generation keeps serving
            Assert.Equal("R2", p.LoadedKnowledge);

            // a rollback is a generation change too
            var ex2 = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R1", "ROLLBACK"));
            Assert.Equal("RESTART_REQUIRED", ex2.Code);
            Assert.Equal(before, Journal(site));
            Assert.Equal(SiteState.OPEN, p.Site.State());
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
            Assert.Equal("RESTART_REQUIRED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R3")).Code);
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
    public void Reconnecting_on_the_generation_already_served_is_not_a_change()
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

    // ---- Fable review of the R1 enforcement (findings 1, 2, 4): the budget bounds LOADS, not only swaps.

    [Fact]
    public void An_abandoned_prepare_consumes_the_change_and_a_prepare_of_another_generation_is_refused_before_loading()
    {
        using var site = FixtureSite.Simple("r1-abandon", "R1", "R2", "R3");
        var loads = new List<string>();
        var p = Process(site, 1, (k, _) => { loads.Add(k); return true; });
        loads.Clear();   // the start-up load is not a change
        using var eng = Engine(site, p);
        var epoch = eng.Lease.Epoch;
        Assert.True(p.Prepare("TX-ABANDONED-1", "KNOWLEDGE", "R2", epoch).Prepared);   // the tool dies after PREPARE
        Assert.Equal(["R2"], loads);
        Assert.Equal(1, p.ChangeAttempts);
        Assert.True(p.RestartRequired);
        var ack = p.Prepare("TX-ABANDONED-2", "KNOWLEDGE", "R3", epoch);
        Assert.False(ack.Prepared);
        Assert.Equal("RESTART_REQUIRED", ack.Reason);
        Assert.Equal(["R2"], loads);                                    // R3 was never loaded
        var before = Journal(site);
        Assert.Equal("RESTART_REQUIRED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R3")).Code);
        Assert.Equal(before, Journal(site));
        Assert.Equal(["R2"], loads);
        // the one target already loaded may still be activated (no further load), and that is the process's change
        eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal("R2", p.LoadedKnowledge);
        Assert.Equal(1, p.LiveSwitches);
        Assert.True(p.IsServing());
    }

    [Fact]
    public void A_failed_load_consumes_the_change_and_is_not_retried_in_process()
    {
        using var site = FixtureSite.Simple("r1-fail", "R1", "R2", "R3");
        var loads = new List<string>();
        var p = Process(site, 1, (k, _) => { loads.Add(k); return k != "R2"; });   // R2 fails to load or verify
        loads.Clear();
        using var eng = Engine(site, p);
        var before = Journal(site);
        Assert.Equal("PARTICIPANT_NOT_PREPARED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code);
        Assert.Equal(["R2"], loads);
        Assert.Equal(1, p.ChangeAttempts);
        Assert.Equal(0, p.LiveSwitches);
        Assert.True(p.IsServing());                                     // R1 keeps serving
        Assert.Equal("R1", p.LoadedKnowledge);
        // neither another generation nor a retry of the failed one is loaded in this process
        Assert.Equal("RESTART_REQUIRED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R3")).Code);
        Assert.Equal("RESTART_REQUIRED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code);
        Assert.Equal(["R2"], loads);
        Assert.Equal(before, Journal(site));
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
    }

    [Fact]
    public void The_start_up_generation_is_the_baseline_even_when_the_participant_start_up_load_failed()
    {
        using var site = FixtureSite.Simple("r1-seed", "R1", "R2", "R3");
        // the host loaded R1 at start-up; the participant's own LoadHead did not succeed (e.g. the site was not OPEN)
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader())) { MaxLiveSwitches = 1 };
        p.SeedStartupGeneration("R1", site.Layout.ReadPointer("MODELS"));
        Assert.Throws<InvalidOperationException>(() => p.SeedStartupGeneration("R1", null));   // once only
        using var eng = Engine(site, p);
        eng.Transition("KNOWLEDGE", "R2");                               // the one change (R1 -> R2)
        Assert.Equal(1, p.LiveSwitches);
        Assert.Equal("RESTART_REQUIRED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R3")).Code);
        Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));
    }

    [Fact]
    public void The_host_caps_load_attempts_independently_of_the_participant()
    {
        var loaded = new List<string>();
        var host = new GenerationHost(id => { loaded.Add(id); if (id == "R2") throw new IOException("synthetic load failure"); return new GenerationSlot { Id = id }; })
        { MaxLoadAttempts = 1, BudgetWait = TimeSpan.FromSeconds(1) };
        host.Install(new GenerationSlot { Id = "R1" });                 // start-up slot: not an attempt
        Assert.True(host.Prepare("R1"));                                // resident: no load
        Assert.False(host.Prepare("R2"));                               // the one attempt, failed
        Assert.False(host.Prepare("R3"));                               // refused without loading
        Assert.False(host.Prepare("R2"));                               // a retry is an attempt too
        Assert.Equal(["R2"], loaded);
        Assert.Equal(1, host.LoadAttempts);
        Assert.Equal("R1", host.Current!.Id);

        var ok = new GenerationHost(id => new GenerationSlot { Id = id }) { MaxLoadAttempts = 1 };
        ok.Install(new GenerationSlot { Id = "R1" });
        Assert.True(ok.Prepare("R2"));
        Assert.True(ok.Prepare("R2"));                                  // the prepared target stays usable
        Assert.True(ok.Switch("R2"));
        Assert.False(ok.Prepare("R1"));                                 // rollback to a released slot needs a restart
        var unlimited = new GenerationHost(id => new GenerationSlot { Id = id });
        unlimited.Install(new GenerationSlot { Id = "R1" });
        Assert.True(unlimited.Prepare("R2")); Assert.True(unlimited.Switch("R2")); Assert.True(unlimited.Prepare("R3"));
    }

    [Fact]
    public void An_unservable_start_up_slot_does_not_use_up_the_one_change_at_the_host()
    {
        // Fable re-review N1: no slot installed at start-up; the participant's start-up load of the same key is exempt once
        var loaded = new List<string>();
        var host = new GenerationHost(id => { loaded.Add(id); if (id == "R1") throw new IOException("synthetic: model not servable"); return new GenerationSlot { Id = id }; })
        { MaxLoadAttempts = 1, BudgetWait = TimeSpan.FromSeconds(1) };
        host.ExemptStartupLoad("R1");
        Assert.Throws<InvalidOperationException>(() => host.ExemptStartupLoad("R1"));   // once only
        Assert.False(host.Prepare("R1"));             // start-up load fails again: exempt
        Assert.Equal(0, host.LoadAttempts);
        Assert.True(host.Prepare("R2"));              // the recovery activation remains possible
        Assert.True(host.Switch("R2"));
        Assert.Equal(1, host.LoadAttempts);
        Assert.False(host.Prepare("R1"));             // the exemption is used: a further load is refused
        Assert.False(host.Prepare("R3"));
        Assert.Equal(["R1", "R2"], loaded);
    }

    [Fact]
    public void A_roll_forward_open_without_prepare_is_the_one_change_and_then_further_heads_are_refused()
    {
        // Fable re-review N2: OPEN on a restricted participant with no OnPrepare (direct link) after another writer moved
        // the head: the first change is allowed (reserved once, not twice); a later head is refused
        using var site = FixtureSite.Simple("r1-open", "R1", "R2", "R3");
        var p = Process(site, 1);
        var other = Process(site, null);
        using (var eng2 = Engine(site, other, "activator-2"))
        {
            eng2.Transition("KNOWLEDGE", "R2");
            Assert.True(p.Open("TX-ROLL-1", "R2", site.Layout.ReadPointer("MODELS"), 0, eng2.Lease.Epoch));
            Assert.Equal("R2", p.LoadedKnowledge);
            Assert.Equal(1, p.LiveSwitches);
            eng2.Transition("KNOWLEDGE", "R3");
            Assert.False(p.Open("TX-ROLL-2", "R3", site.Layout.ReadPointer("MODELS"), 0, eng2.Lease.Epoch));
            Assert.False(p.IsServing(out var why));
            Assert.Equal("RESTART_REQUIRED", why);
            Assert.Equal(1, p.LiveSwitches);
        }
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
