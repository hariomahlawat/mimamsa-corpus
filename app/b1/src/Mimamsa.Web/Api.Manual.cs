// R1.1: the Manual of Military Law reader (owner decision, 16 December 2026: every signed-in user may read and search it).
// Mapped only when Mimamsa:Manual:Reader:Enabled is "true".
//   GET /api/manual/contents      chapters, sections and rules (headings only)
//   GET /api/manual/unit?id=      one paragraph, or the Manual's page on one section or rule
//   GET /api/manual/search?q=     ranked units with a short extract
// Every response says the Manual is guidance, not law. Cited provisions link to the held Act or Rules the caller may see,
// with their recorded status. Text and queries are never logged (requests are logged by route template only).
using Mimamsa.Core.Manual;
using Mimamsa.Core.Search;
using Mimamsa.Core.Statutes;

namespace Mimamsa.Web;

public static partial class Api
{
    public const string ManualNotice = "The Manual explains military law; it is not a source of law and may describe provisions that have since changed. " +
        "Check the current Act, Rules and judgments before relying on it.";
    internal static ManualReader? Manual;

    static void MapManual(WebApplication app, ManualReader reader)
    {
        app.MapGet("/api/manual/contents", async (HttpContext ctx, AppServices s) =>
        {
            if (await ManualDenied(ctx, s, reader) is { } no) return no;
            var omitted = HeldOmitted(s);
            return Json(new
            {
                notice = ManualNotice,
                groups = reader.Units.GroupBy(u => (u.Kind, u.Group, u.GroupTitle)).Select(g => new
                {
                    kind = g.Key.Kind, group = g.Key.Group, title = g.Key.GroupTitle,
                    units = g.Select(u => new { id = u.Id, number = u.Number, heading = u.Heading, status = ManualStatus(u, omitted) }),
                }),
            });
        });

        app.MapGet("/api/manual/unit", async (HttpContext ctx, AppServices s) =>
        {
            if (await ManualDenied(ctx, s, reader) is { } no) return no;
            if (reader.Find(ctx.Request.Query["id"].ToString()) is not { } u) return Json(new { error = "not found" }, 404);
            var omitted = HeldOmitted(s);
            int i = reader.Units.ToList().IndexOf(u);
            string? Near(int j) => j >= 0 && j < reader.Units.Count && reader.Units[j].Group == u.Group ? reader.Units[j].Id : null;
            return Json(new
            {
                notice = ManualNotice, id = u.Id, kind = u.Kind, group = u.Group, title = u.GroupTitle, number = u.Number, heading = u.Heading,
                text = u.Text, notes = u.Notes, status = ManualStatus(u, omitted), edition = ManualEdition(u),
                status_recorded = u.Kind != ManualUnit.Provision || u.StatuteStatus is not null || ManualStatus(u, omitted) is not null,
                not_held = ArmyRegulations().IsMatch(u.Text + " " + u.Notes) ? s.Search.NotHeldInstruments("Regulations for the Army") : [], previous = Near(i - 1), next = Near(i + 1),
                provisions = u.Refs.Select(k => ManualProvision(s, reader, k, omitted)).ToList(),
                cited_by = u.Kind != ManualUnit.Provision ? null
                    : reader.Units.Where(x => x.Kind == ManualUnit.Paragraph && x.Refs.Contains(u.Id)).Select(x => new { id = x.Id, label = $"{x.Group}, para {x.Number}", heading = x.Heading }).ToList(),
                // provisions and Regulations paragraphs the notes point to (a provision page's own number is left out)
                points_to = u.Kind != ManualUnit.Provision ? [] : ManualReader.ProvisionsNamed(u.Notes).Where(k => k != u.Id).Select(k => ManualProvision(s, reader, k, omitted)).ToList(),
                regulations_paras = ManualReader.RegulationsParas(u.Text + "\n" + u.Notes),
                regulations = RegulationsLinks(s, ManualReader.RegulationsParas(u.Text + "\n" + u.Notes)),
                removed = ManualRemoved(s, u),
                // a code the text names that held law records as repealed: said beside the text, from the printed repeal section
                replaced_codes = CurrentLaw.ReplacedCodesNamed(u.Text + " " + u.Notes).Where(d => s.VisibleDocument(d) is not null)
                    .Select(d => LawStatus.For(d, s.Generation.Relations, s.Generation.Documents, x => s.VisibleDocument(x) is not null) is { } l
                        ? new { title = s.Generation.Documents[d].Title, text = l.Text } : null).Where(x => x is not null).ToList(),
            });
        });

        // Manual entries that cite one paragraph of the Regulations for the Army (names and places only, no Manual text)
        app.MapGet("/api/manual/regulations", async (HttpContext ctx, AppServices s) =>
        {
            if (await ManualDenied(ctx, s, reader) is { } no) return no;
            var para = ctx.Request.Query["para"].ToString().Trim();
            // R1.1: whether a held volume prints this paragraph, and where (the right volume), so a page can say "no such paragraph"
            // rather than show the same empty list as a real paragraph the Manual does not cite
            var unit = (ProvisionsOf(s)?.Units ?? []).FirstOrDefault(x => x.Kind == Mimamsa.Core.Search.ServiceRegulations.Kind && x.DocTitle.Contains("for the Army", StringComparison.OrdinalIgnoreCase)
                && s.VisibleDocument(x.DocId) is not null && x.Number.Equals(para, StringComparison.OrdinalIgnoreCase));
            bool printed = unit is not null;
            var held = unit is null ? null : new { number = unit.Number, doc_id = unit.DocId, heading = unit.Heading,
                view = ProvisionViewOn ? $"/provision/{Uri.EscapeDataString(unit.DocId)}/{Uri.EscapeDataString(unit.Number)}" : $"/d/{Uri.EscapeDataString(unit.DocId)}?p={unit.StartPage}" };
            return Json(new
            {
                notice = ManualNotice,
                paragraph = held, held = printed,
                held_notice = printed ? null : $"No paragraph {para} is printed in the Regulations for the Army held here.",
                cited_by = reader.CitingRegulations(para).Select(x => new
                { id = x.Id, label = x.Kind == ManualUnit.Provision ? (x.Id.StartsWith("r.", StringComparison.Ordinal) ? "Notes on rule " : "Notes on section ") + x.Number : $"{x.Group}, para {x.Number}", heading = x.Heading }),
            });
        });

        app.MapGet("/api/manual/search", async (HttpContext ctx, AppServices s) =>
        {
            if (await ManualDenied(ctx, s, reader) is { } no) return no;
            var omitted = HeldOmitted(s);
            var q = ctx.Request.Query["q"].ToString().Trim();
            if (q.Length is < 2 or > 300) return Json(new { error = "Enter 2 to 300 characters." }, 400);
            return Json(new
            {
                notice = ManualNotice, query = q,
                results = reader.Search(q).Select(h => new
                { id = h.Unit.Id, kind = h.Unit.Kind, group = h.Unit.Group, title = h.Unit.GroupTitle, number = h.Unit.Number, heading = h.Unit.Heading, status = ManualStatus(h.Unit, omitted), snippet = h.Snippet }),
            });
        });
    }

