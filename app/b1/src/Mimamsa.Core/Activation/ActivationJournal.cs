// C16 B06: the durable activation journal (architecture section 8.2; interface B06 section 1;
// ACTIVATION_JOURNAL_RECORD_SCHEMA.json). journal\journal.jsonl, append-only, one canonical JSON record per line,
// LF-terminated, written through and flushed to the device (FlushFileBuffers / fsync) before the caller performs the
// next effect. Steps: BEGIN, DECIDED (the ONE commit decision), OPEN, ABORTED. Each record chains to the sha256 of the
// previous line's bytes (without the LF) and carries the writer's lock epoch; epochs never decrease along the file.
// Reader rules: an unterminated or unparseable LAST line is a torn tail and is treated as absent (the next writer
// truncates it during recovery); any other damage (unparseable or non-canonical line in the middle, a broken chain, an
// epoch that goes down, an impossible step order) is corruption: JournalCorruptException, and the site fails closed.
// V3 successor (switch-latency correction): the reader validates in ONE pass with an incremental per-transaction index
// (JournalIndex) instead of rescanning every earlier record for each record (cubic in the journal length: ~3.5 s per
// read at 1,000 transactions, several reads per switch). Every check, its order and its refusal message are unchanged;
// the state queries answer from the same index. The full history is still read, parsed, canonical-checked and
// hash-chained on every read; nothing is cached across reads, truncated or skipped.
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Activation;

public sealed record JournalEntry(long Seq, string TxnId, string Step, string? Target, string? From, string? To, string? Action,
    long? ExclusionSeq, string WriterId, long LockEpoch, string At, string LineSha256);

public sealed class JournalCorruptException(string message) : Exception(message);

public sealed class JournalState
{
    public IReadOnlyList<JournalEntry> Entries { get; init; } = [];
    /// Byte length of the valid prefix (everything after it is a torn tail).
    public long ValidLength { get; init; }
    public bool TornTail { get; init; }
    public long MaxEpoch => Entries.Count == 0 ? 0 : Entries[^1].LockEpoch;
    public string? LastLineSha256 => Entries.Count == 0 ? null : Entries[^1].LineSha256;

    JournalIndex? _index;
    /// The per-transaction index over Entries (built by Read during validation; built once on demand otherwise).
    internal JournalIndex Index
    {
        get => _index ?? Interlocked.CompareExchange(ref _index, JournalIndex.Of(Entries), null) ?? _index!;
        init => _index = value;
    }

    public IEnumerable<string> Steps(string txn) => Index.Steps(txn);
    public bool Has(string txn, string step) => Index.Has(txn, step);
    public JournalEntry Begin(string txn) => Index.Begin(txn) ?? throw new InvalidOperationException("Sequence contains no matching element");
    public IEnumerable<string> Transactions => Index.Transactions;

    /// The transaction with BEGIN but neither OPEN nor ABORTED, if any (at most one by construction).
    public string? InFlight => Index.FirstInFlight;

    /// The last OPEN transaction per target (the journal head the pointers and views must follow).
    public JournalEntry? HeadBegin(string target) => Index.HeadBegin(target);

    public long LastOpenExclusionSeq => Index.LastOpen?.ExclusionSeq ?? 0;
}

/// Incremental index over a journal prefix, in record order. Add() is O(1) amortised; every query is O(1) or O(steps of
/// one transaction), except FirstInFlight, which is O(transactions in flight) — at most one in any journal that passed
/// validation. Answers are exactly those of the former linear queries over the same entries.
sealed class JournalIndex
{
    sealed class Txn
    {
        public required JournalEntry? BeginEntry;   // null only for a transaction whose first record is not BEGIN
        public readonly List<string> Steps = [];
        public readonly HashSet<string> StepSet = [];
        public int BeginOrder = -1;                 // position among BEGIN records
    }
    readonly Dictionary<string, Txn> _txns = new(StringComparer.Ordinal);
    readonly List<string> _beginOrder = [];
    readonly SortedDictionary<int, string> _inFlight = [];          // BEGIN order -> txn, for BEGINs without OPEN/ABORTED
    readonly Dictionary<string, JournalEntry> _head = new(StringComparer.Ordinal);   // target -> BEGIN of head OPEN txn
    readonly Dictionary<string, int> _headOrder = new(StringComparer.Ordinal);
    public int Count { get; private set; }
    public JournalEntry? LastOpen { get; private set; }

    public static JournalIndex Of(IReadOnlyList<JournalEntry> entries)
    {
        var ix = new JournalIndex();
        foreach (var e in entries) ix.Add(e);
        return ix;
    }

    /// The set of steps already recorded for a transaction (empty when it has none).
    public IReadOnlySet<string> StepSet(string txn) => _txns.TryGetValue(txn, out var t) ? t.StepSet : EmptySet;
    static readonly HashSet<string> EmptySet = [];

