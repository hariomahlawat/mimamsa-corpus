// V3 integration item 7 scaffolding tests: the C2 research evidence-state loader and the MIML locator-only layer.
// No database, no service, no private store. Synthetic canary words only; no manual wording anywhere.
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Reasoning;
using Mimamsa.Core.Research;

namespace Mimamsa.Tests;

public class V3ResearchEvidenceStateTests
{
    static string C2(params string[] p) => Repo.P(["legal_knowledge", "audit_work", "V3-C2", .. p]);
    static byte[] Real => File.ReadAllBytes(C2("outputs", "PROVISION_EVIDENCE_STATES.v1.jsonl"));
    static string Sha(byte[] b) => ResearchEvidenceLoader.Sha256Hex(b);
    const string Canary = "zorvath quillon brambeth toxendral";   // invented words; must never be echoed
    const string CopyA = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    const string CopyB = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";

    static JsonObject FirstRecord() => JsonNode.Parse(Encoding.UTF8.GetString(Real).Split('\n')[0])!.AsObject();
    static byte[] Lines(params JsonObject[] rs) => Encoding.UTF8.GetBytes(string.Concat(rs.Select(r => r.ToJsonString() + "\n")));
    static ResearchStoreRejected Rejects(byte[] b) => Assert.Throws<ResearchStoreRejected>(() => ResearchEvidenceLoader.Load(b, Sha(b), null));

    [Fact] public void SwitchIsOffByDefaultAndOnlyLiteralTrueTurnsItOn()
    {
        Assert.False(ResearchEvidenceOptions.From(_ => null).Enabled);
        foreach (var v in new[] { "", "false", "1", "yes", "on", "tru" })
            Assert.False(ResearchEvidenceOptions.From(k => k == ResearchEvidenceOptions.EnabledKey ? v : null).Enabled);
        Assert.True(ResearchEvidenceOptions.From(k => k == ResearchEvidenceOptions.EnabledKey ? "True" : null).Enabled);
        // OFF never opens anything, even when a path is configured that does not exist.
        Assert.Null(ResearchEvidenceLoader.LoadIfEnabled(new ResearchEvidenceOptions(false, Path.Combine(Path.GetTempPath(), "absent-" + Guid.NewGuid()), null, null)));
        Assert.Throws<ResearchStoreRejected>(() => ResearchEvidenceLoader.LoadIfEnabled(new ResearchEvidenceOptions(true, "x", "not-a-sha", null)));
    }

    [Fact] public void CommittedC2OutputLoadsAndMatchesItsSummary()
    {
        var b = Real;
        var set = ResearchEvidenceLoader.Load(b, Sha(b), null);
        var summary = JsonNode.Parse(File.ReadAllText(C2("outputs", "PROVISION_EVIDENCE_STATES.v1.summary.json")))!;
        Assert.Equal(summary["provisions"]!.GetValue<int>(), set.Count);
        foreach (var (state, n) in summary["display"]!.AsObject())
            Assert.Equal(n!.GetValue<int>(), set.All.Count(s => s.DisplayState == state));
        Assert.All(set.All, s => Assert.Contains("NOT_LEGALLY_REVIEWED", s.Qualifiers));
        Assert.All(set.All, s => Assert.NotEqual(EvidenceState.ESTABLISHED, ResearchEvidenceVocabulary.Map(s.DisplayState)));
        // The 186 record-missing provisions with no issue display "not verifiable", never "no issue".
        Assert.Equal(summary["record_missing_and_no_issue_recorded"]!.GetValue<int>(),
            set.All.Count(s => s.Record == "RECORD_MISSING" && s.Issue == "NONE_RECORDED" && s.DisplayState == ResearchEvidenceVocabulary.NotVerifiable));
    }

    [Fact] public void NoDisplayStateMapsToEstablished()
    {
        foreach (var d in ResearchEvidenceVocabulary.DisplayState)
            Assert.NotEqual(EvidenceState.ESTABLISHED, ResearchEvidenceVocabulary.Map(d));
        Assert.Throws<ResearchStoreRejected>(() => ResearchEvidenceVocabulary.Map("ESTABLISHED"));
    }

    [Fact] public void PinMismatchRejectsTheWholeFile()
    {
        var b = Real;
        var e = Assert.Throws<ResearchStoreRejected>(() => ResearchEvidenceLoader.Load(b, new string('0', 64), null));
        Assert.Equal("SHA256_MISMATCH", e.Code);
    }

