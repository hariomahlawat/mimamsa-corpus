// Frozen REFERENCE copy of the activation-journal reader and its state queries exactly as at 773a689f
// (src/Mimamsa.Core/Activation/ActivationJournal.cs). It is test-only: the scaling benchmark measures it, and the
// differential tests require the product reader to accept exactly the journals it accepts, with the same entries,
// valid length, torn-tail flag, state answers and the same refusal message for every damaged journal.
// Do not edit to follow product changes; it is the pre-correction behaviour.
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Mimamsa.Core.Activation;

namespace Mimamsa.Tests.Activation;

static class JournalReference
{
    const string Contract = "mimamsa-corpus-contract/2.1";
    static readonly Regex TxnRx = new("^TX-[0-9]{8}-[0-9a-f]{12}$", RegexOptions.CultureInvariant);
    static readonly HashSet<string> StepNames = ["BEGIN", "DECIDED", "OPEN", "ABORTED"];

    public sealed class State
    {
        public List<JournalEntry> Entries { get; init; } = [];
        public long ValidLength { get; init; }
        public bool TornTail { get; init; }
        public bool Has(string txn, string step) => Entries.Any(e => e.TxnId == txn && e.Step == step);
        public JournalEntry Begin(string txn) => Entries.First(e => e.TxnId == txn && e.Step == "BEGIN");
        public IEnumerable<string> Transactions => Entries.Where(e => e.Step == "BEGIN").Select(e => e.TxnId);
        public string? InFlight => Transactions.FirstOrDefault(t => !Has(t, "OPEN") && !Has(t, "ABORTED"));
        public JournalEntry? HeadBegin(string target) =>
            Transactions.Where(t => Has(t, "OPEN")).Select(Begin).LastOrDefault(b => b.Target == target);
        public long LastOpenExclusionSeq => Entries.LastOrDefault(e => e.Step == "OPEN")?.ExclusionSeq ?? 0;
        public IEnumerable<string> Steps(string txn) => Entries.Where(e => e.TxnId == txn).Select(e => e.Step);
    }

    public static State Read(string path)
    {
        var bytes = DurableFile.ReadIfExists(path) ?? [];
        var entries = new List<JournalEntry>();
        long pos = 0, valid = 0;
        bool torn = false;
        string? prevSha = null;
        long maxEpoch = 0;
        while (pos < bytes.Length)
        {
            int nl = Array.IndexOf(bytes, (byte)'\n', (int)pos);
            if (nl < 0) { torn = true; break; }
            var line = bytes.AsSpan((int)pos, nl - (int)pos).ToArray();
            bool isLast = nl == bytes.Length - 1;
            JsonObject? o = null;
            try { o = CanonicalJson.ParseStrict(line).AsObject(); }
            catch (Exception) when (isLast) { torn = true; break; }
            catch (Exception) { throw new JournalCorruptException($"journal line {entries.Count + 1} unparseable (not the last line)"); }
            if (!CanonicalJson.Bytes(o).AsSpan().SequenceEqual(line)) throw new JournalCorruptException($"journal line {entries.Count + 1} is not canonical");
            var e = Validate(o, entries, prevSha, ref maxEpoch, CanonicalJson.Sha256Hex(line));
            entries.Add(e);
            prevSha = e.LineSha256;
            pos = nl + 1;
            valid = pos;
        }
        return new State { Entries = entries, ValidLength = valid, TornTail = torn || valid < bytes.Length };
    }

    static JournalEntry Validate(JsonObject o, List<JournalEntry> prior, string? prevSha, ref long maxEpoch, string lineSha)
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
        var steps = prior.Where(e => e.TxnId == txn).Select(e => e.Step).ToHashSet();
        switch (step)
        {
            case "BEGIN":
                if (steps.Count > 0) Fail("duplicate BEGIN");
                if (target is not ("KNOWLEDGE" or "MODELS") || to is null || !o.ContainsKey("from") || action is not ("ACTIVATE" or "ROLLBACK" or "RESTORE")) Fail("BEGIN fields");
                var open = prior.Where(e => e.Step == "BEGIN").Select(e => e.TxnId)
                    .FirstOrDefault(t => !prior.Any(e => e.TxnId == t && (e.Step == "OPEN" || e.Step == "ABORTED")));
                if (open is not null) Fail("BEGIN while another transaction is in flight");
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
}
