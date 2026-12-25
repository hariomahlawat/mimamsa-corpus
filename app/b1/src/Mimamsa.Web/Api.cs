// JSON API for the B1 research workspace. Every route except /health and /api/login requires a session. Responses
// carry Cache-Control: no-store (client policy). Nothing here generates legal text: values are records, excerpts of
// verified text, or labelled automated candidates.
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Mimamsa.Core.Citation;
using Mimamsa.Core.Delivery;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Identity;
using Mimamsa.Core.Search;

namespace Mimamsa.Web;

public static partial class Api
{
    public static readonly (string key, string label)[] Axes =
    {
        ("source_integrity", "Source integrity"), ("source_authenticity", "Source authenticity"), ("evidence_fidelity", "Evidence fidelity"),
        ("legal_applicability", "Legal applicability"), ("legal_approval", "Legal approval"), ("publication", "Publication"),
        ("dependency_freshness", "Dependency freshness"),
    };

    public const string CandidateLabel = "AUTOMATED_CANDIDATE_NOT_VERIFIED";
    public const string GateText = "Closed: needs a Legal Reviewer appointment and recorded approvals. No legal reasoning is available in this version.";
    public const string NotAvailable = "This document is not available in this installation.";

    static IResult Json(object o, int status = 200) => Results.Json(o, statusCode: status);

    static async Task<Principal?> User(HttpContext ctx, AppServices s) => await s.AuthenticateAsync(ctx);

    /// `research`: the V3 research surface, null unless Mimamsa:Research:Surface:Enabled is "true" (then its routes are mapped).
    public static void Map(WebApplication app, ResearchSurface? research = null)
    {
        app.MapGet("/health", () => Results.Text("ok"));
        MapGraph(app);      // C15 WP3/WP4: /api/graph/*, /api/reasoning/* (Api.Graph.cs)
        MapWorkspace(app);  // C15 WP5/WP6: /api/commander/*, /api/studio/* (Api.Workspace.cs)
        MapStatutes(app);   // C14 S3: /api/statutes, /api/documents/{id}/relations, /api/library (Api.Statutes.cs)
        if (research is not null) MapResearch(app, research);   // V3 item 7: /api/research/* (Api.Research.cs); OFF by default
        if (ProvisionViewOn) MapProvision(app);   // R1.1 annotated provision view (Api.Provision.cs)
        if (Manual is { } manual) MapManual(app, manual);      // R1.1: /api/manual/* (Api.Manual.cs); OFF by default
        // R1: user feedback (Api.Feedback.cs), always on
        MapFeedback(app, new FeedbackStore(app.Configuration["Mimamsa:Feedback:Path"] is { Length: > 0 } fp ? fp
            : Path.Combine(app.Configuration["Mimamsa:Site"] ?? AppContext.BaseDirectory, "feedback", "feedback.jsonl")));
        // R1 M2: AI research agent (Api.Agent.cs); OFF unless Mimamsa:Research:Agent:Enabled is "true"
        if (ResearchAgentHost.SwitchOn(k => app.Configuration[k]))
        {
            var host = new ResearchAgentHost(k => app.Configuration[k], dir => new Mimamsa.Hybrid.OnnxGenAiModel(dir, requireChecksums: !string.Equals(app.Configuration["Mimamsa:Research:Agent:SkipChecksums"], "true", StringComparison.OrdinalIgnoreCase) || !app.Environment.IsDevelopment()));
            app.Lifetime.ApplicationStopping.Register(host.Dispose);
            AgentHost = host;
            MapAgent(app, host);
        }

        app.MapPost("/api/login", async (HttpContext ctx, AppServices s) =>
        {
            if (!SameOrigin(ctx)) return Json(new { error = "origin" }, 403);
            JsonObject? body;
            try { body = (await JsonNode.ParseAsync(ctx.Request.Body))?.AsObject(); } catch { body = null; }
            var u = body?["username"]?.GetValue<string>() ?? ""; var pw = body?["password"]?.GetValue<string>() ?? "";
            var (outcome, r) = await s.Identity.LoginDetailedAsync(u.Trim(), pw, ctx.Connection.RemoteIpAddress?.ToString());
            if (outcome == IdentityStore.LoginOutcome.Throttled)
            {
                ctx.Response.Headers.RetryAfter = "60";
                return Json(new { error = "Too many sign-in attempts. Wait a few minutes and try again." }, 429);
            }
            if (r is null) return Json(new { error = "The username or password is not correct, or the account is locked." }, 401);
            ctx.Response.Cookies.Append(AppServices.SessionCookie, r.Value.token, new CookieOptions
            { HttpOnly = true, SameSite = SameSiteMode.Strict, Secure = s.SecureCookies, Path = "/", IsEssential = true });
            return Json(SessionDto(r.Value.p, s));
        });

        app.MapPost("/api/logout", async (HttpContext ctx, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is not null && (!CsrfOk(ctx, p) || !SameOrigin(ctx))) return Json(new { error = "csrf" }, 403);
            await s.Identity.LogoutAsync(ctx.Request.Cookies[AppServices.SessionCookie]);
            ctx.Response.Cookies.Delete(AppServices.SessionCookie, new CookieOptions { Path = "/", SameSite = SameSiteMode.Strict, Secure = s.SecureCookies });
            ctx.Response.Headers["Clear-Site-Data"] = "\"cache\", \"storage\"";
            return Json(new { ok = true });
        });

        app.MapGet("/api/session", async (HttpContext ctx, AppServices s) =>
        {
            var p = await User(ctx, s);
            return p is null ? Json(new { authenticated = false, release = ReleaseDto(s) }, 401) : Json(SessionDto(p, s));
        });

        // C14 F05: the client polls the serving-policy epoch while documents are open, so a withdrawal clears pages that
        // are already on screen. The poll does not refresh the session (an idle session still ends after 30 minutes).
        app.MapGet("/api/policy", async (HttpContext ctx, AppServices s) =>
        {
            var p = await s.Identity.AuthenticateAsync(ctx.Request.Cookies[AppServices.SessionCookie], touch: false);
            return p is null ? Json(new { error = "auth" }, 401) : Json(new { epoch = s.State.Epoch });
        });

