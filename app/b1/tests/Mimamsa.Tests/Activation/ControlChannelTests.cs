// C16 B06 / I-4: the local authenticated control channel. Real named pipes (Unix sockets on Linux) in-process: the
// activation engine talks to the participant only through PipeParticipantLink -> ControlChannelServer.
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;

namespace Mimamsa.Tests.Activation;

public class ControlChannelTests
{
    sealed class Rig : IAsyncDisposable
    {
        public FixtureSite Site = FixtureSite.Simple("chan", "R1", "R2", "R3");
        public ActivationParticipant P;
        public ControlChannelServer Server;
        public string Pipe = "mimamsa-activation-test-" + Guid.NewGuid().ToString("N")[..12];
        public byte[] Secret;
        public Rig()
        {
            Secret = File.ReadAllBytes(Site.Layout.ChannelKeyPath);
            P = new ActivationParticipant(new SiteInspector(Site.Layout, Site.NewReader()));
            P.LoadHead();
            Server = new ControlChannelServer(new ControlChannelOptions { PipeName = Pipe, Secret = Secret }, P);
            Server.Start();
        }
        // A generous DEADLINE, not a delay: replies arrive in milliseconds and rejected connections are closed at once
        // (EOF), so only a host under heavy load ever comes near it. Tests that expect no server pass a short one.
        public PipeParticipantLink Link(byte[]? secret = null, double timeoutSeconds = 30) =>
            new(new ControlChannelOptions { PipeName = Pipe, Secret = secret ?? Secret, Timeout = TimeSpan.FromSeconds(timeoutSeconds) });
        public ActivationEngine Engine(IParticipantLink link) => new(new ActivationEngineOptions
        {
            Site = Site.Layout, WriterId = "activator-1", Database = Site.Db, Exclusions = Site.NewReader(), Participant = link,
            Disk = new FixedDiskProbe(1L << 40),
        });
        public async ValueTask DisposeAsync() { await Server.DisposeAsync(); Site.Dispose(); }
    }

    // ---- C16-IR97-03: B06 channel protocol versions. Mixed versions are refused in both directions before anything is
    // journaled; PREPARE is never skipped (the participant refuses ENTER_SWITCHING for a transaction it never prepared).

    /// An activation tool of protocol 1: it never sends PREPARE (its Prepare reports success without a message).
    sealed class Protocol1ToolLink(IParticipantLink inner) : IParticipantLink
    {
        public PrepareAck Prepare(string txnId, string target, string to, long lockEpoch) => new(txnId, true, null);
        public SwitchAck EnterSwitching(string txnId, long lockEpoch) => inner.EnterSwitching(txnId, lockEpoch);
        public void Open(string txnId, string knowledge, string? models, long exclusionSeq, long lockEpoch) => inner.Open(txnId, knowledge, models, exclusionSeq, lockEpoch);
        public IReadOnlySet<string>? PinnedGenerations(long lockEpoch) => inner.PinnedGenerations(lockEpoch);
    }

    [Fact]
    public async Task A_protocol_2_tool_refuses_a_protocol_1_participant_before_anything_is_journaled()
    {
        await using var rig = new Rig();
        await rig.Server.DisposeAsync();
        var pipe = "mimamsa-activation-test-" + Guid.NewGuid().ToString("N")[..12];
        await using var old = new ControlChannelServer(new ControlChannelOptions { PipeName = pipe, Secret = rig.Secret, EmulateProtocol1 = true }, rig.P);
        old.Start();
        using var link = new PipeParticipantLink(new ControlChannelOptions { PipeName = pipe, Secret = rig.Secret, Timeout = TimeSpan.FromSeconds(30) });
        using var eng = rig.Engine(link);
        eng.AcquireLock();
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("PARTICIPANT_PROTOCOL_MISMATCH", ex.Code);
        Assert.Contains("protocol 1", ex.Message);
        Assert.Empty(ActivationJournal.Read(rig.Site.Layout.JournalPath).Entries);
        Assert.False(rig.P.Switching);
        Assert.True(rig.P.IsServing());
        Assert.Equal("R1", rig.Site.Layout.ReadPointer("KNOWLEDGE"));
    }