    [Fact] public void UnknownFieldsUnknownValuesAndBrokenInvariantsAreRejectedWithoutEchoingValues()
    {
        var smuggled = FirstRecord(); smuggled["authoritative"] = Canary;
        var e = Rejects(Lines(FirstRecord(), smuggled));
        Assert.Equal("UNKNOWN_FIELD", e.Code); Assert.DoesNotContain("zorvath", e.Message);

        var approved = FirstRecord(); approved["axes"]!["legal_review"] = "APPROVED";
        Assert.Equal("INVARIANT", Rejects(Lines(approved)).Code);

        var badEnum = FirstRecord(); badEnum["axes"]!["issue"] = Canary;
        e = Rejects(Lines(badEnum)); Assert.Equal("UNKNOWN_VALUE", e.Code); Assert.DoesNotContain("zorvath", e.Message);

        // A missing record may never display "no issue".
        var missing = FirstRecord();
        missing["axes"]!["record"] = "RECORD_MISSING";
        foreach (var k in new[] { "temporal", "issue_basis", "verification" }) missing["axes"]![k] = ResearchEvidenceVocabulary.NotVerifiable;
        missing["display"]!["qualifiers"] = new JsonArray("RECORD_MISSING_NOT_VERIFIABLE", "NOT_LEGALLY_REVIEWED");
        Assert.Equal("INVARIANT", Rejects(Lines(missing)).Code);

        var noQualifier = FirstRecord(); noQualifier["display"]!["qualifiers"] = new JsonArray();
        Assert.Equal("INVARIANT", Rejects(Lines(noQualifier)).Code);

        Assert.Equal("DUPLICATE", Rejects(Lines(FirstRecord(), FirstRecord())).Code);

        var longBasis = FirstRecord(); longBasis["axes"]!["source_authenticity"]!["basis"] = string.Join(' ', Enumerable.Repeat(Canary, 40));
        e = Rejects(Lines(longBasis)); Assert.Equal("STRING_TOO_LONG", e.Code); Assert.DoesNotContain("zorvath", e.Message);
    }

    static byte[] Binding(string fileSha, params (string id, string sha)[] b) => Encoding.UTF8.GetBytes(new JsonObject
    {
        ["schema_version"] = "research_binding.v1",
        ["evidence_states_sha256"] = fileSha,
        ["bindings"] = new JsonArray(b.Select(x => (JsonNode)new JsonObject { ["instrument_id"] = x.id, ["copy_sha256"] = x.sha }).ToArray()),
    }.ToJsonString());

    [Fact] public void RecordsSurfaceOnlyWhenBoundToTheVisibleServedCopy()
    {
        var b = Real; var sha = Sha(b);
        var unbound = ResearchEvidenceLoader.Load(b, sha, null);
        var v = unbound.Lookup("act-army-1950", "s.1", _ => CopyA)!;
        Assert.Equal(ResearchBinding.NO_BINDING, v.Binding); Assert.Null(v.State);

        var bound = ResearchEvidenceLoader.Load(b, sha, Binding(sha, ("act-army-1950", CopyA)));
        v = bound.Lookup("act-army-1950", "s.1", _ => CopyA)!;
        Assert.Equal(ResearchBinding.BOUND, v.Binding); Assert.NotNull(v.State);
        Assert.Equal(ResearchEvidenceView.AuthorityMarker, v.Authority);
        Assert.NotEqual(EvidenceState.ESTABLISHED, v.MappedState);

        v = bound.Lookup("act-army-1950", "s.1", _ => CopyB)!;               // a different served copy
        Assert.Equal(ResearchBinding.COPY_MISMATCH, v.Binding); Assert.Null(v.State);

        Assert.Null(bound.Lookup("act-army-1950", "s.1", _ => null));        // withdrawn / restricted / unpublished: nothing at all
        Assert.Null(bound.Lookup("act-army-1950", "s.99999", _ => CopyA));

        Assert.Equal("BINDING_FOR_OTHER_FILE",
            Assert.Throws<ResearchStoreRejected>(() => ResearchEvidenceLoader.Load(b, sha, Binding(new string('c', 64), ("act-army-1950", CopyA)))).Code);
        Assert.Equal("BINDING_SHA",
            Assert.Throws<ResearchStoreRejected>(() => ResearchEvidenceLoader.Load(b, sha, Binding(sha, ("act-army-1950", "ABC")))).Code);
    }
}

public class V3MimlLocatorTests
{
    static string C4(string f) => Repo.P("legal_knowledge", "audit_work", "V3-C4", f);
    const string Canary = "zorvath quillon brambeth toxendral maffick ulverine";   // invented words; must never be echoed
    static readonly string[] Wordingish = ["text", "snippet", "quote", "excerpt", "content", "wording", "passage", "heading", "body", "filename", "title", "label_text"];

