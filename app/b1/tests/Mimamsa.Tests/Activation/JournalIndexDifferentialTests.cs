// V3 successor switch-latency correction: the single-pass indexed journal reader must be observationally identical to
// the reference reader at 773a689f (JournalReference) — same accepted journals, entries, valid length, torn-tail flag,
// state answers, and the same JournalCorruptException message for every damaged journal — while scaling linearly.
using System.Diagnostics;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;

namespace Mimamsa.Tests.Activation;

public class JournalIndexDifferentialTests : IDisposable
{
    readonly string _dir = Path.Combine(Path.GetTempPath(), "mimamsa-journal-diff-" + Guid.NewGuid().ToString("N")[..8]);
    public JournalIndexDifferentialTests() => Directory.CreateDirectory(_dir);
    public void Dispose() { try { Directory.Delete(_dir, true); } catch (IOException) { } }

    // ------------------------------------------------------------------ journal builder (chain and seq kept correct)
    sealed class B
    {
        public readonly List<JsonObject> Recs = [];
        public B Add(string txn, string step, long epoch = 1, string? target = "KNOWLEDGE", long? xs = null, Action<JsonObject>? tweak = null)
        {
            var o = new JsonObject
            {
                ["contract"] = ActivationJournal.Contract, ["record_kind"] = "activation_journal_record", ["txn_id"] = txn, ["step"] = step,
                ["writer"] = new JsonObject { ["writer_id"] = "writer-" + epoch, ["lock_epoch"] = epoch }, ["at"] = "2026-12-13T00:00:00.000000Z",
            };
            if (step == "BEGIN") { o["target"] = target; o["from"] = "GEN-A"; o["to"] = "GEN-B"; o["action"] = "ACTIVATE"; }
            if (step == "OPEN") o["exclusion_seq"] = xs ?? Recs.Count;
            tweak?.Invoke(o);
            Recs.Add(o);
            return this;
        }
        public byte[] Bytes(bool fixSeqAndChain = true)
        {
            var ms = new MemoryStream(); string? prev = null; long seq = 0;
            foreach (var r in Recs)
            {
                var o = (JsonObject)r.DeepClone();
                if (fixSeqAndChain || !o.ContainsKey("seq")) o["seq"] ??= ++seq; else seq++;
                if (fixSeqAndChain) { o["seq"] = seq; }
                if (!o.ContainsKey("previous_record_sha256")) o["previous_record_sha256"] = prev;
                var b = CanonicalJson.Bytes(o);
                prev = CanonicalJson.Sha256Hex(b);
                ms.Write(b); ms.WriteByte((byte)'\n');
            }
            return ms.ToArray();
        }
    }
    static string T(int i) => $"TX-20261213-{i:x12}";

    string Put(byte[] bytes)
    {
        var p = Path.Combine(_dir, Guid.NewGuid().ToString("N") + ".jsonl");
        File.WriteAllBytes(p, bytes);
        return p;
    }

    /// Compare product and reference on one file; returns the outcome label for adverse assertions.
    static string Same(string path)
    {
        JournalReference.State? r = null; JournalState? p = null; string? re = null, pe = null;
        try { r = JournalReference.Read(path); } catch (JournalCorruptException e) { re = e.Message; }
        try { p = ActivationJournal.Read(path); } catch (JournalCorruptException e) { pe = e.Message; }
        Assert.Equal(re, pe);
        if (re is not null) return "CORRUPT: " + re;
        Assert.Equal(r!.Entries, p!.Entries);
        Assert.Equal(r.ValidLength, p.ValidLength);
        Assert.Equal(r.TornTail, p.TornTail);
        Assert.Equal(r.InFlight, p.InFlight);
        Assert.Equal(r.LastOpenExclusionSeq, p.LastOpenExclusionSeq);
        Assert.Equal(r.HeadBegin("KNOWLEDGE"), p.HeadBegin("KNOWLEDGE"));
        Assert.Equal(r.HeadBegin("MODELS"), p.HeadBegin("MODELS"));
        Assert.Equal(r.Transactions.ToList(), p.Transactions.ToList());
        foreach (var t in r.Entries.Select(e => e.TxnId).Distinct().Append(T(999999)))
        {
            Assert.Equal(r.Steps(t).ToList(), p.Steps(t).ToList());
            foreach (var s in new[] { "BEGIN", "DECIDED", "OPEN", "ABORTED" }) Assert.Equal(r.Has(t, s), p.Has(t, s));
            if (r.Has(t, "BEGIN")) Assert.Equal(r.Begin(t), p.Begin(t));
            else { Assert.Throws<InvalidOperationException>(() => r.Begin(t)); Assert.Throws<InvalidOperationException>(() => p.Begin(t)); }
        }
        return p.TornTail ? "TORN" : "OK";
    }

    // ------------------------------------------------------------------ valid journals
    [Theory]
    [InlineData(0)] [InlineData(1)] [InlineData(2)] [InlineData(7)] [InlineData(40)]
    public void Valid_journals_read_identically(int n)
    {
        Assert.Equal("OK", Same(JournalGen.Write(Path.Combine(_dir, "v" + n), n)));
        if (n > 0) Assert.Equal("OK", Same(JournalGen.Write(Path.Combine(_dir, "f" + n), n, lastInFlight: true)));
    }

