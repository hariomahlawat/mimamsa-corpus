using System.Net;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Reasoning;

namespace Mimamsa.Tests;

/// V3A-03: a copy incomplete at source (SYN J-REJECT-SHORT, completeness TRUNCATED_AT_SOURCE, derivative
/// quoting_permitted true) is served for discovery only. Core decisions and copy links (no database).
public class V3a03IncompleteSourceCoreTests
{
    const string Truncated = "syn-j-reject-short", Complete = "syn-j-reject";

    [Fact]
    public void TruncatedCopyIsNotQuotableAlthoughItsDerivativeSaysItIs()
    {
        var t = Syn.Gen.Documents[Truncated];
        Assert.Equal("TRUNCATED_AT_SOURCE", t.Completeness);
        Assert.True(t.DerivativeQuotingPermitted);            // the adverse input: the derivative record permits quoting
        Assert.True(t.SourceIncomplete);
        Assert.False(t.QuotingPermitted);
        Assert.False(t.WholeWorkInferencePermitted);
        Assert.Equal(SourceCompleteness.RefusalIncomplete, t.QuoteRefusal);
        Assert.Equal(SourceCompleteness.IncompleteState, SourceCompleteness.State(t));
        Assert.NotEmpty(t.Passages);                          // still searchable and openable (discovery)
    }

    [Fact]
    public void CompleteCopyKeepsQuotationAndInference()
    {
        var c = Syn.Gen.Documents[Complete];
        Assert.Equal("COMPLETE", c.Completeness);
        Assert.False(c.SourceIncomplete);
        Assert.True(c.QuotingPermitted);
        Assert.True(c.WholeWorkInferencePermitted);
        Assert.Null(c.QuoteRefusal);
        Assert.Empty(c.CompleteCopies);
    }

    [Fact]
    public void OcrRefusalIsReportedSeparatelyFromIncompleteness()
    {
        var ocr = Syn.Gen.Documents.Values.First(d => !d.DerivativeQuotingPermitted && !d.SourceIncomplete);
        Assert.False(ocr.QuotingPermitted);
        Assert.True(ocr.WholeWorkInferencePermitted);
        Assert.Equal(SourceCompleteness.RefusalOcr, ocr.QuoteRefusal);
    }

    [Theory]
    [InlineData("TRUNCATED_AT_SOURCE", "BYTE_VERIFIED", true)]
    [InlineData("UNOPENABLE", "BYTE_VERIFIED", true)]
    [InlineData("SOMETHING_NEW", "BYTE_VERIFIED", true)]      // an unrecognised completeness value fails closed
    [InlineData("NOT_CHECKED", "TRUNCATED_AT_SOURCE", true)]  // the integrity axis alone is enough
    [InlineData("COMPLETE", "MISMATCH", true)]
    [InlineData("NOT_CHECKED", "BYTE_VERIFIED", false)]
    [InlineData("COMPLETE", "BYTE_VERIFIED", false)]
    [InlineData(null, null, false)]
    public void IncompletenessRule(string? completeness, string? integrity, bool incomplete) =>
        Assert.Equal(incomplete, SourceCompleteness.IsIncomplete(completeness, integrity));

    [Fact]
    public void CitationOfAnIncompleteCopyCarriesTheQualifier()
    {
        var t = Syn.Gen.Documents[Truncated]; var c = Syn.Gen.Documents[Complete];
        Assert.EndsWith(SourceCompleteness.CitationQualifier, SourceCompleteness.Qualify("X v. Y, p.1", t));
        Assert.Equal("X v. Y, p.1", SourceCompleteness.Qualify("X v. Y, p.1", c));
    }

