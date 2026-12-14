// R1 operator exclusion acceptance (runbook §4; Fable runbook review B2). A .NET port of the canonical Python writer
// ExclusionStore.append (app/contract/mimamsa_contract/exclusions.py), byte-compatible with it and with the
// ExclusionReader, used by the activation tool's `accept-exclusion` command under the journal guard
// (ActivationEngine.AcceptExclusion) so an exclusion can never race a generation transition.
//
// Order (as Python): store LOCK (O_EXCL, shared with the Python writer) -> read ACCEPTED -> idempotent retry when the
// same digest is already accepted -> VERIFY (trusted 'register' signature, structure, sequence > current, every row
// names a doc id or copy hash, register digest) BEFORE anything is written -> staging (exclusive, fsynced) -> pair
// moved into pairs/ -> ACCEPTED.json.tmp (fsynced) -> compare-and-set re-read -> latch (first acceptance only) ->
// atomic replace of ACCEPTED. Not replicated from Python: the full JSON-schema validation of `exclusion_update`
// (the structural checks below are the ones the reader and the response boundary depend on); disclosed in the runbook.
using System.Text;
using System.Text.Json.Nodes;

namespace Mimamsa.Core.Activation;

public sealed record ExclusionAck(string OperationId, long Sequence, string Digest, long Epoch, bool Retried);

public static class ExclusionStoreWriter
{
    public static ExclusionAck Append(SiteLayout site, byte[] update, byte[] signature, bool production, DateOnly today, string? operationId = null)
    {
        var dir = site.ExclusionsDir;
        Directory.CreateDirectory(dir);
        var lockPath = Path.Combine(dir, "LOCK");
        FileStream lk;
        try { lk = new FileStream(lockPath, FileMode.CreateNew, FileAccess.Write, FileShare.None); }
        catch (IOException) { throw new ActivationRefused("EXCLUSION_STORE_LOCKED", "the exclusion store is locked by another writer (or a stale LOCK needs recovery)"); }
        lk.Dispose();
        try
        {
            var accPath = Path.Combine(dir, "ACCEPTED.json");
            JsonObject? acc;
            try { acc = File.Exists(accPath) ? CanonicalJson.ParseStrict(File.ReadAllBytes(accPath)).AsObject() : null; }
            catch (Exception e) when (e is not ActivationRefused) { throw new ActivationRefused("EXCLUSIONS_UNAVAILABLE", "ACCEPTED record unreadable: halt and recover"); }
            long current = (long?)acc?["sequence"] ?? 0;
            var digest = CanonicalJson.Sha256Hex(update);
            if (operationId is not null && acc?["history"] is JsonArray h)
                foreach (var e in h)
                    if (e is JsonArray ea && ea.Count > 2 && (string?)ea[2] == operationId && (string?)ea[1] != digest)
                        throw new ActivationRefused("EXCLUSION_OPERATION_REUSED", "operation id already used for a different update");
            if (acc is not null && (string?)acc["digest"] == digest)
            {
                if (operationId is not null && operationId != (string?)acc["operation_id"])
                    throw new ActivationRefused("EXCLUSION_OPERATION_REUSED", "same update already accepted under a different operation id");
                return Ack(acc, true);                                        // lost acknowledgement: idempotent retry
            }
            long seq = Verify(site, update, signature, current, production, today);
            var pairs = Path.Combine(dir, "pairs");
            Directory.CreateDirectory(pairs);
            var jp = Path.Combine(pairs, seq.ToString("D8") + ".json");
            var sp = Path.Combine(pairs, seq.ToString("D8") + ".sig");
            if (File.Exists(jp) && !File.Exists(sp) && File.ReadAllBytes(jp).AsSpan().SequenceEqual(update))
            {
                var q = Directory.CreateDirectory(Path.Combine(dir, "quarantine")).FullName;   // crash between the two moves
                File.Move(jp, Path.Combine(q, $"{seq:D8}-lone-{digest[..12]}.json"));
            }
            if (File.Exists(jp) || File.Exists(sp))
            {
                if (!(File.Exists(jp) && File.Exists(sp) && File.ReadAllBytes(jp).AsSpan().SequenceEqual(update) && File.ReadAllBytes(sp).AsSpan().SequenceEqual(signature)))
                    throw new ActivationRefused("EXCLUSION_PAIR_CONFLICT", "different bytes already stored for this sequence; refuse (investigate)");
                return Accept(site, acc, seq, update, signature, operationId);
            }
            var staging = Path.Combine(dir, "staging", seq.ToString("D8"));
            if (Directory.Exists(staging))
            {
                var q = Directory.CreateDirectory(Path.Combine(dir, "quarantine")).FullName;
                Directory.Move(staging, Path.Combine(q, $"{seq:D8}-{DateTime.UtcNow.Ticks}"));
            }
            Directory.CreateDirectory(staging);
            WriteExclusive(Path.Combine(staging, "u.json"), update);
            WriteExclusive(Path.Combine(staging, "u.sig"), signature);
            File.Move(Path.Combine(staging, "u.json"), jp);
            File.Move(Path.Combine(staging, "u.sig"), sp);
            DurableFile.SyncDirectory(pairs);
            Directory.Delete(staging);
            return Accept(site, acc, seq, update, signature, operationId);
        }
        catch (IOException e) { throw new ActivationRefused("EXCLUSION_STORE_IO", "exclusion store I/O failure: " + e.GetType().Name); }
        finally { try { File.Delete(lockPath); } catch (IOException) { } }
    }