    [Fact]
    public async Task A_protocol_1_tool_that_never_sends_PREPARE_is_refused_by_the_participant_before_BEGIN()
    {
        await using var rig = new Rig();
        using var link = rig.Link();
        using var eng = rig.Engine(new Protocol1ToolLink(link));
        eng.AcquireLock();
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("PARTICIPANT_UNAVAILABLE", ex.Code);
        Assert.Contains("PARTICIPANT_NOT_PREPARED", ex.Message);
        Assert.Empty(ActivationJournal.Read(rig.Site.Layout.JournalPath).Entries);
        Assert.False(rig.P.Switching);                                   // admission never stopped
        Assert.True(rig.P.IsServing());
        Assert.Equal("R1", rig.P.LoadedKnowledge);
    }

    [Fact]
    public void An_in_process_participant_never_accepts_a_skipped_PREPARE()
    {
        var site = FixtureSite.Simple("chan-inproc", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-1", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new Protocol1ToolLink(new DirectParticipantLink(p)), Disk = new FixedDiskProbe(1L << 40),
        });
        eng.AcquireLock();
        Assert.Equal("PARTICIPANT_NOT_PREPARED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code);
        Assert.Empty(ActivationJournal.Read(site.Layout.JournalPath).Entries);
        Assert.False(p.Switching);
        // the same engine with PREPARE (protocol 2) switches normally
        eng.Options.Participant = new DirectParticipantLink(p);
        eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal("R2", p.LoadedKnowledge);
    }

    // ---- C16 round 3 (R3-03): a preparation is bound to the connection (session) that requested it and to the PREPARE
    // request generation. Real pipes; ordering established by barriers (TestAfterServe, a blocking OnPrepare).

    sealed class Teardowns
    {
        readonly List<string> _done = new();
        public void Add(string session) { lock (_done) { _done.Add(session); Monitor.PulseAll(_done); } }
        public void WaitFor(int count)
        {
            var deadline = DateTime.UtcNow + TimeSpan.FromSeconds(30);
            lock (_done)
                while (_done.Count < count)
                {
                    var left = deadline - DateTime.UtcNow;
                    Assert.True(left > TimeSpan.Zero, "connection teardown never completed");
                    Monitor.Wait(_done, left);
                }
        }
    }

    [Fact]
    public async Task R3_03_a_preparation_does_not_survive_the_disconnect_of_the_connection_that_requested_it()
    {
        await using var rig = new Rig();
        var down = new Teardowns();
        rig.Server.TestAfterServe = down.Add;
        using var eng = rig.Engine(rig.Link());
        eng.AcquireLock();
        var epoch = eng.Lease.Epoch;
        using (var first = rig.Link())
            Assert.True(first.Prepare("t1", "KNOWLEDGE", "R2", epoch).Prepared);
        down.WaitFor(1);                                                 // barrier: the PREPARE connection is torn down
        using var second = rig.Link();                                   // a new connection (new session), same holder/epoch
        var ex = Assert.Throws<ParticipantUnavailableException>(() => second.EnterSwitching("t1", epoch));
        Assert.Contains("PARTICIPANT_NOT_PREPARED", ex.Message);
        Assert.False(rig.P.Switching);
        Assert.True(rig.P.IsServing());
    }

    [Fact]
    public async Task R3_03_a_delayed_same_epoch_PREPARE_never_overwrites_a_newer_one()
    {
        await using var rig = new Rig();
        using var inLoad = new ManualResetEventSlim();
        using var finishLoad = new ManualResetEventSlim();
        rig.P.OnPrepare = (k, m) =>
        {
            if (k == "R2") { inLoad.Set(); Assert.True(finishLoad.Wait(TimeSpan.FromSeconds(30))); }
            return true;
        };
        using var eng = rig.Engine(rig.Link());
        eng.AcquireLock();
        var epoch = eng.Lease.Epoch;
        using var older = rig.Link();
        using var newer = rig.Link();
        var slow = Task.Run(() => older.Prepare("t1", "KNOWLEDGE", "R2", epoch));
        Assert.True(inLoad.Wait(TimeSpan.FromSeconds(30)));              // barrier: t1 is loading outside the lock
        Assert.True(newer.Prepare("t2", "KNOWLEDGE", "R3", epoch).Prepared);
        finishLoad.Set();
        Assert.True(slow.Wait(TimeSpan.FromSeconds(30)));
        Assert.False(slow.Result.Prepared);                              // superseded while it was loading
        Assert.True(newer.EnterSwitching("t2", epoch).AdmittedStopped);   // the newer preparation is intact
        Assert.Throws<ParticipantUnavailableException>(() => older.EnterSwitching("t1", epoch));
    }

