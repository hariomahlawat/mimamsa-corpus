// R2-B7-PREP: tests of the lifecycle harness itself (no web process, no database): argument guards, the refusal of any
// target that is not a disposable v3r2_* name (never mimamsa_b1*, never an activation installation), and the summary
// maths and verdict rule.
using System.Text.Json.Nodes;
using Mimamsa.Tests.Activation;

namespace Mimamsa.Tests.V3r2Lifecycle;

public class V3r2LifecycleHarnessTests : IDisposable
{
    readonly string _tmp = Path.Combine(Path.GetTempPath(), "v3r2-harness-tests-" + Guid.NewGuid().ToString("N")[..8]);
    readonly string _repo = Path.GetFullPath(TestDirs.RepoFile("."));
    const string GA = "R13-syn-fixture-20261125-00000001", GB = "R13-syn-fixture-20261125-00000002";
    const string Owner = "Host=127.0.0.1;Port=55499;Username=app;Password=x;Database=postgres";

    public V3r2LifecycleHarnessTests() => Directory.CreateDirectory(_tmp);
    public void Dispose() => TestDirs.Delete(_tmp);

    string Site(string leaf, params string[] gens)
    {
        var s = Path.Combine(_tmp, leaf);
        foreach (var g in gens) Directory.CreateDirectory(Path.Combine(s, "generations", g));
        Directory.CreateDirectory(Path.Combine(s, "generations"));
        return s;
    }

    Dictionary<string, string?> Env(string site, string? syn = null) => new()
    {
        ["MIMAMSA_V3R2_LIFECYCLE"] = "1", ["MIMAMSA_V3R2_ROOT"] = Path.Combine(_tmp, "v3r2_root"),
        ["MIMAMSA_V3R2_SITE_SOURCE"] = site, ["MIMAMSA_TEST_SITE"] = syn, ["MIMAMSA_TEST_DB"] = Owner,
    };

    HarnessOptions? Parse(Dictionary<string, string?> env) => HarnessGuard.Parse(k => env.GetValueOrDefault(k), _repo);

    static string Code(Action a) => Assert.Throws<HarnessRefused>(a).Code;

    // ------------------------------------------------------------------ enable switch and defaults
    [Fact]
    public void DisabledUnlessExplicitlyEnabled()
    {
        var env = Env(Site("v3r2_src", GA, GB));
        env["MIMAMSA_V3R2_LIFECYCLE"] = null;
        Assert.Null(Parse(env));
        env["MIMAMSA_V3R2_LIFECYCLE"] = "true";   // only "1" enables
        Assert.Null(Parse(env));
    }

    [Fact]
    public void DefaultsAre200SwitchesFixtureScaleAndTheSortedGenerationPair()
    {
        var o = Parse(Env(Site("v3r2_src", GB, GA)))!;
        Assert.Equal(200, o.Switches);
        Assert.Equal("fixture", o.Scale);
        Assert.Equal((GA, GB), (o.GenA, o.GenB));
        Assert.Equal(0.2, o.WarmupFraction);
        Assert.Equal(3072, o.MinFreeRamMiB);
        Assert.Equal(Path.Combine(_tmp, "v3r2_root", "out"), o.Out);
        Assert.Equal(0.05, o.SlopeLimits["private_mb"]);
        Assert.Empty(o.DumpAt);
    }

