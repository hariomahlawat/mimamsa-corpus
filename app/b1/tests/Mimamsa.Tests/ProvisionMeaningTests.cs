using Mimamsa.Core.Search;
using Mimamsa.Hybrid;

namespace Mimamsa.Tests;

/// R1.1: provisions found by meaning (ordering and limits; the model itself is measured offline, see docs/evaluation).
public class ProvisionMeaningTests
{
    sealed class Fake(Func<int, double> score) : IProvisionMeaning
    {
        public int Units; public string Description => "fake";
        public IReadOnlyList<(int Unit, double Score)> TopK(string question, int k, Func<int, bool>? include = null) =>
            Enumerable.Range(0, Units).Where(u => include?.Invoke(u) != false).Select(u => (u, score(u))).OrderByDescending(x => x.Item2).Take(k).ToList();
    }
    static SearchService With(Fake? fake, Func<string, bool>? hidden = null)
    {
        var ix = SearchIndex.Build(Syn.Gen); var pix = ProvisionIndex.Build(ix);
        if (fake is not null) fake.Units = pix.Count;
        return new SearchService(ix, hidden ?? (_ => false)) { Provisions = pix, AgentMeaning = fake };
    }

    [Fact] public void EachClauseCarriesItsHeadingAndShortClausesAreJoined()
    {
        var longText = new string('x', 300);
        var c = ProvisionMeaning.Clauses("Desertion", $"Desertion. (1) {longText} (2) {longText} (a) short");
        Assert.Equal(2, c.Count);
        Assert.All(c, x => Assert.StartsWith("Desertion. (", x));
        Assert.Contains("(a) short", c[1]);
        Assert.Equal(["Heading only"], ProvisionMeaning.Clauses("Heading only", "Heading only"));
        Assert.Equal(ProvisionMeaning.MaxClauses, ProvisionMeaning.Clauses("H", string.Concat(Enumerable.Range(1, 40).Select(i => $" ({i}) {longText}"))).Count);
    }

    [Theory]
    [InlineData(null, "army tribunal airforce code navy")]        // no service shown: the Army's law first, nothing dropped
    [InlineData("navy", "tribunal navy airforce code army")] // the Navy asked about
    public void TheLawOfTheQuestionsServiceComesFirstAndNothingIsDropped(string? service, string order)
    {
        (string Name, string? Service, bool Code)[] l = [("airforce", "airforce", false), ("code", null, true), ("army", "army", false), ("tribunal", null, false), ("navy", "navy", false)];
        Assert.Equal(order.Split(' ').Order(), SearchService.OwnLawFirst(l, x => x.Service, x => x.Code, service).Select(x => x.Name).Order());
        Assert.Equal(service is null ? ["army", "tribunal"] : new[] { "tribunal", "navy" }, SearchService.OwnLawFirst(l, x => x.Service, x => x.Code, service).Take(2).Select(x => x.Name));
    }

    [Fact] public void OneRegulationKeepsItsPlaceAmongThreeProvisionsOfActsAndRules()
    {
        Assert.Equal(["r1", "a", "b", "c"], SearchService.LawAndRegulation(["r1", "r2", "a", "r3", "b", "c", "d"], x => x[0] == 'r'));
        Assert.Equal(["a", "b"], SearchService.LawAndRegulation(["a", "b"], x => x[0] == 'r'));
    }

    [Fact] public void ServicesAreNamedAsTheIndexNamesThem() =>      // "Army" against "army" put every Army provision behind the rest
        Assert.Contains(SearchService.ArmyService, Mimamsa.Core.Legal.LegalIdentifierResolver.ServiceLabels.Keys);

    [Fact] public void OmittedAndWithdrawnProvisionsNeverLead()
    {
        static ProvisionUnit U(bool omitted) => new("d#s1", 0, "d", "D", "section", "1", "H", omitted, 1, 0, [0], false);
        Assert.Equal((true, false, false), (SearchService.MayLead(U(false), _ => false), SearchService.MayLead(U(true), _ => false), SearchService.MayLead(U(false), d => d == "d")));
    }

    [Fact] public void WithoutAModelNothingChanges()
    {
        var s = With(null);
        Assert.Empty(s.Meant("a sepoy overstayed his leave", null));
        Assert.Equal(PlainWords.For("The gunner was AWOL for five days."), s.PrintedWordsFor("The gunner was AWOL for five days."));
    }

    [Theory]
    [InlineData("the crew of our frigate is angry", null)]                 // not guessed from the context: the Army is assumed
    [InlineData("a captain has been under arrest for a week", null)]
    [InlineData("a sepoy is angry", null)]                                 // the Army by its rank word; the synthetic library holds no Army Act to take it from
    [InlineData("a naval officer is angry", "navy")]                      // the service's own name
    [InlineData("an Air Force officer is angry", "airforce")]
    [InlineData("an airforce officer is angry", "airforce")]
    [InlineData("an Army officer is angry", "army")]
    [InlineData("a naval officer struck an Army officer", null)]           // two are named
    [InlineData("is theft by a naval officer an offence under the BNS?", null)]   // a criminal code is named
    public void OnlyWhatTheQuestionStatesDecidesTheService(string q, string? expected)
    {
        var s = With(new Fake(_ => 0));
        Assert.Equal(expected, s.ServiceOfQuestion(q)); Assert.Equal(expected ?? "army", s.QuestionService(q));
    }

