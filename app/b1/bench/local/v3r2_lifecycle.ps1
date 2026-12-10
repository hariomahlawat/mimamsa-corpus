# R2-B7-PREP (owner decision B7, 2026-12-10): one command for the generation-switch lifecycle harness
# (Mimamsa.Tests.V3r2Lifecycle.V3r2LifecycleHarness.RunSwitchHarness). N switches A->B->A... through the production
# activation tool against a real Mimamsa.Web process (activation enabled, diagnostics on loopback), sampling memory,
# handles, threads, modules, native address space and GC per switch; writes samples_*.csv/.jsonl and summary_*.json
# (slopes over the post-warm-up switches and the verdict) under <Root>\out.
#
# Targets: a COPY of the SYN fixture site (default) or of a prepared v3r2_* site (-SiteSource, see
# app/b1/build/v3r2_lifecycle_site.py) under -Root (a new or harness-owned v3r2_* directory outside the repository);
# disposable v3r2_web_* / v3r2_act_* databases on the private loopback cluster, created and dropped by the harness.
# Never mimamsa_b1*, never an activation installation, never a production activation. Every guard is enforced again
# inside the harness (HarnessGuard) before anything is created or connected to.
#
# Credentials: either set MIMAMSA_TEST_DB / MIMAMSA_TEST_PG_ADMIN yourself (loopback; database postgres or v3r2_*), or
# pass -UseLocalSecrets to load the private cluster's passwords from <Data>\secrets into THIS process's environment only
# (never printed, never on a command line).
#
# Usage (fixture):  v3r2_lifecycle.ps1 -Root <SCRATCH>\v3r2_life_fix -Switches 20 -Configuration Release -UseLocalSecrets
# Usage (corpus):   v3r2_lifecycle.ps1 -Root <BUILD>\v3r2_life_corpus -Scale corpus -SiteSource <BUILD>\v3r2_site_corpus `
#                       -Switches 20 -Configuration Release -UseLocalSecrets
param(
    [Parameter(Mandatory)][string]$Root,
    [ValidateRange(10, 2000)][int]$Switches = 200,
    [ValidateSet('Debug', 'Release')][string]$Configuration = 'Release',
    [ValidateSet('fixture', 'corpus')][string]$Scale = 'fixture',
    [string]$SiteSource = '',
    [string]$GenA = '', [string]$GenB = '',
    [string]$DumpAt = '', [switch]$KeepDumps,
    [string]$Data = $env:MIMAMSA_DATA,
    [double]$MinFreeRamGiB = 3,
    [switch]$NoBuild,
    [switch]$NoCounters,
    [switch]$UseLocalSecrets,
    [int]$PgPort = 55499
)
$ErrorActionPreference = 'Stop'
$Repo = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path

