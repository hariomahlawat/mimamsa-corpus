// Mimamsa B1 research service: ASP.NET Core (.NET 10 LTS) on Kestrel. Windows Service lifetime when started by the
// SCM (AD-1); console otherwise. Platform-neutral rules live in Mimamsa.Core; this project binds HTTP, cookies,
// static files and the Kestrel protected-delivery transport (AD-6). Loopback-only unless an operator configures
// otherwise; TLS is not configured in B1 (open item, see docs/architecture/b1/B1_PROTOTYPE.md).
using System.Collections.Concurrent;
using Microsoft.AspNetCore.Server.Kestrel.Transport.Sockets;
using Mimamsa.Core.Delivery;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Identity;
using Mimamsa.Core.Search;
using Mimamsa.Web;
using Npgsql;

var builder = WebApplication.CreateBuilder(args);
var conf = builder.Configuration;
var cs = conf["Mimamsa:Db"] is { Length: > 0 } dsn ? dsn : throw new InvalidOperationException("Mimamsa:Db (PostgreSQL connection string) is required");

// ---- CLI (R1.1 5.5): `--ensure-schema [--web-role <role>]`: create or update the web's tables as the database OWNER
// (granting the web role MAINTAIN on the graph tables), then exit. Setup runs this so that the
// service itself can run as the restricted <prefix>web role with Mimamsa:DbSchema = setup.
if (args.Length >= 1 && args[0] == "--ensure-schema")
{
    await using var ds1 = new NpgsqlDataSourceBuilder(cs).Build();
    await Mimamsa.Core.Install.WebSchema.EnsureAsync(ds1, args.Length >= 3 && args[1] == "--web-role" ? args[2] : null);
    Console.WriteLine("schema ensured");
    return 0;
}
var schemaBySetup = Mimamsa.Core.Install.WebSchema.ManagedBySetup(conf["Mimamsa:DbSchema"]);

// ---- CLI: create a local account (password from MIMAMSA_NEW_PASSWORD or stdin; never from the command line)
if (args.Length >= 3 && args[0] == "--add-user")
{
    var ds0 = new NpgsqlDataSourceBuilder(cs).Build();
    var id0 = new IdentityStore(ds0);
    await id0.EnsureSchemaAsync();
    var pw = Environment.GetEnvironmentVariable("MIMAMSA_NEW_PASSWORD") ?? Console.ReadLine() ?? "";
    Console.WriteLine(await id0.CreateUserAsync(args[1], args[2], pw) ? "created" : "exists");
    return 0;
}

builder.Host.UseWindowsService(o => o.ServiceName = "MimamsaB1");
builder.Logging.ClearProviders();
builder.Logging.AddSimpleConsole(o => { o.SingleLine = true; o.TimestampFormat = "O"; });
// Content-free logs: framework request logging (which includes paths and query strings) is suppressed; the only
// request log is RequestLog below (method, route template, status, elapsed). Search text is never logged.
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning);
builder.Logging.AddFilter("Microsoft.Hosting", LogLevel.Information);

bool testMode = conf.GetValue("Mimamsa:Test:Enabled", false);
var site = conf["Mimamsa:Site"] ?? throw new InvalidOperationException("Mimamsa:Site (importer site root) is required");
var credit = new CreditConfig(conf.GetValue<long>("Mimamsa:Credit:SiteCap", 8L << 20), conf.GetValue<long>("Mimamsa:Credit:ConnCap", 256L << 10),
                              conf.GetValue<long>("Mimamsa:Credit:HeaderAllowance", 1024));
var delivery = new DeliveryConfig(conf.GetValue("Mimamsa:Delivery:MaxRange", 64 * 1024), conf.GetValue("Mimamsa:Delivery:Slice", 64 * 1024 - 1024),
                                  (int)credit.HeaderAllowance, conf.GetValue("Mimamsa:Delivery:DrainGraceMs", 250), testMode,
                                  conf.GetValue("Mimamsa:Test:PauseMs", 1500), conf.GetValue("Mimamsa:Delivery:MaxStreamsPerSession", 6));
var reconcileMinAge = TimeSpan.FromSeconds(testMode ? conf.GetValue("Mimamsa:Test:ReconcileMinAgeSec", 5) : Math.Max(30, conf.GetValue("Mimamsa:Reconcile:MinAgeSec", 30)));
int listenSndBuf = conf.GetValue("Mimamsa:Transport:ListenSendBufferBytes", 32 * 1024);

var dataSource = new NpgsqlDataSourceBuilder(cs).Build();
var vault = new Vault(site);
// C16 WP04 (ADR-0008): Mimamsa:Text:Store = memory (all page and passage text held; the reference) | disk (text read on
// demand from a verified, generation-scoped SQLite store under Mimamsa:Text:Dir, default <site>/text-store, built and
// published atomically on the first start of a generation). Output is identical; only memory, start-up and disk differ.
var textOptions = new TextStoreOptions
{
    Store = conf["Mimamsa:Text:Store"] is { Length: > 0 } tstore ? tstore : "memory",
    Dir = conf["Mimamsa:Text:Dir"] is { Length: > 0 } tdir ? tdir : null,
    CacheBytes = conf.GetValue("Mimamsa:Text:CacheMb", 64L) << 20,
    VerifyOnOpen = conf.GetValue("Mimamsa:Text:VerifyOnOpen", true),
    RebuildOnFailure = conf.GetValue("Mimamsa:Text:RebuildOnFailure", true),
    KeepPrevious = conf.GetValue("Mimamsa:Text:KeepPrevious", 2),
};
if (textOptions.Store is not ("memory" or "disk")) throw new InvalidOperationException("Mimamsa:Text:Store must be 'memory' or 'disk'");
// C16 Stage 3 (S3-D): with the activation journal the process swaps generations in process and keeps at most two
// resident (GenerationHost). That bound only holds memory when page text and postings stay on disk, so activation mode
// REQUIRES the disk text store and the disk index; it refuses to start otherwise.
bool activationConf = conf.GetValue("Mimamsa:Activation:Enabled", false);
if (activationConf && (textOptions.Store != "disk" || (conf["Mimamsa:Search:Engine"] ?? "memory") != "disk"))
    throw new InvalidOperationException("Mimamsa:Activation:Enabled requires Mimamsa:Text:Store=disk and Mimamsa:Search:Engine=disk (in-process generation swap with at most two generations resident)");