    static JsonArray Records() => JsonNode.Parse(File.ReadAllText(C4("MIML_RENDITION_RECORDS.json")))!.AsArray();
    static byte[] B(JsonNode n) => Encoding.UTF8.GetBytes(n.ToJsonString());

    [Fact] public void LocatorDtoHasExactlyTheAllowlistedFieldsAndNoTextField()
    {
        var props = typeof(MimlLocator).GetProperties().Select(p => p.Name).OrderBy(x => x, StringComparer.Ordinal).ToArray();
        Assert.Equal(new[] { "DerivedSha256", "DocumentAuthority", "Format", "Lines", "MaySupportStatementOfLaw", "Pages", "PublicationMode", "RenditionId", "SourceSha256", "WorkId" }, props);
        var unit = typeof(MimlUnitLocator).GetProperties().Select(p => p.Name).OrderBy(x => x, StringComparer.Ordinal).ToArray();
        Assert.Equal(new[] { "Locator", "OccurrenceTextSha256", "RenditionId" }, unit);
        foreach (var t in new[] { typeof(MimlLocator), typeof(MimlUnitLocator) })
            foreach (var p in t.GetProperties())
                Assert.DoesNotContain(Wordingish, w => p.Name.Equals(w, StringComparison.OrdinalIgnoreCase)
                    || (p.Name.Contains(w, StringComparison.OrdinalIgnoreCase) && !p.Name.EndsWith("Sha256", StringComparison.Ordinal)));
    }

    [Fact] public void CommittedRenditionRecordsLoadAsLocatorOnlyUnverifiedManuals()
    {
        foreach (var f in new[] { "MIML_RENDITION_RECORDS.json", "MIML_ADMITTED_RENDITION_RECORDS.json" })
        {
            var locs = MimlLocatorLoader.Load(File.ReadAllBytes(C4(f)));
            Assert.Equal(8, locs.Count);
            Assert.All(locs, l =>
            {
                Assert.Equal("LOCATOR_ONLY", l.PublicationMode);
                Assert.Equal("UNVERIFIED_MANUAL", l.DocumentAuthority);
                Assert.False(l.MaySupportStatementOfLaw);
                Assert.EndsWith(l.SourceSha256[..12], l.RenditionId);
            });
            // The serialised DTO carries only the allowlisted keys.
            var json = JsonSerializer.Serialize(locs[0]);
            var keys = JsonNode.Parse(json)!.AsObject().Select(kv => kv.Key).OrderBy(x => x, StringComparer.Ordinal);
            Assert.Equal(new[] { "DerivedSha256", "DocumentAuthority", "Format", "Lines", "MaySupportStatementOfLaw", "Pages", "PublicationMode", "RenditionId", "SourceSha256", "WorkId" }, keys);
        }
    }

    [Fact] public void WordingShapedFieldsAndLongStringsAreRefusedWithoutEchoingThem()
    {
        foreach (var (path, key) in new[] { ("", "text"), ("", "snippet"), ("derived", "excerpt_60"), ("access", "page_content"), ("", "passage_text") })
        {
            var a = Records();
            var target = path == "" ? a[0]!.AsObject() : a[0]![path] as JsonObject ?? (JsonObject)(a[0]![path] = new JsonObject());
            target[key] = Canary;
            var e = Assert.Throws<MimlRecordRefused>(() => MimlLocatorLoader.Load(B(a)));
            Assert.Equal("WORDING_FIELD", e.Code);
            Assert.DoesNotContain("zorvath", e.Message);
        }
        var l = Records(); l[1]!["access"]!["evidence_ref"] = string.Join(' ', Enumerable.Repeat(Canary, 10));
        var ex = Assert.Throws<MimlRecordRefused>(() => MimlLocatorLoader.Load(B(l)));
        Assert.Equal("STRING_TOO_LONG", ex.Code); Assert.DoesNotContain("zorvath", ex.Message);
    }

    [Fact] public void RaisedAuthorityOrUndecidedTextPublicationIsRefused()
    {
        var a = Records(); a[0]!["authority"]!["document_authority"] = "GOVERNMENT_ISSUED_MANUAL";
        Assert.Equal("AUTHORITY_RAISED", Assert.Throws<MimlRecordRefused>(() => MimlLocatorLoader.Load(B(a))).Code);
        a = Records(); a[0]!["authority"]!["may_support_statement_of_law"] = true;
        Assert.Equal("AUTHORITY_RAISED", Assert.Throws<MimlRecordRefused>(() => MimlLocatorLoader.Load(B(a))).Code);
        a = Records(); a[0]!["publication"]!["mode"] = "TEXT_ALL_USERS";
        Assert.Equal("PUBLICATION_WITHOUT_DECISION", Assert.Throws<MimlRecordRefused>(() => MimlLocatorLoader.Load(B(a))).Code);
        a = Records(); a[0]!["publication"]!["mode"] = "CURRENT";
        Assert.Equal("PUBLICATION", Assert.Throws<MimlRecordRefused>(() => MimlLocatorLoader.Load(B(a))).Code);
    }

