// Fable review of c6180f0c (B1, M1-M3, M5, M6): every input the reader could not fold, or that the v1 schema refuses,
// and every unhealthy or inconsistent store, is refused BEFORE any write; the live store stays byte-identical.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Xunit;

namespace Mimamsa.Tests.Activation;

public class ExclusionAcceptHardeningTests
{
    static (string u, string s) Make(FixtureSite site, long seq, Action<JsonObject> tamper, bool recomputeRegister = false)
    {
        var reg = DevExclusionStore.RegisterJson();
        var o = new JsonObject
        {
            ["contract_version"] = "1.0.0", ["record_kind"] = "exclusion_update", ["sequence"] = seq, ["issued_at"] = "2026-12-15T00:00:00Z",
            ["register_sha256"] = CanonicalJson.Sha256Hex(Encoding.UTF8.GetBytes(reg)), ["register_json"] = reg,
            ["withdrawals"] = new JsonArray { new JsonObject { ["doc_id"] = "doc-x", ["reason"] = "hardening test" } },
        };
        tamper(o);
        if (recomputeRegister) o["register_sha256"] = CanonicalJson.Sha256Hex(Encoding.UTF8.GetBytes((string)o["register_json"]!));
        var data = CanonicalJson.Bytes(o);
        var dir = Directory.CreateDirectory(Path.Combine(site.Root, "media")).FullName;
        var u = Path.Combine(dir, $"h{seq}-{Guid.NewGuid():N}.json"); var s = Path.ChangeExtension(u, ".sig");
        File.WriteAllBytes(u, data); File.WriteAllBytes(s, site.Key.Sign(data));
        return (u, s);
    }

    static (int code, JsonObject o) Run(FixtureSite site, string u, string s)
    {
        var sw = new StringWriter();
        int code = ActivationCli.Run(["accept-exclusion", "--site", site.Root, "--update", u, "--signature", s, "--development"], sw);
        return (code, JsonNode.Parse(sw.ToString().Trim().Split('\n')[^1])!.AsObject());
    }

    // The exclusion store, its latch and high-water mark, and the trust list: everything the command may write or relies on.
    static string Fingerprint(FixtureSite site) => string.Join("|", Directory.EnumerateFiles(site.Layout.ExclusionsDir, "*", SearchOption.AllDirectories)
        .Concat(new[] { Path.Combine(site.Root, "EXCLUSION_LATCH"), site.Layout.HighWaterPath, site.Layout.TrustListPath }.Where(File.Exists))
        .Order(StringComparer.Ordinal).Select(f => Path.GetRelativePath(site.Root, f) + ":" + CanonicalJson.Sha256Hex(File.ReadAllBytes(f))));

    static JsonObject Readm(JsonObject extra) { var r = new JsonObject { ["doc_id"] = "doc-x", ["reason"] = "readmit test", ["authority_ref"] = "OWNER-DECISION-0001" }; foreach (var kv in extra) r[kv.Key] = kv.Value?.DeepClone(); return r; }

    public static TheoryData<string> Invalid => new()
    {
        "register-empty-object", "register-no-items", "register-bad-sha", "readmissions-not-array", "row-sha-not-string",
        "doc-id-upper", "sha-upper", "readmission-no-authority", "restriction-id-empty", "extra-top-level", "extra-row-field",
        "contract-v2", "reason-short", "issued-at-date-only", "issued-at-no-offset", "reason-newline",
    };

