// R2-B7-PREP (owner decision B7, 2026-12-10: "production-equivalent lifecycle testing, including repeated generation
// switches and native resource-retention investigation"). Pure parts of the generation-switch harness: option parsing,
// the target guards (disposable v3r2_* databases and directories only; never mimamsa_b1*, never an activation
// installation), the per-switch sample record and the summary maths (least-squares slope over the post-warm-up tail and
// the verdict rule stated in advance). The harness itself is V3r2LifecycleHarness.cs; the guards and maths are tested in
// V3r2LifecycleHarnessTests.cs. Test code only: nothing here is linked into a product assembly.
using System.Globalization;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Npgsql;

namespace Mimamsa.Tests.V3r2Lifecycle;

public sealed class HarnessRefused(string code, string message) : Exception(code + ": " + message)
{
    public string Code { get; } = code;
}

public sealed record HarnessOptions
{
    public int Switches { get; init; } = 200;
    public string Root { get; init; } = "";
    public string Out { get; init; } = "";
    public string SiteSource { get; init; } = "";
    public string GenA { get; init; } = "";
    public string GenB { get; init; } = "";
    public string Scale { get; init; } = "fixture";
    public double WarmupFraction { get; init; } = 0.2;
    /// C2 positive control (fixture only): test-only startup hook DLL, KiB retained per switch, block size, hook sha256
    public string? LeakHook { get; init; }
    public int LeakKiBPerSwitch { get; init; }
    public int LeakBlockKiB { get; init; } = 64;
    /// R1 evidence P1 (normal-use stability): when > 0, no generation switch is made; a sample is taken every
    /// SoakIntervalSeconds for Switches samples while the readers keep serving generation A, and the web host runs the
    /// default RESTRICTED live-switching profile. 0 = the switch harness (which opts in to the unqualified mode).
    public int SoakIntervalSeconds { get; init; }
    public bool Soak => SoakIntervalSeconds > 0;
    public string? LeakHookSha256 { get; init; }
    public int MinFreeRamMiB { get; init; } = 3072;
    public int Readers { get; init; } = 2;
    public IReadOnlyDictionary<string, double> SlopeLimits { get; init; } = LifecycleSummary.DefaultLimits;
    public string? DumpExe { get; init; }
    public IReadOnlyList<int> DumpAt { get; init; } = [];
    public bool KeepDumps { get; init; }
    public string? CountersExe { get; init; }
    public string OwnerDsn { get; init; } = "";
    public string AdminDsn { get; init; } = "";

    public bool Corpus => Scale == "corpus";
    /// Start-up /health wait, activation channel timeout, tool exit wait and "serves the target" wait. The corpus values
    /// follow the C16 MKR-1 full-corpus journey (20 min health, 900 s channel).
    public TimeSpan HealthTimeout => Corpus ? TimeSpan.FromMinutes(20) : TimeSpan.FromSeconds(90);
    public string ChannelTimeoutSeconds => Corpus ? "900" : "30";
    public int ToolExitSeconds => Corpus ? 1800 : 120;
    public int ServeSeconds => Corpus ? 900 : 60;
}

public static class HarnessGuard
{
    public const string Prefix = "v3r2_";
    public const string EnableVar = "MIMAMSA_V3R2_LIFECYCLE";
    static readonly Regex NameRx = new("^v3r2_[a-z0-9_]{1,50}$", RegexOptions.CultureInvariant);
    static readonly Regex GenRx = new("^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$", RegexOptions.CultureInvariant);
    /// Directories that only an activation installation has (SiteLayout): a source carrying any of them has been
    /// commissioned or used by the activation tool and is refused as a source.
    public static readonly string[] InstallationStateDirs = ["journal", "activation-state", "control", "db", "trust", "exclusions", "activation-log"];