        app.MapGet("/api/search", async (HttpContext ctx, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            var q = ctx.Request.Query;
            var raw = q["q"].ToString();
            if (raw.Length > 1000) return Json(new { state = "parser_error", mode = "parser_error", error = "The query is longer than 1,000 characters.", error_position = 1000 });
            var filters = new SearchFilters(Set(q["type"]), Set(q["court"]), Int(q["year_from"]), Int(q["year_to"]), Set(q["status"]));
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var service = q["service"].ToString() is { Length: > 0 } sv && sv != "all" ? sv : null;
            // C16 Stage 3: under activation the engine's hidden-document predicate is the response boundary
            // (Eligibility.Boundary), so excluded copies never enter hits, totals or facets: facets are counted exactly
            // over the surviving results (no withholding, no post-filter).
            var res = s.Search.Search(raw, filters, q["plain"] == "1", service);
            var pg = s.Search.Page(res, Int(q["page"]) ?? 1, Int(q["page_size"]) ?? SearchService.DefaultPageSize, q["sort"].ToString());
            var ms = sw.Elapsed.TotalMilliseconds;
            return Json(SearchDto(res, pg, q["sort"].ToString() is { Length: > 0 } so ? so : "relevance", s, ms, ctx));
        });

        app.MapGet("/api/documents/{docId}", async (HttpContext ctx, string docId, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            var d = s.VisibleDocument(docId);
            if (d is not null && s.BoundaryExcluded(ctx, d.DocId, d.CopySha)) d = null;
            return d is null ? Json(new { state = "unavailable", notice = NotAvailable }, 404) : Json(DocumentDto(d, s, p, ctx));
        });

        app.MapGet("/api/documents/{docId}/text", async (HttpContext ctx, string docId, int? from, int? to, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            var d = s.VisibleDocument(docId);
            if (d is null || s.BoundaryExcluded(ctx, d.DocId, d.CopySha)) return Json(new { state = "unavailable", notice = NotAvailable }, 404);
            int a = Math.Max(1, from ?? 1), b = Math.Min(d.PageCount, to ?? (a + 39));
            if (b - a > 79) b = a + 79;
            var pages = d.Pages.Values.Where(x => x.Page >= a && x.Page <= b).OrderBy(x => x.Page)
                // R1.1 quotation policy (Fable on 5396): each page says whether it may be quoted, and why not when restricted
                .Select(x => (x, q: d.QuotePage(x.Page)))
                // R1.1 (owner 18 Dec 2026): a withheld passage is replaced by its marker; anchors are mapped to the marked text
                .Select(t => new { page = t.x.Page, method = d.MethodShown(t.x), low_confidence = t.x.LowConfidence, ocr = t.x.Method == "ocr", text = t.q.Text,
                                   quotable = d.PageQuotable(t.x.Page) && d.AccessMarking is null,
                                   page_restricted = d.RestrictedPages.GetValueOrDefault(t.x.Page)?.Reason,
                                   restriction_notice = d.PageRestrictedOnly([t.x.Page]) ? SourceCompleteness.RestrictedPageNotice : null,
                                   page_notices = d.NoticesFor([t.x.Page]),
                                   passage_withheld_notice = d.PageHasWithheldPassage(t.x.Page) ? SourceCompleteness.PassageWithheldNotice : null,
                                   passages = d.Passages.Where(ps => ps.Page == t.x.Page).Select(ps => new { id = ps.PassageId, start = t.q.Map(ps.CharStart), end = t.q.Map(ps.CharEnd), para = ps.ParagraphLabel }) });
            return Json(new { doc_id = d.DocId, copy_sha256 = d.CopySha, page_count = d.PageCount, from = a, to = b,
                              derivative = DerivativeProjection(d),
                              text_pages = d.Pages.Keys.Order().ToArray(), text_reliability = TextReliabilityDto(d),
                              source_completeness = CompletenessDto(d, s, ctx), pages });
        });

        app.MapGet("/api/documents/{docId}/sections", async (HttpContext ctx, string docId, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            var d = s.VisibleDocument(docId);
            if (d is null || s.BoundaryExcluded(ctx, d.DocId, d.CopySha)) return Json(new { state = "unavailable", notice = NotAvailable }, 404);
            return Json(new { doc_id = d.DocId, note = "Headings as printed in the held copy. Amendment notes are compilation text, not a verified amendment history.",
                              sections = d.IsStatute ? Toc.Build(d).Select(e => new { number = e.Number, heading = e.Heading, page = e.Page, passage_id = e.PassageId, omitted_as_printed = e.Omitted }) : null });
        });

        app.MapGet("/api/documents/{docId}/citation", async (HttpContext ctx, string docId, int page, string? para, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            var d = s.VisibleDocument(docId);
            if (d is null || page < 1 || page > d.PageCount || s.BoundaryExcluded(ctx, d.DocId, d.CopySha)) return Json(new { state = "unavailable", notice = NotAvailable }, 404);
            var label = d.IsCaseLaw ? para : null;
            var rel = s.Generation.Release.ReleaseId;
            var permalink = LegalCitation.Permalink(rel, d.DocId, d.CopySha, page, label);
            bool ocr = d.Pages.TryGetValue(page, out var pg) && pg.Method == "ocr";
            // V3A-03: the citation of a copy incomplete at source carries the qualifier in the copied text itself
            return Json(new { legal = QualifiedCitationFor(d, page, para), internal_reference = LegalCitation.InternalReference(d.DocId, d.CopySha, page, rel) + " " + permalink,
                              permalink, ocr_page = ocr, ocr_note = ocr ? SourceCompleteness.OcrNote(d.PageQuotable(page) && d.AccessMarking is null) : null,
                              quotation_permitted = d.PageQuotable(page), completeness_note = SourceCompleteness.DiscoveryNotice(d),
                              restriction_notice = d.PageRestrictedOnly([page]) ? SourceCompleteness.RestrictedPageNotice : null,
                              page_notices = d.NoticesFor([page]),
                              source_completeness = CompletenessDto(d, s, ctx) });
        });

        app.MapGet("/api/cite", async (HttpContext ctx, string doc, string sha, int page, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            var r = CitationResolver.Resolve(s.Generation, sha, doc, page, s.Eligible.HeldEligible, s.Eligible.CurrentVisibleCopy);
            // C16 B06 boundary (activation on only): a permalink to an excluded copy, or whose current copy is excluded,
            // resolves to nothing (the same generic notice as an unknown copy)
            if (s.ActivationExcluded is not null && (s.BoundaryExcluded(ctx, doc, sha) || (r.Copy is { } rc && s.BoundaryExcluded(ctx, doc, rc))
                                                     || (r.CurrentCopy is { } cc && s.BoundaryExcluded(ctx, doc, cc))))
                return Json(new { state = "unavailable", notice = NotAvailable }, 404);
            var held = r.Copy is null ? null : s.Generation.HeldCopies.GetValueOrDefault(r.Copy + "|" + doc);
            // V3A-03: completeness is recorded for the current edition's copy only; an earlier copy's is not known here
            var cur = r.State == "CITED_COPY_ELIGIBLE" && s.VisibleDocument(doc) is { } cd && cd.CopySha == r.Copy ? cd : null;
            return Json(new { state = r.State, notice = r.Notice, copy = r.Copy, page = r.Page, doc_id = r.Copy is null ? null : doc,
                              current_copy = r.State == "CITED_COPY_ELIGIBLE_NOT_CURRENT" ? r.CurrentCopy : null,
                              copy_pages = held?.PageCount, first_release = held?.FirstRelease,
                              text_available = r.State == "CITED_COPY_ELIGIBLE",
                              quotation_permitted = cur?.PageQuotable(page) ?? false,   // R1.1: a restricted page is not quotable
                              source_completeness = cur is null ? null : CompletenessDto(cur, s, ctx) });
        });

