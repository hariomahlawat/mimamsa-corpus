// C15 WP5: Commander workspace. Task-oriented research pages built ONLY from provisions held in this library, with
// headings and excerpts AS PRINTED in the held copy. There is no separate reasoning system: a domain is a fixed set of
// navigation groupings (chosen for unit commanders) whose items are resolved against the held text through
// ICommanderSource. Nothing here decides what applies to a case; every page is a candidate research aid.
//
// Integration seam: ICommanderSource is the only way this module reads the corpus. The default TocCommanderSource uses
// the held tables of contents (the same data as the C14 Commander home). When the C15 graph/reasoning API
// (docs/architecture/b1/C15_GRAPH_API.md, stream S3) is integrated, a graph-backed source replaces it without changing
// the API or the UI. Eligibility (withdrawal, restriction) is applied by the caller on every response.
using System.Text.RegularExpressions;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Statutes;

namespace Mimamsa.Core.Commander;

/// One provision reference: instrument family ("doc:<id>" or "no:<act number>"), kind (Section/Rule) and number. Expect: a word
/// the held heading must carry, where a copy also numbers other lines (a covering letter's addressees): otherwise not found.
public sealed record ProvisionRef(string Family, string Kind, string Number, string? Expect = null, string? Role = null)
{
    /// What the item is for in its step: authority, procedure, safeguard, limit, exception or remedy. Navigation wording only.
    public ProvisionRef As(string role) => this with { Role = role };
    public bool Fits(string? heading) => Expect is null || heading?.Contains(Expect, StringComparison.OrdinalIgnoreCase) == true;
}

/// A provision resolved against a held copy. Heading and excerpt are verbatim from the held text, never paraphrased.
public sealed record ResolvedProvision(string DocId, string Instrument, string Kind, string Number, string? Heading, int? Page,
                                       string? PassageId, bool Omitted, string? Excerpt, bool Found);

public interface ICommanderSource
{
    string Description { get; }
    /// Null when the instrument itself is not held; Found=false when it is held but the provision was not located.
    ResolvedProvision? Resolve(ProvisionRef r);
}

public sealed record CommanderGroup(string Label, string Note, IReadOnlyList<ProvisionRef> Items);

public sealed record CommanderDomain(string Id, string Title, string Purpose, IReadOnlyList<CommanderGroup> Groups,
                                     IReadOnlyList<ProvisionRef> Safeguards, IReadOnlyList<string> FormQueries, IReadOnlyList<string> ReviewQuestions)
{
    /// The groups are the usual steps of the matter, in order, not a list by instrument.
    public bool Steps { get; init; }
    /// Facts to establish first; most of these provisions turn on them.
    public IReadOnlyList<string> Facts { get; init; } = Array.Empty<string>();
}

public static class CommanderDomains
{
    public const string Label = "Candidate / research aid — not legal advice";
    public const string Disclaimer = "This page groups provisions held in this library under a commander's task heading. Headings and excerpts are " +
        "printed text from the held copy. The grouping is a navigation aid chosen for this workspace: it is not a prescribed sequence, does not " +
        "decide which provision applies to a case, and is not legal advice. Applicability, dates, amendments and savings need legal review.";

    const string AA = "no:46 of 1950", AR = "doc:rules-army-rules-1954", AFT = "no:55 of 2007";
    const string ER08 = "doc:rules-entitlement-casualty-pensionary-awards-2008", ER23 = "doc:rules-entitlement-casualty-pension-disability-2023";
    static ProvisionRef S(string n) => new(AA, "Section", n);
    static ProvisionRef R(string n) => new(AR, "Rule", n);
    static ProvisionRef T(string n) => new(AFT, "Section", n);
    static ProvisionRef G1(string n, string heading) => new("doc:regulations-army-1987-vol-1", "Paragraph", n, heading);
    static ProvisionRef E8(string n, string heading) => new(ER08, "Rule", n, heading);
    static ProvisionRef E23(string n, string heading) => new(ER23, "Rule", n, heading);