    [Theory]
    [MemberData(nameof(Invalid))]
    public void Inputs_the_reader_or_the_schema_would_refuse_are_refused_before_any_write(string kind)
    {
        using var site = FixtureSite.Simple("xh-" + kind, "R1");
        long next = site.Store.Sequence + 1;
        var fp = Fingerprint(site);
        var (u, s) = kind switch
        {
            "register-empty-object" => Make(site, next, o => o["register_json"] = "{        }", true),
            "register-no-items" => Make(site, next, o => o["register_json"] = "{\"items\":[]}", true),
            "register-bad-sha" => Make(site, next, o => o["register_json"] = "{\"items\":[{\"restriction_id\":\"RM-001\",\"source_sha256\":\"zz\"}]}", true),
            "readmissions-not-array" => Make(site, next, o => o["readmissions"] = new JsonObject()),
            "row-sha-not-string" => Make(site, next, o => o["withdrawals"] = new JsonArray { new JsonObject { ["doc_id"] = "doc-x", ["source_copy_sha256"] = 5, ["reason"] = "bad hash type" } }),
            "doc-id-upper" => Make(site, next, o => o["withdrawals"] = new JsonArray { new JsonObject { ["doc_id"] = "DOC-X", ["reason"] = "upper case id" } }),
            "sha-upper" => Make(site, next, o => o["withdrawals"] = new JsonArray { new JsonObject { ["source_copy_sha256"] = new string('A', 64), ["reason"] = "upper case hash" } }),
            "readmission-no-authority" => Make(site, next, o => o["readmissions"] = new JsonArray { new JsonObject { ["doc_id"] = "doc-x", ["reason"] = "no authority" } }),
            "restriction-id-empty" => Make(site, next, o => o["readmissions"] = new JsonArray { Readm(new JsonObject { ["restriction_id"] = "" }) }),
            "extra-top-level" => Make(site, next, o => o["note"] = "x"),
            "extra-row-field" => Make(site, next, o => o["withdrawals"] = new JsonArray { new JsonObject { ["doc_id"] = "doc-x", ["reason"] = "extra field", ["by"] = "op" } }),
            "contract-v2" => Make(site, next, o => o["contract_version"] = "2.0.0"),
            "reason-short" => Make(site, next, o => o["withdrawals"] = new JsonArray { new JsonObject { ["doc_id"] = "doc-x", ["reason"] = "x" } }),
            "issued-at-date-only" => Make(site, next, o => o["issued_at"] = "2026-12-15"),
            "issued-at-no-offset" => Make(site, next, o => o["issued_at"] = "2026-12-15T00:00:00"),
            _ => Make(site, next, o => o["withdrawals"] = new JsonArray { new JsonObject { ["doc_id"] = "doc-x", ["reason"] = "a\nb" } }),
        };
        var (code, o) = Run(site, u, s);
        Assert.NotEqual(0, code);
        Assert.Equal("EXCLUSION_INVALID", (string?)o["code"]);
        Assert.Equal(fp, Fingerprint(site));
        Assert.True(site.NewReader().Read().Healthy);
    }

    [Fact]
    public void A_valid_readmission_with_authority_is_accepted_and_lifts_the_withdrawal()
    {
        using var site = FixtureSite.Simple("xh-readmit", "R1");
        long seq = site.Store.Sequence + 1;
        var (u1, s1) = Make(site, seq, o => { });
        Assert.Equal(0, Run(site, u1, s1).code);
        Assert.True(site.NewReader().Read().State!.IsExcluded("doc-x"));
        var (u2, s2) = Make(site, seq + 1, o => { o["withdrawals"] = new JsonArray(); o["readmissions"] = new JsonArray { Readm(new JsonObject()) }; });
        Assert.Equal(0, Run(site, u2, s2).code);
        var snap = site.NewReader().Read();
        Assert.True(snap.Healthy);
        Assert.False(snap.State!.IsExcluded("doc-x"));
    }

    [Theory]
    [InlineData("accepted-garbage")]
    [InlineData("accepted-no-sequence")]
    [InlineData("pair-missing")]
    public void An_unhealthy_store_is_never_appended_to(string kind)
    {
        using var site = FixtureSite.Simple("xh-" + kind, "R1");
        long next = site.Store.Sequence + 1;
        var acc = Path.Combine(site.Layout.ExclusionsDir, "ACCEPTED.json");
        switch (kind)
        {
            case "accepted-garbage": File.WriteAllText(acc, "{not json"); break;
            case "accepted-no-sequence": { var j = JsonNode.Parse(File.ReadAllText(acc))!.AsObject(); j.Remove("sequence"); File.WriteAllBytes(acc, CanonicalJson.Bytes(j)); break; }
            default: foreach (var f in Directory.GetFiles(Path.Combine(site.Layout.ExclusionsDir, "pairs"))) File.Delete(f); break;
        }
        var fp = Fingerprint(site);
        var (u, s) = Make(site, next, o => { });
        var (code, o) = Run(site, u, s);
        Assert.NotEqual(0, code);
        Assert.Equal("EXCLUSION_STORE_UNHEALTHY", (string?)o["code"]);
        Assert.Equal(fp, Fingerprint(site));
    }

    [Fact]
    public void A_pending_lower_pair_is_refused_instead_of_bricking_the_store()
    {
        using var site = FixtureSite.Simple("xh-lowpair", "R1");
        long cur = site.Store.Sequence;
        var pairs = Path.Combine(site.Layout.ExclusionsDir, "pairs");
        var (ul, sl) = Make(site, cur + 1, o => { });
        File.Copy(ul, Path.Combine(pairs, (cur + 1).ToString("D8") + ".json"));          // crash left an unaccepted pair
        File.Copy(sl, Path.Combine(pairs, (cur + 1).ToString("D8") + ".sig"));
        var fp = Fingerprint(site);
        var (u, s) = Make(site, cur + 2, o => { });
        Assert.Equal("EXCLUSION_PENDING_LOWER_PAIR", (string?)Run(site, u, s).o["code"]);
        Assert.Equal(fp, Fingerprint(site));
        Assert.Equal(0, Run(site, ul, sl).code);                                          // resuming the pending one works
        Assert.Equal(0, Run(site, u, s).code);
    }

