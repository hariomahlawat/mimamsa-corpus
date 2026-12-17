// C16 independent re-review (PR #101 review 6208360108, 2026-12-06): activation-side residual conditions.
//  - C16-RR-05: a PREPARE is bound to (lock epoch, transaction, target pair). A stale PREPARE that finishes after a
//    takeover must neither overwrite the newer writer's preparation nor authorise ENTER_SWITCHING under the new epoch.
//  - C16-IR97-03 (b): the tool refuses a participant announcing an unsupported FUTURE protocol version, not only an
//    older one (no compatibility is negotiated).
//  - C16-IR101-01 (a): a keep-alive failure latched before BEGIN is checked INSIDE the guard that writes BEGIN.
//  - C16-IR101-01 (b): a writer that can no longer append ABORTED reports the transaction as left in flight (recovery
//    required), never as aborted.
//  - C16-IR101-02 (a, d): the scope's first heartbeat is bounded; a writer whose beat is stuck is POISONED: no further
//    authorised action, and its external lock and lease are never disposed concurrently with the running beat.
// Every interleaving is barrier-controlled (events and step hooks), not timing-based.
using System.IO.Pipes;
using System.Text;
using Mimamsa.Core.Activation;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests;

public class C16RrActivationTests
{
    static long Now() => DateTimeOffset.UtcNow.ToUnixTimeSeconds();

    static WriterLease Lease(FixtureSite site, string id, long clockOffset = 0)
    {
        var l = new WriterLease(site.Layout, id, () => Now() + clockOffset, 30);
        l.Acquire(() => { });
        return l;
    }

    // ------------------------------------------------------------------ RR-05

    [Fact]
    public void RR05_a_stale_prepare_finishing_after_a_takeover_neither_overwrites_nor_authorises()
    {
        using var site = FixtureSite.Simple("rr05-stale", "R1", "R2", "R3");
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var entered = new ManualResetEventSlim();
        using var release = new ManualResetEventSlim();
        p.OnPrepare = (k, _) => { if (k == "R2") { entered.Set(); release.Wait(); } return true; };

        using var w1 = Lease(site, "writer-1");                          // epoch 1
        var stale = Task.Run(() => p.Prepare("T-stale", "KNOWLEDGE", "R2", w1.Epoch));
        Assert.True(entered.Wait(TimeSpan.FromSeconds(10)));              // writer 1's PREPARE is loading R2
        using var w2 = Lease(site, "writer-2", clockOffset: 1000);       // takeover: epoch 2
        Assert.Equal(2, w2.Epoch);
        Assert.True(p.Prepare("T-new", "KNOWLEDGE", "R3", w2.Epoch).Prepared);
        release.Set();                                                    // the stale PREPARE finishes now

        // the stale PREPARE is refused (its epoch was superseded while it loaded) ...
        var staleOutcome = Record.Exception(() => stale.GetAwaiter().GetResult());
        Assert.Equal("STALE_EPOCH", Assert.IsType<ActivationRefused>(staleOutcome).Code);
        // ... it cannot authorise ENTER_SWITCHING under the new epoch ...
        Assert.Equal("PARTICIPANT_NOT_PREPARED", Assert.Throws<ActivationRefused>(() => p.EnterSwitching("T-stale", w2.Epoch)).Code);
        // ... and the newer writer's preparation survives
        Assert.True(p.EnterSwitching("T-new", w2.Epoch).AdmittedStopped);
    }

    [Fact]
    public void RR05_a_repeated_transaction_id_prepared_under_an_older_epoch_is_not_reused()
    {
        using var site = FixtureSite.Simple("rr05-repeat", "R1", "R2", "R3");
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var w1 = Lease(site, "writer-1");
        Assert.True(p.Prepare("T1", "KNOWLEDGE", "R2", w1.Epoch).Prepared);
        using var w2 = Lease(site, "writer-2", clockOffset: 1000);       // takeover before ENTER_SWITCHING
        // the new writer derives the same transaction id but never prepared it: refused
        Assert.Equal("PARTICIPANT_NOT_PREPARED", Assert.Throws<ActivationRefused>(() => p.EnterSwitching("T1", w2.Epoch)).Code);
        Assert.True(p.Prepare("T1", "KNOWLEDGE", "R2", w2.Epoch).Prepared);
        Assert.True(p.EnterSwitching("T1", w2.Epoch).AdmittedStopped);
    }

