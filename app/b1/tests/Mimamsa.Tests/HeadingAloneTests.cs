using Mimamsa.Core.Generation;
using Mimamsa.Core.Research.Agent;
using Mimamsa.Core.Search;
using Xunit;

namespace Mimamsa.Tests;

/// Made-up rules: a passage that ends with the heading of the rule after it.
public class HeadingAloneTests
{
    [Theory]
    [InlineData("4. Leave of drivers:", "Leave of drivers", "\n\n(a) A driver may be given leave.", true)]
    [InlineData("28.\nReturn of the\nvehicle.", "Return of the vehicle", "\n(1)\nA vehicle shall be returned.", true)]
    [InlineData("12. Who decides:\n\n(a) Loss or damage:\n\n(i) Small cases:", "Who decides", "\nThe officer decides.", true)]
    [InlineData("12. Who decides:\nThe officer decides.", "Who decides", "\nNo other may.", false)]              // a word of the rule stands there
    [InlineData("5. The officer in charge shall keep:", "The officer in charge shall keep", "\n(a) a book;", false)]    // the rule itself, not a heading
    [InlineData("6. Blank.", "Blank", "\nSECTION II", false)]
    [InlineData("7. Loss of tools", "Loss of tools", "\nand of spare wheels.", false)]                          // the heading goes on
    [InlineData("8. Keys", "Keys", "\nPART III", false)]
    [InlineData("8. Keys", "Keys", "\n  \n", false)]
    [InlineData("Keys", "Keys", "\nA key is kept.", false)]
    public void OnlyAHeadingIsAHeading(string printed, string heading, string after, bool want) => Assert.Equal(want, HeadingAlone.Is(printed, heading, after));

    [Fact] public void ARuleIsOpenedAtItsText_AndTheWithheldNextPassageOpensNothing()
    {
        var unit = new ProvisionUnit("rules-x#r4", 0, "rules-x", "X", "r", "4", "Leave of drivers", false, 1, 8, [7, 8, 9], false) { HeadingCutOff = true };
        Assert.Equal([8, 9], unit.Opens);
        Assert.Equal([7, 8, 9], unit.Passages);                      // it still touches the passage before
        var hit = new[] { new ProvisionHit(unit, "ranked", 1, []) };
        Assert.Equal([8], SearchService.LanePassages(hit, 3, 1, _ => true, []));
        Assert.Empty(SearchService.LanePassages(hit, 3, 1, p => p != 8, []));
        Assert.Equal([7], SearchService.LanePassages([new ProvisionHit(unit with { HeadingCutOff = false }, "ranked", 1, [])], 3, 1, _ => true, []));
    }

    [Fact] public void EveryProvisionOpensAtItsFirstPassageUnlessItsHeadingIsCutOff() =>
        Assert.All(ProvisionIndex.Build(SearchIndex.Build(Syn.Gen)).Units, u => Assert.Equal(u.Passages[u.HeadingCutOff ? 1 : 0], u.FirstPassage));

    sealed class Pages(params (string Doc, string Text)[] all) : Mimamsa.Core.Research.IClaimEvidenceSource
    {
        public Mimamsa.Core.Research.SourcePage? Page(string d, string c, int p) => p == 1 && all.FirstOrDefault(x => x.Doc == d) is { Text: { } t } ? new(d, c, 1, t, true, true, d) : null;
    }
    static readonly string Sha = new('a', 64);

