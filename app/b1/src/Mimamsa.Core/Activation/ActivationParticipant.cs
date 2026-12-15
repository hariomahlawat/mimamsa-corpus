// C16 B06 / I-4: the web service as a PARTICIPANT of activation (interface B06 sections 3 and 4).
// - ENTER_SWITCHING: stop admitting new requests (the host answers 503), acknowledge with the pinned count. Pinned
//   in-flight requests finish on their generation.
// - PREPARE (C16 Stage 3, 2.1 additive, before ENTER_SWITCHING): load and verify the target generation's services
//   beside the serving ones (OnPrepare), outside the lock, while the old generation keeps serving. A refusal makes
//   the tool refuse the transition before anything is journaled.
// - OPEN: re-read the journal head from disk (never trust the message alone), swap services, resume admission.
// - After a restart or reconnect it serves only when the site is OPEN (no in-flight transaction, recovery complete),
//   the exclusion reader is healthy, and its loaded generation equals the journal head.
// - Pins capture {knowledge generation, model generation, exclusion sequence}. Respond filters every response by the
//   CURRENT exclusion state, so an exclusion accepted after the pin is never bypassed.
// - Old generations stay alive while pinned (the host releases its old AppServices when PinCount reaches zero).
namespace Mimamsa.Core.Activation;

/// A request's pin. Models is null when no model is installed (2.1). SemanticSearch is fixed for the request:
/// false (lexical-only knowledge, no model, or a model without verified vectors) means the semantic path, including
/// query embedding, must not run.
public sealed record ReaderPin(long Id, string Knowledge, string? Models, long ExclusionSeq, bool SemanticSearch = false);

public sealed class ActivationParticipant
{
    readonly SiteInspector _site;
    readonly object _gate = new();
    readonly Dictionary<string, int> _pins = new(StringComparer.Ordinal);
    long _nextPin;
    long _maxEpoch;
    bool _switching;
    string? _switchTxn;

    public string? LoadedKnowledge { get; private set; }
    public string? LoadedModels { get; private set; }
    /// Called with (knowledge, models) when the participant loads a new head; returns false if the swap failed. Runs
    /// under the participant's lock, so it must be fast: with OnPrepare set it only switches to services that
    /// OnPrepare has already loaded and verified (C16 Stage 3, in-process generation swap).
    public Func<string, string?, bool>? OnSwap { get; set; }
    /// Called with a generation when its last pin is released and it is no longer loaded (close its stores, CG-4).
    public Action<string>? OnGenerationReleased { get; set; }
    /// C16 Stage 3 (in-process swap, 2.1 additive): load and verify the services of (knowledge, models) BESIDE the ones
    /// serving now, without stopping admission. Called OUTSIDE the participant's lock (loading can take long, and the
    /// old generation keeps serving meanwhile). Returns false when the services cannot be loaded or verified, or when
    /// the residency budget would be exceeded; the activation tool then refuses the transition before BEGIN, so the
    /// old generation keeps serving. Null (the default and the conformance harness) means nothing to load: true.
    public Func<string, string?, bool>? OnPrepare { get; set; }