    [Fact]
    public void RR05_a_lost_channel_clears_the_preparation()
    {
        using var site = FixtureSite.Simple("rr05-lost", "R1", "R2");
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var w1 = Lease(site, "writer-1");
        Assert.True(p.Prepare("T1", "KNOWLEDGE", "R2", w1.Epoch).Prepared);
        p.ChannelLost();
        Assert.Equal("PARTICIPANT_NOT_PREPARED", Assert.Throws<ActivationRefused>(() => p.EnterSwitching("T1", w1.Epoch)).Code);
    }

    // ------------------------------------------------------------------ IR97-03 (b)

    [Fact]
    public void IR97_03b_a_participant_announcing_a_future_protocol_is_refused()
    {
        var pipe = "mimamsa-rr-proto-" + Guid.NewGuid().ToString("N")[..12];
        var secret = new byte[32];
        using var server = new NamedPipeServerStream(pipe, PipeDirection.InOut, 1, PipeTransmissionMode.Byte, PipeOptions.Asynchronous);
        var serve = Task.Run(async () =>
        {
            await server.WaitForConnectionAsync();
            var w = new StreamWriter(server, new UTF8Encoding(false)) { NewLine = "\n", AutoFlush = true };
            await w.WriteLineAsync($"{{\"type\":\"HELLO\",\"session\":\"{new string('a', 64)}\",\"protocol\":{ControlChannelOptions.Protocol + 1},\"capabilities\":[\"PREPARE\"]}}");
            var r = new StreamReader(server, new UTF8Encoding(false));
            try { await r.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(5)); } catch (Exception) { }
            server.Disconnect();
        });
        using var link = new PipeParticipantLink(new ControlChannelOptions { PipeName = pipe, Secret = secret, Timeout = TimeSpan.FromSeconds(5) });
        var ex = Assert.ThrowsAny<Exception>(() => link.Prepare("T1", "KNOWLEDGE", "R2", 1));
        Assert.IsType<ParticipantProtocolMismatchException>(ex);
        Assert.Contains("PARTICIPANT_PROTOCOL_MISMATCH", ex.Message);
        serve.Wait(TimeSpan.FromSeconds(10));
    }

    // ------------------------------------------------------------------ IR101-01 / IR101-02 helpers

    /// An external writer lock whose Verify can be made to block (a stalled database round trip). Records whether it
    /// was disposed while a Verify was running (IR101-02 (d)).
    sealed class StallableExternalLock : IExternalWriterLock
    {
        public readonly ManualResetEventSlim Release = new(true);
        public readonly ManualResetEventSlim InVerify = new(false);
        int _verifying;
        public volatile bool DisposedDuringVerify;
        public volatile bool Disposed;
        public bool TryAcquire(bool takeover) => true;
        public void Verify()
        {
            Interlocked.Increment(ref _verifying);
            try { if (!Release.IsSet) InVerify.Set(); Release.Wait(); }
            finally { Interlocked.Decrement(ref _verifying); }
        }
        public void Dispose()
        {
            if (Volatile.Read(ref _verifying) > 0) DisposedDuringVerify = true;
            Disposed = true;
        }
    }

    static (FixtureSite site, ActivationParticipant p, ActivationEngine eng) Rig(string label, IExternalWriterLock? ext = null, IParticipantLink? link = null,
        TimeSpan? period = null)
    {
        var site = FixtureSite.Simple(label, "R1", "R2", "R3");
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-rr", Database = site.Db, Exclusions = site.NewReader(),
            Participant = link ?? new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
            StaleAfterSeconds = 30, KeepAlivePeriod = period ?? TimeSpan.FromMilliseconds(100), ExternalLock = ext,
        });
        return (site, p, eng);
    }

    static byte[] JournalBytes(FixtureSite site) => File.Exists(site.Layout.JournalPath) ? File.ReadAllBytes(site.Layout.JournalPath) : [];

    // ------------------------------------------------------------------ IR101-01 (a)

    [Fact]
    public void IR101_01a_a_beat_failing_after_the_last_check_outside_the_guard_still_prevents_BEGIN()
    {
        // Barrier: at PRE_BEGIN (after ENTER_SWITCHING and the last keep-alive check made outside the guard) a beat is
        // made to fail and the test waits until that failed beat has run. The check inside the BEGIN guard must see it.
        var (site, _, eng) = Rig("ir101-01a");
        using var _s = site;
        using var _e = eng;
        eng.AcquireLock();
        using var failed = new ManualResetEventSlim();
        int armed = 0;
        eng.Lease.HeartbeatWriteHook = () =>
        {
            if (Volatile.Read(ref armed) == 1 && Interlocked.Exchange(ref armed, 2) == 1) { failed.Set(); throw new IOException("injected heartbeat fault"); }
        };
        eng.Options.StepHook = step =>
        {
            if (step != "PRE_BEGIN") return;
            Volatile.Write(ref armed, 1);
            Assert.True(failed.Wait(TimeSpan.FromSeconds(10)));
            // no sleep (round 3, R3-01): the failed beat latches under the keep-alive gate, which BEGIN's commit waits for
        };
        var before = JournalBytes(site);
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("KEEPALIVE_FAILED", ex.Code);
        Assert.Equal(before, JournalBytes(site));                  // refused before BEGIN: nothing journaled
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
    }

    [Fact]
    public void R3_01_a_beat_that_failed_but_has_not_yet_latched_still_prevents_BEGIN()
    {
        // Round 3 (R3-01): the disputed interleaving itself, by barrier, with no sleep. A beat faults inside the guard; the
        // guard is released as the exception unwinds; the beat thread is then HELD in its failure path before it latches
        // (BeatFailureHook). The engine proceeds to BEGIN in exactly that window. BEGIN must not be journaled: the failure
        // and the commitment are serialised by one synchronisation point on the keep-alive scope. The beat is released
        // as soon as the engine reaches either the commit gate (fixed) or the marker write inside the guard (the defect).
        var (site, _, eng) = Rig("r3-01");
        using var _s = site;
        using var _e = eng;
        eng.AcquireLock();
        using var inGap = new ManualResetEventSlim();
        using var release = new ManualResetEventSlim();
        int armed = 0;
        eng.Lease.HeartbeatWriteHook = () =>
        {
            if (Interlocked.CompareExchange(ref armed, 2, 1) == 1) throw new IOException("injected heartbeat fault");
        };
        eng.Lease.BeatFailureHook = () =>
        {
            if (Volatile.Read(ref armed) != 2) return;
            inGap.Set();                                            // failed, guard released, not yet latched
            Assert.True(release.Wait(TimeSpan.FromSeconds(30)));
        };
        eng.Options.StepHook = step =>
        {
            if (step == "PRE_BEGIN")
            {
                Volatile.Write(ref armed, 1);
                Assert.True(inGap.Wait(TimeSpan.FromSeconds(30)));   // barrier: the beat is in the gap
            }
            else if (step is "BEGIN:gate-wait" or "BEGIN:marker") release.Set();
        };
        var before = JournalBytes(site);
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        release.Set();
        Assert.Equal("KEEPALIVE_FAILED", ex.Code);
        Assert.Equal(before, JournalBytes(site));                  // no BEGIN after the failure: nothing journaled
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
    }

    // ------------------------------------------------------------------ IR101-01 (b)

    [Fact]
    public void IR101_01b_a_writer_that_cannot_append_ABORTED_reports_the_transaction_in_flight()
    {
        var (site, p, eng) = Rig("ir101-01b");
        using var _s = site;
        using var _e = eng;
        eng.AcquireLock();
        ActivationEngine? eng2 = null;
        eng.Options.StepHook = step =>
        {
            if (step != "BEGIN") return;
            // takeover after BEGIN: writer 1's beats are refused and it can no longer journal anything
            eng2 = new ActivationEngine(new ActivationEngineOptions
            {
                Site = site.Layout, WriterId = "activator-2", Database = site.Db, Exclusions = site.NewReader(),
                Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40), Clock = () => Now() + 1000,
            });
            Assert.True(eng2.AcquireLock());
            Thread.Sleep(400);   // several keep-alive periods: the refused beat is latched (either path is asserted below)
        };
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("RECOVERY_REQUIRED", ex.Code);
        Assert.Contains("in flight", ex.Message);
        var j = ActivationJournal.Read(site.Layout.JournalPath);
        Assert.NotNull(j.InFlight);                                // BEGIN only: no ABORTED, no DECIDED
        Assert.DoesNotContain(j.Entries, e => e.Step is "ABORTED" or "DECIDED");
        using (eng2!)
        {
            Assert.True(eng2.NeedsRecovery());
            eng2.Recover();
            Assert.Null(ActivationJournal.Read(site.Layout.JournalPath).InFlight);
            Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
            Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
        }
    }

    // ------------------------------------------------------------------ IR101-02 (a)

    [Fact]
    public void IR101_02a_the_first_heartbeat_of_a_keepalive_is_bounded()
    {
        var ext = new StallableExternalLock();
        var (site, _, eng) = Rig("ir101-02a", ext);
        using var _s = site;
        eng.AcquireLock();
        ext.Release.Reset();                                       // the FIRST beat blocks in external verification
        var start = Task.Run(() => eng.Lease.KeepAlive(TimeSpan.FromMilliseconds(100), joinTimeout: TimeSpan.FromMilliseconds(500)));
        try
        {
            Assert.True(Task.WhenAny(start, Task.Delay(TimeSpan.FromSeconds(5))).Result == start, "KeepAlive() did not return within its bound");
            var ex = Assert.IsType<ActivationRefused>(start.Exception?.InnerException);
            Assert.Equal("WRITER_POISONED", ex.Code);                // C16 round 3 (R3-06): poisoned => exit 4
            Assert.Contains("KEEPALIVE_STUCK", ex.Message);
            Assert.Equal("WRITER_POISONED", Assert.Throws<ActivationRefused>(() => eng.Lease.Authorised(() => { })).Code);
        }
        finally { ext.Release.Set(); Task.WhenAny(start, Task.Delay(TimeSpan.FromSeconds(10))).Wait(); eng.Dispose(); }
    }

    // ------------------------------------------------------------------ IR101-02 (b, d)

    [Fact]
    public void IR101_02d_a_stuck_beat_poisons_the_writer_and_its_external_lock_is_not_disposed_under_it()
    {
        var ext = new StallableExternalLock();
        var (site, _, eng) = Rig("ir101-02d", ext);
        using var _s = site;
        eng.AcquireLock();
        // the first beat must succeed here, also on a slow runner
        var scope = eng.Lease.KeepAlive(TimeSpan.FromMilliseconds(100), joinTimeout: TimeSpan.FromSeconds(3));
        ext.Release.Reset();
        Assert.True(ext.InVerify.Wait(TimeSpan.FromSeconds(10)));   // barrier: a beat is now blocked inside Verify
        scope.Dispose();
        Assert.Equal("KEEPALIVE_STUCK", scope.Failure?.Code);
        // poisoned: no further authorised action by this writer (the stuck beat holds LOCK.guard; nothing may queue)
        Assert.Equal("WRITER_POISONED", Assert.Throws<ActivationRefused>(() => eng.Lease.Authorised(() => { })).Code);
        Assert.Equal("WRITER_POISONED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code);
        eng.Dispose();                                               // as the CLI does on its way out
        Assert.False(ext.DisposedDuringVerify, "the external lock was disposed while the stuck beat was using it");
        ext.Release.Set();
    }

    // ------------------------------------------------------------------ IR101-02 (c, e): process-level recovery

    [Fact]
    public void R3_06_a_stuck_first_beat_poisons_the_writer_and_the_process_exits_4_by_itself()
    {
        // Round 3 (R3-06): the first keep-alive beat never finishes. The refusal reported is WRITER_POISONED and the
        // CLI exit code is 4 (the shared ActivationCli.ExitCodeFor mapping), so the operator contract for a poisoned
        // writer holds from the first beat on. The process then exits by itself; the OS releases its guard and another
        // writer takes over and recovers.
        using var site = FixtureSite.Simple("r3-06", "R1", "R2");
        using var stuck = Proc.Start(Proc.HostDll, ["stuck-first-beat", "--site", site.Layout.Root]);
        var code = stuck.Exit();          // waits for exit AND end of the redirected output: the process exits by itself
        string line;
        lock (stuck.All) line = Assert.Single(stuck.All, l => l.StartsWith("REFUSED", StringComparison.Ordinal));
        Assert.Equal("REFUSED WRITER_POISONED", line);
        Assert.Equal(4, code);
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        using var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-recover", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
            Clock = () => Now() + 1000,
        });
        Assert.True(eng.AcquireLock());
        eng.Recover();
        Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
        p.LoadHead();
        eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));
    }

    [Fact]
    public void IR101_02e_a_process_whose_heartbeat_is_stuck_blocks_the_site_until_it_is_terminated_then_recovery_succeeds()
    {
        using var site = FixtureSite.Simple("ir101-02e", "R1", "R2");
        using var stuck = Proc.Start(Proc.HostDll, ["stuck-heartbeat", "--site", site.Layout.Root]);
        var line = stuck.WaitFor(l => l.StartsWith("STUCK", StringComparison.Ordinal));
        Assert.Equal("STUCK KEEPALIVE_STUCK WRITER_POISONED", line);
        // the stuck beat holds LOCK.guard in the other process: no writer can act on the site
        Assert.Equal("LOCK_CONTENDED", Assert.Throws<ActivationRefused>(() => WriterLease.UnderGuard(site.Layout, () => 0, TimeSpan.FromSeconds(1))).Code);
        // supervised termination: the process is killed (the CLI exits by itself with code 4); the OS releases the guard
        stuck.Kill();
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        using var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-recover", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
            Clock = () => Now() + 1000,                      // the poisoned writer's heartbeat is stale (it writes none)
        });
        Assert.True(eng.AcquireLock());                     // takeover: recovery required
        eng.Recover();
        Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
        p.LoadHead();
        eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));
    }
}
