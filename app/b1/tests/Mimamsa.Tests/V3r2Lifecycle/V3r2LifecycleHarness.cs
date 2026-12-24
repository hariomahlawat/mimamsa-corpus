// R2-B7-PREP (owner decision B7, 2026-12-10). Generation-switch lifecycle harness for the exclusive window.
//
// One command (app/b1/bench/local/v3r2_lifecycle.ps1, or `dotnet test --filter FullyQualifiedName=
// Mimamsa.Tests.V3r2Lifecycle.V3r2LifecycleHarness.RunSwitchHarness` with MIMAMSA_V3R2_* set) runs N generation switches
// A->B->A... through the PRODUCTION activation tool against a real Mimamsa.Web process with activation enabled, while
// readers run, and samples after every switch (after a full blocking compacting GC in the web process):
//   - from outside the process: private bytes, working set, paged/virtual size, paged/non-paged pool, handles, threads,
//     loaded modules, and a VirtualQueryEx walk of the address space (committed private / private executable / mapped /
//     image bytes, reserved bytes, private region count) - native memory without any extra tool;
//   - through the existing /api/diag/memory?gc=1 (loopback, Mimamsa:Diagnostics:Enabled; unchanged): GC heap size,
//     committed, fragmented, managed heap, released-slot weak references;
//   - optionally (MIMAMSA_V3R2_COUNTERS_EXE = dotnet-counters, attached from outside): GC size per generation after the
//     last GC, cumulative JIT-compiled methods and loaded assemblies, joined to the samples by time;
//   - released generation's SQLite files still open in the web process (exclusive-open probe, Windows).
// Optionally a full dump at named switches via dotnet-dump, summarised with SOS `maddress -summary` (native-heap diff by
// region type). Outputs: samples.csv, samples.jsonl, summary.json (slopes over the post-warm-up tail and the verdict).
//
// Disabled unless MIMAMSA_V3R2_LIFECYCLE=1, so ordinary test runs never start it. Targets: a COPY of the SYN fixture site
// or of a prepared v3r2_* site, under a v3r2_* root; disposable v3r2_web_* / v3r2_act_* databases created and dropped here.
// Never mimamsa_b1*, never an activation installation, no production activation (development trust, simulation markers).
using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Json;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Tests.Activation;
using Npgsql;
using Xunit.Abstractions;

namespace Mimamsa.Tests.V3r2Lifecycle;

/// Native address-space breakdown of another process (Windows; same user). Null elsewhere or when access is refused.
static class NativeVm
{
    [StructLayout(LayoutKind.Sequential)]
    struct Mbi
    {
        public IntPtr BaseAddress, AllocationBase;
        public uint AllocationProtect;
        public ushort PartitionId;
        public IntPtr RegionSize;
        public uint State, Protect, Type;
    }
    [DllImport("kernel32.dll", SetLastError = true)] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll", SetLastError = true)] static extern UIntPtr VirtualQueryEx(IntPtr h, IntPtr addr, out Mbi mbi, UIntPtr len);
    [StructLayout(LayoutKind.Sequential)]
    struct MemStatus
    {
        public uint Length, MemoryLoad;
        public ulong TotalPhys, AvailPhys, TotalPageFile, AvailPageFile, TotalVirtual, AvailVirtual, AvailExtendedVirtual;
    }
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool GlobalMemoryStatusEx(ref MemStatus s);

    const uint QueryInformation = 0x0400, MemCommit = 0x1000, MemReserve = 0x2000, MemPrivate = 0x20000, MemMapped = 0x40000, MemImage = 0x1000000;

    public sealed record Breakdown(long PrivateCommit, long PrivateExec, long MappedCommit, long MappedExec, long ImageCommit, long Reserved, int PrivateRegions,
                                   long LargestPrivateSpan, long LargestPrivateCommit, long PrivateCommitOutsideLargest,
                                   long LargestPrivateBase, long SecondPrivateSpan, long AdjacentBookkeepingCommit,
                                   bool BookkeepingFound, long WalkEnd, long ImageWritableCommit, long MappedWriteCopyCommit,
                                   IReadOnlyList<(long Base, long End, long Span, long Commit)> TopPrivate, long BookkeepingBase);