    [Fact]
    public void The_lock_names_its_holder_and_io_failures_are_refusals_not_crashes()
    {
        using var site = FixtureSite.Simple("xh-io", "R1");
        var (u, s) = Make(site, site.Store.Sequence + 1, o => { });
        var sw = new StringWriter();
        int code = ActivationCli.Run(["accept-exclusion", "--site", site.Root, "--update", u + ".missing", "--signature", s, "--development"], sw);
        Assert.NotEqual(0, code);
        Assert.Equal("EXCLUSION_INPUT_UNREADABLE", (string?)JsonNode.Parse(sw.ToString().Trim().Split('\n')[^1])!["code"]);
        Assert.Equal(0, Run(site, u, s).code);
        Assert.False(File.Exists(Path.Combine(site.Layout.ExclusionsDir, "LOCK")));
    }

    [Fact]
    public void Development_signing_is_refused_on_a_site_that_trusts_production_keys()
    {
        using var site = FixtureSite.Simple("xh-prod", "R1");
        var (pub, _) = DevEd25519.FromSeed(RandomNumberGenerator.GetBytes(32));
        var fp = Convert.ToHexString(SHA256.HashData(pub)).ToLowerInvariant();
        var trust = JsonNode.Parse(File.ReadAllText(site.Layout.TrustListPath))!.AsObject();
        trust["keys"]!.AsArray().Add(new JsonObject { ["key_id"] = fp, ["public_key_hex"] = Convert.ToHexString(pub).ToLowerInvariant(), ["holder"] = "REGISTER-AUTHORITY", ["purposes"] = new JsonArray("register"), ["revoked"] = false });
        File.WriteAllBytes(site.Layout.TrustListPath, CanonicalJson.Bytes(trust));
        TrustList.Parse(File.ReadAllBytes(site.Layout.TrustListPath));                      // the trust list itself is valid
        Assert.False(ExclusionStoreWriter.DevelopmentAllowed(site.Layout));
        var (u, s) = Make(site, site.Store.Sequence + 1, o => { });
        var before = Fingerprint(site);
        Assert.Equal("EXCLUSION_DEV_ON_PRODUCTION_SITE", (string?)Run(site, u, s).o["code"]);
        Assert.Equal(before, Fingerprint(site));
    }

    [Fact]
    public void A_large_sequence_step_is_accepted_as_in_the_python_writer()
    {
        using var site = FixtureSite.Simple("xh-step", "R1");
        var (u, s) = Make(site, site.Store.Sequence + 5000, o => { });
        Assert.Equal(0, Run(site, u, s).code);
    }

    [Fact]
    public void After_the_head_key_expires_a_newly_signed_update_repairs_the_store()
    {
        using var site = FixtureSite.Simple("xh-expired", "R1");
        var k2 = new DevRegisterKey();
        var trust = JsonNode.Parse(File.ReadAllText(site.Layout.TrustListPath))!.AsObject();
        trust["keys"]![0]!["valid_until"] = "2020-01-01";
        trust["keys"]!.AsArray().Add(new JsonObject { ["key_id"] = k2.KeyId, ["public_key_hex"] = Convert.ToHexString(k2.Public).ToLowerInvariant(), ["holder"] = "DEVELOPMENT", ["purposes"] = new JsonArray("register"), ["revoked"] = false });
        trust["sequence"] = 2;
        File.WriteAllBytes(site.Layout.TrustListPath, CanonicalJson.Bytes(trust));
        Assert.Equal(ExclusionHealth.BAD_SIGNATURE, site.NewReader().Read().Health);
        var (u, _) = Make(site, site.Store.Sequence + 1, o => { });
        var s = Path.ChangeExtension(u, ".k2.sig");
        File.WriteAllBytes(s, k2.Sign(File.ReadAllBytes(u)));
        var (code, o) = Run(site, u, s);
        Assert.Equal(0, code);
        Assert.True(site.NewReader().Read().Healthy);
    }