    [Fact]
    public async Task R3_03_an_older_connection_closing_never_clears_a_newer_connections_preparation()
    {
        await using var rig = new Rig();
        var down = new Teardowns();
        rig.Server.TestAfterServe = down.Add;
        using var eng = rig.Engine(rig.Link());
        eng.AcquireLock();
        var epoch = eng.Lease.Epoch;
        using var newer = rig.Link();
        using (var older = rig.Link())
        {
            Assert.True(older.Prepare("t1", "KNOWLEDGE", "R2", epoch).Prepared);
            Assert.True(newer.Prepare("t2", "KNOWLEDGE", "R3", epoch).Prepared);
        }
        down.WaitFor(1);                                                 // barrier: the older connection is torn down
        Assert.True(newer.EnterSwitching("t2", epoch).AdmittedStopped);
    }

    [Fact]
    public async Task Activation_switches_the_participant_through_the_authenticated_pipe()
    {
        await using var rig = new Rig();
        using var link = rig.Link();
        using var eng = rig.Engine(link);
        eng.AcquireLock();
        var pin = rig.P.Pin();
        eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal("R2", rig.P.LoadedKnowledge);
        Assert.True(rig.P.IsServing());
        Assert.Equal(["R1"], link.PinnedGenerations(eng.Lease.Epoch)!);  // the old generation is still pinned
        rig.P.Unpin(pin);
        Assert.Empty(link.PinnedGenerations(eng.Lease.Epoch)!);
        Assert.Equal(0, rig.Server.Rejected);
    }

    [Fact]
    public async Task Unauthenticated_peer_is_refused_and_nothing_is_journaled()
    {
        await using var rig = new Rig();
        using var bad = rig.Link(secret: new byte[32]);
        using var eng = rig.Engine(bad);
        eng.AcquireLock();
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("PARTICIPANT_UNAVAILABLE", ex.Code);
        Assert.True(rig.Server.WaitForRejection("BAD_MAC", TimeSpan.FromSeconds(60)), "server never recorded BAD_MAC");
        Assert.Empty(ActivationJournal.Read(rig.Site.Layout.JournalPath).Entries);
        Assert.False(rig.P.Switching);
        Assert.True(rig.P.IsServing());
    }

