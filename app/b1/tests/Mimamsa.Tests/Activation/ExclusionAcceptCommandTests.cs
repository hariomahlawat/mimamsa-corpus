// R1 runbook §4 (Fable runbook review B2): the operator `accept-exclusion` command. A signed update delivered on media
// is verified BEFORE anything is written, appended in the Python ExclusionStore format under the journal guard, and
// re-read; refusals leave the store byte-identical.
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Xunit;

namespace Mimamsa.Tests.Activation;

public class ExclusionAcceptCommandTests
{
    static (string upd, string sig) Update(FixtureSite site, string dir, long seq, JsonArray withdrawals, Func<byte[], byte[]>? sign = null,
                                           Action<JsonObject>? tamper = null)
    {
        var reg = DevExclusionStore.RegisterJson();
        var o = new JsonObject
        {
            ["contract_version"] = "1.0.0", ["record_kind"] = "exclusion_update", ["sequence"] = seq, ["issued_at"] = "2026-12-15T00:00:00Z",
            ["register_sha256"] = CanonicalJson.Sha256Hex(Encoding.UTF8.GetBytes(reg)), ["register_json"] = reg, ["withdrawals"] = withdrawals,
        };
        tamper?.Invoke(o);
        var data = CanonicalJson.Bytes(o);
        Directory.CreateDirectory(dir);
        var u = Path.Combine(dir, $"u{seq}.json"); var s = Path.Combine(dir, $"u{seq}.sig");
        File.WriteAllBytes(u, data); File.WriteAllBytes(s, (sign ?? site.Key.Sign)(data));
        return (u, s);
    }
    static JsonArray Withdraw(params string[] docs) { var a = new JsonArray(); foreach (var d in docs) a.Add(new JsonObject { ["doc_id"] = d, ["reason"] = "R1 operator withdrawal test" }); return a; }

    static (int code, JsonObject o) Run(FixtureSite site, string u, string s, params string[] extra)
    {
        var sw = new StringWriter();
        int code = ActivationCli.Run(["accept-exclusion", "--site", site.Root, "--update", u, "--signature", s, "--development", .. extra], sw);
        return (code, JsonNode.Parse(sw.ToString().Trim().Split('\n')[^1])!.AsObject());
    }
    static string Fingerprint(FixtureSite site) => string.Join("|", Directory.EnumerateFiles(site.Layout.ExclusionsDir, "*", SearchOption.AllDirectories)
        .Order(StringComparer.Ordinal).Select(f => Path.GetRelativePath(site.Root, f) + ":" + CanonicalJson.Sha256Hex(File.ReadAllBytes(f))));

    [Fact]
    public void A_signed_withdrawal_is_accepted_takes_effect_at_once_and_a_retry_is_idempotent()
    {
        using var site = FixtureSite.Simple("xacc-ok", "R1", "R2");
        long before = site.Store.Sequence;
        var (u, s) = Update(site, Path.Combine(site.Root, "media"), before + 1, Withdraw("doc-x"));
        var (code, o) = Run(site, u, s);
        Assert.Equal(0, code);
        Assert.Equal("OK", (string?)o["code"]);
        Assert.Equal(before + 1, (long)o["exclusion_sequence"]!);
        Assert.False((bool)o["retried"]!);
        var snap = site.NewReader().Read();
        Assert.True(snap.Healthy);
        Assert.Equal(before + 1, snap.Sequence);
        Assert.True(snap.State!.IsExcluded("doc-x"));
        Assert.All(site.Layout.ReadApplied().Values, v => Assert.Equal(before + 1, v));    // applied to every installed generation
        Assert.True(File.Exists(Path.Combine(site.Root, "EXCLUSION_LATCH")));
        Assert.False(File.Exists(Path.Combine(site.Layout.ExclusionsDir, "LOCK")));     // lock released
        var fp = Fingerprint(site);
        (code, o) = Run(site, u, s);                                                    // lost acknowledgement: retry
        Assert.Equal(0, code);
        Assert.True((bool)o["retried"]!);
        Assert.Equal(fp, Fingerprint(site));
    }

    [Fact]
    public void Copy_hash_withdrawals_and_readmissions_are_accepted()
    {
        using var site = FixtureSite.Simple("xacc-sha", "R1");
        long seq = site.Store.Sequence + 1;
        var sha = string.Concat(Enumerable.Repeat("ab", 32));
        var w = new JsonArray { new JsonObject { ["source_copy_sha256"] = sha, ["reason"] = "copy withdrawal" } };
        var (u, s) = Update(site, Path.Combine(site.Root, "media"), seq, w);
        Assert.Equal(0, Run(site, u, s).code);
        Assert.True(site.NewReader().Read().State!.IsExcluded("any-doc", sha));
    }

    public static TheoryData<string> Refusals => new() { "bad-signature", "replay", "empty-row", "register-digest", "not-exclusion-kind", "duplicate-key" };

