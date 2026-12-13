// Opt-in scaling benchmark for the activation journal (V3 successor: switch-latency investigation). Runs only with
// MIMAMSA_JOURNAL_BENCH=1; writes JSON lines to MIMAMSA_JOURNAL_BENCH_OUT (or the test output). Measures, for synthetic
// journals of N completed transactions (BEGIN, DECIDED, OPEN; the lifecycle harness's shape): the reference reader at
// 773a689f, the product reader, the product state queries a switch performs, and one product Append.
using System.Diagnostics;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;

namespace Mimamsa.Tests.Activation;

public static class JournalGen
{
    /// Write a valid journal of `txns` transactions (each BEGIN, DECIDED, OPEN) and return its path.
    public static string Write(string dir, int txns, int epoch = 1, bool lastInFlight = false)
    {
        Directory.CreateDirectory(dir);
        var path = Path.Combine(dir, "journal.jsonl");
        using var f = new FileStream(path, FileMode.Create, FileAccess.Write);
        string? prev = null; long seq = 0;
        void Line(JsonObject o)
        {
            o["seq"] = ++seq; o["previous_record_sha256"] = prev;
            var b = CanonicalJson.Bytes(o);
            prev = CanonicalJson.Sha256Hex(b);
            f.Write(b); f.WriteByte((byte)'\n');
        }
        JsonObject Rec(string txn, string step) => new()
        {
            ["contract"] = ActivationJournal.Contract, ["record_kind"] = "activation_journal_record", ["txn_id"] = txn, ["step"] = step,
            ["writer"] = new JsonObject { ["writer_id"] = "bench-writer", ["lock_epoch"] = epoch }, ["at"] = "2026-12-13T00:00:00.000000Z",
        };
        for (int i = 1; i <= txns; i++)
        {
            var txn = $"TX-20261213-{i:x12}";
            var b = Rec(txn, "BEGIN");
            b["target"] = i % 10 == 0 ? "MODELS" : "KNOWLEDGE"; b["from"] = i % 2 == 0 ? "GEN-B" : "GEN-A"; b["to"] = i % 2 == 0 ? "GEN-A" : "GEN-B";
            b["action"] = i % 2 == 0 ? "ROLLBACK" : "ACTIVATE";
            Line(b);
            if (lastInFlight && i == txns) break;
            Line(Rec(txn, "DECIDED"));
            var o = Rec(txn, "OPEN"); o["exclusion_seq"] = i; Line(o);
        }
        return path;
    }
}

public class JournalScalingBench
{
    static double Ms(Action a, int reps)
    {
        a();                                              // warm-up (JIT)
        var sw = Stopwatch.StartNew();
        for (int i = 0; i < reps; i++) a();
        return Math.Round(sw.Elapsed.TotalMilliseconds / reps, 3);
    }

    [Fact]
    public void Journal_read_validate_and_state_queries_scale()
    {
        if (Environment.GetEnvironmentVariable("MIMAMSA_JOURNAL_BENCH") != "1") return;
        var outPath = Environment.GetEnvironmentVariable("MIMAMSA_JOURNAL_BENCH_OUT");
        var sizes = (Environment.GetEnvironmentVariable("MIMAMSA_JOURNAL_BENCH_SIZES") ?? "50,100,200,400,800,1000,1600")
            .Split(',').Select(int.Parse);
        bool reference = Environment.GetEnvironmentVariable("MIMAMSA_JOURNAL_BENCH_REFERENCE") != "0";
        var root = Path.Combine(Path.GetTempPath(), "mimamsa-journal-bench-" + Guid.NewGuid().ToString("N")[..8]);
        try
        {
            foreach (var n in sizes)
            {
                var path = JournalGen.Write(Path.Combine(root, n.ToString()), n);
                int reps = n <= 200 ? 5 : n <= 800 ? 2 : 1;
                var r = new JsonObject { ["txns"] = n, ["records"] = 3 * n, ["bytes"] = new FileInfo(path).Length };
                if (reference)
                {
                    r["reference_read_ms"] = Ms(() => JournalReference.Read(path), reps);
                    var rs = JournalReference.Read(path);
                    r["reference_queries_ms"] = Ms(() => { _ = rs.InFlight; _ = rs.HeadBegin("KNOWLEDGE"); _ = rs.LastOpenExclusionSeq; }, reps);
                }
                r["product_read_ms"] = Ms(() => ActivationJournal.Read(path), reps);
                var s = ActivationJournal.Read(path);
                r["product_queries_ms"] = Ms(() => { _ = s.InFlight; _ = s.HeadBegin("KNOWLEDGE"); _ = s.LastOpenExclusionSeq; }, reps);
                // one Append of a new BEGIN on a copy (a switch appends BEGIN, DECIDED and OPEN, re-reading before each)
                var copy = path + ".append";
                File.Copy(path, copy, true);
                var cs = ActivationJournal.Read(copy);
                var sw = Stopwatch.StartNew();
                ActivationJournal.Append(copy, cs, $"TX-20261213-{n + 1:x12}", "BEGIN", "bench-writer", 1, "KNOWLEDGE", "GEN-A", "GEN-B", "ACTIVATE");
                r["product_append_ms"] = Math.Round(sw.Elapsed.TotalMilliseconds, 3);
                var line = r.ToJsonString();
                if (outPath is { Length: > 0 }) File.AppendAllText(outPath, line + "\n"); else Console.WriteLine(line);
            }
        }
        finally { try { Directory.Delete(root, true); } catch (IOException) { } }
    }
}