    /// R1 restricted lifecycle profile (V3A-16 is open for repeated live switching). The number of in-process generation
    /// changes (activation, rollback, or a roll-forward picked up on reconnect) this process may make after its first
    /// load. 1 = Release 1: one change, then the service must be restarted before the next; a further PREPARE is
    /// refused before anything is journaled, and a head this process may not load is not served (fail closed, 503)
    /// until restart. null = unlimited (the protocol mechanism's default, used by the conformance tests): the separately
    /// qualified "repeated live switching" capability. The web host sets the policy (RepeatedLiveSwitchingPolicy): 1
    /// unless explicitly opted in under development trust.
    public int? MaxLiveSwitches { get; init; }
    /// In-process generation changes made so far by this process (never reset; a restart starts a new process).
    public int LiveSwitches { get { lock (_gate) return _liveSwitches; } }
    int _liveSwitches;
    (string K, string? M)? _lastLoaded;   // never cleared by a failed load: a failure cannot reset the count
    // R1 (Fable review 1): the budget bounds generation LOADS, not only swaps. Every attempt to make a generation other
    // than the current one resident (PREPARE, OPEN of a roll-forward, start-up reconnect) consumes one change attempt,
    // whether it succeeds, fails, or is abandoned before OPEN. Only re-using the one successfully prepared target is free.
    int _changeAttempts;
    (string K, string? M)? _attempt;
    bool _attemptLoaded;
    /// Change attempts (load attempts of a generation other than the current one) made so far by this process.
    public int ChangeAttempts { get { lock (_gate) return _changeAttempts; } }
    /// True when this process may not change to any further generation without a restart.
    public bool RestartRequired { get { lock (_gate) return LimitReached() || (MaxLiveSwitches is int max && _changeAttempts >= max); } }
    bool LimitReached() => MaxLiveSwitches is int max && _liveSwitches >= max;
    /// Loading (k, m) needs no new change attempt: unlimited mode, the first generation of the process, the current one,
    /// or the one target already loaded successfully by the current attempt.
    bool Free(string k, string? m) => MaxLiveSwitches is null || _lastLoaded is null
        || (_lastLoaded is { } l && l.K == k && l.M == m) || (_attemptLoaded && _attempt is { } a && a.K == k && a.M == m);
    /// Loading (k, m) would exceed the per-process change budget (R1: restart first).
    bool WouldExceed(string k, string? m) => !Free(k, m) && (LimitReached() || _changeAttempts >= MaxLiveSwitches!.Value);
    /// Under the lock, before any load of (k, m): consume a change attempt unless the load is free. False = refused.
    bool Reserve(string k, string? m)
    {
        if (Free(k, m)) return true;
        if (WouldExceed(k, m)) return false;
        _changeAttempts++; _attempt = (k, m); _attemptLoaded = false;
        return true;
    }
    void Settle(string k, string? m, bool loaded)
    {
        lock (_gate) if (_attempt is { } a && a.K == k && a.M == m) _attemptLoaded = loaded;
    }

    /// R1 (Fable review 2): the generation the host loaded at start-up is this process's first generation, even when the
    /// participant's own LoadHead later fails (site not OPEN, verification failure). Call once, before LoadHead.
    public void SeedStartupGeneration(string knowledge, string? models)
    {
        lock (_gate)
        {
            if (_lastLoaded is not null || _changeAttempts != 0) throw new InvalidOperationException("the start-up generation is seeded once, before any load");
            _lastLoaded = (knowledge, models);
        }
    }

    public ActivationParticipant(SiteInspector site) { _site = site; }
    public SiteInspector Site => _site;

    /// Start-up or reconnect: load the journal head if (and only if) the site is OPEN.
    public bool LoadHead()
    {
        string? k, m;
        lock (_gate)
        {
            _switching = false; _switchTxn = null; _prepared = null;
            if (_site.State() != SiteState.OPEN) { LoadedKnowledge = null; LoadedModels = null; return false; }
            k = _site.Site.ReadPointer("KNOWLEDGE"); m = _site.Site.ReadPointer("MODELS");
            if (k is null) return false;
            if (!Reserve(k, m)) { LoadedKnowledge = null; LoadedModels = null; return false; }   // R1: restart first
        }
        var okHead = EnsurePrepared(k, m);
        Settle(k, m, okHead);
        if (!okHead) { lock (_gate) { LoadedKnowledge = null; LoadedModels = null; } return false; }
        lock (_gate)
        {
            if (_switching || _site.State() != SiteState.OPEN || _site.Site.ReadPointer("KNOWLEDGE") != k || _site.Site.ReadPointer("MODELS") != m) return false;
            return LoadFromDisk();
        }
    }

    /// Outside the lock: make sure the services of (k, m) are resident (no-op without OnPrepare).
    bool EnsurePrepared(string k, string? m)
    {
        if (OnPrepare is null) return true;
        try { return OnPrepare(k, m); }
        catch (Exception) { return false; }   // fail closed
    }

    /// PREPARE from the activation tool (before ENTER_SWITCHING; nothing is journaled yet): load and verify the
    /// target's services beside the serving ones while the current generation keeps serving.
    public PrepareAck Prepare(string txn, string target, string to, long epoch) => Prepare(txn, target, to, epoch, null);

