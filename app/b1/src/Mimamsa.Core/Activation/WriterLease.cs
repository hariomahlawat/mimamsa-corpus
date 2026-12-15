// C16 B06 / I-4: the single-writer lock of the activation journal (interface B06 section 2).
//
// Three parts:
//  - LOCK.guard: an exclusive OS file lock held only for short critical sections. Every journal append, every
//    effect, lock acquisition and exclusion acceptance runs under it, so a check of the lock record and the action it
//    authorises are atomic with respect to every other writer (this is "the same lock" exclusion acceptance takes).
//  - LOCK.json: the lock record {writer_id, pid, session, epoch, heartbeat, held}. The epoch only increases; it is
//    the fencing token carried in every journal record and control message.
//  - lease/<epoch>.live: an OS file lock held by the holder of that epoch for its whole lifetime. The OS releases it
//    when the process dies, which is how a dead holder is recognised without trusting pids.
// Contention: a live holder with a fresh heartbeat blocks other writers (LOCK_CONTENDED). A dead holder, or one whose
// heartbeat is older than StaleAfterSeconds, is taken over with epoch + 1, and the new writer must recover before any
// transition. The old writer's actions are refused (NOT_LOCK_HOLDER) because its epoch/session no longer match the
// record, checked under the guard at every append and effect.
// An optional external lock (PostgreSQL advisory lock, PgAdvisoryLock) is taken in addition; losing it (database
// session dropped) makes every later effect fail.
using System.Text.Json.Nodes;

namespace Mimamsa.Core.Activation;

public interface IExternalWriterLock : IDisposable
{
    /// Take the lock; when `takeover` is true the previous holder's session may be terminated first.
    bool TryAcquire(bool takeover);
    /// Throws when the lock has been lost (session dropped or terminated).
    void Verify();
}

public sealed record LockRecord(string? WriterId, int Pid, string? Session, long Epoch, long Heartbeat, bool Held);

public sealed class WriterLease : IDisposable
{
    readonly SiteLayout _site;
    readonly Func<long> _clock;
    readonly long _staleAfter;
    readonly IExternalWriterLock? _external;
    FileStream? _live;
    public string WriterId { get; }
    public string Session { get; } = Guid.NewGuid().ToString("N");
    public long Epoch { get; private set; }
    public bool Dead { get; private set; }

    public WriterLease(SiteLayout site, string writerId, Func<long> clock, long staleAfterSeconds, IExternalWriterLock? external = null)
    {
        if (writerId.Length is < 3 or > 120) throw new ArgumentException("writer id length");
        _site = site; WriterId = writerId; _clock = clock; _staleAfter = staleAfterSeconds; _external = external;
    }

    public static TimeSpan GuardTimeout { get; set; } = TimeSpan.FromSeconds(10);

    /// Run `body` under the exclusive guard. Contention beyond GuardTimeout is LOCK_CONTENDED.
    public static T UnderGuard<T>(SiteLayout site, Func<T> body, TimeSpan? timeout = null)
    {
        Directory.CreateDirectory(site.JournalDir);
        var deadline = DateTime.UtcNow + (timeout ?? GuardTimeout);
        FileStream? g = null;
        while (g is null)
        {
            try { g = new FileStream(site.LockGuardPath, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None, 1, FileOptions.None); }
            catch (IOException) when (DateTime.UtcNow < deadline) { Thread.Sleep(15); }
            catch (IOException) { throw new ActivationRefused("LOCK_CONTENDED", "the journal guard is held by another writer"); }
        }
        using (g) return body();
    }

    public static LockRecord? ReadRecord(SiteLayout site)
    {
        var b = DurableFile.ReadIfExists(site.LockRecordPath);
        if (b is null) return null;
        var o = CanonicalJson.ParseStrict(b);
        return new LockRecord((string?)o["writer_id"], (int)(long)o["pid"]!, (string?)o["session"], (long)o["epoch"]!, (long)o["heartbeat"]!, (bool)o["held"]!);
    }

    static void WriteRecord(SiteLayout site, LockRecord r) =>
        DurableFile.WriteAtomic(site.LockRecordPath, CanonicalJson.Bytes(new JsonObject
        {
            ["writer_id"] = r.WriterId, ["pid"] = r.Pid, ["session"] = r.Session, ["epoch"] = r.Epoch, ["heartbeat"] = r.Heartbeat, ["held"] = r.Held,
        }));

    public static long CurrentEpoch(SiteLayout site) => ReadRecord(site)?.Epoch ?? 0;