    // ------------------------------------------------------------------ copy links (linked, never merged)
    static JsonObject Link(GenerationStore g, Action<JsonObject>? tweak = null)
    {
        var t = g.Documents[Truncated]; var c = g.Documents[Complete];
        var o = new JsonObject
        {
            ["schema_version"] = "1.0.0", ["record_kind"] = "copy_link", ["link_id"] = t.CopySha + "->" + c.CopySha,
            ["truncated_copy"] = new JsonObject { ["doc_id"] = Truncated, ["sha256"] = t.CopySha, ["bytes"] = t.CopyBytes, ["completeness"] = "TRUNCATED_AT_SOURCE", ["raw_path"] = "data/raw/syn/2021/" + t.CopySha + ".pdf" },
            ["complete_copy"] = new JsonObject { ["sha256"] = c.CopySha, ["bytes"] = c.CopyBytes, ["doc_ids"] = new JsonArray(Complete), ["raw_path"] = "data/raw/syn/2021/" + c.CopySha + ".pdf" },
            ["relation"] = "COMPLETE_COPY_OF_SAME_WORK", ["verification"] = "EXTRACTED_BYTE_AND_IDENTITY_CHECKED",
            ["evidence"] = new JsonObject
            {
                ["byte_prefix"] = true, ["truncated_sha256_recomputed"] = true, ["complete_sha256_recomputed"] = true,
                ["complete_copy_f2"] = new JsonObject { ["class"] = "COMPLETE_TAIL", ["eof_markers"] = 1, ["bytes_after_last_eof"] = 1 },
                ["identity_basis"] = new JsonArray(new JsonObject { ["doc_id"] = Complete, ["copy_tie"] = "v1_meta_sha256", ["case_number"] = "OA 410/2021",
                    ["case_number_source"] = "text", ["case_number_text_snippet"] = null, ["issue_date"] = "2021-02-11", ["date_source"] = "metadata" }),
            },
        };
        tweak?.Invoke(o);
        return o;
    }

    [Fact]
    public void AVerifiedCopyLinkNamesTheCompleteCopyAndTransfersNothing()
    {
        var g = GenerationStore.Load(Syn.Site);
        Assert.True(GenerationStore.AttachCopyLink(Link(g), g.Documents));
        var t = g.Documents[Truncated];
        var l = Assert.Single(t.CompleteCopies);
        Assert.Equal(Complete, l.TargetDocId);
        Assert.Equal(g.Documents[Complete].CopySha, l.TargetSha);
        // linked, never merged: the incomplete copy keeps its identity, text and refusals
        Assert.False(t.QuotingPermitted);
        Assert.False(t.WholeWorkInferencePermitted);
        Assert.Equal("TRUNCATED_AT_SOURCE", t.Completeness);
        Assert.Empty(g.Documents[Complete].CompleteCopies);
        Assert.True(g.Documents[Complete].QuotingPermitted);
        // the same link again is not attached twice
        Assert.False(GenerationStore.AttachCopyLink(Link(g), g.Documents));
        Assert.Single(t.CompleteCopies);
    }

    public static TheoryData<string> BadLinks => new()
    {
        "relation", "verification", "kind", "link_id", "truncated_sha", "byte_prefix", "complete_tail", "no_identity_text", "no_identity_date",
        "target_sha", "target_is_truncated", "target_not_loaded", "from_complete_copy",
    };

    [Theory]
    [MemberData(nameof(BadLinks))]
    public void ACopyLinkThatDoesNotVerifyIsRejected(string defect)
    {
        var g = GenerationStore.Load(Syn.Site);
        var c = g.Documents[Complete]; var t = g.Documents[Truncated];
        var other = g.Documents.Values.First(d => d.DocId != Complete && d.DocId != Truncated && !d.SourceIncomplete);
        var link = Link(g, o =>
        {
            var ev = o["evidence"]!.AsObject(); var basis = ev["identity_basis"]![0]!.AsObject();
            switch (defect)
            {
                case "relation": o["relation"] = "SAME_WORK_CANDIDATE"; break;
                case "verification": o["verification"] = "human_verified"; break;
                case "kind": o["record_kind"] = "relation"; break;
                case "link_id": o["link_id"] = c.CopySha + "->" + t.CopySha; break;
                case "truncated_sha": o["truncated_copy"]!["sha256"] = c.CopySha; break;
                case "byte_prefix": ev["byte_prefix"] = false; break;
                case "complete_tail": ev["complete_copy_f2"]!["class"] = "UNDETERMINED"; break;
                case "no_identity_text": basis["case_number_source"] = null; break;
                case "no_identity_date": basis["date_source"] = null; break;
                case "target_sha":
                    o["complete_copy"]!["sha256"] = other.CopySha; o["link_id"] = t.CopySha + "->" + other.CopySha; break;
                case "target_is_truncated":
                    o["complete_copy"]!["doc_ids"] = new JsonArray(Truncated); basis["doc_id"] = Truncated; break;
                case "target_not_loaded":
                    o["complete_copy"]!["doc_ids"] = new JsonArray("syn-not-held"); basis["doc_id"] = "syn-not-held"; break;
                case "from_complete_copy":
                    o["truncated_copy"]!["doc_id"] = other.DocId; o["truncated_copy"]!["sha256"] = other.CopySha; o["link_id"] = other.CopySha + "->" + c.CopySha; break;
            }
        });
        Assert.False(GenerationStore.AttachCopyLink(link, g.Documents));
        Assert.All(g.Documents.Values, d => Assert.Empty(d.CompleteCopies));
    }