    static async Task<IResult?> ManualDenied(HttpContext ctx, AppServices s, ManualReader reader)
    {
        var p = await User(ctx, s);
        return p is null ? Json(new { error = "auth" }, 401) : reader.MayRead(p.Role) ? null : Json(new { error = "role" }, 403);
    }

    /// Keys of provisions printed as omitted in the held Act and Rules the caller may see. The Manual's own records carry no
    /// status for any rule, so without this an omitted rule's page would show no warning.
    static HeldStatus HeldOmitted(AppServices s) => new(OmittedKeys(s), AmendedKeys.GetValue(s.Generation, g =>
        new[] { ("act-army-1950", "s", "s."), ("rules-army-rules-1954", "r", "r.") }.SelectMany(x =>
        {
            var code = Core.Graph.GraphIds.InstrumentCode(x.Item1);
            return g.ProvisionVersions.Where(v => Core.Graph.GraphIds.CodeFromA4Family(v.Family) == code && ProvisionDossier.IsChange(v.VersionKind) && v.Provision.Trim().StartsWith(x.Item2 + ".", StringComparison.OrdinalIgnoreCase))
                    .Select(v => x.Item3 + v.Provision.Trim()[(x.Item2.Length + 1)..]);
        }).ToHashSet(StringComparer.OrdinalIgnoreCase)));
    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Mimamsa.Core.Generation.GenerationStore, HashSet<string>> AmendedKeys = new();