    /// CP-1 §7.8 (7906efbe): the race between the client giving up on a refused connection and the server recording the
    /// rejection. Deterministic: the server is held, by handshake, inside the window (connection refused, rejection not
    /// yet recorded). There the old immediate assertion on LastRejectReason would see null; WaitForRejection must not
    /// return early and must observe the rejection once the server records it. No sleeps; the timeouts are deadlines.
    [Fact]
    public async Task A_rejection_recorded_after_the_client_gave_up_is_observed_by_the_handshake()
    {
        await using var rig = new Rig();
        using var reached = new ManualResetEventSlim();
        using var go = new ManualResetEventSlim();
        rig.Server.TestBeforeReject = why => { if (why == "BAD_MAC") { reached.Set(); go.Wait(TimeSpan.FromSeconds(120)); } };
        using var bad = rig.Link(secret: new byte[32]);
        using var eng = rig.Engine(bad);
        eng.AcquireLock();
        var transition = Task.Run(() => Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")));
        Assert.True(reached.Wait(TimeSpan.FromSeconds(60)), "the server never reached the rejection");
        // inside the window: the rejection is not recorded yet (what the pre-7906efbe assertion raced against)
        Assert.Null(rig.Server.LastRejectReason);
        Assert.Equal(0, Volatile.Read(ref rig.Server.Rejected));
        var waiter = Task.Run(() => rig.Server.WaitForRejection("BAD_MAC", TimeSpan.FromSeconds(60)));
        Assert.False(waiter.IsCompleted);                          // cannot return before the server records the rejection
        Assert.False(rig.Server.WaitForRejection("BAD_MAC", TimeSpan.Zero));   // nothing recorded yet: an expired wait is false
        go.Set();
        Assert.True(await waiter, "the handshake missed a rejection recorded after the wait began");
        Assert.Equal("BAD_MAC", rig.Server.LastRejectReason);
        Assert.False(rig.Server.WaitForRejection("STALE_EPOCH", TimeSpan.Zero));   // only the recorded reason satisfies it
        var ex = await transition;
        Assert.Equal("PARTICIPANT_UNAVAILABLE", ex.Code);
        Assert.Empty(ActivationJournal.Read(rig.Site.Layout.JournalPath).Entries);
        Assert.True(rig.P.IsServing());
    }

    [Fact]
    public async Task Replayed_messages_are_refused_on_another_connection_and_on_the_same_one()
    {
        await using var rig = new Rig();
        using var eng = rig.Engine(rig.Link());
        eng.AcquireLock();
        long epoch = eng.Lease.Epoch;
        // Capture a genuine message on connection A.
        using var a = rig.Link();
        a.Connected();
        var captured = ControlEnvelope.Seal(rig.Secret, "PING", new JsonObject(), epoch, a.Session!, a.NextCounter, "tool");
        Assert.NotNull(a.SendRaw(captured));                                  // accepted once
        Assert.Null(a.SendRaw(captured));                                     // same connection, same counter: dropped
        Assert.True(rig.Server.WaitForRejection("REPLAY_COUNTER", TimeSpan.FromSeconds(60)), "server never recorded REPLAY_COUNTER");
        using var b = rig.Link();
        b.Connected();
        Assert.Null(b.SendRaw(captured));                                     // another connection: other session nonce
        Assert.True(rig.Server.WaitForRejection("REPLAY_OTHER_SESSION", TimeSpan.FromSeconds(60)), "server never recorded REPLAY_OTHER_SESSION");
        Assert.False(rig.P.Switching);
    }

    [Fact]
    public async Task Lower_or_foreign_lock_epoch_is_rejected()
    {
        await using var rig = new Rig();
        using var link = rig.Link();
        using var eng = rig.Engine(link);
        eng.AcquireLock();
        eng.AcquireLock();                                                    // epoch 2
        Assert.Throws<ParticipantUnavailableException>(() => link.EnterSwitching("TX-00000001-aaaaaaaaaaaa", 1));
        Assert.True(rig.Server.WaitForRejection("STALE_EPOCH", TimeSpan.FromSeconds(60)), "server never recorded STALE_EPOCH");
        Assert.Throws<ParticipantUnavailableException>(() => link.EnterSwitching("TX-00000001-aaaaaaaaaaaa", 7));
        Assert.False(rig.P.Switching);
        link.Ping(2);
    }

    [Fact]
    public async Task Connection_from_a_process_that_is_not_the_lock_holder_is_refused_on_windows()
    {
        if (!OperatingSystem.IsWindows()) return;   // pid check is Windows-only (Linux: CurrentUserOnly socket)
        await using var rig = new Rig();
        using var link = rig.Link();
        // nobody holds the lock: the connecting process cannot be the holder
        Assert.Throws<ParticipantUnavailableException>(() => link.Ping(0));
        Assert.True(rig.Server.WaitForRejection("PEER_NOT_LOCK_HOLDER", TimeSpan.FromSeconds(60)), "server never recorded PEER_NOT_LOCK_HOLDER");
    }

    [Fact]
    public async Task Participant_lost_before_BEGIN_refuses_the_transition()
    {
        await using var rig = new Rig();
        using var link = rig.Link(timeoutSeconds: 2);   // no server: the connect attempt must give up
        using var eng = rig.Engine(link);
        eng.AcquireLock();
        await rig.Server.DisposeAsync();
        Assert.Equal("PARTICIPANT_UNAVAILABLE", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code);
        Assert.Empty(ActivationJournal.Read(rig.Site.Layout.JournalPath).Entries);
        Assert.Equal("R1", rig.Site.Layout.ReadPointer("KNOWLEDGE"));
    }
}
