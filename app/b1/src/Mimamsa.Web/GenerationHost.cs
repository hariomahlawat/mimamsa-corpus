// C16 Tranche B Stage 3 (S3-D): in-process generation swap for the activation participant (B06 sections 3 and 4).
//
// The web process used to fail closed after OPEN until it was restarted. With activation enabled it now keeps the
// services of each knowledge generation it serves in a GenerationSlot (generation store, disk text store, disk index,
// graph, eligibility, search, boundary) and swaps between slots in process:
//
//   PREPARE (before ENTER_SWITCHING, nothing journaled)  the target's slot is loaded and verified BESIDE the serving
//            one, while the old generation keeps serving. A failure, or a residency budget that would be exceeded,
//            refuses the transition: the old generation keeps serving and nothing changes (ActivationEngine).
//   OPEN     the participant re-reads the journal head from disk and, under its lock, Switch()es: one reference
//            assignment, so every request admitted afterwards gets the new slot. A request is pinned to exactly the
//            slot of its participant pin (Acquire), so no request ever mixes generations.
//   release  a slot that is no longer current is released when its last request lease goes (disk text store
//            connections closed, index connections and cache dropped, every reference dropped for the GC).
//
// Memory is bounded: never more than MaxResident (2) slots are resident or loading. When a third would be needed (an
// old slot is still leased by long requests), Prepare waits up to BudgetWait for it to drain and then refuses.
// Bounded memory REQUIRES the disk text store and the disk index in activation mode (Program refuses to start
// otherwise): with the memory engines each resident generation would hold all page text and all postings.
//
// Failure paths fail closed: a load that throws leaves no slot; an OPEN onto a generation that is not resident loads
// it outside the participant lock while nothing is admitted (the participant is not on the journal head); a lease
// that cannot be taken (the slot was released between pin and lease) is answered 503.
using System.Diagnostics;

namespace Mimamsa.Web;

/// One knowledge generation's services. Services and Boundary are null only in unit tests of the host itself.
public sealed class GenerationSlot
{
    public required string Id { get; init; }
    /// C16-IR97-01: the model release this slot was built for (null: the process serves no model-bound semantics).
    public string? Models { get; init; }
    /// The host key: (knowledge id, model release id).
    public string Key => SlotModelBinding.Key(Id, Models);
    /// True when the slot's semantic scorer is bound to Models (the only case a request may use the semantic path).
    public bool SemanticBound { get; init; }
    public AppServices? Services { get; init; }
    public ActivationBoundary? Boundary { get; init; }
    /// Releases the slot's resources (closes the disk text store, releases the disk index). Called once.
    public Action? OnRelease { get; init; }
    /// Anything the slot keeps alive (unit tests read a WeakReference of it to prove release).
    public object? Payload { get; init; }
    internal int Leases;
    internal int ReleasedFlag;
    public bool Released => Volatile.Read(ref ReleasedFlag) == 1;
    public long LoadMs { get; set; }
}

public sealed class GenerationHost
{
    public const string SlotKey = "mimamsa.activation.slot";
    readonly Func<string, GenerationSlot> _load;
    readonly object _gate = new();
    readonly Dictionary<string, GenerationSlot> _resident = new(StringComparer.Ordinal);
    readonly HashSet<string> _loading = new(StringComparer.Ordinal);
    GenerationSlot? _current;
    string? _prepared;   // the most recent prepared target: kept until a switch decides (never trimmed before)

