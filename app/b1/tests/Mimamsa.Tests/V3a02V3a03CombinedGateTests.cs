using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

/// V3A-02 + V3A-03 merged: one quotation gate. Quotation is offered only when the derivative permits it AND the copy is
/// not known to be incomplete at source AND the derivative is bound; every refusal names its reason. No database.
public class V3a02V3a03CombinedGateTests
{
    static DocumentRecord Doc(string? completeness, string? binding, bool producerFlag, bool derived = true) => new()
    {
        DocId = "x", DocType = "judgment", CopySha = new string('a', 64), Provenance = new JsonObject(), StatusAxes = new JsonObject(),
        Restriction = new JsonObject(), FieldOrigin = new JsonObject(), Completeness = completeness,
        DerivativeId = derived ? "x@p/1" : null, DerivativeTextSha = derived ? new string('b', 64) : null,
        DerivativeQuotingPermitted = producerFlag, TextBinding = derived ? binding : null,
        // R2-B1: a G06-bound copy is C16-governed; its identity signals must exist and permit (here they do, so the
        // binding and completeness decisions below are what these cases exercise)
        IdentityQuoting = derived && binding == "G06_BOUND" ? SourceCompleteness.IdentityPermitted : null,
        IdentityCompleteness = derived && binding == "G06_BOUND" ? completeness : null,
    };

    static void AssertGate(DocumentRecord d, bool quotable, string? refusal)
    {
        Assert.Equal(quotable, d.QuotingPermitted);
        Assert.Equal(d.QuotingPermitted, d.QuotableText);      // the V3A-02 name is the same decision
        Assert.Equal(refusal, d.QuoteRefusal);
        Assert.Equal(quotable, d.QuoteRefusal is null);        // every refusal has a reason; no reason without a refusal
        var proj = JsonSerializer.SerializeToNode(Api.DerivativeProjection(d))!;
        Assert.Equal(quotable, proj["quoting_permitted"]!.GetValue<bool>());
        Assert.Equal(refusal, proj["quote_refusal"]?.GetValue<string>());
    }

    [Fact]
    public void AnIncompleteButBoundCopyIsRefused()
    {
        var d = Doc("TRUNCATED_AT_SOURCE", "G06_BOUND", producerFlag: true);
        Assert.True(d.DerivativeBound);
        AssertGate(d, false, SourceCompleteness.RefusalIncomplete);
        Assert.Equal(SourceCompleteness.QuoteNotice, SourceCompleteness.QuoteRefusalNotice(d));
        Assert.False(d.WholeWorkInferencePermitted);
    }

    [Theory]
    [InlineData("UNBOUND")]
    [InlineData(null)]
    [InlineData("SOMETHING_ELSE")]
    public void ACompleteButUnboundCopyWithDerivedTextIsRefused(string? binding)
    {
        var d = Doc("COMPLETE", binding, producerFlag: true);
        Assert.False(d.SourceIncomplete);
        Assert.False(d.DerivativeBound);
        AssertGate(d, false, SourceCompleteness.RefusalUnbound);
        Assert.Equal(SourceCompleteness.UnboundQuoteNotice, SourceCompleteness.QuoteRefusalNotice(d));
        Assert.True(d.WholeWorkInferencePermitted);            // binding governs quotation, not whole-work inference
    }

    [Theory]
    [InlineData("G06_BOUND")]
    [InlineData("NOT_C16_GOVERNED")]
    public void ACompleteBoundPermittedCopyIsAllowed(string binding)
    {
        var d = Doc("COMPLETE", binding, producerFlag: true);
        AssertGate(d, true, null);
        Assert.Null(SourceCompleteness.QuoteRefusalNotice(d));
    }

    [Fact]
    public void ABoundCompleteOcrCopyIsRefusedAsOcr() =>
        AssertGate(Doc("COMPLETE", "G06_BOUND", producerFlag: false), false, SourceCompleteness.RefusalOcr);

    [Fact]
    public void IncompletenessTakesPrecedenceOverEveryOtherReason() =>
        AssertGate(Doc("TRUNCATED_AT_SOURCE", "UNBOUND", producerFlag: false), false, SourceCompleteness.RefusalIncomplete);
}