    /// A database or directory name the harness may create, use or drop: v3r2_ followed by lower-case letters, digits
    /// and underscores; anything naming mimamsa_b1 is refused even if it would otherwise match.
    public static string Name(string kind, string name)
    {
        if (name.Contains("mimamsa_b1", StringComparison.OrdinalIgnoreCase))
            throw new HarnessRefused("TARGET_PROTECTED", $"{kind} '{name}' names a mimamsa_b1 installation");
        if (!NameRx.IsMatch(name))
            throw new HarnessRefused("TARGET_NOT_DISPOSABLE", $"{kind} '{name}' is not a disposable v3r2_* name");
        return name;
    }

    /// The connection strings: loopback host only; the named database (if any) must be postgres or v3r2_*; never
    /// mimamsa_b1*. The values themselves are never echoed.
    public static string Dsn(string kind, string? dsn)
    {
        if (string.IsNullOrWhiteSpace(dsn)) throw new HarnessRefused("BAD_ARGUMENT", $"{kind} connection string is required");
        NpgsqlConnectionStringBuilder b;
        try { b = new NpgsqlConnectionStringBuilder(dsn); }
        catch (ArgumentException) { throw new HarnessRefused("BAD_ARGUMENT", $"{kind} connection string does not parse"); }
        var host = (b.Host ?? "").Trim().ToLowerInvariant();
        if (host is not ("127.0.0.1" or "localhost" or "::1" or "[::1]"))
            throw new HarnessRefused("TARGET_NOT_DISPOSABLE", $"{kind} connection host is not loopback");
        var db = b.Database ?? "";
        if (db.Length > 0 && db != "postgres") Name($"{kind} database", db);
        return dsn;
    }

    public static string DbName(string role, string r) => Name("database", $"{Prefix}{role}_{r}");

    /// Root of everything the harness writes (site copy, derived stores, outputs): an absolute path whose last segment
    /// is v3r2_*, outside the repository, not naming mimamsa_b1, and either new or empty or already a harness root.
    public static string Root(string? root, string repoRoot)
    {
        if (string.IsNullOrWhiteSpace(root)) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_ROOT is required");
        if (!Path.IsPathFullyQualified(root)) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_ROOT must be an absolute path");
        var full = Path.GetFullPath(root).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        Name("root directory", Path.GetFileName(full));
        if (full.Contains("mimamsa_b1", StringComparison.OrdinalIgnoreCase)) throw new HarnessRefused("TARGET_PROTECTED", "root path names a mimamsa_b1 installation");
        if (Under(full, repoRoot) || Under(repoRoot, full)) throw new HarnessRefused("TARGET_NOT_DISPOSABLE", "root must be outside the repository");
        return full;
    }