    /// "investigation", "disciplinary" and "administrative-action" carry the steps, roles and facts of the three subject
    /// frameworks (docs/architecture/ISSUE_FRAMEWORKS.md): an AI-prepared navigation aid, not legally reviewed.
    /// The six initial domains (owner directive, Cycle 15 WP5). Provision numbers were checked against the headings printed
    /// in the held copies (see WORKSPACE_STUDIO_REPORT.md §2); an item whose heading does not fit is removed, not relabelled.
    public static readonly IReadOnlyList<CommanderDomain> All = new List<CommanderDomain>
    {
        new("investigation", "Arrest, hearing and inquiry",
            "Custody and report of an offence, the hearing of the charge, and the choice of a court of inquiry or a summary of evidence.",
            new[]
            {
                new CommanderGroup("Taking a person into custody", "Provisions on who may order custody and on help from civil authorities.", new[] { S("101").As("authority"), S("104").As("procedure"), S("105").As("procedure") }),
                new CommanderGroup("Time in custody and reports", "Provisions on periods of custody, reports on delay, sanction levels and complaints.", new[] { S("102").As("limit"), S("103").As("procedure"), R("27").As("limit"), S("26").As("remedy") }),
                new CommanderGroup("Hearing of the charge", "Provisions on the hearing itself, summoning of witnesses and the time bar.", new[] { R("22").As("procedure"), S("135").As("authority"), S("122").As("limit") }),
                new CommanderGroup("Courses open after the hearing", "Provisions on summary disposal, reference upward and summary court-martial, by class of person.", new[] { S("80").As("authority"), S("120").As("limit"), S("84").As("safeguard"), R("26").As("safeguard") }),
                new CommanderGroup("Recording the summary of evidence", "Provisions on taking evidence in writing, what follows it, and suspension of these rules.", new[] { R("23").As("procedure"), R("24").As("authority"), R("36").As("exception") }),
                new CommanderGroup("Court of inquiry: assembly and conduct", "Provisions on composition, assembling officer, instructions, oath and the affected person's participation.", new[] { R("177").As("authority"), R("179").As("procedure"), R("181").As("procedure"), R("180").As("safeguard") }),
                new CommanderGroup("Court of inquiry: absence, later use, copies", "Provisions on the absence inquiry, later use of proceedings and supply of copies.", new[] { S("106").As("procedure"), R("183").As("procedure"), R("182").As("limit"), R("184").As("safeguard") }),
            },
            new[] { R("22"), R("23"), R("180"), R("184"), R("26") },
            new[] { "\"summary of evidence\" act:\"Army Rules\"" },
            new[]
            {
                "Which procedural stage has been reached, and which version of each provision applied on the date of each step?",
                "Is the officer acting competent for this step and this person's rank and service status?",
                "Which use may be made of the inquiry's record in later proceedings?",
                "Is there any defect in the procedure so far that a court has treated as material?",
            })
        { Steps = true, Facts = new[]
            {
                "What is the rank or class of the person: officer, junior commissioned officer, warrant officer or other?",
                "Is the person on active service at the relevant time?",
                "When was committal into custody reported to the commanding officer, and how long has custody lasted?",
                "Did the charge arise from a court of inquiry, and what part did the person take in it?",
                "On what dates did the alleged offence occur and become known, and to whom?",
                "Who is the acting authority: the commanding officer, another officer, or the officer who assembled the court?",
            } },
        new("disciplinary", "Disciplinary matters",
            "From the hearing of a charge to summary disposal or trial by court-martial, including the summary court-martial.",
            new[]
            {
                new CommanderGroup("Hearing the charge and first decision", "Groups the rule on hearing a charge with the provisions on bars, time limits and custody reporting that bear on that stage.", new[] { R("22").As("procedure"), R("23").As("procedure"), R("24").As("authority"), R("180").As("exception"), S("121").As("limit"), S("122").As("limit"), R("27").As("limit") }),
                new CommanderGroup("Summary disposal: persons below warrant officer", "Groups the power to award summary punishments to this class and the provisions fixing its extent.", new[] { S("80").As("authority"), S("81").As("limit"), R("192").As("limit") }),
                new CommanderGroup("Summary disposal: officers, JCOs and warrant officers", "Groups the powers of higher authorities over these ranks, the rule on how such disposal is conducted, and review of the award.", new[] { S("83").As("authority"), S("84").As("authority"), S("85").As("authority"), R("26").As("procedure"), S("87").As("remedy") }),
                new CommanderGroup("Choosing trial by summary court-martial", "Groups the provisions on who holds this court, what and whom it may try, and notice to the accused before trial.", new[] { S("108").As("authority"), S("116").As("authority"), S("120").As("limit"), R("34").As("safeguard") }),
                new CommanderGroup("Conduct of the summary court-martial", "Groups the trial rules on plea, the courses after each plea, and assistance to the accused.", new[] { R("115").As("safeguard"), R("116").As("procedure"), R("118").As("procedure"), R("129").As("safeguard") }),
                new CommanderGroup("Sentence, effect and transmission of proceedings", "Groups the scale of punishments with the provisions on when a summary court-martial result takes effect and where its record goes.", new[] { S("71").As("authority"), S("161").As("exception"), S("162").As("procedure") }),
                new CommanderGroup("Correction and petition after the result", "Groups the provisions on later alteration of a finding or sentence and on petitions by the person affected.", new[] { S("163").As("authority"), S("164").As("remedy"), T("15").As("remedy") }),
            },
            new[] { R("34"), R("115"), R("129"), R("26"), R("182") },
            new[] { "charge-sheet" },
            new[]
            {
                "Which procedural stage has been reached, and is the charge framed for that stage?",
                "Which version of each provision applies on the date of the alleged act and on the date of each procedural step?",
                "Is the officer acting competent for this step and this person's rank and service status?",
                "Do the time limits for trial apply, and have they been checked against the held text?",
                "Are there adverse or contrary judgments on this procedure?",
            })
        { Steps = true, Facts = new[]
            {
                "What is the rank or class of the person charged (officer, JCO, warrant officer, NCO including acting rank, or other), now and at the date of the alleged offence?",
                "Who is the authority proposing to act, what is that officer's rank and command, and is the person under that command?",
                "What stage has been reached: has the charge been heard, was a court of inquiry held with the person present, and has the evidence been reduced to writing?",
                "What are the dates of the alleged offence, of first knowledge of it and of the offender, and has the person been dealt with or tried before for it?",
                "Is the person in military custody, since what date, and is the person on active service?",
                "Which offence do the allegations amount to, and has any reference to a superior authority been made or recorded as not practicable?",
            } },
        new("court-of-inquiry", "Court of Inquiry",
            "Assembly and procedure of courts of inquiry, and protections where a person's character or military reputation is involved.",
            new[]
            {
                new CommanderGroup("Assembly and procedure", "Rules on courts of inquiry.", new[] { R("177"), R("179"), R("181"), R("182") }),
                new CommanderGroup("Character or reputation involved", "The rule on full opportunity to the person concerned.", new[] { R("180") }),
                new CommanderGroup("Inquiry into absence", "Statutory inquiry after absence without leave.", new[] { S("106") }),
            },
            new[] { R("180"), R("184") },
            new[] { "\"court of inquiry\" act:\"Army Rules\"" },
            new[]
            {
                "Who is the convening authority, and is the purpose of the inquiry recorded?",
                "Is the character or military reputation of any person likely to be affected, so that the protection rule applies?",
                "Has every affected person been given the opportunity the held rule describes, and is that recorded?",
                "Which use may be made of the inquiry's record in later proceedings?",
            }),
        new("summary-of-evidence", "Summary of Evidence",
            "Recording of the summary of evidence and the abstract of evidence before a court-martial.",
            new[]
            {
                new CommanderGroup("Hearing the charge", "The rule the summary follows from.", new[] { R("22") }),
                new CommanderGroup("Recording the summary", "The rule on taking down the summary of evidence.", new[] { R("23") }),
                new CommanderGroup("Remand after the summary", "The rule on remand of the accused.", new[] { R("24") }),
            },
            new[] { R("23") },
            new[] { "\"summary of evidence\" act:\"Army Rules\"" },
            new[]
            {
                "Has the accused had the opportunity the held rule gives to cross-examine and to make a statement?",
                "Is every witness statement recorded as the held rule requires, including any caution?",
                "Which disposal does the held remand rule allow after the summary, and who decides it?",
                "Is there any defect in the summary that a court has treated as material?",
            }),
        new("administrative-action", "Administrative action",
            "Ending of service otherwise than by sentence of a court-martial, and the remedies of aggrieved persons.",
            new[]
            {
                new CommanderGroup("Tenure and source of the power", "Sections of the Act that found the tenure and the administrative powers to end service.", new[] { S("18").As("limit"), S("19").As("authority"), S("20").As("authority"), S("22").As("authority") }),
                new CommanderGroup("Route and class of person", "Provisions that sort cases by class of person and by the available route, including the court-martial alternative.", new[] { G1("103", "Undesirable").As("authority"), G1("104", "Retirement").As("limit"), R("16").As("authority") }),
                new CommanderGroup("Officers: notice and reference upward", "Rules and a paragraph on the steps for officers by ground: misconduct, other grounds, examination failure, medical unfitness.", new[] { R("14").As("procedure"), R("15").As("procedure"), R("13A").As("procedure"), R("15A").As("procedure"), G1("111", "Unfit").As("procedure") }),
                new CommanderGroup("Other ranks: competent authority and notice", "The rule and table naming who may act for each class, the notice rule, and paragraphs on how recommendations are submitted.", new[] { R("13").As("authority"), R("17").As("safeguard"), G1("166", "Dismissal").As("procedure") }),
                new CommanderGroup("Effective date, certificate and carrying out", "Provisions on when the order takes effect, how it is carried out, and the document handed over.", new[] { R("18").As("limit"), S("23").As("procedure"), R("12").As("procedure"), S("24").As("procedure") }),
                new CommanderGroup("Remedies of the person affected", "Complaint provisions of the Act, the complaints paragraph, and the rule on cancelling a discharge.", new[] { S("26").As("remedy"), S("27").As("remedy"), G1("364", "Complaints").As("remedy"), R("11").As("authority"), T("14").As("remedy"), T("21").As("limit"), T("22").As("limit") }),
            },
            new[] { R("17"), R("14"), R("15"), R("13"), R("15A") },
            Array.Empty<string>(),
            new[]
            {
                "Is the proposed action administrative or disciplinary, and does the choice of route raise any issue?",
                "Which authority is competent for this action, rank and service status?",
                "Has the show-cause or opportunity requirement of the held rule been met and recorded?",
                "Are there judgments on the use of administrative action where a trial was practicable?",
            })
        { Steps = true, Facts = new[]
            {
                "Is the person an officer, a JCO, a warrant officer, an attested enrolled person, or enrolled but not attested?",
                "What is the ground relied on: misconduct, inefficiency, examination failure, medical unfitness, or another ground?",
                "Has there been a conviction by a criminal court or court-martial, and has any court-martial verdict been confirmed?",
                "Which authority proposes to act, and what is that authority's rank and command over the person?",
                "Has a show-cause notice been given and answered, or has dispensing with it been recorded or certified?",
                "What dates apply: date of authorisation, date duty ceased, any future date specified, and any notice period running?",
            } },
        new("service-pension", "Service and pension matters",
            "Entitlement to casualty and disability awards, the Armed Forces Tribunal's jurisdiction over service matters, and the conditions for an application.",
            new[]
            {
                new CommanderGroup("Disability and death: 2008 Entitlement Rules", "Which edition applies turns on the dates of the case.", new[] { E8("4", "Invalidment"), E8("5", "Medical Test"), E8("6", "Causal"), E8("7", "Onus"), E8("9", "Duty"), E8("10", "Attributability"), E8("11", "Aggravation"), E8("12", "Competent"), E8("13", "Death") }),
                new CommanderGroup("Disability and death: 2023 Entitlement Rules", "Which edition applies turns on the dates of the case.", new[] { E23("5", "Invaliding"), E23("7", "Medical Test"), E23("8", "Causal"), E23("10", "Duty"), E23("11", "Attributability"), E23("12", "Aggravation"), E23("13", "Competent"), E23("14", "Death") }),
                new CommanderGroup("Appeals on entitlement", "The rule on appeals in each edition.", new[] { E8("14", "Appeal"), E23("17", "Appeal") }),
                new CommanderGroup("Tribunal jurisdiction", "Jurisdiction of the Armed Forces Tribunal.", new[] { T("14"), T("15") }),
                new CommanderGroup("Applications", "Conditions and limitation for applications.", new[] { T("21"), T("22") }),
                new CommanderGroup("Release and discharge", "Rules on release and discharge.", new[] { R("13") }),
            },
            new[] { T("21") },
            new[] { "\"disability pension\"", "\"invalided\" act:\"Army Rules\"" },
            new[]
            {
                "Which pension or entitlement rules apply on the relevant dates? (The Entitlement Rules have 1982, 2008 and 2023 editions.)",
                "Have the remedies required before an application been exhausted, and is the application within time?",
                "Do recent judgments on attributability or aggravation bear on the facts?",
            }),
        new("forms", "Forms and procedural references",
            "Forms and appendices printed in the held Rules and Acts, found by search. Not a form registry.",
            new[]
            {
                new CommanderGroup("Rules that refer to forms", "Rules on the hearing of a charge and the summary of evidence.", new[] { R("22"), R("23") }),
            },
            Array.Empty<ProvisionRef>(),
            new[] { "\"form\" act:\"Army Rules\"", "appendix act:\"Army Rules\"", "charge-sheet" },
            new[]
            {
                "Is the form found here the current, applicable version for the date and procedure? (No form in this library is verified or approved.)",
                "Is the form prescribed, or a specimen only?",
                "Which entries, signatures or certificates must a competent person complete, and when?",
            }),
    };