    /// The Python accept_exclusion_update checks, before anything is written. Returns the update's sequence.
    public static long Verify(SiteLayout site, byte[] update, byte[] signature, long current, bool production, DateOnly today)
    {
        TrustList trust;
        try { trust = TrustList.Parse(File.ReadAllBytes(site.TrustListPath)); }
        catch (Exception e) when (e is not ActivationRefused) { throw new ActivationRefused("TRUST_LIST_INVALID", e.GetType().Name); }
        if (trust.VerifyDetached(update, signature, "register", production, today) is null)
            throw new ActivationRefused("EXCLUSION_NOT_SIGNED", "exclusion update not signed by a trusted register key");
        JsonObject d;
        try { d = CanonicalJson.ParseStrict(update).AsObject(); }                       // duplicate keys refused
        catch (Exception) { throw new ActivationRefused("EXCLUSION_INVALID", "exclusion update is not a strict JSON object"); }
        if ((string?)d["record_kind"] != "exclusion_update" || d["contract_version"] is null)
            throw new ActivationRefused("EXCLUSION_INVALID", "record_kind must be exclusion_update with a contract_version");
        if (d["sequence"] is not JsonValue sv || !sv.TryGetValue<long>(out var seq))
            throw new ActivationRefused("EXCLUSION_INVALID", "sequence must be an integer");
        if (seq <= current) throw new ActivationRefused("EXCLUSION_SEQUENCE", "exclusion update sequence must increase (replay/downgrade refused)");
        if (d["withdrawals"] is not JsonArray wd) throw new ActivationRefused("EXCLUSION_INVALID", "withdrawals must be an array");
        var rows = wd.Concat(d["readmissions"] as JsonArray ?? []).ToList();
        foreach (var r in rows)
            if (r is not JsonObject ro || (string.IsNullOrEmpty((string?)ro["doc_id"]) && string.IsNullOrEmpty((string?)ro["source_copy_sha256"])))
                throw new ActivationRefused("EXCLUSION_INVALID", "withdrawal/readmission row names neither a doc_id nor a source copy hash; update rejected");
        if (d["register_json"] is not JsonValue rj || !rj.TryGetValue<string>(out var reg) || (string?)d["register_sha256"] != CanonicalJson.Sha256Hex(Encoding.UTF8.GetBytes(reg)))
            throw new ActivationRefused("EXCLUSION_INVALID", "register_sha256 does not match register_json");
        return seq;
    }

    static ExclusionAck Accept(SiteLayout site, JsonObject? acc, long seq, byte[] update, byte[] signature, string? operationId)
    {
        var dir = site.ExclusionsDir;
        var digest = CanonicalJson.Sha256Hex(update);
        var op = operationId ?? $"seq-{seq}-{digest[..16]}";
        var hist = acc?["history"]?.DeepClone().AsArray() ?? new JsonArray();
        hist.Add(new JsonArray(seq, digest, op));
        var rec = new JsonObject
        {
            ["operation_id"] = op, ["sequence"] = seq, ["digest"] = digest, ["signature_sha256"] = CanonicalJson.Sha256Hex(signature),
            ["epoch"] = ((long?)acc?["epoch"] ?? 0) + 1, ["previous_sequence"] = (long?)acc?["sequence"] ?? 0,
            ["previous_digest"] = (string?)acc?["digest"], ["history"] = hist,
        };
        var tmp = Path.Combine(dir, "ACCEPTED.json.tmp");
        WriteFsync(tmp, CanonicalJson.Bytes(rec));
        var accPath = Path.Combine(dir, "ACCEPTED.json");
        long now = File.Exists(accPath) ? (long?)CanonicalJson.ParseStrict(File.ReadAllBytes(accPath))["sequence"] ?? 0 : 0;
        if (now != ((long?)acc?["sequence"] ?? 0)) throw new ActivationRefused("EXCLUSION_CAS_FAILED", "compare-and-set failed at acceptance");
        var latch = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(dir))!, "EXCLUSION_LATCH");
        if (!File.Exists(latch))
        {
            WriteFsync(latch, CanonicalJson.Bytes(new JsonObject { ["latched"] = true, ["first_sequence"] = seq }));
            DurableFile.SyncDirectory(Path.GetDirectoryName(latch)!);
        }
        DurableFile.Replace(tmp, accPath);
        return Ack(rec, false);
    }

    static ExclusionAck Ack(JsonObject r, bool retried) =>
        new((string)r["operation_id"]!, (long)r["sequence"]!, (string)r["digest"]!, (long)r["epoch"]!, retried);

    static void WriteExclusive(string path, byte[] data)
    {
        using var fs = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None);
        fs.Write(data); fs.Flush(flushToDisk: true);
    }
    static void WriteFsync(string path, byte[] data)
    {
        using var fs = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None);
        fs.Write(data); fs.Flush(flushToDisk: true);
    }
}
