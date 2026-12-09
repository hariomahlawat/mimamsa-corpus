// V3 integration item 7: the research knowledge store (C2 evidence states) and the MIML locator layer (C4) as a
// research surface of the web app. OFF by default. Design: docs/architecture/V3_APP_INTEGRATION_RESEARCH_STORE_AND_MIML.md.
//
//   * One master switch, Mimamsa:Research:Surface:Enabled. Only the literal "true" (any case) turns it on. When it is
//     OFF nothing is read, no route is mapped, the session carries no research capability and the UI shows nothing.
//     The component switches (Mimamsa:Research:EvidenceStates:Enabled, Mimamsa:Miml:Locators:Enabled) choose what is
//     loaded and are read only when the master switch is ON.
//   * Fail closed at start-up: any refusal of the pinned evidence-state file, its binding or the locator records stops
//     the service (no partial overlay). Start-up errors carry a code only, never a path or a value.
//   * Research states are research leads (CANDIDATE / INSUFFICIENT_INFORMATION only; AUTH-LEDGER is not read or written).
//     They are shown only for a document the single eligibility decision makes visible, and only when bound to the
//     exact served copy.
//   * The C2 treatment feed is HELD (Codex V3A-04 open): there is no configuration that opens it; the surface reports
//     the held state and no treatment item.
//   * MIML: locators only. The serving process has no text path (MimlTextGate.ServingDecision is always "no"). The
//     private text store's location, if configured, must lie outside the web root, the content root, the site and the
//     app's data folders and outside any Git working tree; it is checked, never opened, never logged and never returned.
using Mimamsa.Core.Research;

namespace Mimamsa.Web;

public sealed class ResearchSurfaceRefused(string code) : Exception("V3 research surface refused to start: " + code)
{
    public string Code { get; } = code;
}

public sealed class ResearchSurface
{
    public const string EnabledKey = "Mimamsa:Research:Surface:Enabled";
    public const string PrivateStoreKey = "Mimamsa:Miml:PrivateStorePath";

    /// C2 treatment export: held from commissioning while Codex finding V3A-04 is open. A code change (with its review)
    /// is the only way to open it; no configuration value does.
    public const string TreatmentFeedState = "HELD";
    public const string TreatmentFeedReason = "C2_TREATMENT_EXPORT_HELD_V3A_04_OPEN";
    public const string TreatmentFeedNotice = "Held. The research treatment feed (relationships between judgments) is not shown: its export gate is closed " +
        "until an open assurance finding on unsupported or adverse treatments is resolved. No treatment item is available.";

    public const string Notice = "Research layer. These are research leads recorded by the project's research tooling. They are not legal authority, " +
        "not legally reviewed (no Legal Reviewer is appointed) and never a statement that a provision is current, binding or verified.";
    public const string MimlNotice = "Manual of Military Law renditions are listed by locator only (identifiers, hashes, page and line counts). " +
        "The application holds and shows no manual text. A manual is never a source of law in this application.";

    public ResearchEvidenceSet? Evidence { get; }
    public IReadOnlyList<MimlLocator>? Locators { get; }
    public bool PrivateStoreConfigured { get; }

    ResearchSurface(ResearchEvidenceSet? evidence, IReadOnlyList<MimlLocator>? locators, bool privateStore)
    { Evidence = evidence; Locators = locators; PrivateStoreConfigured = privateStore; }

    public static bool SwitchOn(Func<string, string?> get) => string.Equals(get(EnabledKey)?.Trim(), "true", StringComparison.OrdinalIgnoreCase);

