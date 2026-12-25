using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Xunit;

namespace Mimamsa.Tests.Research;

/// The instrument a question names beside a number, read from the titles held. No provision text is used.
public class InstrumentNamesTests
{
    static DocumentRecord D(string id, string type, string title, string? issued = null, string? number = null) => new()
    { DocId = id, Number = number, DocType = type, Title = title, IssueDate = issued, CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
    static readonly InstrumentNames Names = new([
        D("army-act", "act", "The Army Act, 1950"), D("navy-act", "act", "The Navy Act, 1957"), D("army-amend", "act", "The Army (Amendment) Act, 1992 (No. 37 of 1992)"),
        D("army-rules", "rules", "Army Rules,1954"), D("property", "rules", "THE ARMY AND AIR FORCE (DISPOSAL OF PRIVATE PROPERTY) RULES, 1953"),
        D("aft-act", "act", "The Armed Forces Tribunal Act, 2007"), D("aft-act-copy", "rules", "AFT-Act2007"),
        D("aft-practice", "rules", "AFT Practice Rules-2009"), D("aft-procedure", "rules", "AFT-Procedure-Rules-2008"), D("aft-inquiry", "rules", "AFT Procedure & Investigation Rules 2008"),
        D("ent-2008", "rules", "Entitlement Rules for Casualty Pensionary Awards to Armed Forces Personnel, 2008"), D("ent-2023", "rules", "Entitlement Rules for Casualty Pension and Disability Compensation Awards to Armed Forces Personnel, 2023, with the Guide 2023"),
        D("pension-2", "regulations", "Pension Regulations for the Army, Part II (2008)"),
        D("regulations-army-1987-vol-1", "regulations", "Regulations for the Army, Volume I (paragraphs 1 to 550), typed copy"), D("regulations-army-1987-vol-2", "regulations", "Regulations for the Army, Volume II (paragraphs 551 to 1405), typed copy"),
        D("navy-1", "regulations", "Regulations for the Navy Part I"), D("navy-2", "regulations", "Regulations for the Navy Part II"),
        D("tr-2021", "act", "The Tribunals Reforms Act, 2021"), D("tr-2026", "act", "The Tribunals Reforms Act, 2026"), D("crpc", "act", "The Code of Criminal Procedure 1973"), D("bns", "act", "The Bharatiya Nyaya Sanhita, 2023"), D("ipc", "act", "The Indian Penal Code", number: "45 of 1860")]);

    static InstrumentNames.Reading Read(string q)
    {
        var m = System.Text.RegularExpressions.Regex.Match(q, @"(?i)\b(?:rule|section|regulation|paragraph|para)\s\d+");
        return Names.Beside(q, [(m.Index, m.Index + m.Length)])[0];
    }

    [Theory]
    [InlineData("What does rule 5 of the Entitlement Rules 2008 say?", "ent-2008")]
    [InlineData("What does rule 5 of the Entitlement Rules 2023 say?", "ent-2023")]
    [InlineData("rule 5 of the Armed Forces Tribunal (Practice) Rules 2009", "aft-practice")]
    [InlineData("rule 5 of the AFT Practice Rules, 2009", "aft-practice")]
    [InlineData("Explain rule 5 of the Armed Forces Tribunal (Procedure) Rules 2008 and when it applies.", "aft-procedure")]
    [InlineData("paragraph 5 of the Defence Service Regulations", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("DSR para 333", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("What does regulation 333 of DSR Volume I say?", "regulations-army-1987-vol-1")]
    [InlineData("para 700 of the Regulations for the Army, Vol. II", "regulations-army-1987-vol-2")]
    [InlineData("paragraph 5 of the Regulations for the Army 1987", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("paragraph 900 of the Regulations for the Navy", "navy-1 navy-2")]
    [InlineData("regulation 82 of the Pension Regulations for the Army Part II 2008", "pension-2")]
    [InlineData("Army Rules 1954 rule 22", "army-rules")]
    [InlineData("what does rule 22 of army rules say about the hearing", "army-rules")]
    [InlineData("section 39 of the Army Act 1950 after overstaying leave", "army-act")]
    [InlineData("section 3 of the Tribunals Reforms Act 2021", "tr-2021")]
    [InlineData("He was tried under section 39 of the Army Act 1950 on 3 March 2025.", "army-act")]
    [InlineData("Punishment under section 80 of the Army Act in 2026 was set aside.", "army-act")]
    [InlineData("Can he appeal under section 80 of the Army Act 1950 in 2026?", "army-act")]
    [InlineData("charged under rule 22 of the Army Rules on 12.04.2024", "army-rules")]
    [InlineData("rule 22 of the Army Rules 1954 since January 2026", "army-rules")]
    [InlineData("Under rule 22 of the Army Rules 1954 on Monday, 7 October 2024, he was marched up.", "army-rules")]
    [InlineData("para 333 of DSR by 1st June 2025", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("rule 22 of the Army Rules after 2020 and before 2024", "army-rules")]
    [InlineData("section 45 of the Code of Criminal Procedure", "crpc")]
    [InlineData("section 103 of the BNS", "bns")]
    [InlineData("section 304 of the Indian Penal Code 1860", "ipc")]
    [InlineData("section 304 of the IPC", "ipc")]
    [InlineData("section 5 of the Army (Amendment) Act 1992", "army-amend")]
    [InlineData("rule 9 of the Disposal of Private Property Rules", "property")]
    [InlineData("Volume II of DSR para 700", "regulations-army-1987-vol-2")]
    [InlineData("Vol. I, DSR para 333", "regulations-army-1987-vol-1")]
    [InlineData("the 2008 Entitlement Rules rule 5", "ent-2008")]
    [InlineData("On 3 March 2025 Army Act section 39 was invoked", "army-act")]
    [InlineData("In 2026 Army Rules rule 22 was amended", "army-rules")]
    [InlineData("As part of Army Rules rule 22", "army-rules")]
    [InlineData("What does Army Rules rule 22 say?", "army-rules")]
    [InlineData("disability pension Army Rules rule 22", "army-rules")]
    [InlineData("Charge Sheet, Army Rules rule 22", "army-rules")]
    [InlineData("Explain Army Rules 1954 rule 22", "army-rules")]
    public void AShortNameIsReadFromTheTitlesHeld(string question, string docs)
    {
        var m = Read(question);
        Assert.Equal(InstrumentNames.Fit.Held, m.Fit); Assert.Equal(docs.Split(' '), m.Docs.Select(d => d.DocId));
    }

    [Theory]
    [InlineData("What does regulation 82 of the Pension Regulations for the Army Part I 2008 say?", "pension-2")]
    [InlineData("regulation 5 of the Pension Regulations for the Army 1961", "pension-2")]
    [InlineData("section 5 of the Army Act 1992", "army-act")]
    [InlineData("rule 5 of the Army Rules 1953", "army-rules")]
    [InlineData("section 39 of the Army Act 1911 on 3 March 2025", "army-act")]
    [InlineData("para 5 of the Regulations for the Army Volume III", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("Volume III of DSR para 333", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("Volume III, DSR para 333", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("the 1953 Army Rules rule 22", "army-rules")]
    [InlineData("Part I of the Pension Regulations for the Army regulation 82", "pension-2")]
    public void AnotherYearPartOrVolumeIsNotTheOneNamed(string question, string held)
    {
        var m = Read(question);
        Assert.Equal(InstrumentNames.Fit.Differs, m.Fit); Assert.Equal(held.Split(' '), m.Docs.Select(d => d.DocId));
    }

    [Theory]
    [InlineData("rule 5 of the Entitlement Rules")]
    [InlineData("section 3 of the Tribunals Reforms Act")]
    [InlineData("rule 5 of the Armed Forces Tribunal Rules")]
    public void ANameThatFitsSeveralIsNotGuessed(string question) => Assert.Equal(InstrumentNames.Fit.Several, Read(question).Fit);

    [Theory]
    [InlineData("section 5 of the Synthetic Matters Act 1931", "Synthetic Matters Act 1931")]
    [InlineData("What does section 45 say?", "")]
    [InlineData("rule 5 of fairness", "")]
    [InlineData("section 39 for overstaying leave. The Army Act 1950 is held.", "")]
    public void AnUnknownNameIsReportedAndNoNameIsLeftAlone(string question, string phrase)
    {
        var m = Read(question);
        Assert.Equal(InstrumentNames.Fit.None, m.Fit); Assert.Equal(phrase, m.Phrase);
    }

    [Theory]      // another instrument: never quoted as the held one
    [InlineData("Foreign Army Act 1950 section 39", "Foreign Army Act 1950")]
    [InlineData("What does Foreign Army Act 1950 section 39 say?", "Foreign Army Act 1950")]
    [InlineData("foreign army act 1950 section 39", "foreign army act 1950")]
    [InlineData("section 39 of the Foreign Army Act 1950", "Foreign Army Act 1950")]
    [InlineData("What does section 39 of the Army Act of Pakistan say?", "Army Act of Pakistan")]
    [InlineData("section 39 of the Army Act (Pakistan)", "Army Act (Pakistan)")]
    [InlineData("section 39 of the Army Act, Pakistan", "Army Act, Pakistan")]
    [InlineData("pakistan army act section 39", "pakistan army act")]
    [InlineData("section 39 of the Army Act of Bangladesh 1952", "Army Act of Bangladesh")]
    [InlineData("rule 22 of the Army Rules of Nepal 1954", "Army Rules of Nepal")]
    [InlineData("section 40 of the UK Army Act", "UK Army Act")]
    [InlineData("section 304 of the Penal Code of Pakistan", "Penal Code of Pakistan")]
    [InlineData("rule 22 of the Territorial Army Rules", "Territorial Army Rules")]
    [InlineData("rule 10 of the Army Act (Leave) Rules", "Army Act (Leave) Rules")]
    [InlineData("rule 7 of the Navy Act Rules", "Navy Act Rules")]
    [InlineData("para 349 of the Defence Service Regulations for the Navy", "Defence Service Regulations for the Navy")]
    [InlineData("DSR for the Air Force para 349", "DSR for the Air Force")]
    public void WordsThatMakeItAnotherInstrumentAreNotDropped(string question, string phrase)
    {
        var m = Read(question);
        Assert.Contains(m.Fit, new[] { InstrumentNames.Fit.Other, InstrumentNames.Fit.None }); Assert.Equal(phrase, m.Phrase);
    }

    [Theory]      // held, but words around the name could belong to it: used, and said
    [InlineData("GCM Army Act section 120 time limit", "GCM Army Act", "army-act")]
    [InlineData("Need Army Act section 39 wording", "Need Army Act", "army-act")]
    [InlineData("Major Sharma Army Act section 39", "Major Sharma Army Act", "army-act")]
    [InlineData("What does Statutory Army Act 1950 section 39 say?", "Statutory Army Act 1950", "army-act")]
    [InlineData("Statutory Complaint DSR para 333", "Statutory Complaint DSR", "regulations-army-1987-vol-1 regulations-army-1987-vol-2")]
    [InlineData("section 39 of the Army Act of Uganda", "Army Act of Uganda", "army-act")]      // Codex: no list of countries is complete
    [InlineData("section 39 of the Army Act 1950 of Uganda", "Army Act 1950 of Uganda", "army-act")]
    [InlineData("What does section 39 of the Army Act (Uganda) say?", "Army Act (Uganda)", "army-act")]
    [InlineData("section 39 Army Act Uganda?", "Army Act Uganda", "army-act")]
    [InlineData("rule 22 of the Army Rules for the Assam Rifles", "Army Rules for the Assam Rifles", "army-rules")]
    public void AHeldNameWithUnexplainedWordsAroundItIsUsedAndMarked(string question, string phrase, string held)
    {
        var m = Read(question);
        Assert.Equal(InstrumentNames.Fit.Held, m.Fit); Assert.True(m.Unexplained); Assert.Equal(phrase, m.Phrase); Assert.Equal(held.Split(' '), m.Docs.Select(d => d.DocId));
    }

    [Theory]      // an older Act had this name: how it is read is said, and another year is not taken for it
    [InlineData("What does section 63 of the Indian Army Act, 1950 say?", InstrumentNames.Fit.Held, true, "Indian Army Act, 1950")]
    [InlineData("section 63 of the Indian Army Act", InstrumentNames.Fit.Held, true, "Indian Army Act")]
    [InlineData("section 63 of the Indian Army Act 1911", InstrumentNames.Fit.Differs, false, "Indian Army Act 1911")]
    [InlineData("section 304 of the Indian Penal Code 1860", InstrumentNames.Fit.Held, false, "Indian Penal Code 1860")]
    [InlineData("section 5 of the Indian Forest Act 1927", InstrumentNames.Fit.None, false, "Indian Forest Act 1927")]
    [InlineData("Indian Army Act section 63", InstrumentNames.Fit.Held, true, "Indian Army Act")]
    [InlineData("What does the Indian Army Act 1950 section 63 say?", InstrumentNames.Fit.Held, true, "Indian Army Act 1950")]
    [InlineData("Indian Army Act 1911 section 63", InstrumentNames.Fit.Differs, false, "Indian Army Act 1911")]
    [InlineData("Indian Army Rules rule 22", InstrumentNames.Fit.Held, true, "Indian Army Rules")]
    [InlineData("Indian Penal Code section 304", InstrumentNames.Fit.Held, false, "Indian Penal Code")]
    [InlineData("The Indian officer was charged under Army Act section 63", InstrumentNames.Fit.Held, false, "Army Act")]
    public void IndianBeforeAHeldNameIsReadAndSaid(string question, InstrumentNames.Fit fit, bool said, string phrase)
    {
        var m = Read(question); Assert.Equal((fit, said, phrase), (m.Fit, m.Unexplained, m.Phrase));
    }

    [Theory]      // nothing to say
    [InlineData("Sir, Army Act section 39 please", "army-act")]
    [InlineData("Charge under Army Act section 39", "army-act")]
    [InlineData("section 39 of the Army Act of India", "army-act")]
    [InlineData("section 39 of the Army Act (AWL)", "army-act")]
    [InlineData("section 39 of the Army Act in Pakistan border postings", "army-act")]
    [InlineData("Does section 39 of the Army Act apply to Sepoy Ram Singh?", "army-act")]
    [InlineData("tell us army act section 39", "army-act")]
    [InlineData("section 39 of the Army Act of Parliament", "army-act")]
    [InlineData("section 39 of the Army Act for a sepoy", "army-act")]
    [InlineData("Under section 39 of the Army Act Sepoy Ram was charged", "army-act")]
    [InlineData("My CO quoted Army Rules rule 22", "army-rules")]
    public void OrdinaryWordsAroundANameAreNotQuestioned(string question, string held)
    {
        var m = Read(question);
        Assert.Equal(InstrumentNames.Fit.Held, m.Fit); Assert.False(m.Unexplained); Assert.Equal(held, m.Docs.Single().DocId);
    }

    [Fact] public void OnlyAWholeTitleIsReadPastUnexplainedWords()
    {
        foreach (var q in new[] { "section 14 of the Central Administrative Tribunal Act", "Central Administrative Tribunal Act section 14", "rule 7 of the Punjab Entitlement Rules 2008", "Punjab Entitlement Rules 2008 rule 7" })
            Assert.Equal(InstrumentNames.Fit.None, Read(q).Fit);
    }

    [Fact] public void EachReferenceTakesItsOwnInstrumentOrItsNeighbours()
    {
        const string q = "section 38 and section 39 of the Army Act 1950 and rule 22 of the Army Rules 1954";
        var refs = System.Text.RegularExpressions.Regex.Matches(q, @"(?:section|rule) \d+").Select(m => (m.Index, m.Index + m.Length)).ToList();
        Assert.Equal(["army-act", "army-act", "army-rules"], Names.Beside(q, refs).Select(m => m.Docs.Single().DocId));
    }

    [Theory]
    [InlineData("Compare Army Act 1950", "Army Act 1950")]
    [InlineData("Foreign Army Act 1950", "Foreign Army Act 1950")]
    [InlineData("Showground Act", "Showground Act")]
    public void TheVerbOfTheRequestIsNotPartOfTheName(string name, string without) => Assert.Equal(without, InstrumentNames.WithoutVerb(name));

    [Theory]      // the body's name alone does not say which of its instruments; the year does not help
    [InlineData("rule 7 of the Air Force Rules")]
    [InlineData("rule 7 of the Air Force Rules 1969")]
    [InlineData("rule 7 of the Army and Air Force Rules 1953")]
    [InlineData("rule 7 of the Pension Rules")]
    public void AWordSharedWithOtherInstrumentsIsNotAShortName(string question)
    {
        var m = Read(question);
        Assert.Equal(InstrumentNames.Fit.None, m.Fit); Assert.Empty(m.Docs); Assert.NotEqual("", m.Phrase);
    }

    [Theory]
    [InlineData("Compare Army Act 1950 section 39 and Army Rules 1954 rule 22", "army-act army-rules")]
    [InlineData("Army Act 1950 section 39, Army Rules 1954 rule 22", "army-act army-rules")]
    [InlineData("Army Act section 39 or the Navy Act section 45", "army-act navy-act")]
    [InlineData("section 39, Army Act 1950 and rule 22, Army Rules 1954", "army-act army-rules")]
    [InlineData("section 39 Army Act 1950 rule 22 Army Rules 1954", "army-act army-rules")]
    public void ANameBeforeTheNextReferenceIsNotTheLastOnes(string q, string docs)
    {
        var refs = System.Text.RegularExpressions.Regex.Matches(q, @"(?:section|rule) \d+").Select(m => (m.Index, m.Index + m.Length)).ToList();
        Assert.Equal(docs.Split(' '), Names.Beside(q, refs).Select(m => m.Docs.Single().DocId));
    }

    [Fact] public void AReferenceWithoutAnInstrumentOfItsOwnIsMarked()
    {
        IReadOnlyList<InstrumentNames.Reading> Of(string q) => Names.Beside(q, System.Text.RegularExpressions.Regex.Matches(q, @"(?:section|rule) \d+").Select(m => (m.Index, m.Index + m.Length)).ToList());
        Assert.Equal([false, true], Of("section 45 of the Army Act 1950 and rule 22").Select(m => m.Neighbours));
        Assert.Equal([false, false], Of("section 45 of the Army Act 1950 and rule 22 of the Army Rules").Select(m => m.Neighbours));
        Assert.Equal([false], Of("Army Rules 1954 rule 22").Select(m => m.Neighbours));
    }
}
