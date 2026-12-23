// C16 B06 core: the activation tool's state machine, a durable implementation of the reference model
// app/contract/mimamsa_contract/c16/activation.py (architecture section 8.2) plus the protocol parts of scenarios.py
// (single writer with epoch, participant on the control channel, torn-tail reader, I-6 exclusion reader).
//
// Transaction:  validate -> participant PREPARE/PREPARED (C16 Stage 3, 2.1 additive: target loaded beside the serving
//               generation; a refusal stops here, nothing journaled) -> participant ENTER_SWITCHING/ACK -> marker
//               SWITCHING -> BEGIN -> DECIDED (the ONE commit
//               decision) -> DB_APPLIED -> POINTER_WRITTEN -> EXCLUSIONS_APPLIED -> LOGGED -> OPEN -> marker OPEN ->
//               participant OPEN/ACK.
// Every journal record is flushed to the device before the next effect; every effect runs under the writer guard
// with a holder check (a stale writer is fenced at every step), and is idempotent so recovery can replay it.
// recover(): refuses service until done; truncates a torn tail; aborts undecided transactions; rolls decided ones
//            forward; reconciles pointers, views and publication rows with the journal head; re-applies the latest
//            exclusion state to every installed generation; clears all scratch; marker OPEN. Idempotent.
// Named step hooks (StepHook) exist for the conformance harness and the crash test host; the production CLI passes
// none.
using System.Security.Cryptography;
using System.Text;

namespace Mimamsa.Core.Activation;

public sealed class ActivationRefused(string code, string message) : Exception(code + ": " + message)
{
    public string Code { get; } = code;
}

/// Injected crash (conformance harness only): the transition stops here as if the process had died.
public sealed class ActivationCrash(string point) : Exception("crash injected after " + point)
{
    public string Point { get; } = point;
}

public class ParticipantUnavailableException(string message) : Exception(message);
/// C16-IR97-03: the participant speaks an older B06 channel protocol (no PREPARE). The activation tool and the web
/// application must come from the same application release (atomic upgrade); nothing is attempted against an older peer.
public sealed class ParticipantProtocolMismatchException(string message) : ParticipantUnavailableException(message);

public sealed record SwitchAck(string TxnId, bool AdmittedStopped, int Pinned);

/// PREPARED reply (C16 Stage 3, 2.1 additive): the participant has (or has not) loaded and verified the target's
/// services beside the serving ones. Reason is a code only (no content).
public sealed record PrepareAck(string TxnId, bool Prepared, string? Reason);

/// The activation tool's view of the web service participant (control channel, interface B06 section 3).
public interface IParticipantLink
{
    /// PREPARE -> PREPARED (C16 Stage 3, 2.1 additive; sent before ENTER_SWITCHING, nothing journaled). A participant
    /// without an in-process swap has nothing to prepare (default). Throws ParticipantUnavailableException when lost.
    PrepareAck Prepare(string txnId, string target, string to, long lockEpoch) => new(txnId, true, null);
    /// ENTER_SWITCHING -> ACK_SWITCHING. Throws ParticipantUnavailableException when there is no acknowledgement.
    SwitchAck EnterSwitching(string txnId, long lockEpoch);
    /// OPEN -> ACK_OPEN. Throws ParticipantUnavailableException when lost (the decision stands regardless).
    void Open(string txnId, string knowledge, string? models, long exclusionSeq, long lockEpoch);
    /// Generations pinned by in-flight requests, or null when the participant cannot be asked.
    IReadOnlySet<string>? PinnedGenerations(long lockEpoch);
}

public sealed record PreflightResult(long MeasuredRequiredBytes, long FreeBytes, double HeadroomFraction, IReadOnlyList<string> RetainedReleases, bool Pass);

