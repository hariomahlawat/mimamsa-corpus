using System.Net.Http.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Statutes;
using Mimamsa.Web;

namespace Mimamsa.Tests;

/// No quotation is shown unless its evidence pack was issued and checked again at delivery. Asked of a real service, with the limits lowered.
public class UncheckedQuotationTests
{
    const string Notice = "When must notice be given?";
    static async Task<List<JsonNode>> Ask(int times, string held, string perUser, string question = Notice, Dictionary<string, string>? more = null)
    {
        string db = "c16s3d_unchecked_" + Guid.NewGuid().ToString("N")[..8]; await S3dPg.CreateAsync(db);     // one service per database
        try { return await Ask(db, times, held, perUser, question, more); } finally { await S3dPg.DropAsync(db); }
    }
    static async Task<List<JsonNode>> Ask(string db, int times, string held, string perUser, string question, Dictionary<string, string>? more)
    {
        var env = new Dictionary<string, string>
        {
            ["Mimamsa__Site"] = Syn.Site, ["Mimamsa__Db"] = S3dPg.OwnerDsn(db), ["Mimamsa__Test__Enabled"] = "true", ["Mimamsa__Test__Users__0"] = "reader:User:reader-password-1",
            ["Mimamsa__RestrictedRegister"] = ServiceFixture.RegisterPath, [ResearchAgentHost.EnabledKey.Replace(":", "__")] = "true",
            ["Mimamsa__Test__PacksHeld"] = held, ["Mimamsa__Test__PacksPerUser"] = perUser,
        };
        foreach (var (k, v) in more ?? []) env[k] = v;
        await using var web = await Cp1Web.StartAsync(env);
        var http = await web.LoginAsync("reader"); var csrf = (string)JsonNode.Parse(await http.GetStringAsync("/api/session"))!["csrf"]!;
        var r = new List<JsonNode>();
        for (int i = 0; i < times; i++)
        {
            using var m = new HttpRequestMessage(HttpMethod.Post, "/api/research/ask") { Content = JsonContent.Create(new { question, nonce = Guid.NewGuid().ToString("N") }) };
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

    // An answer with nothing to quote has no pack for a good reason: it looks as it always did, and no failure is reported.
    [Fact] public async Task AnAnswerWithoutQuotationsIsNotReportedAsAFailure()
    {
        var none = Assert.Single(await Ask(1, held: "0", perUser: "200", question: "zzqx vvkpt wwyzz"));
        Assert.Null(none["pack"]); Assert.Empty(none["evidence"]!.AsArray()); NotWithheld(none);

        // every page marked as not for quotation: the passages are excerpts for discovery, checked on their own
        var rows = new JsonArray(Syn.Gen.Documents.Values.Where(d => d.QuotingPermitted).SelectMany(d => d.Pages.Keys.Select(p => (JsonNode)new JsonObject
            { ["doc_id"] = d.DocId, ["sha256"] = d.CopySha, ["page"] = p, ["reason"] = "WORDING_DIFFERS_FROM_GAZETTE", ["evidence"] = "synthetic" })).ToArray());
        var file = Path.Combine(Path.GetTempPath(), "mimamsa-unchecked-" + Guid.NewGuid().ToString("N") + ".json");
        await File.WriteAllTextAsync(file, new JsonObject { ["format"] = "mimamsa-quotation-policy/1", ["owner_decision"] = "synthetic", ["document_authorisations"] = new JsonArray(), ["page_restrictions"] = rows }.ToJsonString());
        try
        {
            var x = Assert.Single(await Ask(1, held: "0", perUser: "200", more: new()
            {
                [QuotationPolicySettings.FileKey.Replace(":", "__")] = file,
                [QuotationPolicySettings.ShaKey.Replace(":", "__")] = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(await File.ReadAllBytesAsync(file))),
            }));
            Assert.Null(x["pack"]); Assert.False((bool)x["abstained"]!); NotWithheld(x);
            Assert.NotEmpty(x["evidence"]!.AsArray()); Assert.All(x["evidence"]!.AsArray(), e => Assert.Equal("discovery", (string)e!["kind"]!));
        }
        finally { File.Delete(file); }
    }

    // Codex on PR 202: the notice on the change of codes prints a savings text that is in no evidence pack.
    [Fact] public void WordsBesideTheAnswerAreShownOnlyWhileTheyStandOnAPageThatMayBeShown()
    {
        DocumentRecord Doc(string text)
        {
            var d = new DocumentRecord { DocId = "x", DocType = "act", Title = "X", Language = "en", CopySha = new string('0', 64), Completeness = "COMPLETE", QuotationAuthorisation = "test",
                Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
            d.Pages[1] = new PageText(1, text, "pdf_text", false, null); return d;
        }
        var e = new RelationEvidence("x", 1, "Anything done under the old Act shall be deemed done under this Act.");
        Assert.Equal(e, e.Now(Doc("2. Savings.\nAnything done under the old\nAct shall be deemed done under this Act.")));     // line breaks aside
        Assert.Equal("", e.Now(null).Quote); Assert.Equal(1, e.Now(null).Page);                                                // withheld or withdrawn: the link stays
        Assert.Equal("", e.Now(Doc("Anything done under the old Act is void.")).Quote);                                        // the text changed
        var restricted = Doc(e.Quote); restricted.RestrictedPages[1] = new PageRestriction("TEXT_DEFECT", "e");
        Assert.Equal("", e.Now(restricted).Quote);
        var api = File.ReadAllText(Mimamsa.Tests.Activation.TestDirs.RepoFile("app", "b1", "src", "Mimamsa.Web", "Api.Agent.cs"));
        foreach (var part in new[] { "CommencementEvidence", "Repeal", "Savings" }) Assert.Contains($"{part} = served.Beside(c.{part}, synthState == \"WITHHELD\")", api);
    }
    static void NotWithheld(JsonNode x) => Assert.DoesNotContain(x["disclosures"]!.AsArray(), d => ((string)d!).Contains("could not be checked"));
}
