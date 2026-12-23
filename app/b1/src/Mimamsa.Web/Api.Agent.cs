// R1 M2: the AI research endpoint. Mapped only when Mimamsa:Research:Agent:Enabled is "true".
//   POST /api/research/ask  {question}  → ResearchAnswer (verified verbatim passages; optional labelled synthesis)
//   GET  /api/research/agent/status     → switch, model and synthesis state
// Retrieval is the app's own search (eligibility + activation boundary). Quotation checks use the served copy now
// (VisibleDocument, BoundaryExcluded, access marking), so an excluded or withdrawn copy can never be quoted. One
// generation runs at a time (bounded memory); others wait up to the queue timeout and are then refused as busy.
using System.Text.Json.Nodes;
using Mimamsa.Core.Research;
using Mimamsa.Core.Research.Agent;

namespace Mimamsa.Web;

public sealed class ResearchAgentHost : IDisposable
{
    public const string EnabledKey = "Mimamsa:Research:Agent:Enabled";
    public const string ModelPathKey = "Mimamsa:Research:Agent:ModelPath";
    public const string SynthesisKey = "Mimamsa:Research:Agent:Synthesis";
    /// Statute lane for the agent's retrieval (provision index used by the agent only; default on when the agent is on).
    public const string ProvisionLaneKey = "Mimamsa:Research:Agent:ProvisionLane";

    /// R1.1 notices beside an answer and law-status labels on its passages.
    public const string NoticesKey = "Mimamsa:Research:Agent:Notices";
    /// R1.1 candidate retrieval for the assistant, switched on as one tested set (default off until the design is frozen):
    /// statute lane first, plain-English words, provision named by heading, leading provision kept, two judgment places, and the
    /// Manual of Military Law at half weight when the Manual reader is on. The model plans the searches and the passages stand in
    /// search order: on Fable's blind grades the model's choice was no better (33 of 50 Good against 36), and it told the
    /// passages apart on 29 of 73 questions only.
    public const string ImprovedKey = "Mimamsa:Research:Agent:Improved";
    public const double ImprovedManualWeight = 0.5;
    public const int ImprovedJudgments = 2;

    public static AgentOptions OptionsFor(bool synthesis, bool improved, Func<string, bool>? namesProvision, Func<string, IReadOnlyList<string>>? printedWords = null, int reserveJudgments = ImprovedJudgments) => improved
        ? new AgentOptions { SynthesisEnabled = synthesis, ReserveJudgments = reserveJudgments, KeepLeadProvision = true, NamesProvision = namesProvision, ModelSelects = false, PrintedWords = printedWords ?? Mimamsa.Core.Search.PlainWords.For }
        : new AgentOptions { SynthesisEnabled = synthesis };

    /// R1.1 notices beside an answer and law-status labels on its passages. Off by default until the design is accepted.
    public bool NoticesEnabled { get; }
    public bool SynthesisEnabled { get; }
    /// R1.1 retrieval experiment settings (development only; defaults are the frozen values).
    public AgentExperiment Experiment { get; }
    public string? ModelPath { get; }
    public string ModelState { get; private set; } = "none";
    public IssuedPackRegistry Registry { get; } = new();
    readonly Func<string, ILocalModel>? _factory;
    readonly SemaphoreSlim _one = new(1, 1);
    readonly Lazy<ILocalModel?> _model;

