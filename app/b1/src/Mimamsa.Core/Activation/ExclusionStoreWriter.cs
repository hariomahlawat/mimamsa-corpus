// R1 operator exclusion acceptance (runbook §4), r2 after the Fable review of c6180f0c. A .NET port of the canonical
// Python writer ExclusionStore.append (app/contract/mimamsa_contract/exclusions.py): same file layout, order of
// operations, CAS, quarantine, latch and idempotency rules; JSON is written canonically (compact), not with Python's
// spaced separators, so the files are protocol- (not byte-) compatible; both readers accept either.
//
// Before ANY write to the live store:
//   1. the inputs are size-bounded and the candidate is validated against a hand port of exclusion_update.schema.json
//      v1 (additionalProperties, required fields, doc_id/sha256/contract_version/authority_ref/restriction_id patterns,
//      reason length/shape, issued_at date-time) and against the restricted-register parse of restricted.py;
//   2. the signature is verified (purpose 'register'; development keys only with --development on a development
//      site, see DevelopmentAllowed);
//   3. a DRY RUN: the store (and its latch and high-water mark) is copied to a private temporary shadow, the candidate
//      is appended there with the same code, and a fresh ExclusionReader must read the shadow HEALTHY before (the live
//      state) and HEALTHY at the candidate's sequence after (its monotone, floor and history checks included). So the
//      writer cannot accept anything the reader would refuse, and cannot append onto an unhealthy store.
using System.Globalization;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace Mimamsa.Core.Activation;

public sealed record ExclusionAck(string OperationId, long Sequence, string Digest, long Epoch, bool Retried);

public static partial class ExclusionStoreWriter
{
    public const int MaxUpdateBytes = 2 * 1024 * 1024, MaxSignatureBytes = 1024;   // r3 (review M3): no sequence-step bound (not in the schema or the Python writer)

    [GeneratedRegex(@"^[a-z0-9][a-z0-9._-]{0,159}(#[a-z0-9._()-]{1,64})?$")] private static partial Regex DocIdRx();
    [GeneratedRegex(@"^[0-9a-f]{64}$")] private static partial Regex ShaRx();
    [GeneratedRegex(@"^1\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")] private static partial Regex VersionRx();
    [GeneratedRegex(@"\S.*\S")] private static partial Regex ReasonRx();   // r3 N4: as Python re.search without DOTALL
    [GeneratedRegex(@"^[A-Z][A-Z0-9]*(-[A-Za-z0-9._]+)+$")] private static partial Regex AuthorityRx();
    [GeneratedRegex(@"^RM-[0-9]{3}$")] private static partial Regex RestrictionRx();
    [GeneratedRegex(@"^[A-Za-z0-9._:-]{1,120}$")] private static partial Regex OperationRx();
    [GeneratedRegex(@"^[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?([Zz]|[+-][0-9]{2}:[0-9]{2})$")] private static partial Regex Rfc3339Rx();

    /// Development-signed updates are accepted only on a site whose trust list holds development keys alone. Null when
    /// the trust list is unreadable (Verify then refuses with TRUST_LIST_INVALID).
    public static bool? DevelopmentAllowed(SiteLayout site)
    {
        try { return TrustList.Parse(File.ReadAllBytes(site.TrustListPath)).Keys.All(k => k.IsDev); }
        catch (Exception) { return null; }
    }

    public static ExclusionAck Append(SiteLayout site, byte[] update, byte[] signature, bool production, DateOnly today, string? operationId = null)
    {
        try { return AppendCore(site, update, signature, production, today, operationId); }
        catch (ActivationRefused) { throw; }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        { throw new ActivationRefused("EXCLUSION_STORE_IO", "exclusion store I/O failure: " + e.GetType().Name); }
        catch (Exception e) when (e is InvalidOperationException or FormatException or System.Text.Json.JsonException or NullReferenceException or ArgumentException)
        { throw new ActivationRefused("EXCLUSION_INTERNAL", "unexpected " + e.GetType().Name + "; the store may have changed: investigate"); }
    }

