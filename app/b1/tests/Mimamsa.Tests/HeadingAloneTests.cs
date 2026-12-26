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

    static ResearchAgent Agent(Pages src, Passage[] found, AgentOptions o, params string[] judgments) => new((_, _) => found,
        d => new AgentDoc(d, Sha, d, judgments.Contains(d) ? "judgment" : "rules", null), new Mimamsa.Core.Research.ClaimVerifier(src, new Mimamsa.Core.Research.IssuedPackRegistry()), null, o, src);
    static readonly Mimamsa.Core.Research.RequestContext Ctx = new("resp-1", "user-1", "sess-1", Mimamsa.Core.Research.OutputClass.ORIGINAL_SOURCE_RESEARCH);
    static Passage Whole(string doc, string text) => new(doc, "p1", 1, 0, text.Length, null, text);

    [Fact] public void ARuleAlreadyShownIsNotShownAgainThroughItsHeading()
    {
        const string page = "4. Garage allowance.\n(1) A garage allowance shall be paid to every driver each month.\n\n5. Keys.\nThe clerk keeps them.";
        int cut = page.IndexOf("(1)", StringComparison.Ordinal); var src = new Pages(("r-one", page));
        Passage body = new("r-one", "p2", 1, cut, page.Length, null, page[cut..]), head = new("r-one", "p1", 1, 0, cut - 1, null, page[..(cut - 1)]);
        var r = Agent(src, [body, head], new AgentOptions { ReserveJudgments = 0 }).Ask(Ctx, "Who is paid the garage allowance?");
        Assert.StartsWith("(1)", Assert.Single(r.Evidence).Text.Trim());
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]   // the earlier passage begins in the rule before
    public void AnEarlierPassageOfTheRuleIsReadOnToItsEnd(bool before)
    {
        const string first = "A garage allowance shall be paid to every driver each month.", rest = "It is not paid to a driver under suspension.";
        const string page = "3. Vans.\nEvery driver has a garage and a garage allowance.\n\n4. Garage allowance.\n" + first + "\n" + rest + "\n\n5. Keys.\nThe clerk keeps them.";
        int cut = page.IndexOf(first, StringComparison.Ordinal); var src = new Pages(("r-one", page));
        int at = page.IndexOf("4. ", StringComparison.Ordinal), from = before ? page.IndexOf("Every", StringComparison.Ordinal) : cut;
        Passage body = new("r-one", "p2", 1, from, cut + first.Length, null, page[from..(cut + first.Length)]), head = new("r-one", "p1", 1, at, cut - 1, null, page[at..(cut - 1)]);
        var r = Agent(src, [body, head], new AgentOptions { ReserveJudgments = 0 }).Ask(Ctx, "Who is paid the garage allowance?");
        Assert.Equal(page[from..(page.IndexOf(rest, StringComparison.Ordinal) + rest.Length)], Assert.Single(r.Evidence).Text.Trim());
    }

    const string Three = "4. Garage allowance.\nA garage allowance shall be paid to every driver each month.\nIt is not paid under suspension.\nA garage allowance of a driver on leave shall be halved.\n\n5. Keys.\nThe clerk keeps them.";
    static Passage Piece(string id, string from, string to) => (Three.IndexOf(from, StringComparison.Ordinal), Three.IndexOf(to, StringComparison.Ordinal) + to.Length) is var (a, b) ? new("r-one", id, 1, a, b, null, Three[a..b]) : throw new InvalidOperationException();

    [Fact] public void NothingBetweenTwoPiecesOfARuleIsLost()
    {
        Passage begin = Piece("p2", "A garage allowance shall", "each month."), end = Piece("p3", "A garage allowance of", "halved."), head = Piece("p1", "4. ", "Garage allowance.");
        var r = Agent(new Pages(("r-one", Three)), [end, begin, head], new AgentOptions { ReserveJudgments = 0 }).Ask(Ctx, "Which driver is paid a garage allowance?");
        Assert.Contains(r.Evidence, e => e.Text.Contains("not paid under suspension")); Assert.Contains(r.Evidence, e => e.Text.TrimEnd().EndsWith("halved."));
    }

    [Fact] public void APassageThatEndsBeyondTheRuleKeepsItsEnd()
    {
        Passage body = Piece("p2", "A garage allowance shall", "keeps them."), head = Piece("p1", "4. ", "Garage allowance.");
        var r = Agent(new Pages(("r-one", Three)), [body, head], new AgentOptions { ReserveJudgments = 0 }).Ask(Ctx, "Which driver is paid a garage allowance, and which clerk keeps the keys?");
        Assert.EndsWith("The clerk keeps them.", Assert.Single(r.Evidence).Text.Trim());
    }

    [Theory]
    [InlineData("A garage allowance is payable to every driver.")]   // already shown
    [InlineData("The clerk keeps the keys of the van.")]             // shares no word with the question
    public void AReplacementThatShowsNothingNewLeavesThePlaceToTheNext(string useless)
    {
        const string rule = "3. Garage allowance.\nA garage allowance is payable to every driver.\nThe clerk keeps the keys of the van.", alone = "12. Rates of garage allowance", other = "8. Garage allowance for carts.\nA garage allowance is payable for a cart.";
        int at = rule.IndexOf(useless, StringComparison.Ordinal);
        var r = Agent(new Pages(("r-one", rule), ("r-two", alone), ("r-three", other)),
                      [new("r-one", "p1", 1, 0, at < 40 ? rule.Length : at - 1, null, at < 40 ? rule : rule[..(at - 1)]), Whole("r-two", alone), new("r-one", "p2", 1, at, at + useless.Length, null, useless), Whole("r-three", other)],
                      new AgentOptions { MaxEvidence = 2, ReserveJudgments = 2 }).Ask(Ctx, "What are the rates of garage allowance?");
        Assert.Equal(["r-one", "r-three"], r.Evidence.Select(e => e.DocId));
    }

    [Fact] public void AJudgmentNeverTakesThePlaceOfAHeading()
    {
        const string alone = "12. Rates of garage allowance", said = "The garage allowance is payable at the rates fixed for the year.", rule = "3. Garage allowance.\nA garage allowance is payable to every driver.";
        var r = Agent(new Pages(("r-one", alone), ("j-one", said), ("r-two", rule)), [Whole("r-one", alone), Whole("j-one", said), Whole("r-two", rule)],
                      new AgentOptions { MaxEvidence = 1, ReserveJudgments = 0 }, "j-one").Ask(Ctx, "What are the rates of garage allowance?");
        Assert.Equal("r-two", Assert.Single(r.Evidence).DocId);
    }

    [Fact] public void AHeadingAddedAfterTheMainPassagesIsNotReplaced()
    {
        const string first = "2. Garage allowance.\nThe garage allowance is payable at fixed rates.", other = "3. Allowance.\nA garage allowance is payable to every driver.", alone = "12. Rates of garage allowance";
        Passage a = Whole("r-one", first), b = Whole("r-two", other), h = Whole("r-three", alone);
        var r = Agent(new Pages(("r-one", first), ("r-two", other), ("r-three", alone)), [a, b],
                      new AgentOptions { MaxEvidence = 1, ReserveJudgments = 0, RelatedPassages = _ => [(h, "rates of garage allowance")], RelatedMax = 1 }).Ask(Ctx, "What are the rates of garage allowance?");
        Assert.Equal("r-one", Assert.Single(r.Evidence).DocId);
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