var loadSw = System.Diagnostics.Stopwatch.StartNew();
// C16 S3-C: under activation the response boundary enforces the CURRENT exclusion state on every surface, so the
// generation is loaded exactly as shipped (locally excluded copies included, never served); default mode leaves them out.
var generation = GenerationStore.Load(site, vault, textOptions, Console.WriteLine, includeLocallyExcluded: conf.GetValue("Mimamsa:Activation:Enabled", false));
// R1.1 owner policy 2026-12-17 (quotation by default): a source-pinned register, development instances only for now
var quotationPolicy = Mimamsa.Web.QuotationPolicySettings.Load(k => conf[k], activationConf);
// 2.2: under activation the register, the research profile and the provision vectors are the served release's own (ReleaseProduct)
var startProduct = activationConf ? Mimamsa.Web.ReleaseProduct.Load(site, generation.GenerationId, k => conf[k]) : Mimamsa.Web.ReleaseProduct.None;
Mimamsa.Web.QuotationPolicySettings.ApplyTo(startProduct.Register ?? quotationPolicy, generation, Console.WriteLine);
var generationLoadMs = loadSw.ElapsedMilliseconds;
var state = new ServingState();
var policy = new PolicyStore(dataSource);
// C14 F15: the lock duration is fixed at 5 minutes except in test mode, where journeys may shorten it.
var identity = new IdentityStore(dataSource)
{
    LockDuration = testMode && conf.GetValue<int?>("Mimamsa:Test:LockSeconds") is int ls ? TimeSpan.FromSeconds(ls) : TimeSpan.FromMinutes(5),
    Throttle = new LoginThrottle
    {
        PerUsername = Math.Max(6, conf.GetValue("Mimamsa:Login:ThrottlePerUsername", 10)),
        PerSource = Math.Max(6, conf.GetValue("Mimamsa:Login:ThrottlePerSource", 30)),
        Window = TimeSpan.FromSeconds(Math.Max(10, conf.GetValue("Mimamsa:Login:ThrottleWindowSec", 300))),
    },
};
var ledger = new CreditLedger(dataSource, credit);
// Restricted-material register re-check (review F16): ON by default and fail closed. The service refuses to start
// unless Mimamsa:RestrictedRegister names a readable register whose SHA-256 equals the one pinned by the active
// release. Only test mode may switch it off, and only explicitly (Mimamsa:Test:AllowNoRegister=true).
RestrictedRegister register;
if (testMode && conf.GetValue("Mimamsa:Test:AllowNoRegister", false)) register = RestrictedRegister.Empty;
else register = RestrictedRegister.LoadRequired(conf["Mimamsa:RestrictedRegister"], generation.Release.RegisterSha256);
var eligibility = new Eligibility(generation, state, register, vault);
// V3 integration item 7 (OFF unless Mimamsa:Research:Surface:Enabled=true): the research layer (C2 evidence states bound
// to served copies, the HELD C2 treatment feed, MIML locators only). Loaded once here, before any database work; any
// refusal stops start-up (fail closed, no partial overlay) with a code-only message. The private MIML store location,
// if configured, is only checked to lie outside every served or written folder; it is never opened or logged.
ResearchSurface? research;
var servedRoots = new[]
{
    builder.Environment.WebRootPath, builder.Environment.ContentRootPath, AppContext.BaseDirectory, site, textOptions.Dir,
    conf["Mimamsa:Search:IndexDir"], conf["Mimamsa:Hybrid:CacheDir"], conf["Mimamsa:Trace:Path"] is { Length: > 0 } tp ? Path.GetDirectoryName(Path.GetFullPath(tp)) : null,
};
try
{
    research = ResearchSurface.FromConfiguration(k => conf[k], servedRoots);
    // R1.1 Manual reader (owner decision 16 December 2026; OFF unless Mimamsa:Manual:Reader:Enabled=true): the folder must
    // lie outside every served or written folder and any Git tree; hashes and the access decision are checked at start-up
    if (Mimamsa.Core.Manual.ManualReader.SwitchOn(k => conf[k]))
    {
        ResearchSurface.CheckPrivateStorePlacement(conf[Mimamsa.Core.Manual.ManualReader.StoreKey], servedRoots);
        Api.Manual = Mimamsa.Core.Manual.ManualReader.Load(conf[Mimamsa.Core.Manual.ManualReader.StoreKey], conf[Mimamsa.Core.Manual.ManualReader.ManifestKey]);
    }
}
catch (ResearchSurfaceRefused e) { Console.Error.WriteLine(e.Message); return 4; }
catch (Mimamsa.Core.Manual.ManualRefused e) { Console.Error.WriteLine(e.Message); return 4; }
var phase = System.Diagnostics.Stopwatch.StartNew();
// C15 WP1 (ADR-0007): Mimamsa:Search:Engine = memory (B1 in-process index) | disk (persistent SQLite index under
// Mimamsa:Search:IndexDir, default <site>/search-index: built, verified and published atomically on first start of a
// generation, verified and reopened afterwards). Results are identical; only memory, start-up and persistence differ.
var searchEngine = conf["Mimamsa:Search:Engine"] ?? "memory";
SearchIndex OpenIndex(GenerationStore g) => searchEngine switch
{
    "memory" => SearchIndex.Build(g),
    "disk" => SearchIndex.Open(g, conf["Mimamsa:Search:IndexDir"] is { Length: > 0 } idir ? idir : Path.Combine(site, "search-index"),
        new SearchIndexOptions
        {
            CacheBytes = conf.GetValue("Mimamsa:Search:CacheMb", 128L) << 20,
            VerifyOnOpen = conf.GetValue("Mimamsa:Search:VerifyOnOpen", true),
            RebuildOnFailure = conf.GetValue("Mimamsa:Search:RebuildOnFailure", true),
            KeepPrevious = conf.GetValue("Mimamsa:Search:KeepPrevious", 2),
            AdoptShipped = conf["Mimamsa:Search:AdoptShipped"],   // C16 S3-B: null (never) | development (after the B04 checks)
        }, Console.WriteLine),
    _ => throw new InvalidOperationException("Mimamsa:Search:Engine must be 'memory' or 'disk'"),
};
var index = OpenIndex(generation);
var indexBuildMs = phase.ElapsedMilliseconds;
// The search engine reaches eligibility through a box (not a captured top-level local), so a generation released after an
// in-process swap (C16 Stage 3) is not kept alive by this lambda. Behaviour is unchanged.
var appBox = new System.Runtime.CompilerServices.StrongBox<AppServices?>();
static Func<string, bool> HiddenVia(System.Runtime.CompilerServices.StrongBox<AppServices?> box) => docId => box.Value!.VisibleDocument(docId) is null;
Mimamsa.Core.Activation.ModelStaging.RefuseUnsigned(new Mimamsa.Core.Activation.SiteLayout(site), Mimamsa.Web.MeaningSettings.ModelSettings.Where(k => !string.IsNullOrEmpty(conf[k])));
// C14 S4 hybrid-retrieval PoC: off unless Mimamsa:Hybrid:Enabled=true. The model directory and its pinned SHA-256
// are required when enabled; a mismatch stops start-up. No network access at run time.
ISemanticScorer? semantic = null;
Mimamsa.Hybrid.E5Embedder? embedder = null;   // C16 Stage 3: shared by the generations of an in-process swap
long hybridMs = 0;
// C16 S3-B (owner safeguard SG): with activation enabled no configuration may embed passages on site.
Mimamsa.Hybrid.VerifiedVectors.RefuseSiteEmbedding(activationConf, conf.GetValue("Mimamsa:Hybrid:Enabled", false), conf["Mimamsa:Hybrid:CacheDir"]);
// C16 S4 PROPOSAL ONLY: the pooling-extension switch is a development aid for independent review; never with production trust.
if (conf.GetValue(Mimamsa.Core.ComponentVerification.VectorPackParams.PoolingExtensionSwitch, false))
{
    if (activationConf && !conf.GetValue("Mimamsa:Activation:DevelopmentTrust", false))
        throw new InvalidOperationException($"PROPOSAL_SWITCH_REFUSED: {Mimamsa.Core.ComponentVerification.VectorPackParams.PoolingExtensionSwitch} is an unreviewed proposal; it is refused under production trust");
    Console.WriteLine($"WARNING: {Mimamsa.Core.ComponentVerification.VectorPackParams.PoolingExtensionSwitch}=true (C21 pooling-extension PROPOSAL, development only; not contract)");
}
string HybridLabel() => conf["Mimamsa:Hybrid:ModelLabel"] ?? "multilingual-e5-small@614241f6";
// C16-IR97-01: the start-up slot is bound to the MODELS pointer read at start-up; a pair this process cannot score with
// (another model) leaves the start-up slot unserved, so the participant serves only once a servable head is prepared.
string? initialModels = null;
bool initialServable = true;
ISemanticScorer? InitialBoundScorer(Mimamsa.Hybrid.E5Embedder e)
{
    initialModels = new Mimamsa.Core.Activation.SiteLayout(site).ReadPointer("MODELS");
    try { return VerifiedScorer(generation, index, e, initialModels); }
    catch (ModelNotServableException ex) { Console.WriteLine("hybrid: " + ex.Message + " (the start-up slot is not served)"); initialServable = false; return null; }
}
// Activation: passage vectors only from a staged, verified vector pack (DenseIndex.FromVerifiedPack); otherwise lexical-only.
// C16-IR97-01: the scorer is bound to the model release `models` (the slot's MODELS pointer); a semantic-enabled pair whose
// model is not this process's embedder throws ModelNotServableException (the slot is not served: fail closed).
ISemanticScorer? VerifiedScorer(GenerationStore g, SearchIndex ix, Mimamsa.Hybrid.E5Embedder e, string? models)
{
    // C16 S3 acceptance: the query embedding parameters actually in use (the embedder's pooling and prefixes, and the
    // configured passage context) must equal the pack's; otherwise lexical-only (QUERY_EMBEDDING_PARAMS_MISMATCH).
    var q = new Mimamsa.Hybrid.VerifiedVectors.QueryEmbedding(e.Pooling, e.QueryPrefix, e.PassagePrefix, conf["Mimamsa:Hybrid:PassageContext"] ?? "none");
    // C16 S4 PROPOSAL ONLY (C21_POOLING_EXTENSION.md): off by default; off = the 2.1 behaviour (only "mean" packs).
    var r = SlotModelBinding.Scorer(new Mimamsa.Core.Activation.SiteLayout(site), g, ix, e, models, HybridLabel(), q,
        poolingExtension: conf.GetValue(Mimamsa.Core.ComponentVerification.VectorPackParams.PoolingExtensionSwitch, false));
    Console.WriteLine(r.Scorer is null ? $"hybrid: no verified vector pack for {g.GenerationId}: lexical-only (DEGRADED_LEXICAL_ONLY); passages are never embedded on site ({r.Reason})"
                                       : $"hybrid: verified vector pack loaded for {g.GenerationId} ({r.Source}); 0 passages embedded on site");
    return r.Scorer;
}
if (conf.GetValue("Mimamsa:Hybrid:Enabled", false))
{
    phase.Restart();
    var emb = embedder = new Mimamsa.Hybrid.E5Embedder(conf["Mimamsa:Hybrid:ModelDir"] ?? throw new InvalidOperationException("Mimamsa:Hybrid:ModelDir is required when hybrid is enabled"),
        conf.GetValue("Mimamsa:Hybrid:Threads", 0), conf.GetValue("Mimamsa:Hybrid:Cuda", false),
        conf["Mimamsa:Hybrid:ModelSha256"] ?? throw new InvalidOperationException("Mimamsa:Hybrid:ModelSha256 is required when hybrid is enabled"),
        onnxFile: conf["Mimamsa:Hybrid:OnnxFile"] ?? "onnx/model.onnx", sentencePieceModel: conf["Mimamsa:Hybrid:SentencePieceModel"])
    {
        // C16 S3-E: model-family settings (defaults = multilingual-e5, unchanged)
        Pooling = conf["Mimamsa:Hybrid:Pooling"] ?? "mean",
        // "none" = no prefix (an empty environment variable cannot be set on Windows)
        QueryPrefix = conf["Mimamsa:Hybrid:QueryPrefix"] is { } qp ? (qp == "none" ? "" : qp) : "query: ",
        PassagePrefix = conf["Mimamsa:Hybrid:PassagePrefix"] is { } pp ? (pp == "none" ? "" : pp) : "passage: ",
    };
    // C16 integration: S3-B's safeguard SG is kept. Under activation passage vectors come only from a verified pack
    // (VerifiedScorer -> VerifiedVectors.Load -> DenseIndex.FromVerifiedPack); the S3-E site-embedding options
    // (Batch, PassageContext) reach DenseIndex.Build on the default-mode (activation off) path only.
    semantic = activationConf ? InitialBoundScorer(emb)
        : Mimamsa.Hybrid.DenseIndex.Build(index, generation.GenerationId, emb, conf["Mimamsa:Hybrid:CacheDir"], conf["Mimamsa:Hybrid:ModelLabel"] ?? "multilingual-e5-small@614241f6",
            conf.GetValue("Mimamsa:Hybrid:PassageTokens", 256), batch: conf.GetValue("Mimamsa:Hybrid:Batch", 16), log: Console.WriteLine,
            passageContext: conf["Mimamsa:Hybrid:PassageContext"] ?? "none");   // C15 development path (activation off) only
    hybridMs = phase.ElapsedMilliseconds;
}
// C15 WP2: optional cross-encoder rerank stage (off unless Mimamsa:Hybrid:Reranker:Enabled=true; pinned SHA-256 required).
IReranker? reranker = null;
if (conf.GetValue("Mimamsa:Hybrid:Reranker:Enabled", false))
    reranker = new Mimamsa.Hybrid.CrossEncoder(
        conf["Mimamsa:Hybrid:Reranker:ModelDir"] ?? throw new InvalidOperationException("Mimamsa:Hybrid:Reranker:ModelDir is required when the reranker is enabled"),
        conf["Mimamsa:Hybrid:Reranker:OnnxFile"] ?? "onnx/model.onnx",
        conf["Mimamsa:Hybrid:Reranker:Sha256"] ?? throw new InvalidOperationException("Mimamsa:Hybrid:Reranker:Sha256 is required when the reranker is enabled"),
        conf.GetValue("Mimamsa:Hybrid:Threads", 0)) { MaxTokens = conf.GetValue("Mimamsa:Hybrid:Reranker:MaxTokens", 256) };