    public void Add(JournalEntry e)
    {
        Count++;
        if (!_txns.TryGetValue(e.TxnId, out var t)) _txns[e.TxnId] = t = new Txn { BeginEntry = null };
        t.Steps.Add(e.Step);
        t.StepSet.Add(e.Step);
        switch (e.Step)
        {
            case "BEGIN":
                if (t.BeginEntry is null) { t.BeginEntry = e; t.BeginOrder = _beginOrder.Count; }
                _beginOrder.Add(e.TxnId);
                if (!t.StepSet.Contains("OPEN") && !t.StepSet.Contains("ABORTED")) _inFlight[_beginOrder.Count - 1] = e.TxnId;
                if (t.StepSet.Contains("OPEN")) Head(t, _beginOrder.Count - 1);
                break;
            case "OPEN":
                LastOpen = e;
                Settle(t);
                if (t.BeginEntry is not null) Head(t, t.BeginOrder);
                break;
            case "ABORTED":
                Settle(t);
                break;
        }
    }

    void Settle(Txn t)
    {
        // every BEGIN occurrence of this transaction stops being in flight
        if (_inFlight.Count == 0) return;
        foreach (var k in _inFlight.Where(kv => kv.Value == t.BeginEntry?.TxnId).Select(kv => kv.Key).ToList()) _inFlight.Remove(k);
    }

    void Head(Txn t, int order)
    {
        var b = t.BeginEntry!;
        if (b.Target is null) return;
        if (!_headOrder.TryGetValue(b.Target, out var cur) || order >= cur) { _headOrder[b.Target] = order; _head[b.Target] = b; }
    }

    public IEnumerable<string> Steps(string txn) => _txns.TryGetValue(txn, out var t) ? t.Steps : [];
    public bool Has(string txn, string step) => _txns.TryGetValue(txn, out var t) && t.StepSet.Contains(step);
    public JournalEntry? Begin(string txn) => _txns.TryGetValue(txn, out var t) ? t.BeginEntry : null;
    public IEnumerable<string> Transactions => _beginOrder;
    public string? FirstInFlight => _inFlight.Count == 0 ? null : _inFlight.First().Value;
    public JournalEntry? HeadBegin(string target) => _head.GetValueOrDefault(target);
}

public static class ActivationJournal
{
    public const string Contract = "mimamsa-corpus-contract/2.1";
    static readonly Regex TxnRx = new("^TX-[0-9]{8}-[0-9a-f]{12}$", RegexOptions.CultureInvariant);
    static readonly HashSet<string> StepNames = ["BEGIN", "DECIDED", "OPEN", "ABORTED"];

    public static JournalState Read(string path)
    {
        var bytes = DurableFile.ReadIfExists(path) ?? [];
        var entries = new List<JournalEntry>();
        var index = new JournalIndex();
        long pos = 0, valid = 0;
        bool torn = false;
        string? prevSha = null;
        long maxEpoch = 0;
        while (pos < bytes.Length)
        {
            int nl = Array.IndexOf(bytes, (byte)'\n', (int)pos);
            if (nl < 0) { torn = true; break; }                        // unterminated last line: torn tail
            var line = bytes.AsSpan((int)pos, nl - (int)pos).ToArray();
            bool isLast = nl == bytes.Length - 1;
            JsonObject? o = null;
            try { o = CanonicalJson.ParseStrict(line).AsObject(); }
            catch (Exception) when (isLast) { torn = true; break; }     // unparseable LAST line: torn tail
            catch (Exception) { throw new JournalCorruptException($"journal line {entries.Count + 1} unparseable (not the last line)"); }
            if (!CanonicalJson.Bytes(o).AsSpan().SequenceEqual(line)) throw new JournalCorruptException($"journal line {entries.Count + 1} is not canonical");
            var e = Validate(o, index, prevSha, ref maxEpoch, CanonicalJson.Sha256Hex(line));
            entries.Add(e);
            index.Add(e);
            prevSha = e.LineSha256;
            pos = nl + 1;
            valid = pos;
        }
        return new JournalState { Entries = entries, Index = index, ValidLength = valid, TornTail = torn || valid < bytes.Length };
    }

    /// Best-effort step list for diagnostics and observation (never used for decisions).
    public static List<string> DiagnosticSteps(string path)
    {
        var outl = new List<string>();
        var bytes = DurableFile.ReadIfExists(path) ?? [];
        var text = Encoding.UTF8.GetString(bytes);
        var lines = text.Split('\n');
        for (int i = 0; i < lines.Length - 1; i++)       // complete lines only
        {
            try { if ((string?)JsonNode.Parse(lines[i])?["step"] is { } s) outl.Add(s); } catch (Exception) { }
        }
        return outl;
    }