public sealed class ActivationEngineOptions
{
    public required SiteLayout Site { get; init; }
    public required string WriterId { get; init; }
    public required IActivationDatabase Database { get; init; }
    public required ExclusionReader Exclusions { get; init; }
    public IParticipantLink? Participant { get; set; }
    public Func<long> Clock { get; init; } = () => DateTimeOffset.UtcNow.ToUnixTimeSeconds();
    public long StaleAfterSeconds { get; init; } = 30;
    /// MKR1-ACT-01 keep-alive period (default StaleAfterSeconds / 3). Tests shorten it to provoke a failed beat.
    public TimeSpan? KeepAlivePeriod { get; init; }
    public int KeepPrevious { get; init; } = 2;
    public double HeadroomFraction { get; init; } = 0.1;
    public string? RecoveryTarget { get; init; }
    public IDiskProbe Disk { get; init; } = new DriveDiskProbe();
    public IExternalWriterLock? ExternalLock { get; init; }
    /// C16-CP1-04: a production engine (the default) refuses releases staged in development mode.
    public bool Production { get; init; } = true;
    public Action<string>? StepHook { get; set; }
    public Action<string>? Log { get; init; }
}

public sealed class ActivationEngine : IDisposable
{
    readonly ActivationEngineOptions _o;
    readonly SiteLayout _s;
    readonly GenerationCatalog _cat;
    readonly SiteInspector _insp;
    readonly ActivationLog _log;
    public WriterLease Lease { get; }

    public ActivationEngine(ActivationEngineOptions o)
    {
        _o = o; _s = o.Site; _cat = new GenerationCatalog(_s);
        _insp = new SiteInspector(_s, o.Exclusions);
        _log = new ActivationLog(_s.ActivationLogPath);
        Lease = new WriterLease(_s, o.WriterId, o.Clock, o.StaleAfterSeconds, o.ExternalLock);
    }

    public SiteInspector Inspector => _insp;
    public ActivationEngineOptions Options => _o;
    public GenerationCatalog Catalog => _cat;

    void Log(string m) => _o.Log?.Invoke(m);
    void Step(string name) => _o.StepHook?.Invoke(name);

    // ------------------------------------------------------------------ lock
    /// Take the single-writer lock. Returns true when the site must be recovered before any transition.
    public bool AcquireLock() => Lease.Acquire(() => _s.WriteMarker(SiteState.RECOVERING));
    public void ReleaseLock() => Lease.Release();

    JournalState ReadJournal()
    {
        try { return ActivationJournal.Read(_s.JournalPath); }
        catch (JournalCorruptException e) { throw new ActivationRefused("JOURNAL_CORRUPT", e.Message); }
    }

    ExclusionSnapshot HealthyExclusions()
    {
        var snap = _insp.ReadExclusions();
        if (!snap.Healthy) throw new ActivationRefused("EXCLUSIONS_UNAVAILABLE", snap.Health + ": " + snap.Detail);
        return snap;
    }

    static string TxnId(int n, string target, string to) =>
        $"TX-{n:D8}-{Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes($"{target}|{to}|{n}"))).ToLowerInvariant()[..12]}";

    // ------------------------------------------------------------------ preflight and retention
    public PreflightResult Preflight(string target, string to)
    {
        var keep = Protected(_o.Participant?.PinnedGenerations(Lease.Epoch) ?? new HashSet<string>(), ReadJournal(), out _);
        keep.UnionWith(SiteOperations.ReadReservations(_s, recover: false).ProtectedBases);
        if (target == "KNOWLEDGE") keep.Add(to);
        long size = target == "KNOWLEDGE" ? _cat.MeasuredBytes(to) : 0;
        long need = (long)(size * (1 + _o.HeadroomFraction));
        long free = _o.Disk.FreeBytes(_s.Root);
        return new PreflightResult(need, free, _o.HeadroomFraction, keep.Order(StringComparer.Ordinal).ToList(), free >= need);
    }

    /// Previous DISTINCT verified generations, most recent first (rollback history can repeat ids).
    public List<string> PreviousDistinct(JournalState? j = null)
    {
        j ??= ReadJournal();
        var history = new List<string> { _s.ReadInit().knowledge };
        foreach (var t in j.Transactions)
        {
            var b = j.Begin(t);
            if (b.Target == "KNOWLEDGE" && j.Has(t, "DECIDED") && history[^1] != b.To) history.Add(b.To!);
        }
        var active = _s.ReadPointer("KNOWLEDGE");
        var installed = _cat.Installed().ToHashSet(StringComparer.Ordinal);
        var outl = new List<string>();
        for (int i = history.Count - 1; i >= 0; i--)
        {
            var g = history[i];
            if (g != active && !outl.Contains(g) && installed.Contains(g)) outl.Add(g);
        }
        return outl.Take(_o.KeepPrevious).ToList();
    }

