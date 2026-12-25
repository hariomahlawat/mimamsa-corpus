// Statutory relationships for display (C14 F03): instrument catalogue, candidate correspondence edges and
// evidence-linked notices on commencement, repeal, savings and transitional text. Every notice quotes the held,
// verified text it was read from (document, page, quote). Nothing here is a legal determination: commencement dates,
// whether a provision applies to a case, and the effect of savings clauses are NOT decided. Correspondence between
// provisions comes from a secondary comparison table and never means the provisions are interchangeable.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;

namespace Mimamsa.Core.Statutes;

public sealed record RelationEvidence(string DocId, int Page, string Quote)
{
    /// The evidence with its words only where the source copy may be quoted; otherwise the document and page alone.
    public RelationEvidence Shown(DocumentRecord? source) => MayQuote(source) ? this : this with { Quote = "" };
    /// The evidence as it may be shown at this moment: with its words only when they still stand on the page of `source`, withheld wording
    /// masked. Null `source`: the page may not be shown now, so the document and page alone.
    public RelationEvidence Now(DocumentRecord? source)
    {
        static string Plain(string t) => new(t.Where(char.IsLetterOrDigit).ToArray());
        return Quote.Length > 0 && MayQuote(source) && source!.PageQuotable(Page) && source.Pages.TryGetValue(Page, out var p) && Plain(p.Text).Contains(Plain(Quote), StringComparison.Ordinal)
            ? this with { Quote = source.QuoteText(Page, Quote) } : this with { Quote = "" };
    }
    public static bool MayQuote(DocumentRecord? source) => source is { QuotingPermitted: true, AccessMarking: null };
}

/// kind: commencement_delegated | commencement_notification | commencement_secondary_source | commencement_notification_not_held | repeal | savings_transitional | repealed_by
public sealed record StatuteNotice(string Kind, string Title, string Text, RelationEvidence? Evidence, string Basis)
{
    /// Documents the notice's own words name (an exception about another code), and the notice without those words.
    public IReadOnlyList<string> Names { get; init; } = [];
    public string? Without { get; init; }

    /// The notice as one caller may see it: a document the caller may not see is not named in it, and the exception is still said to exist.
    public StatuteNotice For(Func<string, bool>? seen) => seen is null || Without is null || Names.All(seen) ? this
        : this with { Text = Without, Evidence = Evidence is null ? null : Evidence with { Quote = "" } };
}

public sealed record CommanderTask(string Task, string Purpose, IReadOnlyList<CommanderItem> Items);
public sealed record CommanderItem(string Family, string Kind, string Number, string? DocId, string? Heading, int? Page, bool Omitted, bool Found);

public sealed partial class StatuteRelations
{
    public const string Caution = "Correspondence is read from a secondary comparison table held in this library. Corresponding provisions are not " +
        "legally interchangeable: wording, ingredients, punishments and application dates can differ. Which law applies depends on the date of the " +
        "act and on the repeal and savings provisions, and is not determined here.";

    public required IReadOnlyList<Instrument> Instruments { get; init; }
    public required IReadOnlyDictionary<string, string> FamilyOfDoc { get; init; }
    public required IReadOnlyList<CorrespondenceEdge> Edges { get; init; }
    public required IReadOnlyDictionary<string, List<StatuteNotice>> Notices { get; init; }
    public required IReadOnlyList<CommanderTask> CommanderTasks { get; init; }
    public required IReadOnlyDictionary<string, string> TableStatus { get; init; }
    /// Held Acts repealed by the printed words of another held Act (see RepealsIn).
    public IReadOnlyDictionary<string, RelationEvidence> EnactedRepeals { get; init; } = new Dictionary<string, RelationEvidence>();
    /// Family -> the date its held commencement notification appoints, and the section numbers it excepts.
    public IReadOnlyDictionary<string, (DateOnly Date, IReadOnlyList<string> Excepted)> Commencements { get; init; } = new Dictionary<string, (DateOnly, IReadOnlyList<string>)>();

    public Instrument? InstrumentOf(string docId) =>
        FamilyOfDoc.TryGetValue(docId, out var f) ? Instruments.FirstOrDefault(i => i.Key == f) : null;
    public Instrument? Family(string key) => Instruments.FirstOrDefault(i => i.Key == key);

    /// Edges touching a provision of the given family: as the new section (base match) or as one of the old sections.
    public IEnumerable<CorrespondenceEdge> EdgesFor(string family, string baseSection) =>
        Edges.Where(e => (e.NewFamily == family && e.NewBase.Equals(baseSection, StringComparison.OrdinalIgnoreCase))
                      || (e.OldFamily == family && e.OldBases.Contains(baseSection, StringComparer.OrdinalIgnoreCase)));