// The hybrid options of every generation's search service (start-up and every in-process swap: one definition).
HybridOptions HybridOpts() =>
    new(conf.GetValue("Mimamsa:Hybrid:LexicalDepth", 200), conf.GetValue("Mimamsa:Hybrid:DenseDepth", 100), conf.GetValue("Mimamsa:Hybrid:RrfK", 60),
        conf.GetValue("Mimamsa:Hybrid:MinSimilarity", 0.0), conf.GetValue("Mimamsa:Hybrid:Reranker:Pool", 30), conf.GetValue("Mimamsa:Hybrid:Reranker:Admit", 0.0))
    {
        // C16 S3-E: dense admission rule ("floor" = unchanged default) and the rank depth used by "gate_rank".
        Admission = conf["Mimamsa:Hybrid:Admission"] ?? "floor", AdmitK = conf.GetValue("Mimamsa:Hybrid:AdmitK", 10),
    };
// V3 S3/S7/Q14/H1: provision list and its options. Every flag is off by default (see
// legal_knowledge/audit_work/V3-S1/REVIEW.md for the switch-on conditions).
// V3 integration: one definition for the start-up generation and every in-process swap (C16 Stage 3), like HybridOpts,
// so a swapped-in generation does not silently lose the provision list, glossary or case-name order.
ProvisionIndex? ProvisionsFor(SearchIndex ix) => conf.GetValue("Mimamsa:Search:ProvisionIndex", false)
    ? ProvisionIndex.Build(ix, conf.GetValue("Mimamsa:Search:ProvisionIndexNotes", false)) : null;