    [Fact]
    public void Aborted_transactions_epoch_takeovers_and_both_targets_read_identically()
    {
        var b = new B().Add(T(1), "BEGIN").Add(T(1), "DECIDED").Add(T(1), "OPEN", xs: 5)
            .Add(T(2), "BEGIN", target: "MODELS").Add(T(2), "ABORTED")
            .Add(T(3), "BEGIN", epoch: 2, target: "MODELS").Add(T(3), "DECIDED", epoch: 2).Add(T(3), "OPEN", epoch: 2, xs: 9)
            .Add(T(4), "BEGIN", epoch: 3).Add(T(4), "DECIDED", epoch: 3);
        var p = Put(b.Bytes());
        Assert.Equal("OK", Same(p));
        var s = ActivationJournal.Read(p);
        Assert.Equal(T(4), s.InFlight);
        Assert.Equal(T(1), s.HeadBegin("KNOWLEDGE")!.TxnId);
        Assert.Equal(T(3), s.HeadBegin("MODELS")!.TxnId);
        Assert.Equal(9, s.LastOpenExclusionSeq);
    }

    // ------------------------------------------------------------------ adverse: every refusal identical
    public static TheoryData<string> Adverse => new()
    {
        "duplicate_begin", "begin_while_in_flight", "decided_without_begin", "decided_twice", "open_without_decided", "open_twice",
        "aborted_after_decided", "aborted_after_open", "open_after_aborted", "stale_writer_epoch_down", "broken_chain", "seq_gap",
        "unknown_field", "bad_txn_id", "bad_step", "bad_writer", "begin_fields", "open_without_exclusion_seq", "wrong_contract",
        "middle_unparseable", "middle_non_canonical",
    };

    [Theory]
    [MemberData(nameof(Adverse))]
    public void Damaged_journals_are_refused_identically(string kind)
    {
        var b = new B().Add(T(1), "BEGIN").Add(T(1), "DECIDED").Add(T(1), "OPEN");
        byte[] bytes;
        switch (kind)
        {
            case "duplicate_begin": b.Add(T(1), "BEGIN"); break;
            case "begin_while_in_flight": b.Add(T(2), "BEGIN").Add(T(3), "BEGIN"); break;
            case "decided_without_begin": b.Add(T(2), "DECIDED"); break;
            case "decided_twice": b.Add(T(2), "BEGIN").Add(T(2), "DECIDED").Add(T(2), "DECIDED"); break;
            case "open_without_decided": b.Add(T(2), "BEGIN").Add(T(2), "OPEN"); break;
            case "open_twice": b.Add(T(1), "OPEN"); break;
            case "aborted_after_decided": b.Add(T(2), "BEGIN").Add(T(2), "DECIDED").Add(T(2), "ABORTED"); break;
            case "aborted_after_open": b.Add(T(1), "ABORTED"); break;
            case "open_after_aborted": b.Add(T(2), "BEGIN").Add(T(2), "ABORTED").Add(T(2), "OPEN"); break;
            case "stale_writer_epoch_down": b.Add(T(2), "BEGIN", epoch: 3).Add(T(2), "DECIDED", epoch: 2); break;
            case "unknown_field": b.Add(T(2), "BEGIN", tweak: o => o["extra"] = 1); break;
            case "bad_txn_id": b.Add("TX-2026-zz", "BEGIN"); break;
            case "bad_step": b.Add(T(2), "COMMIT"); break;
            case "bad_writer": b.Add(T(2), "BEGIN", tweak: o => o["writer"] = new JsonObject { ["writer_id"] = "w", ["lock_epoch"] = 1 }); break;
            case "begin_fields": b.Add(T(2), "BEGIN", target: "ELSEWHERE"); break;
            case "open_without_exclusion_seq": b.Add(T(2), "BEGIN").Add(T(2), "DECIDED").Add(T(2), "OPEN", tweak: o => o.Remove("exclusion_seq")); break;
            case "wrong_contract": b.Add(T(2), "BEGIN", tweak: o => o["contract"] = "other/1"); break;
        }
        bytes = b.Bytes();
        var lines = Encoding.UTF8.GetString(bytes).Split('\n').Where(l => l.Length > 0).ToList();
        string Join(IEnumerable<string> ls) => string.Concat(ls.Select(l => l + "\n"));
        switch (kind)
        {
            case "broken_chain":
                var o = JsonNode.Parse(lines[1])!.AsObject(); o["previous_record_sha256"] = new string('0', 64);
                lines[1] = Encoding.UTF8.GetString(CanonicalJson.Bytes(o)); bytes = Encoding.UTF8.GetBytes(Join(lines)); break;
            case "seq_gap":
                var g = JsonNode.Parse(lines[2])!.AsObject(); g["seq"] = 7;
                lines[2] = Encoding.UTF8.GetString(CanonicalJson.Bytes(g)); bytes = Encoding.UTF8.GetBytes(Join(lines.Append(lines[0]))); break;
            case "middle_unparseable": lines[1] = "{not json"; bytes = Encoding.UTF8.GetBytes(Join(lines)); break;
            case "middle_non_canonical": lines[1] = lines[1].Replace("{", "{ ", StringComparison.Ordinal); bytes = Encoding.UTF8.GetBytes(Join(lines)); break;
        }
        var label = Same(Put(bytes));
        Assert.StartsWith("CORRUPT: ", label);
    }