    /// Null when the master switch is OFF (nothing is read). Otherwise the loaded surface, or ResearchSurfaceRefused.
    /// `servedRoots`: every folder the process serves or writes (web root, content root, site, text store, index).
    public static ResearchSurface? FromConfiguration(Func<string, string?> get, IEnumerable<string?> servedRoots)
    {
        if (!SwitchOn(get)) return null;
        var store = get(PrivateStoreKey);
        CheckPrivateStorePlacement(store, servedRoots);
        ResearchEvidenceSet? ev;
        IReadOnlyList<MimlLocator>? loc;
        try { ev = ResearchEvidenceLoader.LoadIfEnabled(ResearchEvidenceOptions.From(get)); }
        catch (ResearchStoreRejected e) { throw new ResearchSurfaceRefused("EVIDENCE_STATES_" + e.Code); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { throw new ResearchSurfaceRefused("EVIDENCE_STATES_UNREADABLE"); }
        catch (System.Text.Json.JsonException) { throw new ResearchSurfaceRefused("EVIDENCE_STATES_BINDING_JSON"); }
        try { loc = MimlLocatorLoader.LoadIfEnabled(MimlLocatorOptions.From(get)); }
        catch (MimlRecordRefused e) { throw new ResearchSurfaceRefused("MIML_LOCATORS_" + e.Code); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { throw new ResearchSurfaceRefused("MIML_LOCATORS_UNREADABLE"); }
        catch (System.Text.Json.JsonException) { throw new ResearchSurfaceRefused("MIML_LOCATORS_JSON"); }
        return new ResearchSurface(ev, loc, store is { Length: > 0 });
    }

    static readonly StringComparison PathCmp = OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;

    static string Norm(string p) => Path.TrimEndingDirectorySeparator(Path.GetFullPath(p));

    static bool Within(string inner, string outer) =>
        string.Equals(inner, outer, PathCmp) || inner.StartsWith(outer + Path.DirectorySeparatorChar, PathCmp)
        || (Path.AltDirectorySeparatorChar != Path.DirectorySeparatorChar && inner.StartsWith(outer + Path.AltDirectorySeparatorChar, PathCmp));

    /// The private MIML store is never opened by the web app. If its location is configured it must be absolute, outside
    /// every served or written folder (and not contain one), and outside any Git working tree. Messages carry codes only.
    public static void CheckPrivateStorePlacement(string? store, IEnumerable<string?> servedRoots)
    {
        if (string.IsNullOrWhiteSpace(store)) return;
        string full;
        try
        {
            if (!Path.IsPathFullyQualified(store)) throw new ResearchSurfaceRefused("MIML_PRIVATE_STORE_PATH_NOT_ABSOLUTE");
            full = Norm(store);
        }
        catch (ResearchSurfaceRefused) { throw; }
        catch (Exception) { throw new ResearchSurfaceRefused("MIML_PRIVATE_STORE_PATH_INVALID"); }
        foreach (var r in servedRoots)
        {
            if (string.IsNullOrWhiteSpace(r)) continue;
            var root = Norm(r);
            if (Within(full, root) || Within(root, full)) throw new ResearchSurfaceRefused("MIML_PRIVATE_STORE_INSIDE_SERVED_TREE");
        }
        for (var d = new DirectoryInfo(full); d is not null; d = d.Parent)
            if (Directory.Exists(Path.Combine(d.FullName, ".git")) || File.Exists(Path.Combine(d.FullName, ".git")))
                throw new ResearchSurfaceRefused("MIML_PRIVATE_STORE_INSIDE_GIT_TREE");
    }

    // ------------------------------------------------------------------ display vocabulary (labels only; no values invented)
    public static readonly IReadOnlyDictionary<string, string> QualifierText = new Dictionary<string, string>(StringComparer.Ordinal)
    {
        ["NOT_LEGALLY_REVIEWED"] = "Not legally reviewed (no Legal Reviewer is appointed)",
        ["AMENDMENT_CHAIN_NOT_CHECKED"] = "Amendment chain not checked",
        ["JUDGMENT_SEARCH_LOWER_BOUND"] = "Judgment search is a lower bound (conservative patterns only)",
        ["RECORD_MISSING_NOT_VERIFIABLE"] = "Record missing: not verifiable",
        ["VERSION_UNRESOLVED"] = "Version unresolved",
        ["INSTRUMENT_NOT_HELD"] = "Instrument not held",
    };

    public static string MappedStateText(Mimamsa.Core.Reasoning.EvidenceState s) => s switch
    {
        Mimamsa.Core.Reasoning.EvidenceState.CANDIDATE => "Candidate: a research lead, not verified",
        Mimamsa.Core.Reasoning.EvidenceState.INSUFFICIENT_INFORMATION => "Insufficient information",
        _ => throw new InvalidOperationException("research states never map to " + s),
    };

    public static string BindingText(ResearchBinding b) => b switch
    {
        ResearchBinding.BOUND => "Derived against the copy served here",
        ResearchBinding.NO_BINDING => "Not bound to the copy served here: the research state is not shown",
        ResearchBinding.COPY_MISMATCH => "Derived against a different copy: the research state is not shown",
        _ => throw new InvalidOperationException(),
    };
}