    HashSet<string> Protected(IReadOnlySet<string> pinned, JournalState j, out string? unknown)
    {
        unknown = null;
        var p = new HashSet<string>(StringComparer.Ordinal);
        if (_s.ReadPointer("KNOWLEDGE") is { } a) p.Add(a);
        p.UnionWith(PreviousDistinct(j));
        foreach (var t in j.Transactions)
        {
            var b = j.Begin(t);
            if (b.Target == "KNOWLEDGE" && !j.Has(t, "OPEN") && !j.Has(t, "ABORTED")) p.Add(b.To!);
        }
        p.UnionWith(pinned);
        if (_o.RecoveryTarget is { } rt && _cat.Installed().Contains(rt)) p.Add(rt);
        // C16 S4-01 (arch 8.4, D6): the base of a DELTA-imported generation that is staged (never activated) or activating
        // stays protected: the delta was bound to it, and a rollback or re-import may need it until the delta is active.
        var activated = new HashSet<string>(StringComparer.Ordinal) { _s.ReadInit().knowledge };
        var activating = new HashSet<string>(StringComparer.Ordinal);
        foreach (var t in j.Transactions)
        {
            var b = j.Begin(t);
            if (b.Target != "KNOWLEDGE") continue;
            if (j.Has(t, "DECIDED")) activated.Add(b.To!);
            if (!j.Has(t, "OPEN") && !j.Has(t, "ABORTED")) activating.Add(b.To!);
        }
        // C16-IR101-03: fail closed. A generation whose record cannot be classified (DeltaBase unknown) may be a staged
        // delta whose base must be kept; the caller then removes nothing.
        foreach (var g in _cat.Directories())
        {
            if (activated.Contains(g) && !activating.Contains(g)) continue;
            var (known, baseGen) = _cat.DeltaBase(g);
            if (!known) unknown ??= g;
            else if (baseGen is not null) p.Add(baseGen);
        }
        return p;
    }

    /// Retention (D4/D6): runs only while OPEN; keeps the active release, the previous distinct releases, in-flight
    /// targets, pinned generations and the explicit recovery target; never removes the last generation. Refuses to
    /// prune (removes nothing) when the participant's pins cannot be read.
    public List<string> Prune()
    {
        return Lease.Authorised(() =>
        {
            var j = ReadJournal();
            if (_s.ReadMarker() != SiteState.OPEN || j.InFlight is not null) return new List<string>();
            var pinned = _o.Participant is null ? new HashSet<string>() : _o.Participant.PinnedGenerations(Lease.Epoch);
            if (pinned is null) { Log("prune skipped: participant pins unavailable"); return new List<string>(); }
            // C16-IR101-03: decided and applied under the site-operation lock, which an importer holds while it reserves
            // a base and while it re-checks the base and publishes (SiteOperations); live import reservations protect
            // their bases, abandoned ones are recovered to quarantine; anything unclassifiable removes nothing.
            using var op = SiteOperations.TryAcquire(_s);
            if (op is null) { Log("prune skipped: another site operation holds the site-operation lock"); return new List<string>(); }
            var res = SiteOperations.ReadReservations(_s, recover: true);
            foreach (var r in res.Recovered) Log("prune: abandoned import reservation recovered to quarantine: " + r);
            if (res.Unknown is { } ur) { Log("prune skipped: " + ur); return new List<string>(); }
            var keep = Protected(pinned, j, out var unknown);
            if (unknown is not null) { Log($"prune skipped: the generation record of {unknown} cannot be classified (delta base unknown)"); return new List<string>(); }
            keep.UnionWith(res.ProtectedBases);
            var installed = _cat.Installed();
            var removed = installed.Where(g => !keep.Contains(g)).ToList();
            if (installed.Count - removed.Count < 1) return new List<string>();
            foreach (var g in removed) _cat.Remove(g);
            return removed;
        });
    }