    [GeneratedRegex(@"^Repeal and savings", RegexOptions.IgnoreCase)] private static partial Regex RepealHeading();
    [GeneratedRegex(@"come\s+into\s+force\s+on\s+such\s+date\d{0,2}\s+as\s+the\s+Central\s+Government\s+may,?\s+by\s+notification[^.]{0,200}\.", RegexOptions.IgnoreCase)] private static partial Regex Delegated();
    [GeneratedRegex(@"[^.\n]{0,160}\b(?:1st|1)\s+July,?\s+2024\b[^.\n]{0,160}", RegexOptions.IgnoreCase)] private static partial Regex July2024();

    [GeneratedRegex(@"(?<no>S\.\s?[OR]\.?\s?(?:O\.?)?\s*\d+\s?\(E\))[^A-Za-z]{0,6}In\s+exercise\s+of\s+the\s+powers\s+conferred\s+by\s+sub-?\s?section\s*\(\d+\)\s+of\s+section\s+1\s+of\s+the\s+[^;]{3,120}?\((?<act>\d+\s+of\s+\d{4})\),\s+the\s+Central\s+Government\s+hereby\s+appoints\s+the\s+(?<d>\d{1,2})(?:st|nd|rd|th)\s+day\s+of\s+(?<m>[A-Z][a-z]+),?\s+(?<y>\d{4})\s+as\s+the\s+date\s+on\s+which\s+the\s+provisions\s+of\s+the\s+said\s+\w+(?<ex>,\s+except\s+.{5,220}?)?,?\s+shall\s+come\s+into\s+force\.", RegexOptions.Singleline)]
    private static partial Regex Appointed();
    [GeneratedRegex(@"New\s+Delhi,\s+the\s+(?<d>\d{1,2})(?:st|nd|rd|th)\s+(?<m>[A-Z][a-z]+),?\s+(?<y>\d{4})")] private static partial Regex Dated();

    /// A Gazette notification's appointment of the day a whole Act comes into force, read from its text; null when it is not one.
    public static (string Act, string Number, string Date, string? Dated, string? Except, string Quote)? Appointment(string text)
    {
        if (Appointed().Match(text) is not { Success: true } m) return null;
        var on = Dated().Matches(text[..m.Index]).LastOrDefault();
        return (Squash(m.Groups["act"].Value), Squash(m.Groups["no"].Value), $"{m.Groups["d"].Value} {m.Groups["m"].Value} {m.Groups["y"].Value}",
            on is null ? null : $"{on.Groups["d"].Value} {on.Groups["m"].Value} {on.Groups["y"].Value}",
            m.Groups["ex"].Success ? Squash(m.Groups["ex"].Value.TrimStart(',', ' ')) : null, Squash(m.Value));
    }

    [GeneratedRegex(@"\bsection\s+(?<n>\d{1,3}[A-Z]?)(?<sub>\(\d+\))?(?<other>\s+of\s+the\s+(?!said\b))?")] private static partial Regex SectionNo();
    /// Sections a notification excepts. A section of another Act ("entry relating to section 106(2) of the Bharatiya Nyaya
    /// Sanhita") is given with its sub-section, "106(2)": only a passage citing it that way is meant, not this Act's own section.
    public static IReadOnlyList<string> ExceptedSections(string? except) =>
        except is null ? [] : SectionNo().Matches(except).Select(m => m.Groups["other"].Success ? m.Groups["n"].Value + m.Groups["sub"].Value : m.Groups["n"].Value).Distinct().ToList();

    static readonly Dictionary<string, string> OldNames = new()
    {
        ["no:45 of 1860"] = "Indian Penal Code", ["no:2 of 1974"] = "Code of Criminal Procedure", ["no:1 of 1872"] = "Indian Evidence Act",
    };

    static string Squash(string s) => Regex.Replace(s, @"\s+", " ").Trim();

    /// Text of a section from its heading to the next section heading (same page and the following page), at most max chars.
    static (int page, string text)? SectionText(DocumentRecord d, TocEntry e, int max = 2400)
    {
        if (!d.Pages.TryGetValue(e.Page, out var pg)) return null;
        var rx = new Regex(@"(?m)^[ \t]*" + Regex.Escape(e.Number) + @"\.[ \t]+");
        var m = rx.Match(pg.Text);
        var start = m.Success ? m.Index : 0;
        var text = pg.Text[start..] + (d.Pages.TryGetValue(e.Page + 1, out var nx) ? "\n" + nx.Text : "");
        var next = Regex.Match(text[Math.Min(text.Length, 8)..], @"(?m)^[ \t]*\d{1,3}[A-Z]{0,2}\.[ \t]+[A-Z\[]");
        if (next.Success) text = text[..(next.Index + 8)];
        return (e.Page, text.Length > max ? text[..max] : text);
    }