    [Fact] public void TheSharedWordsWarningIsNotGivenWhenProvisionsAreFoundByMeaning()
    {
        Assert.True(With(null).WeakArmyMatch("a man smashed up a lorry", []));
        Assert.False(With(new Fake(_ => 0)).WeakArmyMatch("a man smashed up a lorry", []));
    }

    [Fact] public void APartOfAQuestionGoesByTheServiceOfTheWhole()
    {
        var s = With(null);
        Assert.Equal("navy", s.ServiceOfPart("Was the captain entitled to punish him?", "A naval officer was drunk. Was the captain entitled to punish him?"));
        Assert.Equal("navy", s.ServiceOfPart("What of the naval officer?", "An Army officer struck a naval officer. What of the naval officer?"));   // the whole names two
        foreach (var who in new[] { "A man", "An Army officer" })
            Assert.Null(s.ServiceOfPart("Was the captain entitled to punish him?", who + " was drunk. Was the captain entitled to punish him?"));
    }

    [Theory]
    [InlineData("What happens to a man who sleeps on guard?", true)]
    [InlineData("What happens to a man who sleeps on guard on our frigate?", true)]
    [InlineData("What happens to a sepoy who sleeps on guard?", false)]
    [InlineData("What happens to a man of the Navy who sleeps on guard?", false)]
    [InlineData("What happens to a naval officer who sleeps on guard?", false)]
    [InlineData("What happens to a coast guard man who sleeps on guard?", false)]
    [InlineData("What happens to a man under section 39 of the Army Act?", false)]
    public void AnAssumedServiceIsPointedOutWhateverIsShown(string q, bool said)
    {
        foreach (var s in new[] { With(new Fake(_ => 0)), With(null) }) foreach (var shown in new string[][] { ["act-army-1950"], ["regulations-x"], [] }) Assert.Equal(said, s.ServiceNotStated(q, shown));
    }
    [Theory]
    [InlineData("A man was drunk. May he be punished?", "army")]                 // assumed: ranked as if stated
    [InlineData("A naval officer was drunk. May he be punished?", "navy")]
    [InlineData("A naval officer struck an Army officer. May he be punished?", null)]   // two are named: nothing is assumed
    [InlineData("A coast guard man was drunk. May he be punished?", null)]       // a force with its own Act
    [InlineData("Is it theft under the BNS? May he be punished?", null)]         // a criminal code
    public void AnAssumedArmyAlsoGuidesTheWordSearch(string whole, string? expected) =>
        Assert.Equal(expected, With(null).WordServiceOf("May he be punished?", whole));

    [Fact] public void AQuestionAboutACodeIsToldSoOnlyBesideAProvisionOfOneService()
    {
        Assert.True(SearchService.SayAssumed(true, [null, "army"])); Assert.False(SearchService.SayAssumed(true, [null])); Assert.True(SearchService.SayAssumed(false, []));
        Assert.False(With(null).ServiceNotStated("Is theft an offence under the BNS?", []));
    }

    [Theory]
    [InlineData("A Coast Guard sailor refused an order.", "Coast Guard Act, 1978")]
    [InlineData("Under the Coast Guard Act, what is mutiny?", "Coast Guard Act")]
    [InlineData("A BSF constable left his post.", "Border Security Force Act, 1968")]
    public void AForceWithItsOwnActThatIsNotHeldIsReportedOnce(string q, string act) => Assert.Equal([act], With(null).NotHeldInstruments(q));

    [Fact] public void ASoldierOfTheThreeServicesBringsNoOtherForce() => Assert.Empty(With(null).NotHeldInstruments("A sepoy on guard at the coast left his post."));

    [Fact] public void ProvisionsAlsoCloseLeaveOutRegulationsAndWhatIsShown()
    {
        Assert.Empty(With(null).AlsoClose("a man left his post", []));
        static ProvisionUnit U(string doc, string n) => new($"{doc}#{n}", 0, doc, "D", "section", n, "H", false, 1, 0, [0], false);
        ProvisionUnit[] l = [U("act", "1"), U("regs", "9"), U("act", "2"), U("act", "3"), U("rules", "2"), U("act", "5")];
        Assert.Equal(["act#1", "act#3", "rules#2"], SearchService.NotShown(l, new HashSet<(string, string)> { ("act", "2") }, u => u.DocId == "regs").Select(u => u.Id));
    }

    [Fact] public void AbbreviationsAreSpeltOutOnceLongestFirst()
    {
        Assert.Equal(["court of inquiry", "absent without leave", "havildar"], ProvisionMeaning.AbbreviationsSpelt("Hav AWL for 35 days; when is a C of I held?"));
        Assert.Empty(ProvisionMeaning.AbbreviationsSpelt("The ship's captain ordered it."));
        Assert.Equal(["general officer commanding-in-chief", "general officer commanding"], ProvisionMeaning.AbbreviationsSpelt("GOC-in-C and GOC"));
        Assert.Equal(["commanding officer"], ProvisionMeaning.AbbreviationsSpelt("CO and CO"));
    }
}