    /// The site to copy: the SYN fixture site (MIMAMSA_TEST_SITE) or a prepared v3r2_* site; it must hold generations/,
    /// must carry no activation-installation state and must not overlap the root. The source is only READ (copied).
    public static string SiteSource(string? source, string? synSite, string root)
    {
        if (string.IsNullOrWhiteSpace(source)) throw new HarnessRefused("BAD_ARGUMENT", "a site source is required (MIMAMSA_V3R2_SITE_SOURCE or MIMAMSA_TEST_SITE)");
        var full = Path.GetFullPath(source).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        if (!Directory.Exists(full)) throw new HarnessRefused("BAD_ARGUMENT", "site source does not exist");
        if (full.Contains("mimamsa_b1", StringComparison.OrdinalIgnoreCase)) throw new HarnessRefused("TARGET_PROTECTED", "site source names a mimamsa_b1 installation");
        bool isSyn = synSite is { Length: > 0 } && string.Equals(full, Path.GetFullPath(synSite).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar), StringComparison.OrdinalIgnoreCase);
        if (!isSyn) Name("site source directory", Path.GetFileName(full));
        if (!Directory.Exists(Path.Combine(full, "generations"))) throw new HarnessRefused("BAD_ARGUMENT", "site source has no generations/ directory");
        foreach (var d in InstallationStateDirs)
            if (Directory.Exists(Path.Combine(full, d)))
                throw new HarnessRefused("TARGET_IS_INSTALLATION", $"site source carries activation-installation state ({d}/); only an unactivated importer site may be used");
        if (Under(full, root) || Under(root, full)) throw new HarnessRefused("BAD_ARGUMENT", "site source and root must not overlap");
        return full;
    }

    /// The generation pair: explicit ids, or (when both are absent) the two generations of the source, sorted. A is the
    /// start-up generation, B the one switched to first.
    public static (string a, string b) Generations(string site, string? genA, string? genB)
    {
        string a, b;
        if (string.IsNullOrEmpty(genA) && string.IsNullOrEmpty(genB))
        {
            var gens = Directory.EnumerateDirectories(Path.Combine(site, "generations")).Select(Path.GetFileName).OfType<string>()
                .Where(g => !g.StartsWith('.') && !g.EndsWith(".partial", StringComparison.Ordinal)).Order(StringComparer.Ordinal).ToList();
            if (gens.Count != 2) throw new HarnessRefused("GENERATIONS_AMBIGUOUS", $"site source has {gens.Count} generations; name the pair with MIMAMSA_V3R2_GEN_A and MIMAMSA_V3R2_GEN_B");
            (a, b) = (gens[0], gens[1]);
        }
        else if (string.IsNullOrEmpty(genA) || string.IsNullOrEmpty(genB)) throw new HarnessRefused("BAD_ARGUMENT", "name both MIMAMSA_V3R2_GEN_A and MIMAMSA_V3R2_GEN_B or neither");
        else (a, b) = (genA, genB);
        foreach (var g in new[] { a, b })
        {
            if (!GenRx.IsMatch(g)) throw new HarnessRefused("BAD_ARGUMENT", "generation id is not a safe identifier");
            if (!Directory.Exists(Path.Combine(site, "generations", g))) throw new HarnessRefused("BAD_ARGUMENT", $"generation {g} is not in the site source");
        }
        if (a == b) throw new HarnessRefused("BAD_ARGUMENT", "the two generations must differ");
        return (a, b);
    }

    static bool Under(string path, string dir)
    {
        var p = Path.GetFullPath(path).TrimEnd('\\', '/') + Path.DirectorySeparatorChar;
        var d = Path.GetFullPath(dir).TrimEnd('\\', '/') + Path.DirectorySeparatorChar;
        return p.StartsWith(d, OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal);
    }

    static double Num(Func<string, string?> env, string key, double def, double min, double max)
    {
        var v = env(key);
        if (string.IsNullOrEmpty(v)) return def;
        if (!double.TryParse(v, NumberStyles.Float, CultureInfo.InvariantCulture, out var d) || double.IsNaN(d) || d < min || d > max)
            throw new HarnessRefused("BAD_ARGUMENT", $"{key} must be a number in [{min}, {max}]");
        return d;
    }

    static int Int(Func<string, string?> env, string key, int def, int min, int max)
    {
        var v = env(key);
        if (string.IsNullOrEmpty(v)) return def;
        if (!int.TryParse(v, NumberStyles.Integer, CultureInfo.InvariantCulture, out var i) || i < min || i > max)
            throw new HarnessRefused("BAD_ARGUMENT", $"{key} must be an integer in [{min}, {max}]");
        return i;
    }

    /// The harness options from the environment, or null when the harness is not enabled (MIMAMSA_V3R2_LIFECYCLE != 1),
    /// so an ordinary test run never starts it. Every guard runs before anything is created or connected to.
    public static HarnessOptions? Parse(Func<string, string?> env, string repoRoot)
    {
        if (env(EnableVar) != "1") return null;
        int n = Int(env, "MIMAMSA_V3R2_SWITCHES", 200, 10, 2000);
        var root = Root(env("MIMAMSA_V3R2_ROOT"), repoRoot);
        var src = SiteSource(env("MIMAMSA_V3R2_SITE_SOURCE") is { Length: > 0 } s ? s : env("MIMAMSA_TEST_SITE"), env("MIMAMSA_TEST_SITE"), root);
        var (a, b) = Generations(src, env("MIMAMSA_V3R2_GEN_A"), env("MIMAMSA_V3R2_GEN_B"));
        var scale = env("MIMAMSA_V3R2_SCALE") is { Length: > 0 } sc ? sc : "fixture";
        if (scale is not ("fixture" or "corpus")) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_SCALE must be fixture or corpus");
        var limits = new Dictionary<string, double>(LifecycleSummary.DefaultLimits);
        foreach (var k in LifecycleSummary.DefaultLimits.Keys)
            limits[k] = Num(env, "MIMAMSA_V3R2_LIMIT_" + k.ToUpperInvariant(), limits[k], 1e-9, 1e6);
        string? dumpExe = env("MIMAMSA_V3R2_DUMP_EXE") is { Length: > 0 } de ? de : null;
        if (dumpExe is not null && !File.Exists(dumpExe)) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_DUMP_EXE does not exist");
        var dumpAt = new List<int>();
        if (env("MIMAMSA_V3R2_DUMP_AT") is { Length: > 0 } da)
        {
            if (dumpExe is null) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_DUMP_AT needs MIMAMSA_V3R2_DUMP_EXE");
            foreach (var part in da.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            {
                if (!int.TryParse(part, NumberStyles.Integer, CultureInfo.InvariantCulture, out var k) || k < 0 || k > n)
                    throw new HarnessRefused("BAD_ARGUMENT", $"MIMAMSA_V3R2_DUMP_AT entries must be switch numbers in [0, {n}]");
                if (!dumpAt.Contains(k)) dumpAt.Add(k);
            }
            if (dumpAt.Count > 4) throw new HarnessRefused("BAD_ARGUMENT", "at most 4 dumps (disk)");
        }
        string? countersExe = env("MIMAMSA_V3R2_COUNTERS_EXE") is { Length: > 0 } ce ? ce : null;
        if (countersExe is not null && !File.Exists(countersExe)) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_COUNTERS_EXE does not exist");
        var owner = Dsn("owner (MIMAMSA_TEST_DB)", env("MIMAMSA_TEST_DB"));
        var admin = Dsn("admin (MIMAMSA_TEST_PG_ADMIN)", env("MIMAMSA_TEST_PG_ADMIN") is { Length: > 0 } ad ? ad : owner);
        var outDir = env("MIMAMSA_V3R2_OUT") is { Length: > 0 } o ? Path.GetFullPath(o) : Path.Combine(root, "out");
        // C2 positive control: a test-only native leak, refused at corpus scale so it can never touch a corpus or release run
        int leakKiB = Int(env, "MIMAMSA_V3R2_LEAK_KIB", 0, 0, 65536), leakBlock = Int(env, "MIMAMSA_V3R2_LEAK_BLOCK_KIB", 64, 4, 256);
        string? leakHook = env("MIMAMSA_V3R2_LEAK_HOOK") is { Length: > 0 } lh ? Path.GetFullPath(lh) : null, leakSha = null;
        if (leakKiB > 0 || leakHook is not null)
        {
            if (scale != "fixture") throw new HarnessRefused("TARGET_NOT_DISPOSABLE", "the test-only leak injector runs at fixture scale only");
            if (leakKiB == 0 || leakHook is null || !File.Exists(leakHook)) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_LEAK_KIB (> 0) and an existing MIMAMSA_V3R2_LEAK_HOOK are both required");
            if (!Path.GetFileName(leakHook).Equals("V3r2LeakHook.dll", StringComparison.OrdinalIgnoreCase)) throw new HarnessRefused("BAD_ARGUMENT", "MIMAMSA_V3R2_LEAK_HOOK must be the test-only V3r2LeakHook.dll");
            leakSha = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(leakHook)));
        }
        int soak = Int(env, "MIMAMSA_V3R2_SOAK_INTERVAL_S", 0, 0, 3600);
        if (soak > 0 && leakKiB > 0) throw new HarnessRefused("BAD_ARGUMENT", "the soak mode and the leak injector are exclusive");
        return new HarnessOptions
        {
            Switches = n, Root = root, Out = outDir, SiteSource = src, GenA = a, GenB = b, Scale = scale,
            WarmupFraction = Num(env, "MIMAMSA_V3R2_WARMUP_FRACTION", 0.2, 0.0, 0.5),
            MinFreeRamMiB = Int(env, "MIMAMSA_V3R2_MIN_FREE_RAM_MIB", 3072, 1024, 1 << 20),
            Readers = Int(env, "MIMAMSA_V3R2_READERS", 2, 0, 8),
            SlopeLimits = limits, DumpExe = dumpExe, DumpAt = dumpAt, KeepDumps = env("MIMAMSA_V3R2_KEEP_DUMPS") == "1", CountersExe = countersExe,
            OwnerDsn = owner, AdminDsn = admin,
            LeakHook = leakHook, LeakKiBPerSwitch = leakKiB, LeakBlockKiB = leakBlock, LeakHookSha256 = leakSha,
            SoakIntervalSeconds = soak,
        };
    }
}

