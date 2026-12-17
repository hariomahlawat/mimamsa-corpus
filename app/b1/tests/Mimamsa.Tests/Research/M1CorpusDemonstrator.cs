// R1 M1 demonstrator: real corpus generation + real local model, headless (no web host). Runs only when
// MIMAMSA_M1_SITE (a disposable COPY of an importer site), MIMAMSA_M1_REGISTER, MIMAMSA_M1_OUT and (optionally)
// MIMAMSA_TEST_LLM_DIR are set; otherwise returns immediately. Text and index stores are built under MIMAMSA_M1_WORK.
// Writes every answer as JSON for review. Asserts only structural safety properties: every issued passage is verbatim
// page text of a visible copy at the stated offsets; abstention instead of unverified output.
using System.Diagnostics;
using System.Text.Json;
using Mimamsa.Core.Delivery;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Research;
using Mimamsa.Core.Research.Agent;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;
using Xunit;
using Xunit.Abstractions;

namespace Mimamsa.Tests.Research;

public class M1CorpusDemonstrator(ITestOutputHelper log)
{
    public static readonly string[] Questions =
    [
        "Can a soldier be dismissed by a summary court martial for overstaying leave?",
        "When is disability pension payable if the disease was not detected at the time of enrolment?",
        "Can the Armed Forces Tribunal grant relief on a claim filed after a long delay?",
        "What is the punishment for desertion under the Army Act 1950?",
        "Is a High Court writ petition maintainable against an order of the Armed Forces Tribunal?",
        "Does a court of inquiry have to give the affected officer an opportunity to cross-examine witnesses?",
    ];

    sealed class Src(GenerationStore g, Eligibility e) : IClaimEvidenceSource
    {
        public SourcePage? Page(string docId, string sha, int page)
        {
            var d = e.Visible(docId);
            if (d is null || d.CopySha != sha || !d.Pages.TryGetValue(page, out var pt)) return null;
            return new SourcePage(d.DocId, d.CopySha, page, pt.Text, true, d.QuotingPermitted && d.AccessMarking is null, d.Title ?? d.DocId, pt.LowConfidence || pt.Method == "ocr");
        }
    }