# ---- guards (fail closed; repeated inside the harness)
if (-not [IO.Path]::IsPathFullyQualified($Root)) { throw "REFUSED: -Root must be an absolute path" }
$Root = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
if ((Split-Path -Leaf $Root) -cnotmatch '^v3r2_[a-z0-9_]{1,50}$') { throw "REFUSED: -Root must end in a v3r2_* directory (lower-case letters, digits, _)" }
if ($Root -match 'mimamsa_b1') { throw "REFUSED: -Root names a mimamsa_b1 installation" }
if (($Root + '\').StartsWith($Repo.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "REFUSED: -Root must be outside the repository" }
if (-not $Data -or -not (Test-Path $Data)) { throw "-Data (or MIMAMSA_DATA) must name the local data folder" }
if ($Scale -eq 'corpus' -and -not $SiteSource) { throw "REFUSED: -Scale corpus needs -SiteSource (a prepared v3r2_* site)" }

# ---- resources: free RAM first, then the disk floor of the root's drive (C: 5 GiB, any other drive 10 GiB)
$freeGiB = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
if ($freeGiB -lt $MinFreeRamGiB) { throw ("STOPPED: free RAM {0:N2} GiB < {1} GiB" -f $freeGiB, $MinFreeRamGiB) }
$drive = (Split-Path -Qualifier $Root).TrimEnd(':').ToUpperInvariant()
$floor = if ($drive -eq 'C') { 5 } else { 10 }
$diskFree = (Get-PSDrive $drive).Free / 1GB
$srcGiB = if ($SiteSource) { ((Get-ChildItem -Recurse -File $SiteSource | Measure-Object Length -Sum).Sum) / 1GB } else { 0.01 }
# site copy + derived text/index stores (~0.5 GiB per corpus generation) + optional full dumps (~1.5 x web private bytes)
$derivedGiB = if ($Scale -eq 'corpus') { 1.5 } else { 0.5 }
$dumpCount = if ($DumpAt) { $DumpAt.Split(',', [StringSplitOptions]::RemoveEmptyEntries).Count } else { 0 }
$dumpGiB = if ($Scale -eq 'corpus') { 6 } else { 0.5 }
$dumpNeed = if ($dumpCount -eq 0) { 0 } elseif ($KeepDumps) { $dumpCount * $dumpGiB } else { $dumpGiB }   # one at a time unless kept
$needGiB = [math]::Ceiling($srcGiB + $derivedGiB + $dumpNeed)
if ($diskFree - $needGiB -lt $floor) { throw ("STOPPED: drive {0}: has {1:N1} GiB free; this run needs about {2} GiB and the floor is {3} GiB" -f $drive, $diskFree, $needGiB, $floor) }
"free RAM {0:N2} GiB; drive {1}: {2:N1} GiB free, run needs about {3} GiB (floor {4} GiB)" -f $freeGiB, $drive, $diskFree, $needGiB, $floor

# ---- private loopback PostgreSQL cluster
if (-not (Get-NetTCPConnection -LocalPort $PgPort -State Listen -ErrorAction SilentlyContinue)) { & "$Data\scripts\pg-start.ps1" }
$set = @()
if ($UseLocalSecrets) {
    $su = (Get-Content -Raw "$Data\secrets\pg_superuser.pw").Trim(); $app = (Get-Content -Raw "$Data\secrets\pg_mimamsa.pw").Trim()
    $env:MIMAMSA_TEST_DB = "Host=127.0.0.1;Port=$PgPort;Username=mimamsa;Password=$app;Database=postgres;Maximum Pool Size=20"
    $env:MIMAMSA_TEST_PG_ADMIN = "Host=127.0.0.1;Port=$PgPort;Username=mimamsa_su;Password=$su;Database=postgres"
    Remove-Variable su, app
    $set += 'MIMAMSA_TEST_DB', 'MIMAMSA_TEST_PG_ADMIN'
} elseif (-not $env:MIMAMSA_TEST_DB) { throw "set MIMAMSA_TEST_DB (and MIMAMSA_TEST_PG_ADMIN) or pass -UseLocalSecrets" }

New-Item -ItemType Directory -Force $Root, "$Root\out", "$Root\tmp" | Out-Null
$vars = @{
    MIMAMSA_TEST_SITE = "$Data\syn\site"; MIMAMSA_TEST_MAP = "$Data\syn\fixture_map.json"
    MIMAMSA_V3R2_LIFECYCLE = '1'; MIMAMSA_V3R2_ROOT = $Root; MIMAMSA_V3R2_OUT = "$Root\out"
    MIMAMSA_V3R2_SWITCHES = "$Switches"; MIMAMSA_V3R2_SCALE = $Scale
    MIMAMSA_V3R2_MIN_FREE_RAM_MIB = "$([int]($MinFreeRamGiB * 1024))"
    MIMAMSA_V3R2_SITE_SOURCE = $SiteSource; MIMAMSA_V3R2_GEN_A = $GenA; MIMAMSA_V3R2_GEN_B = $GenB
    MIMAMSA_V3R2_DUMP_AT = $DumpAt; MIMAMSA_V3R2_KEEP_DUMPS = $(if ($KeepDumps) { '1' } else { '' })
    MIMAMSA_V3R2_DUMP_EXE = $(if ($DumpAt) { (Get-Command dotnet-dump -ErrorAction Stop).Source } else { '' })
    # GC size per generation, JIT methods, assemblies: dotnet-counters attached from outside (adds a constant EventPipe
    # session to the web process; -NoCounters for a run without it)
    MIMAMSA_V3R2_COUNTERS_EXE = $(if ($NoCounters) { '' } else { $c = Get-Command dotnet-counters -ErrorAction SilentlyContinue; if ($c) { $c.Source } else { '' } })
}
foreach ($k in $vars.Keys) { Set-Item "Env:$k" $vars[$k]; $set += $k }
$oldTemp, $oldTmp = $env:TEMP, $env:TMP
$env:TEMP = "$Root\tmp"; $env:TMP = "$Root\tmp"
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$tag = "{0}_{1}_N{2}" -f $Configuration, $Scale, $Switches
$log = "$Root\out\harness_$tag.log"
$t0 = Get-Date
try {
    $proj = "$Repo\app\b1\tests\Mimamsa.Tests"
    # no lingering compiler/MSBuild servers (they would hold ~0.5-1 GiB of RAM through the run)
    if (-not $NoBuild) { dotnet build $proj -c $Configuration -nologo -v q --disable-build-servers | Out-File -Encoding utf8 "$Root\out\build_$Configuration.log"; if ($LASTEXITCODE -ne 0) { throw "build failed; see $Root\out\build_$Configuration.log" } }
    dotnet test $proj -c $Configuration --no-build -nologo `
        --filter "FullyQualifiedName=Mimamsa.Tests.V3r2Lifecycle.V3r2LifecycleHarness.RunSwitchHarness" `
        --logger "console;verbosity=detailed" 2>&1 | Tee-Object -FilePath $log | Select-String -Pattern 'V3R2_VERDICT|switch \d+/|dump at|Passed!|Failed!|error' | ForEach-Object { $_.Line }
    $rc = $LASTEXITCODE
} finally {
    foreach ($k in $set) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
    $env:TEMP, $env:TMP = $oldTemp, $oldTmp
}
$sum = "$Root\out\summary_$tag.json"
if (Test-Path $sum) {
    $s = Get-Content -Raw $sum | ConvertFrom-Json
    "verdict {0}; switches {1}/{2}; wall {3} s; private_mb slope {4}/switch; native_estimate_mb slope {5}/switch; summary {6}" -f `
        $s.verdict, $s.switches_completed, $s.switches_requested, $s.wall_s, $s.slopes.private_mb.slope_per_switch, $s.slopes.native_estimate_mb.slope_per_switch, $sum
}
"elapsed {0:N1} min; exit {1}" -f ((Get-Date) - $t0).TotalMinutes, $rc
exit $rc