    public static CommanderDomain? Get(string id) => All.FirstOrDefault(d => d.Id == id);
}

/// Default source: the held table of contents of each instrument (the same resolution as the C14 Commander home), with
/// an excerpt from the held text of the provision (up to ~420 characters, from its heading).
public sealed partial class TocCommanderSource(GenerationStore g) : ICommanderSource
{
    public string Description => "held tables of contents (C14 statute relations)";
    readonly Dictionary<string, (DocumentRecord doc, List<TocEntry> toc)?> _tocs = new();
    readonly object _lock = new();

    (DocumentRecord doc, List<TocEntry> toc)? TocOf(string family)
    {
        lock (_lock)
        {
            if (_tocs.TryGetValue(family, out var c)) return c;
            var rel = g.Relations;
            var id = family.StartsWith("doc:", StringComparison.Ordinal) ? family[4..] : rel.Instruments.FirstOrDefault(x => x.Key == family)?.PrimaryDocId;
            c = id is not null && g.Documents.TryGetValue(id, out var d) ? (d, Toc.Build(d)) : null;
            _tocs[family] = c;
            return c;
        }
    }

    [GeneratedRegex(@"\s+")] private static partial Regex Ws();

    public ResolvedProvision? Resolve(ProvisionRef r)
    {
        var t = TocOf(r.Family);
        if (t is null) return null;
        var (d, toc) = t.Value;
        var e = toc.FirstOrDefault(x => x.Number.Equals(r.Number, StringComparison.OrdinalIgnoreCase));
        if (e is null || !r.Fits(e.Heading)) return new ResolvedProvision(d.DocId, d.Title ?? d.DocId, r.Kind, r.Number, null, null, null, false, null, false);
        int page = BodyPage(d, e);
        var passage = page == e.Page ? e.PassageId : d.Passages.FirstOrDefault(p => p.Page == page)?.PassageId;
        return new ResolvedProvision(d.DocId, d.Title ?? d.DocId, r.Kind, r.Number, e.Heading, page, passage, e.Omitted, Excerpt(d, e.Number, page), true);
    }

