// R1 M2: the AI research endpoint. Mapped only when Mimamsa:Research:Agent:Enabled is "true".
//   POST /api/research/ask  {question}  → ResearchAnswer (verified verbatim passages; optional labelled synthesis)
//   GET  /api/research/agent/status     → switch, model and synthesis state
// Retrieval is the app's own search (eligibility + activation boundary). Quotation checks use the served copy now
// (VisibleDocument, BoundaryExcluded, access marking), so an excluded or withdrawn copy can never be quoted. One
// generation runs at a time (bounded memory); others wait up to the queue timeout and are then refused as busy.
using System.Text.Json.Nodes;
using Mimamsa.Core.Research;
using Mimamsa.Core.Research.Agent;
using Mimamsa.Core.Statutes;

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

    public static AgentOptions OptionsFor(bool synthesis, bool improved, Func<string, bool>? namesProvision, Func<string, IReadOnlyList<string>>? printedWords = null, int reserveJudgments = ImprovedJudgments, int pool = 0) => improved
        ? new AgentOptions { SynthesisEnabled = synthesis, ReserveJudgments = reserveJudgments, HitsPerQuery = pool > 0 ? pool : 8, MaxCandidates = pool > 0 ? pool : 12, KeepLeadProvision = true, NamesProvision = namesProvision, ModelSelects = false, PrintedWords = printedWords ?? Mimamsa.Core.Search.PlainWords.For }
        : new AgentOptions { SynthesisEnabled = synthesis };

    /// R1.1 notices beside an answer and law-status labels on its passages. Off by default until the design is accepted.
    public bool NoticesEnabled { get; }
    public bool SynthesisEnabled { get; }
    /// R1.1 retrieval experiment settings (development only; defaults are the frozen values).
    public AgentExperiment Experiment { get; }
    public string? ModelPath { get; }
    public string ModelState { get; private set; } = "none";
    public IssuedPackRegistry Registry { get; }
    readonly Func<string, ILocalModel>? _factory;
    readonly SemaphoreSlim _one = new(1, 1);
    readonly Lazy<ILocalModel?> _model;

    public ResearchAgentHost(Func<string, string?> conf, Func<string, ILocalModel>? modelFactory)
    {
        SynthesisEnabled = string.Equals(conf(SynthesisKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);
        NoticesEnabled = string.Equals(conf(NoticesKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);
        Experiment = AgentExperiment.From(conf, string.Equals(conf("Mimamsa:Activation:Enabled")?.Trim(), "true", StringComparison.OrdinalIgnoreCase));
        ModelPath = conf(ModelPathKey) is { Length: > 0 } mp && string.IsNullOrEmpty(conf(ResearchProfile.FileKey)) ? mp : null;   // a profile: see ModelFor
        // the limits can be lowered in test mode only, to test what happens when they are reached
        int Limit(string key, int d) => string.Equals(conf("Mimamsa:Test:Enabled")?.Trim(), "true", StringComparison.OrdinalIgnoreCase) && int.TryParse(conf(key), out var n) ? n : d;
        Registry = new(Limit("Mimamsa:Test:PacksHeld", 10_000), Limit("Mimamsa:Test:PacksPerUser", 200));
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
    /// A research profile was evaluated with searches planned by rules. A language model would add searches nobody evaluated, so with a
    /// profile, the served release's or one started by name, none is used or even loaded, whatever the site's settings say.
    public ILocalModel? ModelFor(ReleaseProduct product) => product.Research is null ? Model : null;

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
    /// Whether words of this page may be shown NOW: the same questions delivery asks of a quotation in the evidence pack.
    public bool MayShow(string docId, int page) => s.VisibleDocument(docId) is { } d && Page(docId, d.CopySha, page) is { Servable: true, QuotingPermitted: true };
    /// A printed text beside the answer, not in its evidence pack: never with its words when the answer itself is withheld.
    public Mimamsa.Core.Statutes.RelationEvidence? Beside(Mimamsa.Core.Statutes.RelationEvidence? e, bool withheld) =>
        e?.Now(!withheld && MayShow(e.DocId, e.Page) ? s.VisibleDocument(e.DocId) : null);
}

public static partial class Api
{
    /// PD-JB-01, evaluation only: the court passages the page shows in a closed block below the law. None without the option, and
    /// none when the question names a held judgment: that judgment then stands in the open list.
    public static List<string>? CourtPassagesApart(AgentExperiment e, Func<bool> namesCase, IEnumerable<(string Ref, bool Court)> shown)
        => e.JudgmentsApart == 1 && shown.Where(x => x.Court).Select(x => x.Ref).ToList() is { Count: > 0 } apart && !namesCase() ? apart : null;

    // PREREG_A (dev only): the scope table and rank terms are loaded once per process
    static Mimamsa.Core.Search.Applicability? _applicability;
    static readonly object _applicabilityLock = new();
    static Mimamsa.Core.Search.Applicability? ApplicabilityOf(AgentExperiment e)
    {
        if (e.Applicability is not (1 or 2)) return null;
        lock (_applicabilityLock) return _applicability ??= Mimamsa.Core.Search.Applicability.Load(e.ScopeTable, e.RankTerms);
    }
    // PREREG_A3: provision-fact notes, loaded once per table file (2.2: each release has its own)
    static readonly Dictionary<(string, int), Mimamsa.Core.Search.ProvisionFacts> _facts = new();
    public static Mimamsa.Core.Search.ProvisionFacts? FactsOf(AgentExperiment e)
    {
        if (e.Applicability is not (3 or 4 or 5)) return null;
        lock (_applicabilityLock) return _facts.TryGetValue((e.FactsTable, e.Applicability), out var f) ? f : _facts[(e.FactsTable, e.Applicability)] = Mimamsa.Core.Search.ProvisionFacts.Load(e.FactsTable, e.Applicability >= 4, headingAware: e.Applicability == 5);
    }

    // PREREG_RL: the remedy-lane table, loaded once per table file (2.2: each release has its own)
    static readonly Dictionary<string, Mimamsa.Core.Search.RemedyLane> _remedy = new(StringComparer.Ordinal);
    public static Mimamsa.Core.Search.RemedyLane? RemedyOf(AgentExperiment e)
    {
        if (e.RemedyTable.Length == 0) return null;
        lock (_applicabilityLock) return _remedy.TryGetValue(e.RemedyTable, out var r) ? r : _remedy[e.RemedyTable] = Mimamsa.Core.Search.RemedyLane.Load(e.RemedyTable);
    }
    static Mimamsa.Core.Search.RemedyLane? _implement;
    static Mimamsa.Core.Search.RemedyLane? ImplementOf(AgentExperiment e)
    {
        if (e.ImplementTable.Length == 0) return null;
        lock (_applicabilityLock) return _implement ??= Mimamsa.Core.Search.RemedyLane.Load(e.ImplementTable) is var l && e.ImplementKinds > 0 ? WithOperative(l) : Mimamsa.Core.Search.RemedyLane.Load(e.ImplementTable);
    }
    static Mimamsa.Core.Search.RemedyLane WithOperative(Mimamsa.Core.Search.RemedyLane l) { l.OperativeOnly = true; return l;
    }
    // PREREG_XR (dev only): RT1 edges (rt1_extract.py) of class exception, proviso or limitation, by referrer unit id
    public sealed record RefEdge(string Target, string Class, string Cue);
    static Dictionary<string, List<RefEdge>>? _refs;
    static Dictionary<string, List<RefEdge>>? RefsOf(AgentExperiment e)
    {
        if (e.RefTable.Length == 0) return null;
        lock (_applicabilityLock) return _refs ??= File.ReadLines(e.RefTable).Where(l => l.Trim().Length > 0).Select(l => System.Text.Json.Nodes.JsonNode.Parse(l)!)
            .Where(n => (string)n["class"]! is "exception" or "proviso" or "limitation")
            .GroupBy(n => (string)n["referrer"]!, StringComparer.Ordinal)
            .ToDictionary(g => g.Key, g => g.Select(n => new RefEdge((string)n["target"]!, (string)n["class"]!, (string)n["cue"]!)).ToList(), StringComparer.Ordinal);
    }
    static Dictionary<string, List<(string Other, string Class)>>? _rtAll;   // PREREG_A1: every RT1 edge, both directions
    static Dictionary<string, List<(string Other, string Class)>>? RtAllOf(AgentExperiment e)
    {
        if (e.RefTable.Length == 0) return null;
        lock (_applicabilityLock)
        {
            if (_rtAll is not null) return _rtAll;
            var d = new Dictionary<string, List<(string, string)>>(StringComparer.Ordinal);
            foreach (var n in File.ReadLines(e.RefTable).Where(l => l.Trim().Length > 0).Select(l => System.Text.Json.Nodes.JsonNode.Parse(l)!))
            {
                string a = (string)n["referrer"]!, b = (string)n["target"]!, c = (string)n["class"]!;
                (d.TryGetValue(a, out var la) ? la : d[a] = new()).Add((b, c));
                (d.TryGetValue(b, out var lb) ? lb : d[b] = new()).Add((a, c));
            }
            return _rtAll = d;
        }
    }
    static readonly Lazy<Mimamsa.Core.Search.LegalGlossary> _glossary = new(Mimamsa.Core.Search.LegalGlossary.LoadBuiltIn);
    static string UnitLabel(Mimamsa.Core.Search.ProvisionUnit u) => (u.Kind switch { "r" => "rule ", "reg" => "regulation ", _ => "section " }) + u.Number + " of " + u.DocTitle.Trim();
    static Mimamsa.Core.Search.RemedyLane? _disposal;
    static Mimamsa.Core.Search.RemedyLane? DisposalOf(AgentExperiment e)
    {
        if (e.DisposalTable.Length == 0) return null;
        lock (_applicabilityLock) return _disposal ??= Mimamsa.Core.Search.RemedyLane.Load(e.DisposalTable);
    }
    // the words that name a remedy's proceeding in its own text (for its quote span)
    static string RemedyWords(string obj) => obj switch { "court-martial" => "court-martial court martial", "service matter" => "service matter", _ => obj };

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

    public const int NamedShown = 4;
    /// The provisions a question names by number and instrument: those that can be shown, and a notice for each that cannot. A number
    /// without an instrument is left alone: which one is meant is not guessed.
    static string Letters(string t) => string.Concat(t.Where(char.IsLetterOrDigit)).ToLowerInvariant();
    static (IReadOnlyList<AskedProvision> Shown, IReadOnlyList<NamedMissing> Missing, IReadOnlyList<string> Titles, IReadOnlyList<string> ReadAs) NamedIn(AppServices s, Mimamsa.Core.Search.SearchIndex ix, Func<string, bool> seen, string question)
    {
        var shown = new List<AskedProvision>(); var missing = new List<NamedMissing>(); var titles = new List<string>(); var readAs = new List<string>();   // titles: held instruments the question names; readAs: how an uncertain name was read
        if (PagesOf(s) is not { } pix) return (shown, missing, titles, readAs);
        var done = new HashSet<string>(StringComparer.Ordinal);
        var text = Mimamsa.Core.Search.ProvisionReferences.EachNumbered(question);
        var refs = Mimamsa.Core.Search.ProvisionReferences.Resolve(text, ix.Resolver, pix.Catalog, id => !seen(id)).References;
        if (refs.Count == 0) return (shown, missing, titles, readAs);
        var spans = refs.Select(o => (o.Start, o.End)).Distinct().OrderBy(x => x.Start).ToList();
        var instruments = new Mimamsa.Core.Search.InstrumentNames(s.Generation.Documents.Values.Where(d => seen(d.DocId)));
        var beside = instruments.Beside(text, spans);
        var notHeld = s.Search.NotHeldInstruments(question).Select(Letters).ToList();
        foreach (var o in refs)
        {
            var name = o.ImpliedBy is null ? beside[spans.IndexOf((o.Start, o.End))] : new Mimamsa.Core.Search.InstrumentNames.Reading(Mimamsa.Core.Search.InstrumentNames.Fit.None, [], "");
            if (name.Fit == Mimamsa.Core.Search.InstrumentNames.Fit.None && o.InstrumentState == "not_named" && name.Phrase.Length == 0) continue;
            if (o.InstrumentTitle is not null) titles.Add(o.InstrumentTitle);
            void Say(string message, string? link) { if (done.Add("?" + o.Label + name.Phrase + string.Join(' ', o.InstrumentWords))) missing.Add(new(o.Label, message, link)); }
            string Held() => string.Join("; ", name.Docs.Select(d => d.Title ?? d.DocId).Distinct().Take(6));
            void ReadAs(string held)
            {
                string said = $"“{name.Phrase}” is read as {held}. If you meant another instrument, give its full name and year.";
                if (!readAs.Contains(said)) readAs.Add(said);
            }
            string DocLink() => $"/d/{Uri.EscapeDataString(name.Docs[0].DocId)}";
            if (name.Neighbours && name.Docs.Count > 0 && (o.Word == "Section") != (name.Docs[0].DocType == "act"))   // "section 45 of the X Act and rule 22": which Rules is not said
            {
                Say($"The question does not say which instrument {o.Label} belongs to. Give the name of the {(o.Word == "Rule" ? "Rules" : o.Word == "Section" ? "Act" : "Regulations")} to see it.", null);
                continue;
            }
            var choice = o.State == "resolved" ? o.Units : o.Reason == "several_copies" ? o.Candidates : [];
            switch (name.Fit)
            {
                case Mimamsa.Core.Search.InstrumentNames.Fit.Other:     // "the X Act of Pakistan": never answered from the X Act
                    titles.Add(name.Phrase);
                    Say($"No instrument is catalogued here as “{name.Phrase}”. {o.Label} is not taken from {Held()}, which is another instrument.", null);
                    continue;
                case Mimamsa.Core.Search.InstrumentNames.Fit.Differs:   // "Part I" when only Part II is held
                    titles.Add(name.Phrase);
                    Say($"No instrument is catalogued here as “{name.Phrase}”. What is catalogued is: {Held()}. {o.Label} is not taken from it, because the year, part or volume you gave does not match what is recorded for it. The one you named may be held under another title: search for its words.", name.Docs.Select(d => d.DocId).Distinct().Count() == 1 ? DocLink() : null);
                    continue;
                case Mimamsa.Core.Search.InstrumentNames.Fit.Several when !choice.Any(u => name.Docs.Any(d => d.DocId == u.DocId)):
                    titles.Add(name.Phrase);
                    Say($"“{name.Phrase}” fits more than one instrument held here: {Held()}. Give its full name and year to see {o.Label}.", null);
                    continue;
                case Mimamsa.Core.Search.InstrumentNames.Fit.Held:
                {
                    titles.Add(name.Phrase);
                    if (name.Unexplained) ReadAs(Held());
                    var at = pix.Units.Where(u => u.Number.Equals(o.Number, StringComparison.OrdinalIgnoreCase) && name.Docs.Any(d => d.DocId == u.DocId))
                                      .OrderBy(u => o.Units.Any(x => x.Id == u.Id) ? 0 : 1).ThenBy(u => Mimamsa.Core.Legal.LegalIdentifierResolver.PrimaryRank(s.Generation.Documents[u.DocId])).ThenBy(u => u.DocId, StringComparer.Ordinal).ToList();
                    string want = o.Word == "Section" ? "s" : o.Word == "Rule" ? "r" : "para";
                    var fits = at.Where(u => u.Kind == want || want == "para" && u.Kind is not ("s" or "r")).ToList();
                    if (fits.Select(u => instruments.PartOf(s.Generation.Documents[u.DocId])).Distinct().Count() > 1)
                    {
                        Say($"{o.Label} is printed in more than one part of that set: {string.Join("; ", fits.Select(u => u.DocTitle).Distinct())}. Say which part or volume you mean.", ProvisionPage(fits[0]));
                        continue;
                    }
                    if (fits.Count == 0 && at.Count > 0)
                    {
                        Say($"{at[0].DocTitle} has no {o.Label.ToLowerInvariant()}: its provisions are {(at[0].Kind == "s" ? "sections" : at[0].Kind == "r" ? "rules" : "paragraphs or regulations")}. The link opens number {o.Number}.", ProvisionPage(at[0]));
                        continue;
                    }
                    choice = fits;
                    break;
                }
            }
            if (choice.Any(u => done.Contains(u.Id))) continue;
            var found = choice.Where(u => seen(u.DocId)).Select(u => (Unit: u, At: ProvisionRemainder.OnItsPage(s.Generation.Documents[u.DocId], u)))
                              .Where(x => x.At is not null).Select(x => (x.Unit, At: x.At!.Value, First: FirstOf(ix, x.Unit, x.At!.Value.Start))).FirstOrDefault(x => x.First is not null);
            if (found.First is not null)
            {
                foreach (var u in choice) done.Add(u.Id);
                // found from the words alone, while the name as written fits no title: said, never silent
                if (name.Fit == Mimamsa.Core.Search.InstrumentNames.Fit.None && name.Phrase.Length > 0) ReadAs(found.Unit.DocTitle);
                if (shown.Count < NamedShown) shown.Add(new AskedProvision(found.First, found.At.Start, found.At.End, found.At.GoesOn, found.At.NextEnd));
                else missing.Add(new(o.Label, $"{o.Label} of {found.Unit.DocTitle} is held here but is not quoted: only the first {NamedShown} provisions named are.", ProvisionPage(found.Unit)));
                continue;
            }
            var docs = name.Fit == Mimamsa.Core.Search.InstrumentNames.Fit.Held ? name.Docs.OrderBy(d => d.DocId.Length).ThenBy(d => d.DocId, StringComparer.Ordinal).ToList()
                : s.Generation.Documents.Values.Where(d => o.InstrumentTitle is not null && seen(d.DocId) && d.Title == o.InstrumentTitle).OrderBy(d => d.DocId.Length).ThenBy(d => d.DocId, StringComparer.Ordinal).ToList();
            if (o.Reason == "kind_mismatch" && name.Fit != Mimamsa.Core.Search.InstrumentNames.Fit.Held) Say(o.Message, o.Candidates.Count > 0 ? ProvisionPage(o.Candidates[0]) : null);   // "rule 45 of the Army Act": the Act has sections
            else if (docs.Select(d => (d.Title, At: NotSeparated(s, seen, d.DocId, o.Number))).FirstOrDefault(x => x.At is not null) is { At: { } where } w) Say($"{w.Title}: {where.Notice}", where.Link);
            else if (docs.Count > 0)
                Say(choice.Count > 0 ? $"The text of {o.Label} of {docs[0].Title} could not be separated reliably."
                    : $"{o.Label} was not found in the copy of {string.Join("; ", docs.Select(d => d.Title).Distinct().Take(4))} held here. That does not show that there is no such provision.", choice.Count > 0 ? ProvisionPage(choice[0]) : $"/d/{Uri.EscapeDataString(docs[0].DocId)}");
            else if (o.State == "ambiguous" && o.InstrumentState != "not_named") Say(o.Message, null);
            else if (name.Phrase.Length > 0 && !notHeld.Any(n => Letters(name.Phrase).Contains(n, StringComparison.Ordinal) || n.Contains(Letters(name.Phrase), StringComparison.Ordinal)))   // that case has its own notice
                Say($"“{name.Phrase}” could not be matched to an instrument held here, so {o.Label} of it is not shown. It may be held under another title: search for its words.", null);
        }
        return (shown, missing, titles, readAs);
    }
    /// Named provisions that were found but could not be quoted exactly: said, with the page to read.
    static IEnumerable<NamedMissing> NotQuoted(AppServices s, IReadOnlyList<AskedProvision> asked, IReadOnlyList<EvidenceItem> evidence) =>
        asked.Where(a => !evidence.Any(e => e.DocId == a.First.DocId && e.Page == a.First.Page && e.Start == a.Start))
             .Select(a => new NamedMissing("", $"A provision you named is held in {s.Generation.Documents.GetValueOrDefault(a.First.DocId)?.Title ?? a.First.DocId}, page {a.First.Page}, but its words could not be quoted here. Read it on that page.",
                                           $"/d/{Uri.EscapeDataString(a.First.DocId)}?p={a.First.Page}"));
    static string ProvisionPage(Mimamsa.Core.Search.ProvisionUnit u) => ProvisionPage(u, ProvisionViewOn);
    /// The provision's own page, or its page of the document where the provision view is off and has no route.
    internal static string ProvisionPage(Mimamsa.Core.Search.ProvisionUnit u, bool view) => view
        ? $"/provision/{Uri.EscapeDataString(u.DocId)}/{Uri.EscapeDataString(u.Number)}" : $"/d/{Uri.EscapeDataString(u.DocId)}?p={u.StartPage}";
    static Mimamsa.Core.Generation.Passage? FirstOf(Mimamsa.Core.Search.SearchIndex ix, Mimamsa.Core.Search.ProvisionUnit u, int start) =>
        u.Passages.Select(k => ix.Passages[k]).Where(p => p.Page == u.StartPage).OrderBy(p => p.CharStart <= start && start < p.CharEnd ? 0 : 1).ThenBy(p => Math.Abs(p.CharStart - start)).FirstOrDefault();

    static void MapAgent(WebApplication app, ResearchAgentHost host)
    {
        app.MapGet("/api/research/agent/status", async (HttpContext ctx, AppServices s) =>
        {
            if (await User(ctx, s) is null) return Json(new { error = "auth" }, 401);
            return Json(new { enabled = true, model = s.Product.Research is null ? host.ModelState : "none (this release was evaluated without one)", model_path_configured = host.ModelPath is not null,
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
            var exp = s.Product.Research ?? host.Experiment;   // 2.2: the served release's evaluated profile
            int qmax = exp.QuestionMax;   // N1 (dev only): 1000 unless raised
            if (q.Length < 3 || q.Length > qmax) return Json(new { error = qmax == 1000 ? "question must be 3 to 1000 characters" : $"question must be 3 to {qmax:N0} characters" }, 400);
            var ix = s.Search.Index;
            var notQuotable = new UnquotedInstruments();
            var candTrace = CandidateLog.Path is null ? null : new List<object>();   // D1 diagnostic (development only)
            // exact provision-level measurement (development only, candidate log on): the provision units a passage lies in
            var unitPix = candTrace is null && exp.ClarifyTable.Length + exp.PresupposesTable.Length + exp.FactsTable.Length == 0 ? null : ProvisionsOf(s);
            string[]? UnitsOf(string docId, int page, int charStart) => unitPix?.UnitsAt(docId, page, charStart).Select(u => u.Id).ToArray();
            // a shown item's start is its quotation's offset on the page: find the passage that holds it, then that passage's units
            string[]? UnitsOfSpan(string docId, int page, int at)
            {
                if (unitPix is null) return null;
                for (int i = 0; i < ix.Passages.Count; i++)
                {
                    var p = ix.Passages[i];
                    if (p.Page == page && p.CharStart <= at && at < p.CharEnd && p.DocId == docId) return UnitsOf(docId, page, p.CharStart);
                }
                return [];
            }
            // a quotation widened upwards can begin in one provision and hold the start of the next, where it was found: both are named
            string[]? UnitsOfItem(EvidenceItem e) => UnitsOfSpan(e.DocId, e.Page, e.Start) is { } own && e.FoundAt is { } f ? own.Union(UnitsOfSpan(e.DocId, e.Page, f) ?? []).ToArray() : UnitsOfSpan(e.DocId, e.Page, e.Start);
            // passages outside the part their Act is held for: those some search led by meaning, less those any search found otherwise
            var outsidePart = new HashSet<string>(StringComparer.Ordinal); var foundOtherwise = new HashSet<string>(StringComparer.Ordinal);
            var carried = new Dictionary<string, (Mimamsa.Core.Generation.Passage Passage, int Rank, int Order)>(StringComparer.Ordinal);   // PREREG_LC (dev only)
            var searched = new List<string>(); var ruleLog = new List<object>();   // PREREG_ILS2 (dev only)
            var ruleRanks = new Dictionary<string, (IReadOnlyDictionary<string, int> Words, IReadOnlyDictionary<string, int> Meaning)>(StringComparer.Ordinal);
            var agreed = new List<(Mimamsa.Core.Search.ProvisionUnit Unit, string Query, bool ByMeaning, int Rank)>();   // PREREG_AG (dev only)
            var relatedTo = new Dictionary<string, (Mimamsa.Core.Generation.Passage Passage, double Score, int Order)>(StringComparer.Ordinal);   // PREREG_REL (dev only)
            var refAdded = new Dictionary<Mimamsa.Core.Generation.Passage, (string Label, string Class, string Cue)>();   // PREREG_XR (dev only)
            HashSet<string>? refShown = null;
            var askFound = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);   // PREREG_AQ2: the same for the questions' own lookups
            var laneFound = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);   // PREREG_OS (dev only): unit -> the searches whose statute lane held it
            IReadOnlyList<Mimamsa.Core.Generation.Passage> Retrieve(string query, int k, string? asked = null, bool ownLookup = false)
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
                // the same rule without recording refusals: for diagnostic and below-cut look-ups that must not change the reply's disclosures
                bool AdmitQuiet(int pi)
                {
                    var d = ix.Docs[ix.DocOf(pi)];
                    return !s.BoundaryExcluded(ctx, d.DocId, d.CopySha) && ((d.QuotingPermitted && d.AccessMarking is null) || AgentDiscoveryAllowed(d));
                }
                s.Search.AgentTrace?.Clear();
                s.Search.AgentLaneTrace?.Clear();
                s.Search.AgentLaneOut?.Clear(); s.Search.AgentRelatedOut?.Clear(); s.Search.AgentAgreeOut?.Clear();
                var pis = s.Search.AgentCandidates(query, k, ownLookup ? AdmitQuiet : Admit, asked ?? q, AdmitQuiet, q);
                foreach (var pi in pis) (s.Search.AgentOutsidePart.Contains(pi) ? outsidePart : foundOtherwise).Add(ix.Passages[pi].DocId + "#" + ix.Passages[pi].PassageId);
                if (ownLookup)
                {   // PREREG_AQ2: a question's own lookup is not one of the searches that agreement, section choice and the lanes count
                    foreach (var line in s.Search.AgentLaneTrace ?? [])
                    { var id = line.Split('|')[0]; (askFound.TryGetValue(id, out var by) ? by : askFound[id] = new(StringComparer.Ordinal)).Add(query); }
                    s.Search.AgentAgreeOut?.Clear(); s.Search.AgentRelatedOut?.Clear(); s.Search.AgentLaneOut?.Clear();
                    return pis.Select(pi => ix.Passages[pi]).ToList();
                }
                if (!searched.Contains(query)) searched.Add(query);
                if (exp.OwnProvision == 1)
                    foreach (var line in s.Search.AgentLaneTrace ?? [])
                    { var id = line.Split('|')[0]; (laneFound.TryGetValue(id, out var by) ? by : laneFound[id] = new(StringComparer.Ordinal)).Add(query); }
                if (s.Search.AgentAgreeOut is { Count: > 0 } agOut)   // PREREG_AG: read here, before the diagnostic call below adds its own
                {
                    foreach (var (u, byMeaning, rank) in agOut) agreed.Add((u, query, byMeaning, rank));
                    agOut.Clear();
                }
                if (s.Search.AgentRelatedOut is { Count: > 0 } rout)   // PREREG_REL: each related provision's best score over all queries
                    foreach (var (pi, sc0) in rout)
                    {
                        var key = ix.Passages[pi].DocId + "#" + ix.Passages[pi].PassageId;
                        if (!relatedTo.TryGetValue(key, out var was) || sc0 > was.Score) relatedTo[key] = (ix.Passages[pi], sc0, was.Order > 0 ? was.Order : relatedTo.Count + 1);
                    }
                if (s.Search.AgentLaneOut is { Count: > 0 } lout)   // PREREG_LC: keep each lane passage's best rank over all the agent's queries
                    foreach (var (pi, rank, below) in lout)
                    {
                        var key = ix.Passages[pi].DocId + "#" + ix.Passages[pi].PassageId;
                        if (!carried.TryGetValue(key, out var was) || rank < was.Rank) carried[key] = (ix.Passages[pi], rank, was.Order > 0 ? was.Order : carried.Count + 1);
                    }
                // base-reach diagnostic (development only, candidate log on): the first 20 candidates before packing, with entry tier and score.
                // A separate call after the real one; its result is only logged, and the agent keeps `pis`.
                object? top20 = null;
                if (candTrace is not null && s.Search.AgentScoreTrace is { } sc)
                {
                    var laneKeep = s.Search.AgentLaneTrace?.ToList(); var tierKeep = s.Search.AgentTrace is { } tk ? new Dictionary<int, string>(tk) : null;
                    s.Search.AgentTrace?.Clear(); s.Search.AgentLaneTrace?.Clear(); sc.Clear();
                    var p20 = s.Search.AgentCandidates(query, 20, AdmitQuiet, asked ?? q, AdmitQuiet, q);
                    top20 = p20.Select((pi, i) => new { rank = i + 1, doc = ix.Passages[pi].DocId, page = ix.Passages[pi].Page, pid = ix.Passages[pi].PassageId,
                        units = UnitsOf(ix.Passages[pi].DocId, ix.Passages[pi].Page, ix.Passages[pi].CharStart),
                        score = sc.TryGetValue(pi, out var v) ? v : (double?)null, tier = s.Search.AgentTrace?.GetValueOrDefault(pi) }).ToList();
                    s.Search.AgentLaneTrace?.Clear(); if (laneKeep is not null) s.Search.AgentLaneTrace!.AddRange(laneKeep);
                    s.Search.AgentTrace?.Clear(); if (tierKeep is not null) foreach (var kv in tierKeep) s.Search.AgentTrace![kv.Key] = kv.Value;
                }
                // depth diagnostic (development only): the best 300 units of the Army instruments by words and by meaning for this search; logged, never used
                object? deep = null;
                if (candTrace is not null && s.Search.RanksWithin(["act-army-1950", "rules-army-rules-1954", "act-armed-forces-tribunal-2007", "act-army-af-disposal-private-property-1950", "regulations-army-1987-vol-1", "regulations-army-1987-vol-2"], query) is var dr)
                    deep = new { words = dr.Words.OrderBy(x => x.Value).Take(300).Select(x => x.Key).ToList(), meaning = dr.Meaning.OrderBy(x => x.Value).Take(300).Select(x => x.Key).ToList() };
                candTrace?.Add(new { query, k, deep, hits = pis.Select((pi, i) => new { rank = i + 1, doc = ix.Passages[pi].DocId, page = ix.Passages[pi].Page,
                    pid = ix.Passages[pi].PassageId, chars = ix.Passages[pi].CharEnd - ix.Passages[pi].CharStart, units = UnitsOf(ix.Passages[pi].DocId, ix.Passages[pi].Page, ix.Passages[pi].CharStart),
                    tier = s.Search.AgentTrace?.GetValueOrDefault(pi) }).ToList(), lane = s.Search.AgentLaneTrace?.ToList(), top20 });
                return pis.Select(pi => ix.Passages[pi]).ToList();
            }
            AgentDoc? Doc(string id) => s.VisibleDocument(id) is { } d && ((d.QuotingPermitted && d.AccessMarking is null) || AgentDiscoveryAllowed(d)) && !s.BoundaryExcluded(ctx, d.DocId, d.CopySha)
                ? new AgentDoc(d.DocId, d.CopySha, d.Title, d.DocType, d.IssueDate, d.QuotingPermitted && d.AccessMarking is null, AgentDiscoveryAllowed(d), d.IsCaseLaw,
                               d.RestrictedPages.Count == 0 ? null : d.RestrictedPages.Keys.ToHashSet(),
                                                              d.RestrictedPassages.Count == 0 ? null : d.QuoteText,
                               d.PageNotices.Count == 0 ? null : d.NoticesFor) : null;
            var named = NamedIn(s, ix, id => s.VisibleDocument(id) is { } v && !s.BoundaryExcluded(ctx, v.DocId, v.CopySha), q);
            // PREREG_RL / PREREG_IL: the rows a lane table brings for the shown passages, as passages (first passage of each unit)
            var laneNumbers = new Dictionary<Mimamsa.Core.Generation.Passage, string>();   // PREREG_RQ: the provision a lane chose in a passage
            Mimamsa.Core.Generation.Passage Chosen(Mimamsa.Core.Generation.Passage p, string number) { laneNumbers.TryAdd(p, number); return p; }
            Func<IReadOnlyList<Mimamsa.Core.Generation.Passage>, IReadOnlyList<(Mimamsa.Core.Generation.Passage, string)>> LaneOf(Mimamsa.Core.Search.RemedyLane lane, Mimamsa.Core.Search.ProvisionIndex lpix) => shown =>
                lane.For(shown.SelectMany(p => lpix.UnitsAt(p.DocId, p.Page, p.CharStart).Select(u => (u.DocId, u.Number))))
                    .Select(r => lpix.Units.FirstOrDefault(u => u.DocId == r.DocId && u.Number == r.Number && !u.Omitted) is { } ru
                                 && ix.Passages[ru.FirstPassage] is var rp && Doc(rp.DocId) is not null ? (rp: Chosen(rp, ru.Number), r.Words ?? RemedyWords(r.Object)) : default)
                    .Where(x => x.rp is not null).Select(x => (x.rp, x.Item2)).ToList();
            // PREREG_ILS / ILS2 / RMS (dev only): split 1 = by section only; 2 = the provision must itself rank; 3 = log ranks, change nothing. pool null = the provision's own instrument.
            Func<Mimamsa.Core.Generation.Passage, IReadOnlyList<Mimamsa.Core.Generation.Passage>, int> Placer(Mimamsa.Core.Search.RemedyLane lane, Mimamsa.Core.Search.ProvisionIndex lpix, int split, int rank, string[]? pool) => (rule, shown) =>
            {
                var ways = agreed.GroupBy(a => a.Unit.Id, StringComparer.Ordinal).ToDictionary(g => g.Key, g => g.Select(a => (a.Query, a.ByMeaning)).Distinct().Count(), StringComparer.Ordinal);
                var units = lpix.UnitsAt(rule.DocId, rule.Page, rule.CharStart).ToList();
                bool section = shown.Take(6).SelectMany(p => lpix.UnitsAt(p.DocId, p.Page, p.CharStart))
                    .Any(u => ways.GetValueOrDefault(u.Id) >= 2 && units.Any(r => lane.Brings((u.DocId, u.Number), r.DocId, r.Number)));
                if (split == 1) return section ? 0 : 1;
                var within = pool ?? [rule.DocId]; var pk = string.Join(",", within);
                int Best(Func<(IReadOnlyDictionary<string, int> Words, IReadOnlyDictionary<string, int> Meaning), IReadOnlyDictionary<string, int>> by) =>
                    searched.Select(x => { if (!ruleRanks.TryGetValue(pk + "|" + x, out var r)) ruleRanks[pk + "|" + x] = r = s.Search.RanksWithin(within, x); return by(r); })
                            .SelectMany(d => units.Where(u => lane.Remedies.Any(m => m.DocId == u.DocId && m.Number == u.Number)).Select(u => d.GetValueOrDefault(u.Id, 9999))).DefaultIfEmpty(9999).Min();
                int w = Best(r => r.Words), m2 = Best(r => r.Meaning);
                int at = split == 3 ? 0 : Mimamsa.Core.Search.RemedyLane.Place(section, w, m2, rank);
                ruleLog.Add(new { lane = lane.Kind, units = units.Select(u => u.Id).ToList(), section, words = w, meaning = m2, place = at });
                return at;
            };
            var served = new ServedEvidenceSource(s, ctx);
            var verifier = new ClaimVerifier(served, host.Registry);
            var agent = new ResearchAgent((x, k) => Retrieve(x, k), Doc, verifier, host.ModelFor(s.Product), ResearchAgentHost.OptionsFor(host.SynthesisEnabled, s.Search.AgentHeadingNamed, x => s.Search.NamedByHeading(x) is not null, s.Search.PrintedWordsFor, exp.ReserveJudgments, exp.Pool) with { ClauseCap = exp.ClauseCap, MaxQuestionChars = exp.QuestionMax, QuestionSplitAbove = exp.QuestionSplit,
                ClauseStatutes = exp.ClauseCap == 0 && exp.ClauseFusion == 0 ? null : c => Retrieve(c, 8, c).Where(p => Doc(p.DocId)?.DocType is "act" or "rules" or "regulations").ToList(),
                NamedJudgment = x =>
                {
                    if (s.Search.NamedCaseOf(x) is not { } nc) return null;
                    // whole passages that may be quoted; a page with a recorded defect is not offered for a judgment asked for by name
                    var found = s.Search.NamedCasePassages(nc, 2, p => s.VisibleDocument(p.DocId) is { QuotingPermitted: true, AccessMarking: null } d
                        && !s.BoundaryExcluded(ctx, d.DocId, d.CopySha) && Doc(p.DocId)?.RestrictedPages?.Contains(p.Page) != true);
                    var note = found.Count == 0 ? $"The question names a judgment held here ({nc.Name}), but its text may not be quoted: open it from search to read the source."
                        : $"The question names a judgment held here ({nc.Name}). Passages of it are shown first among the judgments. A judgment also describes other cases. Check on the page which case a passage is about.";
                    note += (nc.Docs.Count > 1 ? $" {nc.Docs.Count} held judgments have these parties: check the case number and the date." : "");
                    return (note + " It was found by the recorded names of the parties, which are not verified.", found);
                },
                AskStatutes = exp.AskFirst != 2 ? null : c => Retrieve(c, 8, c, ownLookup: true).Where(p => Doc(p.DocId)?.DocType is "act" or "rules" or "regulations").ToList(),
                AskSupport = exp.OwnProvision == 1 && ProvisionsOf(s) is { } aspix ? p => aspix.UnitsAt(p.DocId, p.Page, p.CharStart).Select(u => (u.Number, (laneFound.GetValueOrDefault(u.Id)?.Count ?? 0) + (askFound.GetValueOrDefault(u.Id)?.Count ?? 0))).ToList() : null,
                RemedyPassages = RemedyOf(exp) is { } rl && ProvisionsOf(s) is { } rpix ? LaneOf(rl, rpix) : null,
                ImplementingPassages = ImplementOf(exp) is { } il && ProvisionsOf(s) is { } ipix ? LaneOf(il, ipix) : null,
                // PREREG_ILS: main list when a section bringing the rule in is among the first six results and was found in at least two ways.
                // PREREG_ILS2: the rule itself must also rank among the Army Rules for one of the agent's searches; by neither measure = not shown.
                ImplementingPlace = exp.IlSplit > 0 && ImplementOf(exp) is { } ils && ProvisionsOf(s) is { } ilspix ? Placer(ils, ilspix, exp.IlSplit, exp.IlRank, null) : null,
                // PREREG_RMS: the same test for a remedy provision, ranked among the Army Act, Army Rules and AFT Act together
                RemedyPlace = exp.RemSplit > 0 && RemedyOf(exp) is { } rms && ProvisionsOf(s) is { } rmspix
                    ? Placer(rms, rmspix, exp.RemSplit, exp.RemRank, ["act-army-1950", "rules-army-rules-1954", "act-armed-forces-tribunal-2007"]) : null,
                DisposalPassages = DisposalOf(exp) is { } dl && ProvisionsOf(s) is { } dpix ? LaneOf(dl, dpix) : null,
                // PREREG_IL_X: IX2 quotes an appended Army Rule's exception or proviso; IX3 also brings the Army Act section it names
                RefTargets = exp.Xr > 0 && RefsOf(exp) is { } rt && ProvisionsOf(s) is { } rtpix ? shown =>
                {
                    var shownUnits = shown.SelectMany(p => rtpix.UnitsAt(p.DocId, p.Page, p.CharStart)).Select(u => u.Id).ToHashSet(StringComparer.Ordinal);
                    var byId = rtpix.Units.Select((u, i) => (u, i)).ToDictionary(x => x.u.Id, x => x.u, StringComparer.Ordinal);
                    var outp = new List<(Mimamsa.Core.Generation.Passage, string)>();
                    foreach (var su in shown.SelectMany(p => rtpix.UnitsAt(p.DocId, p.Page, p.CharStart)).Select(u => u.Id).Distinct())
                        foreach (var e in rt.GetValueOrDefault(su) ?? [])
                            if (!shownUnits.Contains(e.Target) && byId.TryGetValue(e.Target, out var tu) && !tu.Omitted && tu.Passages.Count > 0 && Doc(tu.DocId) is not null)
                            { if ((exp.Xr & 2) == 0 || outp.Count >= 2) continue; var tp = ix.Passages[tu.FirstPassage];
                              if ((exp.Xr & 4) != 0 && rtpix.UnitsAt(tp.DocId, tp.Page, tp.CharStart).Any(x => shownUnits.Contains(x.Id))) continue;   // XRc2: the passage also holds a shown provision
                              bool Held(Mimamsa.Core.Search.ProvisionUnit cu) { if (cu.Omitted || cu.Passages.Count == 0 || Doc(cu.DocId) is null) return false;
                                  var cp = ix.Passages[cu.FirstPassage]; return (exp.Xr & 4) == 0 || !rtpix.UnitsAt(cp.DocId, cp.Page, cp.CharStart).Any(x => shownUnits.Contains(x.Id)); }
                              // XRc2 (bit 8): the carried provision's own exception/proviso/limitation targets, held and not shown, come with it within the cap; else it is not carried
                              var chain = (exp.Xr & 8) == 0 ? [] : (rt.GetValueOrDefault(tu.Id) ?? []).Where(c => c.Target != tu.Id && c.Target != e.Target && !shownUnits.Contains(c.Target)
                                  && byId.TryGetValue(c.Target, out var cu) && Held(cu)).GroupBy(c => c.Target).Select(g => g.First()).ToList();
                              if ((exp.Xr & 8) != 0 && outp.Count + 1 + chain.Count > 2) continue;
                              outp.Add((ix.Passages[tu.FirstPassage], "")); refAdded[ix.Passages[tu.FirstPassage]] = (UnitLabel(byId[su]), e.Class, e.Cue); shownUnits.Add(e.Target);
                              foreach (var c in chain) { var cp = ix.Passages[byId[c.Target].FirstPassage]; outp.Add((cp, "")); refAdded[cp] = (UnitLabel(tu), c.Class, c.Cue); shownUnits.Add(c.Target); } }
                    refShown = shownUnits;
                    return (exp.Xr & 2) != 0 ? outp : [];   // XR note-only: the shown set is still recorded for the note
                } : null,
                LaneNote = (exp.Xr & 1) != 0 && RefsOf(exp) is { } rn && ProvisionsOf(s) is { } rnpix ? p =>
                {   // PREREG_XR SG1b: an added item whose exception/proviso/limitation names a provision not shown; XR1: why a target was added
                    if (refAdded.TryGetValue(p, out var why)) return $"Added because {why.Label} refers to it in {(why.Class == "limitation" ? "a \u201csubject to\u201d or \u201cnotwithstanding\u201d clause" : "an " + why.Class)}: \u201c{why.Cue}\u201d.";
                    var notes = rnpix.UnitsAt(p.DocId, p.Page, p.CharStart).SelectMany(u => (rn.GetValueOrDefault(u.Id) ?? []).Select(e => (u, e)))
                        .Where(x => refShown is null || !refShown.Contains(x.e.Target)).Select(x => $"Its {(x.e.Class == "limitation" ? "\u201csubject to\u201d or \u201cnotwithstanding\u201d clause" : x.e.Class)} refers to {(rnpix.Units.FirstOrDefault(v => v.Id == x.e.Target) is { } tv ? UnitLabel(tv) : x.e.Target)}, which is not shown; read them together before relying on it: \u201c{x.e.Cue}\u201d.").Distinct().ToList();
                    return notes.Count > 0 ? string.Join(" ", notes) : null;
                } : exp.ImplementKinds >= 2 && ImplementOf(exp) is { Exceptions.Count: > 0 } xl && ProvisionsOf(s) is { } xpix ? p =>
                    xpix.UnitsAt(p.DocId, p.Page, p.CharStart).FirstOrDefault(u => u.DocId == "rules-army-rules-1954" && xl.Exceptions.ContainsKey(u.Number)) is { } ru
                        ? string.Join(" ", xl.Exceptions[ru.Number].Select(c => $"This rule has an exception or proviso: \u201c{c.Clause}\u201d")) : null : null,
                ExceptionTargets = exp.ImplementKinds >= 3 && ImplementOf(exp) is { Exceptions.Count: > 0 } tl && ProvisionsOf(s) is { } tpix ? added =>
                    added.SelectMany(p => tpix.UnitsAt(p.DocId, p.Page, p.CharStart)).Where(u => u.DocId == "rules-army-rules-1954" && tl.Exceptions.ContainsKey(u.Number))
                         .SelectMany(u => tl.Exceptions[u.Number]).Select(c => tpix.Units.FirstOrDefault(v => v.DocId == "act-army-1950" && v.Number == c.Section && !v.Omitted))
                         .OfType<Mimamsa.Core.Search.ProvisionUnit>().Select(v => ix.Passages[v.FirstPassage]).Where(rp => Doc(rp.DocId) is not null)
                         .Select(rp => (rp, "")).ToList() : null,
                // PREREG_REL: printed cross-reference neighbours of the lane's lead provisions, best score first, excluding shown units
                // PREREG_B1: added searches in legal terms; the original searches and their results are untouched
                VocabPassages = exp.VocabAdd > 0 && ProvisionsOf(s) is { } vpix ? shown =>
                {
                    var terms = ((exp.VocabAdd & 1) != 0 ? _glossary.Value.Match(q).Terms : [])
                        .Concat((exp.VocabAdd & 2) != 0 ? Mimamsa.Hybrid.ProvisionMeaning.AbbreviationsSpelt(q) : []).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
                    if (terms.Count == 0) return [];
                    var shownUnits = shown.SelectMany(p => vpix.UnitsAt(p.DocId, p.Page, p.CharStart)).Select(u => u.Id).ToHashSet(StringComparer.Ordinal);
                    var aq = string.Join(" ", terms);
                    bool b1g2 = (exp.VocabAdd & 4) != 0;   // PREREG_B1g2: the main list's S-D2 order (question service from the question) before the cap
                    var got = Retrieve(aq, 8, aq).Where(p => Doc(p.DocId)?.DocType is "act" or "rules" or "regulations")
                        .Where(p => !vpix.UnitsAt(p.DocId, p.Page, p.CharStart).Any(u => shownUnits.Contains(u.Id))).ToList();
                    if (b1g2 && exp.ServiceDemote == 1)
                    {
                        var qs = s.Search.QuestionService(q);
                        if (qs == "army") got = got.OrderBy(p => s.Search.DocService(p.DocId) is { } sv && sv != "army" ? 1 : 0).ToList();
                    }
                    return got.Select(p => (p, "")).ToList();
                } : null,
                // PREREG_A1: RT1 neighbours of the lane's lead provisions (best rank <= 5 over all queries); Rel 3: exception, proviso,
                // limitation and operative edges; Rel 4: exception, proviso and limitation only. Score: sum over seeds of 1/rank.
                RelatedPassages = exp.Rel >= 3 && RtAllOf(exp) is { } rta && ProvisionsOf(s) is { } a1pix ? shown =>
                {
                    var shownUnits = shown.SelectMany(p => a1pix.UnitsAt(p.DocId, p.Page, p.CharStart)).Select(u => u.Id).ToHashSet(StringComparer.Ordinal);
                    var ok = exp.Rel == 3 ? new[] { "exception", "proviso", "limitation", "operative" } : new[] { "exception", "proviso", "limitation" };
                    var byId = a1pix.Units.ToDictionary(u => u.Id, StringComparer.Ordinal);
                    var sc = new Dictionary<string, double>(StringComparer.Ordinal);
                    foreach (var c in carried.Values.Where(c => c.Rank <= 5))
                        foreach (var su in a1pix.UnitsAt(c.Passage.DocId, c.Passage.Page, c.Passage.CharStart).Select(u => u.Id).Distinct())
                            foreach (var (other, cls) in rta.GetValueOrDefault(su) ?? [])
                                if (ok.Contains(cls) && !shownUnits.Contains(other)) sc[other] = sc.GetValueOrDefault(other) + 1.0 / c.Rank;
                    return sc.OrderByDescending(x => x.Value).ThenBy(x => x.Key, StringComparer.Ordinal)
                        .Where(x => byId.TryGetValue(x.Key, out var u) && !u.Omitted && u.Passages.Count > 0 && Doc(u.DocId) is not null)
                        .Select(x => (ix.Passages[byId[x.Key].FirstPassage], "")).ToList();
                } : exp.Rel is 1 or 2 && ProvisionsOf(s) is { } relPix ? shown =>
                {
                    var shownUnits = shown.SelectMany(p => relPix.UnitsAt(p.DocId, p.Page, p.CharStart)).Select(u => u.Id).ToHashSet(StringComparer.Ordinal);
                    return relatedTo.Values.OrderByDescending(c => c.Score).ThenBy(c => c.Order)
                        .Where(c => Doc(c.Passage.DocId) is not null && !relPix.UnitsAt(c.Passage.DocId, c.Passage.Page, c.Passage.CharStart).Any(u => shownUnits.Contains(u.Id)))
                        .Select(c => (c.Passage, "")).ToList();
                } : null,
                // PREREG_LC: lane passages received but not shown, best rank first, excluding units a shown passage belongs to
                CarryPassages = exp.Carry > 0 && ProvisionsOf(s) is { } cpix ? shown =>
                {
                    var shownUnits = shown.SelectMany(p => cpix.UnitsAt(p.DocId, p.Page, p.CharStart)).Select(u => u.Id).ToHashSet(StringComparer.Ordinal);
                    return carried.Values.OrderBy(c => c.Rank).ThenBy(c => c.Order)
                        .Where(c => Doc(c.Passage.DocId) is not null && !cpix.UnitsAt(c.Passage.DocId, c.Passage.Page, c.Passage.CharStart).Any(u => shownUnits.Contains(u.Id)))
                        .Select(c => (c.Passage, "")).ToList();
                } : null,
                // PREREG_AG: provisions found independently by separate searches or methods, not shown; most agreement first
                AgreePassages = exp.Agree > 0 && ProvisionsOf(s) is { } agix ? shown =>
                {
                    var shownUnits = shown.SelectMany(p => agix.UnitsAt(p.DocId, p.Page, p.CharStart)).Select(u => u.Id).ToHashSet(StringComparer.Ordinal);
                    bool army = s.Search.QuestionService(q).Equals("army", StringComparison.OrdinalIgnoreCase);
                    return Mimamsa.Core.Search.ProvisionAgreement.Select(agreed, exp.Agree)
                        .Where(u => !u.Omitted && u.Passages.Count > 0 && !shownUnits.Contains(u.Id) && Doc(u.DocId) is not null)
                        .Where(u => !army || s.Search.DocService(u.DocId) is not { } sv || sv.Equals("army", StringComparison.OrdinalIgnoreCase))
                        .Select(u => (Chosen(ix.Passages[u.FirstPassage], u.Number), "")).ToList();
                } : null,
                NamedProvisions = _ => named.Shown,
                LaneNumber = exp.LaneStart > 0 ? p => laneNumbers.GetValueOrDefault(p) : null, RemedyFurther = exp.LaneStart == 2, RemedyLinks = exp.LaneStart == 3, NextPage = exp.NextPage == 1,
                Support = exp.OwnProvision == 1 && ProvisionsOf(s) is { } spix
                    ? p => laneFound.Count == 0 ? [] : spix.UnitsAt(p.DocId, p.Page, p.CharStart).Select(u => (u.Number, laneFound.GetValueOrDefault(u.Id)?.Count ?? 0)).ToList() : null,
                Openings = exp.Opening == 1 && PagesOf(s) is { } opix
                    ? p => opix.UnitsAt(p.DocId, p.Page, p.CharStart).Select(u => (u.Number, u.Heading, u.StartPage)).ToList() : null,
                HeadingBefore = exp.Opening == 1 && PagesOf(s) is { } hbix   // only where the heading is then printed with the text
                    ? p => hbix.UnitsAt(p.DocId, p.Page, p.CharStart).FirstOrDefault(u => u.HeadingCutOff && ix.Passages[u.FirstPassage] is var f && f.Page == p.Page && f.CharStart == p.CharStart)?.Heading : null,
                AskFirst = exp.AskFirst == 1, AskSwap = exp.AskFirst == 2, LaneAppend = exp.LaneAppend == 1, FurtherLanes = exp.Further == 1,
                ServiceNote = exp.ServiceNote == 1,
                LeaveOut = p => (p.DocId + "#" + p.PassageId) is var key && outsidePart.Contains(key) && !foundOtherwise.Contains(key),
                ServiceDemote = exp.ServiceDemote == 1, QuestionService = s.Search.QuestionService, DocService = s.Search.DocService,
                ApplicabilityNote = ApplicabilityOf(exp) is { } appl && ProvisionsOf(s) is { } apix
                    ? (question, p) => appl.NoteFor(appl.PersonOf(question), p.DocId, apix.UnitsAt(p.DocId, p.Page, p.CharStart).Select(u => (u.Number, ProvisionView.Label(u))).ToList())
                    : FactsOf(exp) is { } facts && ProvisionsOf(s) is { } fpix
                    ? (_, p) => facts.NoteFor(p.DocId, fpix.UnitsAt(p.DocId, p.Page, p.CharStart).Select(u => (u.Number, ProvisionView.Label(u))).ToList(),
                                             facts.HeadingAware ? p.Text : null, facts.HeadingAware ? fpix.UnitsAt(p.DocId, p.Page, p.CharStart).ToDictionary(u => u.Number, u => u.Heading) : null)
                    : null,
                ApplicabilityDemote = exp.Applicability == 2, ClauseFusion = exp.ClauseFusion,
                ProvisionKey = (exp.ClauseFusion & 8) == 8 && ProvisionsOf(s) is { } kpix
                    ? p => p.DocId + "#p" + p.Page + "#" + string.Join(",", kpix.UnitsAt(p.DocId, p.Page, p.CharStart).Select(u => u.Number))
                    : null }, served) { Progress = Stage };
            var rc = new RequestContext("r-" + Guid.NewGuid().ToString("N")[..20], p!.UserId, p.SessionId, OutputClass.ORIGINAL_SOURCE_RESEARCH);
            ResearchAnswer? ans;
            try { ans = await host.RunExclusive(() => agent.Ask(rc, q, ctx.RequestAborted), TimeSpan.FromSeconds(90), ctx.RequestAborted); }
            catch (OperationCanceledException) { return Json(new { error = "cancelled" }, 499); }
            if (ans is null) return Json(new { error = "busy", notice = "Another research request is running. Try again shortly." }, 429);
            Stage("deliver", ans.Evidence.Count);
            // review M6: delivery barrier. Re-verify every quotation against the CURRENT sources (withdrawal, exclusion,
            // text or metadata change since verification); any failure withholds all evidence and any reading.
            var disclosures = ans.Disclosures.ToList();
            var evidence = ans.Evidence.ToList(); var further = ans.Further?.ToList(); var synthesis = ans.Synthesis; var abstained = ans.Abstained; var synthState = ans.SynthesisState;
            var flags = new Dictionary<string, (bool q, bool sm, bool em)>(StringComparer.Ordinal);
            // discovery excerpts: the same delivery-time re-check against the current served page
            // owner 2026-12-15: the FULL discovery-eligibility predicate is re-evaluated at delivery (visible, same copy,
            // AgentDiscoveryAllowed, not boundary-excluded), then the text identity and servability of the served page
            bool DiscoveryStillEligible(EvidenceItem e) =>
                s.VisibleDocument(e.DocId) is { } dv && dv.CopySha == e.CopySha256 && DiscoveryDeliverable(dv, e.Page)
                && !s.BoundaryExcludedNow(ctx, dv.DocId, dv.CopySha)
                && ResearchAgent.DiscoveryTextMatches(served, e.DocId, e.CopySha256, e.Page, e.Start, e.End, e.Text);
            bool discoveryOk = evidence.Concat(further ?? []).Where(e => e.Kind == EvidenceKind.DISCOVERY).All(DiscoveryStillEligible);
            if (!discoveryOk)
            {
                evidence.Clear(); further?.Clear(); synthesis = []; abstained = true; synthState = "WITHHELD";
                disclosures.Insert(0, "The sources changed while this answer was being prepared (for example a document was withdrawn), so nothing is shown. Ask again.");
            }
            else if (ans.PackReference is not null)
            {
                var dd = verifier.Deliver(ans.PackReference, p.UserId, p.SessionId, ans.PackSha256 ?? "");
                if (!dd.Allowed)
                {
                    evidence.Clear(); further?.Clear(); synthesis = []; abstained = true; synthState = "WITHHELD";
                    disclosures.Insert(0, "The sources changed while this answer was being prepared (for example a document was withdrawn), so nothing is shown. Ask again.");
                }
                else
                {
                    // review B2: carry the verifier's per-excerpt text-quality and partial-sentence flags to each item
                    foreach (var e in evidence.Concat(further ?? []))
                    {
                        var qb = dd.Pack!.Blocks.FirstOrDefault(x => x.Kind == "QUOTATION" && x.DocId == e.DocId && x.CopySha256 == e.CopySha256 && x.Page == e.Page && x.Start <= e.Start && e.End <= x.End);
                        flags[e.Ref] = qb is null ? (false, false, false) : (qb.TextQualityFlagged, qb.StartsMidSentence && qb.Start == e.Start, qb.EndsMidSentence && qb.End == e.End);
                        if (e.Opening is { } eo && flags[e.Ref] is var fo)   // PREREG_OP: the item starts where its opening starts
                        {
                            var ob = dd.Pack!.Blocks.FirstOrDefault(x => x.Kind == "QUOTATION" && x.DocId == e.DocId && x.CopySha256 == e.CopySha256 && x.Page == eo.Page && x.Start <= eo.Start && eo.End <= x.End);
                            flags[e.Ref] = (fo.q || ob?.TextQualityFlagged == true, false, fo.em);
                        }
                        if (e.Rest is { } er && flags[e.Ref] is var fl)   // PREREG_WP: the item ends where its second part ends
                        {
                            var rb = dd.Pack!.Blocks.FirstOrDefault(x => x.Kind == "QUOTATION" && x.DocId == e.DocId && x.CopySha256 == e.CopySha256 && x.Page == er.Page && x.Start <= er.Start && er.End <= x.End);
                            flags[e.Ref] = (fl.q || rb?.TextQualityFlagged == true, fl.sm, rb is not null && rb.EndsMidSentence && rb.End == er.End);
                        }
                    }
                    foreach (var sb in dd.Pack!.Blocks.Where(x => x.Kind == "STATUS" && (x.Text == ClaimVerifier.Vocabulary["STATUS_TEXT_QUALITY"] || x.Text == ClaimVerifier.Vocabulary["STATUS_PARTIAL_SENTENCE"])))
                        disclosures.Add(sb.Text);
                }
            }
            else if (evidence.Concat(further ?? []).Any(e => e.Kind == EvidenceKind.QUOTATION))
            {   // no pack was issued for these quotations, so they cannot be checked again and carry none of their warnings: never shown
                evidence.Clear(); further?.Clear(); synthesis = []; abstained = true; synthState = "WITHHELD";
                disclosures.Insert(0, "Passages were found, but they could not be checked a last time before being shown, so nothing is shown. Ask again in a few minutes.");
                Console.Error.WriteLine("research agent: an answer was withheld, no evidence pack was issued for its quotations");
            }
            // the official ones are named and linked (re-checked now: visible, not excluded); the rest stay a count
            var unquoted = notQuotable.Named(id => s.VisibleDocument(id) is { } ud && !s.BoundaryExcludedNow(ctx, ud.DocId, ud.CopySha) ? ud : null);
            if (notQuotable.Count > unquoted.Count)
                disclosures.Add($"{notQuotable.Count - unquoted.Count} {(unquoted.Count > 0 ? "other " : "")}matching document(s) were not used because their text may not be quoted or excerpted here (for example OCR-derived, incomplete at source or marked); open them from search to read the source.");
            await s.Identity.AuditAsync(p.UserId, "research_ask", rc.ResponseId, $"evidence {evidence.Count} synthesis {synthState}");
            // D1 diagnostic (development only): what the reply actually carries, after the delivery barrier
            if (candTrace is not null)
                CandidateLog.Append(new { at = DateTimeOffset.UtcNow, question = q, queries = candTrace, abstained,
                    service = s.Search.QuestionService(q),
                    shown = evidence.Select(e => new { e.Ref, doc = e.DocId, page = e.Page, start = e.Start, end = e.End, role = e.Role.ToString(), units = UnitsOfItem(e) }).ToList(),
                    rule_ranks = ruleLog.Count > 0 ? ruleLog : null,
                    further = further?.Select(e => new { e.Ref, doc = e.DocId, page = e.Page, start = e.Start, end = e.End, units = UnitsOfItem(e) }).ToList() });
            // PREREG_PCA (dev only): what a further provision's own text presupposes; one note per unit, further provisions only
            string[]? PresupposesOf(EvidenceItem e) => PresupposesNotes(exp) is not { } pn || further?.Contains(e) != true ? null
                : (UnitsOfItem(e) ?? []) is not { Length: > 0 } un ? null
                : un.Where(pn.ContainsKey).Select(u => (un.Length > 1 ? (u.Contains("#r") ? "Rule " : "Section ") + u[(u.IndexOf('#') + 2)..] + ": " : "") + pn[u]).ToArray() is { Length: > 0 } got ? got : null;
            // PREREG_RQ3b: the remedies held for the question's service, by their own printed headings; none already quoted
            object RemedyLinksJson(Mimamsa.Core.Search.RemedyLane lane, Mimamsa.Core.Search.ProvisionIndex rix, HashSet<string> quoted)
            {
                var service = s.Search.QuestionService(q);
                return lane.Remedies.Where(r => r.Link).Select(r => rix.Units.FirstOrDefault(u => u.DocId == r.DocId && u.Number == r.Number && !u.Omitted)).OfType<Mimamsa.Core.Search.ProvisionUnit>()
                    .Where(u => !quoted.Contains(u.Id) && s.VisibleDocument(u.DocId) is not null && s.Search.DocService(u.DocId) is var sv && (sv is null || sv.Equals(service, StringComparison.OrdinalIgnoreCase)))
                    .OrderBy(u => u.DocId.StartsWith("act-army", StringComparison.Ordinal) ? 0 : 1).ThenBy(u => u.StartPage)
                    .Select(u => new { doc_id = u.DocId, title = u.DocTitle, kind = u.Kind, number = u.Number, heading = u.Heading, page = u.StartPage, link = $"/d/{Uri.EscapeDataString(u.DocId)}?p={u.StartPage}" }).ToList();
            }
            string? CoversOf(EvidenceItem e) => FactsOf(exp)?.CoversFor(e.DocId, (UnitsOfItem(e) ?? []).Select(u => u[(u.IndexOf('#') + 2)..]).ToList(), (e.Opening is { } op1 ? op1.Text + "\n" : "") + e.Text + (e.Rest is { } re1 ? "\n" + re1.Text : ""));
            // the sections a class line names, each opening at its own page
            object OthersNamed(string docId, string line) => System.Text.RegularExpressions.Regex.Matches(line, @"(?<w>Section|Rule)s? (?<n>\d+[A-Z]*(?:(?:, | and )\d+[A-Z]*)*)")
                .SelectMany(m => m.Groups["n"].Value.Replace(" and ", ", ").Split(", ").Select(n => (Word: m.Groups["w"].Value, Number: n)))
                .Select(x => (x.Word, Unit: unitPix?.Units.FirstOrDefault(u => u.DocId == docId && u.Number == x.Number && !u.Omitted))).Where(x => x.Unit is not null).DistinctBy(x => x.Unit!.Id).Where(x => !line.Contains($"{x.Word} {x.Unit!.Number} covers only", StringComparison.Ordinal))
                .Select(x => new { label = $"{x.Word} {x.Unit!.Number}. {x.Unit.Heading}", link = $"/d/{Uri.EscapeDataString(docId)}?p={x.Unit.StartPage}" }).ToList();
            // what the provision's own page holds (Api.Provision.cs): judgments citing it, recorded changes, printed cross-references.
            // Counted with the same visibility rules as that page, never used to choose or order passages.
            var provPix = ProvisionViewOn && host.NoticesEnabled ? PagesOf(s) : null;
            List<int> UnitsTouched(EvidenceItem e) => provPix is null || s.Generation.Documents.GetValueOrDefault(e.DocId) is null or { IsCaseLaw: true } ? []
                : Enumerable.Range(0, provPix.Units.Count).Where(i => provPix.Units[i].DocId == e.DocId && provPix.Units[i].Passages.Any(k => e.StartsIn(ix.Passages[k]))).ToList();
            List<int> UnitsShown(EvidenceItem e) => ProvisionsPrinted(UnitsTouched(e), i => provPix!.Units[i].Number, e.Opening?.Text, e.Text);
            // the shown words can end inside their provision, before a condition or an exception: name it and open the whole text
            object? GoesOn(EvidenceItem e)
            {
                if (UnitsShown(e) is not { Count: > 0 } shown) return null;
                var u = provPix!.Units[shown[^1]];
                if (ProvisionRemainder.PastMissedHeading(s.Generation.Documents[u.DocId], u, e.Rest?.Page ?? e.Page, e.Rest?.End ?? e.End))   // whose words these are is not certain: no number, the page itself
                    return new { label = (string?)null, link = $"/d/{Uri.EscapeDataString(u.DocId)}?p={e.Rest?.Page ?? e.Page}" };
                return GoesOnAfter(Mimamsa.Core.Statutes.ProvisionDossier.Paragraphs(s.Generation.Documents[u.DocId], u), e.Rest?.Text ?? e.Text)
                    ? new { label = (string?)ProvisionView.Label(u), link = $"/provision/{Uri.EscapeDataString(u.DocId)}/{Uri.EscapeDataString(u.Number)}" } : null;
            }
            // the rest of the provision the shown words stop inside, to be opened under them (exact page text)
            object? RestOfProvision(EvidenceItem e)
            {
                if (provPix is null || e.Kind != EvidenceKind.QUOTATION || s.Generation.Documents.GetValueOrDefault(e.DocId) is not { } d) return null;
                var (page, end) = e.Rest is { } r ? (r.Page, r.End) : (e.Page, e.End);
                var shown = UnitsShown(e);
                if (shown.Count == 0) shown = UnitsTouched(e).Where(i => ProvisionRemainder.Holds(d, provPix.Units[i], e.Page, e.Start, page, end)).ToList();
                if (shown.Count == 0 || ProvisionRemainder.After(d, provPix.Units[shown[^1]], page, end) is not { } x || !x.Parts.All(p => served.MayShow(d.DocId, p.Page))) return null;
                var u = provPix.Units[shown[^1]];
                return new
                {
                    label = ProvisionView.Label(u), link = $"/provision/{Uri.EscapeDataString(u.DocId)}/{Uri.EscapeDataString(u.Number)}", more = x.More,
                    parts = x.Parts.Select(p => new { page = p.Page, start = p.Start, end = p.End, text = d.QuoteText(p.Page, p.Text, p.Start), notices = e.Pages.Contains(p.Page) ? [] : d.NoticesFor([p.Page]),
                                                      text_quality_flagged = served.Page(d.DocId, d.CopySha, p.Page) is not { TextQualityFlagged: false } }),
                };
            }
            object? ProvisionsJson(EvidenceItem e)
            {
                bool Seen(string id) => s.VisibleDocument(id) is { } v && !s.BoundaryExcluded(ctx, v.DocId, v.CopySha);
                // words that stand after a heading the split passed over are another provision's: they are not named by this one
                var links = UnitsShown(e).Where(i => !ProvisionRemainder.PastMissedHeading(s.Generation.Documents[provPix!.Units[i].DocId], provPix.Units[i], e.Page, e.Start)).Take(provPix?.DividedOtherwiseThanSearch.Contains(e.DocId) == true ? 9 : 2).Select(i => ProvisionMore(s.Generation, provPix!, i, Seen)).OfType<object>().ToList();
                return links.Count == 0 ? null : links;
            }
            object EvidenceJson(EvidenceItem e) => new
                {
                    @ref = e.Ref, doc_id = e.DocId, copy_sha256 = e.CopySha256, title = e.Title, page = e.Page, start = e.Start, end = e.End,
                    // R1.1 (owner 18 Dec 2026): a withheld passage is masked in the evidence text; the rest is quoted
                    text = s.Generation.Documents.GetValueOrDefault(e.DocId) is { } ed ? ed.QuoteText(e.Page, e.Text, e.Start) : e.Text,
                    passage_withheld = s.Generation.Documents.GetValueOrDefault(e.DocId) is { } wd && wd.QuoteText(e.Page, e.Text, e.Start) != e.Text,
                    role = e.Role.ToString().ToLowerInvariant(), kind = e.Kind.ToString().ToLowerInvariant(), doc_type = e.DocType, issue_date = e.IssueDate,
                    link = $"/d/{Uri.EscapeDataString(e.DocId)}?p={e.Page}&copy={e.CopySha256[..12]}",
                    text_quality_flagged = flags.TryGetValue(e.Ref, out var f) && f.q, starts_mid_sentence = f.sm, ends_mid_sentence = f.em, continues = e.Continues, applicability = e.Applicability,
                    completeness_not_verified = s.Generation.Documents.GetValueOrDefault(e.DocId) is { CompletenessNotVerified: true },
                    page_notices = s.Generation.Documents.GetValueOrDefault(e.DocId)?.NoticesFor(e.Pages) ?? [],   // beside the passage, for every page its text comes from
                    page_restricted = s.Generation.Documents.GetValueOrDefault(e.DocId)?.RestrictedPages.GetValueOrDefault(e.Page)?.Reason,
                    presupposes = PresupposesOf(e),
                    covers = CoversOf(e) is not { } cv ? null : new { text = cv, others = OthersNamed(e.DocId, cv) },
                    opening = e.Opening is not { } eo ? null : new { page = eo.Page, start = eo.Start, end = eo.End, gap = e.OpeningGap, text = s.Generation.Documents.GetValueOrDefault(e.DocId) is { } od ? od.QuoteText(eo.Page, eo.Text, eo.Start) : eo.Text },
                    rest = e.Rest is not { } er ? null : new { page = er.Page, start = er.Start, end = er.End, text = s.Generation.Documents.GetValueOrDefault(e.DocId) is { } rd ? rd.QuoteText(er.Page, er.Text, er.Start) : er.Text },
                    provisions = ProvisionsJson(e), goes_on = GoesOn(e), provision_rest = RestOfProvision(e),
                    law_status = !host.NoticesEnabled ? null : LawStatusJson(s, e.DocId, e.Text, e.Page, e.Start, e.End),
                };
            return Json(new
            {
                response_id = rc.ResponseId, question = ans.Question, queries = ans.Queries, planned_by = ans.PlannedBy,
                abstained, model = ans.ModelId, synthesis_state = synthState, selected_by = ans.SelectedBy,
                synthesis = synthesis.Select(x => new { text = x.Text, cites = x.Cites }), synthesis_dropped = ans.SynthesisDropped,
                evidence = evidence.Select(EvidenceJson),
                // the page shows these in a block of their own below the law; absent when the question names a decision
                judgments_apart = CourtPassagesApart(exp, () => s.Search.NamesCase(ans.Question), evidence.Select(e => (e.Ref,
                    e.Role != EvidenceRole.CONTRARY && s.Generation.Documents.GetValueOrDefault(e.DocId)?.IsCaseLaw == true))),
                clarification = ClarificationOf(exp) is not { } clar || further is not { Count: > 0 } || abstained ? null
                    : clar.For(evidence.SelectMany(e => UnitsOfItem(e) ?? []).ToHashSet(StringComparer.OrdinalIgnoreCase), further.Select(e => (e.Ref, (IReadOnlyList<string>)(UnitsOfItem(e) ?? []))).ToList()) is not { } offer ? null
                    : new { id = offer.Id, question = offer.Question, choices = offer.Choices.Select(c => new { value = c.Value, label = c.Label }), placements = offer.Placements.ToDictionary(x => x.Key, x => new { promote = x.Value.Promote, withhold = x.Value.Withhold }) },
                remedy_links = abstained || evidence.Count == 0 || exp.LaneStart != 3 || RemedyOf(exp) is not { } rll || ProvisionsOf(s) is not { } rlix ? null   // PREREG_RQ3b (dev only)
                    : RemedyLinksJson(rll, rlix, evidence.Concat(further ?? []).SelectMany(e => UnitsOfItem(e) ?? []).ToHashSet(StringComparer.OrdinalIgnoreCase)),
                further_provisions = further?.Select(EvidenceJson),   // PREREG_FP (dev only): shown under a collapsed "Further provisions" heading
                pack = ans.PackReference is null ? null : new { reference = ans.PackReference, sha256 = ans.PackSha256, policy = verifier.PolicyVersion },
                counts = new { candidates = ans.CandidatesConsidered, proposed = ans.QuotationsProposed, rejected = ans.QuotationsRejected },
                disclosures, timings_ms = ans.TimingsMs,
                not_held = s.Search.NotHeldInstruments(ans.Question).Where(t => !named.Titles.Any(x => Letters(x).Contains(Letters(Mimamsa.Core.Search.InstrumentNames.WithoutVerb(t)), StringComparison.Ordinal))),
                read_as = named.ReadAs.Count > 0 ? named.ReadAs : null,
                named_missing = named.Missing.Concat(NotQuoted(s, named.Shown, evidence)).ToList() is not { Count: > 0 } unshown ? null : unshown.Select(m => new { label = m.Label, text = m.Text, link = m.Link }),
                editions = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.Editions.For(ans.Question, evidence.Select(e => e.DocId), s.Generation.Documents.Values.Where(d => s.VisibleDocument(d.DocId) is not null), d => (d.QuotingPermitted && d.AccessMarking is null) || AgentDiscoveryAllowed(d)),
                editions_note = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.EditionSet.Text,
                code_change = !host.NoticesEnabled ? null : Mimamsa.Core.Statutes.CodeChange.For(ans.Question, evidence.Select(e => e.DocId), s.Generation.Relations, s.VisibleDocument, d => s.Search.ClosestIn(d, ans.Question))
                    .Select(c => c with { CommencementEvidence = served.Beside(c.CommencementEvidence, synthState == "WITHHELD"), Repeal = served.Beside(c.Repeal, synthState == "WITHHELD"), Savings = served.Beside(c.Savings, synthState == "WITHHELD") }).ToList(),
                weak_match = host.NoticesEnabled && s.Search.WeakArmyMatch(ans.Question, evidence.Select(e => (e.DocId, e.Text))) ? Mimamsa.Core.Search.SearchService.WeakMatchText : null,
                also_close = s.Search.AlsoClose(ans.Question, evidence.Select(e => (e.DocId, e.Page, e.Start, e.End))).Where(u => s.VisibleDocument(u.DocId) is not null)
                    .Select(u => new { doc_id = u.DocId, title = u.DocTitle, kind = u.Kind, number = u.Number, heading = u.Heading, page = u.StartPage, link = $"/d/{Uri.EscapeDataString(u.DocId)}?p={u.StartPage}" }),
                // L2 experiment (development only): counted apart from the evidence; quotable pages only
                annexe = exp.Annexe == 0 ? null : s.Search.Annexe(evidence.Select(e => (e.DocId, e.Page, e.Start, e.End)).ToList())
                    .Where(a => served.MayShow(a.P.DocId, a.P.Page))
                    .Select(a => new { of = evidence[a.Shown].Ref, doc_id = a.P.DocId, number = a.Unit.Number, heading = a.Unit.Heading, page = a.P.Page, start = a.P.CharStart, end = a.P.CharEnd,
                                       text = s.Generation.Documents.GetValueOrDefault(a.P.DocId) is { } xd ? xd.QuoteText(a.P.Page, a.P.Text, a.P.CharStart) : a.P.Text }),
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

    // PREREG_PCB (dev only): the clarification table, read once per path
    static readonly System.Collections.Concurrent.ConcurrentDictionary<string, Mimamsa.Core.Search.Clarification> Clarifications = new(StringComparer.Ordinal);
    static readonly System.Collections.Concurrent.ConcurrentDictionary<string, IReadOnlyDictionary<string, string>> Presupposes = new(StringComparer.Ordinal);
    static IReadOnlyDictionary<string, string>? PresupposesNotes(AgentExperiment x) => x.PresupposesTable.Length == 0 ? null : Presupposes.GetOrAdd(x.PresupposesTable, path =>
    {
        using var j = System.Text.Json.JsonDocument.Parse(File.ReadAllText(path));
        if (j.RootElement.GetProperty("kind").GetString() != "presupposes_notes") throw new InvalidOperationException("not a notes table: " + path);
        return j.RootElement.GetProperty("notes").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetString()!, StringComparer.OrdinalIgnoreCase);
    });
    static Mimamsa.Core.Search.Clarification? ClarificationOf(AgentExperiment x) => x.ClarifyTable.Length == 0 ? null : Clarifications.GetOrAdd(x.ClarifyTable, Mimamsa.Core.Search.Clarification.Load);

    /// R1.1: repealed-code and original-wording labels beside a passage. The repealing text is linked only while the caller
    /// may see that document; the label itself stays, so a repealed code never looks current because a document was withdrawn.
    static object? LawStatusJson(AppServices s, string docId, string text, int page, int start, int end)
    {
        if (Mimamsa.Core.Statutes.LawStatus.ForPassage(docId, text, s.Generation.Relations, s.Generation.Documents, s.Generation.LaterDecisions, t => s.Search.OmittedIn(t), s.Search.ProvisionsAt(docId, page, start, end), x => s.VisibleDocument(x) is not null) is not { } l) return null;
        object? Ev(Mimamsa.Core.Statutes.RelationEvidence? e) => e is null || s.VisibleDocument(e.DocId) is null ? null : new { doc_id = e.DocId, page = e.Page };
        return new { code = l.Code, label = l.Label, text = l.Text, repeal = Ev(l.Repeal), savings = Ev(l.Savings) };
    }
}