    // ------------------------------------------------------------------ model compatibility (activation.Site.model_gate)
    /// M1  a MODELS target must be staged and verified (an unverified placeholder is never activated).
    /// M2  ...and have verified vectors for the active knowledge generation, unless (2.1) that generation is lexical-only.
    /// K1  a KNOWLEDGE target that is not lexical-only needs an active, verified model with verified vectors for it
    ///     (no active model: refused).
    /// K2  (2.1) a lexical-only KNOWLEDGE target activates with no model or with a model without vectors for it; the
    ///     model is not consulted, and semantic search stays disabled (SemanticSearchEnabled).
    public void ModelGate(string target, string to)
    {
        var activeK = _s.ReadPointer("KNOWLEDGE")!;
        if (target == "MODELS")
        {
            var m = _cat.Model(to);
            if (m is null || !m.Verified) throw new ActivationRefused("NOT_STAGED", "target model is not staged and verified (M1)");
            if (!m.VectorsFor.Contains(activeK) && !_cat.IsLexicalOnly(activeK))
                throw new ActivationRefused("NO_VECTORS", "target model has no verified vectors for the active knowledge generation (M2)");
        }
        else if (!_cat.IsLexicalOnly(to))
        {
            var active = _s.ReadPointer("MODELS");
            if (active is null) throw new ActivationRefused("NO_MODEL", "no active model: a release with vectors needs a verified model with verified vectors (K1)");
            var m = _cat.Model(active);
            if (m is null || !m.Verified || !m.VectorsFor.Contains(to))
                throw new ActivationRefused("NO_VECTORS", "active model has no verified vectors for the target generation (K1)");
        }
    }

    // ------------------------------------------------------------------ staging evidence (C16-CP1-02/04)
    /// Null when the generation's staging evidence may be relied on now: the bound marker validates fully against the
    /// files, a production engine never accepts a development-staged release, and the database still holds exactly the
    /// staged rows. An unbound marker is accepted only on a simulation site (B06 harness).
    public string? EvidenceProblem(string gen)
    {
        var why = _cat.MarkerProblem(gen, full: true, out var m);
        if (why is not null) return why;
        if (m is null) return null;
        if (_o.Production && m["production"]?.GetValue<bool>() != true)
            return "a development-staged (development-signed or uncalibrated) release is refused in production (C16-CP1-04)";
        if (_o.Database is IStagedKnowledgeEvidence db && db.StagedEvidenceProblem(gen, m["db"]!.AsObject()) is { } dbWhy) return dbWhy;
        return null;
    }