    public static Breakdown? Walk(int pid)
    {
        if (!OperatingSystem.IsWindows()) return null;
        var h = OpenProcess(QueryInformation, false, pid);
        if (h == IntPtr.Zero) return null;
        try
        {
            long priv = 0, exec = 0, mapped = 0, mappedExec = 0, image = 0, reserved = 0, imageWritable = 0, mappedWriteCopy = 0; int regions = 0;
            long addr = 0;
            var size = (UIntPtr)Marshal.SizeOf<Mbi>();
            // V3A-16 diagnosis: committed and spanned bytes per private allocation (AllocationBase). The largest private
            // reservation is the GC's region range (verified against eeheap on the corpus dumps), so commit inside it is
            // GC-owned even where GCMemoryInfo.TotalCommittedBytes does not count it (bookkeeping, regions awaiting decommit)
            var perAlloc = new Dictionary<long, (long Commit, long Span)>();
            var allocEnd = new Dictionary<long, long>();   // highest end address seen per allocation
            while (VirtualQueryEx(h, (IntPtr)addr, out var m, size) != UIntPtr.Zero)
            {
                long len = (long)m.RegionSize;
                if (m.Type == MemPrivate && (m.State == MemCommit || m.State == MemReserve))
                {
                    perAlloc.TryGetValue((long)m.AllocationBase, out var pa);
                    perAlloc[(long)m.AllocationBase] = (pa.Commit + (m.State == MemCommit ? len : 0), pa.Span + len);
                    allocEnd[(long)m.AllocationBase] = Math.Max(allocEnd.GetValueOrDefault((long)m.AllocationBase), (long)m.BaseAddress + len);
                }
                if (m.State == MemCommit)
                {
                    switch (m.Type)
                    {
                        case MemPrivate:
                            priv += len; regions++;
                            if ((m.Protect & 0xF0) != 0) exec += len;   // PAGE_EXECUTE*
                            break;
                        case MemMapped:
                            // .NET W^X double-maps JIT code and stubs: executable code is MEM_MAPPED, not MEM_PRIVATE
                            mapped += len;
                            if ((m.Protect & 0xF0) != 0) mappedExec += len;
                            if ((m.Protect & 0x88) != 0) mappedWriteCopy += len;   // WRITECOPY, EXECUTE_WRITECOPY
                            break;
                        case MemImage:
                            image += len;
                            if ((m.Protect & 0xCC) != 0) imageWritable += len;   // READWRITE, WRITECOPY, EXECUTE_READWRITE, EXECUTE_WRITECOPY
                            break;
                    }
                }
                else if (m.State == MemReserve) reserved += len;
                long next = (long)m.BaseAddress + len;
                if (len <= 0 || next <= addr) break;
                addr = next;
            }
            var ranked = perAlloc.OrderByDescending(kv => kv.Value.Span).Take(2).ToList();
            var largest = ranked.Count > 0 ? ranked[0].Value : default;
            // Fable review 2026-12-14: the GC's bookkeeping (mark array, card and brick tables) is a separate private
            // allocation starting exactly at the end of the regions range (verified on the corpus dumps); it is GC-owned
            // C1 finding (fixture, 2026-12-14): the bookkeeping allocation is not always adjacent (it preceded the range at
            // fixture scale), so it is identified by size: its span is a fixed fraction of the range it describes (0.907%
            // on both the corpus dumps and the fixture). Exactly one private allocation in [0.85%, 0.95%] of the range
            // span must match; none or several makes the sample invalid (BookkeepingFound false) and counts nothing
            long bookkeeping = 0, bookkeepingBase = 0; bool bookkeepingFound = false;
            if (ranked.Count > 0)
            {
                long gcSpan = ranked[0].Value.Span, gcBase = ranked[0].Key;
                var cands = perAlloc.Where(kv => kv.Key != gcBase && kv.Value.Span >= gcSpan * 0.0085 && kv.Value.Span <= gcSpan * 0.0095).ToList();
                if (cands.Count == 1) { bookkeeping = cands[0].Value.Commit; bookkeepingBase = cands[0].Key; bookkeepingFound = true; }
            }
            // identification checks for review: the base must stay constant across a run, and the margin to the next
            // private reservation shows how unambiguous the choice was
            return new Breakdown(priv, exec, mapped, mappedExec, image, reserved, regions, largest.Span, largest.Commit, priv - largest.Commit - bookkeeping,
                                 ranked.Count > 0 ? ranked[0].Key : 0, ranked.Count > 1 ? ranked[1].Value.Span : 0, bookkeeping,
                                 bookkeepingFound, addr, imageWritable, mappedWriteCopy,
                                 perAlloc.OrderByDescending(kv => kv.Value.Span).Take(6).Select(kv => (kv.Key, allocEnd[kv.Key], kv.Value.Span, kv.Value.Commit)).ToList(), bookkeepingBase);
        }
        finally { CloseHandle(h); }
    }

    /// Available physical memory in MiB (Windows), or null.
    public static double? FreeRamMiB()
    {
        if (!OperatingSystem.IsWindows()) return null;
        var s = new MemStatus { Length = (uint)Marshal.SizeOf<MemStatus>() };
        return GlobalMemoryStatusEx(ref s) ? Math.Round(s.AvailPhys / 1048576.0, 0) : null;
    }
}

public class V3r2LifecycleHarness(ITestOutputHelper output)
{
    const string ActEnv = "V3R2_LIFE_ACTIVATION_DSN";   // the tool reads its connection string from this variable (never argv)
    static string Config => new DirectoryInfo(AppContext.BaseDirectory).Parent!.Name;   // bin/<Config>/net10.0
    static string RepoRoot => Path.GetFullPath(TestDirs.RepoFile("."));