    [Fact] public void GateMatchesTheSharedTruthTableOfMayReadText()
    {
        var doc = JsonNode.Parse(File.ReadAllText(Repo.P("app", "b1", "tests", "Mimamsa.Tests", "fixtures", "v3_research", "miml_access_matrix.v1.json")))!;
        var rows = doc["rows"]!.AsArray();
        Assert.Equal(2 * 3 * 4, rows.Count);
        foreach (var r in rows)
        {
            var role = Enum.Parse<MimlRole>(r!["role"]!.GetValue<string>());
            var purpose = Enum.Parse<MimlPurpose>(r["purpose"]!.GetValue<string>());
            var pub = r["publication"]!.GetValue<string>();
            Assert.Equal((r["allowed"]!.GetValue<bool>(), r["reason"]!.GetValue<string>()), MimlTextGate.Decide(role, purpose, pub));
            if (pub == "LOCATOR_ONLY" && purpose != MimlPurpose.LOCAL_BUILD) Assert.False(MimlTextGate.Decide(role, purpose, pub).Allowed);
            Assert.False(MimlTextGate.ServingDecision(role, purpose, pub).Allowed);   // the serving process has no text path
        }
        Assert.Equal((false, "UNKNOWN_PUBLICATION"), MimlTextGate.Decide(MimlRole.ADMIN, MimlPurpose.DISPLAY, "current"));
    }

    [Fact] public void ExactlyTwoRolesMapAndNothingElse()
    {
        Assert.Equal(MimlRole.ADMIN, MimlTextGate.RoleOf("Admin"));
        Assert.Equal(MimlRole.USER, MimlTextGate.RoleOf("User"));
        foreach (var r in new[] { "admin", "ADMIN", "JAG", "LegalReviewer", "", "Guest" }) Assert.Null(MimlTextGate.RoleOf(r));
        Assert.Equal(2, Enum.GetValues<MimlRole>().Length);
    }

    [Fact] public void UnitLocatorsCannotCarryASentence()
    {
        Assert.Equal("p12:L40-L44", MimlUnitLocator.Create("mml-rend-3a2e3a4f7066", "p12:L40-L44", null).Locator);
        Assert.Throws<MimlRecordRefused>(() => MimlUnitLocator.Create("mml-rend-3a2e3a4f7066", Canary, null));
        Assert.Throws<MimlRecordRefused>(() => MimlUnitLocator.Create("mml-rend-3a2e3a4f7066", new string('a', 65), null));
        Assert.Throws<MimlRecordRefused>(() => MimlUnitLocator.Create("other-id", "p1", null));
        Assert.Throws<MimlRecordRefused>(() => MimlUnitLocator.Create("mml-rend-3a2e3a4f7066", "p1", "XYZ"));
    }

    [Fact] public void SwitchIsOffByDefault()
    {
        Assert.False(MimlLocatorOptions.From(_ => null).Enabled);
        Assert.Null(MimlLocatorLoader.LoadIfEnabled(new MimlLocatorOptions(false, Path.Combine(Path.GetTempPath(), "absent-" + Guid.NewGuid()))));
    }
}

public class V3ResearchNotWiredTests
{
    /// Scaffolding only: nothing in the web host references the research/MIML namespace, so default serving is
    /// unchanged. Wiring it in is a separate, reviewed step (design §9) and must update this test deliberately.
    [Fact] public void WebHostDoesNotReferenceTheResearchNamespace()
    {
        var web = Repo.P("app", "b1", "src", "Mimamsa.Web");
        foreach (var f in Directory.EnumerateFiles(web, "*.cs", SearchOption.AllDirectories)
                     .Where(f => !f.Contains(Path.DirectorySeparatorChar + "obj" + Path.DirectorySeparatorChar) && !f.Contains(Path.DirectorySeparatorChar + "bin" + Path.DirectorySeparatorChar)))
        {
            var s = File.ReadAllText(f);
            Assert.DoesNotContain("Mimamsa.Core.Research", s);
            Assert.DoesNotContain("MimlLocator", s);
            Assert.DoesNotContain("ResearchEvidence", s);
        }
    }
}