    // ------------------------------------------------------------------ whole-work inference (research assessments)
    [Fact]
    public void AssessmentsRestingOnAnIncompleteCopyAreInsufficient()
    {
        var ev = new[] { new EvidenceLink(Truncated, 1, "a printed passage", "E1", "CANDIDATE", "TEST") };
        var ok = new[] { new EvidenceLink(Complete, 1, "another passage", "E2", "CANDIDATE", "TEST") };
        var a = new Assessment("conflicts", "PROV:x", new Dictionary<string, string?>(), EvidenceState.CANDIDATE,
            new[] { new Finding("printed_as_omitted", "s", EvidenceState.CANDIDATE, ev, "b"), new Finding("version_record", "s", EvidenceState.CANDIDATE, ok, "b") },
            Array.Empty<string>(), Array.Empty<string>(), "n", 0);
        bool Inc(string id) => Syn.Gen.Documents.GetValueOrDefault(id) is { SourceIncomplete: true };
        var q = EvidenceAssessor.QualifyIncompleteSources(a, Inc, new string?[] { Complete });
        Assert.Equal(EvidenceState.INSUFFICIENT_INFORMATION, q.Overall);
        Assert.Equal(EvidenceState.INSUFFICIENT_INFORMATION, q.Findings[0].State);
        Assert.Null(q.Findings[0].Evidence[0].Quote);                          // no quotation from the incomplete copy
        Assert.Contains(SourceCompleteness.InferenceBasis, q.Findings[0].Basis);
        Assert.Equal(EvidenceState.CANDIDATE, q.Findings[1].State);            // the complete copy's finding is unchanged
        Assert.Equal("another passage", q.Findings[1].Evidence[0].Quote);

        // absence-based findings on an incomplete subject copy are not evidence of absence
        var none = new Assessment("conflicts", "PROV:x", new Dictionary<string, string?>(), EvidenceState.CANDIDATE,
            new[] { new Finding("no_conflict_detected", "none", EvidenceState.CANDIDATE, Array.Empty<EvidenceLink>(), "checks") },
            Array.Empty<string>(), Array.Empty<string>(), "n", 0);
        var qs = EvidenceAssessor.QualifyIncompleteSources(none, Inc, new string?[] { Truncated });
        Assert.Equal(EvidenceState.INSUFFICIENT_INFORMATION, qs.Overall);
        Assert.Contains(EvidenceAssessor.IncompleteSubjectBlocker, qs.Blockers);
        // the same assessment on a complete subject is returned unchanged
        Assert.Same(none, EvidenceAssessor.QualifyIncompleteSources(none, Inc, new string?[] { Complete }));
    }
}

/// V3A-03 over HTTP (SYN site, disposable database): every surface that returns text, a citation, an export or an
/// inference fails closed for the incomplete copy and keeps working for the complete copy.
[Collection("service")]
public class V3a03IncompleteSourceHttpTests(ServiceFixture f)
{
    const string Truncated = "syn-j-reject-short", Complete = "syn-j-reject";

    static async Task<HttpResponseMessage> Post(HttpClient c, string csrf, string path, object body)
    {
        var m = new HttpRequestMessage(HttpMethod.Post, path) { Content = JsonContent.Create(body) };
        m.Headers.Add("X-CSRF-Token", csrf);
        return await c.SendAsync(m);
    }

    static async Task<JsonNode> J(HttpResponseMessage r) => JsonNode.Parse(await r.Content.ReadAsStringAsync())!;

    static string PassageText(string doc) => Syn.Gen.Documents[doc].Passages.First(p => p.Page == 1).Text;