    sealed class Pg(HarnessOptions o)
    {
        string AdminDsn(string db) => new NpgsqlConnectionStringBuilder(o.AdminDsn) { Database = db, MaxPoolSize = 2 }.ConnectionString;
        public string OwnerDsn(string db) => new NpgsqlConnectionStringBuilder(o.OwnerDsn) { Database = HarnessGuard.Name("database", db), MaxPoolSize = 10 }.ConnectionString;
        async Task Exec(string sql)
        {
            await using var c = new NpgsqlConnection(AdminDsn("postgres"));
            await c.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, c);
            await cmd.ExecuteNonQueryAsync();
        }
        public async Task CreateAsync(string db)
        {
            HarnessGuard.Name("database", db);
            var owner = new NpgsqlConnectionStringBuilder(o.OwnerDsn).Username!;
            await Exec($"CREATE DATABASE \"{db}\" OWNER \"{owner}\"");
        }
        public async Task DropAsync(string db)
        {
            HarnessGuard.Name("database", db);
            NpgsqlConnection.ClearAllPools();
            await Exec($"DROP DATABASE IF EXISTS \"{db}\" WITH (FORCE)");
        }
    }

    /// One disposable activation-enabled installation on a copy of the source site (same set-up as the V3A lifecycle
    /// fixture, with v3r2_* names and a configurable generation pair).
    sealed class Install : IAsyncDisposable
    {
        public readonly string R = Convert.ToHexString(RandomNumberGenerator.GetBytes(4)).ToLowerInvariant();
        readonly HarnessOptions _o;
        readonly Pg _pg;
        public string WebDb => HarnessGuard.DbName("web", R);
        public string ActDb => HarnessGuard.DbName("act", R);
        public string Site => Path.Combine(_o.Root, HarnessGuard.Name("site directory", "v3r2_site_" + R));
        public string Work => Path.Combine(_o.Root, HarnessGuard.Name("work directory", "v3r2_work_" + R));
        public string TextDir => Path.Combine(Work, "text");
        /// C2 positive control: the harness writes the switch number here; the test-only hook acknowledges in LeakCtl + ".ack"
        public string LeakCtl => Path.Combine(Work, "leakctl");
        public string IndexDir => Path.Combine(Work, "index");
        public string Pipe => "mimamsa-v3r2-life-" + R;
        public Cp1Web? Web;
        Dictionary<string, string> _webEnv = new();
        bool _dbs;

        Install(HarnessOptions o) { _o = o; _pg = new Pg(o); }

        public static async Task<Install> CreateAsync(HarnessOptions o)
        {
            var i = new Install(o);
            try { return await i.SetUpAsync(); }
            catch { await i.DisposeAsync(); throw; }
        }

        async Task<Install> SetUpAsync()
        {
            var i = this;
            var o = _o;
            i._dbs = true;   // dropped on dispose even if only one was created (DROP ... IF EXISTS)
            await i._pg.CreateAsync(i.WebDb);
            await i._pg.CreateAsync(i.ActDb);
            CopyTree(o.SiteSource, i.Site);
            Directory.CreateDirectory(i.Work);
            var layout = new SiteLayout(i.Site);
            Directory.CreateDirectory(layout.StateDir);
            File.WriteAllText(Path.Combine(layout.StateDir, StagingMarker.SimulationFlag), "R2-B7 lifecycle harness (simulation-unbound staging markers)");
            var cat = new GenerationCatalog(layout);
            cat.StageGeneration(o.GenA, 0, lexicalOnly: true);
            cat.StageGeneration(o.GenB, 0, lexicalOnly: true);
            var key = new DevRegisterKey();
            Directory.CreateDirectory(Path.GetDirectoryName(layout.TrustListPath)!);
            File.WriteAllBytes(layout.TrustListPath, DevRegisterKey.TrustList((key, ["register"], false)));
            Directory.CreateDirectory(layout.ExclusionsDir);
            var store = new DevExclusionStore(layout.ExclusionsDir, key);
            layout.Initialise(o.GenA, null, store.Append([]));
            new FileActivationDatabase(layout.FileDbPath).Initialise(o.GenA);
            Directory.CreateDirectory(Path.GetDirectoryName(layout.ChannelKeyPath)!);
            File.WriteAllBytes(layout.ChannelKeyPath, RandomNumberGenerator.GetBytes(32)); if (!File.Exists(Mimamsa.Core.Activation.SiteKind.PathOf(layout))) File.WriteAllText(Mimamsa.Core.Activation.SiteKind.PathOf(layout), "development\n");   // as an installer leaves it
            i._webEnv = new Dictionary<string, string>
            {
                ["Mimamsa__Site"] = i.Site, ["Mimamsa__Db"] = i._pg.OwnerDsn(i.WebDb), ["Mimamsa__Test__Enabled"] = "true",
                ["Mimamsa__Test__Users__0"] = "reader:User:reader-password-1",
                ["Mimamsa__RestrictedRegister"] = ServiceFixture.RegisterPath, ["Mimamsa__Login__ThrottlePerSource"] = "1000",
                ["Mimamsa__Activation__Enabled"] = "true", ["Mimamsa__Activation__DevelopmentTrust"] = "true",
                // R1 profile: the switch harness exercises the separately qualified (unqualified today) capability; the
                // soak mode measures the default restricted product configuration
                ["Mimamsa__Activation__RepeatedLiveSwitching"] = o.Soak ? "RESTRICTED" : "UNQUALIFIED_ENABLED",
                ["Mimamsa__Activation__Pipe"] = i.Pipe, ["Mimamsa__Activation__KeyFile"] = layout.ChannelKeyPath,
                ["Mimamsa__Text__Store"] = "disk", ["Mimamsa__Text__Dir"] = i.TextDir,
                ["Mimamsa__Search__Engine"] = "disk", ["Mimamsa__Search__IndexDir"] = i.IndexDir,
                ["Mimamsa__Diagnostics__Enabled"] = "true",
            };
            if (o.LeakKiBPerSwitch > 0)
            {
                // C2 positive control (owner-authorised, fixture only; refused at corpus scale by HarnessGuard): a test-only
                // startup hook in the WEB process only, never in the product build or any release candidate
                i._webEnv["DOTNET_STARTUP_HOOKS"] = o.LeakHook!;
                i._webEnv["MIMAMSA_V3R2_LEAKCTL"] = i.LeakCtl;
                i._webEnv["MIMAMSA_V3R2_LEAK_KIB"] = o.LeakKiBPerSwitch.ToString(CultureInfo.InvariantCulture);
                i._webEnv["MIMAMSA_V3R2_LEAK_BLOCK_KIB"] = o.LeakBlockKiB.ToString(CultureInfo.InvariantCulture);
            }
            return i;
        }

        static void CopyTree(string src, string dst)
        {
            if (Directory.Exists(dst)) throw new HarnessRefused("BAD_ARGUMENT", "site copy target already exists");
            foreach (var f in Directory.EnumerateFiles(src, "*", SearchOption.AllDirectories))
            {
                var t = Path.Combine(dst, Path.GetRelativePath(src, f));
                Directory.CreateDirectory(Path.GetDirectoryName(t)!);
                File.Copy(f, t);
                File.SetAttributes(t, FileAttributes.Normal);
            }
        }

        public async Task<Cp1Web> StartWebAsync() => Web = await Cp1Web.StartAsync(_webEnv, _o.HealthTimeout);

        public (int code, JsonObject? json, string err) Tool(string cmd, params string[] extra)
        {
            var env = new Dictionary<string, string> { [ActEnv] = _pg.OwnerDsn(ActDb) };
            using var p = Proc.Start(Proc.ToolDll, [cmd, "--site", Site, "--pipe", Pipe, "--writer", "v3r2-switcher", "--development",
                                                    "--channel-timeout", _o.ChannelTimeoutSeconds, "--pg-env", ActEnv, .. extra], env);
            int code = p.Exit(_o.ToolExitSeconds);
            var last = p.All.LastOrDefault(l => l.StartsWith('{'));
            return (code, last is null ? null : JsonNode.Parse(last)!.AsObject(), p.Err.ToString());
        }

        public async ValueTask DisposeAsync()
        {
            if (Web is not null) await Web.DisposeAsync();
            NpgsqlConnection.ClearAllPools();
            if (_dbs)
                foreach (var db in new[] { WebDb, ActDb })
                    try { await _pg.DropAsync(db); } catch (Exception e) { Console.Error.WriteLine("v3r2 cleanup: " + e.GetType().Name); }
            TestDirs.Delete(Site);
            TestDirs.Delete(Work);
        }
    }

    static string Gen(HttpResponseMessage r) => r.Headers.TryGetValues("X-Mimamsa-Generation", out var v) ? v.Single() : "";

    /// C2 positive control: ask the test-only hook to bring its retained total to k x KiB, then wait (at most 30 s) for
    /// its acknowledgement, so the sample after switch k includes exactly k steps of injected native memory.
    static async Task<bool> LeakStepAsync(Install inst, int k)
    {
        string ctl = inst.LeakCtl, ack = ctl + ".ack", tmp = ctl + ".tmp";
        for (int a = 0; ; a++)
        {
            try { File.WriteAllText(tmp, k.ToString(CultureInfo.InvariantCulture)); File.Move(tmp, ctl, overwrite: true); break; }
            catch (Exception e) when (a < 200 && e is IOException or UnauthorizedAccessException) { await Task.Delay(10); }
        }
        for (int w = 0; w < 600; w++)
        {
            try
            {
                if (File.Exists(ack))
                {
                    // read with delete sharing so the hook can replace the file meanwhile
                    using var f = new FileStream(ack, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                    if (new StreamReader(f).ReadToEnd().Trim() == k.ToString(CultureInfo.InvariantCulture)) return true;
                }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            await Task.Delay(50);
        }
        return false;
    }

    static async Task<(bool ok, string last)> ServesAsync(HttpClient c, string gen, int seconds)
    {
        string last = "";
        for (var until = DateTime.UtcNow.AddSeconds(seconds); DateTime.UtcNow < until; await Task.Delay(100))
        {
            try
            {
                var r = await c.GetAsync("/api/session");
                last = $"{(int)r.StatusCode} {Gen(r)}";
                if (r.StatusCode == HttpStatusCode.OK && Gen(r) == gen) return (true, last);
            }
            catch (HttpRequestException e) { last = e.GetType().Name; }
        }
        return (false, last);
    }

    /// SQLite files of `gen` (derived text/index stores and the site generation) that cannot be opened exclusively, i.e.
    /// still open in the web process. Windows only.
    static (int files, int locked) OpenHandlesOn(Install inst, string gen)
    {
        if (!OperatingSystem.IsWindows()) return (0, 0);
        var dirs = new[] { inst.TextDir, inst.IndexDir, Path.Combine(inst.Site, "generations", gen) }.Where(Directory.Exists);
        var files = dirs.SelectMany(d => Directory.EnumerateFiles(d, "*", SearchOption.AllDirectories))
            .Where(f => (f.Contains(gen, StringComparison.Ordinal)) && (f.EndsWith(".sqlite", StringComparison.Ordinal) || f.EndsWith(".db", StringComparison.Ordinal)))
            .Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        int locked = 0;
        foreach (var f in files)
        {
            try { using var fs = new FileStream(f, FileMode.Open, FileAccess.ReadWrite, FileShare.None); }
            catch (IOException) { locked++; }
        }
        return (files.Count, locked);
    }

    static double Mb(long b) => Math.Round(b / 1048576.0, 2);
    static double? Num(JsonNode? n) => n is JsonValue v && v.TryGetValue<double>(out var d) ? d : null;

    static SwitchSample Sample(int sw, string to, long elapsedMs, long switchMs, Process proc, JsonObject d, Install inst, string? releasedGen)
    {
        var s = new SwitchSample();
        proc.Refresh();
        s["switch"] = sw; s["to"] = to; s["time_local"] = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss.fff", CultureInfo.InvariantCulture); s["elapsed_s"] = Math.Round(elapsedMs / 1000.0, 1); s["switch_ms"] = switchMs;
        s["free_ram_mib"] = NativeVm.FreeRamMiB();
        s["private_mb"] = Mb(proc.PrivateMemorySize64); s["working_set_mb"] = Mb(proc.WorkingSet64);
        s["paged_mb"] = Mb(proc.PagedMemorySize64); s["virtual_mb"] = Mb(proc.VirtualMemorySize64);
        s["paged_pool_kb"] = Math.Round(proc.PagedSystemMemorySize64 / 1024.0, 1); s["nonpaged_pool_kb"] = Math.Round(proc.NonpagedSystemMemorySize64 / 1024.0, 1);
        s["handles"] = proc.HandleCount; s["threads"] = proc.Threads.Count;
        try { s["modules"] = proc.Modules.Count; } catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException) { s["modules"] = null; }
        // Fable review 2026-12-14: private_mb exceeds the walk's MEM_PRIVATE commit by 38-102 MiB. Bracket the walk with
        // private-byte readings so timing (commit changing during/around the walk) can be told apart from definition
        proc.Refresh(); long walkBefore = proc.PrivateMemorySize64;
        var vmWalk = NativeVm.Walk(proc.Id);
        proc.Refresh(); long walkAfter = proc.PrivateMemorySize64;
        s["private_mb_walk_before"] = Mb(walkBefore); s["private_mb_walk_after"] = Mb(walkAfter);
        if (vmWalk is { } vm)
        {
            s["vm_private_commit_mb"] = Mb(vm.PrivateCommit); s["vm_private_exec_mb"] = Mb(vm.PrivateExec); s["vm_mapped_commit_mb"] = Mb(vm.MappedCommit); s["vm_mapped_exec_mb"] = Mb(vm.MappedExec);
            s["vm_image_commit_mb"] = Mb(vm.ImageCommit); s["vm_reserved_mb"] = Mb(vm.Reserved); s["vm_private_regions"] = vm.PrivateRegions;
            // diagnosis only (no limit, no verdict input): GC-reservation commit and private commit outside it
            s["vm_gc_reservation_span_mb"] = Mb(vm.LargestPrivateSpan); s["vm_gc_reservation_commit_mb"] = Mb(vm.LargestPrivateCommit);
            s["vm_private_commit_outside_gc_mb"] = Mb(vm.PrivateCommitOutsideLargest);
            s["vm_gc_reservation_base"] = $"0x{vm.LargestPrivateBase:x}"; s["vm_second_private_span_mb"] = Mb(vm.SecondPrivateSpan);
            s["vm_gc_bookkeeping_commit_mb"] = Mb(vm.AdjacentBookkeepingCommit);   // excluded from outside_gc
            // calibration diagnosis: the six largest private allocations (base, end, span, commit) to locate GC bookkeeping
            s["vm_private_top"] = new JsonArray(vm.TopPrivate.Select(t => (JsonNode?)new JsonObject { ["base"] = $"0x{t.Base:x}", ["end"] = $"0x{t.End:x}", ["span_mb"] = Mb(t.Span), ["commit_mb"] = Mb(t.Commit) }).ToArray());
            s["vm_image_writable_mb"] = Mb(vm.ImageWritableCommit); s["vm_mapped_writecopy_mb"] = Mb(vm.MappedWriteCopyCommit);
            // C0 (owner-authorised calibration, 2026-12-14): per-sample validity of the candidate metric. Recorded, never
            // dropped; the run summary counts invalid samples (and checks the base is constant across the run)
            var invalid = new JsonArray();
            if (vm.WalkEnd < 0x7FFFFFFE0000L) invalid.Add("WALK_INCOMPLETE");
            if (!vm.BookkeepingFound) invalid.Add("GC_BOOKKEEPING_NOT_UNIQUELY_IDENTIFIED");
            s["vm_gc_bookkeeping_base"] = $"0x{vm.BookkeepingBase:x}";
            if (vm.LargestPrivateSpan < 4 * vm.SecondPrivateSpan) invalid.Add("GC_RESERVATION_MARGIN_UNDER_4X");
            s["c0_invalid"] = invalid;
        }
        else
        {
            s["c0_invalid"] = new JsonArray("WALK_UNAVAILABLE");
        }
        // in-process private bytes from the same diagnostic response as gc_committed_mb (no timing skew)
        s["private_mb_inprocess"] = Num(d["private_mb"]);
        s["gc_heap_size_mb"] = Num(d["gc_heap_size_mb"]); s["gc_committed_mb"] = Num(d["gc_committed_mb"]);
        s["gc_fragmented_mb"] = Num(d["gc_fragmented_mb"]); s["managed_heap_mb"] = Num(d["managed_heap_mb"]);
        if (s.D("private_mb") is { } pm && s.D("gc_committed_mb") is { } gcm) s["native_estimate_mb"] = Math.Round(pm - gcm, 2);
        s["gc_server"] = d["gc_server"] is JsonValue gs && gs.TryGetValue<bool>(out var gsv) ? gsv : null;
        s["gc_count_gen2"] = Num(d["gc_count_gen2"]); s["cpu_s"] = Num(d["cpu_s"]);
        if (d["released_slots"] is JsonObject rel)
        {
            s["releases_total"] = Num(rel["releases_total"]); s["slots_alive"] = Num(rel["slots_alive"]);
            s["payloads_alive"] = Num(rel["payloads_alive"]); s["services_alive"] = Num(rel["services_alive"]);
            s["alive_mask"] = (string?)rel["alive_mask"];
        }
        if (releasedGen is not null)
        {
            var (files, locked) = OpenHandlesOn(inst, releasedGen);
            s["released_gen_files"] = files; s["released_gen_files_locked"] = locked;
        }
        return s;
    }

    /// Optional native-heap snapshot: a full dump with dotnet-dump and its SOS `maddress -summary` (region types and
    /// sizes, managed-aware). The dump is deleted after the summary unless MIMAMSA_V3R2_KEEP_DUMPS=1.
    JsonObject Dump(HarnessOptions o, Process proc, int sw)
    {
        var res = new JsonObject { ["switch"] = sw };
        proc.Refresh();
        var drive = new DriveInfo(Path.GetPathRoot(o.Out)!);
        long need = proc.PrivateMemorySize64 + proc.WorkingSet64 + (10L << 30);
        if (drive.AvailableFreeSpace < need) { res["skipped"] = $"free disk {Mb(drive.AvailableFreeSpace)} MiB < needed {Mb(need)} MiB"; return res; }
        var dmp = Path.Combine(o.Out, $"web_{Config}_s{sw:D4}.dmp");
        var txt = Path.Combine(o.Out, $"maddress_{Config}_s{sw:D4}.txt");
        int Run(string args, string? capture)
        {
            var psi = new ProcessStartInfo(o.DumpExe!, args) { UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true };
            using var p = Process.Start(psi)!;
            var so = p.StandardOutput.ReadToEndAsync();
            var se = p.StandardError.ReadToEndAsync();
            if (!p.WaitForExit(1_800_000)) { try { p.Kill(true); } catch { } return -1; }
            if (capture is not null) File.WriteAllText(capture, so.Result + se.Result);
            return p.ExitCode;
        }
        var sw0 = Stopwatch.StartNew();
        res["collect_exit"] = Run($"collect -p {proc.Id} --type Full -o \"{dmp}\"", null);
        res["collect_ms"] = sw0.ElapsedMilliseconds;
        if (File.Exists(dmp))
        {
            res["dump_mb"] = Mb(new FileInfo(dmp).Length);
            res["analyze_exit"] = Run($"analyze \"{dmp}\" -c \"maddress -summary\" -c exit", txt);
            res["summary_file"] = Path.GetFileName(txt);
            if (!o.KeepDumps) { try { File.Delete(dmp); } catch (IOException) { } res["dump_kept"] = false; }
            else res["dump_kept"] = true;
        }
        output.WriteLine($"dump at switch {sw}: {res.ToJsonString()}");
        return res;
    }

    [Fact]
    public async Task RunSwitchHarness()
    {
        var o = HarnessGuard.Parse(Environment.GetEnvironmentVariable, RepoRoot);
        if (o is null) return;   // only the v3r2_lifecycle.ps1 runner (MIMAMSA_V3R2_LIFECYCLE=1) runs the harness
        if (NativeVm.FreeRamMiB() is { } free0 && free0 < o.MinFreeRamMiB)
            throw new HarnessRefused("LOW_RAM", $"free RAM {free0} MiB < floor {o.MinFreeRamMiB} MiB; not started");
        Directory.CreateDirectory(o.Root);
        Directory.CreateDirectory(o.Out);
        string tag = $"{Config}_{o.Scale}_N{o.Switches}";
        string csvPath = Path.Combine(o.Out, $"samples_{tag}.csv"), jsonlPath = Path.Combine(o.Out, $"samples_{tag}.jsonl"), sumPath = Path.Combine(o.Out, $"summary_{tag}.json");
        File.WriteAllText(csvPath, SwitchSample.CsvHeader() + "\n");
        File.WriteAllText(jsonlPath, "");
        var samples = new List<SwitchSample>();
        var hard = new List<string>();
        var dumps = new JsonArray();
        bool aborted = false;
        string? abortReason = null;
        var summary = new JsonObject
        {
            ["record_kind"] = "v3r2_lifecycle_switch_harness",
            ["acceptance_level"] = o.Corpus
                ? "CORPUS-SCALE (exclusive window): copy of a prepared v3r2_* site, development trust, disposable v3r2_* databases; not a production activation"
                : "FIXTURE (SG-5): copy of the SYN fixture site, development trust, disposable v3r2_* databases; no claim about corpus scale",
            ["mode"] = o.Soak ? "SOAK (R1 evidence P1): no generation switch; samples every soak_interval_s; slope fields are per SAMPLE, not the per-switch predicate; web host on the default RESTRICTED profile" : "SWITCH (web host opted in to UNQUALIFIED_ENABLED repeated live switching)",
            ["soak_interval_s"] = o.SoakIntervalSeconds,
            ["config"] = Config, ["scale"] = o.Scale, ["switches_requested"] = o.Switches, ["readers"] = o.Readers,
            ["generation_a"] = o.GenA, ["generation_b"] = o.GenB, ["warmup_fraction"] = o.WarmupFraction,
            ["min_free_ram_mib"] = o.MinFreeRamMiB, ["host_logical_cpus"] = Environment.ProcessorCount,
            ["os"] = RuntimeInformation.OSDescription, ["runtime"] = RuntimeInformation.FrameworkDescription,
        };
        void Flush(SwitchSample s)
        {
            samples.Add(s);
            File.AppendAllText(csvPath, s.CsvRow() + "\n");
            File.AppendAllText(jsonlPath, s.Json().ToJsonString() + "\n");
        }
        var wall = Stopwatch.StartNew();
        var inst = await Install.CreateAsync(o);
        var stop = new CancellationTokenSource();
        long ok = 0, notServing = 0, other = 0, mixed = 0;
        List<Task> readers = [];
        // reader request latency (ms), drained into each switch's sample; all values kept for the run percentiles
        var latInterval = new System.Collections.Concurrent.ConcurrentQueue<double>();
        var latAll = new List<double>();
        static double? Pct(List<double> v, double q) => v.Count == 0 ? null : Math.Round(v.OrderBy(x => x).ElementAt(Math.Min(v.Count - 1, (int)Math.Ceiling(q * v.Count) - 1)), 2);
        void DrainLatency(SwitchSample s)
        {
            var v = new List<double>();
            while (latInterval.TryDequeue(out var x)) v.Add(x);
            latAll.AddRange(v);
            s["reader_n"] = v.Count; s["reader_p50_ms"] = Pct(v, 0.50); s["reader_p95_ms"] = Pct(v, 0.95); s["reader_p99_ms"] = Pct(v, 0.99);
        }
        Process? counters = null;
        string countersPath = Path.Combine(o.Out, $"counters_{tag}.csv");
        try
        {
            var web = await inst.StartWebAsync();
            summary["startup_s"] = Math.Round(wall.ElapsedMilliseconds / 1000.0, 1);
            var proc = web.Process!;
            if (o.CountersExe is not null)
            {
                // attached from outside; it ends by itself when the web process exits (after the last sample)
                var cpsi = new ProcessStartInfo(o.CountersExe, $"collect -p {proc.Id} --counters System.Runtime --format csv -o \"{countersPath}\" --refresh-interval 1")
                    { UseShellExecute = false, RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true };
                counters = Process.Start(cpsi)!;
                counters.OutputDataReceived += (_, _) => { };
                counters.ErrorDataReceived += (_, _) => { };
                counters.BeginOutputReadLine(); counters.BeginErrorReadLine();
                await Task.Delay(2000);
            }
            using var rc = await web.LoginAsync("reader");
            using var dc = new HttpClient { BaseAddress = new Uri(web.Base), Timeout = TimeSpan.FromMinutes(5) };
            JsonObject Diag() => JsonNode.Parse(dc.GetStringAsync("/api/diag/memory?gc=1").GetAwaiter().GetResult())!.AsObject();
            readers = Enumerable.Range(0, o.Readers).Select(k => Task.Run(async () =>
            {
                var urls = new[] { "/api/search?q=decision", "/api/library", "/api/session", "/api/statutes" };
                int i = k;
                while (!stop.IsCancellationRequested)
                {
                    try
                    {
                        long q0 = Stopwatch.GetTimestamp();
                        using var r = await rc.GetAsync(urls[i++ % urls.Length]);
                        latInterval.Enqueue(Stopwatch.GetElapsedTime(q0).TotalMilliseconds);
                        if (r.StatusCode == HttpStatusCode.OK) { Interlocked.Increment(ref ok); var g = Gen(r); if (g != o.GenA && g != o.GenB) Interlocked.Increment(ref mixed); }
                        else if (r.StatusCode == HttpStatusCode.ServiceUnavailable) Interlocked.Increment(ref notServing);
                        else Interlocked.Increment(ref other);
                    }
                    catch (HttpRequestException) { if (!stop.IsCancellationRequested) Interlocked.Increment(ref other); }
                    catch (TaskCanceledException) { if (!stop.IsCancellationRequested) Interlocked.Increment(ref other); }
                    catch (ObjectDisposedException) { return; }
                    await Task.Delay(10);
                }
            })).ToList();

            var sv0 = await ServesAsync(rc, o.GenA, o.ServeSeconds);
            if (!sv0.ok) throw new InvalidOperationException("web does not serve generation A at start: " + sv0.last);
            var sw = Stopwatch.StartNew();
            var s0 = Sample(0, "A", wall.ElapsedMilliseconds, 0, proc, Diag(), inst, null);
            s0["diag_calls"] = 1; DrainLatency(s0);
            Flush(s0);
            if (o.DumpAt.Contains(0)) dumps.Add(Dump(o, proc, 0));
            for (int i = 1; i <= o.Switches; i++)
            {
                if (NativeVm.FreeRamMiB() is { } fr && fr < o.MinFreeRamMiB)
                {
                    aborted = true; abortReason = $"free RAM {fr} MiB < floor {o.MinFreeRamMiB} MiB before switch {i}";
                    break;
                }
                if (o.Soak)
                {
                    // R1 P1: no switch. Wait one interval while the readers serve generation A, then sample.
                    await Task.Delay(TimeSpan.FromSeconds(o.SoakIntervalSeconds));
                    var ds = Diag();
                    var ss = Sample(i, "A", wall.ElapsedMilliseconds, 0, proc, ds, inst, null);
                    ss["diag_calls"] = 1; DrainLatency(ss);
                    Flush(ss);
                    if (o.DumpAt.Contains(i)) dumps.Add(Dump(o, proc, i));
                    if (i % 10 == 0 || i == o.Switches)
                        output.WriteLine(string.Create(CultureInfo.InvariantCulture, $"soak sample {i}/{o.Switches}: private {ss["private_mb"]} MiB, gc heap {ss["gc_heap_size_mb"]} MiB, handles {ss["handles"]}, elapsed {ss["elapsed_s"]} s"));
                    continue;
                }
                bool toB = i % 2 == 1;
                string to = toB ? o.GenB : o.GenA, from = toB ? o.GenA : o.GenB;
                var t0 = sw.ElapsedMilliseconds;
                var (code, j, err) = inst.Tool(toB ? "activate" : "rollback", "--to", to);
                if (code != 0 || j is null || j["ok"]?.GetValue<bool>() != true)
                {
                    hard.Add($"switch {i}: tool exit {code}: {(j?.ToJsonString() ?? err[..Math.Min(err.Length, 400)])}");
                    break;
                }
                var sv = await ServesAsync(rc, to, o.ServeSeconds);
                if (!sv.ok) { hard.Add($"switch {i}: web does not serve the target ({sv.last})"); break; }
                if (o.LeakKiBPerSwitch > 0 && !await LeakStepAsync(inst, i)) { hard.Add($"switch {i}: test-only leak injector did not acknowledge"); break; }
                long switchMs = sw.ElapsedMilliseconds - t0;
                // the previous slot is released when its last request lease goes (readers are short)
                var d = Diag();
                int diagCalls = 1;
                for (int w = 0; w < 200 && (Num(d["released_slots"]?["releases_total"]) ?? 0) < i; w++) { await Task.Delay(50); d = Diag(); diagCalls++; }
                var s = Sample(i, toB ? "B" : "A", wall.ElapsedMilliseconds, switchMs, proc, d, inst, from);
                s["diag_calls"] = diagCalls; DrainLatency(s);
                Flush(s);
                if ((s.D("releases_total") ?? 0) < i) hard.Add($"switch {i}: only {s["releases_total"]} releases");
                double alive = (s.D("slots_alive") ?? 0) + (s.D("payloads_alive") ?? 0) + (s.D("services_alive") ?? 0);
                if (alive > 0) hard.Add($"switch {i}: released slot/generation/services still reachable (mask {s["alive_mask"]})");
                if (OperatingSystem.IsWindows() && (s.D("released_gen_files_locked") ?? 0) > 0) hard.Add($"switch {i}: {s["released_gen_files_locked"]} released-generation files still open");
                if (o.DumpAt.Contains(i)) dumps.Add(Dump(o, proc, i));
                if (i % 10 == 0 || i == o.Switches)
                    output.WriteLine(string.Create(CultureInfo.InvariantCulture, $"switch {i}/{o.Switches}: private {s["private_mb"]} MiB, gc heap {s["gc_heap_size_mb"]} MiB, handles {s["handles"]}, elapsed {s["elapsed_s"]} s"));
            }
            stop.Cancel();
            await Task.WhenAll(readers);   // before the clients are disposed
        }
        catch (Exception e) when (e is not HarnessRefused)
        {
            aborted = true; abortReason = e.GetType().Name + ": " + e.Message[..Math.Min(e.Message.Length, 600)];
        }
        finally
        {
            stop.Cancel();
            try { await Task.WhenAll(readers); } catch { }
            await inst.DisposeAsync();   // stops the web process, drops the v3r2_* databases, deletes the site copy
            if (counters is not null)
            {
                if (!counters.WaitForExit(30_000)) { try { counters.Kill(true); } catch { } }
                counters.Dispose();
            }
        }
        var countersInfo = new JsonObject { ["enabled"] = o.CountersExe is not null };
        if (o.CountersExe is not null && File.Exists(countersPath))
        {
            var rows = CountersCsv.Parse(File.ReadLines(countersPath));
            CountersCsv.Join(samples, rows);
            countersInfo["rows"] = rows.Count;
            countersInfo["file"] = Path.GetFileName(countersPath);
            countersInfo["samples_joined"] = samples.Count(s => s["gc_gen2_mb"] is not null);
            // rewrite the per-switch files with the joined counter columns
            File.WriteAllLines(csvPath, [SwitchSample.CsvHeader(), .. samples.Select(s => s.CsvRow())]);
            File.WriteAllLines(jsonlPath, samples.Select(s => s.Json().ToJsonString()));
        }
        summary["counters"] = countersInfo;
        if (other > 0) hard.Add($"readers: {other} unexpected statuses or transport errors");
        if (mixed > 0) hard.Add($"readers: {mixed} responses with an unknown generation header");

        // ----- summary: slopes over the switches after the warm-up (baseline switch 0 excluded)
        var after = samples.Where(s => (s.D("switch") ?? 0) >= 1).ToList();
        int completed = after.Count;
        if (!aborted && completed < o.Switches && hard.Count == 0) { aborted = true; abortReason ??= "fewer switches completed than requested"; }
        int tail = completed - LifecycleSummary.WarmupSkip(completed, o.WarmupFraction);
        var fits = new Dictionary<string, LifecycleSummary.Fit?>(StringComparer.Ordinal);
        var slopes = new JsonObject();
        foreach (var k in o.SlopeLimits.Keys.Concat(LifecycleSummary.Reported))
        {
            var f = LifecycleSummary.FitTail(after.Select(s => s.D(k)).ToList(), o.WarmupFraction);
            fits[k] = f;
            slopes[k] = LifecycleSummary.FitJson(f, o.SlopeLimits.TryGetValue(k, out var lim) ? lim : null);
        }
        var (verdict, reasons) = LifecycleSummary.Decide(fits.Where(kv => o.SlopeLimits.ContainsKey(kv.Key)).ToDictionary(), o.SlopeLimits, hard, aborted, tail);
        summary["switches_completed"] = completed;
        summary["tail_points"] = tail;
        summary["wall_s"] = Math.Round(wall.ElapsedMilliseconds / 1000.0, 1);
        summary["mean_switch_s"] = completed > 0 ? Math.Round(after.Average(s => s.D("switch_ms") ?? 0) / 1000.0, 2) : null;
        summary["limits_per_switch"] = new JsonObject(o.SlopeLimits.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)JsonValue.Create(kv.Value))));
        summary["slopes"] = slopes;
        if (samples.Count > 0)
        {
            var b0 = samples[0];
            var last = samples[^1];
            summary["baseline"] = new JsonObject { ["private_mb"] = b0.D("private_mb"), ["gc_heap_size_mb"] = b0.D("gc_heap_size_mb"), ["handles"] = b0.D("handles"), ["threads"] = b0.D("threads") };
            summary["last"] = new JsonObject { ["switch"] = last.D("switch"), ["private_mb"] = last.D("private_mb"), ["gc_heap_size_mb"] = last.D("gc_heap_size_mb"), ["handles"] = last.D("handles"), ["threads"] = last.D("threads") };
            summary["max"] = new JsonObject
            {
                ["private_mb"] = samples.Max(s => s.D("private_mb") ?? 0), ["working_set_mb"] = samples.Max(s => s.D("working_set_mb") ?? 0),
                ["gc_heap_size_mb"] = samples.Max(s => s.D("gc_heap_size_mb") ?? 0), ["handles"] = samples.Max(s => s.D("handles") ?? 0),
                ["slots_alive"] = samples.Max(s => s.D("slots_alive") ?? 0), ["released_gen_files_locked"] = samples.Max(s => s.D("released_gen_files_locked") ?? 0),
            };
            summary["min_free_ram_seen_mib"] = samples.Min(s => s.D("free_ram_mib") ?? double.MaxValue);
        }
        // V3A-16 GC-mode experiment: runtime environment (names and values of DOTNET_*/COMPlus_* only), effective GC mode
        // as reported by the web process, and operational figures (switch latency, reader latency, CPU, gen2 count)
        var envRec = new JsonObject();
        foreach (System.Collections.DictionaryEntry e in Environment.GetEnvironmentVariables())
            if (e.Key is string k && (k.StartsWith("DOTNET_", StringComparison.OrdinalIgnoreCase) || k.StartsWith("COMPlus_", StringComparison.OrdinalIgnoreCase))
                && !k.Contains("HOST_PATH", StringComparison.OrdinalIgnoreCase))
                envRec[k] = (string?)e.Value;
        summary["runtime_environment"] = envRec;
        summary["gc_server_values_seen"] = new JsonArray(samples.Select(s => s["gc_server"]?.ToString() ?? "null").Distinct().Select(x => (JsonNode?)x).ToArray());
        var swMs = after.Select(s => s.D("switch_ms") ?? 0).ToList();
        summary["switch_ms"] = new JsonObject { ["mean"] = swMs.Count > 0 ? Math.Round(swMs.Average(), 1) : null, ["p50"] = Pct(swMs, 0.50), ["p95"] = Pct(swMs, 0.95), ["max"] = swMs.Count > 0 ? swMs.Max() : null };
        summary["reader_latency_ms"] = new JsonObject { ["n"] = latAll.Count, ["p50"] = Pct(latAll, 0.50), ["p95"] = Pct(latAll, 0.95), ["p99"] = Pct(latAll, 0.99), ["max"] = latAll.Count > 0 ? Math.Round(latAll.Max(), 2) : null };
        if (samples.Count > 1)
            summary["process_totals"] = new JsonObject
            {
                ["cpu_s_first"] = samples[0].D("cpu_s"), ["cpu_s_last"] = samples[^1].D("cpu_s"),
                ["gc_count_gen2_first"] = samples[0].D("gc_count_gen2"), ["gc_count_gen2_last"] = samples[^1].D("gc_count_gen2"),
                ["diag_calls_total"] = samples.Sum(s => s.D("diag_calls") ?? 0),
            };
        summary["gc_pause_time"] = "not measured (no ETW session; the product exposes no pause metric); switch and reader latency are the operational proxy";
        summary["readers_result"] = new JsonObject { ["ok"] = ok, ["not_serving_503"] = notServing, ["other"] = other, ["unknown_generation_header"] = mixed };
        summary["dumps"] = dumps;
        // C0 (calibration): candidate-metric sample validity. Diagnosis only until a pre-registered rule adopts it
        var bases = samples.Select(x => x["vm_gc_reservation_base"]?.ToString()).Distinct().ToList();
        var bkBases = samples.Select(x => x["vm_gc_bookkeeping_base"]?.ToString()).Distinct().ToList();
        summary["c0"] = new JsonObject
        {
            ["invalid_samples"] = samples.Count(x => x["c0_invalid"] is JsonArray a && a.Count > 0),
            ["invalid_reasons"] = new JsonObject(samples.SelectMany(x => x["c0_invalid"] is JsonArray a ? a.Select(r => r!.ToString()) : [])
                .GroupBy(r => r).OrderBy(g => g.Key, StringComparer.Ordinal).Select(g => KeyValuePair.Create(g.Key, (JsonNode?)JsonValue.Create(g.Count())))),
            ["gc_reservation_base_constant"] = bases.Count == 1 && bases[0] is not null,
            ["gc_reservation_bases_seen"] = bases.Count,
            ["gc_bookkeeping_base_constant"] = bkBases.Count == 1 && bkBases[0] is not null && bkBases[0] != "0x0",
        };
        if (o.LeakKiBPerSwitch > 0)
            summary["positive_control"] = new JsonObject { ["kind"] = "TEST-ONLY injected native leak (startup hook, NativeMemory.Alloc, touched); not acceptance evidence",
                ["kib_per_switch"] = o.LeakKiBPerSwitch, ["block_kib"] = o.LeakBlockKiB, ["hook_sha256"] = o.LeakHookSha256 };
        summary["hard_failures"] = new JsonArray(hard.Take(50).Select(x => (JsonNode?)x).ToArray());
        summary["abort_reason"] = abortReason;
        summary["verdict"] = verdict;
        summary["verdict_reasons"] = new JsonArray(reasons.Take(50).Select(x => (JsonNode?)x).ToArray());
        summary["verdict_rule"] = "FAILED if any hard check failed (switch incomplete, released slot/generation/services reachable after full GC, released generation file open, reader unexpected status/unknown generation); "
                                  + "ABORTED if stopped early; INSUFFICIENT if fewer than 16 switches after warm-up; GROWING if any limited metric's OLS slope over the post-warm-up switches >= its limit; else BOUNDED";
        summary["samples_csv"] = Path.GetFileName(csvPath);
        File.WriteAllText(sumPath, summary.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }) + "\n");
        output.WriteLine($"V3R2_VERDICT {verdict} ({completed}/{o.Switches} switches); summary {sumPath}");
        Assert.True(verdict is "BOUNDED" or "GROWING" or "INSUFFICIENT", $"harness verdict {verdict}: {string.Join("; ", reasons.Take(5))}");
    }
}