/// One sample, taken after a switch (switch 0 = baseline) and after a full blocking compacting GC in the web process.
public sealed class SwitchSample
{
    public static readonly string[] Columns =
    [
        "switch", "to", "time_local", "elapsed_s", "switch_ms", "free_ram_mib",
        "private_mb", "working_set_mb", "paged_mb", "virtual_mb", "paged_pool_kb", "nonpaged_pool_kb",
        "handles", "threads", "modules",
        "vm_private_commit_mb", "vm_private_exec_mb", "vm_mapped_commit_mb", "vm_mapped_exec_mb", "vm_image_commit_mb", "vm_reserved_mb", "vm_private_regions",
        "gc_heap_size_mb", "gc_committed_mb", "gc_fragmented_mb", "managed_heap_mb",
        "gc_gen0_mb", "gc_gen1_mb", "gc_gen2_mb", "gc_loh_mb", "gc_poh_mb",
        "native_estimate_mb", "jit_methods", "assemblies",
        "releases_total", "slots_alive", "payloads_alive", "services_alive", "alive_mask",
        "released_gen_files", "released_gen_files_locked",
        // V3A-16 GC-mode experiment (test-side recording only; values already in the diag response or measured here)
        "gc_server", "gc_count_gen2", "cpu_s", "diag_calls", "reader_n", "reader_p50_ms", "reader_p95_ms", "reader_p99_ms",
    ];
    public readonly Dictionary<string, object?> V = new(StringComparer.Ordinal);
    public object? this[string k] { get => V.GetValueOrDefault(k); set => V[k] = value; }