    public ResearchAgentHost(Func<string, string?> conf, Func<string, ILocalModel>? modelFactory)
    {
        SynthesisEnabled = string.Equals(conf(SynthesisKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);
        NoticesEnabled = string.Equals(conf(NoticesKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);
        Experiment = AgentExperiment.From(conf, string.Equals(conf("Mimamsa:Activation:Enabled")?.Trim(), "true", StringComparison.OrdinalIgnoreCase));
        ModelPath = conf(ModelPathKey) is { Length: > 0 } mp ? mp : null;
        _factory = modelFactory;
        _model = new(() =>
        {
            if (ModelPath is null || _factory is null) { ModelState = "none (deterministic research only)"; return null; }
            try { var m = _factory(ModelPath); ModelState = "loaded: " + m.ModelId; return m; }
            catch (Exception e) { ModelState = "failed to load (" + e.GetType().Name + "); deterministic research only"; Console.Error.WriteLine("research agent: model load failed: " + e.Message); return null; }
        });
    }

    public static bool SwitchOn(Func<string, string?> conf) => string.Equals(conf(EnabledKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);

    public ILocalModel? Model => _model.Value;

    public async Task<T?> RunExclusive<T>(Func<T> f, TimeSpan wait, CancellationToken ct) where T : class
    {
        if (!await _one.WaitAsync(wait, ct)) return null;
        try { return await Task.Run(f, ct); }
        finally { _one.Release(); }
    }

    public void Dispose() { if (_model.IsValueCreated && _model.Value is IDisposable d) d.Dispose(); }
}

/// Evidence source for the claim verifier: the served copy as this request sees it NOW.
sealed class ServedEvidenceSource(AppServices s, HttpContext ctx) : IClaimEvidenceSource
{
    public SourcePage? Page(string docId, string copySha256, int page)
    {
        var d = s.VisibleDocument(docId);
        if (d is null || d.CopySha != copySha256 || !d.Pages.TryGetValue(page, out var pt)) return null;
        bool servable = !s.BoundaryExcludedNow(ctx, d.DocId, d.CopySha);
        // review B1: the app's single quotation gate (OCR derivative, discovery-only, unbound, identity) plus the marking
        return new SourcePage(d.DocId, d.CopySha, page, pt.Text, servable, d.PageQuotable(page) && d.AccessMarking is null, d.Title ?? d.DocId,
                              pt.LowConfidence || pt.Method == "ocr");
    }
}

public static partial class Api
{
    /// Content-free stage progress for the requester's own in-flight question (stage name, a count, elapsed time); no
    /// question, query or document text. Keyed by user and a client nonce; entries end with the request.
    static readonly System.Collections.Concurrent.ConcurrentDictionary<string, (string Stage, int Count, DateTimeOffset Started)> AskProgress = new();

    /// Not quotable ONLY because completeness is not established (no derivative, identity, binding, source-incompleteness
    /// or marking refusal): search shows such text as discovery only, and the agent may show it the same way.
    internal static bool AgentDiscoveryAllowed(Mimamsa.Core.Generation.DocumentRecord d) =>
        !d.QuotingPermitted && d.DiscoveryOnly && !d.SourceIncomplete && d.DerivativeQuotingPermitted && !d.QuotePermissionConflict
        && d.DerivativeBound && d.AccessMarking is null;

    /// Discovery text of this page may be delivered: the copy is discovery-only (AgentDiscoveryAllowed), or it is quotable
    /// and this page carries a recorded defect (QuotationPolicy page restriction; Fable on 5396: without this, a restricted
    /// page in the evidence withheld the whole reply as "sources changed").
    internal static bool DiscoveryDeliverable(Mimamsa.Core.Generation.DocumentRecord d, int page) =>
        AgentDiscoveryAllowed(d) || d.AccessMarking is null && d.PageRestrictedOnly([page]);

    static void MapAgent(WebApplication app, ResearchAgentHost host)
    {
        app.MapGet("/api/research/agent/status", async (HttpContext ctx, AppServices s) =>
        {
            if (await User(ctx, s) is null) return Json(new { error = "auth" }, 401);
            return Json(new { enabled = true, model = host.ModelState, model_path_configured = host.ModelPath is not null,
                              synthesis = host.SynthesisEnabled ? "on" : "off", label = ResearchAgent.SynthesisLabel });
        });

        app.MapGet("/api/research/ask/progress", async (HttpContext ctx, AppServices s) =>
        {
            var p = await User(ctx, s); if (p is null) return Json(new { error = "auth" }, 401);
            var nonce = ctx.Request.Query["nonce"].ToString();
            if (!System.Text.RegularExpressions.Regex.IsMatch(nonce, "^[A-Za-z0-9-]{8,64}$")) return Json(new { error = "nonce" }, 400);
            return AskProgress.TryGetValue(p.UserId + ":" + nonce, out var st)
                ? Json(new { stage = st.Stage, count = st.Count, elapsed_ms = (long)(DateTimeOffset.UtcNow - st.Started).TotalMilliseconds })
                : Json(new { stage = "none" });
        });

        app.MapPost("/api/research/ask", async (HttpContext ctx, AppServices s) =>
        {
            var (p, err) = await Writer(ctx, s); if (err is not null) return err;
            var b = await Body(ctx);
            var nonceIn = b?["nonce"] is JsonValue nv && nv.TryGetValue<string>(out var ns) && System.Text.RegularExpressions.Regex.IsMatch(ns, "^[A-Za-z0-9-]{8,64}$") ? ns : null;
            var progKey = nonceIn is null ? null : p!.UserId + ":" + nonceIn;
            var started = DateTimeOffset.UtcNow;
            void Stage(string st, int n) { if (progKey is not null) AskProgress[progKey] = (st, n, started); }
            Stage("queued", 0);
            try {
            var q = b?["question"] is JsonValue qv && qv.TryGetValue<string>(out var qs) ? qs.Trim() : "";
            if (q.Length is < 3 or > 1000) return Json(new { error = "question must be 3 to 1000 characters" }, 400);
            var ix = s.Search.Index;
            var notQuotable = new UnquotedInstruments();
            var candTrace = CandidateLog.Path is null ? null : new List<object>();   // D1 diagnostic (development only)
            IReadOnlyList<Mimamsa.Core.Generation.Passage> Retrieve(string query, int k)
            {
                notQuotable.NextQuery();
                // statute lane (provision index) then plain passage ranking; the same admission rule for both (review B1)
                bool Admit(int pi)
                {
                    var d = ix.Docs[ix.DocOf(pi)];
                    if (s.BoundaryExcluded(ctx, d.DocId, d.CopySha)) return false;
                    if (!(d.QuotingPermitted && d.AccessMarking is null) && !AgentDiscoveryAllowed(d)) { notQuotable.Refused(d.DocId, ix.Passages[pi].Page); return false; }
                    return true;
                }
                s.Search.AgentTrace?.Clear();
                var pis = s.Search.AgentCandidates(query, k, Admit, q);
                candTrace?.Add(new { query, k, hits = pis.Select((pi, i) => new { rank = i + 1, doc = ix.Passages[pi].DocId, page = ix.Passages[pi].Page,
                    pid = ix.Passages[pi].PassageId, chars = ix.Passages[pi].CharEnd - ix.Passages[pi].CharStart,
                    tier = s.Search.AgentTrace?.GetValueOrDefault(pi) }).ToList() });
                return pis.Select(pi => ix.Passages[pi]).ToList();
            }
            AgentDoc? Doc(string id) => s.VisibleDocument(id) is { } d && ((d.QuotingPermitted && d.AccessMarking is null) || AgentDiscoveryAllowed(d)) && !s.BoundaryExcluded(ctx, d.DocId, d.CopySha)
                ? new AgentDoc(d.DocId, d.CopySha, d.Title, d.DocType, d.IssueDate, d.QuotingPermitted && d.AccessMarking is null, AgentDiscoveryAllowed(d), d.IsCaseLaw,
                               d.RestrictedPages.Count == 0 ? null : d.RestrictedPages.Keys.ToHashSet(),
                               d.RestrictedPassages.Count == 0 ? null : d.QuoteText,
                               d.PageNotices.Count == 0 ? null : d.NoticesFor) : null;
            var served = new ServedEvidenceSource(s, ctx);
            var verifier = new ClaimVerifier(served, host.Registry);
            var agent = new ResearchAgent(Retrieve, Doc, verifier, host.Model, ResearchAgentHost.OptionsFor(host.SynthesisEnabled, s.Search.AgentHeadingNamed, x => s.Search.NamedByHeading(x) is not null, s.Search.PrintedWordsFor, host.Experiment.ReserveJudgments), served) { Progress = Stage };
            var rc = new RequestContext("r-" + Guid.NewGuid().ToString("N")[..20], p!.UserId, p.SessionId, OutputClass.ORIGINAL_SOURCE_RESEARCH);
            ResearchAnswer? ans;
            try { ans = await host.RunExclusive(() => agent.Ask(rc, q, ctx.RequestAborted), TimeSpan.FromSeconds(90), ctx.RequestAborted); }
            catch (OperationCanceledException) { return Json(new { error = "cancelled" }, 499); }
            if (ans is null) return Json(new { error = "busy", notice = "Another research request is running. Try again shortly." }, 429);
            Stage("deliver", ans.Evidence.Count);
            // review M6: delivery barrier. Re-verify every quotation against the CURRENT sources (withdrawal, exclusion,
            // text or metadata change since verification); any failure withholds all evidence and any reading.
            var disclosures = ans.Disclosures.ToList();
            var evidence = ans.Evidence.ToList(); var synthesis = ans.Synthesis; var abstained = ans.Abstained; var synthState = ans.SynthesisState;
            var flags = new Dictionary<string, (bool q, bool sm, bool em)>(StringComparer.Ordinal);
            // discovery excerpts: the same delivery-time re-check against the current served page
            // owner 2026-12-15: the FULL discovery-eligibility predicate is re-evaluated at delivery (visible, same copy,
            // AgentDiscoveryAllowed, not boundary-excluded), then the text identity and servability of the served page
            bool DiscoveryStillEligible(EvidenceItem e) =>
                s.VisibleDocument(e.DocId) is { } dv && dv.CopySha == e.CopySha256 && DiscoveryDeliverable(dv, e.Page)
                && !s.BoundaryExcludedNow(ctx, dv.DocId, dv.CopySha)
                && ResearchAgent.DiscoveryTextMatches(served, e.DocId, e.CopySha256, e.Page, e.Start, e.End, e.Text);
            bool discoveryOk = evidence.Where(e => e.Kind == EvidenceKind.DISCOVERY).All(DiscoveryStillEligible);
            if (!discoveryOk)
            {
                evidence.Clear(); synthesis = []; abstained = true; synthState = "WITHHELD";
                disclosures.Insert(0, "The sources changed while this answer was being prepared (for example a document was withdrawn), so nothing is shown. Ask again.");
            }
            else if (ans.PackReference is not null)
            {
                var dd = verifier.Deliver(ans.PackReference, p.UserId, p.SessionId, ans.PackSha256 ?? "");
                if (!dd.Allowed)
                {
                    evidence.Clear(); synthesis = []; abstained = true; synthState = "WITHHELD";
                    disclosures.Insert(0, "The sources changed while this answer was being prepared (for example a document was withdrawn), so nothing is shown. Ask again.");
                }
                else
                {
                    // review B2: carry the verifier's per-excerpt text-quality and partial-sentence flags to each item
                    foreach (var e in evidence)
                    {
                        var qb = dd.Pack!.Blocks.FirstOrDefault(x => x.Kind == "QUOTATION" && x.DocId == e.DocId && x.CopySha256 == e.CopySha256 && x.Page == e.Page && x.Start <= e.Start && e.End <= x.End);
                        flags[e.Ref] = qb is null ? (false, false, false) : (qb.TextQualityFlagged, qb.StartsMidSentence && qb.Start == e.Start, qb.EndsMidSentence && qb.End == e.End);
                    }
                    foreach (var sb in dd.Pack!.Blocks.Where(x => x.Kind == "STATUS" && (x.Text == ClaimVerifier.Vocabulary["STATUS_TEXT_QUALITY"] || x.Text == ClaimVerifier.Vocabulary["STATUS_PARTIAL_SENTENCE"])))
                        disclosures.Add(sb.Text);
                }
            }
            // the official ones are named and linked (re-checked now: visible, not excluded); the rest stay a count
            var unquoted = notQuotable.Named(id => s.VisibleDocument(id) is { } ud && !s.BoundaryExcludedNow(ctx, ud.DocId, ud.CopySha) ? ud : null);
            if (notQuotable.Count > unquoted.Count)
                disclosures.Add($"{notQuotable.Count - unquoted.Count} {(unquoted.Count > 0 ? "other " : "")}matching document(s) were not used because their text may not be quoted or excerpted here (for example OCR-derived, incomplete at source or marked); open them from search to read the source.");
            await s.Identity.AuditAsync(p.UserId, "research_ask", rc.ResponseId, $"evidence {evidence.Count} synthesis {synthState}");
            // D1 diagnostic (development only): what the reply actually carries, after the delivery barrier
            if (candTrace is not null)
                CandidateLog.Append(new { at = DateTimeOffset.UtcNow, question = q, queries = candTrace, abstained,
                    shown = evidence.Select(e => new { e.Ref, doc = e.DocId, page = e.Page, start = e.Start, end = e.End, role = e.Role.ToString() }).ToList() });
            return Json(new
            {
                response_id = rc.ResponseId, question = ans.Question, queries = ans.Queries, planned_by = ans.PlannedBy,
                abstained, model = ans.ModelId, synthesis_state = synthState, selected_by = ans.SelectedBy,
                synthesis = synthesis.Select(x => new { text = x.Text, cites = x.Cites }), synthesis_dropped = ans.SynthesisDropped,
                evidence = evidence.Select(e => new
                {
                    @ref = e.Ref, doc_id = e.DocId, copy_sha256 = e.CopySha256, title = e.Title, page = e.Page, start = e.Start, end = e.End,
                    // R1.1 (owner 18 Dec 2026): a withheld passage is masked in the evidence text; the rest is quoted
                    text = s.Generation.Documents.GetValueOrDefault(e.DocId) is { } ed ? ed.QuoteText(e.Page, e.Text, e.Start) : e.Text,
                    passage_withheld = s.Generation.Documents.GetValueOrDefault(e.DocId) is { } wd && wd.QuoteText(e.Page, e.Text, e.Start) != e.Text,
                    role = e.Role.ToString().ToLowerInvariant(), kind = e.Kind.ToString().ToLowerInvariant(), doc_type = e.DocType, issue_date = e.IssueDate,
                    link = $"/d/{Uri.EscapeDataString(e.DocId)}?p={e.Page}&copy={e.CopySha256[..12]}",
                    text_quality_flagged = flags.TryGetValue(e.Ref, out var f) && f.q, starts_mid_sentence = f.sm, ends_mid_sentence = f.em, continues = e.Continues,
                    completeness_not_verified = s.Generation.Documents.GetValueOrDefault(e.DocId) is { CompletenessNotVerified: true },
                    page_notices = s.Generation.Documents.GetValueOrDefault(e.DocId)?.NoticesFor([e.Page]) ?? [],   // beside the passage, not only in the notes
                    page_restricted = s.Generation.Documents.GetValueOrDefault(e.DocId)?.RestrictedPages.GetValueOrDefault(e.Page)?.Reason,
                    law_status = !host.NoticesEnabled ? null : LawStatusJson(s, e.DocId, e.Text, e.Page, e.Start, e.End),
                }),
                pack = ans.PackReference is null ? null : new { reference = ans.PackReference, sha256 = ans.PackSha256, policy = verifier.PolicyVersion },
                counts = new { candidates = ans.CandidatesConsidered, proposed = ans.QuotationsProposed, rejected = ans.QuotationsRejected },
                disclosures, timings_ms = ans.TimingsMs,
                not_held = s.Search.NotHeldInstruments(ans.Question),
                editions = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.Editions.For(ans.Question, evidence.Select(e => e.DocId), s.Generation.Documents.Values.Where(d => s.VisibleDocument(d.DocId) is not null), d => (d.QuotingPermitted && d.AccessMarking is null) || AgentDiscoveryAllowed(d)),
                editions_note = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.EditionSet.Text,
                code_change = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.CodeChange.For(ans.Question, evidence.Select(e => e.DocId), s.Generation.Relations, s.VisibleDocument, d => s.Search.ClosestIn(d, ans.Question)),
                weak_match = host.NoticesEnabled && s.Search.WeakArmyMatch(ans.Question, evidence.Select(e => (e.DocId, e.Text))) ? Mimamsa.Core.Search.SearchService.WeakMatchText : null,
                also_close = s.Search.AlsoClose(ans.Question, evidence.Select(e => (e.DocId, e.Page, e.Start, e.End))).Where(u => s.VisibleDocument(u.DocId) is not null)
                    .Select(u => new { doc_id = u.DocId, title = u.DocTitle, kind = u.Kind, number = u.Number, heading = u.Heading, page = u.StartPage, link = $"/d/{Uri.EscapeDataString(u.DocId)}?p={u.StartPage}" }),
                unquoted_instruments = unquoted.Count == 0 ? null : new
                {
                    note = UnquotedInstruments.Note,
                    items = unquoted.Select(u => new { doc_id = u.DocId, title = u.Title, issue_date = u.IssueDate, page = u.Page, why = u.Why, link = $"/d/{Uri.EscapeDataString(u.DocId)}?p={u.Page}" }),
                },
                service_note = host.NoticesEnabled && s.Search.ServiceNotStated(ans.Question, evidence.Select(e => e.DocId)) ? Mimamsa.Core.Search.SearchService.NoServiceText : null,
                code_change_note = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.CodeChange.Text,
                unread_pages = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.Editions.Unread(evidence.Select(e => e.DocId).Distinct().Select(s.VisibleDocument).OfType<Mimamsa.Core.Generation.DocumentRecord>()),
                named_elsewhere = !host.NoticesEnabled ? null : s.Search.NamesOutsideStatutes(ans.Question),
                manual_compare = !host.NoticesEnabled ? null : ManualCompare(s.Search, s.VisibleDocument, Manual, ans.Question),
            });
            } finally { if (progKey is not null) AskProgress.TryRemove(progKey, out _); }
        });
    }

    /// R1.1: repealed-code and original-wording labels beside a passage. The repealing text is linked only while the caller
    /// may see that document; the label itself stays, so a repealed code never looks current because a document was withdrawn.
    static object? LawStatusJson(AppServices s, string docId, string text, int page, int start, int end)
    {
        if (Mimamsa.Core.Statutes.LawStatus.ForPassage(docId, text, s.Generation.Relations, s.Generation.Documents, s.Generation.LaterDecisions, t => s.Search.OmittedIn(t), s.Search.ProvisionsAt(docId, page, start, end), x => s.VisibleDocument(x) is not null) is not { } l) return null;
        object? Ev(Mimamsa.Core.Statutes.RelationEvidence? e) => e is null || s.VisibleDocument(e.DocId) is null ? null : new { doc_id = e.DocId, page = e.Page };
        return new { code = l.Code, label = l.Label, text = l.Text, repeal = Ev(l.Repeal), savings = Ev(l.Savings) };
    }
}