    // ------------------------------------------------------------------ C2 test-only leak injector guards
    [Fact]
    public void LeakInjectorIsFixtureOnlyAndNeedsTheNamedHook()
    {
        var hook = Path.Combine(_tmp, "V3r2LeakHook.dll"); File.WriteAllBytes(hook, [1, 2, 3]);
        var env = Env(Site("v3r2_src", GA, GB));
        env["MIMAMSA_V3R2_LEAK_KIB"] = "512"; env["MIMAMSA_V3R2_LEAK_HOOK"] = hook;
        var o = Parse(env)!;
        Assert.Equal(512, o.LeakKiBPerSwitch); Assert.Equal(64, o.LeakBlockKiB); Assert.Equal(64, o.LeakHookSha256!.Length);
        env["MIMAMSA_V3R2_SCALE"] = "corpus";
        Assert.Equal("TARGET_NOT_DISPOSABLE", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_SCALE"] = null; env["MIMAMSA_V3R2_LEAK_HOOK"] = null;
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
        var other = Path.Combine(_tmp, "Other.dll"); File.WriteAllBytes(other, [1]);
        env["MIMAMSA_V3R2_LEAK_HOOK"] = other;
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_LEAK_KIB"] = null; env["MIMAMSA_V3R2_LEAK_HOOK"] = null;
        Assert.Equal(0, Parse(env)!.LeakKiBPerSwitch);
    }

    // ------------------------------------------------------------------ R1 P1 soak mode
    [Fact]
    public void SoakModeIsOffByDefaultBoundedAndExclusiveWithTheLeakInjector()
    {
        var env = Env(Site("v3r2_src", GA, GB));
        Assert.False(Parse(env)!.Soak);
        env["MIMAMSA_V3R2_SOAK_INTERVAL_S"] = "60";
        var o = Parse(env)!;
        Assert.True(o.Soak); Assert.Equal(60, o.SoakIntervalSeconds);
        env["MIMAMSA_V3R2_SOAK_INTERVAL_S"] = "3601";
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
        var hook = Path.Combine(_tmp, "V3r2LeakHook.dll"); File.WriteAllBytes(hook, [1, 2, 3]);
        env["MIMAMSA_V3R2_SOAK_INTERVAL_S"] = "60"; env["MIMAMSA_V3R2_LEAK_KIB"] = "51"; env["MIMAMSA_V3R2_LEAK_HOOK"] = hook;
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    // ------------------------------------------------------------------ argument guards
    [Theory]
    [InlineData("MIMAMSA_V3R2_SWITCHES", "9")]
    [InlineData("MIMAMSA_V3R2_SWITCHES", "2001")]
    [InlineData("MIMAMSA_V3R2_SWITCHES", "abc")]
    [InlineData("MIMAMSA_V3R2_SCALE", "production")]
    [InlineData("MIMAMSA_V3R2_WARMUP_FRACTION", "0.9")]
    [InlineData("MIMAMSA_V3R2_MIN_FREE_RAM_MIB", "100")]
    [InlineData("MIMAMSA_V3R2_LIMIT_PRIVATE_MB", "-1")]
    [InlineData("MIMAMSA_V3R2_READERS", "99")]
    [InlineData("MIMAMSA_V3R2_DUMP_AT", "10")]          // without a dump tool
    [InlineData("MIMAMSA_V3R2_DUMP_EXE", "Z:\\no\\such\\dotnet-dump.exe")]
    [InlineData("MIMAMSA_V3R2_GEN_A", GA)]              // only one of the pair
    public void BadArgumentsAreRefused(string key, string value)
    {
        var env = Env(Site("v3r2_src", GA, GB));
        env[key] = value;
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    [Fact]
    public void DumpSwitchesMustLieInTheRun()
    {
        var exe = Path.Combine(_tmp, "fake-dump.exe");
        File.WriteAllText(exe, "");
        var env = Env(Site("v3r2_src", GA, GB));
        env["MIMAMSA_V3R2_SWITCHES"] = "20"; env["MIMAMSA_V3R2_DUMP_EXE"] = exe;
        env["MIMAMSA_V3R2_DUMP_AT"] = "5,21";
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_DUMP_AT"] = "0, 10,20,10";
        Assert.Equal(new[] { 0, 10, 20 }, Parse(env)!.DumpAt.ToArray());
        env["MIMAMSA_V3R2_DUMP_AT"] = "1,2,3,4,5";
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    [Fact]
    public void GenerationPairMustBeUnambiguousAndPresent()
    {
        Assert.Equal("GENERATIONS_AMBIGUOUS", Code(() => Parse(Env(Site("v3r2_one", GA)))));
        Assert.Equal("GENERATIONS_AMBIGUOUS", Code(() => Parse(Env(Site("v3r2_three", GA, GB, "R13-x-3")))));
        var env = Env(Site("v3r2_three2", GA, GB, "R13-x-3"));
        env["MIMAMSA_V3R2_GEN_A"] = GB; env["MIMAMSA_V3R2_GEN_B"] = "R13-x-3";
        Assert.Equal((GB, "R13-x-3"), (Parse(env)!.GenA, Parse(env)!.GenB));
        env["MIMAMSA_V3R2_GEN_B"] = GB;
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_GEN_B"] = "R13-not-there";
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_GEN_B"] = "..\\escape";
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    // ------------------------------------------------------------------ refusal of anything that is not v3r2_*
    [Theory]
    [InlineData("mimamsa_b1", "TARGET_PROTECTED")]
    [InlineData("v3r2_mimamsa_b1_x", "TARGET_PROTECTED")]
    [InlineData("mimamsa_b1_syn", "TARGET_PROTECTED")]
    [InlineData("v3a_life_web_1", "TARGET_NOT_DISPOSABLE")]
    [InlineData("V3R2_web", "TARGET_NOT_DISPOSABLE")]
    [InlineData("v3r2_", "TARGET_NOT_DISPOSABLE")]
    [InlineData("v3r2_x; DROP DATABASE y", "TARGET_NOT_DISPOSABLE")]
    [InlineData("v3r2_web\"", "TARGET_NOT_DISPOSABLE")]
    public void OnlyDisposableV3r2NamesAreAccepted(string name, string code)
    {
        Assert.Equal(code, Code(() => HarnessGuard.Name("database", name)));
    }

    [Fact]
    public void DatabaseNamesTheHarnessCreatesAreV3r2()
    {
        Assert.Equal("v3r2_web_0a1b2c3d", HarnessGuard.DbName("web", "0a1b2c3d"));
        Assert.Equal("v3r2_act_0a1b2c3d", HarnessGuard.DbName("act", "0a1b2c3d"));
        Assert.Throws<HarnessRefused>(() => HarnessGuard.DbName("web", "X-Y"));
    }

    [Theory]
    [InlineData("Host=127.0.0.1;Username=a;Password=b;Database=mimamsa_b1", "TARGET_PROTECTED")]
    [InlineData("Host=127.0.0.1;Username=a;Password=b;Database=mimamsa_b1_syn", "TARGET_PROTECTED")]
    [InlineData("Host=127.0.0.1;Username=a;Password=b;Database=c16mkr1_base", "TARGET_NOT_DISPOSABLE")]
    [InlineData("Host=db.example.org;Username=a;Password=b;Database=v3r2_base", "TARGET_NOT_DISPOSABLE")]
    [InlineData("Host=10.0.0.5;Username=a;Password=b;Database=postgres", "TARGET_NOT_DISPOSABLE")]
    [InlineData("", "BAD_ARGUMENT")]
    public void ConnectionsMustBeLoopbackAndNeverAnInstallationDatabase(string dsn, string code)
    {
        Assert.Equal(code, Code(() => HarnessGuard.Dsn("owner", dsn)));
    }

    [Fact]
    public void AcceptedConnections()
    {
        HarnessGuard.Dsn("owner", "Host=127.0.0.1;Username=a;Password=b;Database=postgres");
        HarnessGuard.Dsn("owner", "Host=localhost;Username=a;Password=b;Database=v3r2_base");
        HarnessGuard.Dsn("owner", "Host=127.0.0.1;Username=a;Password=b");
    }

    [Fact]
    public void AdminConnectionIsGuardedToo()
    {
        var env = Env(Site("v3r2_src", GA, GB));
        env["MIMAMSA_TEST_PG_ADMIN"] = "Host=127.0.0.1;Username=su;Password=x;Database=mimamsa_b1";
        Assert.Equal("TARGET_PROTECTED", Code(() => Parse(env)));
        env["MIMAMSA_TEST_DB"] = null; env["MIMAMSA_TEST_PG_ADMIN"] = null;
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    [Fact]
    public void RootMustBeAnAbsoluteV3r2DirectoryOutsideTheRepository()
    {
        var env = Env(Site("v3r2_src", GA, GB));
        env["MIMAMSA_V3R2_ROOT"] = Path.Combine(_tmp, "lifecycle");
        Assert.Equal("TARGET_NOT_DISPOSABLE", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_ROOT"] = "v3r2_relative";
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_ROOT"] = Path.Combine(_tmp, "mimamsa_b1", "v3r2_x");
        Assert.Equal("TARGET_PROTECTED", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_ROOT"] = Path.Combine(_repo, "v3r2_inside_repo");
        Assert.Equal("TARGET_NOT_DISPOSABLE", Code(() => Parse(env)));
        env["MIMAMSA_V3R2_ROOT"] = null;
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    [Fact]
    public void SiteSourceMustBeTheSynFixtureOrAV3r2Site()
    {
        // an importer site under any other name (for example an installation's site folder) is refused
        Assert.Equal("TARGET_NOT_DISPOSABLE", Code(() => Parse(Env(Site("site", GA, GB)))));
        // the SYN fixture site named by MIMAMSA_TEST_SITE is accepted whatever its folder name
        var syn = Site("site2", GA, GB);
        var env = Env(syn, syn);
        Assert.Equal(Path.GetFullPath(syn), Parse(env)!.SiteSource);
        // and is the default source
        env["MIMAMSA_V3R2_SITE_SOURCE"] = null;
        Assert.Equal(Path.GetFullPath(syn), Parse(env)!.SiteSource);
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(Env(Path.Combine(_tmp, "v3r2_missing")))));
        Directory.CreateDirectory(Path.Combine(_tmp, "v3r2_nogens"));
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(Env(Path.Combine(_tmp, "v3r2_nogens")))));
        Assert.Equal("TARGET_PROTECTED", Code(() => Parse(Env(Site(Path.Combine("mimamsa_b1", "v3r2_s"), GA, GB)))));
    }

    [Theory]
    [InlineData("journal")]
    [InlineData("activation-state")]
    [InlineData("control")]
    [InlineData("db")]
    [InlineData("trust")]
    [InlineData("exclusions")]
    [InlineData("activation-log")]
    public void AnActivationInstallationIsNeverASource(string stateDir)
    {
        var s = Site("v3r2_used_" + stateDir.Replace('-', '_'), GA, GB);
        Directory.CreateDirectory(Path.Combine(s, stateDir));
        Assert.Equal("TARGET_IS_INSTALLATION", Code(() => Parse(Env(s))));
        // the SYN fixture is not exempt
        Assert.Equal("TARGET_IS_INSTALLATION", Code(() => Parse(Env(s, s))));
    }

    [Fact]
    public void SourceAndRootMustNotOverlap()
    {
        var env = Env(Site("v3r2_src", GA, GB));
        env["MIMAMSA_V3R2_ROOT"] = Path.Combine(_tmp, "v3r2_src", "v3r2_root");
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    // ------------------------------------------------------------------ summary maths
    static List<double?> Seq(int n, Func<int, double> f) => Enumerable.Range(1, n).Select(i => (double?)f(i)).ToList();

    [Fact]
    public void WarmupDropsTheFirstTwentyPercentRoundedUp()
    {
        Assert.Equal(40, LifecycleSummary.WarmupSkip(200, 0.2));
        Assert.Equal(4, LifecycleSummary.WarmupSkip(20, 0.2));
        Assert.Equal(5, LifecycleSummary.WarmupSkip(21, 0.2));
        Assert.Equal(0, LifecycleSummary.WarmupSkip(20, 0.0));
    }

    [Fact]
    public void ExactLineGivesItsSlopeAndZeroError()
    {
        var f = LifecycleSummary.FitTail(Seq(200, i => 40 + 0.21 * i), 0.2)!;
        Assert.Equal(41, f.FromSwitch);
        Assert.Equal(200, f.ToSwitch);
        Assert.Equal(160, f.Points);
        Assert.Equal(0.21, f.Slope, 9);
        Assert.Equal(40, f.Intercept, 9);
        Assert.Equal(0, f.StdErr, 9);
    }

    [Fact]
    public void WarmupRampIsExcludedFromTheSlope()
    {
        // steep growth during the first 20% then flat: the tail slope is zero
        var f = LifecycleSummary.FitTail(Seq(100, i => i <= 20 ? 40 + i : 60), 0.2)!;
        Assert.Equal(0, f.Slope, 12);
        Assert.Equal(60, f.FirstQuarterMean, 12);
    }

    [Fact]
    public void KnownRegressionValues()
    {
        // x = 2..5 after skipping 1 of 5 (warm-up 0.2); y = 1, 3, 2, 5: Sxx 5, Sxy 5.5 -> slope 1.1, intercept 2.75 - 3.85 = -1.1
        var f = LifecycleSummary.FitTail([100, 1, 3, 2, 5], 0.2)!;
        Assert.Equal(1.1, f.Slope, 12);
        Assert.Equal(-1.1, f.Intercept, 12);
        // residuals -0.1, 0.8, -1.3, 0.6; SSE 2.7; se = sqrt(2.7 / (4 - 2) / 5)
        Assert.Equal(Math.Sqrt(2.7 / 2 / 5), f.StdErr, 12);
        Assert.Equal(f.Slope - 1.96 * f.StdErr, f.Ci95Low, 12);
    }

    [Fact]
    public void StepGrowthShowsAsAPositiveSlope()
    {
        // the V3A-16 Release N=60 shape: plateaus with steps
        var f = LifecycleSummary.FitTail(Seq(60, i => i < 20 ? 52 : i < 50 ? 66 : 79), 0.2)!;
        Assert.True(f.Slope > 0.2, f.Slope.ToString());
        Assert.True(f.LastQuarterMean > f.FirstQuarterMean);
    }

    [Fact]
    public void MissingValuesOrTooFewPointsGiveNoFit()
    {
        Assert.Null(LifecycleSummary.FitTail([1, 2], 0.0));
        Assert.Null(LifecycleSummary.FitTail([1, 2, null, 4, 5], 0.2));
        Assert.NotNull(LifecycleSummary.FitTail([null, 2, 3, 4, 5], 0.2));   // a missing warm-up value is not used
    }

    // ------------------------------------------------------------------ verdict rule
    static Dictionary<string, LifecycleSummary.Fit?> Fits(double privateSlope, double handleSlope = 0) => new()
    {
        ["private_mb"] = LifecycleSummary.FitTail(Seq(200, i => 50 + privateSlope * i), 0.2),
        ["native_estimate_mb"] = LifecycleSummary.FitTail(Seq(200, i => 40 + privateSlope * i), 0.2),
        ["handles"] = LifecycleSummary.FitTail(Seq(200, i => 500 + handleSlope * i), 0.2),
        ["threads"] = LifecycleSummary.FitTail(Seq(200, _ => 30), 0.2),
        ["gc_heap_size_mb"] = LifecycleSummary.FitTail(Seq(200, _ => 6), 0.2),
    };

    [Fact]
    public void FlatRunIsBounded()
    {
        var (v, r) = LifecycleSummary.Decide(Fits(0.01), LifecycleSummary.DefaultLimits, [], false, 160);
        Assert.Equal("BOUNDED", v);
        Assert.Empty(r);
    }

    [Fact]
    public void TheObservedResidualWouldBeGrowingAndIsNamed()
    {
        var (v, r) = LifecycleSummary.Decide(Fits(0.21), LifecycleSummary.DefaultLimits, [], false, 160);
        Assert.Equal("GROWING", v);
        Assert.Contains(r, x => x.StartsWith("private_mb:"));
        Assert.Contains(r, x => x.StartsWith("native_estimate_mb:"));
        Assert.DoesNotContain(r, x => x.StartsWith("handles:"));
    }

    [Fact]
    public void LimitIsExclusiveAndConfigurable()
    {
        var fits = Fits(0.05);
        var at = new Dictionary<string, double>(LifecycleSummary.DefaultLimits) { ["private_mb"] = fits["private_mb"]!.Slope, ["native_estimate_mb"] = 1 };
        Assert.Equal("GROWING", LifecycleSummary.Decide(fits, at, [], false, 160).verdict);   // slope == limit is not bounded
        var loose = new Dictionary<string, double>(at) { ["private_mb"] = 0.3 };
        Assert.Equal("BOUNDED", LifecycleSummary.Decide(Fits(0.21), loose, [], false, 160).verdict);
    }

    [Fact]
    public void HardFailuresAbortAndShortRunsTakePrecedenceInThatOrder()
    {
        Assert.Equal("FAILED", LifecycleSummary.Decide(Fits(0), LifecycleSummary.DefaultLimits, ["switch 3: slot alive"], true, 0).verdict);
        Assert.Equal("ABORTED", LifecycleSummary.Decide(Fits(0), LifecycleSummary.DefaultLimits, [], true, 160).verdict);
        Assert.Equal("INSUFFICIENT", LifecycleSummary.Decide(Fits(0), LifecycleSummary.DefaultLimits, [], false, 15).verdict);
        Assert.Equal("BOUNDED", LifecycleSummary.Decide(Fits(0), LifecycleSummary.DefaultLimits, [], false, 16).verdict);
    }

    [Fact]
    public void AMissingFitIsNotBounded()
    {
        var f = Fits(0);
        f["handles"] = null;
        var (v, r) = LifecycleSummary.Decide(f, LifecycleSummary.DefaultLimits, [], false, 160);
        Assert.Equal("GROWING", v);
        Assert.Contains("handles: no fit", r);
    }

    [Fact]
    public void SamplesSerialiseToCsvAndJson()
    {
        var s = new SwitchSample();
        s["switch"] = 3; s["to"] = "B"; s["private_mb"] = 41.25; s["alive_mask"] = "0,1"; s["modules"] = null;
        var row = s.CsvRow().Split(',');
        Assert.Equal(SwitchSample.Columns.Length + 1, row.Length);   // the quoted "0,1" adds one split point
        Assert.StartsWith("3,B,", s.CsvRow());
        Assert.Contains("\"0,1\"", s.CsvRow());
        var j = s.Json();
        Assert.Equal(41.25, (double)j["private_mb"]!);
        Assert.Null(j["modules"]);
        Assert.Equal(SwitchSample.Columns.Length, j.Count);
        Assert.Equal(41.25, s.D("private_mb"));
        // diagnosis-only fields outside Columns reach the JSON line (not the CSV), arrays included
        s["zz_diag_mb"] = 1.5; s["c0_invalid"] = new JsonArray("WALK_INCOMPLETE");
        var j2 = s.Json();
        Assert.Equal(SwitchSample.Columns.Length + 2, j2.Count);
        Assert.Equal(1.5, (double)j2["zz_diag_mb"]!);
        Assert.Equal("WALK_INCOMPLETE", (string)j2["c0_invalid"]![0]!);
        Assert.Equal(SwitchSample.Columns.Length + 1, s.CsvRow().Split(',').Length);
        Assert.Null(s.D("to"));
    }

    // ------------------------------------------------------------------ dotnet-counters CSV (format of dotnet-counters 10)
    static readonly string[] CountersLines =
    [
        "Timestamp,Provider,Counter Name,Counter Type,Mean/Increment",
        "12/10/2026 06:25:35,System.Runtime,dotnet.gc.last_collection.heap.size (By)[gc.heap.generation=gen2],Metric,1048576",
        "12/10/2026 06:25:35,System.Runtime,dotnet.gc.last_collection.heap.size (By)[gc.heap.generation=loh],Metric,2097152",
        "12/10/2026 06:25:35,System.Runtime,dotnet.assembly.count ({assembly}),Metric,85",
        "12/10/2026 06:25:36,System.Runtime,dotnet.jit.compiled_methods ({method} / 1 sec),Rate,166",
        "12/10/2026 06:25:37,System.Runtime,dotnet.gc.last_collection.heap.size (By)[gc.heap.generation=gen2],Metric,3145728",
        "12/10/2026 06:25:37,System.Runtime,dotnet.jit.compiled_methods ({method} / 1 sec),Rate,34",
        "12/10/2026 06:25:37,System.Runtime,dotnet.gc.last_collection.heap.fragmentation.size (By)[gc.heap.generation=gen2],Metric,0",
        "garbage line",
        "",
    ];

    [Fact]
    public void CountersCsvParses()
    {
        var rows = CountersCsv.Parse(CountersLines);
        Assert.Equal(7, rows.Count);
        Assert.Equal(new DateTime(2026, 12, 10, 6, 25, 35), rows[0].Time);
        Assert.Equal("dotnet.gc.last_collection.heap.size (By)[gc.heap.generation=gen2]", rows[0].Name);
        Assert.Equal("Rate", rows[3].Type);
        Assert.Equal(166, rows[3].Value);
    }

    [Fact]
    public void CountersJoinTakesTheFirstValueAfterTheSampleAndCumulativeJit()
    {
        var rows = CountersCsv.Parse(CountersLines);
        var a = new SwitchSample(); a["time_local"] = "2026-12-10T06:25:36.400";
        var b = new SwitchSample(); b["time_local"] = "2026-12-10T06:25:40.000";
        var c = new SwitchSample(); c["time_local"] = "2026-12-10T06:25:30.000";
        var none = new SwitchSample();
        CountersCsv.Join([a, b, c, none], rows);
        Assert.Equal(3.0, a["gc_gen2_mb"]);        // first gen2 value at/after 06:25:36 is the 06:25:37 one
        Assert.Equal(2.0, a["gc_loh_mb"]);         // none after: the last before
        Assert.Equal(85.0, a["assemblies"]);
        Assert.Equal(166.0, a["jit_methods"]);     // rates up to and including 06:25:36
        Assert.Equal(3.0, b["gc_gen2_mb"]);
        Assert.Equal(200.0, b["jit_methods"]);
        Assert.Equal(1.0, c["gc_gen2_mb"]);        // within the window after the sample
        Assert.Equal(0.0, c["jit_methods"]);
        Assert.Null(none["gc_gen2_mb"]);
        Assert.Null(a["gc_gen0_mb"]);              // not reported: left empty, never guessed
    }

    [Fact]
    public void CountersExeMustExistWhenNamed()
    {
        var env = Env(Site("v3r2_src", GA, GB));
        env["MIMAMSA_V3R2_COUNTERS_EXE"] = "Z:\\no\\dotnet-counters.exe";
        Assert.Equal("BAD_ARGUMENT", Code(() => Parse(env)));
    }

    [Fact]
    public void FitJsonReportsTheLimitTest()
    {
        var f = LifecycleSummary.FitTail(Seq(50, i => 10 + 0.1 * i), 0.2);
        var j = LifecycleSummary.FitJson(f, 0.05);
        Assert.False((bool)j["within_limit"]!);
        Assert.Equal(0.1, (double)j["slope_per_switch"]!, 6);
        Assert.Null(LifecycleSummary.FitJson(null)["fit"]);
    }
}
