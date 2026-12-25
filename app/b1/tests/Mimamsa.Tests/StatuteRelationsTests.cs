using Mimamsa.Core.Generation;
using Mimamsa.Core.Statutes;

namespace Mimamsa.Tests;

/// C14 S3: correspondence derivation (F03), text reliability (F07) and the instrument catalogue (F11).
/// The pairs are read from the record made from the ruled columns of the held comparison tables.
public class StatuteRelationsTests
{
    static IReadOnlyList<CorrespondenceEdge> Table(string name) => Correspondence.Recorded.Single(r => r.Key.Doc == "ref-bprd-comparison-" + name).Value;
    static string Olds(string table, string sec) => string.Join(",", Table(table).Where(e => e.NewSection == sec).SelectMany(e => e.OldBases));

    /// Rows the earlier reader set against the wrong old section, or called new because their comment begins with "New".
    [Theory]
    [InlineData("bnss-crpc", "35", "41,41A")]      // arrest without warrant
    [InlineData("bnss-crpc", "42", "45")]          // members of the Armed Forces
    [InlineData("bnss-crpc", "24", "30")]          // "New proviso is added"
    [InlineData("bnss-crpc", "20", "25A")]
    [InlineData("bns-ipc", "103(1)", "302")]
    [InlineData("bns-ipc", "181", "233,234,235,256,257,489D")]
    [InlineData("bns-ipc", "178", "230,231,232,246,247,248,249,255,489A")]   // "230 to 232, 246 to 249, …" written out
    [InlineData("bns-ipc", "177", "171I")]         // printed "171-I"
    [InlineData("bsa-iea", "63", "65B")]
    [InlineData("bsa-iea", "2(1)(a)", "3")]        // "3, para 1" is section 3
    public void ASectionStandsAgainstTheOldOnePrintedInItsRow(string table, string sec, string olds) => Assert.Equal(olds, Olds(table, sec));

    [Fact]
    public void EverySectionOfTheNewCodesHasItsRowsInOrder()
    {
        foreach (var t in Correspondence.KnownTables)
        {
            var bases = Correspondence.Recorded.Single(r => r.Key.Doc == t.DocId).Value.Select(e => int.Parse(e.NewBase)).ToList();
            Assert.Equal(Enumerable.Range(1, t.NewMax), bases.Distinct());
            Assert.Equal(bases.Order(), bases);
        }
    }

    [Fact]
    public void NewIsSaidOnlyWhereTheOldColumnSaysSo()
    {
        foreach (var e in Correspondence.Recorded.Values.SelectMany(x => x))
        {
            var old = e.RowText.Split(" | ")[2];
            Assert.Equal(old.StartsWith("new", StringComparison.OrdinalIgnoreCase), e.NewProvision);
            Assert.Equal(e.OldSection is not null, e.OldBases.Count > 0);
        }
        Assert.True(Table("bsa-iea").Single(e => e.NewSection == "61").NewProvision);
        var dash = Table("bns-ipc").Single(e => e.NewSection == "111");      // a dash: no old section is named, and no more than that is said
        Assert.False(dash.NewProvision);
        Assert.Null(dash.OldSection);
    }

    [Fact]
    public void AnotherCopyOfTheTableIsNotReadByThisRecord()
    {
        var k = Correspondence.Recorded.Keys.First();
        Assert.NotNull(Correspondence.Of(k.Doc, k.Copy));
        Assert.Null(Correspondence.Of(k.Doc, new string('0', 64)));
    }

    [Fact]
    public void TextQualityFlagsLegacyFontHindiOnly()
    {
        string wellFormed = string.Join(" ", Enumerable.Repeat("सेना अधिनियम धारा अपराध दंड न्यायालय", 60));
        string legacy = string.Join(" ", Enumerable.Repeat("िारा धसधिि अपराि ्यायालय सेना अधिनियम", 60));
        var ok = TextQuality.Assess(new[] { wellFormed });
        var bad = TextQuality.Assess(new[] { legacy });
        var mixed = TextQuality.Assess(new[] { legacy, string.Concat(Enumerable.Repeat("The Army Act provides for courts-martial. ", 400)) });
        var en = TextQuality.Assess(new[] { "Plain English text only." });
        Assert.Equal(("hi", TextQuality.Reliable), (ok.DetectedLanguage, ok.Reliability));
        Assert.Equal(("hi", TextQuality.Unreliable), (bad.DetectedLanguage, bad.Reliability));
        Assert.Equal(TextQuality.PartlyUnreliable, mixed.Reliability);
        Assert.Equal(("en", TextQuality.Reliable), (en.DetectedLanguage, en.Reliability));
        Assert.Equal(TextQuality.NoText, TextQuality.Assess(new[] { "   " }).Reliability);
        // too little Devanagari: not assessed, never flagged
        Assert.Equal(TextQuality.Reliable, TextQuality.Assess(new[] { "िारा धसधिि" }).Reliability);
    }

