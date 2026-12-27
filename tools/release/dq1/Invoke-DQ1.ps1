<#
DQ-1 deployment qualification driver: an isolated Windows host, from the offline bundle only.

NEVER run this on a development machine or any host with a network route: it installs services, PostgreSQL, firewall
rules and ACLs, mounts a test VHDX, and in the Restore phase deletes and rebuilds the installation. It refuses unless
the host has no default gateway, runs elevated, and -ConfirmIsolatedHost is given.

  powershell -ExecutionPolicy Bypass -File Invoke-DQ1.ps1 -Bundle <bundle folder> -ExclusionMedia <media folder>
      -Evidence <empty folder on removable media> -ConfirmIsolatedHost [-IncludeRestore] [-AcceptDevelopmentBuild]
      [-InstallSheet <the sheet, typed from paper, outside the media>] [-ManualStore <folder of the Manual, handed over apart from the bundle>]
      [-Answers <the answers recorded on the build computer>]

Phases (each recorded PASS / FAIL / BLOCKED / EXPECTED_REFUSAL / NOT_RUN in DQ1_RESULT.json; a FAIL stops dependent phases):
  H  host facts and guard            OS build, CPU, RAM, disks, .NET/ASP.NET Core runtimes, VC++ v14 x64 runtime
  V  bundle verification             Setup -Step Verify (every file hash, bundle id)
  P  prerequisites                   Setup -Step Prerequisites (report) then InstallPrerequisites
  K  installation sheet              with -InstallSheet: Setup must refuse a sheet that names another bundle and one that names another
                                     exclusion trust list, and must leave no installation behind. NOT_RUN without a sheet: RC-3 has none; a
                                    package whose Setup reads sheets (R1.1) is then NOT QUALIFIED
  I  install                         Setup -Step Install, with the sheet when there is one
  A  service identities and ACLs     the bundle's Test-MimamsaDevInstall.ps1 (virtual accounts, ACL probe matrix, firewall,
                                     reinstall and uninstall keeping data), then Install again to restore the services
  F  filled-volume preflight         the bundle's Test-FilledVolumePreflight.ps1 (128 MB test VHDX, refused then accepted)
  L  corpus load                     Setup -Step LoadCorpus -ExclusionMedia (BLOCKED without the register authority's media)
  C  first Admin                     Setup -Step CreateAdmin (interactive: name and hidden password)
  S  service start and health        Setup -Step StartService; /health; restart; health again; Status
  N  no network use                  while the script signs in, searches, opens a page and asks a question for a minute, the Mimamsa services
                                     and PostgreSQL hold no connection beyond this computer. Name lookups are not seen: a Windows service makes them
  Q  same answers                    with -Answers: the installed product is asked the recorded questions and must give the same answers, notices
                                     and restrictions included, from the same program and library. Every difference is listed; none is excused. NOT_RUN without the file: an
                                     R1.1 package is then NOT QUALIFIED
  B  backup                          Setup -Step Backup then VerifyBackup; the backup key is copied to C:\MimamsaDQ1Key
                                     (never into the evidence folder); destroy both after DQ-1
  R  rollback                        Setup -Step Rollback: R1-RC3 refuses it on a service installation
                                     (GENERATION_CHANGE_UNAVAILABLE, R1.1 5.6) = EXPECTED_REFUSAL; a 5.6 bundle must PASS
  X  restore (with -IncludeRestore)  uninstall, delete the data root, Install, Restore from the backup, health, Status
  Y  same answers after the restore  as Q, with the account that came back with the backup
  E  evidence                        transcript, setup logs, installer evidence, results; SHA256SUMS over the folder
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Bundle,
    [Parameter(Mandatory)] [string] $Evidence,
    [string] $ExclusionMedia = '',
    [string] $InstallSheet = '',
    [string] $ManualStore = '',
    [string] $Answers = '',
    [string] $InstallRoot = (Join-Path $env:ProgramFiles 'Mimamsa'),
    [string] $DataRoot = (Join-Path $env:SystemDrive 'MimamsaData'),
    [int] $Port = 8080,
    [switch] $ConfirmIsolatedHost,
    [switch] $IncludeRestore,
    [switch] $AcceptDevelopmentBuild
)
$ErrorActionPreference = 'Stop'
$Bundle = (Resolve-Path $Bundle).Path
$setup = Join-Path $Bundle 'Setup.cmd'
$inst = Join-Path $Bundle 'app\installer'
$results = [ordered]@{}
$order = @()