    // ------------------------------------------------------------------ transitions
    public string Transition(string target, string to, string action = "ACTIVATE")
    {
        if (target is not ("KNOWLEDGE" or "MODELS")) throw new ActivationRefused("INVALID_TARGET", "target must be KNOWLEDGE or MODELS");
        if (action is not ("ACTIVATE" or "ROLLBACK" or "RESTORE")) throw new ActivationRefused("INVALID_ACTION", "action");
        SiteLayout.CheckId(to);
        Lease.ThrowIfPoisoned();
        if (!Lease.IsHolder()) throw new ActivationRefused("NOT_LOCK_HOLDER", "this writer does not hold the activation lock");
        var j = ReadJournal();
        HealthyExclusions();
        if (_o.Participant is null) throw new ActivationRefused("PARTICIPANT_UNAVAILABLE", "no participant link");
        Lease.Heartbeat();
        if (_s.ReadMarker() != SiteState.OPEN || j.InFlight is not null || j.TornTail)
            throw new ActivationRefused("RECOVERY_REQUIRED", "another transition or recovery is in progress");
        var installed = _cat.Installed();
        if (target == "KNOWLEDGE" && !installed.Contains(to)) throw new ActivationRefused("NOT_STAGED", "target generation is not staged and verified");
        ModelGate(target, to);
        if (!Preflight(target, to).Pass) throw new ActivationRefused("PREFLIGHT_FAILED", "measured disk preflight failed");
        var txn = TxnId(j.Transactions.Count() + 1, target, to);
        var from = _s.ReadPointer(target);

        // C16 Stage 3: the participant loads and verifies the target's services beside the serving ones first. A failure
        // (or an exceeded residency budget) refuses the transition here: nothing is journaled, admission never stopped,
        // and the old generation keeps serving.
        // MKR1-ACT-01: PREPARE, ENTER_SWITCHING and the evidence re-validation can together outlast StaleAfterSeconds at
        // full-corpus scale. ONE keep-alive scope spans them (an earlier per-call scope left an unbeaten gap between the
        // calls), beats once immediately, and ends before DECIDED. Every beat is the authorised Heartbeat(), so fencing is
        // unchanged; the BEGIN step inside the span holds the guard for milliseconds (a coinciding beat just waits).
        // C16-IR101-01: a failed beat is latched and checked before every commitment (stopping admission, BEGIN,
        // DECIDED): any failed beat makes the transition refuse (before BEGIN) or abort (after BEGIN), never commit.
        var keep = Lease.KeepAlive(_o.KeepAlivePeriod);
        bool keeping = true;
        void EndKeepAlive() { if (keeping) { keeping = false; keep.Dispose(); } }
        try
        {
        PrepareAck prep;
        try { prep = _o.Participant.Prepare(txn, target, to, Lease.Epoch); }
        catch (ParticipantProtocolMismatchException e) { throw new ActivationRefused("PARTICIPANT_PROTOCOL_MISMATCH", e.Message); }
        catch (ParticipantUnavailableException e) { throw new ActivationRefused("PARTICIPANT_UNAVAILABLE", "no PREPARED: " + e.Message); }
        if (!prep.Prepared && prep.TxnId == txn && prep.Reason == "RESTART_REQUIRED")   // R1 profile (Fable review 3)
            throw new ActivationRefused("RESTART_REQUIRED", "the web process has used its in-process generation change; restart the web service before the next activation or rollback (R1 profile); nothing was journaled");
        if (!prep.Prepared || prep.TxnId != txn) throw new ActivationRefused("PARTICIPANT_NOT_PREPARED", "participant could not load the target: " + (prep.Reason ?? "unknown"));

        keep.ThrowIfFailed();
        SwitchAck ack;
        try { ack = _o.Participant.EnterSwitching(txn, Lease.Epoch); }
        catch (ParticipantUnavailableException e) { throw new ActivationRefused("PARTICIPANT_UNAVAILABLE", "no ACK_SWITCHING: " + e.Message); }
        if (!ack.AdmittedStopped || ack.TxnId != txn) throw new ActivationRefused("PARTICIPANT_UNAVAILABLE", "participant did not stop admission");

        SiteInspector.Enter(_s.Root);
        try
        {
            try
            {
                keep.ThrowIfFailed();
                Step("PRE_BEGIN");
                // C16 round 3 (R3-01): BEGIN is committed under the keep-alive gate (KeepAliveScope.Commit), which every
                // beat holds from before it takes the guard until its outcome is latched. A beat that failed before this
                // point (in the guard, taking the guard, or while the guard unwound) is therefore always latched before
                // the check below, so no BEGIN is ever written after a keep-alive failure; one that fails after BEGIN
                // aborts the transaction below.
                keep.Commit(() => Lease.Authorised(() =>
                {
                    keep.ThrowIfFailed();
                    _s.WriteMarker(SiteState.SWITCHING);
                    Step("BEGIN:marker");
                    var jj = ActivationJournal.Read(_s.JournalPath);
                    ActivationJournal.Append(_s.JournalPath, jj, txn, "BEGIN", Lease.WriterId, Lease.Epoch, target, from, to, action);
                    Directory.CreateDirectory(Path.Combine(_s.ScratchDir, txn + ".staging"));
                }), () => Step("BEGIN:gate-wait"));
            }
            catch (ActivationRefused)
            {
                // Nothing journaled: put the participant back on the (unchanged) head.
                TryOpenParticipant(txn);
                throw;
            }
            Step("BEGIN");
            // C16-CP1-02: the staging evidence is re-validated (every bound file re-hashed, staged rows re-digested in the
            // database, production mode) immediately before DECIDED; a failure aborts the transaction, nothing changes.
            string? why = target == "KNOWLEDGE" ? EvidenceProblem(to) : null;
            EndKeepAlive();
            string abortCode = "STAGING_EVIDENCE_INVALID";
            if (keep.Failure is { } kf) { why = $"the writer keep-alive failed ({kf.Code}): {kf.Message}"; abortCode = "KEEPALIVE_FAILED"; }
            if (why is not null)
            {
                try
                {
                    Lease.Authorised(() =>
                    {
                        ActivationJournal.Append(_s.JournalPath, ActivationJournal.Read(_s.JournalPath), txn, "ABORTED", Lease.WriterId, Lease.Epoch);
                        CleanupScratch(txn);
                        _s.WriteMarker(SiteState.OPEN);
                    });
                }
                catch (ActivationRefused ar)
                {
                    // C16-IR101-01 (re-review (b)): a writer that has lost the lock (or is poisoned) cannot journal ABORTED.
                    // The transaction is NOT aborted: it stays in flight (BEGIN only, site not OPEN) and the next lock
                    // holder recovers it (rolls it back: no DECIDED). Reported as such, never as aborted.
                    throw InFlight(txn, ar, "ABORTED");
                }
                TryOpenParticipant(txn);
                throw new ActivationRefused(abortCode, why);
            }
            try { Lease.Authorised(() => ActivationJournal.Append(_s.JournalPath, ActivationJournal.Read(_s.JournalPath), txn, "DECIDED", Lease.WriterId, Lease.Epoch)); }
            catch (ActivationRefused ar) { throw InFlight(txn, ar, "DECIDED"); }
            Step("DECIDED");
            RollForward(txn, "");
            Lease.Authorised(() => _s.WriteMarker(SiteState.OPEN));
        }
        finally { SiteInspector.Exit(_s.Root); }
        }
        finally { EndKeepAlive(); }
        TryOpenParticipant(txn);
        Log($"OPEN {txn} {target} -> {to}");
        return txn;
    }