    public int MaxResident { get; init; } = 2;
    public TimeSpan BudgetWait { get; init; } = TimeSpan.FromSeconds(30);
    public Action<string>? Log { get; init; }
    long _loads, _releases, _refusals, _loadFailures, _loadAttempts;
    /// R1 restricted profile (Fable review 1): an independent residency-level cap on load ATTEMPTS (successful or not)
    /// after the start-up slot. null = unlimited. Program sets it to the participant's live-switch limit, so even a path
    /// the participant does not count cannot make more generations resident in one process.
    public int? MaxLoadAttempts { get; init; }
    public long LoadAttempts => Interlocked.Read(ref _loadAttempts);
    string? _startupLoadKey;
    /// R1 (Fable re-review N1): when the start-up generation was loaded but could not be installed (for example its
    /// model is not servable), the participant's start-up load of that same key is the process's first generation, not a
    /// change: it is exempt from MaxLoadAttempts exactly once, so the one permitted change (the recovery activation)
    /// remains available. Call once, before the first load.
    public void ExemptStartupLoad(string key)
    {
        lock (_gate)
        {
            if (_startupLoadKey is not null || _loadAttempts != 0) throw new InvalidOperationException("the start-up load exemption is set once, before any load");
            _startupLoadKey = key;
        }
    }

    public GenerationHost(Func<string, GenerationSlot> load) { _load = load; }

    /// C16-IR97-01: which part of the MODELS pointer distinguishes slots (Program: the model release when this process
    /// embeds queries, null otherwise, so a lexical-only process does not reload a generation on a model-only transition).
    public Func<string?, string?> ModelPart { get; init; } = m => m;

    /// The slot key of a (knowledge, models) pin or journal head.
    public string KeyFor(string knowledge, string? models) => SlotModelBinding.Key(knowledge, ModelPart(models));

    public GenerationSlot? Current => Volatile.Read(ref _current);
    public long Loads => Interlocked.Read(ref _loads);
    public long Releases => Interlocked.Read(ref _releases);
    public long BudgetRefusals => Interlocked.Read(ref _refusals);
    public long LoadFailures => Interlocked.Read(ref _loadFailures);
    public IReadOnlyList<string> Resident { get { lock (_gate) return _resident.Keys.Order(StringComparer.Ordinal).ToList(); } }
    public int ResidentCount { get { lock (_gate) return _resident.Count + _loading.Count; } }

    /// Coordinate with the B06 participant: PREPARE loads beside the serving slot, OPEN switches. Both are keyed by
    /// (knowledge, models) (C16-IR97-01: the model argument used to be discarded).
    public void AttachTo(Mimamsa.Core.Activation.ActivationParticipant p)
    {
        p.OnPrepare = (k, m) => Prepare(KeyFor(k, m));
        p.OnSwap = (k, m) => Switch(KeyFor(k, m));
    }

    /// Start-up: the slot the process loaded first becomes current.
    public void Install(GenerationSlot s)
    {
        lock (_gate) { _resident[s.Key] = s; Volatile.Write(ref _current, s); }
    }

    /// Load and verify `id` beside the serving slot (no-op when resident). Runs OUTSIDE the participant lock. False
    /// when the load or verification failed, or the residency budget stayed exhausted for BudgetWait.
    public bool Prepare(string id)
    {
        var sw = Stopwatch.StartNew();
        while (true)
        {
            lock (_gate)
            {
                // one writer, one transition at a time: a new PREPARE supersedes a target prepared for a transition that
                // never reached OPEN (for example an abort the participant was not told about), so it may be trimmed
                if (_prepared != id) _prepared = null;
                if (_resident.ContainsKey(id)) { _prepared = id; return true; }
                if (!_loading.Contains(id))
                {
                    bool exempt = _startupLoadKey is not null && _startupLoadKey == id;
                    if (exempt) _startupLoadKey = null;   // used once, whatever the outcome
                    if (!exempt && MaxLoadAttempts is int cap && _loadAttempts >= cap)
                    {
                        Interlocked.Increment(ref _refusals);
                        Log?.Invoke($"generation swap: per-process load limit ({cap}) reached; restart the web service (R1 profile); target refused");
                        return false;
                    }
                    TrimLocked();
                    if (_resident.Count + _loading.Count < MaxResident) { _loading.Add(id); if (!exempt) Interlocked.Increment(ref _loadAttempts); break; }
                }
            }
            if (sw.Elapsed > BudgetWait)
            {
                Interlocked.Increment(ref _refusals);
                Log?.Invoke($"generation swap: residency budget ({MaxResident}) exhausted for {BudgetWait.TotalSeconds:0}s; target refused");
                return false;
            }
            Thread.Sleep(25);
        }
        GenerationSlot? s = null;
        try
        {
            s = _load(id);
            if (s.Key != id) throw new InvalidOperationException("loader returned another generation or model");
            s.LoadMs = sw.ElapsedMilliseconds;
        }
        catch (Exception e)
        {
            Interlocked.Increment(ref _loadFailures);
            Log?.Invoke($"generation swap: target failed to load or verify ({e.GetType().Name}); the serving generation is unchanged");
            s = null;
        }
        finally
        {
            lock (_gate)
            {
                _loading.Remove(id);
                if (s is not null) { _resident[id] = s; _prepared = id; }
            }
        }
        if (s is null) return false;
        Interlocked.Increment(ref _loads);
        Log?.Invoke($"generation swap: target loaded and verified beside the serving generation ({s.LoadMs} ms; resident {ResidentCount})");
        return true;
    }

