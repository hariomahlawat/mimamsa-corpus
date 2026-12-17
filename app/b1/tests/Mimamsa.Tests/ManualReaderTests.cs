using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Manual;
using Xunit;

namespace Mimamsa.Tests;

/// Synthetic Manual store: invented wording only ("zelkovan" is the canary looked for in logs and refused responses).
public static class ManualFixture
{
    static byte[] J(object o) => JsonSerializer.SerializeToUtf8Bytes(o);
    static readonly byte[] Paras = J(new object[]
    {
        new { unit_id = "syn:ch1:para1", chapter = "I", chapter_title = "ABSENCE", para = "1", heading = "Absence explained", text = "The zelkovan overstayed leave. See the Indian Penal Code." },
        new { unit_id = "syn:ch1:para2", chapter = "I", chapter_title = "ABSENCE", para = "2", heading = "Custody", text = "Custody of an absent person follows arrest." },
    });
    static readonly byte[] Refs = J(new Dictionary<string, object> { ["syn:ch1:para1"] = new { provisions = new[] { "s.39", "r.22" } } });
    static readonly byte[] Provisions = J(new Dictionary<string, object>
    {
        ["s.39"] = new { instrument = "Army Act 1950", heading = "Absence without leave", manual_reproduced_text = "Synthetic printed text.", manual_notes = "Zelkovan note on absence.", statute_status = "in_force" },
        ["s.76"] = new { instrument = "Army Act 1950", heading = "Old power", manual_reproduced_text = "", manual_notes = "", statute_status = "omitted" },
        ["r.22"] = new { instrument = "Army Rules 1954", heading = "Hearing of charge", manual_reproduced_text = "Synthetic rule.", manual_notes = "See Regs for the Army para 1.", statute_status = (string?)null },
    });

    public static ManualReader Reader(string publication = "TEXT_ALL_USERS") => ManualReader.Parse(Paras, Refs, Provisions, publication);

    public static (string Store, string Manifest) Write(string dir, Action<JsonObject>? change = null)
    {
        var store = Path.Combine(dir, "manual-text"); Directory.CreateDirectory(store);
        var files = new JsonObject();
        foreach (var (n, b) in new[] { ("part1_paras.private.json", Paras), ("part1_refs_v2.private.json", Refs), ("provision_units.private.json", Provisions) })
        { File.WriteAllBytes(Path.Combine(store, n), b); files[n] = Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant(); }
        var m = new JsonObject { ["schema"] = ManualReader.Schema, ["publication"] = "TEXT_ALL_USERS", ["decision_ref"] = "synthetic test decision", ["files"] = files };
        change?.Invoke(m);
        var mp = Path.Combine(dir, "manual_reader.json"); File.WriteAllText(mp, m.ToJsonString());
        return (store, mp);
    }
}

public class ManualReaderTests
{
    static string Temp() => Directory.CreateTempSubdirectory("manual-reader-").FullName;

    [Fact] public void LoadsAPinnedStoreAndServesBothRolesOnly()
    {
        var d = Temp();
        try
        {
            var (s, m) = ManualFixture.Write(d);
            var r = ManualReader.Load(s, m);
            Assert.Equal(5, r.Units.Count);
            Assert.True(r.MayRead("User")); Assert.True(r.MayRead("Admin"));
            Assert.False(r.MayRead("")); Assert.False(r.MayRead("Guest"));
            Assert.Equal(new[] { "s.39", "r.22" }, r.Find("syn:ch1:para1")!.Refs);
        }
        finally { Directory.Delete(d, true); }
        Assert.False(ManualFixture.Reader("TEXT_ADMIN").MayRead("User"));
        Assert.True(ManualFixture.Reader("TEXT_ADMIN").MayRead("Admin"));
        foreach (var closed in new[] { "LOCATOR_ONLY", "WITHDRAWN", "anything" }) Assert.False(ManualFixture.Reader(closed).MayRead("Admin"));
    }

    [Theory]
    [InlineData("decision", "NO_ACCESS_DECISION")]
    [InlineData("publication", "PUBLICATION")]
    [InlineData("schema", "MANIFEST_SCHEMA")]
    [InlineData("hash", "HASH_MISMATCH")]
    [InlineData("unpinned", "FILE_NOT_PINNED")]
    public void RefusesAnUnpinnedOrUndecidedStoreWithACodeOnly(string what, string code)
    {
        var d = Temp();
        try
        {
            var (s, m) = ManualFixture.Write(d, j =>
            {
                if (what == "decision") j.Remove("decision_ref");
                if (what == "publication") j["publication"] = "LOCATOR_ONLY";
                if (what == "schema") j["schema"] = "x";
                if (what == "hash") j["files"]!["part1_paras.private.json"] = new string('0', 64);
                if (what == "unpinned") j["files"]!.AsObject().Remove("provision_units.private.json");
            });
            var e = Assert.Throws<ManualRefused>(() => ManualReader.Load(s, m));
            Assert.Equal(code, e.Code);
            Assert.DoesNotContain(d, e.Message, StringComparison.OrdinalIgnoreCase);
        }
        finally { Directory.Delete(d, true); }
        Assert.Equal("CONFIG_INCOMPLETE", Assert.Throws<ManualRefused>(() => ManualReader.Load(null, null)).Code);
        Assert.Equal("UNREADABLE", Assert.Throws<ManualRefused>(() => ManualReader.Load("C:/no-such-folder", "C:/no-such-folder/m.json")).Code);
    }