        // ---------------- Administration (Admin role checked server-side on every call)
        app.MapGet("/api/admin/overview", async (HttpContext ctx, AppServices s) =>
        {
            var p = await User(ctx, s);
            if (p is null) return Json(new { error = "auth" }, 401);
            if (!p.IsAdmin) return Json(new { error = "This action is for Admins." }, 403);
            var g = s.Generation;
            var quarantine = g.Quarantine.Select(q => new { kind = q?["kind"]?.GetValue<string>(), id = q?["id"]?.GetValue<string>(),
                                                            reasons = (q?["reasons"] as JsonArray)?.Select(x => x?.GetValue<string>()) });
            // C16 Stage 3: under activation counts are taken over the documents the boundary leaves (never counting an
            // excluded copy) and withdrawal rows of excluded copies are left out; with activation off nothing changes.
            var docs = s.ActivationExcluded is null ? g.Documents.Values : g.Documents.Values.Where(d => !s.BoundaryExcluded(ctx, d.DocId, d.CopySha)).ToList();
            return Json(new
            {
                release = ReleaseDto(s), generation = g.GenerationId,
                // 2.2: which register, research profile and vectors the served release brought (SHA-256), and whether search by meaning is on
                product = s.Product.Digests.Count == 0 ? null : new { digests = s.Product.Digests, search_by_meaning = !s.Product.ShipsMeaning ? (bool?)null : s.Search.AgentMeaning is not null },
                verified = new { documents = docs.Count(), derivatives = docs.Count(d => d.DerivativeId is not null),
                                 candidates = docs.Sum(d => d.Candidates.Count), originals_rehashed_ok = docs.Count(d => d.OriginalVerified) },
                load_issues = g.LoadIssues, quarantine,
                withdrawals = (await s.Policy.WithdrawalsAsync()).Where(w => !NamesExcluded(ctx, s, w.DocId) && !NamesExcluded(ctx, s, w.Sha))
                                                                .Select(w => new { doc_id = w.DocId, copy = w.Sha, reason = w.Reason, actor = w.Actor, at = w.At, epoch = w.Epoch,
                                                                                    action = w.Action, scope = w.Scope, verification = w.Verification,
                                                                                    currently_withdrawn = s.State.IsDocWithdrawn(w.DocId) }),
                policy = new { epoch = s.State.Epoch, digest = s.State.Digest },
            });
        });

        // C14 owner policy: what a withdrawal of this document would cover, before the Admin confirms.
        app.MapGet("/api/admin/withdraw-scope", async (HttpContext ctx, AppServices s, string? doc_id) =>
        {
            var (p, err) = await Admin(ctx, s, post: false);
            if (err is not null) return err;
            var docId = doc_id ?? "";
            if (!s.Generation.Documents.ContainsKey(docId) || NamesExcluded(ctx, s, docId)) return Json(new { error = "unknown_document" }, 404);
            var sc = WithdrawalScope.Compute(s.Generation.Documents, s.Generation.HeldCopies.Values, docId);
            if (s.ActivationExcluded is not null)   // C16 Stage 3: excluded copies are never listed (activation only)
                sc = sc with { VerifiedDuplicates = sc.VerifiedDuplicates.Where(e => !s.BoundaryExcluded(ctx, e.DocId, e.Sha)).ToList(),
                               DistinctEditions = sc.DistinctEditions.Where(e => !s.BoundaryExcluded(ctx, e.DocId, e.Sha)).ToList(),
                               OwnCopies = sc.OwnCopies.Where(x => !s.BoundaryExcluded(ctx, docId, x)).ToList() };
            object E(ScopeEntry e) => new { doc_id = e.DocId, title = e.Title, copy = e.Sha[..12], language = e.Language, verified = e.Verified,
                                            withdrawn = s.State.IsDocWithdrawn(e.DocId) };
            return Json(new
            {
                doc_id = docId, title = s.Generation.Documents[docId].Title, withdrawn = s.State.IsDocWithdrawn(docId),
                own_copies = sc.OwnCopies.Select(x => x[..12]),
                verified_duplicates = sc.VerifiedDuplicates.Select(E), distinct_editions = sc.DistinctEditions.Select(E),
                rule = "Every copy of this document id is always included. Verified byte-identical copies under other document ids are included only if you select them. Distinct editions (other prints, languages or editions) are never included by this action.",
            });
        });

        app.MapPost("/api/admin/withdraw", async (HttpContext ctx, AppServices s, ActiveStreams active) =>
        {
            var (p, err) = await Admin(ctx, s, post: true);
            if (err is not null) return err;
            JsonObject? body;
            try { body = (await JsonNode.ParseAsync(ctx.Request.Body))?.AsObject(); } catch { body = null; }
            var docId = body?["doc_id"]?.GetValue<string>() ?? ""; var reason = (body?["reason"]?.GetValue<string>() ?? "").Trim();
            if (reason.Length < 3 || reason.Length > 500) return Json(new { error = "A reason of 3 to 500 characters is required." }, 400);
            if (!s.Generation.Documents.TryGetValue(docId, out var d)) return Json(new { error = "unknown_document" }, 404);
            var wanted = (body?["include_duplicates"] as JsonArray)?.Select(x => x?.GetValue<string>() ?? "").Where(x => x.Length > 0).Distinct().ToList() ?? new();
            var scope = WithdrawalScope.Compute(s.Generation.Documents, s.Generation.HeldCopies.Values, docId);
            var allowed = scope.VerifiedDuplicates.Select(x => x.DocId).ToHashSet();
            var refused = wanted.Where(x => !allowed.Contains(x)).ToList();
            if (refused.Count > 0)   // distinct editions and unknown ids are never withdrawn through another document
                return Json(new { error = "Only verified byte-identical copies of this document can be included.", not_verified_duplicates = refused }, 400);
            if (s.State.IsDocWithdrawn(docId) && wanted.All(s.State.IsDocWithdrawn)) return Json(new { status = "already_withdrawn", changed = false });
            var results = new List<object>();
            long epoch = s.State.Epoch; int reset = 0; bool anyChanged = false;
            foreach (var (id, sc) in new[] { (docId, "document") }.Concat(wanted.Select(w => (w, "verified-duplicate-of:" + docId))))
            {
                if (s.State.IsDocWithdrawn(id)) { results.Add(new { doc_id = id, status = "already_withdrawn" }); continue; }
                var (e, ch, rs, n) = await WithdrawOne(s, active, id, s.Generation.Documents[id], reason, p!, sc);
                epoch = e; reset += rs; anyChanged |= ch;
                results.Add(new { doc_id = id, status = "withdrawn", scope = sc, copies_withdrawn = n });
            }
            return Json(new { status = "withdrawn", changed = anyChanged, epoch, reset_streams = reset, results,
                              copies_withdrawn = scope.OwnCopies.Count, distinct_editions_not_affected = scope.DistinctEditions.Where(x => !NamesExcluded(ctx, s, x.DocId)).Select(x => x.DocId),
                              effect = "Every copy of this document (current and earlier editions) is refused for every user from now on: search, document views, citations and original delivery. Transfers of the original in progress are cut off. Pages already on a reader's screen are cleared at their next action or within about 10 seconds. Distinct editions under other document ids are not affected." });
        });

