// C16 B06 unit tests: Ed25519 verification, the I-6 exclusion reader (including a store written by the Python
// ExclusionStore), the journal (torn tail, corruption, chain, epochs), the writer lease, retention and the reader
// pins / response boundary.
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;

namespace Mimamsa.Tests.Activation;

public class Ed25519Tests
{
    static byte[] H(string s) => Convert.FromHexString(s);

    // RFC 8032 section 7.1, TEST 1 and TEST 2.
    [Theory]
    [InlineData("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60", "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")]
    [InlineData("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb", "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")]
    public void Rfc8032_vectors_sign_and_verify(string seed, string pub, string msg, string sig)
    {
        var (p, sign) = DevEd25519.FromSeed(H(seed));
        Assert.Equal(pub, Convert.ToHexString(p).ToLowerInvariant());
        Assert.Equal(sig, Convert.ToHexString(sign(H(msg))).ToLowerInvariant());
        Assert.True(Ed25519.Verify(H(pub), H(msg), H(sig)));
    }

    [Fact]
    public void Tampered_message_key_signature_and_non_canonical_S_are_rejected()
    {
        var k = new DevRegisterKey();
        var msg = Encoding.UTF8.GetBytes("exclusion update");
        var sig = k.Sign(msg);
        Assert.True(Ed25519.Verify(k.Public, msg, sig));
        Assert.False(Ed25519.Verify(k.Public, Encoding.UTF8.GetBytes("exclusion updatE"), sig));
        var bad = (byte[])sig.Clone(); bad[40] ^= 1;
        Assert.False(Ed25519.Verify(k.Public, msg, bad));
        bad = (byte[])sig.Clone(); bad[3] ^= 1;
        Assert.False(Ed25519.Verify(k.Public, msg, bad));
        Assert.False(Ed25519.Verify(new DevRegisterKey().Public, msg, sig));
        // S + L encodes the same scalar mod L but is non-canonical: refused (malleability).
        var s = new System.Numerics.BigInteger(sig.AsSpan(32), isUnsigned: true) + Ed25519.GroupOrder;
        var sb = new byte[32];
        Assert.True(s.TryWriteBytes(sb, out _, isUnsigned: true));
        Assert.False(Ed25519.Verify(k.Public, msg, [.. sig.AsSpan(0, 32), .. sb]));
        Assert.False(Ed25519.Verify(k.Public, msg, sig.AsSpan(0, 63)));
    }
}

public class ExclusionReaderTests
{
    [Fact]
    public void Reads_a_store_written_by_the_python_ExclusionStore_and_matches_its_effective_state()
    {
        var root = TestDirs.NewSite("pystore");
        try
        {
            CopyDir(TestDirs.RepoFile("app", "b1", "tests", "Mimamsa.Tests", "fixtures", "c16b06_python_exclusion_store"), root);
            var s = new SiteLayout(root);
            var r = ActivationCli.Reader(s, production: false);
            var snap = r.Read();
            Assert.Equal(ExclusionHealth.HEALTHY, snap.Health);
            var want = JsonNode.Parse(File.ReadAllText(Path.Combine(root, "EXPECTED_EFFECTIVE_STATE.json")))!;
            Assert.Equal((long)want["sequence"]!, snap.Sequence);
            Assert.Equal(want["tombstone_doc_ids"]!.AsArray().Select(x => (string)x!), snap.State!.WithdrawnDocIds.Order());
            Assert.Equal(want["tombstone_shas"]!.AsArray().Select(x => (string)x!), snap.State.WithdrawnShas.Order());
            Assert.Equal(want["restricted_tombstone_doc_ids"]!.AsArray().Select(x => (string)x!), snap.State.RestrictedDocIds.Order());
            Assert.Equal(want["restricted_tombstone_shas"]!.AsArray().Select(x => (string)x!), snap.State.RestrictedShas.Order());
            Assert.False(snap.State.IsExcluded("doc-a"));                 // readmitted by a signed update
            Assert.True(snap.State.IsExcluded("doc-b"));
            Assert.True(snap.State.IsExcluded("doc-restricted-1"));       // restricted tombstone: stays after omission
            Assert.True(snap.State.IsExcluded("doc-any", new string('c', 0) + string.Concat(Enumerable.Repeat("cd", 32))));
            // Production mode never uses DEVELOPMENT keys.
            Assert.Equal(ExclusionHealth.BAD_SIGNATURE, ActivationCli.Reader(new SiteLayout(root), production: true).Read().Health);
            // A signature byte flipped by an attacker: BAD_SIGNATURE (fail closed).
            var sig = Path.Combine(s.ExclusionsDir, "pairs", "00000003.sig");
            var b = File.ReadAllBytes(sig); b[10] ^= 0x20; File.WriteAllBytes(sig, b);
            Assert.Equal(ExclusionHealth.BAD_SIGNATURE, ActivationCli.Reader(s, false).Read().Health);
            b[10] ^= 0x20; File.WriteAllBytes(sig, b);
            // An altered payload: UNREADABLE (digest mismatch).
            var pj = Path.Combine(s.ExclusionsDir, "pairs", "00000002.json");
            var orig = File.ReadAllBytes(pj);
            File.WriteAllBytes(pj, [.. orig, (byte)' ']);
            Assert.Equal(ExclusionHealth.UNREADABLE, ActivationCli.Reader(s, false).Read().Health);
            File.WriteAllBytes(pj, orig);
            Assert.Equal(ExclusionHealth.HEALTHY, ActivationCli.Reader(s, false).Read().Health);
        }
        finally { TestDirs.Delete(root); }
    }

