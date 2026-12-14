# R1 P1 soak launcher r2 (one soak attempt per invocation; declaration R1_P1_SOAK_PREREGISTRATION r2).
# Fail-closed soak mode (variable set and asserted here, inherited by the child, removed afterwards); first-sample
# kill check -> NOT_A_RUN (not a soak); every attempt and every refusal is logged; process-scoped keep-awake.
# dotnet-counters stays ON (as P1a) for the jit_methods proxy; a counter-join failure does not invalidate a soak.
param([Parameter(Mandatory)][ValidateRange(1, 5)][int]$Soak, [Parameter(Mandatory)][ValidateRange(1, 9)][int]$Attempt)
$ErrorActionPreference = 'Stop'
$Repo = 'C:\Mimamsa-Scratch\r1-profile'
$Records = 'C:\Mimamsa-Scratch\cas-fix-draft\legal_knowledge\audit_work\V3-STREAM-A\V3A_FIXES\r1_p1'
$Runner = "$Repo\app\b1\bench\local\v3r2_lifecycle.ps1"
$Site = 'C:\Mimamsa-Build\v3r2_succ_b7_site'
$GenA = 'R16-mkr1-devbase-f8a46dfa-20261205-ab2655a3'; $GenB = 'R16-mkr2e-0be2b74d-20261210-21a0f1bb'
$AppPin = 'c6180f0c'
$Root = "C:\Mimamsa-Scratch\v3r2_p1_soak${Soak}_a$Attempt"
$Rec = "C:\Mimamsa-Scratch\p1run\launch_soak${Soak}_a$Attempt"
New-Item -ItemType Directory -Force $Rec | Out-Null
function Log($o) { ($o | ConvertTo-Json -Compress -Depth 5) | Add-Content -Encoding utf8 "$Rec\launch.jsonl" }
function Refuse($why) { Log @{ event = 'REFUSED'; t = (Get-Date).ToString('s'); reason = $why; note = 'not a soak' }; throw "REFUSED: $why" }
function Snap($tag) {
    $os = Get-CimInstance Win32_OperatingSystem
    $top = Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 12 | ForEach-Object { @{ name = $_.ProcessName; ws_mb = [math]::Round($_.WorkingSet64 / 1MB) } }
    Log @{ event = "HOST_$tag"; t = (Get-Date).ToString('s'); free_ram_mib = [int]($os.FreePhysicalMemory / 1KB); c_free_gib = [math]::Round((Get-PSDrive C).Free / 1GB, 1); top = $top }
}
# ---- pins (each refusal is logged)
$head = (git -C $Repo rev-parse HEAD).Trim()
if ((git -C $Repo rev-parse --abbrev-ref HEAD).Trim() -ne 'claude/r1-restricted-profile') { Refuse 'wrong branch' }
if ((git -C $Repo status --porcelain | Measure-Object).Count) { Refuse 'worktree dirty' }
git -C $Repo diff --quiet $AppPin HEAD -- app; if ($LASTEXITCODE -ne 0) { Refuse "app tree at $head differs from $AppPin" }
foreach ($line in Get-Content "$Records\SHA256SUMS") {
    $h, $f = $line -split '\s+\*?', 2
    $local = if ($f -eq 'p1_launch.ps1') { $PSCommandPath } else { "C:\Mimamsa-Scratch\p1run\$f" }
    if ((Get-FileHash -Algorithm SHA256 $local).Hash.ToLower() -ne $h) { Refuse "hash mismatch: $f" }
}
if (Test-Path $Root) { Refuse "$Root exists (no soak is resumed or re-run)" }
# ---- soak mode, asserted
$env:MIMAMSA_V3R2_SOAK_INTERVAL_S = '60'
if ($env:MIMAMSA_V3R2_SOAK_INTERVAL_S -ne '60') { Refuse 'soak interval not set' }
Add-Type -Namespace P1 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][P1.Power]::SetThreadExecutionState([uint32]'0x80000001')
Log @{ event = 'PIN'; t = (Get-Date).ToString('s'); head = $head; app_pin = $AppPin; soak = $Soak; attempt = $Attempt; samples = 480; gen_a = $GenA; site = '<BUILD>\v3r2_succ_b7_site' }
Snap 'START'
$p = $null
try {
    $rargs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $Runner, '-Root', $Root, '-Scale', 'corpus', '-SiteSource', $Site,
               '-GenA', $GenA, '-GenB', $GenB, '-Data', 'E:\Mimamsa-Data', '-Switches', '480', '-Configuration', 'Release', '-UseLocalSecrets')
    $p = Start-Process pwsh -ArgumentList $rargs -PassThru -NoNewWindow -RedirectStandardOutput "$Rec\runner.out" -RedirectStandardError "$Rec\runner.err"
    Log @{ event = 'STARTED'; t = (Get-Date).ToString('s'); pid = $p.Id }
    $deadline = (Get-Date).AddMinutes(45); $checked = $false
    while (-not $p.HasExited -and (Get-Date) -lt $deadline) {
        $f = Get-ChildItem "$Root\out\samples_*.jsonl" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($f) {
            $lines = @(Get-Content $f.FullName | Where-Object { $_.Trim() })
            if ($lines.Count -ge 2) {
                $bad = @($lines[0..1] | ForEach-Object { $r = $_ | ConvertFrom-Json; if ($r.to -ne 'A' -or $r.switch_ms -ne 0 -or $r.releases_total -ne 0) { $_ } })
                if ($bad.Count) { Log @{ event = 'NOT_A_RUN'; t = (Get-Date).ToString('s'); reason = 'first samples are not soak samples'; note = 'not a soak' }; & taskkill /PID $p.Id /T /F | Out-Null; throw 'NOT_A_RUN' }
                Log @{ event = 'SOAK_CONFIRMED'; t = (Get-Date).ToString('s') }; $checked = $true; break
            }
        }
        Start-Sleep -Seconds 20
    }
    if (-not $checked -and -not $p.HasExited) { Log @{ event = 'NOT_A_RUN'; t = (Get-Date).ToString('s'); reason = 'no samples within 45 min'; note = 'not a soak' }; & taskkill /PID $p.Id /T /F | Out-Null; throw 'NOT_A_RUN' }
    if (-not $checked) { Log @{ event = 'NOT_A_RUN'; t = (Get-Date).ToString('s'); reason = 'runner exited before two samples'; note = 'not a soak' } }
    $p.WaitForExit()
    Log @{ event = 'RUNNER_EXIT'; t = (Get-Date).ToString('s'); exit = $p.ExitCode; note = 'harness exit/verdict void; only p1_analyse.py decides, after all soaks' }
} finally {
    Remove-Item Env:MIMAMSA_V3R2_SOAK_INTERVAL_S -ErrorAction SilentlyContinue
    [void][P1.Power]::SetThreadExecutionState([uint32]'0x80000000')
    Snap 'END'
}
