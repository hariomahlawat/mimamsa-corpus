// R1.1 annotated provision view: one section, rule or regulation per screen (design: Fable e593c995, section 5B).
// Mapped only when Mimamsa:ProvisionView:Enabled is true.
//   GET /api/provision?doc=&number=   status, held text, recorded changes, related provisions, citing judgments, and the
//                                     instruments referred to that are not in the library
// Read-only and the same for Admin and User. Every document named is checked for visibility on each request. The
// Manual's note is NOT part of this response: the page reads it from /api/manual/unit, so the Manual's text keeps one route
// with its own access decision. Nothing here is a legal finding; records are automated candidates unless read from text.
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;

namespace Mimamsa.Web;

public static partial class Api
{
    public const string ProvisionViewKey = "Mimamsa:ProvisionView:Enabled";
    internal static bool ProvisionViewOn;

    static ProvisionIndex? PagesOf(AppServices s) => s.Search.PageProvisions;
    static ProvisionIndex? ProvisionsOf(AppServices s) => s.Search.Provisions ?? s.Search.AgentProvisions ?? s.Search.BrowseProvisions;

    /// What the page of a provision offers beyond its text, for a one-line link beside a quoted passage; null when it offers nothing more.
    internal static object? ProvisionMore(GenerationStore g, Mimamsa.Core.Search.ProvisionIndex pix, int at, Func<string, bool> seen)
    {
        var u = pix.Units[at];
        var (from, to) = pix.ReferencesOf(at);
        int judgments = ProvisionDossier.CitedBy(g, u).Count(c => seen(c.DocId)), changes = ProvisionDossier.History(g, u, seen).Count(h => ProvisionDossier.IsChange(h.Kind)),
            related = from.Where(r => r.Relation == "refers_to").Select(r => r.To).Concat(to.Where(r => r.Relation == "refers_to").Select(r => r.From)).Distinct().Count(i => seen(pix.Units[i].DocId));
        return judgments + changes + related == 0 && !pix.DividedOtherwiseThanSearch.Contains(u.DocId) ? null
            : new { label = ProvisionView.Label(u), link = $"/provision/{Uri.EscapeDataString(u.DocId)}/{Uri.EscapeDataString(u.Number)}", judgments, changes, related };
    }

    /// Of the provisions a passage overlaps, those whose printed number opens the shown words. A passage can also touch the end
    /// of the provision before it: with several and none printed, no provision is named rather than the wrong one.
    internal static List<T> ProvisionsPrinted<T>(IReadOnlyList<T> units, Func<T, string> number, string? opening, string text)
    {
        var printed = units.Where(u => new[] { opening, text }.Any(t => t is not null
            && System.Text.RegularExpressions.Regex.IsMatch(t, @"(?m)^\W*" + System.Text.RegularExpressions.Regex.Escape(number(u)) + @"\s*\."))).ToList();
        return printed.Count > 0 ? printed : units.Count == 1 ? [units[0]] : [];
    }

    /// Whether a provision goes on after the shown words. Compared by letters and digits only, because the shown text and the
    /// provision's paragraphs break lines differently. Words not found in the provision say nothing either way: false.
    internal static bool GoesOnAfter(IEnumerable<string> paragraphs, string shown)
    {
        static string Plain(string t) => new(t.Where(char.IsLetterOrDigit).Select(char.ToLowerInvariant).ToArray());
        string whole = Plain(string.Concat(paragraphs)), tail = Plain(shown);
        if (tail.Length > 50) tail = tail[^50..];
        int at = tail.Length < 20 ? -1 : whole.LastIndexOf(tail, StringComparison.Ordinal);
        return at >= 0 && whole.Length - at - tail.Length > 25 && !FootnoteOpens().IsMatch(whole[(at + tail.Length)..]);
    }
    /// What is left opens with a numbered amendment footnote: the provision itself has ended.
    [System.Text.RegularExpressions.GeneratedRegex(@"^\d{1,3}(?:subsby|insby|omittedby|addedby|repby|thewords?)")]
    private static partial System.Text.RegularExpressions.Regex FootnoteOpens();