    static void CopyDir(string from, string to)
    {
        Directory.CreateDirectory(to);
        foreach (var f in Directory.GetFiles(from)) File.Copy(f, Path.Combine(to, Path.GetFileName(f)), true);
        foreach (var d in Directory.GetDirectories(from)) CopyDir(d, Path.Combine(to, Path.GetFileName(d)));
    }

    [Fact]
    public void Fails_closed_on_missing_unreadable_bad_signature_regressed_and_shrinking_stores()
    {
        using var site = FixtureSite.Simple("reader", "R1", "R2");
        var r = site.NewReader();
        Assert.Equal(ExclusionHealth.HEALTHY, r.Read().Health);
        site.Store.Append(["doc-x"]);
        Assert.Equal(2, r.Read().Sequence);

        // missing store directory
        var moved = site.Layout.ExclusionsDir + ".away";
        Directory.Move(site.Layout.ExclusionsDir, moved);
        Assert.Equal(ExclusionHealth.MISSING, r.Read().Health);
        Directory.Move(moved, site.Layout.ExclusionsDir);
        Assert.Equal(ExclusionHealth.HEALTHY, r.Read().Health);

        // unreadable ACCEPTED
        var acc = Path.Combine(site.Layout.ExclusionsDir, "ACCEPTED.json");
        var accBytes = File.ReadAllBytes(acc);
        File.WriteAllText(acc, "{not json");
        Assert.Equal(ExclusionHealth.UNREADABLE, r.Read().Health);
        File.WriteAllBytes(acc, accBytes);

        // untrusted signer (a key not in the trust list signs the next update)
        var other = new DevRegisterKey();
        site.Store.Append(["doc-y"], signOverride: other.Sign);
        Assert.Equal(ExclusionHealth.BAD_SIGNATURE, r.Read().Health);
        File.WriteAllBytes(acc, accBytes);
        Assert.Equal(ExclusionHealth.HEALTHY, r.Read().Health);

        // regression to an older, validly signed state: caught by this reader, by a NEW reader (persisted
        // high-water mark) and by the site's recorded sequence
        site.Store.RegressOne();
        Assert.Equal(ExclusionHealth.REGRESSED, r.Read().Health);
        Assert.Equal(ExclusionHealth.REGRESSED, site.NewReader().Read().Health);
        File.Delete(site.Layout.HighWaterPath);
        Assert.Equal(ExclusionHealth.REGRESSED, site.NewReader().Read(recordedSequence: 2).Health);
        File.WriteAllBytes(acc, accBytes);
        Assert.Equal(ExclusionHealth.HEALTHY, r.Read().Health);

        // deleting the store entirely after the latch: MISSING, never "empty and healthy"
        Directory.Delete(site.Layout.ExclusionsDir, true);
        Assert.Equal(ExclusionHealth.MISSING, site.NewReader().Read().Health);
    }

    [Fact]
    public void State_only_shrinks_by_a_signed_readmission()
    {
        using var site = FixtureSite.Simple("reader-mono", "R1");
        var r = site.NewReader();
        site.Store.Append(["doc-x", "doc-z"]);
        Assert.True(r.Read().State!.IsExcluded("doc-x"));
        // a later update that merely OMITS doc-x keeps it excluded (monotone tombstone)
        site.Store.Append(["doc-q"]);
        Assert.True(r.Read().State!.IsExcluded("doc-x"));
        // an explicit signed readmission lifts it
        site.Store.Append([], readmitDocIds: ["doc-x"]);
        var s = r.Read();
        Assert.Equal(ExclusionHealth.HEALTHY, s.Health);
        Assert.False(s.State!.IsExcluded("doc-x"));
        Assert.True(s.State.IsExcluded("doc-z"));
        // tampering with the history (dropping an entry whose pair is still on disk) is refused
        var accPath = Path.Combine(site.Layout.ExclusionsDir, "ACCEPTED.json");
        var acc = JsonNode.Parse(File.ReadAllText(accPath))!.AsObject();
        acc["history"]!.AsArray().RemoveAt(1);
        File.WriteAllText(accPath, acc.ToJsonString());
        Assert.NotEqual(ExclusionHealth.HEALTHY, site.NewReader().Read().Health);
    }
}