        // C14 owner policy: reinstatement needs an Admin, a recorded reason, and renewed eligibility verification.
        app.MapPost("/api/admin/reinstate", async (HttpContext ctx, AppServices s) =>
        {
            var (p, err) = await Admin(ctx, s, post: true);
            if (err is not null) return err;
            JsonObject? body;
            try { body = (await JsonNode.ParseAsync(ctx.Request.Body))?.AsObject(); } catch { body = null; }
            var docId = body?["doc_id"]?.GetValue<string>() ?? ""; var reason = (body?["reason"]?.GetValue<string>() ?? "").Trim();
            if (reason.Length < 3 || reason.Length > 500) return Json(new { error = "A reason of 3 to 500 characters is required." }, 400);
            // C16 Stage 3 (activation only): a local reinstatement never overrides the signed exclusion channel, and the
            // answer names nothing about an excluded document.
            if (NamesExcluded(ctx, s, docId)) return Json(new { state = "unavailable", notice = NotAvailable }, 404);
            if (!s.State.IsDocWithdrawn(docId)) return Json(new { error = "This document is not withdrawn." }, 409);
            var copies = await s.Policy.CopiesOfAsync(docId);
            var problems = s.Eligible.ReinstatementProblems(docId, copies);
            if (problems.Count > 0)
            {
                await s.Identity.AuditAsync(p!.UserId, "reinstate_refused", docId, string.Join(",", problems));
                return Json(new { error = "Renewed eligibility verification failed; the document stays withdrawn.", problems }, 409);
            }
            var d = s.Generation.Documents[docId];
            var verification = $"verified {DateTime.UtcNow:O}: active generation {s.Generation.GenerationId}, published, register clear, {copies.Append(d.CopySha).Distinct().Count()} copy/copies re-hashed";
            var op = "reinstate-" + Guid.NewGuid().ToString("N")[..8];
            var (epoch, _, changed) = await s.State.ReinstateAsync(docId, () => s.Policy.ReinstateDocCasAsync(docId, d.CopySha, op, reason, p!.UserId, verification));
            await s.Identity.AuditAsync(p!.UserId, "reinstate", docId, $"epoch {epoch}");
            return Json(new { status = changed ? "reinstated" : "not_changed", changed, epoch, verification });
        });

        // C14 F15: accounts, Admin unlock and the read-only audit log.
        app.MapGet("/api/admin/accounts", async (HttpContext ctx, AppServices s) =>
        {
            var (_, err) = await Admin(ctx, s, post: false);
            if (err is not null) return err;
            return Json((await s.Identity.AccountsAsync()).Select(a => new { username = a.Username, role = a.Role, disabled = a.Disabled,
                                                                             failed_count = a.FailedCount, locked = a.Locked, locked_until = a.Locked ? a.LockedUntil : null }));
        });

        app.MapPost("/api/admin/unlock", async (HttpContext ctx, AppServices s) =>
        {
            var (p, err) = await Admin(ctx, s, post: true);
            if (err is not null) return err;
            JsonObject? body;
            try { body = (await JsonNode.ParseAsync(ctx.Request.Body))?.AsObject(); } catch { body = null; }
            var user = body?["username"]?.GetValue<string>() ?? ""; var reason = (body?["reason"]?.GetValue<string>() ?? "").Trim();
            if (reason.Length < 3 || reason.Length > 500) return Json(new { error = "A reason of 3 to 500 characters is required." }, 400);
            return await s.Identity.UnlockAsync(user, p!.UserId, reason) ? Json(new { status = "unlocked" }) : Json(new { error = "unknown_account" }, 404);
        });

