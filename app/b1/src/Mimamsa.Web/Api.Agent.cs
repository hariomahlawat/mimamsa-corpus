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

    public bool SynthesisEnabled { get; }
    public string? ModelPath { get; }
    public string ModelState { get; private set; } = "none";
    public IssuedPackRegistry Registry { get; } = new();
    readonly Func<string, ILocalModel>? _factory;
    readonly SemaphoreSlim _one = new(1, 1);
    readonly Lazy<ILocalModel?> _model;

    public ResearchAgentHost(Func<string, string?> conf, Func<string, ILocalModel>? modelFactory)
    {
        SynthesisEnabled = string.Equals(conf(SynthesisKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);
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
        return new SourcePage(d.DocId, d.CopySha, page, pt.Text, servable, d.AccessMarking is null, d.Title ?? d.DocId,
                              pt.LowConfidence || pt.Method == "ocr");
    }
}

public static partial class Api
{
    static void MapAgent(WebApplication app, ResearchAgentHost host)
    {
        app.MapGet("/api/research/agent/status", async (HttpContext ctx, AppServices s) =>
        {
            if (await User(ctx, s) is null) return Json(new { error = "auth" }, 401);
            return Json(new { enabled = true, model = host.ModelState, model_path_configured = host.ModelPath is not null,
                              synthesis = host.SynthesisEnabled ? "on" : "off", label = ResearchAgent.SynthesisLabel });
        });

        app.MapPost("/api/research/ask", async (HttpContext ctx, AppServices s) =>
        {
            var (p, err) = await Writer(ctx, s); if (err is not null) return err;
            var b = await Body(ctx);
            var q = b?["question"] is JsonValue qv && qv.TryGetValue<string>(out var qs) ? qs.Trim() : "";
            if (q.Length is < 3 or > 1000) return Json(new { error = "question must be 3 to 1000 characters" }, 400);
            var ix = s.Search.Index;
            IReadOnlyList<Mimamsa.Core.Generation.Passage> Retrieve(string query, int k)
            {
                var res = s.Search.Search(query, new Mimamsa.Core.Search.SearchFilters(), plainAfterConfirmation: true);
                var outp = new List<Mimamsa.Core.Generation.Passage>();
                foreach (var h in res.Hits)
                {
                    if (outp.Count >= k) break;
                    var d = ix.Docs[ix.DocOf(h.PassageIndex)];
                    if (s.BoundaryExcluded(ctx, d.DocId, d.CopySha)) continue;
                    outp.Add(ix.Passages[h.PassageIndex]);
                }
                return outp;
            }
            AgentDoc? Doc(string id) => s.VisibleDocument(id) is { } d && !s.BoundaryExcluded(ctx, d.DocId, d.CopySha)
                ? new AgentDoc(d.DocId, d.CopySha, d.Title, d.DocType, d.IssueDate) : null;
            var verifier = new ClaimVerifier(new ServedEvidenceSource(s, ctx), host.Registry);
            var agent = new ResearchAgent(Retrieve, Doc, verifier, host.Model, new AgentOptions { SynthesisEnabled = host.SynthesisEnabled });
            var rc = new RequestContext("r-" + Guid.NewGuid().ToString("N")[..20], p!.UserId, p.SessionId, OutputClass.ORIGINAL_SOURCE_RESEARCH);
            ResearchAnswer? ans;
            try { ans = await host.RunExclusive(() => agent.Ask(rc, q, ctx.RequestAborted), TimeSpan.FromSeconds(30), ctx.RequestAborted); }
            catch (OperationCanceledException) { return Json(new { error = "cancelled" }, 499); }
            if (ans is null) return Json(new { error = "busy", notice = "Another research request is running. Try again shortly." }, 429);
            await s.Identity.AuditAsync(p.UserId, "research_ask", rc.ResponseId, $"evidence {ans.Evidence.Count} synthesis {ans.SynthesisState}");
            return Json(new
            {
                response_id = rc.ResponseId, question = ans.Question, queries = ans.Queries, planned_by = ans.PlannedBy,
                abstained = ans.Abstained, model = ans.ModelId, synthesis_state = ans.SynthesisState,
                synthesis = ans.Synthesis.Select(x => new { text = x.Text, cites = x.Cites }), synthesis_dropped = ans.SynthesisDropped,
                evidence = ans.Evidence.Select(e => new
                {
                    @ref = e.Ref, doc_id = e.DocId, copy_sha256 = e.CopySha256, title = e.Title, page = e.Page, start = e.Start, end = e.End,
                    text = e.Text, role = e.Role.ToString().ToLowerInvariant(), doc_type = e.DocType, issue_date = e.IssueDate,
                    link = $"/#/doc/{Uri.EscapeDataString(e.DocId)}?page={e.Page}",
                }),
                pack = ans.PackReference is null ? null : new { reference = ans.PackReference, sha256 = ans.PackSha256, policy = verifier.PolicyVersion },
                counts = new { candidates = ans.CandidatesConsidered, proposed = ans.QuotationsProposed, rejected = ans.QuotationsRejected },
                disclosures = ans.Disclosures, timings_ms = ans.TimingsMs,
            });
        });
    }
}