LegalGlossary? GlossaryFor(ProvisionIndex? p) => p is not null && conf.GetValue("Mimamsa:Search:Glossary", false) ? LegalGlossary.LoadBuiltIn() : null;
// V3 integration: the H1 provision hybrid embeds provision text on site; owner safeguard SG (C16 S3-B) refuses any
// on-site embedding under activation, so the two settings together refuse to start (activation off: unchanged).
Mimamsa.Hybrid.VerifiedVectors.RefuseProvisionSiteEmbedding(activationConf, conf.GetValue("Mimamsa:Search:ProvisionHybrid:Enabled", false));
ProvisionIndex? provisionIndex = ProvisionsFor(index);
IProvisionSemantic? provisionSemantic = null;
if (provisionIndex is not null && conf.GetValue("Mimamsa:Search:ProvisionHybrid:Enabled", false))
{
    // Tier B experiment (H1): never in the default path. Uses a locally held ONNX model with a pinned SHA-256.
    var pemb = new Mimamsa.Hybrid.E5Embedder(conf["Mimamsa:Search:ProvisionHybrid:ModelDir"] ?? throw new InvalidOperationException("Mimamsa:Search:ProvisionHybrid:ModelDir is required when the provision hybrid is enabled"),
        conf.GetValue("Mimamsa:Hybrid:Threads", 0), false,
        conf["Mimamsa:Search:ProvisionHybrid:ModelSha256"] ?? throw new InvalidOperationException("Mimamsa:Search:ProvisionHybrid:ModelSha256 is required when the provision hybrid is enabled"),
        onnxFile: conf["Mimamsa:Search:ProvisionHybrid:OnnxFile"] ?? "onnx/model.onnx", pooling: conf["Mimamsa:Search:ProvisionHybrid:Pooling"] ?? "mean")
    { QueryPrefix = conf["Mimamsa:Search:ProvisionHybrid:QueryPrefix"] ?? "", PassagePrefix = conf["Mimamsa:Search:ProvisionHybrid:PassagePrefix"] ?? "" };
    provisionSemantic = Mimamsa.Hybrid.ProvisionDenseIndex.Build(provisionIndex, pemb, conf["Mimamsa:Search:ProvisionHybrid:CacheDir"],
        conf["Mimamsa:Search:ProvisionHybrid:ModelLabel"] ?? "embedding model", log: Console.WriteLine);
}
bool browsePages = conf.GetValue(Api.ProvisionViewKey, false) || Mimamsa.Core.Manual.ManualReader.SwitchOn(k => conf[k]);
bool agentLane = conf.GetValue(Mimamsa.Web.ResearchAgentHost.EnabledKey, false) && conf.GetValue(Mimamsa.Web.ResearchAgentHost.ProvisionLaneKey, true);
bool agentImproved = agentLane && conf.GetValue(Mimamsa.Web.ResearchAgentHost.ImprovedKey, false);
// the Manual guides the assistant only where signed-in users may also read it (Manual reader on, its checks passed above)
// R1.1 retrieval experiments (development only): the agent's statute-lane share and judgment places. Defaults are the
// frozen values, so nothing changes unless set; any other value is refused with activation (never on a site).
var agentExp = Mimamsa.Web.AgentExperiment.From(k => conf[k], activationConf);
if (!agentExp.IsDefault) Console.WriteLine("research agent EXPERIMENT (development only): " + agentExp);
var candLog = Mimamsa.Web.CandidateLog.From(k => conf[k], activationConf);
if (candLog is not null) { Mimamsa.Web.CandidateLog.Enable(candLog); Console.WriteLine("research agent DIAGNOSTIC (development only): candidate pools logged to " + candLog); }
var bm25B = Mimamsa.Web.SearchExperiment.Bm25B(k => conf[k], activationConf);
if (bm25B != Mimamsa.Core.Search.SearchIndex.DefaultB) { Mimamsa.Core.Search.SearchIndex.SetExperimentalB(bm25B); Console.WriteLine($"passage search EXPERIMENT (development only): BM25 b {bm25B}"); }
var bm25AvgLen = Mimamsa.Web.SearchExperiment.Bm25AvgLen(k => conf[k], activationConf);
var provExp = Mimamsa.Web.SearchExperiment.Provision(k => conf[k], activationConf);
if (provExp.Mode != Mimamsa.Core.Search.ProvisionIndex.StatisticsMode.Global)
{
    Mimamsa.Core.Search.ProvisionIndex.SetExperimentalStatistics(provExp.Mode, provExp.Reference);
    Console.WriteLine($"provision lookup EXPERIMENT (development only): statistics {provExp.Mode}" + (provExp.Reference is { } r0 ? $", reference {r0.Count} units" : ""));
}
if (provExp.MeaningReference)
{
    Mimamsa.Core.Search.SearchService.SetExperimentalMeaningReference(provExp.Reference);
    Console.WriteLine($"provision meaning EXPERIMENT (development only): only the {provExp.Reference!.Count} reference units take part");
}
if (bm25AvgLen is { } avgLenX) { Mimamsa.Core.Search.SearchIndex.SetExperimentalAvgLen(avgLenX); Console.WriteLine($"passage search EXPERIMENT (development only): BM25 average passage length {avgLenX.ToString(System.Globalization.CultureInfo.InvariantCulture)}"); }
var agentManual = agentImproved && Api.Manual is not null ? MimlNavigation.FromPrivateUnits(conf[Mimamsa.Core.Manual.ManualReader.StoreKey]!) : null;
// R1.1: the assistant also finds provisions by meaning (bge-m3, held locally, pinned by SHA-256 with its tokenizer). Off unless a
// model is configured. A site uses a vector file prepared on a build machine (--build-meaning) and pinned by SHA-256, for the
// start-up generation and every generation swapped in later; it never embeds provision text (with activation this is required).
// CacheDir (development only, refused with activation) embeds what is missing, and start-up waits for it.
var meaningConf = Mimamsa.Web.MeaningSettings.From(k => conf[k], agentImproved, activationConf);
Mimamsa.Web.MeaningSettings.RefuseSiteEmbedding(activationConf, meaningConf);
// R1.1 package fault tests: a missing or damaged model, or a tokenizer that does not match its pin, turns meaning search
// off (as a missing or mismatched vector file does) instead of stopping the app; configuration errors still refuse above.
var meaningEmbedder = meaningConf is null ? null : Mimamsa.Web.MeaningSettings.TryEmbedder(meaningConf, conf.GetValue("Mimamsa:Hybrid:Threads", 0), Console.WriteLine);
Api.MeaningConfigured = meaningConf is not null;
var meaningNotes = meaningConf is not null && agentManual is not null ? MimlNavigation.NotesByProvision(conf[Mimamsa.Core.Manual.ManualReader.StoreKey]!) : null;
// the same choice for the start-up generation and for every generation swapped in (null: words only, with the reason logged)
IProvisionMeaning? MeaningFor(ProvisionIndex? pi, string generationId, Mimamsa.Web.ReleaseProduct product)
{
    if (product.ShipsMeaning)
    {   // 2.2: a release that ships vectors is searched with those or with none, never with a file of this site's configuration
        var off = product.Meaning is null ? product.MeaningWhy : meaningEmbedder is null ? "no meaning model is installed" : pi is null ? "no provision index" : product.Meaning.Params.Mismatch(meaningEmbedder) is { } d ? $"the installed model is not the vectors' ({d})" : null;
        var (rm, rwhy) = off is null ? Mimamsa.Hybrid.ProvisionMeaning.Load(pi!, meaningEmbedder!, meaningNotes, product.Meaning!.File, product.Meaning.Sha256, "bge-m3") : (null, off);
        Console.WriteLine(rm is null ? $"provision meaning OFF for generation {generationId}: {rwhy}; the assistant searches by words" : $"provision meaning: generation {generationId}, {rm.Texts} texts from the release's vectors");
        return rm;
    }
    if (meaningConf is null || meaningEmbedder is null || pi is null || meaningConf.CacheDir is null && meaningConf.VectorsFile is null) return null;
    if (meaningConf.CacheDir is { } dir) return Mimamsa.Hybrid.ProvisionMeaning.Build(pi, meaningEmbedder, meaningNotes, dir, "bge-m3", log: Console.WriteLine);
    var (m, why) = Mimamsa.Hybrid.ProvisionMeaning.Load(pi, meaningEmbedder, meaningNotes, meaningConf.VectorsFile!, meaningConf.VectorsSha256!, "bge-m3");
    Console.WriteLine(m is null ? $"provision meaning OFF for generation {generationId}: {why}; the assistant searches by words" : $"provision meaning: generation {generationId}, {m.Texts} texts from the pinned vector file");
    return m;
}
if (args.Length >= 1 && args[0] == "--check-annexures")
{   // build machine only: every annexure recorded for a held copy must have its page and the provision that refers to it
    var wrong = Mimamsa.Core.Statutes.Annexures.Unresolved(generation.Documents.Values, ProvisionIndex.Build(index, false, forPages: true).Units.Select(u => (u.DocId, u.Number)));
    foreach (var w in wrong) Console.Error.WriteLine("ANNEXURE: " + w);
    Console.WriteLine($"annexures: {wrong.Count} of the recorded entries do not fit this library");
    return wrong.Count == 0 ? 0 : 1;
}
if (args.Length >= 1 && args[0] == "--check-held-parts")
{   // build machine only: an Act held for one part only must have that part found, or its other provisions would take places in answers
    var list = ProvisionIndex.Build(index, false); int missing = 0;
    foreach (var h in list.HeldParts)
    {
        var inside = list.Units.Where(u => u.DocId == h.DocId && !u.OutsideHeldPart).Select(u => u.Number).ToList();
        if (h.Division is null) { missing++; Console.Error.WriteLine($"HELD PART: {h.DocId} is held under {h.ParentId}, but no printed Part or Chapter that names it was found"); }
        else Console.WriteLine($"{h.DocId}: {h.Division}, provisions {inside.FirstOrDefault()} to {inside.LastOrDefault()} ({inside.Count}), held under {h.ParentId}");
    }
    Console.WriteLine($"Acts held for one part only: {list.HeldParts.Count}; part not found: {missing}");
    return missing == 0 ? 0 : 1;
}
if (args.Length >= 1 && args[0] == "--check-meaning")
{   // build machine only: the vector file must hold every text of this library, or the assistant would search by words alone
    if (activationConf || meaningConf?.VectorsFile is null) { Console.Error.WriteLine("--check-meaning needs a pinned vector file and activation off"); return 2; }
    return MeaningFor(provisionIndex ?? ProvisionIndex.Build(index, false), generation.GenerationId, Mimamsa.Web.ReleaseProduct.None) is null ? 1 : 0;
}
if (args.Length >= 2 && args[0] == "--build-meaning")
{   // build machine only: writes or extends the vector file a site pins, and prints its SHA-256
    if (activationConf || meaningConf is null || meaningEmbedder is null) { Console.Error.WriteLine("--build-meaning needs the meaning model configured and activation off"); return 2; }
    var bpi = provisionIndex ?? ProvisionIndex.Build(index, false);
    Console.WriteLine("vectors sha256 " + Mimamsa.Hybrid.ProvisionMeaning.WriteVectors(bpi, meaningEmbedder, meaningNotes, args[1], args.Contains("--single") ? 1 : 16, log: Console.WriteLine));
    return 0;
}
if (args.Length >= 3 && args[0] == "--cut-meaning")
{   // build machine only (contract 2.2): the vectors of this library alone, from a file that may hold an earlier build's too
    if (activationConf || meaningConf is null || meaningEmbedder is null) { Console.Error.WriteLine("--cut-meaning needs the meaning model configured and activation off"); return 2; }
    var cut = Mimamsa.Hybrid.ProvisionMeaning.CutVectors(provisionIndex ?? ProvisionIndex.Build(index, false), meaningEmbedder, meaningNotes, args[1], args[2]);
    Console.WriteLine($"vectors sha256 {cut.Sha256}, {cut.LeftOut} of other libraries left out");
    return 0;
}
var agentProvisionIndex = provisionIndex is null && agentLane ? ProvisionIndex.Build(index, false) : null;
if (provExp.UnitsDump is { } dumpPath && (provisionIndex ?? agentProvisionIndex) is { } dumpPix)
{   // development only: this generation's provision unit ids, the reference list for another instance's D2a/D2b
    File.WriteAllLines(dumpPath, dumpPix.Units.Select(u => u.Id));
    Console.WriteLine($"provision units DIAGNOSTIC (development only): {dumpPix.Units.Count} unit ids written to {dumpPath}");
}
IProvisionMeaning? agentMeaning = MeaningFor(provisionIndex ?? agentProvisionIndex, generation.GenerationId, startProduct);
var startExp = startProduct.Research ?? agentExp;
var search = new SearchService(index, HiddenVia(appBox))
{
    AgentMeaning = agentMeaning,
    Semantic = semantic,
    Reranker = reranker,
    // C15 WP2/WP7: provision-heading boost for procedural plain-language queries (see ProvisionHeadings).
    Headings = conf.GetValue("Mimamsa:Search:ProvisionHeadings", true) ? ProvisionHeadings.Build(index) : null,
    // V3 S2: exact case-name order among judgments pinned by party names (on by default; false = C14 date order).
    CaseNameExactOrder = conf.GetValue("Mimamsa:Search:CaseNameExactOrder", true),
    // V3 S3: provision index and the separate provision list in search responses (off by default pending review of the
    // V3-S1 package); ProvisionIndexNotes (printed NOTES field searchable, NOTES cross-references used) off pending M3.
    Provisions = provisionIndex,
    // R1 research agent statute lane: its own provision index when the UI provision list is off (agent only).
    AgentProvisions = agentProvisionIndex,
    AgentLaneFirst = agentImproved, AgentPlainWords = agentImproved, AgentHeadingNamed = agentImproved,
    AgentGlossary = (startExp.Vocab & 1) != 0 ? Mimamsa.Core.Search.LegalGlossary.LoadBuiltIn() : null,   // PREREG_VOC (dev only)
    AgentAbbreviations = (startExp.Vocab & 2) != 0 ? Mimamsa.Hybrid.ProvisionMeaning.AbbreviationsSpelt : null,
    AgentMiml = agentManual, AgentMimlWeight = agentManual is null ? 0 : Mimamsa.Web.ResearchAgentHost.ImprovedManualWeight,
    AgentLaneDivisor = startExp.LaneDivisor, AgentLaneMin = startExp.LaneMin, AgentMeaningAdmissible = startExp.MeaningAdmissible == 1,
    AgentTrace = candLog is null ? null : new Dictionary<int, string>(), AgentLaneTrace = candLog is null && startExp.OwnProvision == 0 ? null : new List<string>(), AgentScoreTrace = candLog is null ? null : new Dictionary<int, double>(), AgentLaneOut = startExp.Carry > 0 || startExp.Rel >= 3 ? new List<(int, int, bool)>() : null, AgentAgreeOut = startExp.Agree > 0 || startExp.IlSplit > 0 || startExp.RemSplit > 0 ? new List<(Mimamsa.Core.Search.ProvisionUnit, bool, int)>() : null, AgentLaneBelow = startExp.Carry == 2 ? 2 : 0, AgentRelatedOut = startExp.Rel is 1 or 2 ? new List<(int, double)>() : null, AgentRelatedOutgoing = startExp.Rel == 2,   // D1 diagnostic: lane of each candidate (development only)
    // R1.1 provision view and Manual reader: the provisions as pages and links show them. Never read by
    // search or the agent, so switching a page on cannot change results or answers.
    BrowseProvisions = browsePages ? ProvisionIndex.Build(index, false, forPages: true) : null,
    // V3 S7: glossary expansion of the provision-list query (off by default).
    Glossary = GlossaryFor(provisionIndex),
    // V3 Q14: "related provisions to check" from printed cross-references (off by default).
    RelatedProvisions = conf.GetValue("Mimamsa:Search:RelatedProvisions", false),
    ProvisionSemantic = provisionSemantic,
    // MinSimilarity: a passage enters through the dense layer only at or above this cosine similarity. The value is
    // calibrated on the C14 walkthrough queries over the real sample (HybridBench calibrate), never on oracle data.
    Hybrid = HybridOpts(),
};
var app0 = new AppServices
{
    Generation = generation, Search = search, State = state, Policy = policy, Identity = identity, Ledger = ledger, Vault = vault,
    Eligible = eligibility, TestMode = testMode, SecureCookies = conf.GetValue("Mimamsa:SecureCookies", false),
    Studio = new Mimamsa.Core.Studio.StudioStore(dataSource), Commander = new Mimamsa.Core.Commander.TocCommanderSource(generation),
    Research = research, Product = startProduct,
};
appBox.Value = app0;
var active = new ActiveStreams();
var pendingDrains = new ConcurrentDictionary<string, DateTime>();
long maxResponseWire = delivery.MaxRange + (long)Math.Ceiling(delivery.MaxRange / (double)delivery.Slice) * credit.HeaderAllowance;
var slots = new ResponseSlots((int)Math.Max(1, credit.SiteCap / maxResponseWire));
// C16 Stage 3: under activation each request gets the AppServices of the generation its pin names (GenerationHost);
// default mode keeps the one process-wide AppServices.
GenerationHost? host = null;
if (activationConf)
    builder.Services.AddHttpContextAccessor().AddScoped(sp =>
        sp.GetRequiredService<IHttpContextAccessor>().HttpContext?.Items[GenerationHost.SlotKey] is GenerationSlot gs ? gs.Services!
        : host?.Current?.Services ?? throw new InvalidOperationException("no generation is being served"))
        .AddSingleton(delivery).AddSingleton(slots).AddSingleton(active);