        app.MapGet("/api/admin/audit", async (HttpContext ctx, AppServices s, long? before, int? limit) =>
        {
            var (_, err) = await Admin(ctx, s, post: false);
            if (err is not null) return err;
            var rows = await s.Identity.AuditPageAsync(before, limit ?? 50);
            // C16 Stage 3 (activation only): a row naming an excluded copy keeps its action and time, not the object.
            return Json(new { rows = rows.Select(r => NamesExcluded(ctx, s, r.Object)
                                  ? new { id = r.Id, at = r.At, actor = r.Actor, action = r.Action, @object = (string?)null, detail = (string?)null }
                                  : new { id = r.Id, at = r.At, actor = r.Actor, action = r.Action, @object = r.Object, detail = r.Detail }),
                              next_before = rows.Count > 0 ? rows[^1].Id : (long?)null });
        });
    }

    static async Task<(Principal? p, IResult? error)> Admin(HttpContext ctx, AppServices s, bool post)
    {
        var p = await User(ctx, s);
        if (p is null) return (null, Json(new { error = "auth" }, 401));
        if (!p.IsAdmin) return (p, Json(new { error = "This action is for Admins." }, 403));
        if (post && (!CsrfOk(ctx, p) || !SameOrigin(ctx))) return (p, Json(new { error = "csrf" }, 403));
        return (p, null);
    }

    /// One document-level withdrawal through the writer-priority fence (unchanged R2-N01 protocol).
    static async Task<(long epoch, bool changed, int reset, int copies)> WithdrawOne(AppServices s, ActiveStreams active, string docId,
        DocumentRecord d, string reason, Principal p, string scope)
    {
        var copies = (await s.Policy.CopiesOfAsync(docId)).Append(d.CopySha).Distinct().ToList();
        var op = "withdraw-" + Guid.NewGuid().ToString("N")[..8];
        int reset = 0;
        var (epoch, _, changed) = await s.State.WithdrawAsync(docId, copies,
            () => s.Policy.WithdrawDocCasAsync(docId, d.CopySha, op, reason, p.UserId, scope),
            () => DeliveryTrace.Emit("admit", "policy_probe", new { operation = op, copy = d.CopySha, monotonic_ms = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() }),
            (e, dg) => DeliveryTrace.Emit("fence", "witness", new { operation = op, copy = d.CopySha, epoch = e, digest = dg }),
            () => { foreach (var c in copies) reset += active.ResetAll(Mimamsa.Core.Delivery.ServingState.Key(docId, c)); });
        DeliveryTrace.Flush();
        await s.Identity.AuditAsync(p.UserId, "withdraw", docId, $"epoch {epoch}; scope {scope}");
        return (epoch, changed, reset, copies.Count);
    }

    // ---------------------------------------------------------------- helpers
    static bool SameOrigin(HttpContext ctx)
    {
        var origin = ctx.Request.Headers.Origin.ToString();
        if (string.IsNullOrEmpty(origin)) return ctx.Request.Headers["Sec-Fetch-Site"].ToString() is "" or "same-origin" or "none";
        return Uri.TryCreate(origin, UriKind.Absolute, out var o) && o.Authority == ctx.Request.Host.Value;
    }

    public static bool CsrfOk(HttpContext ctx, Principal p)
    {
        var h = ctx.Request.Headers["X-CSRF-Token"].ToString();
        return h.Length > 0 && System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(
            System.Text.Encoding.UTF8.GetBytes(h), System.Text.Encoding.UTF8.GetBytes(p.Csrf));
    }

    static HashSet<string>? Set(Microsoft.Extensions.Primitives.StringValues v) =>
        v.Count == 0 ? null : v.SelectMany(x => (x ?? "").Split('|', StringSplitOptions.RemoveEmptyEntries)).ToHashSet(StringComparer.Ordinal);
    static int? Int(Microsoft.Extensions.Primitives.StringValues v) => int.TryParse(v.ToString(), out var i) ? i : null;

    static object ReleaseDto(AppServices s)
    {
        var r = s.Generation.Release;
        return new { release_id = r.ReleaseId, sequence = r.Sequence, created_at = r.CreatedAt, hf_repo = r.HfRepo,
                     hf_revision = r.HfRevision, hf_revision_short = r.HfRevision is { Length: >= 8 } h ? h[..8] : r.HfRevision,
                     banner = r.BannerText, auth_ledger_version = r.AuthLedgerVersion, exclusion_channel = r.ExclusionChannel,
                     generation = s.Generation.GenerationId };
    }

    static object SessionDto(Principal p, AppServices s) => new
    {
        authenticated = true, user = p.Username, role = p.Role, csrf = p.Csrf, release = ReleaseDto(s),
        degraded = SiteNoticesOf(s).Select(n => new { code = n.Code, text = n.Text }).ToArray(),
        // V3 item 7: the research-layer capability is present only when the switch is ON (OFF: the session is unchanged)
        capabilities = Capabilities(s),
        gate = GateText,
    };

    /// Set at start: this site is meant to search by meaning.
    internal static bool MeaningConfigured;

    internal const string SiteNoticesHeader = "X-Mimamsa-Site-Notices";
    static IReadOnlyList<(string Code, string Text)> SiteNoticesOf(AppServices s) => SiteNotices(MeaningConfigured || s.Product.ShipsMeaning, s.Search.AgentMeaning is not null);
    internal static string SiteNoticeCodes(AppServices s) => string.Join(",", SiteNoticesOf(s).Select(n => n.Code));

    /// Shown at the top of every page. Search by meaning that is meant to be on and is not must be told: the answers look the same, and are poorer.
    internal static IReadOnlyList<(string Code, string Text)> SiteNotices(bool meaningWanted, bool meaningOn)
    {
        var l = new List<(string, string)> { ("NOT_PRODUCTION", "Not a production installation. The library release is signed with a development key.") };
        if (meaningWanted && !meaningOn) l.Add(("MEANING_OFF", "Search by meaning is not working on this installation. Answers rest on matching words alone and can miss relevant provisions."));
        return l;
    }

    /// Session capabilities. research_layer only when the V3 research switch is ON; research_agent only when the R1 AI
    /// research agent is mapped (Mimamsa:Research:Agent:Enabled). OFF switches leave the session unchanged.
    static Dictionary<string, object> Capabilities(AppServices s)
    {
        var c = new Dictionary<string, object> { ["semantic_search"] = s.Search.ActiveSemantic is not null, ["generative_ai"] = false, ["legal_reasoning"] = false, ["notes"] = false };
        if (s.Research is not null) c["research_layer"] = true;
        if (Manual is not null) c["manual_reader"] = true;
        if (ProvisionViewOn) c["provision_view"] = true;
        if (AgentHost is { } ah) { c["research_agent"] = true; c["research_agent_synthesis"] = ah.SynthesisEnabled; if (ah.Experiment.QuestionMax != 1000) c["question_max"] = ah.Experiment.QuestionMax; }
        return c;
    }
    internal static ResearchAgentHost? AgentHost;

    /// C16 Stage 3 (activation only; false otherwise): an id an admin view would show (a doc id, or a copy hash) that
    /// the signed exclusion state excludes for this request. Such rows are shown without the id.
    static bool NamesExcluded(HttpContext ctx, AppServices s, string? id) =>
        s.ActivationExcluded is not null && id is { Length: > 0 }
        && s.BoundaryExcluded(ctx, id, s.Generation.Documents.TryGetValue(id, out var d) ? d.CopySha : id);

    static object SearchDto(SearchResult r, SearchService.ResultPage rp, string sort, AppServices s, double ms, HttpContext? ctx = null)
    {
        var ix = s.Search.Index;
        var docs = new Dictionary<string, object>();
        var passages = new List<object>();
        var terms = r.HighlightTerms.ToHashSet(StringComparer.Ordinal);
        string Link(int passage)
        {
            var p = ix.Passages[passage]; var d = ix.Docs[ix.DocOf(passage)];
            return $"/d/{Uri.EscapeDataString(d.DocId)}?p={p.Page}&a={p.PassageId}&copy={d.CopySha[..12]}";
        }
        var groups = rp.Groups.Select(g => new
        {
            doc_id = ix.Docs[g.Doc].DocId, service = ix.Service[g.Doc], passage_count = rp.PassageCounts.GetValueOrDefault(g.Doc),
            variants = g.Variants.Select(v => new { doc_id = ix.Docs[v.Doc].DocId, label = v.Label, title = ix.Docs[v.Doc].Title, language = ix.Docs[v.Doc].Language, link = Link(v.Passage), page = ix.Passages[v.Passage].Page, passage_id = ix.Passages[v.Passage].PassageId }),
        }).ToList();
        foreach (var h in rp.Hits)
        {
            var p = ix.Passages[h.PassageIndex];
            var d = ix.Docs[ix.DocOf(h.PassageIndex)];
            if (!docs.ContainsKey(d.DocId)) docs[d.DocId] = DocSummary(d, s, ctx);
            // R1.1 (Codex PR 157): mask a withheld passage by its source offset before the snippet is formatted
            var srcText = d.QuoteText(p.Page, p.Text, p.CharStart);
            var sn = Snippets.Build(srcText, terms, r.HighlightPhrases);
            d.Pages.TryGetValue(p.Page, out var pg);
            passages.Add(new
            {
                doc_id = d.DocId, passage_id = p.PassageId, page = p.Page, paragraph_label = p.ParagraphLabel, tier = h.Tier,
                // R1.1 (owner 18 Dec 2026): only a withheld passage is masked; highlights are dropped from a masked snippet
                snippet = sn.Text, highlights = sn.Highlights,
                truncated_start = sn.TruncatedStart, truncated_end = sn.TruncatedEnd,
                passage_withheld_notice = ReferenceEquals(srcText, p.Text) || srcText == p.Text ? null : SourceCompleteness.PassageWithheldNotice,
                reasons = h.Reasons, ocr = pg?.Method == "ocr", low_confidence = pg?.LowConfidence ?? false,
                // V3A-03: the snippet of a copy incomplete at source is discovery only and is never offered as a quotation
                // R2-B1 (B8): also when the copy's completeness is not established
                quotable = d.PageQuotable(p.Page), discovery_only = d.DiscoveryOnly,
                // R1.1 quotation policy: a page with a recorded defect, and a copy quoted with completeness not verified
                page_restricted = d.PageRestrictedOnly([p.Page]), completeness_not_verified = d.CompletenessNotVerified,
                restriction_notice = d.PageRestrictedOnly([p.Page]) ? SourceCompleteness.RestrictedPageNotice : null,
                page_notices = d.NoticesFor([p.Page]),
                source_notice = SourceCompleteness.DiscoveryNotice(d),
                link = $"/d/{Uri.EscapeDataString(d.DocId)}?p={p.Page}&a={p.PassageId}&copy={d.CopySha[..12]}",
            });
        }
        return new
        {
            state = r.State, mode = r.Mode, chips = r.Chips.Select(c => new { kind = c.Kind, text = c.Text, source = c.Source }),
            error = r.Error, error_position = r.ErrorPosition, total_passages = r.TotalPassages, total_documents = r.TotalDocuments,
            shown_passages = passages.Count, passages, documents = docs, groups,
            page = rp.Page, page_size = rp.PageSize, page_count = rp.PageCount, total_groups = rp.TotalGroups, sort,
            highlight_terms = r.HighlightTerms.Concat(r.HighlightPhrases.SelectMany(x => x)).Where(t => t.Length > 1 && !Text.Stopwords.Contains(t)).Distinct().Take(60),
            facets = r.Facets.ToDictionary(kv => kv.Key, kv => kv.Value.Select(v => new { value = v.Value, count = v.Count })),
            run = new { mode_label = r.Mode == "identifier" ? "Identifier match first, then lexical" : r.Mode == "lexical" ? "Lexical (BM25)" : r.Mode == "hybrid" ? "Hybrid (BM25 + embedding similarity, PoC)" : "Not run",                         semantic = s.Search.ActiveSemantic is null ? "not part of B1" : "PoC on: " + s.Search.ActiveSemantic.Description, release_id = s.Generation.Release.ReleaseId, elapsed_ms = Math.Round(ms, 1),                         service = r.Service, service_label = r.Service is { } sv2 && Mimamsa.Core.Legal.LegalIdentifierResolver.ServiceLabels.TryGetValue(sv2, out var sl) ? sl : null },
            notes = r.Notes,
            // V3 S3: separate provision list (null when the provision index is off). Units are split from the held text.
            provisions = ProvisionView.List(r, ix),
            // V3 S7: glossary entries that fired for the provision list (null when the glossary is off).
            provision_glossary = ProvisionView.Glossary(r),
            // V3 Q14: related provisions to check, from printed cross-references (null when off).
            related_provisions = ProvisionView.Related(r, ix),
            provision_references = ProvisionView.References(r),
        };
    }

    static object DocSummary(DocumentRecord d, AppServices s, HttpContext? ctx = null) => new
    {
        doc_id = d.DocId, title = d.Title, type = d.DocType, court = d.Judicial?.Court, bench = d.Judicial?.Bench, issuer = d.IssuingAuthority,
        issue_date = d.IssueDate, number = d.Number, case_numbers = d.Judicial?.CaseNumbers, neutral_citation = d.Judicial?.NeutralCitation,
        corpus_status = d.CorpusStatus, copy_sha256 = d.CopySha, retrieved_at = d.Provenance["retrieved_at"]?.GetValue<string>(),
        source_url = d.Provenance["source_url"]?.GetValue<string>(), language = d.Language, text_method = d.TextMethod,
        candidate_outcomes = d.WholeWorkInferencePermitted ? d.Candidates.Count(c => c.Type == "outcome") : 0,
        candidate_outcomes_withheld = d.WholeWorkInferencePermitted ? 0 : d.Candidates.Count(c => c.Type == "outcome"),
        release_id = s.Generation.Release.ReleaseId,
        text_reliability = d.TextAssessment?.Reliability, quoting_permitted = d.QuotingPermitted,
        source_completeness = CompletenessDto(d, s, ctx),
    };

    [GeneratedRegex(@"^JUD:JG-([0-9a-f]{12})")] private static partial Regex JudNode();

    // C16 Stage 3: one cache per generation (a process may serve several generations in turn after in-process swaps);
    // weakly keyed, so a released generation's cache goes with it.
    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<GenerationStore, Dictionary<string, List<(DocumentRecord from, Candidate c)>>> _incoming = new();
    static readonly object _inLock = new();

    static Dictionary<string, List<(DocumentRecord from, Candidate c)>> Incoming(AppServices s)
    {
        lock (_inLock)
        {
            if (_incoming.TryGetValue(s.Generation, out var cached)) return cached;
            var byPrefix = s.Generation.Documents.Values.GroupBy(d => d.CopySha[..12]).ToDictionary(g => g.Key, g => g.First().DocId);
            var map = new Dictionary<string, List<(DocumentRecord from, Candidate c)>>();
            foreach (var d in s.Generation.Documents.Values)
                foreach (var c in d.Candidates.Where(c => c.Type == "graph_edge"))
                    if (c.Payload["target"]?["node_id"]?.GetValue<string>() is { } node && JudNode().Match(node) is { Success: true } m
                        && byPrefix.TryGetValue(m.Groups[1].Value, out var target) && target != d.DocId)
                        (map.TryGetValue(target, out var l) ? l : map[target] = new()).Add((d, c));
            _incoming.AddOrUpdate(s.Generation, map);
            return map;
        }
    }

    static object? TargetLink(Candidate c, AppServices s)
    {
        var node = c.Payload["target"]?["node_id"]?.GetValue<string>();
        if (node is null) return null;
        var m = JudNode().Match(node);
        if (!m.Success) return null;
        var d = s.Generation.Documents.Values.FirstOrDefault(x => x.CopySha.StartsWith(m.Groups[1].Value, StringComparison.Ordinal));
        return d is null || s.VisibleDocument(d.DocId) is null ? null : new { doc_id = d.DocId, title = d.Title };
    }

    /// Users never see internal node ids (they can name copies by hash, including withdrawn ones): review F02.
    static JsonObject UserPayload(JsonObject p)
    {
        var o = p.DeepClone().AsObject();
        o.Remove("source_node");
        if (o["target"] is JsonObject t) { t.Remove("node_id"); }
        return o;
    }

    static object CandidateDto(Candidate c, AppServices s) => new
    {
        candidate_id = c.CandidateId, type = c.Type, status = c.Status, label = "Candidate (automated, not verified)",
        capability_restriction = c.CapabilityRestriction, deferred_findings = c.DeferredFindings,
        evaluation = c.EvaluationRef is null ? null : new
        {
            report_path = c.EvaluationRef["report_path"]?.GetValue<string>(), report_commit = c.EvaluationRef["report_commit"]?.GetValue<string>(),
            precision = c.EvaluationRef["precision"]?.GetValue<double?>(), coverage = c.EvaluationRef["coverage_or_recall"]?.GetValue<double?>(),
            ci_note = c.EvaluationRef["ci_note"]?.GetValue<string>(), human_checked = c.EvaluationRef["human_checked"]?.GetValue<bool>() ?? false,
        },
        evaluated = c.EvaluationRef is not null,
        extractor = new { name = c.Extractor["name"]?.GetValue<string>(), version = c.Extractor["version"]?.GetValue<string>(), commit = c.Extractor["artefact_commit"]?.GetValue<string>() },
        payload = UserPayload(c.Payload),
        // V3A-03: no extractor quotation is passed on from a source copy incomplete at source
        // R1.1 quotation policy (Codex PR 150): nor an anchor on a page of the source copy with a recorded defect
        anchors = c.Anchors.Select(a => (SourceQuotable(c, s) && !AnchorRestricted(c, s, a.CopySha, a.Page)) || a.Quote is null
            ? new { copy = a.CopySha, page = a.Page, page_only = a.PageOnly, passage_id = a.PassageId,
                    extractor_quote = a.Quote is null ? null : QuoteOf(c, s, a.Page, a.Quote), quote_note = a.Quote is null ? null : "Text quoted by the extractor; open the original page to read the source." }
            : new { copy = a.CopySha, page = a.Page, page_only = a.PageOnly, passage_id = a.PassageId,
                    extractor_quote = (string?)null, quote_note = (string?)(SourceQuotable(c, s) ? SourceCompleteness.RestrictedPageNotice
                                                                                        : SourceIncompleteOf(c, s) ? SourceCompleteness.QuoteNotice
                                                                                        : SourceCompleteness.NotEstablishedQuoteNotice) }),
        source_incomplete = SourceIncompleteOf(c, s),
        source_discovery_only = !SourceQuotable(c, s),
        target_in_library = c.Type == "graph_edge" ? TargetLink(c, s) : null,
    };

    /// V3A-02: the served derivative as projected to clients. `quoting_permitted` is the single quotation gate
    /// (DocumentRecord.QuotingPermitted, alias QuotableText: producer permission AND not incomplete at source AND a
    /// G06-bound or non-C16 derivative); `text_binding` says which binding; `quote_refusal` says why it is refused.
    internal static object DerivativeProjection(DocumentRecord d) =>
        new { id = d.DerivativeId, text_sha256 = d.DerivativeTextSha, pipeline = d.PipelineName, version = d.PipelineVersion,
              quoting_permitted = d.QuotingPermitted, text_binding = d.TextBinding, quote_refusal = d.QuoteRefusal,
              identity_quoting = d.IdentityQuoting, quote_permission_conflict = d.QuotePermissionConflict };

    /// False when the candidate's source copy is discovery-only (incomplete at source, or, R2-B1 B8, completeness not
    /// established): its extractor quotations are not passed on.
    static bool AnchorRestricted(Candidate c, AppServices s, string? copy, int page) =>
        s.Generation.Documents.GetValueOrDefault(c.SourceDocId) is { } d && d.RestrictedPages.ContainsKey(page)
        && (copy is null || d.CopySha.StartsWith(copy, StringComparison.Ordinal) || copy.StartsWith(d.CopySha, StringComparison.Ordinal));
    /// R1.1 (owner 18 Dec 2026): an extractor quotation with any withheld passage of its source page masked.
    static string QuoteOf(Candidate c, AppServices s, int page, string quote) =>
        s.Generation.Documents.GetValueOrDefault(c.SourceDocId) is { } d ? d.QuoteText(page, quote) : quote;
    static bool SourceQuotable(Candidate c, AppServices s) => s.Generation.Documents.GetValueOrDefault(c.SourceDocId) is not { DiscoveryOnly: true };
    static bool SourceIncompleteOf(Candidate c, AppServices s) => s.Generation.Documents.GetValueOrDefault(c.SourceDocId) is { SourceIncomplete: true };

    static object DocumentDto(DocumentRecord d, AppServices s, Principal p, HttpContext? ctx = null)
    {
        var rel = s.Generation.Release;
        var prov = d.Provenance;
        // A4 families are linked to this document only through evidence that resolves to this verified copy; every
        // version of a linked family is then listed (so a later omission version without a held copy still shows).
        var families = s.Generation.ProvisionVersions.Where(v => v.Evidence.Any(e => e.DocId == d.DocId)).Select(v => v.Family).ToHashSet();
        // A4 'edition' text and HF-free evidence never name a withdrawn copy: redaction below uses the same eligibility.
        var versions = s.Generation.ProvisionVersions.Where(v => families.Contains(v.Family)).ToList();
        var incoming = Incoming(s).GetValueOrDefault(d.DocId) ?? new();
        return new
        {
            doc_id = d.DocId, doc_type = d.DocType, title = d.Title, number = d.Number, issuing_authority = d.IssuingAuthority,
            issue_date = d.IssueDate, effective_date = d.EffectiveDate, language = d.Language,
            // C14 S3 (F07): the header's language marker and reliability chip read these (they were computed but not sent)
            language_detected = d.TextAssessment?.DetectedLanguage,
            language_name = LanguageName(d.Language ?? d.TextAssessment?.DetectedLanguage),
            text_reliability = TextReliabilityDto(d),
            corpus_status = d.CorpusStatus, corpus_status_note = d.CorpusStatusNote, corpus_status_as_of = d.CorpusStatusAsOf,
            corpus_status_label = "Corpus status (display-only summary from the crawler metadata; not legal applicability)",
            text_method = d.TextMethod, ai_transcribed_pages = d.PageNotices.Keys.Count(d.AiTranscribed), scanner_text_pages = d.PageNotices.Keys.Count(d.ScannerText), ocr_confidence = d.OcrConfidence, quoting_permitted = d.QuotingPermitted, text_binding = d.TextBinding,
            // V3A-03: completeness projected with the quotation and inference decisions it drives
            source_completeness = CompletenessDto(d, s, ctx),
            copy = new { sha256 = d.CopySha, bytes = d.CopyBytes, page_count = d.PageCount, completeness = d.Completeness,
                         rehashed_at_load = d.OriginalVerified, vault_key = $"vault/sha256/{d.CopySha[..2]}/{d.CopySha}" },
            judicial = d.Judicial is null ? null : new
            {
                court = d.Judicial.Court, bench = d.Judicial.Bench, case_numbers = d.Judicial.CaseNumbers, neutral_citation = d.Judicial.NeutralCitation,
                reported_citations = d.Judicial.ReportedCitations, petitioner = d.Judicial.Petitioner, respondent = d.Judicial.Respondent, judges = d.Judicial.Judges,
                judges_note = "Judges as recorded by the crawler; the list may be incomplete (review F06: SC records often hold only the first judge). Read the bench from the original.",
                cover_case_numbers = d.Judicial.CaseNumbers.Count == 0 && d.Pages.TryGetValue(1, out var p1) ? Mimamsa.Core.Search.Identifiers.CoverCaseNumberStrings(p1.Text).Distinct().Take(6).ToArray() : Array.Empty<string>(),
                cover_case_numbers_note = "Printed near the top of page 1; extracted automatically, not verified (candidate).",
            },
            field_origin = d.FieldOrigin,
            status_axes = Axes.Select(a => new
            {
                axis = a.key, label = a.label, value = d.StatusAxes[a.key]?["value"]?.GetValue<string>(),
                basis = d.StatusAxes[a.key]?["basis"]?.GetValue<string>(), evidence_ref = d.StatusAxes[a.key]?["evidence_ref"]?.GetValue<string>(),
                recorded_at = d.StatusAxes[a.key]?["recorded_at"]?.GetValue<string>(), policy_v1 = d.StatusAxes[a.key]?["policy_v1"],
            }),
            provenance = new
            {
                source_url = prov["source_url"]?.GetValue<string>(), retrieved_at = prov["retrieved_at"]?.GetValue<string>(),
                acquisition_channel = prov["acquisition_channel"]?.GetValue<string>(), source_system = prov["source_system"]?.GetValue<string>(),
                source_record_id = prov["source_record_id"]?.GetValue<string>(), original_filename = prov["original_filename"]?.GetValue<string>(),
                aliases = prov["aliases"], hf = prov["hf"], release_id = rel.ReleaseId, generation = s.Generation.GenerationId,
                pipeline = new { id = d.DerivativeId, name = d.PipelineName, version = d.PipelineVersion, text_sha256 = d.DerivativeTextSha },
                access_marking = d.AccessMarking, publication_history = new[] { new { channel = "RELEASE_ACTIVATION", release_id = rel.ReleaseId, actor = p.IsAdmin ? "site import (B1 build)" : null } },
            },
            pages = d.Pages.Values.OrderBy(x => x.Page).Select(x => new { page = x.Page, method = d.MethodShown(x), ocr = x.Method == "ocr", low_confidence = x.LowConfidence, chars = x.Length,
                // owner PD-QUAL-ER2008: page notices reach the Original view too (exact copy only)
                page_notices = d.NoticesFor([x.Page]),
                referred_to_by = Mimamsa.Core.Statutes.Annexures.ParentsAt(d, x.Page).Select(r => new { label = r.Label, link = $"/provision/{Uri.EscapeDataString(d.DocId)}/{Uri.EscapeDataString(r.Number)}" }) }),
            // V3A-03: a disposition is a whole-work inference; it is withheld for a copy incomplete at source
            outcomes = d.WholeWorkInferencePermitted ? d.Candidates.Where(c => c.Type == "outcome").Select(c => CandidateDto(c, s)) : Enumerable.Empty<object>(),
            outcomes_withheld = d.WholeWorkInferencePermitted ? 0 : d.Candidates.Count(c => c.Type == "outcome"),
            outcomes_withheld_notice = SourceCompleteness.OutcomesWithheldNotice(d),
            edges_out = d.Candidates.Where(c => c.Type == "graph_edge").Take(400).Select(c => CandidateDto(c, s)),
            edges_out_total = d.Candidates.Count(c => c.Type == "graph_edge"),
            edges_in = incoming.Where(x => s.VisibleDocument(x.from.DocId) is not null).Take(200)
                               .Select(x => new { from_doc = x.from.DocId, from_title = x.from.Title, candidate = CandidateDto(x.c, s) }),
            provision_versions = versions.Select(v => new
            {
                version_id = v.VersionId, family = v.Family, provision = v.Provision, version_kind = v.VersionKind, change_summary = v.ChangeSummary,
                effective_from = new { status = v.EffectiveFromStatus, date = v.EffectiveFromDate, reported_date = v.ReportedDate },
                effective_to_status = v.EffectiveToStatus, currency = v.CurrencyStatus, determination_state = v.DeterminationState,
                evidence = v.Evidence.Select(e => e.DocId is not null && s.VisibleDocument(e.DocId) is null
                    ? new { role = e.Role, copy = (string?)null, doc_id = (string?)null, page = (int?)null, edition = (string?)null, resolution = "COPY_NOT_AVAILABLE_IN_THIS_INSTALLATION" }
                    : new { role = e.Role, copy = e.DocId is null ? null : e.Sha, doc_id = e.DocId, page = e.Page, edition = e.Edition, resolution = e.Resolution }),
                label = "Temporal version candidate (A4): AUTOMATED_CANDIDATE_NOT_VERIFIED. Temporal chain not established.",
                linked_by = v.Evidence.Any(e => e.DocId == d.DocId) ? "evidence in this copy" : "same provision family as evidence in this copy",
            }),
            citation = new
            {
                legal = SourceCompleteness.Qualify(LegalCitation.Format(d, null, null), d),
                internal_template = LegalCitation.InternalReference(d.DocId, d.CopySha, null, rel.ReleaseId),
                release_id = rel.ReleaseId,
            },
            absence_notice = "Extracted links are candidates. No extracted link does not mean there is no related or adverse authority.",
        };
    }

    /// Legal citation for a passage (pinpoint para where the judgment prints numbered paragraphs, else page).
    public static string CitationFor(DocumentRecord d, int page, string? para) =>
        LegalCitation.Format(d, page, d.IsCaseLaw ? para : null);
}