    [Fact]
    public async Task SearchSnippetOfAnIncompleteCopyIsDiscoveryOnly()
    {
        var (c, _) = await f.Login("reader");
        var r = JsonNode.Parse(await c.GetStringAsync("/api/search?q=" + Uri.EscapeDataString("\"late warning always invalidates\"")))!;
        var hits = r["passages"]!.AsArray().Select(p => p!.AsObject()).ToList();
        var bad = hits.First(p => p["doc_id"]!.GetValue<string>() == Truncated);
        Assert.False(bad["quotable"]!.GetValue<bool>());
        Assert.True(bad["discovery_only"]!.GetValue<bool>());
        Assert.Equal(SourceCompleteness.Notice, bad["source_notice"]!.GetValue<string>());
        var sum = r["documents"]![Truncated]!;
        Assert.False(sum["quoting_permitted"]!.GetValue<bool>());
        Assert.Equal("INCOMPLETE_AT_SOURCE", sum["source_completeness"]!["state"]!.GetValue<string>());
        Assert.False(sum["source_completeness"]!["whole_work_inference_permitted"]!.GetValue<bool>());
        // positive: every complete copy in the same results stays quotable
        foreach (var p in hits.Where(p => p["doc_id"]!.GetValue<string>() != Truncated))
        {
            var d = Syn.Gen.Documents[p["doc_id"]!.GetValue<string>()];
            Assert.Equal(d.QuotingPermitted, p["quotable"]!.GetValue<bool>());
            Assert.False(p["discovery_only"]!.GetValue<bool>());
        }
    }

    [Fact]
    public async Task DocumentDetailAndTextProjectCompleteness()
    {
        var (c, _) = await f.Login("reader");
        var t = JsonNode.Parse(await c.GetStringAsync($"/api/documents/{Truncated}"))!;
        Assert.False(t["quoting_permitted"]!.GetValue<bool>());
        var sc = t["source_completeness"]!;
        Assert.Equal("INCOMPLETE_AT_SOURCE", sc["state"]!.GetValue<string>());
        Assert.Equal("DISCOVERY_ONLY", sc["use"]!.GetValue<string>());
        Assert.False(sc["quotation_permitted"]!.GetValue<bool>());
        Assert.False(sc["whole_work_inference_permitted"]!.GetValue<bool>());
        Assert.Equal("SOURCE_INCOMPLETE", sc["quote_refusal"]!.GetValue<string>());
        Assert.EndsWith(SourceCompleteness.CitationQualifier, t["citation"]!["legal"]!.GetValue<string>());
        Assert.Empty(t["outcomes"]!.AsArray());
        var tx = JsonNode.Parse(await c.GetStringAsync($"/api/documents/{Truncated}/text"))!;
        Assert.False(tx["derivative"]!["quoting_permitted"]!.GetValue<bool>());
        Assert.False(tx["source_completeness"]!["quotation_permitted"]!.GetValue<bool>());

        var ok = JsonNode.Parse(await c.GetStringAsync($"/api/documents/{Complete}"))!;
        Assert.True(ok["quoting_permitted"]!.GetValue<bool>());
        Assert.Equal("COMPLETE_CARRIER_BYTES", ok["source_completeness"]!["state"]!.GetValue<string>());
        Assert.True(ok["source_completeness"]!["whole_work_inference_permitted"]!.GetValue<bool>());
        Assert.DoesNotContain(SourceCompleteness.CitationQualifier, ok["citation"]!["legal"]!.GetValue<string>());
        Assert.True(JsonNode.Parse(await c.GetStringAsync($"/api/documents/{Complete}/text"))!["derivative"]!["quoting_permitted"]!.GetValue<bool>());
        // a complete copy that has candidate outcomes still shows them
        var allow = JsonNode.Parse(await c.GetStringAsync("/api/documents/syn-j-allow"))!;
        Assert.NotEmpty(allow["outcomes"]!.AsArray());
        Assert.Equal(0, allow["outcomes_withheld"]!.GetValue<int>());
    }