    /// The page a copy's own split opens the provision on.
    static int? PageInCopy(ProvisionIndex pix, DocumentRecord copy, string number) =>
        pix.Units.FirstOrDefault(x => x.DocId == copy.DocId && x.Number.Equals(number, StringComparison.OrdinalIgnoreCase)) is { } u && !ProvisionRemainder.Misread(copy, u) ? u.StartPage : null;
    /// Where a number that has no provision of its own is printed or listed, and what to say about it. Null when it is nowhere in the copy.
    internal static (string Notice, string Link, int Page)? NotSeparated(AppServices s, Func<string, bool> seen, string doc, string number)
    {
        if (!seen(doc) || !s.Generation.Documents.TryGetValue(doc, out var own)) return null;
        if (ProvisionRemainder.PageOfMissed(own, number) is { } inside)
            return ($"Number {number} is held here, on page {inside}, but it was not separated from the provision before it. Read it on that page.", $"/d/{Uri.EscapeDataString(doc)}?p={inside}", inside);
        // the page that prints the heading: in this copy first, then in another copy of the same instrument
        foreach (var c in s.Generation.Documents.Values.Where(x => ProvisionRemainder.IsCopyOf(x, doc)).OrderBy(x => x.DocId, StringComparer.Ordinal).Prepend(own))
            if (seen(c.DocId) && (ProvisionRemainder.PageOfPrinted(c, number) ?? (c.DocId == doc || PagesOf(s) is not { } pix ? null : PageInCopy(pix, c, number))) is { } printed)
                return (c.DocId == doc ? $"Number {number} was not separated when this document was read. Its heading is printed on page {printed}. Read it there."
                            : $"Number {number} could not be shown from this copy. Another copy held here, \u201c{c.Title}\u201d ({Mimamsa.Core.Legal.LegalIdentifierResolver.VariantLabel(c).ToLowerInvariant()}), prints its heading on page {printed}. The two copies may not show the law on the same date: check which one you need.",
                        $"/d/{Uri.EscapeDataString(c.DocId)}?p={printed}", printed);
        if (ProvisionRemainder.PageOfListed(own, number) is { } listed)
            return ($"Number {number} is named in a list of headings on page {listed}, such as a table of contents, but the text of the provision was not separated when this document was read. Open the document and look for it there.",
                    $"/d/{Uri.EscapeDataString(doc)}?p={listed}", listed);
        return null;
    }