    /// C16 round 3 (R3-03): `session` identifies the control connection that sent PREPARE (the HELLO nonce; null for the
    /// in-process link). The preparation is usable only by ENTER_SWITCHING on that same session, is cleared when that
    /// session ends, and a PREPARE that a newer PREPARE overtook while it was loading is refused.
    public PrepareAck Prepare(string txn, string target, string to, long epoch, string? session)
    {
        string k; string? m; string? headK, headM;
        long gen;
        lock (_gate)
        {
            CheckEpoch(epoch);
            _prepared = null;   // a new PREPARE supersedes any earlier one, whatever its outcome
            gen = ++_prepareGen;
            if (LimitReached()) return new PrepareAck(txn, false, "RESTART_REQUIRED");   // R1: nothing journaled
            if (target is not ("KNOWLEDGE" or "MODELS")) return new PrepareAck(txn, false, "INVALID_TARGET");
            k = target == "KNOWLEDGE" ? to : (LoadedKnowledge ?? _site.Site.ReadPointer("KNOWLEDGE") ?? "");
            m = target == "MODELS" ? to : (LoadedKnowledge is not null ? LoadedModels : _site.Site.ReadPointer("MODELS"));
            if (k.Length == 0) return new PrepareAck(txn, false, "NO_KNOWLEDGE");
            if (!Reserve(k, m)) return new PrepareAck(txn, false, "RESTART_REQUIRED");   // R1: before any load
            headK = LoadedKnowledge; headM = LoadedModels;
        }
        var okPrep = EnsurePrepared(k, m);
        Settle(k, m, okPrep);
        if (!okPrep) return new PrepareAck(txn, false, "PREPARE_FAILED");
        lock (_gate)
        {
            // C16-RR-05: loading took time OUTSIDE the lock. If the lock epoch advanced meanwhile (a takeover) this
            // PREPARE is stale: it is refused and must not replace the newer writer's preparation.
            CheckEpoch(epoch);
            // C16 round 3 (R3-03): a newer PREPARE (any session, same or newer epoch) arrived while this one was loading:
            // this one is stale and must not replace the newer preparation, even when the head is unchanged.
            if (_prepareGen != gen) return new PrepareAck(txn, false, "SUPERSEDED_DURING_PREPARE");
            if (LoadedKnowledge != headK || LoadedModels != headM || _switching)
                return new PrepareAck(txn, false, "HEAD_CHANGED_DURING_PREPARE");
            _prepared = new Preparation(epoch, txn, target, to, k, m, headK, headM, session);
        }
        return new PrepareAck(txn, true, null);
    }

    /// C16-IR97-03 / C16-RR-05: the one current preparation, bound to the lock epoch, the transaction, the target pair
    /// and the head that was serving when it was made. ENTER_SWITCHING is accepted only for that exact epoch and
    /// transaction, while the serving head is unchanged. It is cleared by any newer PREPARE, by an epoch advance, by
    /// ENTER_SWITCHING, OPEN, a reload and a lost channel; it is never reused.
    sealed record Preparation(long Epoch, string Txn, string Target, string To, string Knowledge, string? Models, string? HeadKnowledge, string? HeadModels, string? Session);
    Preparation? _prepared;
    long _prepareGen;

    /// Pins currently held on one generation (the host releases a generation's services only at zero).
    public int PinsOf(string generation) { lock (_gate) return _pins.GetValueOrDefault(generation); }

    bool LoadFromDisk(bool reserved = false)
    {
        var k = _site.Site.ReadPointer("KNOWLEDGE");
        var m = _site.Site.ReadPointer("MODELS");
        if (k is null) return false;   // MODELS may be null (2.1: no model installed)
        if (!reserved && !Reserve(k, m)) { LoadedKnowledge = null; LoadedModels = null; return false; }   // R1: fail closed
        if (OnSwap is not null && !OnSwap(k, m)) { LoadedKnowledge = null; LoadedModels = null; return false; }
        if (_attempt is { } at && at.K == k && at.M == m) _attemptLoaded = true;
        if (_lastLoaded is { } last && (last.K != k || last.M != m)) _liveSwitches++;
        _lastLoaded = (k, m);
        var old = LoadedKnowledge;
        LoadedKnowledge = k; LoadedModels = m;
        if (old is not null && old != k && _pins.GetValueOrDefault(old) == 0) OnGenerationReleased?.Invoke(old);
        return true;
    }

    void CheckEpoch(long epoch)
    {
        if (epoch < _maxEpoch) throw new ActivationRefused("STALE_EPOCH", "control message from a lower lock epoch");
        if (epoch != WriterLease.CurrentEpoch(_site.Site)) throw new ActivationRefused("STALE_EPOCH", "control message epoch is not the lock record's epoch");
        if (epoch > _maxEpoch && _prepared is { } pr && pr.Epoch != epoch) _prepared = null;   // C16-RR-05: a takeover voids it
        _maxEpoch = epoch;
    }