    public double? D(string k) => V.GetValueOrDefault(k) switch
    {
        null => null,
        double d => d, int i => i, long l => l, float f => f,
        string s when double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out var x) => x,
        _ => null,
    };

    public static string CsvHeader() => string.Join(',', Columns);
    public string CsvRow() => string.Join(',', Columns.Select(c => Csv(V.GetValueOrDefault(c))));
    static string Csv(object? o) => o switch
    {
        null => "",
        double d => d.ToString("R", CultureInfo.InvariantCulture),
        IFormattable f => f.ToString(null, CultureInfo.InvariantCulture),
        _ => o.ToString() is { } s && s.IndexOfAny([',', '"', '\n', '\r']) >= 0 ? "\"" + s.Replace("\"", "\"\"") + "\"" : o.ToString() ?? "",
    };

    /// The CSV keeps the fixed Columns; the JSON line carries the fixed columns first and then every other recorded
    /// field (sorted), so diagnosis-only fields are not lost (V3A-16 calibration: previously only Columns were written).
    public JsonObject Json()
    {
        var o = new JsonObject();
        foreach (var c in Columns.Concat(V.Keys.Except(Columns).Order(StringComparer.Ordinal)))
            o[c] = V.GetValueOrDefault(c) switch
            {
                null => null, double d => double.IsFinite(d) ? JsonValue.Create(d) : null, int i => JsonValue.Create(i), long l => JsonValue.Create(l),
                bool b => JsonValue.Create(b), JsonNode n => n.DeepClone(), var x => JsonValue.Create(x.ToString()),
            };
        return o;
    }
}