    [Fact]
    public void Torn_tails_unterminated_or_unparseable_last_line_are_identical()
    {
        var good = new B().Add(T(1), "BEGIN").Add(T(1), "DECIDED").Bytes();
        Assert.Equal("TORN", Same(Put([.. good, .. Encoding.UTF8.GetBytes("{\"contract\":")])));          // unterminated
        Assert.Equal("TORN", Same(Put([.. good, .. Encoding.UTF8.GetBytes("{broken\n")])));               // unparseable last
        Assert.Equal("OK", Same(Put([])));                                                                 // empty
        Assert.Equal("OK", Same(Path.Combine(_dir, "missing.jsonl")));                                     // absent
    }

    // ------------------------------------------------------------------ randomised differential (chained, so step logic is reached)
    [Fact]
    public void Random_step_sequences_are_judged_identically()
    {
        var rng = new Random(20261213);
        string[] steps = ["BEGIN", "BEGIN", "DECIDED", "DECIDED", "OPEN", "OPEN", "ABORTED"];
        int corrupt = 0, ok = 0;
        for (int round = 0; round < 1500; round++)
        {
            // a mostly valid walk (the engine's own order) with occasional injected faults: a random step for a random
            // transaction, or an epoch change (up = takeover, down = stale writer)
            var b = new B(); long epoch = 1; int next = 1; string? cur = null; string curStep = "";
            int len = rng.Next(1, 60);
            double fault = round % 3 == 0 ? 0.0 : 0.03;
            for (int i = 0; i < len; i++)
            {
                if (rng.NextDouble() < fault / 2) epoch += rng.Next(0, 3) == 0 ? -1 : 1;
                if (epoch < 1) epoch = 1;
                string target = rng.Next(4) == 0 ? "MODELS" : "KNOWLEDGE";
                if (rng.NextDouble() < fault) { b.Add(T(rng.Next(1, next + 1)), steps[rng.Next(steps.Length)], epoch, target, rng.Next(0, 50)); continue; }
                if (cur is null) { cur = T(next++); curStep = "BEGIN"; }
                else if (curStep == "BEGIN") curStep = rng.Next(5) == 0 ? "ABORTED" : "DECIDED";
                else if (curStep == "DECIDED") curStep = "OPEN";
                b.Add(cur, curStep, epoch, target, rng.Next(0, 50));
                if (curStep is "OPEN" or "ABORTED") cur = null;
            }
            var label = Same(Put(b.Bytes()));
            if (label.StartsWith("CORRUPT", StringComparison.Ordinal)) corrupt++; else ok++;
        }
        Assert.True(corrupt > 100 && ok > 100, $"fuzz must exercise both outcomes (corrupt {corrupt}, ok {ok})");
    }

    [Fact]
    public void Append_after_indexed_read_validates_and_chains_as_before()
    {
        var p = JournalGen.Write(Path.Combine(_dir, "ap"), 20);
        var s = ActivationJournal.Read(p);
        ActivationJournal.Append(p, s, T(21), "BEGIN", "bench-writer", 1, "KNOWLEDGE", "GEN-A", "GEN-B", "ACTIVATE");
        s = ActivationJournal.Read(p);
        Assert.Equal(T(21), s.InFlight);
        Assert.Throws<JournalCorruptException>(() => ActivationJournal.Append(p, s, T(22), "BEGIN", "bench-writer", 1, "KNOWLEDGE", "GEN-A", "GEN-B", "ACTIVATE"));
        Assert.Throws<ActivationRefused>(() => ActivationJournal.Append(p, ActivationJournal.Read(p), T(21), "DECIDED", "old-writer", 0 + 0));
        ActivationJournal.Append(p, ActivationJournal.Read(p), T(21), "DECIDED", "bench-writer", 1);
        ActivationJournal.Append(p, ActivationJournal.Read(p), T(21), "OPEN", "bench-writer", 1, exclusionSeq: 4);
        Assert.Equal("OK", Same(p));
        Assert.Null(ActivationJournal.Read(p).InFlight);
    }

    // ------------------------------------------------------------------ scaling guard (the reference needs minutes here)
    [Fact]
    public void A_3000_transaction_journal_reads_in_linear_time()
    {
        var p = JournalGen.Write(Path.Combine(_dir, "big"), 3000);
        ActivationJournal.Read(p);
        var sw = Stopwatch.StartNew();
        var s = ActivationJournal.Read(p);
        _ = s.InFlight; _ = s.HeadBegin("KNOWLEDGE");
        Assert.Equal(9000, s.Entries.Count);
        Assert.True(sw.Elapsed < TimeSpan.FromSeconds(15), $"read took {sw.Elapsed} (reference is cubic: about 2 minutes)");
    }
}