    /// OPEN (under the participant lock): make `id` current. One reference assignment; no I/O.
    public bool Switch(string id)
    {
        lock (_gate)
        {
            if (!_resident.TryGetValue(id, out var s) || s.Released) return false;
            Volatile.Write(ref _current, s);
            _prepared = null;
            TrimLocked();
            return true;
        }
    }

    /// A request's lease on exactly its pinned generation (null: not resident, answered 503).
    public GenerationSlot? Acquire(string id)
    {
        lock (_gate)
        {
            if (!_resident.TryGetValue(id, out var s) || s.Released) return null;
            s.Leases++;
            return s;
        }
    }

    public void ReleaseLease(GenerationSlot s)
    {
        lock (_gate)
        {
            s.Leases--;
            if (s.Leases == 0 && !ReferenceEquals(s, _current)) TrimLocked();
        }
    }

    /// Release every slot that is neither current nor the pending prepared target and has no lease.
    void TrimLocked()
    {
        foreach (var (id, s) in _resident.ToList())
        {
            if (ReferenceEquals(s, _current) || id == _prepared || s.Leases > 0) continue;
            _resident.Remove(id);
            if (Interlocked.Exchange(ref s.ReleasedFlag, 1) == 1) continue;
            try { s.OnRelease?.Invoke(); } catch (Exception e) { Log?.Invoke("generation swap: release error " + e.GetType().Name); }
            Interlocked.Increment(ref _releases);
            Track(s);
            Log?.Invoke($"generation swap: previous generation released (last lease gone; resident {_resident.Count + _loading.Count})");
        }
    }

    // V3A-16 (lifecycle observation): weak references to the most recently released slots, their payload and their
    // services, so a production process (the diagnostics endpoint) can show that a released generation was actually
    // collected. Weak references root nothing; the list is bounded and only touched on release (rare) and on read.
    const int TrackedLimit = 32;
    readonly List<(WeakReference Slot, WeakReference? Payload, WeakReference? Services)> _released = new();

    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    void Track(GenerationSlot s)
    {
        lock (_released)
        {
            if (_released.Count >= TrackedLimit) _released.RemoveAt(0);
            _released.Add((new WeakReference(s), s.Payload is null ? null : new WeakReference(s.Payload), s.Services is null ? null : new WeakReference(s.Services)));
        }
    }

    /// Released slots still tracked, and how many of them (or their payload / services) are still reachable. Meaningful
    /// after a full blocking collection (the diagnostics endpoint's ?gc=1); content-free (counts only).
    public ReleasedSlotStats ReleasedSlots()
    {
        lock (_released)
            return new ReleasedSlotStats(_released.Count, _released.Count(r => r.Slot.IsAlive), _released.Count(r => r.Payload?.IsAlive == true),
                                         _released.Count(r => r.Services?.IsAlive == true), Releases,
                                         string.Concat(_released.Select(r => r.Slot.IsAlive ? '1' : '0')));
    }
}

/// AliveMask: one character per tracked slot in release order (oldest first), '1' while that slot is still reachable.
public sealed record ReleasedSlotStats(int Tracked, int SlotsAlive, int PayloadsAlive, int ServicesAlive, long ReleasesTotal, string AliveMask);
