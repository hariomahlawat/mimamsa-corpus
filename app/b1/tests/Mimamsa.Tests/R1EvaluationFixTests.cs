using Mimamsa.Core.Generation;
using Xunit;

namespace Mimamsa.Tests;

/// R1 product-evaluation corrections (register R1-D012, R1-D013).
public class R1EvaluationFixTests
{
    [Theory]
    [InlineData("Army Act 1950 as enacted, Gazette Extraordinary No.306 of 1950 (C5-ACQ-01)", "Army Act 1950 as enacted, Gazette Extraordinary No.306 of 1950")]
    [InlineData("DMA SRO 15(E) 22-05-2024, possible Army Rules amendment (C5C-008)", "DMA SRO 15(E) 22-05-2024, possible Army Rules amendment")]
    [InlineData("PR #23 archive_acq03: Adaptation of Laws (No.3) Order, 1956", "Adaptation of Laws (No.3) Order, 1956")]
    [InlineData("The Army Act, 1950", "The Army Act, 1950")]
    [InlineData("Rule 15(E) (C5) note", "Rule 15(E) (C5) note")]
    public void InternalAcquisitionLabelsAreRemovedFromDisplayTitles(string raw, string expected) =>
        Assert.Equal(expected, DocumentRecord.CleanTitle(raw));

    static DocumentRecord D(Proto p) => new()
    { DocId = p.DocId, DocType = p.DocType, IssuingAuthority = p.IssuingAuthority, CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };

    public sealed record Proto { public string DocId { get; init; } = ""; public string DocType { get; init; } = ""; public string? IssuingAuthority { get; init; } }

    [Fact]
    public void UntitledPlaceholderIsReplacedByTheNumber()
    {
        Assert.Equal("CA 4949/2013 (title not recorded)", DocumentRecord.CleanTitle("(untitled; see curation_note)", "CA 4949/2013"));
        Assert.Equal("Untitled document", DocumentRecord.CleanTitle("(untitled; see curation_note)", null));
    }

    [Fact]
    public void TribunalOrdersAreNotStatutes()
    {
        Assert.False(D(new() { DocId = "aft-guw-52", DocType = "order", IssuingAuthority = "AFT Regional Bench Guwahati" }).IsStatute);
        Assert.False(D(new() { DocId = "x-1", DocType = "order", IssuingAuthority = "Armed Forces Tribunal" }).IsStatute);
        Assert.True(D(new() { DocId = "xorder-mod-1", DocType = "order", IssuingAuthority = "Ministry of Defence" }).IsStatute);
        Assert.True(D(new() { DocId = "rules-army-1954", DocType = "rules" }).IsStatute);
    }
}