    /// C16 S3-C (additive): after a restore the journal carries lock epochs of the destroyed site; the next writer's
    /// epoch must exceed them (a lower epoch can never append). Raises the recorded epoch (not held) to at least `epoch`.
    public static void RaiseEpochFloor(SiteLayout site, long epoch) => UnderGuard(site, () =>
    {
        var r = ReadRecord(site);
        if (r is { Held: true }) throw new ActivationRefused("LOCK_CONTENDED", "a writer holds the activation lock");
        if ((r?.Epoch ?? 0) < epoch) WriteRecord(site, new LockRecord(null, 0, null, epoch, 0, false));
        return 0;
    });

    /// True when the process holding `epoch` is still alive (its OS lease lock cannot be taken).
    static bool LeaseAlive(SiteLayout site, long epoch)
    {
        var p = Path.Combine(site.LeaseDir, epoch + ".live");
        if (!File.Exists(p)) return false;
        try { using var f = new FileStream(p, FileMode.Open, FileAccess.ReadWrite, FileShare.None); return false; }
        catch (IOException) { return true; }
        catch (UnauthorizedAccessException) { return true; }
    }

    /// Acquire the lock. Returns true when this was a takeover (or the site was not OPEN): the caller must recover
    /// before any transition (`onMustRecover` runs under the guard and marks the site RECOVERING).
    public bool Acquire(Action onMustRecover)
    {
        if (Dead) throw new ActivationRefused("NOT_LOCK_HOLDER", "this writer process is dead");
        ThrowIfPoisoned();
        return UnderGuard(_site, () =>
        {
            var rec = ReadRecord(_site);
            bool takeover = false;
            if (rec is { Held: true } && rec.Session != Session)
            {
                bool alive = LeaseAlive(_site, rec.Epoch);
                bool fresh = _clock() - rec.Heartbeat < _staleAfter;
                if (alive && fresh) throw new ActivationRefused("LOCK_CONTENDED", "a live writer holds the activation lock");
                takeover = true;
            }
            if (_external is not null && !_external.TryAcquire(takeover))
                throw new ActivationRefused("LOCK_CONTENDED", "the database advisory lock is held by another session");
            long epoch = (rec?.Epoch ?? 0) + 1;
            Directory.CreateDirectory(_site.LeaseDir);
            _live?.Dispose();
            _live = new FileStream(Path.Combine(_site.LeaseDir, epoch + ".live"), FileMode.Create, FileAccess.ReadWrite, FileShare.None, 1, FileOptions.None);
            WriteRecord(_site, new LockRecord(WriterId, Environment.ProcessId, Session, epoch, _clock(), true));
            Epoch = epoch;
            CleanOldLeases(epoch);
            bool mustRecover = takeover || _site.ReadMarker() != SiteState.OPEN;
            if (mustRecover) onMustRecover();
            return mustRecover;
        });
    }