    /// pairsOf: only for tests; otherwise the record of the held tables.
    public static StatuteRelations Build(GenerationStore g, Func<CorrespondenceTable, DocumentRecord, IReadOnlyList<CorrespondenceEdge>?>? pairsOf = null)
    {
        var statutes = g.Documents.Values.Where(d => d.IsStatute).ToList();
        var instruments = InstrumentCatalog.Build(statutes, g.Documents);
        var familyOfDoc = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var d in statutes) familyOfDoc[d.DocId] = InstrumentCatalog.FamilyKey(d, g.Documents);
        DocumentRecord? Primary(string fam) => instruments.FirstOrDefault(i => i.Key == fam) is { } i && g.Documents.TryGetValue(i.PrimaryDocId, out var d) ? d : null;

        var edges = new List<CorrespondenceEdge>();
        var tableStatus = new Dictionary<string, string>();
        var notices = new Dictionary<string, List<StatuteNotice>>();
        void Add(string fam, StatuteNotice n) => (notices.TryGetValue(fam, out var l) ? l : notices[fam] = new()).Add(n);

        var appointed = g.Documents.Values.Where(d => d.DocType == "notification" && d.OriginalVerified && d.PageCount <= 12).OrderBy(d => d.DocId, StringComparer.Ordinal)
            .SelectMany(d => d.Pages.Values.OrderBy(p => p.Page).Select(p => (d.DocId, p.Page, A: Appointment(p.Text)))).Where(x => x.A is not null).ToList();

        var commencements = new Dictionary<string, (DateOnly, IReadOnlyList<string>)>(StringComparer.Ordinal);
        foreach (var x in appointed)
            if (DateOnly.TryParseExact(x.A!.Value.Date, "d MMMM yyyy", System.Globalization.CultureInfo.InvariantCulture, System.Globalization.DateTimeStyles.None, out var on))
                commencements.TryAdd("no:" + x.A.Value.Act, (on, ExceptedSections(x.A.Value.Except)));

