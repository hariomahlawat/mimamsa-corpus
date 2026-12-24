// Contract 2.2: an installed site checks the quotation register, the research profile and the provision-meaning vectors against the
// generation they travel with. Synthetic generation; each fault is named, and a clean set gives no issue.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public sealed class ProductComponentsTests : IDisposable
{
    readonly string _dir = S3b.NewDir("product");
    readonly GenerationStore _g = TestText.Load(Syn.Site);   // its own copy: checking a register applies it
    readonly ProvisionIndex _units;
    readonly ProvisionUnit _unit;
    public ProductComponentsTests()
    {
        // the fixture site has no numbered provisions: a synthetic Act of eight sections is added to this copy
        var act = new DocumentRecord { DocId = "act-syn-product", DocType = "act", Title = "The Synthetic Product Act, 2026", CopySha = new string('d', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new(),
            Publication = "PUBLISHED", OriginalVerified = true, DerivativeId = "act-syn-product@p/1", DerivativeTextSha = new string('e', 64) };
        var text = string.Concat(Enumerable.Range(1, 8).Select(n => $"{n}. Heading {n}.—(1) Any person to whom section {n} applies shall answer in writing. (2) The authority shall record its reasons for case {n}.\n\n"));
        act.Pages[1] = new PageText(1, text, "pdf_text", false, null);
        act.Passages.Add(new Passage(act.DocId, "p1", 1, 0, text.Length, null, text));
        ((IDictionary<string, DocumentRecord>)_g.Documents)[act.DocId] = act;
        _units = ProvisionIndex.Build(SearchIndex.Build(_g)); _unit = _units.Units.First(u => !u.Omitted);
    }
    public void Dispose() => S3b.Delete(_dir);

    static string Sha(byte[] b) => Convert.ToHexStringLower(SHA256.HashData(b));
    JsonObject Put(string rel, byte[] b)
    {
        var p = Path.Combine(_dir, rel); Directory.CreateDirectory(Path.GetDirectoryName(p)!); File.WriteAllBytes(p, b);
        return new JsonObject { ["path"] = rel, ["sha256"] = Sha(b) };
    }
    static byte[] B(string s) => Encoding.UTF8.GetBytes(s);

    // ------------------------------------------------------------------ register
    List<string> Register(string docs, int entries, string refused = "{}", string pages = "[]")
    {
        var f = Put(ProductComponents.RegisterPath, B($$"""{"format":"mimamsa-quotation-policy/1","owner_decision":"synthetic","document_authorisations":{{docs}},"page_restrictions":{{pages}}}"""));
        return ProductComponents.VerifyRegister(_g, _dir, new JsonObject { ["files"] = new JsonArray(f), ["result_count"] = entries, ["not_applied"] = JsonNode.Parse(refused) });
    }
    static string Row(string doc, string sha) => $$"""{"doc_id":"{{doc}}","sha256":"{{sha}}","basis":"OWNER_2026-12-17_QUOTATION_BY_DEFAULT_NO_DEMONSTRATED_DEFECT","evidence":"synthetic"}""";

    [Fact]
    public void ARegisterFitsOnlyItsOwnLibraryAndItsDeclaredRefusals()
    {
        var quotable = _g.Documents.Values.First(d => d.QuotingPermitted);
        var row = Row(quotable.DocId, quotable.CopySha);
        Assert.Empty(Register($"[{row}]", 1, """{"ALREADY_QUOTABLE":1}"""));
        Assert.Contains("differ from the declared count", Assert.Single(Register($"[{row}]", 1)));
        Assert.Contains("differ from the declared count", Assert.Single(Register("[]", 0, """{"QUOTE_PERMISSION_CONFLICT":1}""")));
        Assert.Contains("not the declared number", Assert.Single(Register($"[{row}]", 2, """{"ALREADY_QUOTABLE":1}""")));
        Assert.Contains("SOURCE_COPY_DIFFERS", Assert.Single(Register($"[{Row(quotable.DocId, new string('0', 64))}]", 1)));
        Assert.Contains("NOT_IN_GENERATION", Assert.Single(Register($"[{Row("act-not-held", new string('0', 64))}]", 1)));
        var page = $$"""[{"doc_id":"{{quotable.DocId}}","sha256":"{{quotable.CopySha}}","page":9999,"reason":"TEXT_DIFFERS_FROM_PAGE_IMAGE","evidence":"synthetic"}]""";
        Assert.Contains("NO_SUCH_PAGE", Assert.Single(Register("[]", 1, pages: page)));
    }

    [Fact]
    public void ARegisterThatIsNotTheSignedFileOrNotARegisterIsRefused()
    {
        var f = Put(ProductComponents.RegisterPath, B("{}"));
        var comp = new JsonObject { ["files"] = new JsonArray(f), ["result_count"] = 0 };
        Assert.Contains("QUOTATION_POLICY_INVALID", Assert.Single(ProductComponents.VerifyRegister(_g, _dir, comp)));
        File.WriteAllText(Path.Combine(_dir, ProductComponents.RegisterPath), "{ }");
        Assert.Contains("differs from the signed inventory", Assert.Single(ProductComponents.VerifyRegister(_g, _dir, comp)));
        File.Delete(Path.Combine(_dir, ProductComponents.RegisterPath));
        Assert.Contains("is missing", Assert.Single(ProductComponents.VerifyRegister(_g, _dir, comp)));
    }

    // ------------------------------------------------------------------ profile
    string Words => string.Join(' ', _units.UnitText(_units.Units.ToList().IndexOf(_unit)).Split(' ').Take(6));
    string Remedies(string? number = null, string? quote = null) => JsonSerializer.Serialize(new
    {
        remedies = new[] { new { doc = _unit.DocId, number = number ?? _unit.Number, @object = "x", quote = quote ?? Words } },
        triggers = new Dictionary<string, object[]> { ["x"] = [new { doc = _unit.DocId, number = _unit.Number }] },
    });
    string Facts(string? doc = null) => JsonSerializer.Serialize(new Dictionary<string, object>
    {
        [doc ?? _unit.DocId] = new { doc = Array.Empty<object>(), units = new Dictionary<string, object[]> { [_unit.Number] = [new { type = "R", text = "synthetic", anchor = new { doc = _unit.DocId, number = _unit.Number, quote = Words + " …" } }] } },
    });
    List<string> Profile(string settings = """{"ClauseCap":10,"Applicability":5}""", string? facts = null, string? remedies = null, Action<JsonObject>? change = null, bool register = true, bool meaning = true, bool extra = false)
    {
        var files = new JsonArray(); var tables = new JsonObject();
        foreach (var (name, file, text) in new[] { ("FactsTable", "facts.json", facts ?? Facts()), ("RemedyTable", "remedies.json", remedies ?? Remedies()) })
        { files.Add(Put("research-profile/" + file, B(text))); tables[name] = new JsonObject { ["file"] = file, ["sha256"] = Sha(B(text)) }; }
        if (extra) files.Add(Put("research-profile/notes.txt", B("x")));
        var p = new JsonObject { ["format"] = ProductComponents.ProfileFormat, ["id"] = "syn", ["settings"] = JsonNode.Parse(settings), ["tables"] = tables,
            ["requires_set"] = new JsonArray("Mimamsa:Quotation:PolicyFile", "Mimamsa:Research:Agent:Meaning:VectorsFile") };
        change?.Invoke(p);
        files.Add(Put(ProductComponents.ProfilePath, B(p.ToJsonString())));
        return ProductComponents.VerifyProfile(_g, _units, _dir, new JsonObject { ["files"] = files }, register, meaning);
    }

    [Fact]
    public void AProfileIsClosedAndItsTablesBelongToThisLibrary()
    {
        Assert.Empty(Profile());
        Assert.Contains("CandidateLog is not a setting", Assert.Single(Profile("""{"CandidateLog":1}""")));
        Assert.Contains("QuestionMax is not a setting", Assert.Single(Profile("""{"QuestionMax":2000}""")));
        Assert.Contains("ClauseCap is outside its limits", Assert.Single(Profile("""{"ClauseCap":11}""")));
        Assert.Contains("needs a quotation register", Assert.Single(Profile(register: false)));
        Assert.Contains("needs provision-meaning vectors", Assert.Single(Profile(meaning: false)));
        Assert.Contains("notes.txt is not named", Assert.Single(Profile(extra: true)));
        Assert.Contains("1 provisions this generation does not hold", Assert.Single(Profile(remedies: Remedies(number: "9999"))));
        Assert.Contains("1 quotations are not found", Assert.Single(Profile(remedies: Remedies(quote: "words this library never prints"))));
        Assert.Contains("1 quotations are not found", Assert.Single(Profile(remedies: Remedies(quote: " … "))));
        Assert.Contains(Profile(facts: Facts("act-not-held")), i => i.Contains("1 documents this generation does not hold"));
        Assert.Contains("is not the table the profile pins", Profile(change: p => p["tables"]!["FactsTable"]!["sha256"] = new string('0', 64))[0]);
        Assert.Contains("ScopeTable is not a table a release may carry", Assert.Single(Profile(change: p => p["tables"]!["ScopeTable"] = new JsonObject { ["file"] = "facts.json", ["sha256"] = "x" })));
        Assert.Contains("unreadable", Assert.Single(Profile(facts: "{\"x\":1}")));
    }

    /// The limits a site enforces are the limits the application reads: one setting outside them is refused by both.
    [Fact]
    public void TheClosedSettingsAreThoseTheApplicationReads()
    {
        var ints = typeof(AgentExperiment).GetProperties().Where(p => p.PropertyType == typeof(int)).Select(p => p.Name).Where(n => n != "QuestionMax").Order();
        Assert.Equal(ints, ProductComponents.Settings.Keys.Order());
        foreach (var (name, (min, max)) in ProductComponents.Settings)
            foreach (var v in new[] { min - 1, max + 1 })
                Assert.Contains($"from {min} to {max}", Assert.Throws<InvalidOperationException>(() => AgentExperiment.From(k => k == AgentExperiment.Prefix + name ? v.ToString() : null, false)).Message);
        var tables = typeof(AgentExperiment).GetProperties().Where(p => p.PropertyType == typeof(string)).Select(p => p.Name);
        Assert.Empty(ProductComponents.Tables.Except(tables));
    }

    // ------------------------------------------------------------------ provision-meaning vectors
    static HashEmbedder Emb(string pooling = "cls", string? tokenizer = null) =>
        new(S3b.ModelA, pooling: pooling) { PassagePrefix = "", QueryPrefix = "", TokenizerSha256 = tokenizer ?? new string('b', 64) };
    ComponentEvidence Meaning(IPassageEmbedder? installed, Func<List<(UInt128, float[])>, List<(UInt128, float[])>>? tamper = null, IReadOnlyDictionary<string, string>? siteNotes = null,
                              Action<JsonObject>? prm = null, Action<JsonObject>? comp = null, int sample = 100_000)
    {
        var made = Emb();
        var texts = ProvisionTexts.For(_units, "", null).Texts.Distinct().ToList();
        var entries = texts.Select(t => (VectorPackVerifier.Key(S3b.ModelA, 256, t), made.EmbedOne(t, 256))).ToList();
        if (tamper is not null) entries = tamper(entries);
        var path = Path.Combine(_dir, ProductComponents.MeaningPath);
        VectorPackFile.Write(path, made.Dim, entries);
        var p = new JsonObject { ["format"] = MeaningPackParams.Format, ["model_sha256"] = S3b.ModelA, ["tokenizer_sha256"] = new string('b', 64), ["dim"] = made.Dim, ["max_tokens"] = 256,
            ["passage_prefix"] = "", ["query_prefix"] = "", ["pooling"] = "cls", ["normalised"] = true };
        prm?.Invoke(p);
        var c = new JsonObject
        {
            ["files"] = new JsonArray(new JsonObject { ["path"] = ProductComponents.MeaningPath, ["sha256"] = Sha(File.ReadAllBytes(path)) }, Put(ProductComponents.MeaningParamsPath, B(p.ToJsonString()))),
            ["model_sha256"] = S3b.ModelA, ["result_digest"] = VectorPackFile.Open(path, out _)!.ResultDigest(),
            ["source_digest"] = VectorPackVerifier.SourceDigest(S3b.ModelA, 256, texts.Select(t => VectorPackVerifier.Key(S3b.ModelA, 256, t))),
        };
        comp?.Invoke(c);
        return ProductComponents.VerifyMeaning(_units, siteNotes, _dir, c, "R-22", installed, B04Sampling.Override(VectorPackVerifier.Spot, sample, 1e-6));
    }

    [Fact]
    public void MeaningVectorsAreVerifiedAgainstTheSitesOwnTextsAndModel()
    {
        var site = Emb();
        var ok = Meaning(site, sample: 3);
        Assert.True(ok.Verified(VectorPackVerifier.Required), string.Join("; ", ok.Issues));
        Assert.Equal(3, site.Calls);   // the sample only: provision text is never embedded wholesale on a site
        Assert.Equal("NOT_RUN", Meaning(null).Checks[VectorPackVerifier.Spot]);
        Assert.False(Meaning(null).Verified(VectorPackVerifier.Required));   // words only, never assumed
        foreach (var production in new[] { false, true })
        {
            Assert.Equal("VERIFIED", ProductComponents.MeaningState(ok, true, production));
            Assert.Equal("FAILED", ProductComponents.MeaningState(Meaning(null), false, production));   // no model: never accepted, in production either (Codex, PR 192)
        }
    }

    [Fact]
    public void AModelThatCannotBeOpenedOrRunCostsTheSearchByMeaningNotTheRelease()
    {
        // the model runtime's own exception type, which Mimamsa.Core does not know (Codex, PR 195)
        var real = Assert.ThrowsAny<Exception>(() => { using var s = new Microsoft.ML.OnnxRuntime.InferenceSession(B("not a model")); });
        Assert.IsType<Microsoft.ML.OnnxRuntime.OnnxRuntimeException>(real);
        var log = new List<string>();
        Assert.Null(Mimamsa.Core.Install.InstallCli.OpenMeaningModel((_, _) => throw real, "model", S3b.ModelA, log.Add));
        Assert.Contains("OnnxRuntimeException", Assert.Single(log));
        Assert.NotNull(Mimamsa.Core.Install.InstallCli.OpenMeaningModel((_, _) => Emb(), "model", S3b.ModelA, log.Add));
        var broken = Emb(); broken.Throws = real;
        var ev = Meaning(broken);
        Assert.Equal("FAIL", ev.Checks[VectorPackVerifier.Spot]);
        Assert.False(ev.Verified(VectorPackVerifier.Required));
        Assert.Contains(ev.Issues, i => i.Contains("could not embed a sampled text"));
    }

    [Fact]
    public void MeaningVectorsOfAnotherLibraryModelOrMethodAreNotUsed()
    {
        string Bad(ComponentEvidence e) { Assert.False(e.Verified(VectorPackVerifier.Required)); return string.Join("; ", e.Issues); }
        Assert.Contains("have no vector", Bad(Meaning(Emb(), l => l.Skip(1).ToList())));
        Assert.Contains("belong to no provision text", Bad(Meaning(Emb(), l => l.Append((UInt128.MaxValue, l[0].Item2)).ToList())));
        Assert.Contains("fresh embedding", Bad(Meaning(Emb(), l => { (l[0], l[1]) = ((l[0].Item1, l[1].Item2), (l[1].Item1, l[0].Item2)); return l; })));
        Assert.Contains("(pooling)", Bad(Meaning(Emb("mean"))));
        Assert.Contains("(tokenizer)", Bad(Meaning(Emb(tokenizer: new string('c', 64)))));
        Assert.Contains("(prefixes)", Bad(Meaning(Emb(), prm: p => p["query_prefix"] = "query: ")));
        Assert.Contains("params unreadable", Bad(Meaning(Emb(), prm: p => p["format"] = "mimamsa-vector-pack-params/2.1")));
        Assert.Contains("RESULT_DIGEST", Bad(Meaning(Emb(), comp: c => c["result_digest"] = new string('0', 64))));
        Assert.Contains("signed inventory", Bad(Meaning(Emb(), comp: c => c["files"]![0]!["sha256"] = new string('0', 64))));
    }
}