    [Theory]
    [MemberData(nameof(Refusals))]
    public void Refused_updates_leave_the_store_byte_identical(string kind)
    {
        using var site = FixtureSite.Simple("xacc-" + kind, "R1");
        long cur = site.Store.Sequence;
        var media = Path.Combine(site.Root, "media");
        var fp = Fingerprint(site);
        (string u, string s) = kind switch
        {
            "bad-signature" => Update(site, media, cur + 1, Withdraw("doc-x"), sign: d => { var x = site.Key.Sign(d); x[0] ^= 1; return x; }),
            "replay" => Update(site, media, cur, Withdraw("doc-x")),
            "empty-row" => Update(site, media, cur + 1, new JsonArray { new JsonObject { ["reason"] = "names nothing" } }),
            "register-digest" => Update(site, media, cur + 1, Withdraw("doc-x"), tamper: o => o["register_sha256"] = new string('0', 64)),
            "not-exclusion-kind" => Update(site, media, cur + 1, Withdraw("doc-x"), tamper: o => o["record_kind"] = "trust_list"),
            _ => DuplicateKey(site, media, cur + 1),
        };
        var (code, o) = Run(site, u, s);
        Assert.NotEqual(0, code);
        Assert.Equal(kind switch
        {
            "bad-signature" => "EXCLUSION_NOT_SIGNED", "replay" => "EXCLUSION_SEQUENCE", _ => "EXCLUSION_INVALID",
        }, (string?)o["code"]);
        Assert.Equal(fp, Fingerprint(site));
        Assert.Equal(cur, site.NewReader().Read().Sequence);
    }

    static (string, string) DuplicateKey(FixtureSite site, string media, long seq)
    {
        var (u, _) = Update(site, media, seq, Withdraw("doc-x"));
        var text = File.ReadAllText(u);
        var dup = text.Insert(1, "\"sequence\":" + seq + ",");                          // duplicate key, still validly signed
        var data = Encoding.UTF8.GetBytes(dup);
        File.WriteAllBytes(u, data);
        var s = Path.ChangeExtension(u, ".sig");
        File.WriteAllBytes(s, site.Key.Sign(data));
        return (u, s);
    }

    [Fact]
    public void A_held_store_lock_or_a_conflicting_pending_pair_is_refused_without_writing()
    {
        using var site = FixtureSite.Simple("xacc-lock", "R1");
        long seq = site.Store.Sequence + 1;
        var (u, s) = Update(site, Path.Combine(site.Root, "media"), seq, Withdraw("doc-x"));
        var lockPath = Path.Combine(site.Layout.ExclusionsDir, "LOCK");
        File.WriteAllText(lockPath, "");
        var fp = Fingerprint(site);
        Assert.Equal("EXCLUSION_STORE_LOCKED", (string?)Run(site, u, s).o["code"]);
        Assert.Equal(fp, Fingerprint(site));                                             // another writer's lock is left alone
        File.Delete(lockPath);
        var pairs = Path.Combine(site.Layout.ExclusionsDir, "pairs");
        File.WriteAllBytes(Path.Combine(pairs, seq.ToString("D8") + ".json"), Encoding.UTF8.GetBytes("{\"other\":1}"));
        File.WriteAllBytes(Path.Combine(pairs, seq.ToString("D8") + ".sig"), [1, 2, 3]);
        fp = Fingerprint(site);
        Assert.Equal("EXCLUSION_PAIR_CONFLICT", (string?)Run(site, u, s).o["code"]);
        Assert.Equal(fp, Fingerprint(site));
    }

    [Fact]
    public void Acceptance_waits_for_the_journal_guard_and_is_refused_when_it_stays_held()
    {
        using var site = FixtureSite.Simple("xacc-guard", "R1");
        var (u, s) = Update(site, Path.Combine(site.Root, "media"), site.Store.Sequence + 1, Withdraw("doc-x"));
        var held = new ManualResetEventSlim(); var release = new ManualResetEventSlim();
        var t = Task.Run(() => WriterLease.UnderGuard(site.Layout, () => { held.Set(); release.Wait(); return 0; }));
        held.Wait();
        var fp = Fingerprint(site);
        var ex = Assert.Throws<ActivationRefused>(() => ActivationEngine.AcceptExclusion(site.Layout, new SiteInspector(site.Layout, site.NewReader()),
            () => ExclusionStoreWriter.Append(site.Layout, File.ReadAllBytes(u), File.ReadAllBytes(s), false, DateOnly.FromDateTime(DateTime.UtcNow)),
            TimeSpan.FromMilliseconds(300)));
        Assert.Equal("LOCK_CONTENDED", ex.Code);
        Assert.Equal(fp, Fingerprint(site));
        release.Set(); t.Wait();
        Assert.Equal(0, Run(site, u, s).code);
    }
}