public class ActivationJournalTests
{
    static FixtureSite Site(out ActivationEngine eng, out ActivationParticipant p, string label = "journal")
    {
        var site = FixtureSite.Simple(label, "R1", "R2", "R3");
        p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-1", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
        });
        eng.AcquireLock();
        return site;
    }

    [Fact]
    public void Records_are_canonical_hash_chained_schema_shaped_and_flushed_per_line()
    {
        using var site = Site(out var eng, out _);
        using var _e = eng;
        var txn = eng.Transition("KNOWLEDGE", "R2");
        var lines = File.ReadAllText(site.Layout.JournalPath).Split('\n');
        Assert.Equal("", lines[^1]);                       // LF-terminated
        Assert.Equal(3, lines.Length - 1);
        string? prev = null;
        for (int i = 0; i < 3; i++)
        {
            var o = JsonNode.Parse(lines[i])!.AsObject();
            Assert.Equal("mimamsa-corpus-contract/2.1", (string?)o["contract"]);
            Assert.Equal("activation_journal_record", (string?)o["record_kind"]);
            Assert.Equal(i + 1, (long)o["seq"]!);
            Assert.Equal(prev, (string?)o["previous_record_sha256"]);
            Assert.Equal(txn, (string?)o["txn_id"]);
            Assert.Matches("^TX-[0-9]{8}-[0-9a-f]{12}$", txn);
            Assert.Matches(@"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z$", (string)o["at"]!);
            Assert.Equal(1, (long)o["writer"]!["lock_epoch"]!);
            Assert.Equal(lines[i], Encoding.UTF8.GetString(CanonicalJson.Bytes(o)));
            prev = CanonicalJson.Sha256Hex(Encoding.UTF8.GetBytes(lines[i]));
        }
        Assert.Equal(["BEGIN", "DECIDED", "OPEN"], lines[..3].Select(l => (string)JsonNode.Parse(l)!["step"]!));
        Assert.Equal(1L, (long)JsonNode.Parse(lines[2])!["exclusion_seq"]!);   // the baseline store sequence applied at OPEN
    }

    [Fact]
    public void Torn_tail_is_absent_and_truncated_by_recovery_but_corruption_elsewhere_fails_closed()
    {
        using var site = Site(out var eng, out var p, "journal-torn");
        using var _e = eng;
        eng.Transition("KNOWLEDGE", "R2");
        var jp = site.Layout.JournalPath;
        var full = File.ReadAllBytes(jp);
        // unterminated last line
        File.WriteAllBytes(jp, full[..^7]);
        var j = ActivationJournal.Read(jp);
        Assert.True(j.TornTail);
        Assert.Equal(["BEGIN", "DECIDED"], j.Entries.Select(e => e.Step));
        Assert.Throws<InvalidOperationException>(() => ActivationJournal.Append(jp, j, j.Entries[0].TxnId, "OPEN", "activator-1", 1, exclusionSeq: 1));
        eng.Recover();
        var after = ActivationJournal.Read(jp);
        Assert.False(after.TornTail);
        Assert.Equal(["BEGIN", "DECIDED", "OPEN"], after.Entries.Select(e => e.Step));
        Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.True(p.IsServing());
        // terminated but unparseable LAST line: also torn
        File.AppendAllText(jp, "{\"half\":\n");
        Assert.True(ActivationJournal.Read(jp).TornTail);
        eng.Recover();
        // the same garbage in the MIDDLE: corruption, recovery refused, nothing served
        var good = File.ReadAllLines(jp);
        File.WriteAllText(jp, good[0] + "\n{\"half\":\n" + string.Join("\n", good[1..]) + "\n");
        Assert.Throws<JournalCorruptException>(() => ActivationJournal.Read(jp));
        var ex = Assert.Throws<ActivationRefused>(() => eng.Recover());
        Assert.Equal("JOURNAL_CORRUPT", ex.Code);
        p.Site.InvalidateCache();
        Assert.Equal(SiteState.FAILED_CLOSED, p.Site.State());
        Assert.False(p.IsServing());
        Assert.Throws<ActivationRefused>(() => p.Pin());
    }

    [Fact]
    public void A_lower_epoch_cannot_append()
    {
        using var site = Site(out var eng, out _, "journal-epoch");
        using var _e = eng;
        eng.Transition("KNOWLEDGE", "R2");
        var j = ActivationJournal.Read(site.Layout.JournalPath);
        var ex = Assert.Throws<ActivationRefused>(() => ActivationJournal.Append(site.Layout.JournalPath, j, "TX-00000009-aaaaaaaaaaaa", "BEGIN", "stale-writer", 0, "KNOWLEDGE", "R2", "R3", "ACTIVATE"));
        Assert.Equal("NOT_LOCK_HOLDER", ex.Code);
    }

    [Fact]
    public void Stale_writer_after_takeover_is_fenced_at_every_step()
    {
        using var site = Site(out var eng1, out var p, "journal-fence");
        using var _1 = eng1;
        using var eng2 = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-2", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40), Clock = () => DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 100,
        });
        // eng1's heartbeat is stale from eng2's clock: takeover with epoch 2; eng2 must recover first
        Assert.True(eng2.AcquireLock());
        Assert.Equal("RECOVERY_REQUIRED", Assert.Throws<ActivationRefused>(() => eng2.Transition("KNOWLEDGE", "R2")).Code);
        // the old writer (alive, but fenced) is refused everywhere
        Assert.Equal("NOT_LOCK_HOLDER", Assert.Throws<ActivationRefused>(() => eng1.Transition("KNOWLEDGE", "R3")).Code);
        Assert.Equal("NOT_LOCK_HOLDER", Assert.Throws<ActivationRefused>(() => eng1.Recover()).Code);
        Assert.Throws<ActivationRefused>(() => eng1.Lease.Authorised(() => { }));
        eng2.Recover();
        eng2.Transition("KNOWLEDGE", "R2");
        Assert.All(ActivationJournal.Read(site.Layout.JournalPath).Entries, e => Assert.Equal(2, e.LockEpoch));
    }

    // ---- MKR1-ACT-01: a PREPARE that outlasts StaleAfterSeconds (full-corpus scale) must not fence the live writer, and
    // the keep-alive must never defeat fencing.

    /// A participant link whose PREPARE takes `delay` of real time, optionally running `during` mid-way.
    sealed class SlowPrepareLink(IParticipantLink inner, TimeSpan delay, Action? during = null) : IParticipantLink
    {
        public PrepareAck Prepare(string txnId, string target, string to, long lockEpoch)
        {
            Thread.Sleep(delay / 2);
            during?.Invoke();
            Thread.Sleep(delay / 2);
            return inner.Prepare(txnId, target, to, lockEpoch);
        }
        public SwitchAck EnterSwitching(string txnId, long lockEpoch) => inner.EnterSwitching(txnId, lockEpoch);
        public void Open(string txnId, string knowledge, string? models, long exclusionSeq, long lockEpoch) => inner.Open(txnId, knowledge, models, exclusionSeq, lockEpoch);
        public IReadOnlySet<string>? PinnedGenerations(long lockEpoch) => inner.PinnedGenerations(lockEpoch);
    }

    static ActivationEngine SlowEngine(FixtureSite site, ActivationParticipant p, string writer, TimeSpan delay, Action? during = null, long staleAfter = 4) =>
        new(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = writer, Database = site.Db, Exclusions = site.NewReader(),
            Participant = new SlowPrepareLink(new DirectParticipantLink(p), delay, during), Disk = new FixedDiskProbe(1L << 40),
            StaleAfterSeconds = staleAfter,
        });

    [Fact]
    public void A_prepare_longer_than_the_stale_interval_completes_for_the_live_writer()
    {
        // The writer's lease goes stale after 8 s and PREPARE takes 12 s of real time: before MKR1-ACT-01 the writer fenced itself at
        // the next step (NOT_LOCK_HOLDER). The limit is 8 and not 4 because nothing beats between AcquireLock and the first beat
        // inside Transition, and a busy CI runner has spent more than 4 s there.
        var site = FixtureSite.Simple("keepalive-ok", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var eng = SlowEngine(site, p, "activator-slow", TimeSpan.FromSeconds(12), staleAfter: 8);
        eng.AcquireLock();
        var txn = eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.Contains(ActivationJournal.Read(site.Layout.JournalPath).Entries, e => e.TxnId == txn && e.Step == "DECIDED");
        Assert.True(eng.Lease.IsHolder());
    }

    // ACT-KEEPALIVE-01 (CI, 23 Dec 2026): the steps after DECIDED together outlasted the stale interval
    [Theory]
    [InlineData(3, true)]      // each step within the limit of 4, all of them together well over it
    [InlineData(5, false)]     // one step alone over the limit: still fenced, and recovery completes it
    public void A_slow_roll_forward_is_finished_by_the_live_writer(int secondsPerStep, bool completes)
    {
        var site = FixtureSite.Simple("rollforward-" + secondsPerStep, "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds(); bool decided = false; int steps = 0;
        ActivationEngine New(string writer) => new(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = writer, Database = site.Db, Exclusions = site.NewReader(), Participant = new DirectParticipantLink(p),
            Disk = new FixedDiskProbe(1L << 40), StaleAfterSeconds = 4, Clock = () => Interlocked.Read(ref now),
        });
        using var eng = New("activator-slow");
        eng.Options.StepHook = step =>
        {
            if (step == "DECIDED") decided = true;
            if (decided && !step.Contains("SITE_LOCKED") && !step.Contains(":inside")) { steps++; Interlocked.Add(ref now, secondsPerStep); }
        };
        eng.AcquireLock();
        if (completes)
        {
            eng.Transition("KNOWLEDGE", "R2");
            Assert.True(steps * secondsPerStep > 4 * 3);                       // the fixture must outlast the interval
            Assert.True(eng.Lease.IsHolder());
        }
        else
        {
            Assert.Equal("NOT_LOCK_HOLDER", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code);
            using var next = New("activator-next");
            next.AcquireLock();
            Assert.True(next.NeedsRecovery());
            next.Recover();
        }
        Assert.Equal("R2", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
    }

    [Fact]
    public void A_keepalive_cannot_defeat_a_takeover_during_prepare()
    {
        // While writer 1 waits in PREPARE, writer 2 (whose clock sees writer 1 as stale) takes the lock over. Writer 1's
        // keep-alive beats are refused from then on, so writer 1 is fenced: nothing journaled by it, head unchanged.
        var site = FixtureSite.Simple("keepalive-fence", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        ActivationEngine? eng2 = null;
        using var eng1 = SlowEngine(site, p, "activator-1", TimeSpan.FromSeconds(4), during: () =>
        {
            eng2 = new ActivationEngine(new ActivationEngineOptions
            {
                Site = site.Layout, WriterId = "activator-2", Database = site.Db, Exclusions = site.NewReader(),
                Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
                Clock = () => DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 1000,
            });
            Assert.True(eng2.AcquireLock());   // takeover: epoch 2
        });
        eng1.AcquireLock();
        var before = File.Exists(site.Layout.JournalPath) ? File.ReadAllBytes(site.Layout.JournalPath) : [];
        // fenced either by the participant (PREPARE carries the superseded epoch: STALE_EPOCH) or by the lease at BEGIN
        // (NOT_LOCK_HOLDER); in both cases writer 1 changes nothing
        Assert.Contains(Assert.Throws<ActivationRefused>(() => eng1.Transition("KNOWLEDGE", "R2")).Code, new[] { "STALE_EPOCH", "NOT_LOCK_HOLDER" });
        Assert.Equal(before, File.Exists(site.Layout.JournalPath) ? File.ReadAllBytes(site.Layout.JournalPath) : []);
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.False(eng1.Lease.IsHolder());
        eng2!.Dispose();
    }

    [Fact]
    public void The_keepalive_stops_at_the_first_refused_beat_and_never_rewrites_a_foreign_lock_record()
    {
        using var site = Site(out var eng1, out var p, "keepalive-stop");
        using var _1 = eng1;
        using (eng1.Lease.KeepAlive(TimeSpan.FromMilliseconds(100)))
        {
            using var eng2 = new ActivationEngine(new ActivationEngineOptions
            {
                Site = site.Layout, WriterId = "activator-2", Database = site.Db, Exclusions = site.NewReader(),
                Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
                Clock = () => DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 1000,
            });
            Assert.True(eng2.AcquireLock());
            var rec = WriterLease.ReadRecord(site.Layout)!;
            Thread.Sleep(600);   // several keep-alive periods
            var after = WriterLease.ReadRecord(site.Layout)!;
            Assert.Equal(rec, after);               // writer 1's keep-alive never touched writer 2's record
            Assert.Equal("activator-2", after.WriterId);
        }
        Assert.False(eng1.Lease.IsHolder());
    }

    // ---- C16-IR101-01 / IR101-02: a failed keep-alive beat is latched and fails the transition closed; nothing escapes
    // the beat thread; Dispose is bounded; freshness is re-checked after external-lock verification.

    static ActivationEngine KeepAliveEngine(FixtureSite site, ActivationParticipant p, TimeSpan prepare, Action? during,
        long staleAfter, TimeSpan? period = null, IExternalWriterLock? external = null, Func<long>? clock = null) =>
        new(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-ka", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new SlowPrepareLink(new DirectParticipantLink(p), prepare, during), Disk = new FixedDiskProbe(1L << 40),
            StaleAfterSeconds = staleAfter, KeepAlivePeriod = period, ExternalLock = external,
            Clock = clock ?? (() => DateTimeOffset.UtcNow.ToUnixTimeSeconds()),
        });

    /// Hold the journal guard on another thread for `hold` and wait for it (as a long guard section of another writer
    /// would). `hold` exceeds GuardTimeout, so a beat that starts waiting meanwhile is refused LOCK_CONTENDED.
    static void HoldGuard(SiteLayout layout, TimeSpan hold)
    {
        var t = new Thread(() => WriterLease.UnderGuard(layout, () => { Thread.Sleep(hold); return 0; }));
        t.Start();
        t.Join();
    }

    static byte[] JournalBytes(FixtureSite site) => File.Exists(site.Layout.JournalPath) ? File.ReadAllBytes(site.Layout.JournalPath) : [];

    [Fact]
    public void A_beat_refused_by_guard_contention_fails_the_transition_although_the_lease_is_still_fresh()
    {
        // Reviewer's counterexample: a beat is refused LOCK_CONTENDED, the guard frees, and the writer's heartbeat is still
        // fresh (StaleAfterSeconds 30). Before the fix the transition went on and committed BEGIN/DECIDED.
        var site = FixtureSite.Simple("keepalive-contend-fresh", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        var hold = WriterLease.GuardTimeout + TimeSpan.FromSeconds(2);
        using var eng = KeepAliveEngine(site, p, TimeSpan.FromSeconds(2), () => HoldGuard(site.Layout, hold), staleAfter: 30, period: TimeSpan.FromSeconds(1));
        eng.AcquireLock();
        var before = JournalBytes(site);
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("KEEPALIVE_FAILED", ex.Code);
        Assert.Contains("LOCK_CONTENDED", ex.Message);
        Assert.Equal(before, JournalBytes(site));                 // refused before BEGIN: nothing journaled
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
        Assert.True(eng.Lease.IsHolder());                          // the lease WAS still fresh: the refusal is the latch
    }

    [Fact]
    public void A_beat_refused_by_guard_contention_with_expired_freshness_also_changes_nothing()
    {
        var site = FixtureSite.Simple("keepalive-contend-stale", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        var hold = WriterLease.GuardTimeout + TimeSpan.FromSeconds(2);
        using var eng = KeepAliveEngine(site, p, TimeSpan.FromSeconds(2), () => HoldGuard(site.Layout, hold), staleAfter: 4, period: TimeSpan.FromSeconds(1));
        eng.AcquireLock();
        var before = JournalBytes(site);
        Assert.Contains(Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code, new[] { "KEEPALIVE_FAILED", "NOT_LOCK_HOLDER" });
        Assert.Equal(before, JournalBytes(site));
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.False(eng.Lease.IsHolder());
    }

    [Fact]
    public void A_beat_failing_after_BEGIN_aborts_the_transaction_instead_of_deciding()
    {
        // The latch is checked again before DECIDED: a beat that fails during the evidence re-validation window (after
        // BEGIN) aborts the transaction (ABORTED journaled, pointer unchanged, site OPEN).
        var site = FixtureSite.Simple("keepalive-after-begin", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var eng = KeepAliveEngine(site, p, TimeSpan.Zero, null, staleAfter: 30, period: TimeSpan.FromMilliseconds(100));
        eng.AcquireLock();
        int beats = 0;
        bool armed = false;
        eng.Options.StepHook = step => { if (step == "BEGIN") { Volatile.Write(ref armed, true); Thread.Sleep(600); } };
        eng.Lease.HeartbeatWriteHook = () => { if (Volatile.Read(ref armed) && Interlocked.Increment(ref beats) == 1) throw new IOException("injected heartbeat write fault"); };
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("KEEPALIVE_FAILED", ex.Code);
        Assert.Contains("KEEPALIVE_FAULT", ex.Message);
        var j = ActivationJournal.Read(site.Layout.JournalPath);
        Assert.Contains(j.Entries, e => e.Step == "ABORTED");
        Assert.DoesNotContain(j.Entries, e => e.Step == "DECIDED");
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
        Assert.Equal(SiteState.OPEN, site.Layout.ReadMarker());
    }

    [Fact]
    public void A_heartbeat_write_fault_is_latched_and_never_escapes_the_beat_thread()
    {
        // Before the fix an I/O fault in a background beat was unhandled: it terminated the process.
        var site = FixtureSite.Simple("keepalive-io-fault", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        bool armed = false;   // armed inside PREPARE, so the fault hits a background beat (not the scope's first beat)
        using var eng = KeepAliveEngine(site, p, TimeSpan.FromSeconds(1), () => Volatile.Write(ref armed, true), staleAfter: 30, period: TimeSpan.FromMilliseconds(100));
        eng.AcquireLock();
        int calls = 0;
        eng.Lease.HeartbeatWriteHook = () => { if (Volatile.Read(ref armed) && Interlocked.Increment(ref calls) == 1) throw new IOException("injected heartbeat write fault"); };
        var before = JournalBytes(site);
        var ex = Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2"));
        Assert.Equal("KEEPALIVE_FAILED", ex.Code);
        Assert.Contains("KEEPALIVE_FAULT", ex.Message);
        Assert.Equal(before, JournalBytes(site));
        Assert.Equal("R1", site.Layout.ReadPointer("KNOWLEDGE"));
    }

    /// An external writer lock whose Verify can be made to stall (a blocked database round trip) or to take time.
    sealed class ControllableExternalLock : IExternalWriterLock
    {
        public readonly ManualResetEventSlim Release = new(true);
        public Action? OnVerify;
        public bool TryAcquire(bool takeover) => true;
        public void Verify() { OnVerify?.Invoke(); Release.Wait(); }
        public void Dispose() { Release.Set(); }
    }

    [Fact]
    public void Dispose_of_a_keepalive_is_bounded_when_a_beat_stalls_in_external_lock_verification()
    {
        var site = FixtureSite.Simple("keepalive-stall", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        var ext = new ControllableExternalLock();
        using var eng = KeepAliveEngine(site, p, TimeSpan.Zero, null, staleAfter: 30, external: ext);
        eng.AcquireLock();
        // the first beat must succeed here, also on a slow runner
        var join = TimeSpan.FromSeconds(3);
        var scope = eng.Lease.KeepAlive(TimeSpan.FromMilliseconds(100), joinTimeout: join);
        ext.Release.Reset();                      // the next beat blocks inside Verify, holding the guard
        Thread.Sleep(300);
        var sw = System.Diagnostics.Stopwatch.StartNew();
        scope.Dispose();
        Assert.True(sw.Elapsed < join + TimeSpan.FromMilliseconds(2500), "Dispose did not return within its bound: " + sw.Elapsed);
        Assert.Equal("KEEPALIVE_STUCK", scope.Failure?.Code);
        Assert.Equal("WRITER_POISONED", Assert.Throws<ActivationRefused>(scope.ThrowIfFailed).Code);   // C16 round 3 (R3-06): poisoned => exit 4
        // C16-IR101-02 (re-review): the stuck beat poisoned the writer. When the stalled beat completes it writes nothing,
        // and the writer stays refused (the process must exit; the next writer recovers after takeover).
        var rec = WriterLease.ReadRecord(site.Layout);
        ext.Release.Set();
        Thread.Sleep(200);
        Assert.True(eng.Lease.Poisoned);
        Assert.False(eng.Lease.IsHolder());
        Assert.Equal(rec, WriterLease.ReadRecord(site.Layout));
    }

    [Fact]
    public void Freshness_is_rechecked_after_a_slow_external_lock_verification()
    {
        // The heartbeat is fresh at the first check, but verification of the external lock outlasts the stale interval:
        // the authorised action (here, a heartbeat write) must not proceed on the expired verdict.
        var site = FixtureSite.Simple("keepalive-slow-verify", "R1", "R2", "R3");
        using var _s = site;
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        long now = 1_000_000;
        var ext = new ControllableExternalLock();
        using var eng = KeepAliveEngine(site, p, TimeSpan.Zero, null, staleAfter: 30, external: ext, clock: () => now);
        eng.AcquireLock();
        var rec = WriterLease.ReadRecord(site.Layout)!;
        ext.OnVerify = () => now += 31;           // the verification round trip takes longer than StaleAfterSeconds
        Assert.Equal("NOT_LOCK_HOLDER", Assert.Throws<ActivationRefused>(eng.Lease.Heartbeat).Code);
        Assert.Equal(rec, WriterLease.ReadRecord(site.Layout));   // no heartbeat was written on the expired verdict
    }

    [Fact]
    public void Transition_refused_towards_unstaged_or_unverified_targets_and_while_recovering()
    {
        using var site = Site(out var eng, out _, "journal-refuse");
        using var _e = eng;
        Assert.Equal("NOT_STAGED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R9")).Code);
        Assert.Equal("NOT_STAGED", Assert.Throws<ActivationRefused>(() => eng.Transition("MODELS", "M9")).Code);
        Assert.Equal("INVALID_ID", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "..\\evil")).Code);
        site.Layout.WriteMarker(SiteState.RECOVERING);
        Assert.Equal("RECOVERY_REQUIRED", Assert.Throws<ActivationRefused>(() => eng.Transition("KNOWLEDGE", "R2")).Code);
        Assert.Empty(ActivationJournal.Read(site.Layout.JournalPath).Entries);
    }

    [Fact]
    public void Exclusion_acceptance_contends_for_the_same_lock_as_the_journal_writer()
    {
        using var site = Site(out var eng, out var p, "journal-contend");
        using var _e = eng;
        // hold the guard as a journal append would, and try to accept an exclusion meanwhile
        var held = new ManualResetEventSlim();
        var release = new ManualResetEventSlim();
        var t = Task.Run(() => WriterLease.UnderGuard(site.Layout, () => { held.Set(); release.Wait(); return 0; }));
        held.Wait();
        var ex = Assert.Throws<ActivationRefused>(() => ActivationEngine.AcceptExclusion(site.Layout, p.Site, () => site.Store.Append(["doc-x"]), TimeSpan.FromMilliseconds(300)));
        Assert.Equal("LOCK_CONTENDED", ex.Code);
        release.Set(); t.Wait();
        ActivationEngine.AcceptExclusion(site.Layout, p.Site, () => site.Store.Append(["doc-x"]));
        Assert.Equal(2, site.Layout.ReadApplied()["R3"]);
    }
}

public class ActivationPinTests
{
    [Fact]
    public void Pinned_reader_never_bypasses_a_later_exclusion_and_rollback_cannot_resurrect_it()
    {
        using var site = FixtureSite.Simple("pins", "R1", "R2", "R3");
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-1", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
        });
        eng.AcquireLock();
        var pin = p.Pin();
        Assert.Equal(("R1", "M1"), (pin.Knowledge, pin.Models));
        ActivationEngine.AcceptExclusion(site.Layout, p.Site, () => site.Store.Append(["doc-x"]));
        Assert.Equal(["doc-y"], p.Respond(pin, ["doc-x", "doc-y"]));     // accepted AFTER the pin: still enforced
        eng.Transition("KNOWLEDGE", "R2");
        Assert.Equal(1, p.PinCount);                                      // the old generation stays pinned (CG-4)
        Assert.Contains("R1", eng.Inspector.Catalog.Installed());
        var released = new List<string>();
        p.OnGenerationReleased = released.Add;
        p.Unpin(pin);
        Assert.Equal(["R1"], released);
        eng.Transition("KNOWLEDGE", "R1", "ROLLBACK");                     // rollback to the older generation
        var pin2 = p.Pin();
        Assert.Equal(["doc-y"], p.Respond(pin2, ["doc-x", "doc-y"]));    // no resurrection
        Assert.Equal(site.Store.Sequence, site.Layout.ReadApplied()["R1"]);
    }

    [Fact]
    public void Concurrent_readers_during_switches_never_pin_a_mixed_generation()
    {
        using var site = FixtureSite.Simple("mixed", "R1", "R2", "R3");
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        using var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-1", Database = site.Db, Exclusions = site.NewReader(),
            Participant = new DirectParticipantLink(p), Disk = new FixedDiskProbe(1L << 40),
        });
        eng.AcquireLock();
        var valid = new HashSet<(string, string)> { ("R1", "M1"), ("R2", "M1"), ("R2", "M2"), ("R3", "M2"), ("R1", "M2") };
        var seen = new System.Collections.Concurrent.ConcurrentBag<(string, string)>();
        var reasons = new System.Collections.Concurrent.ConcurrentDictionary<string, int>();
        const int Readers = 3;
        // Handshakes instead of fixed delays: pinsSinceMark[r] counts reader r's successful pins since the main thread
        // last reset it, so every reader is proven to have pinned before the first switch, between every pair of
        // switches and after the last one, however the runner schedules threads (2-4 cores on CI).
        var pinsSinceMark = new int[Readers];
        var lastPair = new string?[Readers];   // "K|M": a reference write is atomic
        using var stop = new CancellationTokenSource();
        var readers = Enumerable.Range(0, Readers).Select(r => Task.Factory.StartNew(() =>
        {
            while (!stop.IsCancellationRequested)
            {
                try
                {
                    var pin = p.Pin();
                    seen.Add((pin.Knowledge, pin.Models));
                    Assert.Equal(pin.Knowledge, p.Respond(pin, [pin.Knowledge]).Single());
                    p.Unpin(pin);
                    Volatile.Write(ref lastPair[r], pin.Knowledge + "|" + pin.Models);
                    Interlocked.Increment(ref pinsSinceMark[r]);
                }
                catch (ActivationRefused e) { reasons.AddOrUpdate(e.Message, 1, (_, n) => n + 1); }
                Thread.Yield();
            }
        }, TaskCreationOptions.LongRunning)).ToArray();

        void EveryReaderPinsOn((string, string) head, string phase)
        {
            for (int r = 0; r < Readers; r++) Interlocked.Exchange(ref pinsSinceMark[r], 0);
            var deadline = DateTime.UtcNow.AddSeconds(30);
            while (Enumerable.Range(0, Readers).Any(r => Volatile.Read(ref pinsSinceMark[r]) == 0 || Volatile.Read(ref lastPair[r]) != head.Item1 + "|" + head.Item2))
            {
                if (readers.FirstOrDefault(t => t.IsFaulted) is { } f) throw f.Exception!;
                if (DateTime.UtcNow > deadline)
                    throw new Xunit.Sdk.XunitException($"{phase}: not every reader pinned {head} within 30 s; refusals: " +
                        string.Join("; ", reasons.Select(kv => kv.Key + " x" + kv.Value)));
                Thread.Sleep(2);
            }
        }

        EveryReaderPinsOn(("R1", "M1"), "before the switches");
        eng.Transition("KNOWLEDGE", "R2");
        EveryReaderPinsOn(("R2", "M1"), "after R2");
        eng.Transition("MODELS", "M2");
        EveryReaderPinsOn(("R2", "M2"), "after M2");
        eng.Transition("KNOWLEDGE", "R3");
        EveryReaderPinsOn(("R3", "M2"), "after R3");
        eng.Transition("KNOWLEDGE", "R1", "ROLLBACK");
        EveryReaderPinsOn(("R1", "M2"), "after the rollback");
        stop.Cancel();
        Task.WaitAll(readers);
        Assert.All(seen, pair => Assert.Contains(pair, valid));   // never a mixed generation
        Assert.Equal(0, p.PinCount);
    }

    [Fact]
    public void Retention_keeps_previous_distinct_pinned_inflight_and_recovery_target()
    {
        using var site = new FixtureSite("retain", ["R0", "R1", "R2", "R3", "R4", "R5"], "R1", "M1",
            new Dictionary<string, (bool, string[])> { ["M1"] = (true, ["R0", "R1", "R2", "R3", "R4", "R5"]) });
        var p = new ActivationParticipant(new SiteInspector(site.Layout, site.NewReader()));
        p.LoadHead();
        var link = new DirectParticipantLink(p);
        using var eng = new ActivationEngine(new ActivationEngineOptions
        {
            Site = site.Layout, WriterId = "activator-1", Database = site.Db, Exclusions = site.NewReader(),
            Participant = link, Disk = new FixedDiskProbe(1L << 40), RecoveryTarget = "R0",
        });
        eng.AcquireLock();
        eng.Transition("KNOWLEDGE", "R2");
        var pin = p.Pin();                                     // R2 pinned
        eng.Transition("KNOWLEDGE", "R1", "ROLLBACK");
        eng.Transition("KNOWLEDGE", "R3");
        eng.Transition("KNOWLEDGE", "R4");
        Assert.Equal(["R3", "R1"], eng.PreviousDistinct());
        link.Up = false;
        Assert.Empty(eng.Prune());                             // pins unknown: prune nothing
        link.Up = true;
        var removed = eng.Prune();
        Assert.Equal(["R5"], removed);                         // R0 recovery target, R1/R3 previous, R2 pinned, R4 active
        p.Unpin(pin);
        Assert.Equal(["R2"], eng.Prune());
    }
}