    static ActivationRefused InFlight(string txn, ActivationRefused cause, string step) =>
        new(cause.Code == "WRITER_POISONED" ? "WRITER_POISONED" : "RECOVERY_REQUIRED",
            $"transaction {txn} is left in flight: this writer could not journal {step} ({cause.Code}: {cause.Message}); the next lock holder must recover it");

    void TryOpenParticipant(string txn)
    {
        if (_o.Participant is null || _s.ReadMarker() != SiteState.OPEN) return;
        try
        {
            var seq = HealthyExclusions().Sequence ?? 0;
            _o.Participant.Open(txn, _s.ReadPointer("KNOWLEDGE")!, _s.ReadPointer("MODELS"), seq, Lease.Epoch);
        }
        catch (Exception e) when (e is ParticipantUnavailableException or ActivationRefused)
        {
            Log("participant not reachable at OPEN; it reloads the journal head when it reconnects");
        }
    }

    /// ACT-KEEPALIVE-01: Transition's keep-alive ends before DECIDED, so the roll-forward renews the heartbeat itself, at the
    /// start and after each step. Without it a slow computer fenced itself (NOT_LOCK_HOLDER) after the switch was decided.
    /// Each renewal is the ordinary authorised Heartbeat(): a stale or replaced writer is still refused. One step that
    /// alone outlasts StaleAfterSeconds is still refused, and recovery completes the transaction.
    void RollForward(string txn, string prefix)
    {
        var b = ReadJournal().Begin(txn);
        string target = b.Target!, to = b.To!;
        void Done(string step) { Step(prefix + step); Lease.Heartbeat(); }
        Lease.Heartbeat();

        Lease.Authorised(() => _o.Database.Apply(txn, target, to));
        Done("DB_APPLIED");

        Lease.Authorised(() =>
        {
            // C16-RR-03: the KNOWLEDGE pointer (ACTIVE) changes only under the site-operation lock, which a DELTA import
            // holds while it re-checks its base ("active" policy) and publishes. Order: guard -> site-operation lock (as
            // Prune). Contended beyond the bound: nothing is written; the transaction stays DECIDED in flight and
            // recovery rolls it forward (the pointer write is idempotent).
            using var siteOp = target == "KNOWLEDGE"
                ? SiteOperations.TryAcquire(_s) ?? throw new ActivationRefused("SITE_OPERATION_CONTENDED",
                    $"transaction {txn} is DECIDED and in flight: a DELTA import holds the site-operation lock; run recover once it has finished")
                : null;
            Step(prefix + "POINTER_SITE_LOCKED");
            Directory.CreateDirectory(_s.ScratchDir);
            var tmp = Path.Combine(_s.ScratchDir, txn + ".pointer.tmp");
            using (var f = new FileStream(tmp, FileMode.Create, FileAccess.Write, FileShare.None, 4096, FileOptions.WriteThrough))
            { f.Write(Encoding.UTF8.GetBytes(to)); f.Flush(true); }
            Step(prefix + "POINTER_WRITTEN:inside");
            DurableFile.Replace(tmp, _s.Pointer(target));
            DurableFile.SyncDirectory(_s.Root);
        });
        Done("POINTER_WRITTEN");

        Lease.Authorised(() =>
        {
            var snap = HealthyExclusions();
            var ap = _s.ReadApplied();
            ap[_s.ReadPointer("KNOWLEDGE")!] = snap.Sequence!.Value;
            _s.WriteApplied(ap);
        });
        Done("EXCLUSIONS_APPLIED");

        Lease.Authorised(() => _log.AppendOnce(txn, target, to, b.Action!, HealthyExclusions().Sequence!.Value));
        Done("LOGGED");

        Lease.Authorised(() =>
        {
            // The newest exclusion state, re-read at exposure, is applied to every installed generation.
            var seq = HealthyExclusions().Sequence!.Value;
            var ap = _s.ReadApplied();
            foreach (var g in _cat.Installed()) ap[g] = seq;
            _s.WriteApplied(ap);
            var jj = ActivationJournal.Read(_s.JournalPath);
            if (!jj.Has(txn, "OPEN")) ActivationJournal.Append(_s.JournalPath, jj, txn, "OPEN", Lease.WriterId, Lease.Epoch, exclusionSeq: seq);
            CleanupScratch(txn);
        });
        Done("OPEN");
    }