    [Theory]
    [InlineData("section 39", "s.39")]                       // the provision's own page first
    [InlineData("Rule 22", "r.22")]
    [InlineData("custody after arrest", "syn:ch1:para2")]
    [InlineData("absence without leave", "s.39")]
    public void SearchPutsTheBestUnitFirst(string q, string id) => Assert.Equal(id, ManualFixture.Reader().Search(q)[0].Unit.Id);

    [Fact] public void ACitedProvisionAlsoFindsTheParagraphsThatReferToIt()
    {
        Assert.Contains(ManualFixture.Reader().Search("section 39"), h => h.Unit.Id == "syn:ch1:para1");
        Assert.Equal(new[] { "s.76" }, ManualFixture.Reader().Search("section 76").Select(h => h.Unit.Id));   // not every page with the word "section"
        Assert.Empty(ManualFixture.Reader().Search("submarine propulsion"));
        Assert.Empty(ManualFixture.Reader().Search("the of"));
    }
}

/// Over HTTP: signed-in Users and Admins read the Manual; anonymous callers get nothing; no text reaches the log.
[Collection("research-layer")]
public class ManualReaderHttpTests(ResearchLayerServiceFixture f)
{
    static readonly string[] Routes = ["/api/manual/contents", "/api/manual/unit?id=syn:ch1:para1", "/api/manual/search?q=overstayed+leave", "/api/manual/regulations?para=364"];

    [Fact] public async Task EverySignedInUserReadsAndSearchesTheManualAndNobodyElse()
    {
        foreach (var who in new[] { "reader", "admin" })
        {
            var (c, _) = await f.Login(who);
            Assert.True(JsonNode.Parse(await c.GetStringAsync("/api/session"))!["capabilities"]!["manual_reader"]!.GetValue<bool>());
            foreach (var r in Routes)
            {
                var j = JsonNode.Parse(await c.GetStringAsync(r))!;
                Assert.Contains("not a source of law", j["notice"]!.GetValue<string>());
            }
            var u = JsonNode.Parse(await c.GetStringAsync(Routes[1]))!;
            Assert.Contains("zelkovan", u["text"]!.GetValue<string>());
            Assert.Equal("s.39", u["provisions"]![0]!["manual"]!.GetValue<string>());
            Assert.Equal("omitted", JsonNode.Parse(await c.GetStringAsync("/api/manual/unit?id=s.76"))!["status"]!.GetValue<string>());
            Assert.Null(JsonNode.Parse(await c.GetStringAsync("/api/manual/unit?id=s.39"))!["status"]);      // "in force" is never asserted
            var rule = JsonNode.Parse(await c.GetStringAsync("/api/manual/unit?id=r.22"))!;
            Assert.False(rule["status_recorded"]!.GetValue<bool>());                       // said on the page, never silent
            Assert.Equal("Regulations for the Army", rule["not_held"]![0]!.GetValue<string>());
            Assert.Contains("1990s", rule["edition"]!.GetValue<string>());
            // R1.1: a paragraph no held volume prints is said to be so, not shown as an empty list like a real one nobody cites
            var none = JsonNode.Parse(await c.GetStringAsync("/api/manual/regulations?para=9999"))!;
            Assert.False(none["held"]!.GetValue<bool>());
            Assert.Null(none["paragraph"]);
            Assert.Equal("No paragraph 9999 is printed in the Regulations for the Army held here.", none["held_notice"]!.GetValue<string>());
            Assert.Equal(HttpStatusCode.NotFound, (await c.GetAsync("/api/manual/unit?id=nope")).StatusCode);
            Assert.Equal(HttpStatusCode.BadRequest, (await c.GetAsync("/api/manual/search?q=x")).StatusCode);
        }
        foreach (var r in Routes)
        {
            var a = await f.Anon().GetAsync(r);
            Assert.Equal(HttpStatusCode.Unauthorized, a.StatusCode);
            Assert.DoesNotContain("zelkovan", await a.Content.ReadAsStringAsync(), StringComparison.OrdinalIgnoreCase);
        }
        await Task.Delay(300);
        var log = string.Join("\n", f.Log);
        Assert.Contains("request GET /api/manual/search 200", log);      // the route only: neither the query nor the text
        foreach (var secret in new[] { "zelkovan", "overstayed", "manual-text" }) Assert.DoesNotContain(secret, log, StringComparison.OrdinalIgnoreCase);
    }
}