        foreach (var t in Correspondence.KnownTables)
        {
            if (!g.Documents.TryGetValue(t.DocId, out var td) || !td.OriginalVerified || td.DerivativeId is null) { tableStatus[t.DocId] = "not held"; continue; }
            var es = (pairsOf ?? Correspondence.FromDocument)(t, td);      // null: another copy of the table; the notices below do not depend on it
            edges.AddRange(es ?? []);
            tableStatus[t.DocId] = es is null ? "held copy differs from the one read" : $"{es.Count} candidate rows read";

            var newDoc = Primary(t.NewFamily);
            if (newDoc is null) continue;
            var toc = Toc.Build(newDoc);
            // commencement: delegated by the enacting text
            foreach (var pg in newDoc.Pages.Values.OrderBy(p => p.Page))
                if (Delegated().Match(pg.Text) is { Success: true } dm)
                {
                    Add(t.NewFamily, new StatuteNotice("commencement_delegated", "Commencement (enacting text)",
                        $"The held text of the {t.NewName} leaves the date of commencement to a Central Government notification.",
                        new RelationEvidence(newDoc.DocId, pg.Page, Squash(dm.Value)), "Quoted from the held text of the Act."));
                    break;
                }
            if (appointed.FirstOrDefault(x => "no:" + x.A!.Value.Act == t.NewFamily) is { A: { } ap } held)
            {
                var head = $"Notification {ap.Number}{(ap.Dated is null ? "" : $" dated {ap.Dated}")} appoints {ap.Date} as the date the {t.NewName} comes into force";
                Add(t.NewFamily, new StatuteNotice("commencement_notification", "Commencement notification", $"{head}{(ap.Except is null ? "" : $", {ap.Except}")}.",
                    new RelationEvidence(held.DocId, held.Page, ap.Quote), "Number and dates read from the text of the held notification; they are not yet in its record.")
                    { Names = NamedIn(ap.Except, statutes), Without = ap.Except is null ? null : head + ", with an exception that cannot be shown here." });
            }
            else Add(t.NewFamily, new StatuteNotice("commencement_notification_not_held", "Commencement notification",
                "No commencement notification for this code is identified in this library. The date is therefore not established from primary text here.",
                null, "No held document is linked as the commencement notification."));
            // a secondary source stating the date (the comparison table itself)
            foreach (var pg in td.Pages.Values.OrderBy(p => p.Page))
                if (July2024().Match(pg.Text) is { Success: true } jm)
                {
                    Add(t.NewFamily, new StatuteNotice("commencement_secondary_source", "Commencement date stated in a secondary source",
                        "A secondary comparison table held in this library mentions 1 July 2024. A secondary source does not establish commencement.",
                        new RelationEvidence(td.DocId, pg.Page, Squash(jm.Value)), "Quoted from the comparison table (secondary source)."));
                    break;
                }
            // repeal and savings in the new code
            var rs = toc.FirstOrDefault(e => RepealHeading().IsMatch(e.Heading));
            if (rs is not null && SectionText(newDoc, rs) is { } st)
            {
                var text = st.text;
                int two = Regex.Match(text, @"\(2\)").Index;
                var repealPart = Squash(two > 0 ? text[..two] : text);
                var savingsPart = two > 0 ? Squash(text[two..]) : null;
                Add(t.NewFamily, new StatuteNotice("repeal", $"Repeal: section {rs.Number} of the {t.NewName}",
                    "Repealing text as printed in the held copy.", new RelationEvidence(newDoc.DocId, st.page, Trunc(repealPart, 600)), "Quoted from the held text."));
                if (savingsPart is not null)
                    Add(t.NewFamily, new StatuteNotice("savings_transitional", $"Savings and transitional text: section {rs.Number}(2) onwards",
                        "Savings for things done and proceedings pending under the repealed law, as printed. Their effect on a particular matter is not determined here.",
                        new RelationEvidence(newDoc.DocId, st.page, Trunc(savingsPart, 900)), "Quoted from the held text."));
                // the old code: repealed by
                if (OldNames.TryGetValue(t.OldFamily, out var oldName))
                {
                    var sentence = Regex.Match(repealPart, @"[^.;]*" + Regex.Escape(oldName) + @"[^.;]*[.;]?", RegexOptions.IgnoreCase);
                    Add(t.OldFamily, new StatuteNotice("repealed_by", $"Repealed by section {rs.Number} of the {t.NewName}",
                        $"The held text of the {t.NewName} repeals this code. Savings and transitional text in the same section can keep it relevant to matters arising before commencement.",
                        new RelationEvidence(newDoc.DocId, st.page, Trunc(sentence.Success ? Squash(sentence.Value) : repealPart, 400)), "Quoted from the held text of the new code."));
                    if (savingsPart is not null)
                        Add(t.OldFamily, new StatuteNotice("savings_transitional", $"Savings and transitional text: section {rs.Number}(2) of the {t.NewName}",
                            "Savings for things done and proceedings pending under this code, as printed in the new code. Their effect on a particular matter is not determined here.",
                            new RelationEvidence(newDoc.DocId, st.page, Trunc(savingsPart, 900)), "Quoted from the held text of the new code."));
                }
            }
        }