# ---------------------------------------------------------------- guard: isolated, elevated, confirmed
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$gw = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue) + @(Get-NetRoute -DestinationPrefix '::/0' -ErrorAction SilentlyContinue)
if (-not $ConfirmIsolatedHost) { throw "refused: -ConfirmIsolatedHost is required (DQ-1 makes system-wide changes)" }
if (-not $admin) { throw "refused: run from an elevated PowerShell" }
if ($gw.Count -gt 0) { throw "refused: this host has a default route ($($gw.Count)); DQ-1 runs on an isolated host only" }
if (-not (Test-Path $setup)) { throw "not a bundle folder: $Bundle" }
if ((Test-Path $Evidence) -and @(Get-ChildItem -Force $Evidence).Count -gt 0) { throw "the evidence folder must be empty: $Evidence" }
if ($InstallSheet) { $InstallSheet = (Resolve-Path -LiteralPath $InstallSheet).ProviderPath }
if ($ManualStore) { $ManualStore = (Resolve-Path -LiteralPath $ManualStore).ProviderPath }
if ($Answers) { $Answers = (Resolve-Path -LiteralPath $Answers).ProviderPath }
New-Item -ItemType Directory -Force $Evidence | Out-Null
$Evidence = (Resolve-Path -LiteralPath $Evidence).ProviderPath.TrimEnd('\')   # absolute: SHA256SUMS names are relative to it
Start-Transcript -Path (Join-Path $Evidence 'transcript.txt') | Out-Null

function Record([string]$id, [string]$name, [string]$state, [string]$detail = '') {
    $results[$id] = [ordered]@{ phase = $name; state = $state; detail = $detail; at = (Get-Date).ToUniversalTime().ToString('o') }
    $script:order += $id
    $c = @{ PASS = 'Green'; EXPECTED_REFUSAL = 'Cyan'; BLOCKED = 'Yellow'; FAIL = 'Red'; NOT_RUN = 'Yellow' }[$state]
    Write-Host ("[{0}] {1,-34} {2} {3}" -f $id, $name, $state, $detail) -ForegroundColor $c
    ($results | ConvertTo-Json -Depth 5) | Set-Content -Encoding UTF8 (Join-Path $Evidence 'DQ1_RESULT.json')
}
function Ok([string]$id) { $results.Contains($id) -and $results[$id].state -in 'PASS', 'EXPECTED_REFUSAL', 'NOT_RUN' }
$common = @('-InstallRoot', $InstallRoot, '-DataRoot', $DataRoot, '-Port', "$Port") + $(if ($AcceptDevelopmentBuild) { @('-AcceptDevelopmentBuild') } else { @() })
$script:run = 0
function Setup([string]$step, [string[]]$more = @()) {
    # Windows PowerShell 5.1 turns redirected native stderr into error records, which 'Stop' would make terminating
    # before the exit code and text are captured (an expected refusal must reach its classification): local Continue
    $ErrorActionPreference = 'Continue'
    $script:run++
    $log = Join-Path $Evidence ("setup-{0:D2}-{1}.txt" -f $script:run, $step)   # numbered: steps run more than once
    # what Setup.cmd runs, called directly with an argument array so paths with spaces stay one argument each
    $ps = if (Get-Command pwsh.exe -ErrorAction SilentlyContinue) { 'pwsh.exe' } else { 'powershell.exe' }
    $argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $Bundle 'setup\Mimamsa-Setup.ps1'), '-Step', $step) + $common + $more
    & $ps @argv 2>&1 | Tee-Object -FilePath $log | Out-Host
    [pscustomobject]@{ Code = $LASTEXITCODE; Text = (Get-Content -Raw $log) }
}
function Save-SiteLogs([string]$tag) {
    # the site logs and Setup's own journal (<DataRoot>\setup-log\setup-runs.jsonl)
    $dest = Join-Path $Evidence "site-$tag"
    foreach ($d in 'logs', 'setup-log') {
        $src = Join-Path $DataRoot $d
        if (Test-Path $src) { New-Item -ItemType Directory -Force $dest | Out-Null; Copy-Item -Recurse -Force $src (Join-Path $dest $d) }
    }
}
function Health { try { (Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 "http://127.0.0.1:$Port/health").StatusCode -eq 200 } catch { $false } }
function Phase([string]$id, [string]$name, [string[]]$needs, [scriptblock]$body) {
    foreach ($n in $needs) { if (-not (Ok $n)) { Record $id $name 'BLOCKED' "needs phase $n"; return } }
    try { & $body } catch { Record $id $name 'FAIL' $_.Exception.Message }
}