    static ExclusionAck AppendCore(SiteLayout site, byte[] update, byte[] signature, bool production, DateOnly today, string? operationId)
    {
        if (update.Length > MaxUpdateBytes || signature.Length > MaxSignatureBytes) throw new ActivationRefused("EXCLUSION_INVALID", "update or signature exceeds the size bound");
        if (operationId is not null && (operationId == "true" || !OperationRx().IsMatch(operationId)))
            throw new ActivationRefused("USAGE", "--operation-id must match [A-Za-z0-9._:-]{1,120}");
        var dir = site.ExclusionsDir;
        Directory.CreateDirectory(dir);
        var lockPath = Path.Combine(dir, "LOCK");
        FileStream lk;
        try { lk = new FileStream(lockPath, FileMode.CreateNew, FileAccess.Write, FileShare.None); }
        catch (IOException) when (File.Exists(lockPath))
        { throw new ActivationRefused("EXCLUSION_STORE_LOCKED", "the exclusion store is locked by another writer, or a stale LOCK needs recovery (runbook §4)"); }
        try
        {
            using (lk) lk.Write(Encoding.UTF8.GetBytes($"pid={Environment.ProcessId} host={Environment.MachineName} at={DateTime.UtcNow:O} writer=accept-exclusion\n"));   // r3 N1: inside the finally
            var acc = ReadAccepted(dir);
            long current = acc is null ? 0 : (long?)acc["sequence"] ?? throw new ActivationRefused("EXCLUSION_STORE_UNHEALTHY", "ACCEPTED record has no sequence: halt and recover; nothing written");
            var digest = CanonicalJson.Sha256Hex(update);
            if (operationId is not null && acc?["history"] is JsonArray h)
                foreach (var e in h)
                    if (e is JsonArray ea && ea.Count > 2 && (string?)ea[2] == operationId && (string?)ea[1] != digest)
                        throw new ActivationRefused("EXCLUSION_OPERATION_REUSED", "operation id already used for a different update");
            if (acc is not null && (string?)acc["digest"] == digest)
            {
                if (operationId is not null && operationId != (string?)acc["operation_id"])
                    throw new ActivationRefused("EXCLUSION_OPERATION_REUSED", "same update already accepted under a different operation id");
                return Ack(acc, true);                                          // lost acknowledgement: idempotent retry
            }
            long seq = Verify(site, update, signature, current, production, today);
            // pending pairs strictly between the accepted head and the candidate would fall inside the accepted range
            // without being in the history (the reader would report UNREADABLE): refuse (review M3)
            var pairs = Path.Combine(dir, "pairs");
            if (Directory.Exists(pairs))
                foreach (var f in Directory.EnumerateFiles(pairs))
                    if (long.TryParse(Path.GetFileNameWithoutExtension(f), NumberStyles.None, CultureInfo.InvariantCulture, out var n) && n > current && n < seq)
                        throw new ActivationRefused("EXCLUSION_PENDING_LOWER_PAIR", $"a pending pair {n:D8} lies between the accepted sequence {current} and {seq}; investigate");
            try { DryRun(site, update, signature, operationId, seq, production, today); }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException)          // r3 N3: the live store is untouched
            { throw new ActivationRefused("EXCLUSION_DRYRUN_IO", "dry run failed (" + e.GetType().Name + "); nothing written"); }
            return WriteAndAccept(dir, acc, seq, update, signature, operationId);
        }
        finally { try { File.Delete(lockPath); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { } }
    }

    static JsonObject? ReadAccepted(string dir)
    {
        var p = Path.Combine(dir, "ACCEPTED.json");
        if (!File.Exists(p)) return null;
        try { return CanonicalJson.ParseStrict(File.ReadAllBytes(p)).AsObject(); }
        catch (Exception e) when (e is not ActivationRefused) { throw new ActivationRefused("EXCLUSION_STORE_UNHEALTHY", "ACCEPTED record unreadable: halt and recover; nothing written"); }
    }