    /// What the held Act and Rules record about the provisions the Manual prints: omitted, or changed by an instrument.
    sealed record HeldStatus(HashSet<string> Omitted, HashSet<string> Amended) { public bool Contains(string id) => Omitted.Contains(id); }

    static HashSet<string> OmittedKeys(AppServices s) =>
        ProvisionsOf(s)?.Units.Where(x => x.Omitted && x.DocId is "act-army-1950" or "rules-army-rules-1954")
            .Where(x => s.VisibleDocument(x.DocId) is not null)
            .Select(x => (x.DocId == "act-army-1950" ? "s." : "r.") + x.Number).ToHashSet(StringComparer.OrdinalIgnoreCase) ?? [];

    /// Subjects the commentary or notes describe whose provision is printed as omitted in the held Act or Rules (from that
    /// text: OmittedSubjects). It reports a mention, not a legal effect. Cited provisions already show their own status.
    static List<object> ManualRemoved(AppServices s, ManualUnit u) => ManualRemoved(u, (t, c) => s.Search.OmittedIn(t, c))
        .Select(m => (object)new { subject = $"“{m.Subject}”", text = m.Text }).ToList();

    /// The mentions shown on a Manual page: not the page's own provision, whose status heads the page. Act section 25 and
    /// Rule 25 are different provisions.
    public static List<OmittedMention> ManualRemoved(ManualUnit u, Func<string, bool, IEnumerable<OmittedMention>> omittedIn) =>
        omittedIn(u.Kind == ManualUnit.Provision ? u.Notes : u.Heading + " " + u.Text, false).Where(m => u.Kind != ManualUnit.Provision || u.Id != (m.Provision.Rule ? "r." : "s.") + m.Provision.Number).ToList();

    /// For a question that sets the Manual against the Act or Rules: which governs, where each can be read, and the date each
    /// carries. The two texts are not compared here, and no Manual wording is returned. Null for any other question.
    public static object? ManualCompare(SearchService search, Func<string, Mimamsa.Core.Generation.DocumentRecord?> visible, ManualReader? manual, string question)
    {
        if (!CurrentLaw.ComparesManual(question)) return null;
        var p = search.NamedByHeading(question);
        var d = p is null ? null : visible(p.DocId);
        var key = p is null ? null : (p.DocId == "act-army-1950" ? "s." : "r.") + p.Number;
        var mu = key is null ? null : manual?.Find(key);
        return new
        {
            note = "The Act and Rules govern. " + ManualNotice,
            not_compared = "The two texts have not been compared here: read both.",
            rule = d is null ? null : new { label = (key![0] == 's' ? "Army Act 1950, section " : "Army Rules 1954, rule ") + p!.Number, link = $"/d/{Uri.EscapeDataString(p.DocId)}?p={p.StartPage}",
                date = (d.IssueDate is { } i ? $"Issue date recorded: {i}. " : "Issue date not recorded. ") + "How far this copy includes later amendments is not established." },
            manual = mu is null ? null : new { label = "Manual of Military Law, " + (key![0] == 's' ? "section " : "rule ") + p!.Number, link = "/manual?u=" + Uri.EscapeDataString(mu.Id),
                date = "Edition not established. " + ManualEdition(mu) },
            manual_missing = key is not null && mu is null ? (manual is null ? "The Manual reader is not available here." : "The Manual held here has no page on this provision.") : null,
        };
    }