    [Fact]
    public void An_interrupted_first_acceptance_completes_when_re_run()
    {
        using var site = FixtureSite.Simple("xh-first", "R1");
        foreach (var f in Directory.GetFiles(site.Layout.ExclusionsDir, "*", SearchOption.AllDirectories)) File.Delete(f);
        foreach (var f in new[] { Path.Combine(site.Root, "EXCLUSION_LATCH"), site.Layout.HighWaterPath }) if (File.Exists(f)) File.Delete(f);
        var (u, s) = Make(site, 1, o => { });
        var pairs = Directory.CreateDirectory(Path.Combine(site.Layout.ExclusionsDir, "pairs")).FullName;
        File.Copy(u, Path.Combine(pairs, "00000001.json")); File.Copy(s, Path.Combine(pairs, "00000001.sig"));
        File.WriteAllBytes(Path.Combine(site.Root, "EXCLUSION_LATCH"), CanonicalJson.Bytes(new JsonObject { ["latched"] = true, ["first_sequence"] = 1 }));
        Assert.Equal(ExclusionHealth.MISSING, site.NewReader().Read().Health);
        Assert.Equal(0, Run(site, u, s).code);
        var snap = site.NewReader().Read();
        Assert.True(snap.Healthy);
        Assert.Equal(1, snap.Sequence);
    }

    [Fact]
    public void Stale_dry_run_copies_are_swept_and_none_is_left_behind()
    {
        using var site = FixtureSite.Simple("xh-sweep", "R1");
        var root = Directory.CreateDirectory(Path.Combine(site.Layout.StateDir, "exclusion-dryrun")).FullName;
        Directory.CreateDirectory(Path.Combine(root, "stale-from-a-killed-run"));
        var (u, s) = Make(site, site.Store.Sequence + 1, o => { });
        Assert.Equal(0, Run(site, u, s).code);
        Assert.Empty(Directory.EnumerateFileSystemEntries(root));
    }

    [Fact]
    public void A_tampered_head_signature_is_not_repairable()
    {
        using var site = FixtureSite.Simple("xh-tamper", "R1");
        long cur = site.Store.Sequence;
        var sig = Path.Combine(site.Layout.ExclusionsDir, "pairs", cur.ToString("D8") + ".sig");
        var b = File.ReadAllBytes(sig); b[0] ^= 1; File.WriteAllBytes(sig, b);
        var acc = Path.Combine(site.Layout.ExclusionsDir, "ACCEPTED.json");       // keep the ACCEPTED record consistent with the swap
        var j = JsonNode.Parse(File.ReadAllText(acc))!.AsObject();
        if (j.ContainsKey("signature_sha256")) { j["signature_sha256"] = CanonicalJson.Sha256Hex(b); File.WriteAllBytes(acc, CanonicalJson.Bytes(j)); }
        Assert.Equal(ExclusionHealth.BAD_SIGNATURE, site.NewReader().Read().Health);
        var fp = Fingerprint(site);
        var (u, s) = Make(site, cur + 1, o => { });
        Assert.Equal("EXCLUSION_STORE_UNHEALTHY", (string?)Run(site, u, s).o["code"]);
        Assert.Equal(fp, Fingerprint(site));
    }

    [Theory]
    [InlineData("higher-pair")]
    [InlineData("high-water")]
    public void A_populated_store_cannot_be_re_seeded_by_replaying_its_first_update(string kind)
    {
        using var site = FixtureSite.Simple("xh-reseed-" + kind, "R1");
        foreach (var f in Directory.GetFiles(site.Layout.ExclusionsDir, "*", SearchOption.AllDirectories)) File.Delete(f);
        foreach (var f in new[] { Path.Combine(site.Root, "EXCLUSION_LATCH"), site.Layout.HighWaterPath }) if (File.Exists(f)) File.Delete(f);
        var (u, s) = Make(site, 1, o => { });
        var pairs = Directory.CreateDirectory(Path.Combine(site.Layout.ExclusionsDir, "pairs")).FullName;
        File.Copy(u, Path.Combine(pairs, "00000001.json")); File.Copy(s, Path.Combine(pairs, "00000001.sig"));
        File.WriteAllBytes(Path.Combine(site.Root, "EXCLUSION_LATCH"), CanonicalJson.Bytes(new JsonObject { ["latched"] = true, ["first_sequence"] = 1 }));
        if (kind == "higher-pair") { var (u2, s2) = Make(site, 2, o => { }); File.Copy(u2, Path.Combine(pairs, "00000002.json")); File.Copy(s2, Path.Combine(pairs, "00000002.sig")); }
        else { Directory.CreateDirectory(Path.GetDirectoryName(site.Layout.HighWaterPath)!); File.WriteAllBytes(site.Layout.HighWaterPath, CanonicalJson.Bytes(new JsonObject { ["sequence"] = 1 })); }
        var fp = Fingerprint(site);
        Assert.Equal("EXCLUSION_STORE_UNHEALTHY", (string?)Run(site, u, s).o["code"]);
        Assert.Equal(fp, Fingerprint(site));
    }
}
