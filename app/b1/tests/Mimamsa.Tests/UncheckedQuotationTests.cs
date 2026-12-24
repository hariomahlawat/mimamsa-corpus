using System.Net.Http.Json;
using System.Text.Json.Nodes;
using Mimamsa.Web;

namespace Mimamsa.Tests;

/// No quotation is shown unless its evidence pack was issued and checked again at delivery. Asked of a real service, with the limits lowered.
public class UncheckedQuotationTests
{
    static async Task<List<JsonNode>> Ask(int times, string held, string perUser)
    {
        string db = "c16s3d_unchecked_" + Guid.NewGuid().ToString("N")[..8]; await S3dPg.CreateAsync(db);     // one service per database
        try { return await Ask(db, times, held, perUser); } finally { await S3dPg.DropAsync(db); }
    }
    static async Task<List<JsonNode>> Ask(string db, int times, string held, string perUser)
    {
        await using var web = await Cp1Web.StartAsync(new()
        {
            ["Mimamsa__Site"] = Syn.Site, ["Mimamsa__Db"] = S3dPg.OwnerDsn(db), ["Mimamsa__Test__Enabled"] = "true", ["Mimamsa__Test__Users__0"] = "reader:User:reader-password-1",
            ["Mimamsa__RestrictedRegister"] = ServiceFixture.RegisterPath, [ResearchAgentHost.EnabledKey.Replace(":", "__")] = "true",
            ["Mimamsa__Test__PacksHeld"] = held, ["Mimamsa__Test__PacksPerUser"] = perUser,
        });
        var http = await web.LoginAsync("reader"); var csrf = (string)JsonNode.Parse(await http.GetStringAsync("/api/session"))!["csrf"]!;
        var r = new List<JsonNode>();
        for (int i = 0; i < times; i++)
        {
            using var m = new HttpRequestMessage(HttpMethod.Post, "/api/research/ask") { Content = JsonContent.Create(new { question = "When must notice be given?", nonce = Guid.NewGuid().ToString("N") }) };
            m.Headers.Add("X-CSRF-Token", csrf);
            using var resp = await http.SendAsync(m); resp.EnsureSuccessStatusCode(); r.Add(JsonNode.Parse(await resp.Content.ReadAsStringAsync())!);
        }
        return r;
    }

    [Fact] public async Task AUserPastTheLimitStillGetsCheckedAnswersWithTheirLabels()
    {
        var r = await Ask(4, held: "100", perUser: "2");
        Assert.All(r, x => { Assert.NotNull(x["pack"]); Assert.NotEmpty(x["evidence"]!.AsArray()); });
        Assert.All(r, x => Assert.Equal(r[0]["evidence"]!.ToJsonString(), x["evidence"]!.ToJsonString()));     // the marks included
    }

    [Fact] public async Task QuotationsWithoutAnIssuedPackAreWithheldAndTheReaderIsToldWhy()
    {
        var x = Assert.Single(await Ask(1, held: "0", perUser: "200"));
        Assert.Null(x["pack"]); Assert.True((bool)x["abstained"]!); Assert.Empty(x["evidence"]!.AsArray()); Assert.True(x["further_provisions"] is not JsonArray { Count: > 0 });
        Assert.Contains(x["disclosures"]!.AsArray(), d => ((string)d!).Contains("could not be checked"));
    }
}