public static class LifecycleSummary
{
    /// Proposed verdict limits per metric (units per switch, after warm-up). Codex decides the final values; each is
    /// configurable as MIMAMSA_V3R2_LIMIT_<METRIC> and is recorded in the summary.
    /// private_mb 0.05 MiB/switch: a quarter of the +0.21 MiB/switch residual seen in Release N=60 (V3A-16), i.e. at most
    /// +10 MiB over 200 switches. native_estimate_mb the same (private bytes minus GC committed). handles 0.5/switch,
    /// threads 0.05/switch, gc_heap_size_mb 0.02 MiB/switch: a leaked generation would add far more per switch.
    public static readonly IReadOnlyDictionary<string, double> DefaultLimits = new Dictionary<string, double>(StringComparer.Ordinal)
    {
        ["private_mb"] = 0.05, ["native_estimate_mb"] = 0.05, ["handles"] = 0.5, ["threads"] = 0.05, ["gc_heap_size_mb"] = 0.02,
    };
    /// Metrics whose slopes are reported for diagnosis (not part of the verdict).
    public static readonly string[] Reported =
    [
        "working_set_mb", "vm_private_commit_mb", "vm_private_exec_mb", "vm_mapped_commit_mb", "vm_mapped_exec_mb", "vm_private_regions", "gc_committed_mb",
        "gc_gen2_mb", "gc_loh_mb", "modules", "jit_methods", "assemblies", "paged_pool_kb", "nonpaged_pool_kb",
    ];
    public const int MinTailPoints = 16;

    public sealed record Fit(int FromSwitch, int ToSwitch, int Points, double Slope, double Intercept, double StdErr,
                             double Ci95Low, double Ci95High, double FirstQuarterMean, double LastQuarterMean, double Min, double Max);

    /// Number of leading switches dropped as warm-up: ceil(n * fraction).
    public static int WarmupSkip(int n, double fraction) => (int)Math.Ceiling(n * fraction - 1e-9);

    /// Ordinary least squares of y against the switch number over the switches after the warm-up. ys[i] is the value
    /// after switch i+1 (the baseline, switch 0, is not part of the fit). Null if fewer than 3 points remain or a value
    /// is missing. Std error from the residual variance (n-2 d.f.); the 95% interval uses 1.96 and assumes independent
    /// residuals, so it is indicative only (consecutive samples are correlated).
    public static Fit? FitTail(IReadOnlyList<double?> ys, double warmupFraction)
    {
        int n = ys.Count, skip = WarmupSkip(n, warmupFraction), m = n - skip;
        if (m < 3) return null;
        var x = new double[m];
        var y = new double[m];
        for (int i = 0; i < m; i++)
        {
            if (ys[skip + i] is not { } v || double.IsNaN(v)) return null;
            x[i] = skip + i + 1;
            y[i] = v;
        }
        double mx = x.Average(), my = y.Average(), sxx = 0, sxy = 0;
        for (int i = 0; i < m; i++) { sxx += (x[i] - mx) * (x[i] - mx); sxy += (x[i] - mx) * (y[i] - my); }
        double slope = sxy / sxx, icpt = my - slope * mx, sse = 0;
        for (int i = 0; i < m; i++) { var r = y[i] - (icpt + slope * x[i]); sse += r * r; }
        double se = m > 2 ? Math.Sqrt(sse / (m - 2) / sxx) : double.NaN;
        int q = Math.Max(1, m / 4);
        return new Fit((int)x[0], (int)x[^1], m, slope, icpt, se, slope - 1.96 * se, slope + 1.96 * se,
                       y.Take(q).Average(), y.Skip(m - q).Average(), y.Min(), y.Max());
    }