    /// The period the text reflects, from the latest instruments its notes cite (Fable e593c995: counts over the held text).
    static string ManualEdition(ManualUnit u) => u.Kind == ManualUnit.Provision
        ? "Notes as at the 1990s, judged from the latest instruments they cite. Later amendments and judgments are not covered."
        : "This commentary is older than the notes on the Act and Rules, and treats some provisions since omitted as current.";

    [System.Text.RegularExpressions.GeneratedRegex(@"\b(?:Regs?\.?|Regulations?)\s+(?:for\s+the\s+)?Army\b|\bArmy\s+Reg", System.Text.RegularExpressions.RegexOptions.IgnoreCase)]
    private static partial System.Text.RegularExpressions.Regex ArmyRegulations();

    /// The cited paragraphs, each with a link where a held volume prints its text. Empty when no volume is held.
    static List<object> RegulationsLinks(AppServices s, List<string> cited)
    {
        var held = (ProvisionsOf(s)?.Units ?? []).Where(x => x.Kind == Mimamsa.Core.Search.ServiceRegulations.Kind && x.DocTitle.Contains("for the Army", StringComparison.OrdinalIgnoreCase)
            && s.VisibleDocument(x.DocId) is not null).GroupBy(x => x.Number, StringComparer.OrdinalIgnoreCase).ToDictionary(x => x.Key, x => x.First(), StringComparer.OrdinalIgnoreCase);
        return held.Count == 0 ? [] : cited.SelectMany(Mimamsa.Core.Search.ServiceRegulations.NumbersIn).Distinct().Select(n => held.GetValueOrDefault(n) is { } u
            ? new { number = n, heading = (string?)u.Heading, view = ProvisionViewOn ? $"/provision/{Uri.EscapeDataString(u.DocId)}/{Uri.EscapeDataString(u.Number)}" : $"/d/{Uri.EscapeDataString(u.DocId)}?p={u.StartPage}" }
            : (object)new { number = n, heading = (string?)null, view = (string?)null }).ToList();
    }

    /// Only a status that warns: "in force" is not repeated from the Manual's records as if it were verified.
    static string? ManualStatus(ManualUnit u, HeldStatus omitted) => u.Kind == ManualUnit.Provision && omitted.Contains(u.Id) ? "omitted" : u.StatuteStatus is "omitted" or "repealed" or "amended" ? u.StatuteStatus : u.Kind == ManualUnit.Provision && omitted.Amended.Contains(u.Id) ? "amended" : null;

    static object ManualProvision(AppServices s, ManualReader reader, string key, HeldStatus omitted)
    {
        var rule = key.StartsWith("r.", StringComparison.Ordinal);
        var docId = rule ? "rules-army-rules-1954" : "act-army-1950"; var number = key[2..];
        var pix = ProvisionsOf(s);
        var held = s.VisibleDocument(docId) is null ? null : pix?.Units.FirstOrDefault(x => x.DocId == docId && x.Number.Equals(number, StringComparison.OrdinalIgnoreCase));
        var page = reader.Find(key);
        return new
        {
            key, label = (rule ? "Army Rules 1954, rule " : "Army Act 1950, section ") + number, heading = held?.Heading ?? page?.Heading,
            status = held?.Omitted == true ? "omitted" : page is null ? null : ManualStatus(page, omitted),
            manual = page?.Id, view = held is null || !ProvisionViewOn ? null : $"/provision/{Uri.EscapeDataString(docId)}/{Uri.EscapeDataString(held.Number)}", link = held is null ? null : $"/d/{Uri.EscapeDataString(docId)}?p={held.StartPage}",
        };
    }
}
