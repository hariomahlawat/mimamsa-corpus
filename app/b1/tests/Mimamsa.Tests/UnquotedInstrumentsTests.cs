using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Research.Agent;

namespace Mimamsa.Tests;

public class UnquotedInstrumentsTests
{
    static DocumentRecord Doc(string id, string type = "rules", string? marking = null, string completeness = "NOT_CHECKED", bool ocr = true) => new()
    {
        DocId = id, DocType = type, Title = "Title " + id, CopySha = new string('a', 64), Provenance = new JsonObject(), Restriction = new JsonObject(),
        FieldOrigin = new JsonObject(), StatusAxes = new JsonObject(), Completeness = completeness, DerivativeQuotingPermitted = !ocr,
        TextBinding = "NOT_C16_GOVERNED", AccessMarking = marking,
    };

    static UnquotedInstruments Seen(params (int Query, string Id, int Page)[] hits)
    {
        var u = new UnquotedInstruments(); int q = 0;
        foreach (var h in hits) { while (q < h.Query) { u.NextQuery(); q++; } u.Refused(h.Id, h.Page); }
        return u;
    }
    static List<string> Names(UnquotedInstruments u, params DocumentRecord[] docs) =>
        u.Named(id => docs.FirstOrDefault(d => d.DocId == id)).Select(i => $"{i.DocId} p{i.Page}").ToList();

    [Fact]
    public void The_instrument_most_searches_found_comes_first_with_its_first_page()
    {
        var u = Seen((1, "a", 4), (1, "b", 7), (2, "b", 9), (2, "b", 9));
        Assert.Equal(["b p7", "a p4"], Names(u, Doc("a"), Doc("b")));
        Assert.Equal(2, u.Count);
    }

    [Fact]
    public void Judgments_marked_withdrawn_and_quotable_documents_are_never_named()
    {
        var u = Seen((1, "j", 1), (1, "m", 1), (1, "gone", 1), (1, "ok", 1), (1, "quotable", 1));
        Assert.Equal(["ok p1"], Names(u, Doc("j", "judgment"), Doc("m", marking: "For Official Use Only"), Doc("ok"),
            Doc("quotable", completeness: "COMPLETE", ocr: false)));
        Assert.Equal(5, u.Count);
    }

    [Fact]
    public void At_most_three_are_named_and_the_reason_is_given()
    {
        var u = Seen((1, "a", 1), (1, "b", 1), (1, "c", 1), (1, "d", 1));
        Assert.Equal(["a p1", "b p1", "c p1"], Names(u, Doc("a"), Doc("b"), Doc("c"), Doc("d")));
        Assert.Contains("read from a scan", u.Named(_ => Doc("a"))[0].Why);
        Assert.Contains("incomplete", u.Named(_ => Doc("a", completeness: "TRUNCATED_AT_SOURCE"))[0].Why);
    }
}