    [Fact]
    public void CatalogueTitleCaseAndCategories()
    {
        Assert.Equal("The First Schedule", InstrumentCatalog.TitleCase("THE FIRST SCHEDULE"));
        Assert.Equal("Army Rules,1954", InstrumentCatalog.TitleCase("Army Rules,1954"));
        Assert.Equal("Criminal codes (in force from 1 July 2024)", InstrumentCatalog.Category("The Bharatiya Nyaya Sanhita, 2023", "45 of 2023", "act-bns-2023"));
        Assert.Equal("Criminal codes (repealed; historical)", InstrumentCatalog.Category("The Indian Penal Code", "45 of 1860", "act-ipc-1860"));
        Assert.Equal("Armed Forces Tribunal", InstrumentCatalog.Category("Armed Forces Tribunal (Procedure) Rules, 2008", null, "rules-aft-procedure-rules-2008"));
        Assert.Equal("Navy", InstrumentCatalog.Category("Regulations for the Navy Part I", null, "regs-regulations-for-the-navy-part-i"));
        Assert.Equal("Army", InstrumentCatalog.Category("The Army and Air Force (Disposal of Private Property) Act, 1950", "40 of 1950", "act-army-af"));
        Assert.Equal("Air Force", InstrumentCatalog.Category("The Air Force Act, 1950", "45 of 1950", "act-air-force-1950"));
    }

    /// Runs against the real 290-document sample when MIMAMSA_SAMPLE_SITE is set (corpus bytes are not in git).
    [Fact]
    public void SampleRelationsWhenTheSampleSiteIsAvailable()
    {
        var site = Environment.GetEnvironmentVariable("MIMAMSA_SAMPLE_SITE");
        if (string.IsNullOrEmpty(site) || !Directory.Exists(site)) return;
        var g = TestText.Load(site);
        var r = g.Relations;
        bool Edge(string nf, string ns, string of, string os) => r.Edges.Any(e => e.NewFamily == nf && e.NewBase == ns && e.OldFamily == of && e.OldBases.Contains(os));
        Assert.True(Edge("no:45 of 2023", "103", "no:45 of 1860", "302"), "BNS 103 <- IPC 302");
        Assert.True(Edge("no:45 of 2023", "109", "no:45 of 1860", "307"), "BNS 109 <- IPC 307");
        Assert.True(Edge("no:47 of 2023", "63", "no:1 of 1872", "65B"), "BSA 63 <- IEA 65B");
        Assert.True(Edge("no:46 of 2023", "531", "no:2 of 1974", "484"), "BNSS 531 <- CrPC 484");
        Assert.False(Edge("no:45 of 2023", "103", "no:45 of 1860", "41"));
        foreach (var fam in new[] { "no:45 of 2023", "no:46 of 2023", "no:47 of 2023" })
        {
            Assert.Contains(r.Notices[fam], n => n.Kind == "repeal" && n.Evidence is not null);
            Assert.Contains(r.Notices[fam], n => n.Kind == "savings_transitional" && n.Evidence is not null);
            Assert.Contains(r.Notices[fam], n => n.Kind == "commencement_delegated" && n.Evidence is not null);
            Assert.Contains(r.Notices[fam], n => n.Kind == "commencement_notification" ? n.Evidence is not null : n.Kind == "commencement_notification_not_held" && n.Evidence is null);
        }
        foreach (var fam in new[] { "no:45 of 1860", "no:2 of 1974", "no:1 of 1872" })
            Assert.Contains(r.Notices[fam], n => n.Kind == "repealed_by" && n.Evidence is not null);
        // Codex review of PR #221: another copy of the tables gives no pairs, and takes none of the notices with it
        var other = StatuteRelations.Build(g, (_, _) => null);
        Assert.Empty(other.Edges);
        Assert.Equal(r.Notices.SelectMany(n => n.Value.Select(x => (n.Key, x.Kind, x.Text))), other.Notices.SelectMany(n => n.Value.Select(x => (n.Key, x.Kind, x.Text))));
        Assert.Equal(TextQuality.Unreliable, g.Documents["act-army-1950-hi"].TextAssessment!.Reliability);
        Assert.Equal(TextQuality.Reliable, g.Documents["act-bns-2023-alt-d163e7"].TextAssessment!.Reliability);
        Assert.Equal(TextQuality.Reliable, g.Documents["act-army-1950"].TextAssessment!.Reliability);
        var army = r.InstrumentOf("act-army-1950-hi")!;
        Assert.Equal("act-army-1950", army.PrimaryDocId);
        Assert.Contains(army.Editions, e => e.DocId == "act-army-1950-hi");
        Assert.All(r.CommanderTasks.SelectMany(t => t.Items), i => Assert.True(i.Found, $"{i.Kind} {i.Number} not found in held TOC"));
        // optional evidence for the stream report (written only when a directory is given)
        if (Environment.GetEnvironmentVariable("MIMAMSA_EVIDENCE_DIR") is { Length: > 0 } dir)
        {
            var stats = new
            {
                tables = r.TableStatus,
                edges_by_table = r.Edges.GroupBy(e => e.TableDocId).ToDictionary(g => g.Key, g => new { rows = g.Count(), new_provisions = g.Count(e => e.NewProvision), with_old_section = g.Count(e => !e.NewProvision) }),
                notices = r.Notices.ToDictionary(kv => kv.Key, kv => kv.Value.Select(n => n.Kind)),
                instruments = r.Instruments.Count, statute_documents = r.FamilyOfDoc.Count,
                text_reliability = g.Documents.Values.GroupBy(d => d.TextAssessment?.Reliability ?? "none").ToDictionary(x => x.Key, x => x.Select(d => d.DocId).OrderBy(s => s).ToList()),
            };
            Directory.CreateDirectory(dir);
            File.WriteAllText(Path.Combine(dir, "relations_stats.json"), System.Text.Json.JsonSerializer.Serialize(stats, new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
        }
    }
}
