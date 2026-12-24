using Mimamsa.Core.Generation;
using Mimamsa.Core.Research.Agent;
using Xunit;

namespace Mimamsa.Tests;

/// PREREG_R: statute places are refilled in place; non-statute places and the shown count never change.
public class ClauseFusionTests
{
    static Passage S(string id) => new("act-x", id, 1, 0, 1, null, "x");
    static Passage J(string id) => new("judg-y", id, 1, 0, 1, null, "y");
    static bool IsStat(Passage p) => p.DocId == "act-x";
    const string Q = "First clause about absence without leave here. Second clause about the time bar for trial here.";

    [Fact]
    public void R1_reorders_only_statute_places()
    {
        // shown: s1 j1 s2 j2 s3 j3 ; whole-question statute ranking s1 s2 s3 s4 ; clause rankings favour s4 then s3
        var shown = new List<(Passage, EvidenceRole)> { (S("s1"), EvidenceRole.RELEVANT), (J("j1"), EvidenceRole.RELEVANT), (S("s2"), EvidenceRole.RELEVANT),
                                                        (J("j2"), EvidenceRole.RELEVANT), (S("s3"), EvidenceRole.RELEVANT), (J("j3"), EvidenceRole.RELEVANT) };
        var cand = new List<Passage> { S("s1"), J("j1"), S("s2"), S("s3"), S("s4") };
        IReadOnlyList<Passage> ByClause(string c) => c.StartsWith("First") ? [S("s4"), S("s3")] : [S("s4"), S("s3"), S("s1")];
        var r = ResearchAgent.ClauseFusedOrder(Q, shown, 6, cand, ByClause, 1, 6, IsStat);
        Assert.Equal(6, r.Count);
        Assert.Equal(new[] { "j1", "j2", "j3" }, new[] { r[1], r[3], r[5] }.Select(x => x.Item1.PassageId));   // non-statute places untouched
        Assert.Equal(new[] { "s4", "s3", "s1" }, new[] { r[0], r[2], r[4] }.Select(x => x.Item1.PassageId));   // fused order fills statute places
        var off = ResearchAgent.ClauseFusedOrder(Q, shown, 6, cand, ByClause, 2, 6, IsStat);                  // R2 alone: no cap reached, order kept
        Assert.Equal(shown.Select(x => x.Item1.PassageId), off.Select(x => x.Item1.PassageId));
    }

    [Fact]
    public void R3_gate_counts_clauses_as_L1_splits_them()
    {
        Assert.Equal(2, AgentClauses.Of(Q).Count);                                                     // R3 leaves this question as L1+F1
        Assert.Equal(3, AgentClauses.Of(Q + " Third clause asking about pay and allowances here?").Count);   // R3 applies R1 here
        Assert.Single(AgentClauses.Of("Short. Too short; tiny. Is this a long enough single clause to count?"));
    }

    [Fact]
    public void R4_protects_the_whole_questions_top_three_and_weights_it()
    {
        // shown statute s1..s6 (whole order); each clause ranks c1, c2 first. R1 would put c1, c2 ahead of s1..s4.
        var shown = Enumerable.Range(1, 6).Select(i => (S("s" + i), EvidenceRole.RELEVANT)).ToList();
        var cand = shown.Select(x => x.Item1).Concat([S("c1"), S("c2")]).ToList();
        IReadOnlyList<Passage> ByClause(string c) => [S("c1"), S("c2")];
        var r1 = ResearchAgent.ClauseFusedOrder(Q, shown, 6, cand, ByClause, 1, 6, IsStat);
        Assert.Equal(new[] { "c1", "c2" }, r1.Take(2).Select(x => x.Item1.PassageId));      // R1: two votes outrank the whole question
        var r4 = ResearchAgent.ClauseFusedOrder(Q, shown, 6, cand, ByClause, 9, 6, IsStat);
        Assert.Equal(6, r4.Count);
        Assert.Equal(new[] { "s1", "s2", "s3" }, r4.Take(3).Select(x => x.Item1.PassageId));  // (2) top three keep the first places
        // (1) weight C = 2: c1 (two clause votes, 2/61) still precedes s4 (whole rank 4 only, 2/64) in the unprotected places
        Assert.Equal("c1", r4[3].Item1.PassageId);
    }

    [Fact]
    public void R4_one_passage_per_provision()
    {
        var shown = Enumerable.Range(1, 4).Select(i => (S("s" + i), EvidenceRole.RELEVANT)).ToList();
        var cand = shown.Select(x => x.Item1).Append(S("s5")).ToList();
        IReadOnlyList<Passage> ByClause(string c) => [];
        string Key(Passage p) => p.PassageId is "s2" or "s3" ? "act-x#p1#47" : "act-x#p1#" + p.PassageId;   // s2 and s3: the same section
        var r = ResearchAgent.ClauseFusedOrder(Q, shown, 4, cand, ByClause, 9, 6, IsStat, Key);
        Assert.Equal(new[] { "s1", "s2", "s4", "s5" }, r.Select(x => x.Item1.PassageId));      // s3 yields to the next item
        var none = ResearchAgent.ClauseFusedOrder(Q, shown, 4, shown.Select(x => x.Item1).ToList(), ByClause, 9, 6, IsStat, Key);
        Assert.Equal(new[] { "s1", "s2", "s4", "s3" }, none.Select(x => x.Item1.PassageId));   // nothing else left: the duplicate keeps a place
    }

    [Fact]
    public void R2_caps_one_clause_at_three_when_another_clause_waits()
    {
        var shown = Enumerable.Range(1, 6).Select(i => (S("a" + i), EvidenceRole.RELEVANT)).ToList();
        var cand = shown.Select(x => x.Item1).Append(S("b1")).ToList();
        IReadOnlyList<Passage> ByClause(string c) => c.StartsWith("First") ? shown.Select(x => x.Item1).ToList() : [S("b1")];
        var r = ResearchAgent.ClauseFusedOrder(Q, shown, 6, cand, ByClause, 2, 6, IsStat);
        Assert.Equal(6, r.Count);
        Assert.Contains(r, x => x.Item1.PassageId == "b1");                                   // the waiting clause gets a place
        Assert.Equal(new[] { "a1", "a2", "a3" }, r.Take(3).Select(x => x.Item1.PassageId));   // the first three of the dominant clause stay first
    }
}