    void CleanupScratch(string? txn)
    {
        if (!Directory.Exists(_s.ScratchDir)) return;
        foreach (var p in Directory.EnumerateFileSystemEntries(_s.ScratchDir))
        {
            if (txn is not null && !Path.GetFileName(p).StartsWith(txn + ".", StringComparison.Ordinal)) continue;
            if (Directory.Exists(p)) Directory.Delete(p, true); else File.Delete(p);
        }
    }

    // ------------------------------------------------------------------ recovery
    /// True when the site is not in a clean OPEN state: marker not OPEN, a transaction in flight, a torn tail, or
    /// pointers that do not follow the journal head.
    public bool NeedsRecovery()
    {
        var j = ReadJournal();
        if (_s.ReadMarker() != SiteState.OPEN || j.InFlight is not null || j.TornTail) return true;
        foreach (var target in new[] { "KNOWLEDGE", "MODELS" })
            if (j.HeadBegin(target) is { } head && _s.ReadPointer(target) != head.To) return true;
        return false;
    }

    public void Recover()
    {
        if (!Lease.IsHolder()) throw new ActivationRefused("NOT_LOCK_HOLDER", "this writer does not hold the activation lock");
        Lease.Authorised(() =>
        {
            var j = ReadJournal();
            _s.WriteMarker(SiteState.RECOVERING);
            ActivationJournal.TruncateTornTail(_s.JournalPath, j);
        });
        HealthyExclusions();
        foreach (var txn in ReadJournal().Transactions.ToList())
        {
            var j = ReadJournal();
            bool decided = j.Has(txn, "DECIDED"), aborted = j.Has(txn, "ABORTED"), open = j.Has(txn, "OPEN");
            if (!decided && !aborted)
            {
                Lease.Authorised(() => ActivationJournal.Append(_s.JournalPath, ActivationJournal.Read(_s.JournalPath), txn, "ABORTED", Lease.WriterId, Lease.Epoch));
                Step("recover:ABORTED");
            }
            else if (decided && !open)
            {
                SiteInspector.Enter(_s.Root);
                try { RollForward(txn, "recover:"); }
                finally { SiteInspector.Exit(_s.Root); }
            }
            Lease.Authorised(() => CleanupScratch(txn));
        }
        Lease.Authorised(() =>
        {
            var j = ReadJournal();
            // C16 round 3 (R3-02): every KNOWLEDGE pointer write takes the site-operation lock (guard -> site lock, as in
            // RollForward), so recovery never moves ACTIVE between a DELTA import's base re-check and its publish.
            // Contended beyond the bound: nothing is written and recovery refuses; the site stays RECOVERING.
            foreach (var target in new[] { "KNOWLEDGE", "MODELS" })
                if (j.HeadBegin(target) is { } head && _s.ReadPointer(target) != head.To)
                {
                    using var siteOp = target == "KNOWLEDGE"
                        ? SiteOperations.TryAcquire(_s) ?? throw new ActivationRefused("SITE_OPERATION_CONTENDED",
                            "recovery: the KNOWLEDGE pointer disagrees with the journal head and a DELTA import holds the site-operation lock; run recover once it has finished")
                        : null;
                    if (_s.ReadPointer(target) != head.To)
                        DurableFile.WriteAtomic(_s.Pointer(target), Encoding.UTF8.GetBytes(head.To!));
                }
            var committed = j.Transactions.Where(t => j.Has(t, "OPEN")).Select(j.Begin)
                .Select(b => new PublicationRow(b.TxnId, b.To!, "RELEASE_ACTIVATION", b.Target!)).ToList();
            _o.Database.Reconcile(_s.ReadPointer("KNOWLEDGE")!, committed);
            var seq = HealthyExclusions().Sequence!.Value;
            var ap = _s.ReadApplied();
            foreach (var g in _cat.Installed()) ap[g] = seq;
            _s.WriteApplied(ap);
            CleanupScratch(null);
            Step("recover:reconciled");
            // C16-CP1-02: recovery never reopens onto knowledge whose staging evidence no longer validates (fail closed:
            // the site stays RECOVERING and serves nothing).
            if (EvidenceProblem(_s.ReadPointer("KNOWLEDGE")!) is { } evWhy)
                throw new ActivationRefused("STAGING_EVIDENCE_INVALID", "recovery: " + evWhy);
            _s.WriteMarker(SiteState.OPEN);
        });
        TryOpenParticipant("RECOVERY");
        Log("recovery complete");
    }