    [Fact]
    public void Real_corpus_questions_produce_verified_answers_or_abstain()
    {
        var site = Environment.GetEnvironmentVariable("MIMAMSA_M1_SITE");
        if (string.IsNullOrEmpty(site)) return;
        var work = Environment.GetEnvironmentVariable("MIMAMSA_M1_WORK")!;
        var outPath = Environment.GetEnvironmentVariable("MIMAMSA_M1_OUT")!;
        var llm = Environment.GetEnvironmentVariable("MIMAMSA_TEST_LLM_DIR");
        var sw = Stopwatch.StartNew();
        var vault = new Mimamsa.Core.Delivery.Vault(site);
        var g = GenerationStore.Load(site, vault, new TextStoreOptions { Store = "disk", Dir = Path.Combine(work, "text-store") }, s => log.WriteLine(s));
        var register = RestrictedRegister.LoadRequired(Environment.GetEnvironmentVariable("MIMAMSA_M1_REGISTER"), g.Release.RegisterSha256);
        var elig = new Eligibility(g, new ServingState(), register, vault);
        var ix = SearchIndex.Open(g, Path.Combine(work, "search-index"), new SearchIndexOptions(), s => log.WriteLine(s));
        var pixm = Environment.GetEnvironmentVariable("MIMAMSA_M1_PROVISION_LANE") == "0" ? null : ProvisionIndex.Build(ix, false);
        using var meaning = pixm is not null && Environment.GetEnvironmentVariable("MIMAMSA_M1_MEANING_DIR") is { Length: > 0 } md
            ? ProvisionMeaning.Build(pixm, new E5Embedder(md, onnxFile: "onnx/model_int8.onnx", pooling: "cls") { QueryPrefix = "", PassagePrefix = "" },
                Environment.GetEnvironmentVariable("MIMAMSA_M1_MEANING_NOTES") is { Length: > 0 } mn ? MimlNavigation.NotesByProvision(mn) : null, Environment.GetEnvironmentVariable("MIMAMSA_M1_MEANING_CACHE"), "bge-m3", log: s => log.WriteLine(s)) : null;
        var search = new SearchService(ix, d => elig.Visible(d) is null)
        {
            AgentMeaning = meaning,   // as the web host: the agent's statute lane (off with MIMAMSA_M1_PROVISION_LANE=0)
            AgentProvisions = pixm,
            // R1.1 MIML experiment arms (all default to the current shape)
            AgentMiml = Environment.GetEnvironmentVariable("MIMAMSA_M1_MIML_UNITS") is { Length: > 0 } mu ? MimlNavigation.FromPrivateUnits(mu) : null,
            AgentMimlWeight = double.TryParse(Environment.GetEnvironmentVariable("MIMAMSA_M1_MIML_WEIGHT"), System.Globalization.CultureInfo.InvariantCulture, out var mw) ? mw : 1.0,
            AgentContentsLast = Environment.GetEnvironmentVariable("MIMAMSA_M1_CONTENTS_LAST") != "0",
            AgentLaneFirst = Environment.GetEnvironmentVariable("MIMAMSA_M1_LANE_FIRST") == "1",
            AgentCodeSuccessors = Environment.GetEnvironmentVariable("MIMAMSA_M1_CURRENT_LAW") != "0",
            AgentOmittedSubject = Environment.GetEnvironmentVariable("MIMAMSA_M1_CURRENT_LAW") != "0",
            AgentPlainWords = Environment.GetEnvironmentVariable("MIMAMSA_M1_PLAIN") == "1",
            AgentHeadingNamed = Environment.GetEnvironmentVariable("MIMAMSA_M1_HEADING") == "1",
            AgentGlossary = Environment.GetEnvironmentVariable("MIMAMSA_M1_VOCAB") is { Length: > 0 } vf ? LegalGlossary.Parse(File.ReadAllText(vf)) : null,
            AgentLaneDivisor = M1Lane(0) ?? 3, AgentLaneMin = M1Lane(1) ?? 2, AgentLanePassagesPerProvision = M1Lane(2) ?? 1,
        };
        static int? M1Lane(int i) => Environment.GetEnvironmentVariable("MIMAMSA_M1_LANE") is { Length: > 0 } l ? int.Parse(l.Split('-')[i]) : null;
        // "0,1,2" answers every question once per number of reserved judgment places; repeated prompts reuse the model's reply
        var reserves = (Environment.GetEnvironmentVariable("MIMAMSA_M1_JUDGMENTS") is { Length: > 0 } rj ? rj : "0").Split(',').Select(int.Parse).ToArray();
        log.WriteLine($"arm: miml={(search.AgentMiml is null ? "off" : $"rrf w={search.AgentMimlWeight}")} contentsLast={search.AgentContentsLast} laneFirst={search.AgentLaneFirst} lane={search.AgentLaneDivisor}-{search.AgentLaneMin}-{search.AgentLanePassagesPerProvision} " +
                      $"currentLaw={search.AgentCodeSuccessors}/{search.AgentOmittedSubject} vocab={search.AgentGlossary?.GlossaryId ?? "off"} judgments={string.Join(",", reserves)}");
        log.WriteLine($"corpus loaded in {sw.ElapsedMilliseconds} ms: {ix.Docs.Count} documents, {ix.Passages.Count} passages"); sw.Restart();
        {
            var ds = ix.Docs;
            log.WriteLine($"quotation gate over {ds.Count} indexed docs: QuotingPermitted {ds.Count(d => d.QuotingPermitted)}; " +
                $"DerivativeQuotingPermitted {ds.Count(d => d.DerivativeQuotingPermitted)}; DiscoveryOnly {ds.Count(d => d.DiscoveryOnly)}; " +
                $"SourceIncomplete {ds.Count(d => d.SourceIncomplete)}; CompletenessEstablished {ds.Count(d => d.CompletenessEstablished)}; " +
                $"DerivativeBound {ds.Count(d => d.DerivativeBound)}; QuotePermissionConflict {ds.Count(d => d.QuotePermissionConflict)}; AccessMarking {ds.Count(d => d.AccessMarking is not null)}");
            foreach (var grp in ds.GroupBy(d => (d.DocType, d.QuotingPermitted)).OrderBy(x => x.Key.DocType)) log.WriteLine($"  {grp.Key.DocType} quotable={grp.Key.QuotingPermitted}: {grp.Count()}");
            foreach (var grp in ds.GroupBy(d => d.Completeness ?? "(null)").OrderByDescending(x => x.Count()).Take(8)) log.WriteLine($"  completeness {grp.Key}: {grp.Count()}");
            {   // generation documents not in the search index (removed at load, e.g. unbound text, or hidden)
                var inIx = ds.Select(d => d.DocId).ToHashSet();
                var gone = g.Documents.Values.Where(d => !inIx.Contains(d.DocId)).ToList();
                log.WriteLine($"  generation {g.Documents.Count}, not indexed {gone.Count}");
                if (Environment.GetEnvironmentVariable("MIMAMSA_M1_BUNDLE_DOCS") is { Length: > 0 } bd)
                    foreach (var line in File.ReadLines(bd))
                    {
                        var id = System.Text.Json.JsonDocument.Parse(line).RootElement.GetProperty("doc_id").GetString()!;
                        if (!g.Documents.ContainsKey(id)) log.WriteLine($"    not in generation: {id}");
                    }
                foreach (var d in gone) log.WriteLine($"    not indexed: {d.DocId} completeness={d.Completeness} hidden={elig.Visible(d.DocId) is null} binding={d.TextBinding ?? "-"}");
            }
            // why a copy recorded COMPLETE is still not quotable (each gate signal)
            foreach (var grp in ds.Where(d => d.Completeness == "COMPLETE" && !d.QuotingPermitted)
                                  .GroupBy(d => $"v1Quoting={d.DerivativeQuotingPermitted} identityQuoting={d.IdentityQuoting ?? "-"} identityCompleteness={d.IdentityCompleteness ?? "-"} established={d.CompletenessEstablished} bound={d.DerivativeBound} binding={d.TextBinding ?? "-"}")
                                  .OrderByDescending(x => x.Count()))
                log.WriteLine($"  COMPLETE but not quotable: {grp.Count()} [{grp.Key}] e.g. {grp.First().DocId}");
            if (Environment.GetEnvironmentVariable("MIMAMSA_M1_UNITS_OUT") is { Length: > 0 } uo && search.AgentProvisions is { } upx)
            {   // every provision unit as the lookup sees it, for offline retrieval experiments (held-text only, never committed)
                File.WriteAllText(uo, JsonSerializer.Serialize(upx.Units.Select((u, i) => new { id = u.Id, doc = u.DocId, title = u.DocTitle, kind = u.Kind, number = u.Number, heading = u.Heading, omitted = u.Omitted, text = upx.UnitText(i) })));
                return;
            }
            if (Environment.GetEnvironmentVariable("MIMAMSA_M1_PROBE") is { Length: > 0 } probe && search.AgentProvisions is { } pix)
                foreach (var pq in probe.Split('|'))
                    foreach (var h in pix.Lookup(pq, ix.Resolver, d => elig.Visible(d) is null, 6).Hits)
                        log.WriteLine($"  probe [{pq}] -> {h.Unit.DocId} {h.Unit.Kind} {h.Unit.Number} '{h.Unit.Heading}' tier={h.Tier} score={h.Score:0.00} omitted={h.Unit.Omitted}");
            if (Environment.GetEnvironmentVariable("MIMAMSA_M1_PROBE") is { Length: > 0 } probe2)
                foreach (var pq in probe2.Split('|'))
                    log.WriteLine($"  agent [{pq}] -> " + string.Join(" | ", search.AgentCandidates(pq, 6, _ => true).Take(6).Select(pi => $"{ix.Docs[ix.DocOf(pi)].DocId} p{ix.Passages[pi].Page}")));
            if (Environment.GetEnvironmentVariable("MIMAMSA_M1_COUNTS_ONLY") == "1") return;
        }
        using var onnx = string.IsNullOrEmpty(llm) ? null : new OnnxGenAiModel(llm);
        ILocalModel? model = onnx is null ? null : reserves.Length > 1 ? new Remembering(onnx) : onnx;
        log.WriteLine($"model {(model is null ? "none" : model.ModelId)} in {sw.ElapsedMilliseconds} ms");

        var retrieved = new List<object>();   // per planned query, in order: tells "not retrieved" from "retrieved but not selected"
        IReadOnlyList<Passage> Retrieve(string q, int k)
        {
            var r = Ranked(q, k);
            retrieved.Add(new { query = q, passages = r.Select(p => new { p.DocId, p.PassageId, p.Page, p.CharStart, p.CharEnd }) });
            return r;
        }
        List<Passage> Ranked(string q, int k)
        {
            return search.AgentCandidates(q, k, pi => ix.Docs[ix.DocOf(pi)] is var d && ((d.QuotingPermitted && d.AccessMarking is null) || Mimamsa.Web.Api.AgentDiscoveryAllowed(d)))
                         .Select(pi => ix.Passages[pi]).ToList();   // as the web layer (review B1)
        }
        AgentDoc? Doc(string id) => elig.Visible(id) is { } d && ((d.QuotingPermitted && d.AccessMarking is null) || Mimamsa.Web.Api.AgentDiscoveryAllowed(d))
            ? new AgentDoc(d.DocId, d.CopySha, d.Title, d.DocType, d.IssueDate, d.QuotingPermitted && d.AccessMarking is null, Mimamsa.Web.Api.AgentDiscoveryAllowed(d), d.IsCaseLaw) : null;
        var registry = new IssuedPackRegistry();
        var src = new Src(g, elig);
        var manual = Environment.GetEnvironmentVariable("MIMAMSA_M1_MANUAL_STORE") is { Length: > 0 } mstore ? Mimamsa.Core.Manual.ManualReader.Load(mstore, Environment.GetEnvironmentVariable("MIMAMSA_M1_MANUAL_MANIFEST")) : null;
        log.WriteLine("omitted: " + string.Join("; ", search.OmittedItems.Select(x => $"{x.How} {x.Subject} ({x.Number})")));
        log.WriteLine($"later decisions: " + string.Join("; ", g.LaterDecisions.Select(x => $"{x.Key} <- {x.Value.LaterDocId} p{x.Value.Page} '{x.Value.Printed}'")));
        // the fixed date used for ordering must be the one each held notification appoints
        foreach (var (f, c) in g.Relations.Commencements.Where(x => x.Key is "no:45 of 2023" or "no:46 of 2023" or "no:47 of 2023")) { log.WriteLine($"commencement {f}: {c.Date:yyyy-MM-dd}, excepts {string.Join(",", c.Excepted)}"); Assert.Equal(CurrentLaw.Commencement, c.Date); }
        foreach (var reserve in reserves)
        {
        string? synthReply = null;
        var agent = new ResearchAgent(Retrieve, Doc, new ClaimVerifier(src, registry), model,
                                      new AgentOptions { PrintedWords = Environment.GetEnvironmentVariable("MIMAMSA_M1_PLAIN") == "1" ? search.PrintedWordsFor : null, ModelSelects = Environment.GetEnvironmentVariable("MIMAMSA_M1_MODEL_SELECT") != "0", SynthesisEnabled = Environment.GetEnvironmentVariable("MIMAMSA_M1_SYNTHESIS") == "1", OnSynthesisReply = r => synthReply = r, MaxEvidence = int.TryParse(Environment.GetEnvironmentVariable("MIMAMSA_M1_MAX_EVIDENCE"), out var maxEv) ? maxEv : 6, ReserveJudgments = reserve, NamesProvision = search.AgentHeadingNamed ? x => search.NamedByHeading(x) is not null : null, KeepLeadProvision = Environment.GetEnvironmentVariable("MIMAMSA_M1_KEEP_LEAD") == "1" }, src);
        var results = new List<object>();
        int i = 0;
        // MIMAMSA_M1_QUESTIONS: a file with one question per line, replacing the built-in list (answer-level evaluation)
        var questions = Environment.GetEnvironmentVariable("MIMAMSA_M1_QUESTIONS") is { Length: > 0 } qf
            ? File.ReadAllLines(qf).Where(l => l.Trim().Length > 0).ToArray() : Questions;
        foreach (var q in questions)
        {
            sw.Restart(); retrieved.Clear(); synthReply = null;
            var a = agent.Ask(new RequestContext("m1-" + i, "m1-demo", "m1-session", OutputClass.ORIGINAL_SOURCE_RESEARCH), q);
            var ms = sw.ElapsedMilliseconds;
            log.WriteLine($"Q{i}: {ms} ms; evidence {a.Evidence.Count}; synthesis {a.SynthesisState}; abstained {a.Abstained}");
            if (Environment.GetEnvironmentVariable("MIMAMSA_M1_TRACE") == "1") log.WriteLine("  meant: " + string.Join(" | ", search.Meant(questions[i], null).Select(h => $"{h.Unit.DocId} {h.Unit.Number} {h.Score:0.000}")) + (search.LaneFault is { } lf ? " FAULT " + lf.GetType().Name + " " + lf.Message : ""));
            foreach (var e in a.Evidence)
            {
                var d = elig.Visible(e.DocId)!;
                Assert.Equal(e.Text, d.Pages[e.Page].Text[e.Start..e.End]);              // verbatim at the stated offsets
            }
            if (a.Abstained) Assert.Empty(a.Evidence);
            var notHeld = search.NotHeldInstruments(q);   // as the web layer's not_held (Api.Agent)
            results.Add(new { q, ms, synthesis_reply = synthReply, not_held = notHeld, editions = Mimamsa.Core.Statutes.Editions.For(q, a.Evidence.Select(e => e.DocId), g.Documents.Values.Where(d => elig.Visible(d.DocId) is not null)), editions_note = Mimamsa.Core.Statutes.EditionSet.Text,
                              code_change = Mimamsa.Core.Statutes.CodeChange.For(q, a.Evidence.Select(e => e.DocId), g.Relations, elig.Visible, d => search.ClosestIn(d, q)), also_close = search.AlsoClose(q, a.Evidence.Select(e => (e.DocId, e.Page, e.Start, e.End))).Select(u => new { u.DocId, u.Number }), service_note = search.ServiceNotStated(q, a.Evidence.Select(e => e.DocId)), weak_match = search.WeakArmyMatch(q, a.Evidence.Select(e => (e.DocId, e.Text))) ? SearchService.WeakMatchText : null, code_change_note = Mimamsa.Core.Statutes.CodeChange.Text,
                              unread_pages = Mimamsa.Core.Statutes.Editions.Unread(a.Evidence.Select(e => e.DocId).Distinct().Select(elig.Visible).OfType<DocumentRecord>()), named_elsewhere = search.NamesOutsideStatutes(q), manual_compare = Mimamsa.Web.Api.ManualCompare(search, elig.Visible, manual, q), a.Queries, a.PlannedBy, a.SelectedBy, a.Abstained, a.SynthesisState, a.Synthesis, a.SynthesisDropped,
                              evidence = a.Evidence.Select(e => new { e.Ref, e.Kind, e.DocId, e.Title, e.Page, e.Role, e.DocType, e.IssueDate, e.Text,
                                  law_status = Mimamsa.Core.Statutes.LawStatus.ForPassage(e.DocId, e.Text, g.Relations, g.Documents, g.LaterDecisions, t => search.OmittedIn(t), search.ProvisionsAt(e.DocId, e.Page, e.Start, e.End)) }),
                              a.CandidatesConsidered, a.QuotationsRejected, retrieved = retrieved.ToList(), a.Disclosures, a.TimingsMs });
            i++;
        }
        File.WriteAllText(reserves.Length == 1 ? outPath : outPath.Replace(".json", $"-j{reserve}.json"), JsonSerializer.Serialize(results, new JsonSerializerOptions { WriteIndented = true }));
        }
    }

    /// Greedy replies repeat for the same prompt, so arms that differ only after selection share one model call. A call
    /// that fails or runs over its budget is not remembered.
    sealed class Remembering(ILocalModel inner) : ILocalModel
    {
        readonly Dictionary<string, string> _seen = new(StringComparer.Ordinal);
        public string ModelId => inner.ModelId;
        string Once(string key, Func<string> call) => _seen.TryGetValue(key, out var v) ? v : _seen[key] = call();
        public string Generate(string system, string user, int max, CancellationToken ct = default) =>
            Once($"g\0{max}\0{system}\0{user}", () => inner.Generate(system, user, max, ct));
        public string GenerateWithPrefix(string system, string user, string prefix, int max, CancellationToken ct = default) =>
            Once($"p\0{max}\0{prefix}\0{system}\0{user}", () => inner.GenerateWithPrefix(system, user, prefix, max, ct));
    }
}