    /// The table of contents can point at the "arrangement of sections" page, where the numbered heading is also printed.
    /// The provision's own text comes after it, so the LAST page on which "<number>. <start of heading>" begins a line is
    /// taken; if the heading is not found elsewhere, the table-of-contents page is kept.
    static int BodyPage(DocumentRecord d, TocEntry e)
    {
        var head = Regex.Replace(e.Heading, @"\s+", " ").Trim();
        var start = head.Length > 18 ? head[..18] : head;
        var words = Regex.Escape(start).Replace(@"\ ", @"\s+");
        var rx = new Regex(@"(?m)^[ \t]*" + Regex.Escape(e.Number) + @"\.\s*\[?" + words, RegexOptions.IgnoreCase);
        var pages = d.Pages.Where(kv => rx.IsMatch(kv.Value.Text)).Select(kv => kv.Key).ToList();
        return pages.Count == 0 ? e.Page : pages.Max();
    }

    public static string? Excerpt(DocumentRecord d, string number, int page)
    {
        if (!d.Pages.TryGetValue(page, out var pg)) return null;
        var m = Regex.Match(pg.Text, @"(?m)^[ \t]*" + Regex.Escape(number) + @"\.\s+");
        var start = m.Success ? m.Index : 0;
        var s = Ws().Replace(pg.Text[start..], " ").Trim();
        return s.Length > 420 ? s[..420] + "…" : s;
    }
}
