<#
C16 Stage 4 S4-05: host-side runner of the OFFLINE TEST KIT (built by app/b1/build/c16_s4_offline_kit.py). DEVELOPMENT
KEYS AND TEST DATA ONLY. Runs on an ISOLATED offline Windows host (OD-S4-06), as Administrator for the install phases.
Runbook: source/docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md.

  Invoke-MimamsaOfflineKit.ps1 -Kit <kit dir> -Work <empty dir> -Evidence <dir> -Phases Verify[,Python,Journey,Install,Preflight,Uninstall]
                               [-Python <python.exe>] [-PgBin <PostgreSQL bin>] [-InstallBase C:\MimamsaKit]

Phases (each records PASS/FAIL and its duration in <Evidence>\kit-run.json; a failed phase stops the run):
  Verify     SHA256SUMS over every kit file (always run first; nothing else runs on a mismatch)
  Python     venv under <Work> from the kit's wheels/ (offline: --no-index); skipped when -Python is an existing venv
  Journey    S3-C restore journey + C16 S3 integrated acceptance (J1) from the kit media and the prebuilt test assembly
             (needs MIMAMSA_TEST_DB and MIMAMSA_TEST_PG_ADMIN in the environment: disposable c16s3c_* objects only)
  Install    development installer under virtual service accounts + installer acceptance (ACL/DB probe matrices,
             reinstall, uninstall keeps data) - creates services, virtual accounts, ACLs and a firewall rule
  Preflight  filled-volume preflight on a diskpart VHDX (creates and removes a small virtual disk)
  Uninstall  removes the kit's services, firewall rule and binaries (site data roots preserved, as designed)
  VerifyAfter  automatic after any other phase: the kit must be unchanged by the run (the journey works on a copy of
             source\ under <Work>)

NOT here, by design: power-loss drills (OD-S4-07, owner consent, dedicated host only) and any destructive drill on a host
that holds other data. This script refuses to run the Install and Preflight phases unless -IsolatedHost is given.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Kit,
    [Parameter(Mandatory)] [string] $Work,
    [Parameter(Mandatory)] [string] $Evidence,
    [string[]] $Phases = @('Verify'),
    [string] $Python = 'python',
    [string] $PgBin = $env:MIMAMSA_PG_BIN,
    [string] $InstallBase = 'C:\MimamsaKit',
    [switch] $IsolatedHost
)
$ErrorActionPreference = 'Stop'
# `pwsh -File ... -Phases Verify,Journey` passes one string: accept comma-separated values as well as an array
$Phases = @($Phases | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$known = 'Verify', 'Python', 'Journey', 'Install', 'Preflight', 'Uninstall'
foreach ($p in $Phases) { if ($p -notin $known) { throw "unknown phase '$p' (known: $($known -join ', '))" } }
$Kit = (Resolve-Path $Kit).Path
New-Item -ItemType Directory -Force $Work, $Evidence | Out-Null
$Work = (Resolve-Path $Work).Path; $Evidence = (Resolve-Path $Evidence).Path
$manifest = Get-Content (Join-Path $Kit 'KIT_MANIFEST.json') -Raw | ConvertFrom-Json
$run = [ordered]@{
    record_kind = 'c16_s4_offline_kit_run'; kit_format = $manifest.format; kit_commit = $manifest.commit
    level = 'FIXTURE (development keys, test data)'; host = [ordered]@{
        computer_label = 'set by operator'; os = (Get-CimInstance Win32_OperatingSystem).Caption; build = [Environment]::OSVersion.Version.ToString()
        logical_cpus = [Environment]::ProcessorCount; ram_gb = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
        is_target_host_og1 = 'operator to state' }
    started_utc = (Get-Date).ToUniversalTime().ToString('o'); phases = [ordered]@{}; result = 'INCOMPLETE'
}
function Save-Run { $run | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 (Join-Path $Evidence 'kit-run.json') }
function Invoke-Phase([string]$Name, [scriptblock]$Body) {
    $sw = [Diagnostics.Stopwatch]::StartNew()
    Write-Host "== phase $Name"
    try { $detail = & $Body; $run.phases[$Name] = [ordered]@{ status = 'PASS'; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 1); detail = $detail } }
    catch { $run.phases[$Name] = [ordered]@{ status = 'FAIL'; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 1); error = $_.Exception.Message }; Save-Run; throw }
    Save-Run
}