    [Fact]
    public async Task CitationAndCiteResolutionCarryTheRefusal()
    {
        var (c, _) = await f.Login("reader");
        var cit = JsonNode.Parse(await c.GetStringAsync($"/api/documents/{Truncated}/citation?page=1"))!;
        Assert.EndsWith(SourceCompleteness.CitationQualifier, cit["legal"]!.GetValue<string>());
        Assert.False(cit["quotation_permitted"]!.GetValue<bool>());
        Assert.Equal(SourceCompleteness.Notice, cit["completeness_note"]!.GetValue<string>());
        var sha = Syn.Gen.Documents[Truncated].CopySha[..12];
        var cite = JsonNode.Parse(await c.GetStringAsync($"/api/cite?doc={Truncated}&sha={sha}&page=1"))!;
        Assert.Equal("CITED_COPY_ELIGIBLE", cite["state"]!.GetValue<string>());
        Assert.False(cite["quotation_permitted"]!.GetValue<bool>());
        Assert.Equal("INCOMPLETE_AT_SOURCE", cite["source_completeness"]!["state"]!.GetValue<string>());

        var okc = JsonNode.Parse(await c.GetStringAsync($"/api/documents/{Complete}/citation?page=1"))!;
        Assert.DoesNotContain(SourceCompleteness.CitationQualifier, okc["legal"]!.GetValue<string>());
        Assert.True(okc["quotation_permitted"]!.GetValue<bool>());
        Assert.Null(okc["completeness_note"]);
        var oksha = Syn.Gen.Documents[Complete].CopySha[..12];
        Assert.True(JsonNode.Parse(await c.GetStringAsync($"/api/cite?doc={Complete}&sha={oksha}&page=1"))!["quotation_permitted"]!.GetValue<bool>());
    }

    [Fact]
    public async Task StudioQuoteAndExportsNeverCarryIncompleteText()
    {
        var (user, csrf) = await f.Login("reader");
        var bad = Syn.Gen.Documents[Truncated]; var good = Syn.Gen.Documents[Complete];
        var bp = bad.Passages.First(p => p.Page == 1); var gp = good.Passages.First();
        var id = (await J(await Post(user, csrf, "/api/studio/documents", new { title = "V3A-03 quotes", template = "blank" })))["id"]!.GetValue<string>();
        var r = await Post(user, csrf, $"/api/studio/documents/{id}/append", new { blocks = new object[] {
            new { type = "quote", doc_id = Truncated, copy = bad.CopySha[..12], page = 1, passage_id = bp.PassageId },
            new { type = "citation", doc_id = Truncated, copy = bad.CopySha[..12], page = 1 },
            new { type = "quote", doc_id = Complete, copy = good.CopySha[..12], page = gp.Page, passage_id = gp.PassageId } } });
        Assert.Equal(HttpStatusCode.OK, r.StatusCode);
        var blocks = (await J(r))["blocks"]!.AsArray().Select(b => b!.AsObject()).Where(b => b["origin"]?.GetValue<string>() != "template").ToList();
        var q = blocks.Single(b => b["type"]!.GetValue<string>() == "quote" && b["doc_id"]!.GetValue<string>() == Truncated);
        Assert.True(q["available"]!.GetValue<bool>());
        Assert.False(q["quote_available"]!.GetValue<bool>());
        Assert.False(q.ContainsKey("quote"));
        Assert.Equal(SourceCompleteness.QuoteNotice, q["quote_notice"]!.GetValue<string>());
        Assert.EndsWith(SourceCompleteness.CitationQualifier, q["citation"]!.GetValue<string>());
        var ci = blocks.Single(b => b["type"]!.GetValue<string>() == "citation");
        Assert.EndsWith(SourceCompleteness.CitationQualifier, ci["citation"]!.GetValue<string>());
        Assert.Equal(SourceCompleteness.Notice, ci["completeness_notice"]!.GetValue<string>());
        var gq = blocks.Single(b => b["type"]!.GetValue<string>() == "quote" && b["doc_id"]!.GetValue<string>() == Complete);
        Assert.True(gq["quote_available"]!.GetValue<bool>());
        Assert.Equal(gp.Text, gq["quote"]!.GetValue<string>());
        foreach (var fmt in new[] { "html", "md" })
        {
            var ex = await user.GetStringAsync($"/api/studio/documents/{id}/export?format={fmt}");
            if (bp.Text != gp.Text) Assert.DoesNotContain(bp.Text, ex);
            Assert.Contains(System.Net.WebUtility.HtmlEncode(SourceCompleteness.CitationQualifier.Trim()), fmt == "html" ? ex : System.Net.WebUtility.HtmlEncode(ex));
            Assert.Contains(fmt == "html" ? System.Net.WebUtility.HtmlEncode(gp.Text) : gp.Text, ex);   // the complete copy's quotation is exported
        }
    }
}