else builder.Services.AddSingleton(app0).AddSingleton(delivery).AddSingleton(slots).AddSingleton(active);

builder.WebHost.UseSockets(o =>
{
    if (listenSndBuf > 0)
        o.CreateBoundListenSocket = ep => { var s = SocketTransportOptions.CreateDefaultBoundListenSocket(ep); s.SendBufferSize = listenSndBuf; return s; };
});
builder.WebHost.ConfigureKestrel(k =>
{
    k.AddServerHeader = false;
    k.Limits.MaxConcurrentConnections = conf.GetValue<long>("Mimamsa:Transport:MaxConcurrentConnections", 1000);
    k.Limits.MaxResponseBufferSize = 64 * 1024;
    k.Limits.MaxRequestBodySize = 64 * 1024;
    k.ConfigureEndpointDefaults(lo => lo.Use(next => async conn =>
    {
        active.ConnectionOpened(conn);
        try { await next(conn); }
        finally
        {
            var pool = CreditLedger.ConnPoolId(ledger.InstanceId, conn.ConnectionId);
            var ended = DateTime.UtcNow;
            pendingDrains[pool] = ended;
            var lep = conn.LocalEndPoint; var rep = conn.RemoteEndPoint;
            _ = Task.Run(async () =>
            {
                try
                {
                    var (proof, evidence) = await DrainProbe.AwaitDrainAsync(lep, rep, delivery.DrainGraceMs);
                    foreach (var (id, _) in await ledger.DrainConnectionAsync(pool, $"kestrel connection {conn.ConnectionId} ended {ended:O}; {evidence}"))
                        DeliveryTrace.Emit("prove_release", "drain_probe", new { attempt = id.ToString(), proof, evidence });
                }
                catch (Exception) { }
                finally { pendingDrains.TryRemove(pool, out _); slots.ReleaseFor(conn.ConnectionId); active.ConnectionDrained(conn.ConnectionId); }
            });
        }
    }));
});

var app = builder.Build();
// the meaning model is shared by every generation's index; it is released once, after requests have drained (Stopped, not Stopping)
if (meaningEmbedder is not null) app.Lifetime.ApplicationStopped.Register(meaningEmbedder.Dispose);
var log = app.Services.GetRequiredService<ILoggerFactory>().CreateLogger("mimamsa");

// ---- start-up: schemas, single serving instance, policy mirror, bootstrap accounts (test mode only)
if (!schemaBySetup)   // R1.1 5.5: otherwise Setup created them as the owner (--ensure-schema)
{
    await identity.EnsureSchemaAsync();
    await policy.EnsureSchemaAsync();
    await app0.Studio.EnsureSchemaAsync();
}
var instanceLockConn = await dataSource.OpenConnectionAsync();
await using (var lk = new NpgsqlCommand("SELECT pg_try_advisory_lock(hashtext('mimamsa-b1-serving-instance'))", instanceLockConn))
{
    bool got = false;
    for (int i = 0; i < 50 && !got; i++) { got = (bool)(await lk.ExecuteScalarAsync())!; if (!got) await Task.Delay(200); }
    if (!got) throw new InvalidOperationException("another serving instance holds the instance lock; refusing to start (single-instance constraint, review F10)");
}
if (testMode && conf.GetValue("Mimamsa:Test:ResetState", false))
{
    // TEST ONLY: disposable database state for repeatable journeys (accounts, sessions, withdrawals, policy witness)
    await using var c = await dataSource.OpenConnectionAsync();
    await using var cmd = new NpgsqlCommand("TRUNCATE app_sessions, app_users, audit_log, withdrawals, vault_copies, studio_versions, studio_documents, studio_notes; UPDATE serving_policy SET epoch = 1, digest = 'state-1'", c);
    await cmd.ExecuteNonQueryAsync();
}
await ledger.InitAsync(resetForTest: testMode && conf.GetValue("Mimamsa:Test:ResetLedger", false), createSchema: !schemaBySetup);
await policy.SyncCopiesAsync(generation.Documents.Values.Select(d => (d.DocId, d.CopySha, d.CopyBytes))
    .Concat(generation.HeldCopies.Values.Where(h => !generation.Documents.ContainsKey(h.DocId) || generation.Documents[h.DocId].CopySha != h.Sha)
                                        .Select(h => (h.DocId, h.Sha, h.Bytes))));
var (withdrawn, epoch, digest) = await policy.LoadAsync();
state.Load(withdrawn, epoch, digest);
// C15 WP3: derive the generation's legal knowledge graph, publish it atomically (skipped when the identical graph is
// already published) and verify it. A failure leaves the graph routes unavailable (503); the rest of the service is
// unaffected. Eligibility is applied per request, never baked into the stored graph.
try
{
    phase.Restart();
    var graph = Mimamsa.Core.Graph.GraphBuilder.Build(generation);
    var graphDb = new Mimamsa.Core.Graph.GraphStore(dataSource);
    if (!schemaBySetup) await graphDb.EnsureSchemaAsync();
    var published = await graphDb.PublishAsync(graph);
    var (ok, detail) = await graphDb.VerifyAsync(graph);
    if (ok) { app0.Graph = graph; app0.GraphDb = graphDb; }
    log.LogInformation("legal knowledge graph {State}: {Detail} ({Ms} ms)", ok ? (published ? "published" : "already published") : "FAILED VERIFICATION", detail, phase.ElapsedMilliseconds);
    graph = null!;   // V3A-16: this local crosses awaits (a field of Main's state machine); app0 owns the start-up graph
}
catch (Exception ex) { log.LogWarning("legal knowledge graph not available: {Error}", ex.GetType().Name); }
DeliveryTrace.Start(testMode ? conf["Mimamsa:Trace:Path"] : null);
DeliveryTrace.Emit("boot", "witness", new { epoch = state.Epoch, digest = state.Digest, instance = ledger.InstanceId });
if (testMode)
    foreach (var spec in conf.GetSection("Mimamsa:Test:Users").Get<string[]>() ?? Array.Empty<string>())
    {
        var parts = spec.Split(':', 3);
        await identity.CreateUserAsync(parts[0], parts[1], parts[2], iterations: 100_000);
    }
else if (await identity.UserCountAsync() == 0)
    log.LogWarning("no accounts exist; create one with: Mimamsa.Web --add-user <name> Admin (password on stdin)");
log.LogInformation("generation {Gen} loaded: {Docs} documents, {Passages} passages indexed, load issues {Issues}",
    generation.GenerationId, generation.Documents.Count, index.N, generation.LoadIssues.Count == 0 ? "none" : string.Join(",", generation.LoadIssues.Select(kv => kv.Key + "=" + kv.Value)));