    static JournalEntry Validate(JsonObject o, JournalIndex prior, string? prevSha, ref long maxEpoch, string lineSha)
    {
        string Fail(string why) => throw new JournalCorruptException($"journal record {prior.Count + 1}: {why}");
        if ((string?)o["contract"] != Contract || (string?)o["record_kind"] != "activation_journal_record") Fail("contract or record kind");
        var allowed = new HashSet<string> { "contract", "record_kind", "seq", "previous_record_sha256", "txn_id", "step", "target", "from", "to", "action", "exclusion_seq", "writer", "at" };
        foreach (var kv in o) if (!allowed.Contains(kv.Key)) Fail("unknown field " + kv.Key);
        long seq = (long?)o["seq"] ?? -1;
        if (seq != prior.Count + 1) Fail("sequence gap");
        if ((string?)o["previous_record_sha256"] != prevSha) Fail("hash chain broken");
        var txn = (string?)o["txn_id"] ?? "";
        if (!TxnRx.IsMatch(txn)) Fail("txn_id");
        var step = (string?)o["step"] ?? "";
        if (!StepNames.Contains(step)) Fail("step");
        var w = o["writer"] as JsonObject;
        var wid = (string?)w?["writer_id"];
        long epoch = (long?)w?["lock_epoch"] ?? 0;
        if (wid is null || wid.Length < 3 || epoch < 1) Fail("writer");
        if (epoch < maxEpoch) Fail("lock epoch went down (a stale writer appended after a takeover)");
        maxEpoch = epoch;
        var at = (string?)o["at"] ?? Fail("at");
        string? target = (string?)o["target"], from = (string?)o["from"], to = (string?)o["to"], action = (string?)o["action"];
        long? xs = (long?)o["exclusion_seq"];
        var steps = prior.StepSet(txn);
        switch (step)
        {
            case "BEGIN":
                if (steps.Count > 0) Fail("duplicate BEGIN");
                if (target is not ("KNOWLEDGE" or "MODELS") || to is null || !o.ContainsKey("from") || action is not ("ACTIVATE" or "ROLLBACK" or "RESTORE")) Fail("BEGIN fields");
                if (prior.FirstInFlight is not null) Fail("BEGIN while another transaction is in flight");
                break;
            case "DECIDED":
                if (!steps.SetEquals(["BEGIN"])) Fail("DECIDED out of order");
                break;
            case "OPEN":
                if (!steps.Contains("DECIDED") || steps.Contains("OPEN") || steps.Contains("ABORTED")) Fail("OPEN out of order");
                if (xs is null) Fail("OPEN without exclusion_seq");
                break;
            case "ABORTED":
                if (!steps.SetEquals(["BEGIN"])) Fail("ABORTED out of order");
                break;
        }
        return new JournalEntry(seq, txn, step, target, from, to, action, xs, wid!, epoch, at, lineSha);
    }

    public static string NowIso() => DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.ffffff'Z'", System.Globalization.CultureInfo.InvariantCulture);

    /// Append one record. The caller holds the writer guard and has verified it is the lock holder. Refuses when the
    /// file has a torn tail (recovery truncates it first) or when the writer's epoch is below the journal's.
    public static JournalEntry Append(string path, JournalState current, string txn, string step, string writerId, long epoch,
        string? target = null, string? from = null, string? to = null, string? action = null, long? exclusionSeq = null)
    {
        if (current.TornTail) throw new InvalidOperationException("journal has a torn tail: recover first");
        if (epoch < current.MaxEpoch) throw new ActivationRefused("NOT_LOCK_HOLDER", "a lower lock epoch cannot append after a takeover");
        var o = new JsonObject
        {
            ["contract"] = Contract, ["record_kind"] = "activation_journal_record", ["seq"] = current.Entries.Count + 1,
            ["previous_record_sha256"] = current.LastLineSha256, ["txn_id"] = txn, ["step"] = step,
            ["writer"] = new JsonObject { ["writer_id"] = writerId, ["lock_epoch"] = epoch }, ["at"] = NowIso(),
        };
        if (step == "BEGIN") { o["target"] = target; o["from"] = from; o["to"] = to; o["action"] = action; }
        if (step == "OPEN") o["exclusion_seq"] = exclusionSeq ?? 0;
        var line = CanonicalJson.Bytes(o);
        long maxEpoch = current.MaxEpoch;
        var entry = Validate(CanonicalJson.ParseStrict(line).AsObject(), current.Index, current.LastLineSha256, ref maxEpoch, CanonicalJson.Sha256Hex(line));
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        using (var f = new FileStream(path, FileMode.OpenOrCreate, FileAccess.Write, FileShare.Read, 4096, FileOptions.WriteThrough))
        {
            if (f.Length != current.ValidLength) throw new InvalidOperationException("journal changed underneath the writer");
            f.Seek(0, SeekOrigin.End);
            var buf = new byte[line.Length + 1];
            line.CopyTo(buf, 0);
            buf[^1] = (byte)'\n';
            f.Write(buf);
            f.Flush(true);                                   // FlushFileBuffers / fsync before the next effect
        }
        return entry;
    }

    /// Recovery: drop a torn tail (the reader already treats it as absent).
    public static void TruncateTornTail(string path, JournalState s)
    {
        if (!s.TornTail) return;
        using var f = new FileStream(path, FileMode.Open, FileAccess.Write, FileShare.Read, 4096, FileOptions.WriteThrough);
        f.SetLength(s.ValidLength);
        f.Flush(true);
    }
}