    [Theory]
    [InlineData(0)]
    [InlineData(2)]   // the web application's setting: only the shown passages are kept for the later steps
    public void ItsPlaceIsFilledFromAllPassagesFound(int reserve)
    {
        const string alone = "12. Rates of garage allowance", rule = "3. Garage allowance.\nA garage allowance is payable to every driver who keeps a vehicle.";
        var src = new Pages(("r-one", alone), ("r-two", rule));
        Passage[] found = [new("r-one", "p1", 1, 0, alone.Length, null, alone), new("r-two", "p1", 1, 0, rule.Length, null, rule)];
        var agent = new ResearchAgent((_, _) => found, d => new AgentDoc(d, Sha, d, "rules", null), new Mimamsa.Core.Research.ClaimVerifier(src, new Mimamsa.Core.Research.IssuedPackRegistry()), null,
                                      new AgentOptions { MaxEvidence = 1, ReserveJudgments = reserve }, src);
        var r = agent.Ask(new Mimamsa.Core.Research.RequestContext("resp-1", "user-1", "sess-1", Mimamsa.Core.Research.OutputClass.ORIGINAL_SOURCE_RESEARCH), "What are the rates of garage allowance?");
        Assert.Equal("r-two", Assert.Single(r.Evidence).DocId);
    }

    [Theory]
    [InlineData("3. These rules apply to all drivers.", true)]
    [InlineData("3. The garage shall be locked at night.", true)]
    [InlineData("3. Drivers of vans.", false)]
    public void ARuleOfOneSentenceIsNotTakenForAHeading(string rule, bool kept)
    {
        var src = new Pages(("r-one", rule)); var p = new Passage("r-one", "p1", 1, 0, rule.Length, null, rule);
        var agent = new ResearchAgent((_, _) => [p], d => new AgentDoc(d, Sha, d, "rules", null), new Mimamsa.Core.Research.ClaimVerifier(src, new Mimamsa.Core.Research.IssuedPackRegistry()), null, new AgentOptions(), src);
        var r = agent.Ask(new Mimamsa.Core.Research.RequestContext("resp-1", "user-1", "sess-1", Mimamsa.Core.Research.OutputClass.ORIGINAL_SOURCE_RESEARCH), "Which rules hold for drivers, vans and the garage at night?");
        Assert.Equal(kept, r.Evidence.Count == 1);
    }

    [Fact] public void ARuleFoundByItsHeadingIsShownThoughItsOwnWordsDiffer()
    {
        const string page = "4. Colours.\nEvery van is green.\n\n5. Garage allowance:\n\n(a) Ten coins a month go to each driver.";
        int cut = page.IndexOf("(a)", StringComparison.Ordinal); var src = new Pages(("r-one", page));
        var p = new Passage("r-one", "p2", 1, cut, page.Length, null, page[cut..]);
        ResearchAgent Of(string? heading) => new((_, _) => [p], d => new AgentDoc(d, Sha, d, "rules", null), new Mimamsa.Core.Research.ClaimVerifier(src, new Mimamsa.Core.Research.IssuedPackRegistry()), null,
            new AgentOptions { HeadingBefore = _ => heading, Openings = _ => [("4", "Colours", 1), ("5", "Garage allowance", 1)] }, src);
        Mimamsa.Core.Research.RequestContext ctx = new("resp-1", "user-1", "sess-1", Mimamsa.Core.Research.OutputClass.ORIGINAL_SOURCE_RESEARCH);
        const string q = "What does the garage allowance come to?";
        Assert.Empty(Of(null).Ask(ctx, q).Evidence);
        var e = Assert.Single(Of("Garage allowance").Ask(ctx, q).Evidence);
        Assert.StartsWith("(a) Ten coins", e.Text); Assert.Equal("5. Garage allowance:", e.Opening!.Text.Trim());
    }

    [Theory]
    [InlineData("4. Leave of drivers:\n\n(a) A driver may be given leave of ten days.\n\n5. Keys.\nThe clerk keeps them.", "4. Leave of drivers:", true)]
    [InlineData("4. Leave of drivers:", "4. Leave of drivers:", false)]
    public void AHeadingWithAColonIsReadWithItsWords(string page, string quote, bool goesOn)
    {
        var r = ResearchAgent.UnderHeading(page, 0, quote.Length, 700);
        Assert.Equal(goesOn, r is not null);
        if (goesOn) Assert.EndsWith("ten days.", page[..r!.Value.end]);
    }
}