    static void MapProvision(WebApplication app)
    {
        app.MapGet("/api/provision", async (HttpContext ctx, AppServices s) =>
        {
            if (await User(ctx, s) is null) return Json(new { error = "auth" }, 401);
            string doc = ctx.Request.Query["doc"].ToString(), number = ctx.Request.Query["number"].ToString().Trim();
            bool Seen(string id) => s.VisibleDocument(id) is { } v && !s.BoundaryExcluded(ctx, v.DocId, v.CopySha);
            var pix = PagesOf(s);
            int at = pix is null || !Seen(doc) ? -1 : pix.Units.ToList().FindIndex(x => x.DocId == doc && x.Number.Equals(number, StringComparison.OrdinalIgnoreCase));
            if (at >= 0 && ProvisionRemainder.Misread(s.Generation.Documents[doc], pix!.Units[at])) at = -1;      // other words were read as this provision
            if (at < 0 && pix is not null && Seen(doc) && s.Generation.Documents.TryGetValue(doc, out var vol) && ProvisionDossier.PrintedBlank(vol, number))
                return Json(new { state = "blank", notice = $"Paragraph {number} is printed blank in the copy held here." }, 404);
            if (at < 0 && pix is not null && NotSeparated(s, Seen, doc, number) is { } where)
                return Json(new { state = "not_separated", notice = where.Notice, link = where.Link, page = where.Page }, 404);
            if (at < 0 && pix is not null && Seen(doc) && s.Generation.Documents.TryGetValue(doc, out var whole) && ProvisionSegmenter.KindOf(whole) is not null)
                return Json(new { state = "no_such_number", notice = $"No provision numbered {(number.Length <= 12 ? number : number[..12] + "\u2026")} was found in this document. Either it has no such number, or the number could not be read. The document itself can be opened and read." ,
                                  link = $"/d/{Uri.EscapeDataString(doc)}", page = 1 }, 404);
            if (at < 0) return Json(new { state = "unavailable", notice = NotAvailable }, 404);
            var g = s.Generation; var u = pix!.Units[at]; var d = g.Documents[doc];
            var history = ProvisionDossier.History(g, u, Seen);
            var text = ProvisionDossier.Paragraphs(d, u);
            // R1.1 quotation policy (Codex PR 150): quotable only when every page the provision spans may be quoted
            var spanned = ProvisionDossier.ProvisionPages(d, u);
            var status = ProvisionDossier.Status(u.Omitted, history, LawStatus.For(doc, g.Relations, g.Documents, Seen), u.Caution, string.Join("\n", text));
            // the notified starting date of a whole Act, and whether the notification excepts this section
            var start = LawStatus.ForPassage(doc, string.Join("\n", text), g.Relations, g.Documents, new Dictionary<string, LaterDecision>(), _ => [], [u.Number], Seen)
                is { Code: "commencement" or "commencement_excepted" } cm ? cm.Label + ". " + cm.Text.Replace("This passage concerns", "This page concerns") : null;
            object Near(int i) => i >= 0 && i < pix.Units.Count && pix.Units[i].DocId == doc ? ProvisionLink(pix.Units[i]) : null!;
            object Page(string id, int? page) => new { doc_id = id, page, title = g.Documents[id].Title };

            var (from, to) = pix.ReferencesOf(at);
            List<object> Linked(IEnumerable<(int Unit, string Printed)> refs) => refs.GroupBy(r => r.Unit).Select(x => x.First())
                .Where(r => Seen(pix.Units[r.Unit].DocId)).OrderBy(r => pix.Units[r.Unit].DocId != doc).ThenBy(r => r.Unit)
                .Select(r => (object)new { provision = ProvisionLink(pix.Units[r.Unit]), same_document = pix.Units[r.Unit].DocId == doc, printed = r.Printed }).ToList();

            var cited = ProvisionDossier.CitedBy(g, u).Where(c => Seen(c.DocId)).Select(c => (c, d: g.Documents[c.DocId]))
                .OrderByDescending(x => x.d.IssueDate, StringComparer.Ordinal).ThenBy(x => x.d.DocId, StringComparer.Ordinal).ToList();

            var notHeld = s.Search.NotHeldInstruments(string.Join("\n", text)).Select(n => new { name = n, why = "Named in the text of this provision." })
                .Concat(history.Where(h => !h.InstrumentHeld && ProvisionDossier.IsChange(h.Kind))
                    .Select(h => h.Instrument).Distinct().Select(n => new { name = n, why = "Recorded in the amendment history; no copy of it is in the library." })).ToList();

            return Json(new
            {
                provision = ProvisionLink(u), title = d.Title, doc_id = doc, page = u.StartPage, previous = Near(at - 1), next = Near(at + 1),
                status = new { code = status.Code, label = status.Label, text = status.Text },
                // R1.1 (owner 18 Dec 2026): a withheld passage on any page of the provision is masked; the rest is quoted
                text = ProvisionDossier.QuotableParagraphs(d, u),   // Codex PR 157: masked per source page
                passage_withheld_notice = spanned.Any(d.PageHasWithheldPassage) ? SourceCompleteness.PassageWithheldNotice : null,
                ocr = d.Pages.TryGetValue(u.StartPage, out var pg) && pg.Method == "ocr", quotable = d.PagesQuotable(spanned) && d.AccessMarking is null,
                page_restricted_notice = d.PageRestrictedOnly(spanned) ? SourceCompleteness.RestrictedPageNotice : null, completeness_not_verified = d.CompletenessNotVerified,
                source_notices = ProvisionDossier.SourceNotices(d).Prepend(ProvisionDossier.CommencementNotice(d)).Prepend(start).Prepend(ProvisionRemainder.MissedNotice(d, u) ?? ProvisionDossier.GapNotice(d, u.Number, at + 1 < pix.Units.Count && pix.Units[at + 1].DocId == doc ? pix.Units[at + 1].Number : null)).Append(ProvisionDossier.LayoutNotice(d))
                    // Codex PR 150: the page-defect notice is shown with the text (provision.js renders source_notices)
                    .Append(d.PageRestrictedOnly(spanned) ? SourceCompleteness.RestrictedPageNotice : null).OfType<string>()
                    .Concat(d.NoticesFor(spanned)),   // owner PD-QUAL-ER2008: page notices go with the text
                annexures = Annexures.Of(d).Where(a => a.Parents.Contains(u.Number, StringComparer.OrdinalIgnoreCase)).Select(a => (book: d, a, name: a.Name))
                    .Concat(Annexures.InOtherBooks(g.Documents, doc, u.Number).Where(x => Seen(x.Book.DocId)).Select(x => (book: x.Book, a: x.Entry, name: $"{x.Entry.Name} ({x.Book.Title})")))
                    .Select(x => new { x.name, notice = x.a.Notice, beside = x.a.Beside, page = x.a.Pages.Count == 0 ? (int?)null : x.a.Pages[0], link = x.a.Pages.Count == 0 ? null : $"/d/{Uri.EscapeDataString(x.book.DocId)}?p={x.a.Pages[0]}" }),
                prints_notes = u.HasNotes, regulations = u.Kind == ServiceRegulations.Kind,
                history = history.Select(h => new
                {
                    kind = h.Kind, is_change = ProvisionDossier.IsChange(h.Kind), change = h.Change, instrument = h.Instrument, instrument_date = h.InstrumentDate, when = h.When, date_stated = h.DateStated,
                    instrument_held = h.InstrumentHeld, conflicting = h.Conflicting, savings = h.Savings,
                    pages = h.HeldPages.Where(e => e.DocId is not null && Seen(e.DocId)).GroupBy(e => (e.DocId, e.Page)).Select(e => Page(e.Key.DocId!, e.Key.Page)),
                }),
                history_note = "Found automatically from the instruments held here. It has not been checked by a legal officer and may be incomplete.",
                refers_to = Linked(from.Where(r => r.Relation == "refers_to").Select(r => (r.To, r.Printed))),
                referred_to_by = Linked(to.Where(r => r.Relation == "refers_to").Select(r => (r.From, r.Printed))),
                judgments = cited.Select(x => new
                {
                    doc_id = x.d.DocId, title = x.d.Title, court = x.d.Judicial?.Court, date = x.d.IssueDate, page = x.c.Page, mentions = x.c.Mentions,
                    page_notices = x.c.Page is int jp ? x.d.NoticesFor([jp]) : [],
                    quote = x.d.AccessMarking is null ? x.d.QuotableExcerpt(x.c.Page, x.c.Quote) : null,   // Codex PR 157: masked
                }),
                judgments_note = "Found automatically. A citation does not show how the court treated the provision, and other judgments may cite it.",
                not_held = notHeld,
            });
        });
    }

    static object ProvisionLink(ProvisionUnit u) => new
    {
        doc_id = u.DocId, number = u.Number, label = (u.Kind switch { "r" => "Rule ", "reg" => "Regulation ", ServiceRegulations.Kind => "Paragraph ", _ => "Section " }) + u.Number,
        heading = u.Heading, instrument = u.DocTitle, omitted = u.Omitted, href = $"/provision/{Uri.EscapeDataString(u.DocId)}/{Uri.EscapeDataString(u.Number)}",
    };
}