    public SwitchAck EnterSwitching(string txn, long epoch) => EnterSwitching(txn, epoch, null);

    public SwitchAck EnterSwitching(string txn, long epoch, string? session)
    {
        lock (_gate)
        {
            CheckEpoch(epoch);
            // C16-IR97-03: PREPARE is never skipped. A tool that does not send PREPARE (a protocol-1 tool, or any other
            // path) is refused here, before BEGIN: nothing is journaled and admission never stops.
            // C16 round 3 (R3-03): and only on the control session that prepared it.
            var pr = _prepared;
            if (pr is null || pr.Txn != txn || pr.Epoch != epoch || pr.Session != session)   // another request does not consume it
                throw new ActivationRefused("PARTICIPANT_NOT_PREPARED", "ENTER_SWITCHING for a transaction this participant has not prepared under this lock epoch (B06 protocol 2 requires PREPARE first)");
            _prepared = null;   // consumed: single use
            if (LimitReached())
                throw new ActivationRefused("RESTART_REQUIRED", "this process has made its permitted in-process generation change; restart the web service before the next activation or rollback (R1 profile)");
            if (LoadedKnowledge != pr.HeadKnowledge || LoadedModels != pr.HeadModels)
                throw new ActivationRefused("PARTICIPANT_NOT_PREPARED", "the serving head changed after PREPARE; prepare again");
            _switching = true; _switchTxn = txn;
            return new SwitchAck(txn, true, _pins.Values.Sum());
        }
    }

    /// OPEN from the activation tool: reload the head from disk; serving resumes only if the disk agrees.
    public bool Open(string txn, string knowledge, string? models, long exclusionSeq, long epoch)
    {
        lock (_gate)
        {
            CheckEpoch(epoch);
            _switching = false; _switchTxn = null; _prepared = null;
            if (_site.State() != SiteState.OPEN) return false;
            if (_site.Site.ReadPointer("KNOWLEDGE") != knowledge || _site.Site.ReadPointer("MODELS") != models) return false;
            if (!Reserve(knowledge, models)) { LoadedKnowledge = null; LoadedModels = null; return false; }   // R1
            // Already prepared (the normal path, or no OnPrepare): switch now, atomically under the lock.
            // (R1 re-review N2: the change was reserved just above for exactly this head; do not reserve it twice)
            if (OnPrepare is null) return LoadFromDisk(reserved: true);
        }
        // Not necessarily resident (restart, recovery roll-forward, rollback to a released generation): load OUTSIDE
        // the lock. Meanwhile LoadedKnowledge differs from the head, so nothing is admitted (fail closed, 503).
        var okOpen = EnsurePrepared(knowledge, models);
        Settle(knowledge, models, okOpen);
        if (!okOpen) { lock (_gate) { LoadedKnowledge = null; LoadedModels = null; } return false; }
        lock (_gate)
        {
            if (_switching || _site.State() != SiteState.OPEN) return false;
            if (_site.Site.ReadPointer("KNOWLEDGE") != knowledge || _site.Site.ReadPointer("MODELS") != models) return false;
            return LoadFromDisk();
        }
    }

    /// The control channel to the tool was lost: admission state is re-derived from disk (the site marker and the
    /// journal decide; a switch in progress keeps the site non-OPEN, so nothing is served until recovery).
    public void ChannelLost()
    {
        lock (_gate)
        {
            _prepared = null;   // C16-RR-05: a preparation never outlives the channel that requested it
            if (!_switching) return;
            _switching = false; _switchTxn = null;
        }
    }

    /// C16 round 3 (R3-03): the control connection `session` ended. Its own preparation is cleared (never another
    /// session's: an older connection closing does not void a newer one's PREPARE); the switching state is reset only
    /// when this connection had entered it.
    public void ChannelLost(string session, bool switchingHere)
    {
        lock (_gate)
        {
            if (_prepared is { } pr && pr.Session == session) _prepared = null;
            if (!switchingHere || !_switching) return;
            _switching = false; _switchTxn = null;
        }
    }

    public bool Switching { get { lock (_gate) return _switching; } }