    /// The verdict rule (stated before any window run):
    ///   FAILED       any hard check failed: a switch did not complete, a released slot / generation / AppServices was
    ///                still reachable after a full GC, a released generation's file was still open, or a reader saw an
    ///                unexpected status or an unknown generation header.
    ///   ABORTED      the run stopped early (free RAM floor, or an exception); no slope verdict.
    ///   INSUFFICIENT fewer than MinTailPoints switches remain after the warm-up.
    ///   GROWING      some limited metric's slope >= its limit (each such metric is named).
    ///   BOUNDED      every limited metric's slope < its limit.
    public static (string verdict, List<string> reasons) Decide(IReadOnlyDictionary<string, Fit?> fits, IReadOnlyDictionary<string, double> limits,
                                                               IReadOnlyCollection<string> hardFailures, bool aborted, int tailPoints)
    {
        var reasons = new List<string>();
        if (hardFailures.Count > 0) { reasons.AddRange(hardFailures); return ("FAILED", reasons); }
        if (aborted) { reasons.Add("run stopped before the last switch"); return ("ABORTED", reasons); }
        if (tailPoints < MinTailPoints) { reasons.Add($"{tailPoints} switches after warm-up (< {MinTailPoints})"); return ("INSUFFICIENT", reasons); }
        foreach (var (k, lim) in limits)
        {
            if (!fits.TryGetValue(k, out var f) || f is null) { reasons.Add($"{k}: no fit"); continue; }
            if (f.Slope >= lim) reasons.Add(string.Create(CultureInfo.InvariantCulture, $"{k}: slope {f.Slope:G4}/switch >= limit {lim:G4}"));
        }
        return (reasons.Count == 0 ? "BOUNDED" : "GROWING", reasons);
    }

    public static JsonObject FitJson(Fit? f, double? limit = null)
    {
        if (f is null) return new JsonObject { ["fit"] = null };
        var o = new JsonObject
        {
            ["from_switch"] = f.FromSwitch, ["to_switch"] = f.ToSwitch, ["points"] = f.Points,
            ["slope_per_switch"] = R(f.Slope), ["intercept"] = R(f.Intercept), ["slope_std_err"] = R(f.StdErr),
            ["slope_ci95"] = new JsonArray(R(f.Ci95Low), R(f.Ci95High)),
            ["first_quarter_mean"] = R(f.FirstQuarterMean), ["last_quarter_mean"] = R(f.LastQuarterMean), ["min"] = R(f.Min), ["max"] = R(f.Max),
        };
        if (limit is { } l) { o["limit_per_switch"] = l; o["within_limit"] = f.Slope < l; }
        return o;
    }

    static JsonNode? R(double d) => double.IsFinite(d) ? JsonValue.Create(Math.Round(d, 6)) : null;
}

/// GC size per generation, cumulative JIT-compiled methods and loaded assemblies come from `dotnet-counters collect
/// --counters System.Runtime --format csv` attached to the web process from outside (no product hook: Mimamsa.Web is a
/// corpus-build inventory input, so its diagnostics endpoint is left unchanged). Rows: Timestamp,Provider,Counter
/// Name,Counter Type,Mean/Increment; timestamps are local time to the second.
public static class CountersCsv
{
    public sealed record Row(DateTime Time, string Name, string Type, double Value);

    static readonly string[] TimeFormats = ["MM/dd/yyyy HH:mm:ss", "M/d/yyyy H:mm:ss", "M/d/yyyy h:mm:ss tt", "yyyy-MM-dd HH:mm:ss"];