# ---- Verify (always first)
$verifyKit = {
    $lines = Get-Content (Join-Path $Kit 'SHA256SUMS')
    $listed = @{}
    foreach ($l in $lines) {
        $sha, $rel = $l -split '  ', 2
        if ($sha.Length -ne 64 -or -not $rel -or $rel.StartsWith('/') -or $rel.Contains('\') -or ($rel -split '/') -contains '..') { throw "unsafe SHA256SUMS line" }
        $listed[$rel] = $sha
    }
    $present = Get-ChildItem $Kit -Recurse -File | ForEach-Object { $_.FullName.Substring($Kit.Length + 1).Replace('\', '/') } | Where-Object { $_ -ne 'SHA256SUMS' }
    $missing = @($listed.Keys | Where-Object { $_ -notin $present }); $extra = @($present | Where-Object { -not $listed.ContainsKey($_) })
    $bad = @($listed.Keys | Where-Object { $_ -in $present -and (Get-FileHash -Algorithm SHA256 (Join-Path $Kit $_)).Hash.ToLowerInvariant() -ne $listed[$_] })
    if ($missing.Count -or $extra.Count -or $bad.Count) { throw "kit does not verify: missing $($missing.Count), unlisted $($extra.Count), mismatched $($bad.Count)" }
    [ordered]@{ files = $listed.Count; sha256sums_sha256 = (Get-FileHash -Algorithm SHA256 (Join-Path $Kit 'SHA256SUMS')).Hash.ToLowerInvariant() }
}
Invoke-Phase 'Verify' $verifyKit

$src = Join-Path $Kit 'source'
$cfg = $manifest.configuration
if ('Python' -in $Phases) {
    Invoke-Phase 'Python' {
        $venv = Join-Path $Work 'venv'
        & $Python -m venv $venv | Out-Host; if ($LASTEXITCODE) { throw 'venv creation failed' }
        $script:Python = Join-Path $venv 'Scripts\python.exe'
        if (-not (Test-Path (Join-Path $Kit 'wheels'))) { throw 'the kit has no wheels/ folder: prepare the wheelhouse on the media machine (runbook section 3)' }
        & $script:Python -m pip install --no-index --find-links (Join-Path $Kit 'wheels') -r (Join-Path $src 'app\importer\requirements.txt') | Out-Host; if ($LASTEXITCODE) { throw 'offline pip install failed' }
        [ordered]@{ python = (& $script:Python --version) }
    }
}
if ('Journey' -in $Phases) {
    Invoke-Phase 'Journey' {
        foreach ($k in 'MIMAMSA_TEST_DB', 'MIMAMSA_TEST_PG_ADMIN') { if (-not [Environment]::GetEnvironmentVariable($k)) { throw "$k is required (disposable c16s3c_* objects)" } }
        if (-not $PgBin) { throw '-PgBin (PostgreSQL bin with pg_dump/pg_restore of the server major) is required' }
        $env:MIMAMSA_PG_BIN = $PgBin
        $env:MIMAMSA_TEST_SITE = Join-Path $Kit 'media\syn\site'; $env:MIMAMSA_TEST_MAP = Join-Path $Kit 'media\syn\fixture_map.json'
        $env:MIMAMSA_S3C_DIR = Join-Path $Work 's3c'; $env:MIMAMSA_C16B06_DIR = Join-Path $Work 's3c-b06'
        # the kit is read-only media: the journey runs from a working copy of source\ (Python writes bytecode caches and
        # the drivers resolve the repository root from their own location), so a later Verify of the kit still passes
        $runSrc = Join-Path $Work 'source'
        if (Test-Path $runSrc) { Remove-Item -Recurse -Force $runSrc }
        Copy-Item -Recurse $src $runSrc
        $env:PYTHONDONTWRITEBYTECODE = '1'
        $dll = Join-Path $runSrc "app\b1\tests\Mimamsa.Tests\bin\$cfg\net10.0\Mimamsa.Tests.dll"
        & $Python -I (Join-Path $runSrc 'app\b1\build\c16_s3c_restore.py') run --work (Join-Path $Work 's3c-restore') --acceptance `
            --media (Join-Path $Kit 'media\releases') --tests $dll --evidence (Join-Path $Evidence 'restore-evidence.json') | Out-Host
        if ($LASTEXITCODE) { throw "restore journey failed (see $Work\s3c-restore\journey.log)" }
        $ev = Get-Content (Join-Path $Evidence 'restore-evidence.json') -Raw | ConvertFrom-Json
        [ordered]@{ checks = @($ev.journey.checks.PSObject.Properties).Count; evidence = 'restore-evidence.json' }
    }
}
$installJson = Join-Path $Work 'install-kit.json'
if ('Install' -in $Phases -or 'Uninstall' -in $Phases) {
    $roots = [ordered]@{}
    foreach ($k in @('application', 'site', 'text_store', 'search_index', 'vectors', 'uploads', 'config', 'backup', 'logs', 'import', 'scratch')) { $roots[$k] = "$InstallBase\$($k -replace '_','-')" }
    @{ format = 'mimamsa-dev-install/1'; mode = 'test'; roots = $roots; headroom_fraction = 0.1; retention = @{ keep_previous = 2 }
       identities = @{ web = 'MimamsaWeb'; activation = 'MimamsaActivation' } } | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 $installJson
}
if ('Install' -in $Phases) {
    if (-not $IsolatedHost) { throw 'Install creates services, virtual accounts, ACLs and a firewall rule: run only on the isolated test host with -IsolatedHost' }
    Invoke-Phase 'Install' {
        $inst = Join-Path $src 'app\installer\windows'
        & (Join-Path $inst 'Install-MimamsaDev.ps1') -Config $installJson -WebPublish (Join-Path $Kit 'bin\web') -ActivationPublish (Join-Path $Kit 'bin\activation') -Evidence (Join-Path $Evidence 'install') | Out-Host
        & (Join-Path $inst 'Test-MimamsaDevInstall.ps1') -Config $installJson -WebPublish (Join-Path $Kit 'bin\web') -ActivationPublish (Join-Path $Kit 'bin\activation') -Out (Join-Path $Evidence 'install-acceptance') | Out-Host
        foreach ($s in 'MimamsaWeb', 'MimamsaActivation') { & sc.exe qc $s | Out-File -Append -Encoding UTF8 (Join-Path $Evidence 'sc-qc.txt') }
        Get-NetFirewallRule -DisplayName 'Mimamsa*' -ErrorAction SilentlyContinue | Format-List | Out-File -Encoding UTF8 (Join-Path $Evidence 'firewall.txt')
        [ordered]@{ evidence = 'install, install-acceptance, sc-qc.txt, firewall.txt' }
    }
}
if ('Preflight' -in $Phases) {
    if (-not $IsolatedHost) { throw 'Preflight creates a VHDX with diskpart: run only on the isolated test host with -IsolatedHost' }
    Invoke-Phase 'Preflight' {
        & (Join-Path $src 'app\installer\windows\Test-FilledVolumePreflight.ps1') -ActivationPublish (Join-Path $Kit 'bin\activation') -Work (Join-Path $Work 'fill') -Out (Join-Path $Evidence 'filled-volume') | Out-Host
        [ordered]@{ evidence = 'filled-volume' }
    }
}
if ('Uninstall' -in $Phases) {
    Invoke-Phase 'Uninstall' {
        & (Join-Path $src 'app\installer\windows\Uninstall-MimamsaDev.ps1') -Config $installJson | Out-Host
        [ordered]@{ note = 'services, virtual accounts, firewall rule and binaries removed; site data roots under the install base preserved by design (remove the test folders manually after evidence capture)' }
    }
}
# the kit must be unchanged by the run (it is media; the journey works on a copy)
if (@($Phases | Where-Object { $_ -ne 'Verify' }).Count) { Invoke-Phase 'VerifyAfter' $verifyKit }
$run.result = if (@($run.phases.Values | Where-Object { $_.status -ne 'PASS' }).Count) { 'FAIL' } else { 'PASS' }
$run.finished_utc = (Get-Date).ToUniversalTime().ToString('o')
Save-Run
Write-Host "kit run: $($run.result) ($((@($run.phases.Keys)) -join ', '))"
