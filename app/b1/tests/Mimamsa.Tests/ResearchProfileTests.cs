using System.Security.Cryptography; using System.Text; using Mimamsa.Web; using Xunit;
namespace Mimamsa.Tests;

public class ResearchProfileTests : IDisposable
{
    readonly string _dir = Directory.CreateTempSubdirectory("profile-").FullName;
    public void Dispose() => Directory.Delete(_dir, true);
    static string Sha(string p) => Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(p))).ToLowerInvariant();
    string Put(string name, string text) { var p = Path.Combine(_dir, name); File.WriteAllText(p, text, new UTF8Encoding(false)); return p; }

    Func<string, string?> Conf(string? tableSha = null, string? profileSha = null, params (string K, string V)[] more)
    {
        var table = Put("facts.json", "{}");
        var p = Put("p.json", """{"format":"mimamsa-research-profile/1","requires":{"Mimamsa:Research:Agent:Improved":"true"},"requires_set":["Mimamsa:Quotation:PolicyFile"],"settings":{"Applicability":5,"Further":1},"tables":{"FactsTable":{"file":"facts.json","sha256":"SHA"}}}""".Replace("SHA", tableSha ?? Sha(table)));
        var d = new Dictionary<string, string> { [ResearchProfile.FileKey] = p, [ResearchProfile.ShaKey] = profileSha ?? Sha(p), [ResearchProfile.DataKey] = _dir,
            ["Mimamsa:Research:Agent:Improved"] = "true", ["Mimamsa:Quotation:PolicyFile"] = "policy.json" };
        foreach (var (k, v) in more) d[k] = v;
        return k => d.GetValueOrDefault(k);
    }
    static string Refusal(Func<string, string?> c, bool act = false) => Assert.Throws<InvalidOperationException>(() => AgentExperiment.From(c, act)).Message;

    [Fact]
    public void A_profile_sets_the_settings_and_the_pinned_tables()
    {
        var e = AgentExperiment.From(Conf(), false);
        Assert.Equal((5, 1, Path.Combine(_dir, "facts.json")), (e.Applicability, e.Further, e.FactsTable));
    }

    [Fact]
    public void Nothing_changes_without_a_profile() => Assert.True(AgentExperiment.From(_ => null, true).IsDefault);

    [Fact]
    public void A_changed_profile_table_or_setting_is_refused_and_so_is_an_activated_site()
    {
        Assert.StartsWith("RESEARCH_PROFILE_SHA_MISMATCH", Refusal(Conf(profileSha: new string('0', 64))));
        Assert.StartsWith("RESEARCH_PROFILE_TABLE_SHA_MISMATCH", Refusal(Conf(tableSha: new string('0', 64))));
        Assert.StartsWith("RESEARCH_PROFILE_OVERRIDE", Refusal(Conf(more: (AgentExperiment.Prefix + "Further", "0"))));
        Assert.StartsWith("RESEARCH_PROFILE_OVERRIDE", Refusal(Conf(more: (AgentExperiment.Prefix + "Carry", "1"))));
        Assert.StartsWith("RESEARCH_PROFILE_REQUIRES", Refusal(Conf(more: ("Mimamsa:Research:Agent:Improved", "false"))));
        Assert.StartsWith("RESEARCH_PROFILE_REQUIRES", Refusal(Conf(more: ("Mimamsa:Quotation:PolicyFile", ""))));
        Assert.StartsWith("AGENT_EXPERIMENT_REFUSED", Refusal(Conf(), act: true));
    }

    [Fact]
    public void The_tracked_wp7_profile_carries_the_evaluated_settings()
    {
        var d = new DirectoryInfo(AppContext.BaseDirectory);
        while (d is not null && !File.Exists(Path.Combine(d.FullName, "config", "research", "wp7.json"))) d = d.Parent;
        Assert.NotNull(d);
        var file = Path.Combine(d!.FullName, "config", "research", "wp7.json");
        // the tables are data, not in this repository: without them the profile must refuse rather than start partly configured
        Func<string, string?> c = k => k == ResearchProfile.FileKey ? file : k == ResearchProfile.ShaKey ? Sha(file) : k == ResearchProfile.DataKey ? _dir
            : k.StartsWith("Mimamsa:Research:Agent:Meaning:") || k == "Mimamsa:Quotation:PolicyFile" ? "x" : k.EndsWith(":Enabled") || k.EndsWith(":Improved") || k.EndsWith(":Notices") ? "true" : null;
        Assert.StartsWith("RESEARCH_PROFILE_TABLE_MISSING", Refusal(c));
        Assert.Contains("\"JudgmentsApart\": 1", File.ReadAllText(file));     // PD-JB-01: on in the evaluated candidate, off everywhere else
    }
}