# ---------------------------------------------------------------- H: host facts
Phase 'H' 'host facts' @() {
    $os = Get-CimInstance Win32_OperatingSystem
    $vc = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
    $facts = [ordered]@{
        os = "$($os.Caption) $($os.Version) build $($os.BuildNumber)"; cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
        ram_gb = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
        disks = @(Get-PSDrive -PSProvider FileSystem | ForEach-Object { "$($_.Name): free $([math]::Round($_.Free / 1GB, 1)) GB" })
        vc_runtime_x64 = if ($vc) { "Installed=$($vc.Installed) Version=$($vc.Version)" } else { 'absent' }
        dotnet = if (Get-Command dotnet -ErrorAction SilentlyContinue) { @(& dotnet --list-runtimes 2>$null) } else { 'absent (installed by phase P)' }
        bundle_id = (Get-FileHash -Algorithm SHA256 (Join-Path $Bundle 'SHA256SUMS')).Hash.ToLower()
    }
    ($facts | ConvertTo-Json -Depth 4) | Set-Content -Encoding UTF8 (Join-Path $Evidence 'host.json')
    $ok = [int]$os.BuildNumber -ge 19041
    Record 'H' 'host facts' $(if ($ok) { 'PASS' } else { 'FAIL' }) "build $($os.BuildNumber); bundle $($facts.bundle_id.Substring(0, 12))"
}
Phase 'V' 'bundle verification' @('H') {
    $r = Setup 'Verify'
    Record 'V' 'bundle verification' $(if ($r.Code -eq 0 -and $r.Text -match 'Bundle verified') { 'PASS' } else { 'FAIL' }) "exit $($r.Code)"
}
Phase 'P' 'prerequisites' @('V') {
    [void](Setup 'Prerequisites')
    $r = Setup 'InstallPrerequisites'
    Record 'P' 'prerequisites' $(if ($r.Code -eq 0) { 'PASS' } else { 'FAIL' }) "exit $($r.Code)"
}
# RC-3's Setup has no sheet. A Setup that reads one must show that it enforces it: the package decides, not the person who starts the trial
function Reads-Sheets([string]$setup) { [bool](Select-String -LiteralPath $setup -Pattern '\$InstallSheet\b' -Quiet) }
function Overall($results, $order, [bool]$sheets) {
    $needed = if ($sheets) { @('K', 'Q') + @($order | Where-Object { $_ -eq 'Y' }) } else { @() }
    if (@($order | Where-Object { $results[$_].state -in 'FAIL', 'BLOCKED' }).Count -or @($needed | Where-Object { -not $results[$_] -or $results[$_].state -ne 'PASS' }).Count) { 'NOT QUALIFIED' } else { 'QUALIFIED' }
}
$sheets = Reads-Sheets (Join-Path $Bundle 'setup\Mimamsa-Setup.ps1')
# the exact reason, not the code alone: SHEET_EXCLUSION also stands for a file missing from the media. A console may break the line anywhere
function Says([string]$text, [string]$words) { ($text -replace '[\s|]', '').Contains(($words -replace '\s', '')) }
# a copy of the sheet with one entry replaced by another valid-looking value; written outside the media, as an installer would type it
function Changed-Sheet([string]$sheet, [string]$entry, [string]$to) {
    $n = 0
    $lines = Get-Content -LiteralPath $sheet | ForEach-Object { if ($_ -match ('^\s*' + [regex]::Escape($entry) + '\s*=')) { $n++; "$entry = $to" } else { $_ } }
    if ($n -ne 1) { throw "the sheet has no single line '$entry'" }
    $f = Join-Path ([IO.Path]::GetTempPath()) "dq1-sheet-$([guid]::NewGuid().ToString('n')).txt"
    [IO.File]::WriteAllLines($f, [string[]]$lines); $f
}
Phase 'K' 'installation sheet' @('P') {
    if (-not $InstallSheet) { Record 'K' 'installation sheet' 'NOT_RUN' $(if ($sheets) { 'no -InstallSheet: this package uses installation sheets and cannot qualify without one' } else { 'this package has no installation sheets' }); return }
    if (-not $ExclusionMedia) { Record 'K' 'installation sheet' 'BLOCKED' 'the sheet names the exclusion media: -ExclusionMedia is needed'; return }
    $said = @()
    $wrong = @(@{ code = 'SHEET_BUNDLE'; says = 'SHEET_BUNDLE: this bundle is not the one on the sheet'; file = (Changed-Sheet $InstallSheet 'bundle' ('0' * 64)) },
               @{ code = 'SHEET_EXCLUSION'; says = 'SHEET_EXCLUSION: TRUST_LIST.json is not the file on the sheet'; file = (Changed-Sheet $InstallSheet 'exclusion.TRUST_LIST.json' ('0' * 64)) })
    foreach ($w in $wrong) {
        $r = Setup 'Install' @('-InstallSheet', $w.file, '-ExclusionMedia', $ExclusionMedia)
        Remove-Item -LiteralPath $w.file
        $said += "$($w.code): $(if ($r.Code -ne 0 -and (Says $r.Text $w.says)) { 'refused' } else { "NOT refused (exit $($r.Code))" })"
    }
    $left = [bool](Get-Service MimamsaWeb -ErrorAction SilentlyContinue) -or (Test-Path (Join-Path $DataRoot 'config\install.json'))
    Record 'K' 'installation sheet' $(if ($left -or "$said" -match 'NOT refused') { 'FAIL' } else { 'PASS' }) (($said -join '; ') + $(if ($left) { '; something was installed' } else { '; nothing was installed' }))
}
$sheetArgs = if ($InstallSheet) { @('-InstallSheet', $InstallSheet, '-ExclusionMedia', $ExclusionMedia) } else { @() }
if ($ManualStore) { $sheetArgs += @('-ManualStore', $ManualStore) }   # every new installation needs it: the data root is deleted before phase X
Phase 'I' 'install' @('K') {
    $r = Setup 'Install' $sheetArgs
    Record 'I' 'install' $(if ($r.Code -eq 0 -and (Get-Service MimamsaWeb -ErrorAction SilentlyContinue)) { 'PASS' } else { 'FAIL' }) "exit $($r.Code)"
}
Phase 'A' 'service identities, ACLs, firewall' @('I') {
    $ErrorActionPreference = 'Continue'   # native stderr is captured, not terminating; exit codes decide
    $cfg = Join-Path $DataRoot 'config\install.json'
    $out = Join-Path $Evidence 'acl-matrix'
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $inst 'Test-MimamsaDevInstall.ps1') -Config $cfg `
        -WebPublish (Join-Path $Bundle 'app\bin\web') -ActivationPublish (Join-Path $Bundle 'app\bin\activation') -Out $out 2>&1 |
        Tee-Object -FilePath (Join-Path $Evidence 'acl-matrix.txt') | Out-Host
    $code = $LASTEXITCODE
    $r = Setup 'Install' $sheetArgs    # the matrix ends with an uninstall that keeps data: put the services back
    Record 'A' 'service identities, ACLs, firewall' $(if ($code -eq 0 -and $r.Code -eq 0) { 'PASS' } else { 'FAIL' }) "matrix exit $code; reinstall exit $($r.Code)"
}
Phase 'F' 'filled-volume preflight' @('I') {
    $ErrorActionPreference = 'Continue'
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $inst 'Test-FilledVolumePreflight.ps1') `
        -ActivationPublish (Join-Path $Bundle 'app\bin\activation') -Work (Join-Path $env:TEMP 'dq1-fill') -Out (Join-Path $Evidence 'filled-volume') 2>&1 |
        Tee-Object -FilePath (Join-Path $Evidence 'filled-volume.txt') | Out-Host
    Record 'F' 'filled-volume preflight' $(if ($LASTEXITCODE -eq 0) { 'PASS' } else { 'FAIL' }) "exit $LASTEXITCODE"
}
Phase 'L' 'corpus load' @('I') {
    if (-not $ExclusionMedia) { Record 'L' 'corpus load' 'BLOCKED' 'no -ExclusionMedia (register authority media not issued)'; return }
    $r = Setup 'LoadCorpus' @('-ExclusionMedia', $ExclusionMedia)
    Record 'L' 'corpus load' $(if ($r.Code -eq 0) { 'PASS' } else { 'FAIL' }) "exit $($r.Code)"
}
Phase 'C' 'first Admin' @('L') {
    $r = Setup 'CreateAdmin'
    Record 'C' 'first Admin' $(if ($r.Code -eq 0) { 'PASS' } else { 'FAIL' }) "exit $($r.Code)"
}
Phase 'S' 'service start, health, restart' @('L') {
    $r = Setup 'StartService'
    $deadline = (Get-Date).AddSeconds(240); while (-not (Health) -and (Get-Date) -lt $deadline) { Start-Sleep 3 }   # StartService does not wait
    $h1 = Health
    Restart-Service MimamsaWeb; $deadline = (Get-Date).AddSeconds(240); while (-not (Health) -and (Get-Date) -lt $deadline) { Start-Sleep 3 }
    $h2 = Health
    $p = Get-Process -Name 'Mimamsa.Web' -ErrorAction SilentlyContinue | Select-Object -First 1
    [void](Setup 'Status')
    Record 'S' 'service start, health, restart' $(if ($r.Code -eq 0 -and $h1 -and $h2) { 'PASS' } else { 'FAIL' }) ("health {0}/{1}; web working set {2:N0} MB" -f $h1, $h2, ($p.WorkingSet64 / 1MB))
}
# signs in and works as an officer would until the time is up: a search, the page it finds, a question. Returns what it did; throws if a part fails
function Use-Product([string]$base, [string]$user, [securestring]$secret, [int]$seconds) {
    $ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
    $until = (Get-Date).AddSeconds($seconds); $plain = (New-Object Net.NetworkCredential('', $secret)).Password
    $post = { param($path, $body, $head) Invoke-RestMethod -Method Post -TimeoutSec 180 -Uri "$base$path" -WebSession $web -Headers $head -ContentType 'application/json' -Body ($body | ConvertTo-Json) }
    $web = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $me = & $post '/api/login' @{ username = $user; password = $plain } @{}
    $n = @{ pages = 0; questions = 0 }
    do {
        $found = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 180 -Uri "$base/api/search?q=court%20martial" -WebSession $web).Content
        if ($found -notmatch '"/d/([^"?]+)\?p=(\d+)') { throw 'the search found nothing to open' }
        $text = Invoke-RestMethod -TimeoutSec 180 -Uri "$base/api/documents/$($Matches[1])/text?from=$($Matches[2])&to=$($Matches[2])" -WebSession $web
        if (-not @($text.pages).Count) { throw 'the document did not open' }
        $n.pages++
        if ($me.capabilities.research_agent) {
            [void](& $post '/api/research/ask' @{ question = 'Who may convene a court martial?' } @{ 'X-CSRF-Token' = $me.csrf }); $n.questions++
        }
        Start-Sleep 4
    } while ((Get-Date) -lt $until)
    "$($n.pages) pages opened, $(if ($me.capabilities.research_agent) { "$($n.questions) questions answered" } else { 'this package answers no questions' })"
}
# the hash of the reply as sent, without what is new each time; the same line as whole() in record_answers.py
function Whole-Reply([string]$body) {
    $n = @(); $once = $true
    foreach ($k in 'response_id', 'timings_ms', 'pack') {
        $rx = [regex]('"' + $k + '":(?:"[^"]*"|\{[^{}]*\}),?')
        $c = $rx.Matches($body).Count; $n += "$k $c"; if ($c -ne 1) { $once = $false }
        $body = $rx.Replace($body, '')
    }
    if (-not $once) { return 'whole not comparable: ' + ($n -join ', ') }
    'whole ' + (-join ([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($body))[0..7] | ForEach-Object { $_.ToString('x2') }))
}
# the program files the recorded answers came from must be the installed ones: the product does not report a version
function Other-Program([string]$file, [string]$root) {
    $want = ([IO.File]::ReadAllText($file) | ConvertFrom-Json).program
    $web = @(Get-ChildItem -LiteralPath $root -Recurse -File -Filter 'Mimamsa.Web.dll' -ErrorAction SilentlyContinue)
    if ($web.Count -ne 1) { return "$($web.Count) installed programs found under $root" }
    foreach ($f in 'Mimamsa.Web.dll', 'Mimamsa.Core.dll', 'Mimamsa.Hybrid.dll') {
        $here = Join-Path $web[0].DirectoryName $f
        if (-not $want.$f -or -not (Test-Path -LiteralPath $here) -or (Get-FileHash -Algorithm SHA256 -LiteralPath $here).Hash -ne $want.$f) { return "the answers were recorded with another program ($f)" }
    }
}
# the places an answer shows, one line each; the same lines as places() in record_answers.py
function Shown-Places($reply) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $digest = { param($t) -join ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes("$t"))[0..7] | ForEach-Object { $_.ToString('x2') }) }
    foreach ($list in 'evidence', 'further_provisions') {
        foreach ($p in @($reply.$list | Where-Object { $_ })) { "$list $($p.doc_id) $($p.copy_sha256.Substring(0, 12)) p$($p.page) $($p.start)-$($p.end) $(& $digest $p.text) $(& $digest $p.opening.text)" }
    }
    foreach ($list in 'remedy_links', 'also_close') { foreach ($p in @($reply.$list | Where-Object { $_ })) { "$list $($p.doc_id) p$($p.page) $($p.number)" } }
    'apart ' + (@($reply.judgments_apart | Where-Object { $_ }) -join ' ')
    'notes ' + ((& $digest $reply.service_note), (& $digest $reply.code_change_note), (& $digest $reply.editions_note) -join ' ')
}
# asks the recorded questions; writes places and hashes, never words, to $out. Returns the differences in one sentence, or nothing
function Compare-Answers([string]$base, [string]$user, [securestring]$secret, [string]$file, [string]$out, [int]$least = 20) {
    $ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
    $want = [IO.File]::ReadAllText($file) | ConvertFrom-Json
    if ($want.format -ne 'mimamsa-dq1-answers/1' -or -not @($want.answers).Count) { throw 'this is not a file of recorded answers' }
    $different = @($want.answers | ForEach-Object { $_.question } | Sort-Object -Unique).Count
    if ($different -lt $least) { throw "the file holds $different different questions; the trial needs $least" }
    # UTF-8 both ways: Windows PowerShell 5.1 would send and read other characters than the recorded ones
    $web = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $post = { param($path, $body, $head)
        $r = Invoke-WebRequest -UseBasicParsing -Method Post -TimeoutSec 300 -Uri "$base$path" -WebSession $web -Headers $head -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes(($body | ConvertTo-Json)))
        [pscustomobject]@{ Library = "$($r.Headers['X-Mimamsa-Generation'])"; Text = [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) } }
    $plain = (New-Object Net.NetworkCredential('', $secret)).Password
    $me = (& $post '/api/login' @{ username = $user; password = $plain } @{}).Text | ConvertFrom-Json
    $rows = @(); $libraries = @{}
    foreach ($a in $want.answers) {
        $r = & $post '/api/research/ask' @{ question = $a.question; nonce = [guid]::NewGuid().ToString('N') } @{ 'X-CSRF-Token' = $me.csrf }
        $libraries[$r.Library] = 1
        $shown = @(Whole-Reply $r.Text) + @(Shown-Places ($r.Text | ConvertFrom-Json)); $places = @($a.places); $lines = @()
        for ($i = 0; $i -lt [math]::Max($shown.Count, $places.Count); $i++) { if ($shown[$i] -cne $places[$i]) { $lines += [ordered]@{ line = $i + 1; recorded = $places[$i]; here = $shown[$i] } } }
        $rows += [ordered]@{ id = $a.id; equal = -not $lines.Count; differences = $lines }
    }
    $other = @($rows | Where-Object { -not $_.equal })
    ([ordered]@{ recorded_from = $want.library; answered_by = @($libraries.Keys); asked = $rows.Count; equal = $rows.Count - $other.Count; answers = $rows } | ConvertTo-Json -Depth 6) | Set-Content -Encoding UTF8 $out
    if (@($libraries.Keys | Where-Object { $_ -cne $want.library }).Count) { "answered by the library '$(@($libraries.Keys) -join "', '")', recorded from '$($want.library)'" }
    if ($other.Count) { "$($other.Count) of $($rows.Count) answers differ: $(@($other | ForEach-Object { $_.id }) -join ', ')" }
}
function Same-Answers([string]$id, [string]$name) {
    if (-not $Answers) { Record $id $name 'NOT_RUN' 'no -Answers'; return }
    if (-not $script:user) { $script:user = Read-Host 'User name'; $script:secret = Read-Host -AsSecureString 'Password' }
    $bad = @(Other-Program $Answers $InstallRoot) + @(Compare-Answers "http://127.0.0.1:$Port" $script:user $script:secret $Answers (Join-Path $Evidence "answers-$id.json"))
    Record $id $name $(if ($bad.Count) { 'FAIL' } else { 'PASS' }) $(if ($bad.Count) { $bad -join '; ' } else { "$(@((Get-Content -Raw (Join-Path $Evidence "answers-$id.json") | ConvertFrom-Json).answers).Count) answers are the same as on the build computer, notices and restrictions included" })
}
Phase 'N' 'no network use' @('C', 'S') {
    # the host has no route, so an attempt shows as a connection that never completes; loopback and listening sockets are the product's own
    Write-Host 'Phase N signs in and uses the product for a minute. Enter the account that phase C made.'
    $script:user = Read-Host 'User name'; $script:secret = Read-Host -AsSecureString 'Password'
    $job = Start-Job -ScriptBlock ${function:Use-Product} -ArgumentList "http://127.0.0.1:$Port", $script:user, $script:secret, 60
    $seen = @{}; $web = 0; $db = 0; $stop = (Get-Date).AddMinutes(8)
    do {
        $all = @(Get-Process -Name 'Mimamsa*', 'postgres' -ErrorAction SilentlyContinue); $ids = @($all | ForEach-Object Id)
        $web = [math]::Max($web, @($all | Where-Object Name -like 'Mimamsa*').Count); $db = [math]::Max($db, @($all | Where-Object Name -eq 'postgres').Count)
        Get-NetTCPConnection -ErrorAction SilentlyContinue | Where-Object { $ids -contains $_.OwningProcess -and $_.State -ne 'Listen' -and $_.RemoteAddress -notin '127.0.0.1', '::1', '0.0.0.0', '::', '::ffff:127.0.0.1' } |
            ForEach-Object { $seen["$($_.RemoteAddress):$($_.RemotePort) $($_.State)"] = 1 }
        Start-Sleep -Milliseconds 300
    } while ($job.State -in 'NotStarted', 'Running' -and (Get-Date) -lt $stop)
    $why = ''; try { $did = "$(Receive-Job $job -ErrorAction Stop)" } catch { $did = ''; $why = $_.Exception.Message }
    if ($job.State -ne 'Completed' -and -not $why) { $why = 'the work did not end' }
    Remove-Job $job -Force
    $bad = @($(if (-not $web) { 'no Mimamsa process was found' }), $(if (-not $db) { 'no PostgreSQL process was found' }), $(if ($why) { "using the product failed: $why" }), $(if ($seen.Count) { "connections: $($seen.Keys -join ', ')" })) | Where-Object { $_ }
    Record 'N' 'no network use' $(if (@($bad).Count) { 'FAIL' } else { 'PASS' }) $(if (@($bad).Count) { $bad -join '; ' } else { "$did; $web Mimamsa and $db PostgreSQL processes, no connection beyond this computer" })
}
Phase 'Q' 'same answers' @('C', 'S') { Same-Answers 'Q' 'same answers' }
$backupPath = Join-Path $env:SystemDrive 'MimamsaDQ1Backup'
$keyCopy = Join-Path $env:SystemDrive 'MimamsaDQ1Key\backup.key'     # outside the data root and the evidence folder
Phase 'B' 'backup and verify' @('S') {
    $r = Setup 'Backup' @('-BackupPath', $backupPath)
    $v = Setup 'VerifyBackup' @('-BackupPath', $backupPath)
    $key = Get-ChildItem -Recurse -File -Filter 'backup.key' $DataRoot -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($key) { New-Item -ItemType Directory -Force (Split-Path $keyCopy) | Out-Null; Copy-Item -Force $key.FullName $keyCopy }
    Record 'B' 'backup and verify' $(if ($r.Code -eq 0 -and $v.Code -eq 0 -and $key) { 'PASS' } else { 'FAIL' }) "backup exit $($r.Code); verify exit $($v.Code); key copied: $([bool]$key)"
}
Phase 'R' 'rollback' @('S') {
    $r = Setup 'Rollback'
    $state = if ($r.Code -eq 0) { 'PASS' } elseif ($r.Text -match 'GENERATION_CHANGE_UNAVAILABLE') { 'EXPECTED_REFUSAL' } else { 'FAIL' }
    Record 'R' 'rollback' $state "exit $($r.Code)"
}
if ($IncludeRestore) {
    Phase 'X' 'restore onto a rebuilt installation' @('B') {
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $inst 'Uninstall-MimamsaDev.ps1') -Config (Join-Path $DataRoot 'config\install.json') | Out-Host
        Save-SiteLogs 'before-restore'   # the data root (and its logs) is deleted next
        Remove-Item -Recurse -Force $DataRoot
        # a clean target also means a fresh database (SiteRestore refuses existing objects: TARGET_NOT_CLEAN); the
        # cluster outlives the uninstall, so the disposable 'mimamsa' database is dropped as the postgres administrator
        $dropdb = Get-ChildItem "$env:ProgramFiles\PostgreSQL\*\bin\dropdb.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
        if (-not $dropdb) { throw "PostgreSQL's dropdb.exe was not found" }
        $sec = Read-Host -AsSecureString 'PostgreSQL administrator (postgres) password, to drop the disposable mimamsa database'
        $env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
        try { & $dropdb.FullName -h 127.0.0.1 -U postgres --if-exists --force mimamsa; if ($LASTEXITCODE -ne 0) { throw "dropping the mimamsa database failed" } }
        finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
        $i = Setup 'Install' $sheetArgs      # the kept sheet went with the data: a new installation needs it again
        $r = Setup 'Restore' @('-BackupPath', $backupPath, '-BackupKey', $keyCopy)   # the exclusion store returns with the site
        $st = if ($r.Code -eq 0) { Setup 'StartService' } else { $null }            # Restore leaves the service stopped
        $deadline = (Get-Date).AddSeconds(240); while (-not (Health) -and (Get-Date) -lt $deadline) { Start-Sleep 3 }
        [void](Setup 'Status')
        Record 'X' 'restore onto a rebuilt installation' $(if ($i.Code -eq 0 -and $r.Code -eq 0 -and $st.Code -eq 0 -and (Health)) { 'PASS' } else { 'FAIL' }) "install exit $($i.Code); restore exit $($r.Code); start exit $($st.Code)"
    }
    Phase 'Y' 'same answers after the restore' @('X', 'C') { Same-Answers 'Y' 'same answers after the restore' }
}

