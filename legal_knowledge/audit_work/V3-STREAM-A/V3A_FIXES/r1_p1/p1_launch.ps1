# R1 P1 soak launcher (one soak per invocation) (declared before execution). Fail-closed soak mode (review B1): the soak interval is set
# and asserted in THIS process, inherited by the runner/harness child, and removed afterwards; the first sample row is
# checked (to=A, switch_ms=0, releases_total=0) and the run killed and recorded NOT_A_RUN otherwise.
# Keep-awake is process-scoped (SetThreadExecutionState), not a system setting.
param([Parameter(Mandatory)][ValidateRange(1,5)][int]$Soak)
$Root = "C:\Mimamsa-Scratch\v3r2_p1_soak$Soak"
$ErrorActionPreference = 'Stop'
$Repo = 'C:\Mimamsa-Scratch\r1-profile'
$Runner = "$Repo\app\b1\bench\local\v3r2_lifecycle.ps1"
$Site = 'C:\Mimamsa-Build\v3r2_succ_b7_site'
$GenA = 'R16-mkr1-devbase-f8a46dfa-20261205-ab2655a3'; $GenB = 'R16-mkr2e-0be2b74d-20261210-21a0f1bb'
$Rec = "C:\Mimamsa-Scratch\p1\launch_soak$Soak"
New-Item -ItemType Directory -Force $Rec | Out-Null
function Log($o) { ($o | ConvertTo-Json -Compress -Depth 5) | Add-Content -Encoding utf8 "$Rec\launch.jsonl" }
function Snap($tag) {
    $os = Get-CimInstance Win32_OperatingSystem
    $top = Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 12 | ForEach-Object { @{ name = $_.ProcessName; ws_mb = [math]::Round($_.WorkingSet64 / 1MB) } }
    Log @{ event = "HOST_$tag"; t = (Get-Date).ToString('s'); free_ram_mib = [int]($os.FreePhysicalMemory / 1KB); c_free_gib = [math]::Round((Get-PSDrive C).Free / 1GB, 1); top = $top }
}
# ---- pins
$head = (git -C $Repo rev-parse HEAD).Trim(); $dirty = (git -C $Repo status --porcelain | Measure-Object).Count
git -C $Repo diff --quiet 22475218 HEAD -- app; if ($LASTEXITCODE -ne 0) { throw "REFUSED: app tree at $head differs from 22475218" }
if ($dirty) { throw "REFUSED: worktree dirty" }
if (Test-Path $Root) { throw "REFUSED: $Root exists (a P1 soak is not resumed or re-run; see the declaration)" }
# ---- soak mode, asserted
$env:MIMAMSA_V3R2_SOAK_INTERVAL_S = '60'
if ($env:MIMAMSA_V3R2_SOAK_INTERVAL_S -ne '60') { throw "REFUSED: soak interval not set" }
Add-Type -Namespace P1a -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][P1a.Power]::SetThreadExecutionState([uint32]'0x80000001')   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED (this process only)
Log @{ event = 'PIN'; t = (Get-Date).ToString('s'); head = $head; soak_interval_s = $env:MIMAMSA_V3R2_SOAK_INTERVAL_S; gen_a = $GenA; gen_b = $GenB; site = '<BUILD>\v3r2_succ_b7_site'; samples = 480; soak = $Soak }
Snap 'START'
$p = $null
try {
    $rargs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $Runner, '-Root', $Root, '-Scale', 'corpus', '-SiteSource', $Site,
              '-GenA', $GenA, '-GenB', $GenB, '-Data', 'E:\Mimamsa-Data', '-Switches', '480', '-Configuration', 'Release', '-UseLocalSecrets')
    $p = Start-Process pwsh -ArgumentList $rargs -PassThru -NoNewWindow -RedirectStandardOutput "$Rec\runner.out" -RedirectStandardError "$Rec\runner.err"
    Log @{ event = 'STARTED'; t = (Get-Date).ToString('s'); pid = $p.Id }
    # ---- first-sample kill check (within 45 min: build + site copy + start-up)
    $deadline = (Get-Date).AddMinutes(45); $checked = $false
    while (-not $p.HasExited -and (Get-Date) -lt $deadline) {
        $f = Get-ChildItem "$Root\out\samples_*.jsonl" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($f) {
            $lines = @(Get-Content $f.FullName | Where-Object { $_.Trim() })
            if ($lines.Count -ge 2) {
                $bad = @($lines[0..1] | ForEach-Object { $r = $_ | ConvertFrom-Json; if ($r.to -ne 'A' -or $r.switch_ms -ne 0 -or $r.releases_total -ne 0) { $_ } })
                if ($bad.Count) {
                    Log @{ event = 'NOT_A_RUN'; t = (Get-Date).ToString('s'); reason = 'first samples are not soak samples'; rows = $bad }
                    & taskkill /PID $p.Id /T /F | Out-Null; throw 'NOT_A_RUN: killed'
                }
                Log @{ event = 'SOAK_CONFIRMED'; t = (Get-Date).ToString('s'); first_rows = 2 }; $checked = $true; break
            }
        }
        Start-Sleep -Seconds 20
    }
    if (-not $checked -and -not $p.HasExited) { Log @{ event = 'NOT_A_RUN'; t = (Get-Date).ToString('s'); reason = 'no samples within 45 min' }; & taskkill /PID $p.Id /T /F | Out-Null; throw 'NOT_A_RUN: timeout' }
    $p.WaitForExit()
    Log @{ event = 'RUNNER_EXIT'; t = (Get-Date).ToString('s'); exit = $p.ExitCode; note = 'harness exit/verdict is void for P1 (only p1_analyse.py decides)' }
} finally {
    Remove-Item Env:MIMAMSA_V3R2_SOAK_INTERVAL_S -ErrorAction SilentlyContinue
    [void][P1a.Power]::SetThreadExecutionState([uint32]'0x80000000')
    Snap 'END'
}
$f = Get-ChildItem "$Root\out\samples_*.jsonl" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($f) { python -I C:\Mimamsa-Scratch\p1a\p1a_analyse.py $f.FullName "$Rec\descriptive_p1a_style.json" }
