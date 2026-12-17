// Development experiment (R1.1 retrieval): a question of several clauses is searched by meaning per clause and the lists fused
// by reciprocal rank. The split uses punctuation only: no vocabulary of legal concepts or of failed questions.
using Mimamsa.Core.Search;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public class ClauseMeaningTests
{
    [Fact]
    public void OneClauseIsNotSplit()
    {
        Assert.Empty(SearchService.Clauses("What happens to a sepoy who overstays his leave by ten days?", 4));
        Assert.Empty(SearchService.Clauses("Short one. Yes.", 4));
    }

    [Fact]
    public void SentencesAndClausesAreSplitAndShortPiecesJoinTheirNeighbour()
    {
        var c = SearchService.Clauses("A havildar was absent for three weeks. He was arrested by the police for a road accident; can the commanding officer deal with him summarily?", 4);
        Assert.Equal(3, c.Count);
        Assert.StartsWith("A havildar was absent", c[0]);
        Assert.StartsWith("He was arrested", c[1]);
        Assert.StartsWith("can the commanding officer", c[2]);
        Assert.Equal(2, SearchService.Clauses("A havildar was absent for three weeks. He was arrested by the police for a road accident; can the commanding officer deal with him summarily?", 2).Count);
    }

    [Fact]
    public void FusionRewardsAgreementAndKeepsTheWholeQuestionsOrderOnTies()
    {
        var f = SearchService.FuseByRank([[(1, .9), (2, .8), (3, .7)], [(3, .9), (4, .8)], [(3, .9), (5, .8)]], 10);
        // 3 is found by every list; 2, 4 and 5 tie (each second in one list) and keep list order: the whole question first
        Assert.Equal([3, 1, 2, 4, 5], f.Select(x => x.Unit).ToArray());
    }

    [Fact]
    public void TheExperimentIsOffByDefaultAndRefusedWithActivation()
    {
        Assert.Equal(0, AgentExperiment.From(_ => null, false).MeaningClauses);
        Assert.Equal(4, AgentExperiment.From(k => k.EndsWith("MeaningClauses") ? "4" : null, false).MeaningClauses);
        Assert.Throws<InvalidOperationException>(() => AgentExperiment.From(k => k.EndsWith("MeaningClauses") ? "1" : null, false));
        Assert.StartsWith("AGENT_EXPERIMENT_REFUSED", Assert.Throws<InvalidOperationException>(() => AgentExperiment.From(k => k.EndsWith("MeaningClauses") ? "4" : null, true)).Message);
    }
}