    /// The live store is copied to a private shadow, the candidate appended there, and a fresh reader must read the
    /// shadow HEALTHY before and HEALTHY at `seq` after. Nothing in the live store is touched.
    static void DryRun(SiteLayout site, byte[] update, byte[] signature, string? operationId, long seq, bool production, DateOnly today)
    {
        // r3 M4: the shadow lives under the site state directory (same custody as the store, never %TEMP%); stale
        // shadows from killed runs are swept first; only ACCEPTED.json and pairs\ are copied.
        var root = Directory.CreateDirectory(Path.Combine(site.StateDir, "exclusion-dryrun")).FullName;
        foreach (var stale in Directory.EnumerateDirectories(root)) TryDelete(stale);
        var shadow = Path.Combine(root, Guid.NewGuid().ToString("N"));
        try
        {
            var sStore = Path.Combine(shadow, "exclusions");
            Directory.CreateDirectory(Path.Combine(sStore, "pairs"));
            var acc = Path.Combine(site.ExclusionsDir, "ACCEPTED.json");
            if (File.Exists(acc)) File.Copy(acc, Path.Combine(sStore, "ACCEPTED.json"));
            var livePairs = Path.Combine(site.ExclusionsDir, "pairs");
            if (Directory.Exists(livePairs))
                foreach (var f in Directory.EnumerateFiles(livePairs)) File.Copy(f, Path.Combine(sStore, "pairs", Path.GetFileName(f)));
            var latch = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(site.ExclusionsDir))!, "EXCLUSION_LATCH");
            if (File.Exists(latch)) File.Copy(latch, Path.Combine(shadow, "EXCLUSION_LATCH"));
            var hw = Path.Combine(shadow, "HIGHWATER.json");
            if (File.Exists(site.HighWaterPath)) File.Copy(site.HighWaterPath, hw);
            var reader = new ExclusionReader(new ExclusionReaderOptions
            {
                StoreDir = sStore, TrustListPath = site.TrustListPath, HighWaterPath = hw, Production = production, Today = () => today,
            });
            var before = reader.Read();
            // Allowed starting points (r3 B1, M1):
            //  HEALTHY;
            //  BAD_SIGNATURE: the head was signed by a key since expired or revoked; appending a newly signed update is
            //    the only repair, and `after` must still read HEALTHY;
            //  a pristine store (MISSING, no latch, no high-water mark), or an interrupted first acceptance (MISSING,
            //    latch first_sequence == seq, high-water mark absent or not above seq).
            // r4 (F2): a resumed first acceptance needs NO high-water mark and no pair other than this sequence's, so a
            // populated store whose ACCEPTED/high-water files were deleted cannot be re-seeded by replaying update 1.
            bool firstAcceptResume = before.Health == ExclusionHealth.MISSING && LatchFirst(latch) == seq && !File.Exists(site.HighWaterPath)
                && OnlyPairsOf(Path.Combine(site.ExclusionsDir, "pairs"), seq);
            // r4 (F1): BAD_SIGNATURE is repairable only when the old head is a GENUINE register signature whose key has
            // since expired or been revoked (validity ignored, purpose and production rules kept) and its signature
            // matches the accepted record. A tampered head stays fail-closed.
            if (before.Health == ExclusionHealth.BAD_SIGNATURE && !GenuineExpiredHead(site, production))
                throw new ActivationRefused("EXCLUSION_STORE_UNHEALTHY", "the accepted head signature is not a genuine register signature (tampered or unknown key); nothing written");
            bool pristine = before.Health == ExclusionHealth.MISSING && !File.Exists(latch) && !File.Exists(site.HighWaterPath);
            if (!(before.Healthy || before.Health == ExclusionHealth.BAD_SIGNATURE || pristine || firstAcceptResume))
                throw new ActivationRefused("EXCLUSION_STORE_UNHEALTHY", "the live exclusion store is " + before.Health + " (" + before.Detail + "); nothing written");
            WriteAndAccept(sStore, ReadAccepted(sStore), seq, update, signature, operationId);
            var after = reader.Read();
            if (!after.Healthy || after.Sequence != seq)
                throw new ActivationRefused("EXCLUSION_INVALID", "dry run: the reader would read the store as " + after.Health + " (" + after.Detail + "); nothing written");
        }
        finally { TryDelete(shadow); }
    }

    static bool OnlyPairsOf(string pairs, long seq)
    {
        if (!Directory.Exists(pairs)) return true;
        var mine = new[] { seq.ToString("D8") + ".json", seq.ToString("D8") + ".sig" };
        return Directory.EnumerateFiles(pairs).All(f => mine.Contains(Path.GetFileName(f), StringComparer.OrdinalIgnoreCase));
    }

    static bool GenuineExpiredHead(SiteLayout site, bool production)
    {
        try
        {
            var acc = CanonicalJson.ParseStrict(File.ReadAllBytes(Path.Combine(site.ExclusionsDir, "ACCEPTED.json"))).AsObject();
            long seq = (long)acc["sequence"]!; var digest = (string)acc["digest"]!;
            var dir = Path.Combine(site.ExclusionsDir, "pairs");
            var data = File.ReadAllBytes(Path.Combine(dir, seq.ToString("D8") + ".json"));
            var sig = File.ReadAllBytes(Path.Combine(dir, seq.ToString("D8") + ".sig"));
            if (CanonicalJson.Sha256Hex(data) != digest) return false;
            if (acc["signature_sha256"] is JsonValue sv && sv.TryGetValue<string>(out var ss) && ss != CanonicalJson.Sha256Hex(sig)) return false;
            var trust = TrustList.Parse(File.ReadAllBytes(site.TrustListPath));
            return trust.Keys.Any(k => k.Purposes.Contains("register") && !(production && k.IsDev) && Ed25519.Verify(k.Raw, data, sig));
        }
        catch (Exception) { return false; }
    }

    static long? LatchFirst(string latch)
    {
        try { return File.Exists(latch) ? (long?)CanonicalJson.ParseStrict(File.ReadAllBytes(latch))["first_sequence"] : null; } catch (Exception) { return null; }
    }
    static long HighWater(string p)
    {
        try { return File.Exists(p) ? (long?)CanonicalJson.ParseStrict(File.ReadAllBytes(p))["sequence"] ?? long.MaxValue : 0; } catch (Exception) { return long.MaxValue; }
    }
    static void TryDelete(string dir)
    {
        try { if (Directory.Exists(dir)) Directory.Delete(dir, recursive: true); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        { Console.Error.WriteLine("warning: exclusion dry-run copy not removed (" + e.GetType().Name + "): " + dir); }
    }

    /// Python accept_exclusion_update plus a hand port of the v1 schema. Returns the update's sequence.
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
        string[] top = ["contract_version", "record_kind", "sequence", "issued_at", "register_sha256", "register_json", "withdrawals", "readmissions"];
        Need(d.Select(kv => kv.Key).All(top.Contains), "unknown top-level property");
        Need(Str(d, "contract_version") is { } cv && VersionRx().IsMatch(cv), "contract_version must be 1.x.y");
        Need(Str(d, "record_kind") == "exclusion_update", "record_kind must be exclusion_update");
        Need(d["sequence"] is JsonValue sv && sv.TryGetValue<long>(out _) && (long)sv >= 1, "sequence must be an integer >= 1");
        long seq = (long)d["sequence"]!;
        if (seq <= current) throw new ActivationRefused("EXCLUSION_SEQUENCE", "exclusion update sequence must increase (replay/downgrade refused)");
        Need(Str(d, "issued_at") is { } ia && Rfc3339Rx().IsMatch(ia) && DateTimeOffset.TryParse(ia, CultureInfo.InvariantCulture, DateTimeStyles.None, out _), "issued_at must be an RFC 3339 date-time with offset");
        Need(Str(d, "register_sha256") is { } rs && ShaRx().IsMatch(rs), "register_sha256 must be lower-case hex sha256");
        Need(Str(d, "register_json") is { Length: >= 10 and <= 1_000_000 }, "register_json must be a string of 10..1000000 characters");
        var reg = Str(d, "register_json")!;
        Need((string)d["register_sha256"]! == CanonicalJson.Sha256Hex(Encoding.UTF8.GetBytes(reg)), "register_sha256 does not match register_json");
        CheckRegister(reg);
        Need(d["withdrawals"] is JsonArray, "withdrawals must be an array");
        foreach (var r in (JsonArray)d["withdrawals"]!) Row(r, readmission: false);
        if (d.ContainsKey("readmissions"))
        {
            Need(d["readmissions"] is JsonArray, "readmissions must be an array");
            foreach (var r in (JsonArray)d["readmissions"]!) Row(r, readmission: true);
        }
        return seq;
    }

    static void Row(JsonNode? r, bool readmission)
    {
        Need(r is JsonObject, "row must be an object");
        var o = (JsonObject)r!;
        string[] allowed = readmission ? ["doc_id", "source_copy_sha256", "reason", "authority_ref", "restriction_id"] : ["doc_id", "source_copy_sha256", "reason"];
        Need(o.Select(kv => kv.Key).All(allowed.Contains), "unknown row property");
        Need(o["doc_id"] is null || (o["doc_id"] is JsonValue dv && dv.TryGetValue<string>(out var di) && DocIdRx().IsMatch(di)), "doc_id must match the corpus doc_id pattern (lower case)");
        Need(o["source_copy_sha256"] is null || (o["source_copy_sha256"] is JsonValue sv && sv.TryGetValue<string>(out var sh) && ShaRx().IsMatch(sh)), "source_copy_sha256 must be lower-case hex sha256");
        Need(Str(o, "doc_id") is not null || Str(o, "source_copy_sha256") is not null, "withdrawal/readmission row names neither a doc_id nor a source copy hash");
        Need(Str(o, "reason") is { Length: >= 3 and <= 1000 } rr && ReasonRx().IsMatch(rr), "reason must be 3..1000 characters containing two non-space characters on one line");
        if (readmission)
        {
            Need(Str(o, "authority_ref") is { Length: <= 120 } ar && AuthorityRx().IsMatch(ar), "readmission authority_ref missing or malformed");
            Need(o["restriction_id"] is null || (Str(o, "restriction_id") is { } ri && RestrictionRx().IsMatch(ri)), "restriction_id must match RM-NNN");
        }
    }

    /// restricted.py register_from_bytes.
    static void CheckRegister(string json)
    {
        JsonArray items;
        try { items = CanonicalJson.ParseStrict(Encoding.UTF8.GetBytes(json))["items"] as JsonArray ?? throw new FormatException(); }
        catch (Exception) { throw new ActivationRefused("EXCLUSION_INVALID", "register_json is not a register with an items array"); }
        Need(items.Count > 0, "register has no items");
        foreach (var it in items)
        {
            Need(it is JsonObject, "register item must be an object");
            var o = (JsonObject)it!;
            Need(Str(o, "restriction_id") is { Length: > 0 }, "register item restriction_id must be a non-empty string");
            Need(Str(o, "source_sha256") is { } s && ShaRx().IsMatch(s.ToLowerInvariant()), "register item source_sha256 malformed");
            if (o["derived_sha256"] is not null)
            {
                Need(o["derived_sha256"] is JsonArray, "derived_sha256 must be an array");
                foreach (var x in (JsonArray)o["derived_sha256"]!) Need(x is JsonValue xv && xv.TryGetValue<string>(out _), "derived_sha256 entries must be strings");
            }
            Need(o["doc_id"] is null || (o["doc_id"] is JsonValue dv && dv.TryGetValue<string>(out _)), "register item doc_id must be a string");
        }
    }

    static string? Str(JsonObject o, string k) => o[k] is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;
    static void Need(bool ok, string why) { if (!ok) throw new ActivationRefused("EXCLUSION_INVALID", why); }

    /// Staging -> pair -> ACCEPTED (CAS, latch first). Used for the live store and for the dry-run shadow.
    static ExclusionAck WriteAndAccept(string dir, JsonObject? acc, long seq, byte[] update, byte[] signature, string? operationId)
    {
        var digest = CanonicalJson.Sha256Hex(update);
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
            return Accept(dir, acc, seq, update, signature, operationId);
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
        return Accept(dir, acc, seq, update, signature, operationId);
    }

    static ExclusionAck Accept(string dir, JsonObject? acc, long seq, byte[] update, byte[] signature, string? operationId)
    {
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
        long now = (long?)ReadAccepted(dir)?["sequence"] ?? 0;
        if (now != ((long?)acc?["sequence"] ?? 0)) throw new ActivationRefused("EXCLUSION_CAS_FAILED", "compare-and-set failed at acceptance");
        var latch = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(dir))!, "EXCLUSION_LATCH");
        if (!File.Exists(latch))
        {
            WriteFsync(latch, CanonicalJson.Bytes(new JsonObject { ["latched"] = true, ["first_sequence"] = seq }));
            DurableFile.SyncDirectory(Path.GetDirectoryName(latch)!);
        }
        DurableFile.Replace(tmp, Path.Combine(dir, "ACCEPTED.json"));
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