# ---------------------------------------------------------------- E: evidence
Save-SiteLogs 'final'
Stop-Transcript | Out-Null
$summary = [ordered]@{ format = 'mimamsa-dq1/1'; bundle = $Bundle; finished_at = (Get-Date).ToUniversalTime().ToString('o')
                       passed = @($order | Where-Object { $results[$_].state -in 'PASS', 'EXPECTED_REFUSAL' }).Count; not_run = @($order | Where-Object { $results[$_].state -eq 'NOT_RUN' }); phases = $order.Count
                       overall = Overall $results $order $sheets; restore = $(if ($results.Contains('X')) { $results['X'].state } else { 'not tried' }) }
$results['summary'] = $summary
($results | ConvertTo-Json -Depth 5) | Set-Content -Encoding UTF8 (Join-Path $Evidence 'DQ1_RESULT.json')
Get-ChildItem -Recurse -File $Evidence | Where-Object Name -ne 'SHA256SUMS' | ForEach-Object {
    "{0}  {1}" -f (Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLower(), $_.FullName.Substring($Evidence.Length).TrimStart('\').Replace('\', '/')
} | Set-Content -Encoding ASCII (Join-Path $Evidence 'SHA256SUMS')
Write-Host "DQ-1: $($summary.overall) ($($summary.passed)/$($summary.phases)); restore: $($summary.restore). Evidence: $Evidence" -ForegroundColor $(if ($summary.overall -eq 'QUALIFIED') { 'Green' } else { 'Yellow' })