    // ------------------------------------------------------------------ restore (semantics only; B08 does the media)
    public void Restore(byte[] databaseBackup)
    {
        Lease.Authorised(() =>
        {
            _s.WriteMarker(SiteState.RECOVERING);
            _o.Database.Restore(databaseBackup);
        });
        Recover();
    }

    // ------------------------------------------------------------------ exclusion acceptance
    /// Exclusion acceptance takes the same lock (the journal guard). `writeStore` (the ExclusionStore append, done by
    /// its own writer) runs under the guard; when the site is OPEN the newest state is applied at once to every
    /// installed generation, otherwise it is applied before OPEN by the transition or by recovery.
    public static void AcceptExclusion(SiteLayout site, SiteInspector inspector, Action writeStore, TimeSpan? timeout = null)
    {
        WriterLease.UnderGuard(site, () =>
        {
            writeStore();
            inspector.InvalidateCache();
            if (site.ReadMarker() != SiteState.OPEN) return 0;
            JournalState j;
            try { j = ActivationJournal.Read(site.JournalPath); } catch (JournalCorruptException) { return 0; }
            if (j.InFlight is not null) return 0;
            var snap = inspector.ReadExclusions();
            if (!snap.Healthy) throw new ActivationRefused("EXCLUSIONS_UNAVAILABLE", snap.Health + ": " + snap.Detail);
            var ap = site.ReadApplied();
            foreach (var g in inspector.Catalog.Installed()) ap[g] = snap.Sequence!.Value;
            site.WriteApplied(ap);
            return 0;
        }, timeout);
    }

    public void Dispose() => Lease.Dispose();
}