    public bool IsServing(out string reason)
    {
        lock (_gate)
        {
            if (_switching) { reason = "SWITCHING"; return false; }
            var st = _site.State();
            if (st != SiteState.OPEN) { reason = st.ToString(); return false; }
            var ex = _site.ReadExclusions();
            if (!ex.Healthy) { reason = "EXCLUSIONS_" + ex.Health; return false; }
            if (LoadedKnowledge is null || LoadedKnowledge != _site.Site.ReadPointer("KNOWLEDGE") || LoadedModels != _site.Site.ReadPointer("MODELS"))
            { reason = _site.Site.ReadPointer("KNOWLEDGE") is { } hk && WouldExceed(hk, _site.Site.ReadPointer("MODELS")) ? "RESTART_REQUIRED" : "NOT_ON_JOURNAL_HEAD"; return false; }
            reason = "OK";
            return true;
        }
    }

    public bool IsServing() => IsServing(out _);

    /// 2.1: semantic search is available only while serving and when SiteInspector.SemanticSearchEnabled holds.
    public bool SemanticSearchAvailable() { lock (_gate) return IsServing(out _) && _site.SemanticSearchEnabled(LoadedKnowledge, LoadedModels); }

    public ReaderPin Pin()
    {
        lock (_gate)
        {
            if (!IsServing(out var why)) throw new ActivationRefused("NOT_SERVING", why);
            var ex = _site.ReadExclusions();
            var applied = _site.Site.ReadApplied();
            if (!ex.Healthy || applied.GetValueOrDefault(LoadedKnowledge!, -1) != ex.Sequence)
                throw new ActivationRefused("NOT_SERVING", "exclusions not applied to the active generation");
            _pins[LoadedKnowledge!] = _pins.GetValueOrDefault(LoadedKnowledge!) + 1;
            return new ReaderPin(++_nextPin, LoadedKnowledge!, LoadedModels, ex.Sequence!.Value, _site.SemanticSearchEnabled(LoadedKnowledge, LoadedModels));
        }
    }

    /// Response boundary: filter by the CURRENT exclusion state (never only the state seen at pin time).
    public List<string> Respond(ReaderPin pin, IEnumerable<string> docIds) => Respond(pin, docIds, d => d, _ => null);

    public List<T> Respond<T>(ReaderPin pin, IEnumerable<T> items, Func<T, string> docId, Func<T, string?> sha)
    {
        var state = CurrentExclusions();
        return items.Where(i => !state.IsExcluded(docId(i), sha(i))).ToList();
    }

    /// The CURRENT signed exclusion state (re-read now); throws when it cannot be read (fail closed).
    public EffectiveExclusions CurrentExclusions()
    {
        var ex = _site.ReadExclusions();
        if (!ex.Healthy) throw new ActivationRefused("EXCLUSIONS_UNAVAILABLE", ex.Health + ": " + ex.Detail);
        return ex.State!;
    }

    public void Unpin(ReaderPin pin)
    {
        lock (_gate)
        {
            var n = _pins.GetValueOrDefault(pin.Knowledge) - 1;
            if (n <= 0) { _pins.Remove(pin.Knowledge); if (pin.Knowledge != LoadedKnowledge) OnGenerationReleased?.Invoke(pin.Knowledge); }
            else _pins[pin.Knowledge] = n;
        }
    }

    public int PinCount { get { lock (_gate) return _pins.Values.Sum(); } }
    public IReadOnlySet<string> PinnedGenerations() { lock (_gate) return _pins.Where(kv => kv.Value > 0).Select(kv => kv.Key).ToHashSet(StringComparer.Ordinal); }
}

/// In-process link (conformance harness and single-process tests). `Up = false` models a lost web process.
public sealed class DirectParticipantLink(ActivationParticipant participant) : IParticipantLink
{
    public bool Up { get; set; } = true;
    public ActivationParticipant Participant { get; } = participant;

    public SwitchAck EnterSwitching(string txnId, long lockEpoch)
    {
        if (!Up) throw new ParticipantUnavailableException("participant down");
        return Participant.EnterSwitching(txnId, lockEpoch);
    }

    public PrepareAck Prepare(string txnId, string target, string to, long lockEpoch)
    {
        if (!Up) throw new ParticipantUnavailableException("participant down");
        return Participant.Prepare(txnId, target, to, lockEpoch);
    }

    public void Open(string txnId, string knowledge, string? models, long exclusionSeq, long lockEpoch)
    {
        if (!Up) throw new ParticipantUnavailableException("participant down");
        Participant.Open(txnId, knowledge, models, exclusionSeq, lockEpoch);
    }

    public IReadOnlySet<string>? PinnedGenerations(long lockEpoch) => Up ? Participant.PinnedGenerations() : null;
}