        return new StatuteRelations
        {
            Instruments = instruments, FamilyOfDoc = familyOfDoc, Edges = edges, Notices = notices, Commencements = commencements, TableStatus = tableStatus, EnactedRepeals = RepealsIn(statutes),
            CommanderTasks = BuildTasks(instruments, g),
        };
    }

    /// Ids of the documents whose printed title or Act number a text gives.
    public static List<string> NamedIn(string? text, IEnumerable<DocumentRecord> docs)
    {
        static string N(string? s) => " " + Regex.Replace(Regex.Replace((s ?? "").ToLowerInvariant(), "[^a-z0-9]+", " ").Trim(), "^the ", "") + " ";
        var said = N(text);
        return docs.Where(d => N(d.Title) is { Length: > 14 } t && said.Contains(t) || Regex.IsMatch(d.Number ?? "", @"^\s*\d+\s+of\s+\d{4}\s*$") && said.Contains(N(d.Number)))
                   .Select(d => d.DocId).ToList();
    }

    /// Held Acts that another held Act repeals by its printed title ("The X Act, 2021 is hereby repealed"), each with that
    /// Act and the printed words. Only an exact title of a later Act counts; whether the repeal is in force is not decided here.
    public static Dictionary<string, RelationEvidence> RepealsIn(IEnumerable<DocumentRecord> acts)
    {
        var all = acts.Where(d => d.DocType == "act" && Legal.LegalIdentifierResolver.PrimaryRank(d) == 0).OrderBy(d => d.DocId, StringComparer.Ordinal).ToList();
        static string N(string? s) => Regex.Replace(Regex.Replace((s ?? "").ToLowerInvariant(), "[^a-z0-9]+", " ").Trim(), "^the ", "");
        static int YearOf(string? t) => Regex.Match(t ?? "", @"\b(1[89]\d\d|20\d\d)\b\D*$") is { Success: true } m ? int.Parse(m.Groups[1].Value) : 0;
        var byTitle = all.Where(d => YearOf(d.Title) > 0).ToLookup(d => N(d.Title));
        var found = new Dictionary<string, RelationEvidence>(StringComparer.Ordinal);
        foreach (var by in all)
            foreach (var pg in by.Pages.Values.OrderBy(p => p.Page))
                foreach (Match m in HerebyRepealed().Matches(pg.Text))
                    foreach (var old in byTitle[N(m.Groups["t"].Value)])
                        if (old.DocId != by.DocId && YearOf(by.Title) >= YearOf(old.Title)) found.TryAdd(old.DocId, new RelationEvidence(by.DocId, pg.Page, Squash(m.Value)));
        return found;
    }
    [GeneratedRegex(@"\bThe\s+(?<t>[A-Z][^.;:—]{3,160}?,\s*\d{4})\s*(?:\([^)]{1,30}\))?\s*,?\s+is\s+hereby\s+repealed\b")] private static partial Regex HerebyRepealed();

    static string Trunc(string s, int n) => s.Length > n ? s[..n] + "…" : s;

    // Commander workspace (early): task headings are navigation aids chosen for unit commanders; each item is resolved
    // against the held instrument's table of contents and shows the heading AS PRINTED. Unresolved items say so.
    static readonly (string task, string purpose, (string family, string kind, string number)[] items)[] Tasks =
    {
        ("Investigating an offence and hearing the charge", "Hearing of the charge and recording evidence before any decision.",
            new[] { ("doc:rules-army-rules-1954", "Rule", "22"), ("doc:rules-army-rules-1954", "Rule", "23"), ("doc:rules-army-rules-1954", "Rule", "24") }),
        ("Absence and desertion", "Offence provisions and the procedure when a person absents himself.",
            new[] { ("no:46 of 1950", "Section", "38"), ("no:46 of 1950", "Section", "39"), ("no:46 of 1950", "Section", "106") }),
        ("Arrest and custody", "Custody of persons subject to the Act and the commanding officer's duties.",
            new[] { ("no:46 of 1950", "Section", "101"), ("no:46 of 1950", "Section", "102"), ("no:46 of 1950", "Section", "103") }),
        ("Summary punishment by a commanding officer", "Punishments a commanding officer may award and their limits.",
            new[] { ("no:46 of 1950", "Section", "80"), ("no:46 of 1950", "Section", "81"), ("no:46 of 1950", "Section", "83") }),
        ("Summary court-martial", "Constitution and powers of a summary court-martial.",
            new[] { ("no:46 of 1950", "Section", "116"), ("no:46 of 1950", "Section", "120") }),
        ("Safeguards", "Protections for the person concerned: courts of inquiry affecting character, and offences under civil law.",
            new[] { ("doc:rules-army-rules-1954", "Rule", "180"), ("no:46 of 1950", "Section", "69"), ("no:46 of 1950", "Section", "70") }),
    };

    static List<CommanderTask> BuildTasks(List<Instrument> instruments, GenerationStore g)
    {
        var tocs = new Dictionary<string, (string doc, List<TocEntry> toc)?>();
        (string doc, List<TocEntry> toc)? TocOf(string fam)
        {
            if (tocs.TryGetValue(fam, out var c)) return c;
            // "doc:<id>" names a document directly; "no:<n>" an Act family, resolved to its primary edition
            var id = fam.StartsWith("doc:", StringComparison.Ordinal) ? fam[4..] : instruments.FirstOrDefault(x => x.Key == fam)?.PrimaryDocId;
            c = id is not null && g.Documents.TryGetValue(id, out var d) ? (d.DocId, Toc.Build(d)) : null;
            tocs[fam] = c; return c;
        }
        return Tasks.Select(t => new CommanderTask(t.task, t.purpose, t.items.Select(it =>
        {
            var toc = TocOf(it.family);
            var e = toc?.toc.FirstOrDefault(x => x.Number == it.number);
            return new CommanderItem(it.family, it.kind, it.number, toc?.doc, e?.Heading, e?.Page, e?.Omitted ?? false, e is not null);
        }).ToList())).ToList();
    }
}