    void CleanOldLeases(long current)
    {
        foreach (var f in Directory.GetFiles(_site.LeaseDir, "*.live"))
        {
            if (long.TryParse(Path.GetFileNameWithoutExtension(f), out var e) && e < current)
                try { File.Delete(f); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }

    /// Holder check (call under the guard): record names this session and epoch, this process's lease is open, the
    /// heartbeat is fresh and the external lock (if any) is still held.
    public void EnsureHolderUnderGuard()
    {
        ThrowIfPoisoned();
        var rec = ReadRecord(_site);
        if (Dead || _live is null || rec is null || !rec.Held || rec.Session != Session || rec.Epoch != Epoch)
            throw new ActivationRefused("NOT_LOCK_HOLDER", "this writer does not hold the activation lock");
        if (_clock() - rec.Heartbeat >= _staleAfter)
            throw new ActivationRefused("NOT_LOCK_HOLDER", "this writer's heartbeat is stale (it may have been taken over)");
        if (_external is null) return;
        try { _external.Verify(); }
        catch (Exception e) when (e is not ActivationRefused) { throw new ActivationRefused("LOCK_LOST", "the database advisory lock was lost: " + e.GetType().Name); }
        // C16-IR101-02: the external check can take time; freshness is re-checked after it, so an action (or a heartbeat
        // write) never relies on a freshness verdict that expired while the external lock was being verified.
        if (_clock() - rec.Heartbeat >= _staleAfter)
            throw new ActivationRefused("NOT_LOCK_HOLDER", "this writer's heartbeat went stale while the external lock was verified");
        ThrowIfPoisoned();   // a beat that was stuck in Verify and returns after the writer was poisoned writes nothing
    }

    // C16-IR101-02 (re-review): a writer whose heartbeat got STUCK (a beat that did not return within its bound, e.g.
    // blocked in external-lock verification or in I/O while holding LOCK.guard) is POISONED for the rest of its life.
    // Threads are never aborted, so the stuck beat may still hold LOCK.guard and the external lock; the process is the
    // unit of recovery: the activation tool exits (exit code 4, WRITER_POISONED), the OS releases the guard, the lease
    // file and the database session, and the next writer takes over once the heartbeat is stale and recovers the journal
    // (B06 runbook: "writer poisoned"). Until then a poisoned writer makes no authorised action (it does not even queue
    // on the guard), writes no heartbeat (so its record goes stale), and never disposes its external lock or lease file
    // while the stuck beat may still be using them.
    volatile bool _poisoned;
    public bool Poisoned => _poisoned;
    internal void Poison() => _poisoned = true;
    public void ThrowIfPoisoned()
    {
        if (_poisoned) throw new ActivationRefused("WRITER_POISONED", "this writer's heartbeat is stuck; the process must exit so the lock can be recovered (exit code 4)");
    }

    public bool IsHolder()
    {
        try { UnderGuard(_site, () => { EnsureHolderUnderGuard(); return true; }); return true; }
        catch (ActivationRefused) { return false; }
    }

    /// Run an authorised action: holder check and action atomically under the guard.
    public T Authorised<T>(Func<T> body) { ThrowIfPoisoned(); return UnderGuard(_site, () => { EnsureHolderUnderGuard(); return body(); }); }
    public void Authorised(Action body) => Authorised(() => { body(); return 0; });

    /// Test seam only (C16-IR101-02 fault injection): runs under the guard, after the holder check, before the write.
    internal Action? HeartbeatWriteHook;

    /// Test seam only (C16 round 3, R3-01): runs on the keep-alive thread when a beat has failed, before the failure is
    /// latched on the scope. Null in production.
    internal Action? BeatFailureHook;

    public void Heartbeat() => Authorised(() =>
    {
        HeartbeatWriteHook?.Invoke();
        var rec = ReadRecord(_site)!;
        WriteRecord(_site, rec with { Heartbeat = _clock() });
    });

    /// C16 MKR-1 (MKR1-ACT-01): keep this live writer's heartbeat fresh while it waits on bounded calls made OUTSIDE the
    /// guard (participant PREPARE, staging-evidence re-validation). At full-corpus scale those calls exceed
    /// StaleAfterSeconds, after which the writer fenced itself (NOT_LOCK_HOLDER) although it never stopped holding the
    /// lock. Every beat is the ordinary authorised Heartbeat(): holder, session, epoch and freshness are re-checked under
    /// the guard, so a keep-alive can never revive a lease that is already stale or taken over. A dead process cannot
    /// beat, so takeover of a dead writer is unchanged.
    ///
    /// Failure policy (C16-IR101-01/02): the FIRST failed beat of any kind (refused: NOT_LOCK_HOLDER, LOCK_CONTENDED,
    /// LOCK_LOST; or a fault: I/O, parse, external-lock error) stops the keep-alive and is LATCHED on the handle. Nothing
    /// escapes the background thread. The owner of the scope must call ThrowIfFailed() before each commitment it makes
    /// inside or right after the scope; a latched failure means the commitment is not made (fail closed), even when the
    /// lease would still pass a holder check, i.e. transient guard contention is NOT tolerated. Dispose is bounded: if
    /// the beat thread does not stop within `joinTimeout` (a beat stalled in I/O or in external-lock verification), the
    /// handle latches KEEPALIVE_STUCK and returns; the stalled beat keeps the guard (so later authorised actions fail
    /// LOCK_CONTENDED) and can only ever write a heartbeat for a lease that is still this writer's and fresh.
    /// C16-IR101-02 (re-review): the FIRST beat runs on the beat thread as well and the constructor waits for it at most
    /// `joinTimeout`: a first beat that does not return in time poisons the writer and throws KEEPALIVE_STUCK. A stuck
    /// beat (first or later) holds LOCK.guard until the process exits; see Poison().
    public KeepAliveScope KeepAlive(TimeSpan? period = null, TimeSpan? joinTimeout = null)
    {
        var every = period ?? TimeSpan.FromSeconds(Math.Max(1, _staleAfter / 3));
        return new KeepAliveScope(this, every, joinTimeout ?? GuardTimeout + every + TimeSpan.FromSeconds(10));
    }

    static ActivationRefused AsRefusal(Exception e) => e as ActivationRefused
        ?? new ActivationRefused("KEEPALIVE_FAULT", "the writer heartbeat failed: " + e.GetType().Name);

    public sealed class KeepAliveScope : IDisposable
    {
        readonly CancellationTokenSource _stop = new();
        readonly Thread _t;
        readonly TimeSpan _joinTimeout;
        readonly WriterLease _lease;
        // C16 round 3 (R3-01): one synchronisation point for a beat and a commitment. Every periodic beat holds it from
        // before it takes LOCK.guard until its outcome (success, or the failure latched on this scope) is published;
        // Commit holds it around the commitment (BEGIN). Lock order on both sides: gate -> LOCK.guard. So a beat that
        // has failed is always latched before any later commitment checks for failures, including a failure to take the
        // guard and a fault raised while the guard was being released.
        readonly object _gate = new();
        ActivationRefused? _failure;
        bool _disposed;

        internal KeepAliveScope(WriterLease lease, TimeSpan every, TimeSpan joinTimeout)
        {
            _lease = lease;
            _joinTimeout = joinTimeout;
            lease.ThrowIfPoisoned();
            var token = _stop.Token;
            var first = new ManualResetEventSlim();
            Exception? firstError = null;
            _t = new Thread(() =>
            {
                // beat now: refused (fenced) if this writer is no longer the fresh holder; a fault is a refusal too
                try { lease.Heartbeat(); }
                catch (Exception e) { firstError = e; first.Set(); return; }
                first.Set();
                while (!token.WaitHandle.WaitOne(every))
                {
                    lock (_gate)
                    {
                        try { lease.Heartbeat(); }
                        catch (Exception e)
                        {
                            lease.BeatFailureHook?.Invoke();
                            Latch(AsRefusal(e));   // published before the gate is released; first failure stops the keep-alive
                            return;
                        }
                    }
                }
            }) { IsBackground = true, Name = "activation-writer-keepalive" };
            _t.Start();
            if (!first.Wait(joinTimeout))
            {
                _disposed = true;
                _stop.Cancel();
                lease.Poison();
                // C16 round 3 (R3-06): every refusal of a poisoned writer carries WRITER_POISONED (CLI exit code 4).
                throw new ActivationRefused("WRITER_POISONED", "KEEPALIVE_STUCK: the first writer heartbeat did not finish within " + joinTimeout.TotalSeconds + " s; the writer is poisoned and the process must exit (exit code 4)");
            }
            if (firstError is { } fe)
            {
                _disposed = true;
                _t.Join();      // the thread has returned
                _stop.Dispose();
                throw AsRefusal(fe);
            }
        }

        void Latch(ActivationRefused f) => Interlocked.CompareExchange(ref _failure, f, null);

        /// The first failure, or null. Readable after Dispose.
        public ActivationRefused? Failure => Volatile.Read(ref _failure);

        public void ThrowIfFailed()
        {
            _lease.ThrowIfPoisoned();   // R3-06: a poisoned writer is reported as such (exit code 4)
            if (Failure is { } f) throw new ActivationRefused("KEEPALIVE_FAILED", $"the writer keep-alive failed ({f.Code}): {f.Message}");
        }

        /// C16 round 3 (R3-01): runs a commitment (BEGIN) under the keep-alive gate, after checking for a latched failure.
        /// A beat in progress is waited for (onWait is called first), at most the join timeout; a beat still running then
        /// is stuck: the writer is poisoned and the commitment refused (WRITER_POISONED). Lock order: gate -> LOCK.guard.
        public void Commit(Action body, Action? onWait = null)
        {
            bool taken = false;
            try
            {
                Monitor.TryEnter(_gate, 0, ref taken);
                if (!taken)
                {
                    onWait?.Invoke();
                    Monitor.TryEnter(_gate, _joinTimeout, ref taken);
                }
                if (!taken)
                {
                    _lease.Poison();
                    throw new ActivationRefused("WRITER_POISONED", "KEEPALIVE_STUCK: a writer heartbeat did not finish within " + _joinTimeout.TotalSeconds + " s; the writer is poisoned and the process must exit (exit code 4)");
                }
                ThrowIfFailed();
                body();
            }
            finally { if (taken) Monitor.Exit(_gate); }
        }

        public void Dispose()
        {
            if (_disposed) return;
            _disposed = true;
            _stop.Cancel();
            if (_t.Join(_joinTimeout)) _stop.Dispose();
            else
            {
                _lease.Poison();
                Latch(new ActivationRefused("KEEPALIVE_STUCK", "a writer heartbeat did not finish within " + _joinTimeout.TotalSeconds + " s; the writer is poisoned"));
            }
        }
    }

    public void Release()
    {
        if (_poisoned) return;   // see Poison(): nothing is touched under a possibly running stuck beat; process exit releases
        try
        {
            UnderGuard(_site, () =>
            {
                var rec = ReadRecord(_site);
                if (rec is { Held: true } && rec.Session == Session) WriteRecord(_site, rec with { Held = false, WriterId = null, Session = null });
                return 0;
            });
        }
        finally { _live?.Dispose(); _live = null; _external?.Dispose(); }
    }

    /// Test harness only (scenario op process_die): the process is gone; the OS releases its lease lock, nothing else.
    public void SimulateDeath() { Dead = true; _live?.Dispose(); _live = null; _external?.Dispose(); }

    public void Dispose()
    {
        if (_poisoned) return;   // see Poison()
        _live?.Dispose(); _live = null; _external?.Dispose();
    }
}