if (research is not null)
    log.LogWarning("V3 research layer ON (research leads, not legal authority): evidence states {Evidence}, treatment feed {Treatments}, MIML locators {Miml}, MIML text path not enabled",
        research.Evidence is null ? "off" : "loaded", ResearchSurface.TreatmentFeedState, research.Locators is null ? "off" : "loaded");
log.LogInformation("passage BM25: b {B}, index average passage length {AvgLen}{Override}", Mimamsa.Core.Search.SearchIndex.B,
    index.AvgLen.ToString("R", System.Globalization.CultureInfo.InvariantCulture),
    Mimamsa.Core.Search.SearchIndex.ExperimentalAvgLen is { } ov ? " (EXPERIMENT override " + ov.ToString(System.Globalization.CultureInfo.InvariantCulture) + ")" : "");
log.LogInformation("text store: {Kind}{Path}", generation.Text.Kind, generation.Text.StorePath is { } tpath ? " at " + tpath : "");
log.LogInformation("start-up phases: generation load and re-hash {LoadMs} ms, index build {IndexMs} ms, hybrid {HybridMs} ms, process {ProcMs} ms",
    generationLoadMs, indexBuildMs, hybridMs, (long)(DateTime.Now - System.Diagnostics.Process.GetCurrentProcess().StartTime).TotalMilliseconds);
// C14 S4: numbers-only process diagnostics for benchmarks. Off unless Mimamsa:Diagnostics:Enabled=true; returns no
// content, ids or queries. ?gc=1 forces a full blocking compacting GC first (to separate retention from leaks).
// Integration hardening: unauthenticated, so answered only to loopback callers (a LAN caller could otherwise force
// blocking full GCs with ?gc=1); a warning is logged whenever it is enabled.
Func<object?> textStats = () => generation.Text.Stats();   // C16 Stage 3: the current generation's under activation
// C16 review (INT-2.7b): the dense admission options of the serving generation's search service (numbers and a rule name only)
static object HybridStats(HybridOptions? o) => o is null ? null! : new { admission = o.Admission, admit_k = o.AdmitK };
Func<object?> hybridStats = () => HybridStats(search?.Hybrid);
if (conf.GetValue("Mimamsa:Diagnostics:Enabled", false))
{
    app.Logger.LogWarning("diagnostics endpoint /api/diag/memory is enabled (loopback callers only; benchmarks only)");
    app.MapGet("/api/diag/memory", (HttpContext ctx) =>
    {
        if (ctx.Connection.RemoteIpAddress is not { } ip || !System.Net.IPAddress.IsLoopback(ip)) return Results.NotFound();
        if (ctx.Request.Query["gc"] == "1")
        {
            System.Runtime.GCSettings.LargeObjectHeapCompactionMode = System.Runtime.GCLargeObjectHeapCompactionMode.CompactOnce;
            GC.Collect(GC.MaxGeneration, GCCollectionMode.Forced, blocking: true, compacting: true);
            GC.WaitForPendingFinalizers();
            GC.Collect(GC.MaxGeneration, GCCollectionMode.Forced, blocking: true, compacting: true);
        }
        var gi = GC.GetGCMemoryInfo();
        var p = System.Diagnostics.Process.GetCurrentProcess();
        return Results.Json(new
        {
            working_set_mb = Math.Round(p.WorkingSet64 / 1048576.0, 1), private_mb = Math.Round(p.PrivateMemorySize64 / 1048576.0, 1),
            managed_heap_mb = Math.Round(GC.GetTotalMemory(false) / 1048576.0, 1), gc_heap_size_mb = Math.Round(gi.HeapSizeBytes / 1048576.0, 1),
            gc_committed_mb = Math.Round(gi.TotalCommittedBytes / 1048576.0, 1), gc_fragmented_mb = Math.Round(gi.FragmentedBytes / 1048576.0, 1),
            gc_server = System.Runtime.GCSettings.IsServerGC, gc_count_gen2 = GC.CollectionCount(2), cpu_s = Math.Round(p.TotalProcessorTime.TotalSeconds, 2),
            threads = p.Threads.Count, text_store = textStats(), search_hybrid = hybridStats(),
            // V3A-16 lifecycle observation (counts only): native handles, and released generation slots still reachable
            handles = p.HandleCount,
            released_slots = host?.ReleasedSlots() is { } rs ? new { tracked = rs.Tracked, slots_alive = rs.SlotsAlive, payloads_alive = rs.PayloadsAlive,
                                                                     services_alive = rs.ServicesAlive, releases_total = rs.ReleasesTotal, alive_mask = rs.AliveMask } : null,
        });
    });
}
_ = Task.Run(async () => { while (true) { try { await ledger.HeartbeatAsync(); } catch { } await Task.Delay(2000); } });
_ = Task.Run(async () =>
{
    while (true)
    {
        await Task.Delay(1000);
        try { await ledger.ReconcilePriorInstancesAsync(reconcileMinAge, DrainProbe.SocketSafe); } catch { }
    }
});