    public static List<Row> Parse(IEnumerable<string> lines)
    {
        var rows = new List<Row>();
        foreach (var line in lines)
        {
            if (line.Length == 0 || line.StartsWith("Timestamp,", StringComparison.Ordinal)) continue;
            // split the fixed fields from both ends (a counter name's [...] tags may hold commas)
            int c1 = line.IndexOf(','), c2 = c1 < 0 ? -1 : line.IndexOf(',', c1 + 1);
            int c5 = line.LastIndexOf(','), c4 = c5 <= 0 ? -1 : line.LastIndexOf(',', c5 - 1);
            if (c1 < 0 || c2 < 0 || c4 <= c2 || c5 <= c4) continue;
            var ts = line[..c1];
            if (!DateTime.TryParseExact(ts, TimeFormats, CultureInfo.InvariantCulture, DateTimeStyles.None, out var t)
                && !DateTime.TryParse(ts, CultureInfo.CurrentCulture, DateTimeStyles.None, out t)) continue;
            if (!double.TryParse(line[(c5 + 1)..], NumberStyles.Float, CultureInfo.InvariantCulture, out var v)) continue;
            rows.Add(new Row(t, line[(c2 + 1)..c4], line[(c4 + 1)..c5], v));
        }
        return rows;
    }

    static readonly (string col, string prefix, string? tag)[] Map =
    [
        ("gc_gen0_mb", "dotnet.gc.last_collection.heap.size", "gc.heap.generation=gen0"),
        ("gc_gen1_mb", "dotnet.gc.last_collection.heap.size", "gc.heap.generation=gen1"),
        ("gc_gen2_mb", "dotnet.gc.last_collection.heap.size", "gc.heap.generation=gen2"),
        ("gc_loh_mb", "dotnet.gc.last_collection.heap.size", "gc.heap.generation=loh"),
        ("gc_poh_mb", "dotnet.gc.last_collection.heap.size", "gc.heap.generation=poh"),
        ("assemblies", "dotnet.assembly.count", null),
    ];

    /// Fills the counter columns of each sample. Gauges: the first value reported at or after the sample's second (the
    /// sample follows a forced full GC, so "last collection" sizes reported after it describe that GC), within `window`
    /// seconds, else the last value before it. JIT: the cumulative compiled methods reported up to the sample's second.
    public static void Join(IReadOnlyList<SwitchSample> samples, IReadOnlyList<Row> rows, double window = 5)
    {
        var jit = rows.Where(r => r.Name.StartsWith("dotnet.jit.compiled_methods", StringComparison.Ordinal)).ToList();
        foreach (var s in samples)
        {
            if (s["time_local"] is not string tl
                || !DateTime.TryParseExact(tl, "yyyy-MM-ddTHH:mm:ss.fff", CultureInfo.InvariantCulture, DateTimeStyles.None, out var t)) continue;
            var sec = t.AddTicks(-(t.Ticks % TimeSpan.TicksPerSecond));
            foreach (var (col, prefix, tag) in Map)
            {
                var series = rows.Where(r => r.Name.StartsWith(prefix, StringComparison.Ordinal)
                                             && (tag is null || r.Name.Contains("[" + tag + "]", StringComparison.Ordinal))).ToList();
                var at = series.Where(r => r.Time >= sec && (r.Time - sec).TotalSeconds <= window).OrderBy(r => r.Time).FirstOrDefault()
                         ?? series.Where(r => r.Time < sec).OrderByDescending(r => r.Time).FirstOrDefault();
                if (at is null) continue;
                s[col] = col.EndsWith("_mb", StringComparison.Ordinal) ? Math.Round(at.Value / 1048576.0, 3) : at.Value;
            }
            if (jit.Count > 0) s["jit_methods"] = jit.Where(r => r.Time <= sec).Sum(r => r.Value);
        }
    }
}