// ---- middleware: content-free request log, security headers, cache policy
app.Use(async (ctx, next) =>
{
    var sw = System.Diagnostics.Stopwatch.StartNew();
    var h = ctx.Response.Headers;
    h["X-Content-Type-Options"] = "nosniff";
    h["Referrer-Policy"] = "no-referrer";
    h["X-Frame-Options"] = "DENY";
    h["Cross-Origin-Opener-Policy"] = "same-origin";
    h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()";
    h["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; img-src 'self' data: blob:; " +
                                   "font-src 'self'; worker-src 'self' blob:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";
    var path = ctx.Request.Path.Value ?? "";
    bool isStatic = path.StartsWith("/assets/") || path.StartsWith("/vendor/");
    if (!isStatic) { h.CacheControl = "no-store"; h.Pragma = "no-cache"; }
    else h.CacheControl = "no-cache";
    // C14 F05: every API response names the serving-policy epoch at the moment it is sent, so the client notices a
    // withdrawal on its next request and re-checks the documents it has open.
    if (path.StartsWith("/api/")) ctx.Response.OnStarting(() => { ctx.Response.Headers["X-Mimamsa-Policy-Epoch"] = state.Epoch.ToString(System.Globalization.CultureInfo.InvariantCulture);
        // and the notices of the library this very request was answered from: the banner of an open page follows a change of library
        if ((ctx.Items[GenerationHost.SlotKey] is GenerationSlot gs ? gs.Services : activationConf ? null : app0) is { } sv) ctx.Response.Headers[Api.SiteNoticesHeader] = Api.SiteNoticeCodes(sv);
        return Task.CompletedTask; });
    // ChatGPT review of PR #80 (P1): a document whose stored text fails an integrity check is withheld with a controlled,
    // content-free response; nothing partial or cached of it is sent, and the log names only the route.
    try { await next(); }
    catch (TextIntegrityException) when (!ctx.Response.HasStarted)
    {
        log.LogWarning("text integrity failure on {Path}; document text withheld", ctx.GetEndpoint() is RouteEndpoint re ? re.RoutePattern.RawText : "unrouted");
        ctx.Response.Clear();
        ctx.Response.Headers.CacheControl = "no-store";
        ctx.Response.StatusCode = 503;
        await ctx.Response.WriteAsJsonAsync(new { state = "integrity_failure", notice = "The text of this document failed an integrity check and is withheld. The original can still be checked by an administrator." });
    }
    var ep = ctx.GetEndpoint() as RouteEndpoint;
    var route = ep?.RoutePattern.RawText ?? (isStatic ? "static" : "spa");
    if (!isStatic) log.LogInformation("request {Method} {Route} {Status} {Ms}ms", ctx.Request.Method, route, ctx.Response.StatusCode, sw.ElapsedMilliseconds);
});

// ---- C16 B06 (OFF unless Mimamsa:Activation:Enabled=true): the service as an activation PARTICIPANT.
// It serves the authenticated local control channel, refuses /api requests (503) while a transition or recovery is in
// progress, while the signed exclusion store is unhealthy, or while this process is not on the journal head, and pins
// {knowledge, model, exclusion sequence} per request.
// C16 Stage 3 (S3-D): IN-PROCESS GENERATION SWAP. Each served knowledge generation lives in a GenerationSlot; PREPARE
// loads and verifies the target's slot beside the serving one (old generation keeps serving), OPEN switches atomically,
// every request is pinned to the slot of its pin, and a previous slot is released when its last request goes. At most
// two slots are resident (disk text store and disk index required; see GenerationHost). The response boundary covers
// every surface (ActivationRouteInventory, ActivationBoundary); facets and totals are counted over surviving results.
bool activationEnabled = false;
// a production site is served only with activation on and without development trust, whatever the service's settings say
Mimamsa.Core.Activation.SiteKind.Check(new Mimamsa.Core.Activation.SiteLayout(site), production: activationConf && !conf.GetValue("Mimamsa:Activation:DevelopmentTrust", false));
if (activationConf)
{
    var actSite = new Mimamsa.Core.Activation.SiteLayout(site);
    var actInsp = new Mimamsa.Core.Activation.SiteInspector(actSite,
        Mimamsa.Core.Activation.ActivationCli.Reader(actSite, production: !conf.GetValue("Mimamsa:Activation:DevelopmentTrust", false)));
    var participant = new Mimamsa.Core.Activation.ActivationParticipant(actInsp)
    {
        // R1 restricted profile: one in-process generation change per process lifetime unless explicitly opted in
        // under development trust (V3A-16 open for repeated live switching).
        MaxLiveSwitches = Mimamsa.Core.Activation.RepeatedLiveSwitchingPolicy.Resolve(
            conf[Mimamsa.Core.Activation.RepeatedLiveSwitchingPolicy.Key], conf.GetValue("Mimamsa:Activation:DevelopmentTrust", false)),
    };
    if (participant.MaxLiveSwitches is null)
        log.LogWarning("UNQUALIFIED CAPABILITY ENABLED: repeated live generation switching ({Key}={Value}); development trust only (V3A-16 open)",
            Mimamsa.Core.Activation.RepeatedLiveSwitchingPolicy.Key, Mimamsa.Core.Activation.RepeatedLiveSwitchingPolicy.UnqualifiedEnabled);
    // 2.1 lexical-only releases: the semantic path (query embedding, dense candidates) runs only when this request's
    // pin allows it; otherwise search is lexical only.
    var semanticForRequest = new AsyncLocal<bool?>();
    var testPause = conf.GetValue("Mimamsa:Test:Enabled", false) && conf["Mimamsa:Test:PauseDir"] is { Length: > 0 } pd ? pd : null;
    var studio = app0.Studio;
    var secureCookies = conf.GetValue("Mimamsa:SecureCookies", false);
    var allowNoRegister = testMode && conf.GetValue("Mimamsa:Test:AllowNoRegister", false);

    // Boundary wiring of one generation's services: the single eligibility decision asks the boundary (so every surface
    // and the search engine's hidden-document predicate filter excluded copies), and the handlers' explicit checks.
    static void Wire(AppServices s, ActivationBoundary b, AsyncLocal<bool?> semantic)
    {
        s.Eligible.Boundary = b.ExcludedForCurrentRequest;
        s.ActivationExcluded = b.Excluded;
        s.ActivationExcludedNow = b.ExcludedNow;
        s.ActivationStreamPause = b.TestPauseAsync;
        s.Search.SemanticAllowed = () => semantic.Value ?? false;
    }
    static Action ReleaseOf(SearchIndex ix, GenerationStore g) => () => { ix.Release(); (g.Text as IDisposable)?.Dispose(); };

    // Load and verify one generation's services beside the serving ones (PREPARE / OPEN of a non-resident target). Any
    // failure throws: the host keeps no slot and the participant refuses (fail closed).
    GenerationSlot LoadSlot(string key)
    {
        var (genId, models) = SlotModelBinding.Parse(key);   // C16-IR97-01: (knowledge, model release)
        // C16 integration (S3-C x S3-D): a swapped-in generation is loaded exactly like the start-up one under activation:
        // as shipped, including copies marked `locally_excluded`; this slot's ActivationBoundary enforces the CURRENT
        // exclusion state on every surface (and the verified vector pack covers the release as shipped).
        var g = GenerationStore.Load(site, vault, textOptions, Console.WriteLine, generationId: genId, includeLocallyExcluded: true);
        var product = Mimamsa.Web.ReleaseProduct.Load(site, genId, k => conf[k]);
        var slotExp = product.Research ?? agentExp;
        Mimamsa.Web.QuotationPolicySettings.ApplyTo(product.Register ?? quotationPolicy, g, Console.WriteLine);
        SearchIndex? ix = null;
        try
        {
            if (g.GenerationId != genId) throw new InvalidOperationException("loaded another generation");
            var reg = allowNoRegister ? RestrictedRegister.Empty : RestrictedRegister.LoadRequired(conf["Mimamsa:RestrictedRegister"], g.Release.RegisterSha256);
            var elig = new Eligibility(g, state, reg, vault);
            ix = OpenIndex(g);
            // S3-B: only a verified vector pack; never passage embedding (lexical-only otherwise)
            ISemanticScorer? sem = embedder is null ? null : VerifiedScorer(g, ix, embedder, models);
            var box = new System.Runtime.CompilerServices.StrongBox<AppServices?>();
            var pix = ProvisionsFor(ix);
            var agentPix = pix is null && agentLane ? ProvisionIndex.Build(ix, false) : null;
            var ss = new SearchService(ix, HiddenVia(box))
            {
                // R1.1: as at start-up, from the pinned vector file (never embedded here); words only when it does not cover this generation
                AgentMeaning = MeaningFor(pix ?? agentPix, genId, product),
                Semantic = sem, Reranker = reranker,
                Headings = conf.GetValue("Mimamsa:Search:ProvisionHeadings", true) ? ProvisionHeadings.Build(ix) : null,
                // C16 integration (S3-D x S3-E): the same options as at start-up, including S3-E's Admission/AdmitK
                // (previously a swapped-in generation silently fell back to the "floor" rule)
                Hybrid = HybridOpts(),
                // V3 integration (S1 x C16 Stage 3): the same V3 S2/S3/S7/Q14 search options as at start-up, over this
                // generation's index. No provision hybrid here: it is refused under activation (see ProvisionsFor above).
                CaseNameExactOrder = conf.GetValue("Mimamsa:Search:CaseNameExactOrder", true),
                Provisions = pix,
                // as at start-up: without these a swapped-in generation lost the agent's statute lane and the display records
                AgentProvisions = agentPix,
                AgentLaneFirst = agentImproved, AgentPlainWords = agentImproved, AgentHeadingNamed = agentImproved,
    AgentGlossary = (slotExp.Vocab & 1) != 0 ? Mimamsa.Core.Search.LegalGlossary.LoadBuiltIn() : null,   // PREREG_VOC (dev only)
    AgentAbbreviations = (slotExp.Vocab & 2) != 0 ? Mimamsa.Hybrid.ProvisionMeaning.AbbreviationsSpelt : null,
                AgentMiml = agentManual, AgentMimlWeight = agentManual is null ? 0 : Mimamsa.Web.ResearchAgentHost.ImprovedManualWeight,
                AgentLaneDivisor = slotExp.LaneDivisor, AgentLaneMin = slotExp.LaneMin, AgentMeaningAdmissible = slotExp.MeaningAdmissible == 1,
                AgentTrace = candLog is null ? null : new Dictionary<int, string>(), AgentLaneTrace = candLog is null && slotExp.OwnProvision == 0 ? null : new List<string>(), AgentScoreTrace = candLog is null ? null : new Dictionary<int, double>(), AgentLaneOut = slotExp.Carry > 0 || slotExp.Rel >= 3 ? new List<(int, int, bool)>() : null, AgentAgreeOut = slotExp.Agree > 0 || slotExp.IlSplit > 0 || slotExp.RemSplit > 0 ? new List<(Mimamsa.Core.Search.ProvisionUnit, bool, int)>() : null, AgentLaneBelow = slotExp.Carry == 2 ? 2 : 0, AgentRelatedOut = slotExp.Rel is 1 or 2 ? new List<(int, double)>() : null, AgentRelatedOutgoing = slotExp.Rel == 2,   // D1 diagnostic: lane of each candidate (development only)
                BrowseProvisions = browsePages ? ProvisionIndex.Build(ix, false, forPages: true) : null,
                Glossary = GlossaryFor(pix),
                RelatedProvisions = conf.GetValue("Mimamsa:Search:RelatedProvisions", false),
            };
            var svc = box.Value = new AppServices
            {
                Generation = g, Search = ss, State = state, Policy = policy, Identity = identity, Ledger = ledger, Vault = vault,
                Eligible = elig, TestMode = testMode, SecureCookies = secureCookies, Studio = studio, Commander = new Mimamsa.Core.Commander.TocCommanderSource(g),
                Product = product, Research = research,   // V3 item 7: process-wide, immutable; eligibility is this generation's
            };
            policy.SyncCopiesAsync(g.Documents.Values.Select(d => (d.DocId, d.CopySha, d.CopyBytes))
                .Concat(g.HeldCopies.Values.Where(h => !g.Documents.ContainsKey(h.DocId) || g.Documents[h.DocId].CopySha != h.Sha).Select(h => (h.DocId, h.Sha, h.Bytes))))
                .GetAwaiter().GetResult();
            // the graph is part of the verified services: a target whose graph does not publish and verify is refused
            var graph = Mimamsa.Core.Graph.GraphBuilder.Build(g);
            var graphDb = new Mimamsa.Core.Graph.GraphStore(dataSource);
            if (!schemaBySetup) graphDb.EnsureSchemaAsync().GetAwaiter().GetResult();
            graphDb.PublishAsync(graph).GetAwaiter().GetResult();
            var (ok, _) = graphDb.VerifyAsync(graph).GetAwaiter().GetResult();
            if (!ok) throw new InvalidOperationException("graph failed verification");
            svc.Graph = graph; svc.GraphDb = graphDb;
            var b = new ActivationBoundary(participant, g, testPause);
            Wire(svc, b, semanticForRequest);
            return new GenerationSlot { Id = genId, Models = models, SemanticBound = sem is not null, Services = svc, Boundary = b, OnRelease = ReleaseOf(ix, g), Payload = g };
        }
        catch
        {
            ix?.Release();
            (g.Text as IDisposable)?.Dispose();
            throw;
        }
    }

    host = new GenerationHost(LoadSlot)
    {
        MaxResident = 2,
        MaxLoadAttempts = participant.MaxLiveSwitches,   // R1: residency-level cap, independent of the participant's count
        BudgetWait = TimeSpan.FromSeconds(Math.Max(0, conf.GetValue("Mimamsa:Activation:SwapBudgetWaitSec", 30))),
        Log = m => log.LogInformation("{Message}", m),
        ModelPart = m => embedder is null ? null : m,   // C16-IR97-01: slots are (knowledge, model release) when semantics are served
    };
    // The generation loaded at start-up is the first slot (the journal head when the site is OPEN).
    var initialBoundary = new ActivationBoundary(participant, generation, testPause);
    Wire(app0, initialBoundary, semanticForRequest);
    if (initialServable)
        host.Install(new GenerationSlot { Id = generation.GenerationId, Models = host.ModelPart(initialModels), SemanticBound = semantic is not null,
                                          Services = app0, Boundary = initialBoundary, OnRelease = ReleaseOf(index, generation), Payload = generation });
    initialBoundary = null!;   // V3A-16: the start-up slot owns it; no Main local may keep the start-up generation reachable
    host.AttachTo(participant);
    // R1 (Fable review 2): the generation loaded above is this process's first generation even if LoadHead fails now
    // (models: the pair bound at start-up when semantic, else the MODELS pointer, which a lexical slot does not depend on)
    var startupModels = initialModels ?? actSite.ReadPointer("MODELS");
    participant.SeedStartupGeneration(generation.GenerationId, startupModels);
    if (!initialServable) host.ExemptStartupLoad(host.KeyFor(generation.GenerationId, startupModels));   // R1 re-review N1
    participant.LoadHead();
    var channel = new Mimamsa.Core.Activation.ControlChannelServer(new Mimamsa.Core.Activation.ControlChannelOptions
    {
        PipeName = conf["Mimamsa:Activation:Pipe"] is { Length: > 0 } pn ? pn : "mimamsa-activation",
        Secret = Mimamsa.Core.Activation.ControlChannelOptions.LoadSecret(conf["Mimamsa:Activation:KeyFile"] is { Length: > 0 } kf ? kf : actSite.ChannelKeyPath),
        AllowedSids = Mimamsa.Core.Activation.ControlChannelOptions.ParseSids(conf["Mimamsa:Activation:AllowedSids"]),   // R1.1 5.6
    }, participant) { Log = m => log.LogWarning("{Message}", m) };
    channel.Start();
    app.Lifetime.ApplicationStopping.Register(() => channel.DisposeAsync().AsTask().Wait(2000));
    log.LogInformation("activation participant enabled (serving: {Serving}, semantic search: {Semantic}, in-process swap: on, resident limit {Limit}, live switches per process: {MaxSwitches})",
        participant.IsServing(), participant.SemanticSearchAvailable(), host.MaxResident, participant.MaxLiveSwitches?.ToString() ?? "unlimited (unqualified)");
    var h = host;
    textStats = () => h.Current?.Services?.Generation.Text.Stats();
    hybridStats = () => HybridStats(h.Current?.Services?.Search.Hybrid);   // INT-2.7b: the serving generation's slot
    activationEnabled = true;
    app.Use(async (ctx, next) =>
    {
        // non-API paths are the static UI (wwwroot assets, SPA shell, /health): no document-derived content
        if (!ctx.Request.Path.StartsWithSegments("/api")) { await next(); return; }
        var cls = ActivationRouteInventory.Classify(ctx.GetEndpoint());
        Mimamsa.Core.Activation.ReaderPin pin;
        try { pin = participant.Pin(); }
        catch (Mimamsa.Core.Activation.ActivationRefused)
        {
            ctx.Response.StatusCode = 503;
            ctx.Response.Headers.RetryAfter = "5";
            await ctx.Response.WriteAsJsonAsync(!participant.IsServing(out var why) && why == "RESTART_REQUIRED"
                ? new { state = "activation_not_serving", restart_required = true }
                : (object)new { state = "activation_not_serving" });
            return;
        }
        // the request is pinned to exactly the slot of its pin: no request mixes generations
        var slot = h.Acquire(h.KeyFor(pin.Knowledge, pin.Models));   // C16-IR97-01: the slot of the pin's knowledge AND model
        if (slot is null)
        {
            participant.Unpin(pin);
            ctx.Response.StatusCode = 503;
            ctx.Response.Headers.RetryAfter = "1";
            await ctx.Response.WriteAsJsonAsync(new { state = "activation_not_serving" });
            return;
        }
        ctx.Items[ActivationBoundary.PinKey] = pin;
        ctx.Items[GenerationHost.SlotKey] = slot;
        ActivationBoundary.Request.Value = ctx;
        semanticForRequest.Value = pin.SemanticSearch && slot.SemanticBound;   // only with a scorer bound to the pin's model
        ctx.Response.Headers["X-Mimamsa-Generation"] = slot.Id;   // content-free: which generation answered
        try
        {
            if (cls == RouteClass.Refused)
            {
                ctx.Response.StatusCode = 503;
                ctx.Response.Headers.CacheControl = "no-store";
                await ctx.Response.WriteAsJsonAsync(new { state = "not_available_under_activation" });
                return;
            }
            if (cls is not (RouteClass.Boundary or RouteClass.BoundaryPrivate)) { await next(); return; }   // ContentFree, ProtectiveAction, BoundaryStreaming
            var original = ctx.Response.Body;
            using var buffer = new MemoryStream();
            ctx.Response.Body = buffer;
            try { await next(); }
            finally { ctx.Response.Body = original; }
            await slot.Boundary!.TestPauseAsync(ctx);
            if (slot.Boundary.MayCommit(ctx, buffer.GetBuffer().AsSpan(0, (int)buffer.Length), scanBody: cls == RouteClass.Boundary))
            {
                ctx.Response.ContentLength = buffer.Length;
                buffer.Position = 0;
                await buffer.CopyToAsync(original);
                return;
            }
            // linearised after an exclusion acceptance: nothing of the buffered response is sent
            var path = ctx.Request.Path;
            bool document = path.StartsWithSegments("/api/documents") || path.StartsWithSegments("/api/cite") || path.StartsWithSegments("/api/v2");
            ctx.Response.Clear();
            ctx.Response.Headers.CacheControl = "no-store";
            ctx.Response.Headers["X-Mimamsa-Generation"] = slot.Id;
            if (!document) ctx.Response.Headers.RetryAfter = "1";
            ctx.Response.StatusCode = document ? 404 : 503;
            await ctx.Response.WriteAsJsonAsync(document ? new { state = "unavailable", notice = Api.NotAvailable }
                                                         : (object)new { state = "results_changed", notice = "Results changed while the request ran; try again." });
        }
        finally
        {
            ActivationBoundary.Request.Value = null;
            h.ReleaseLease(slot);
            participant.Unpin(pin);
        }
    });
}

app.UseDefaultFiles();
var types = new Microsoft.AspNetCore.StaticFiles.FileExtensionContentTypeProvider();
types.Mappings[".mjs"] = "text/javascript"; types.Mappings[".bcmap"] = "application/octet-stream";
types.Mappings[".pfb"] = "application/octet-stream"; types.Mappings[".icc"] = "application/vnd.iccprofile"; types.Mappings[".wasm"] = "application/wasm";
app.UseStaticFiles(new StaticFileOptions { ServeUnknownFileTypes = false, ContentTypeProvider = types });
Api.ProvisionViewOn = conf.GetValue(Api.ProvisionViewKey, false);      // R1.1 annotated provision view: off by default
Api.Map(app, research);
ProtectedDelivery.Map(app);
app.MapFallback(async ctx =>
{
    if (ctx.Request.Path.StartsWithSegments("/api")) { ctx.Response.StatusCode = 404; return; }
    ctx.Response.ContentType = "text/html; charset=utf-8";
    await ctx.Response.SendFileAsync(Path.Combine(app.Environment.WebRootPath, "index.html"));
});
if (activationEnabled)
{
    // C16-CP1-01: every mapped endpoint must be classified before the activation-managed service may start.
    var unclassified = ActivationRouteInventory.Unclassified(((IEndpointRouteBuilder)app).DataSources.SelectMany(d => d.Endpoints));
    if (unclassified.Count > 0)
    {
        log.LogCritical("activation: unclassified routes {Routes}; refusing to start", string.Join(", ", unclassified));
        return 3;
    }
    log.LogInformation("activation: route inventory complete ({Count} classified routes)", ActivationRouteInventory.Routes.Count);
    // C16 Stage 3: drop every start-up reference to the first generation, so that once it is swapped out and its last
    // request is gone, the GenerationHost's release frees it (the host's slot is then its only owner).
    generation = null!; index = null!; app0 = null!; search = null!; eligibility = null!; appBox = null!; semantic = null;
    provisionIndex = null; provisionSemantic = null;   // V3 integration: S1's start-up provision index holds the first index
}
// V3A-16 (lifecycle testing): the top-level Main runs once, so its body stays unoptimised (tier-0) code, whose stack
// temporaries and locals are reported live until the frame returns. With the blocking app.Run() that frame lived for the
// whole process and kept the start-up generation's slot (and its AppServices, GenerationStore, boundary and text store
// objects) reachable after it had been swapped out and released: observed in Debug AND Release (real web process, heap
// dump: the released slot on the stack of Main's MoveNext). Awaiting RunAsync returns from that frame; what crosses the
// await is only what the state machine hoists, and the start-up references among those are nulled above.
await app.RunAsync();
return 0;

public partial class Program;
