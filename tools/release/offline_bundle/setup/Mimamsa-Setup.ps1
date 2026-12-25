<#
Mimamsa offline bundle: guided setup and maintenance (docs/release/OFFLINE_DISTRIBUTION_STANDARD.md section 4).

  Setup.cmd                                   guided: Verify, Prerequisites, then the install steps with confirmation
  Setup.cmd -Step Verify | Prerequisites | Status                           read-only
  Setup.cmd -Step InstallPrerequisites | Install | LoadCorpus | CreateAdmin | StartService |
            Backup | VerifyBackup | Restore | Rollback | ApplyUpdate | AcceptTrustList  -AcceptDevelopmentBuild [-WhatIf]

No internet access is used. Secrets are never written to the console, the command line or a log: the PostgreSQL
administrator password and the first Admin password are read from hidden prompts into process-scoped environment
variables and cleared afterwards; generated role passwords stay in <DataRoot>\config\secrets (installer ACLs).
A DEVELOPMENT-signed bundle installs a development/test installation only (never an operational site).
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateSet('Guided', 'Verify', 'Prerequisites', 'InstallPrerequisites', 'Install', 'LoadCorpus', 'CreateAdmin', 'StartService',
                 'Backup', 'VerifyBackup', 'Restore', 'Rollback', 'ApplyUpdate', 'AcceptTrustList', 'Status')]
    [string] $Step = 'Guided',
    [string] $InstallRoot = (Join-Path $env:ProgramFiles 'Mimamsa'),
    [string] $DataRoot = (Join-Path $env:SystemDrive 'MimamsaData'),
    [string] $BackupPath = '',
    [string] $AdminUser = '',
    [string] $ToGeneration = '',
    [string] $BackupKey = '',
    [string[]] $CorpusMedia = @(),
    [string] $BaseCorpusMedia = '',
    [string] $ExclusionMedia = '',
    [string] $InstallSheet = '',
    [string] $TrustUpdate = '',
    [string] $ManualStore = '',
    [int] $Port = 8080,
    [switch] $AcceptDevelopmentBuild
)
$ErrorActionPreference = 'Stop'
# installation settings are recorded at Install and reused, so later steps address the same folders and port
$SettingsFile = Join-Path $env:ProgramData 'Mimamsa\setup-settings.json'
if (Test-Path $SettingsFile) {
    $saved = Get-Content -Raw $SettingsFile | ConvertFrom-Json
    foreach ($k in 'InstallRoot', 'DataRoot', 'Port') {
        $v = $saved.$k
        if (-not $PSBoundParameters.ContainsKey($k)) { Set-Variable -Name $k -Value $v }
        elseif ("$((Get-Variable $k).Value)" -ne "$v" -and $Step -notin @('Verify', 'Prerequisites')) {
            throw "an installation is recorded with -$k $v (in $SettingsFile); a different -$k is refused. Uninstall it first to install elsewhere."
        }
    }
}
$Bundle = Split-Path -Parent $PSScriptRoot
$Meta = Get-Content -Raw -Encoding UTF8 (Join-Path $Bundle 'BUNDLE.json') | ConvertFrom-Json
$IsDev = $Meta.signing.class -ne 'PRODUCTION'
$Cfg = Join-Path $DataRoot 'config'
$InstallJson = Join-Path $Cfg 'install.json'
$Secrets = Join-Path $Cfg 'secrets'
$Site = Join-Path $DataRoot 'site'
$AppDir = Join-Path $InstallRoot 'application'
$Act = Join-Path $AppDir 'activation\Mimamsa.Activation.exe'
$WebExe = Join-Path $AppDir 'web\Mimamsa.Web.exe'
$Py = Join-Path $AppDir 'python\python.exe'
$MeaningDir = Join-Path $AppDir 'meaning'; $ManualDir = Join-Path $DataRoot 'manual'
$DbName = 'mimamsa'; $Owner = 'mimamsa_owner'; $WebSvc = 'MimamsaWeb'
# UTF-8 WITHOUT a byte-order mark: Windows PowerShell 5.1 writes one with -Encoding UTF8, and the .NET and Python JSON
# readers of these files reject it
$Utf8 = New-Object System.Text.UTF8Encoding($false)
function Write-Text([string]$path, [string]$text) { [IO.File]::WriteAllText($path, $text, $Utf8) }

function Say([string]$m, [string]$c = 'Gray') { Write-Host $m -ForegroundColor $c }
function Log([string]$step, [string]$result, [hashtable]$extra = @{}) {
    $d = Join-Path $DataRoot 'setup-log'
    if (-not (Test-Path $DataRoot)) { return }
    New-Item -ItemType Directory -Force $d | Out-Null
    $o = [ordered]@{ at = (Get-Date).ToUniversalTime().ToString('o'); step = $step; result = $result; bundle_id = $script:BundleId; release = $Meta.release }
    foreach ($k in $extra.Keys) { $o[$k] = $extra[$k] }
    [IO.File]::AppendAllText((Join-Path $d 'setup-runs.jsonl'), ($o | ConvertTo-Json -Compress -Depth 5) + "`n", $Utf8)
}
function Test-Admin { ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) }
function Assert-Mutating([string]$what) {
    if (-not (Test-Admin)) { throw "$what needs an elevated (Administrator) PowerShell" }
    if ($Meta.status -ne 'COMPLETE') { throw "this bundle is $($Meta.status): it must not be installed" }
    if (-not $IsDev -and $AcceptDevelopmentBuild) { throw "-AcceptDevelopmentBuild is refused: this is a production-signed bundle. Nothing was changed." }
    if ($IsDev -and -not $AcceptDevelopmentBuild) {
        throw "This bundle is DEVELOPMENT-signed ($($Meta.signing.restrictions -join '; ')). $what is allowed only for a development/test installation: re-run with -AcceptDevelopmentBuild."
    }
    if ($IsDev) { Say "DEVELOPMENT-SIGNED BUILD: the result is a development/test installation, not an operational one." Yellow }
}
function Read-Secret([string]$prompt) {
    $s = Read-Host -AsSecureString $prompt
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}
function New-Password { $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); ([Convert]::ToBase64String($b) -replace '[+/=]', 'x') }
function Dsn([string]$user, [string]$pw, [string]$db = $DbName, [int]$maxPool = 0) {
    # quoted by the framework's connection-string builder (a ';' or quote in a password cannot break the string)
    $b = New-Object System.Data.Common.DbConnectionStringBuilder
    $b['Host'] = '127.0.0.1'; $b['Port'] = '5432'; $b['Database'] = $db; $b['Username'] = $user; $b['Password'] = $pw
    if ($maxPool -gt 0) { $b['Maximum Pool Size'] = "$maxPool" }
    $b.ConnectionString
}
function Scram-Verifier([string]$pw) {
    # PostgreSQL SCRAM-SHA-256 verifier: the role is created from this, so the password itself never reaches SQL text,
    # psql output or the server log
    $salt = New-Object byte[] 16; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($salt)
    $kdf = New-Object Security.Cryptography.Rfc2898DeriveBytes($pw, $salt, 4096, [Security.Cryptography.HashAlgorithmName]::SHA256)
    $salted = $kdf.GetBytes(32)
    $h = New-Object Security.Cryptography.HMACSHA256 (, $salted)
    $clientKey = $h.ComputeHash([Text.Encoding]::ASCII.GetBytes('Client Key'))
    $serverKey = $h.ComputeHash([Text.Encoding]::ASCII.GetBytes('Server Key'))
    $stored = [Security.Cryptography.SHA256]::Create().ComputeHash($clientKey)
    'SCRAM-SHA-256$4096:{0}${1}:{2}' -f [Convert]::ToBase64String($salt), [Convert]::ToBase64String($stored), [Convert]::ToBase64String($serverKey)
}
function Get-Installed { $f = Join-Path $Cfg 'INSTALLED_BUNDLE.json'; if (Test-Path $f) { Get-Content -Raw $f | ConvertFrom-Json } else { $null } }
function Assert-Bound([string]$what) {
    # steps that use this bundle's payloads act only on the installation made from this same bundle
    $i = Get-Installed
    if (-not $i) { throw "${what}: no installation is recorded under $DataRoot (run -Step Install first)" }
    if ($i.bundle_id -ne $script:BundleId) { throw "${what}: this installation was made from bundle $($i.bundle_id), not this bundle ($script:BundleId). Use that bundle, or an update bundle built on it." }
}
function Invoke-Installer([string]$appRoot, [string]$evidence = '') {
    $a = @{ Config = $InstallJson; WebPublish = (Join-Path $appRoot 'bin\web'); ActivationPublish = (Join-Path $appRoot 'bin\activation') }
    if ($evidence) { $a.Evidence = $evidence }
    & (Join-Path $appRoot 'installer\Install-MimamsaDev.ps1') @a | Out-Null
    # the web service builds its text store and search index on the first start of a generation: it needs Modify on
    # its own two folders (the installer gives it read-only access to the store roots and resets child grants)
    foreach ($d in (Join-Path $DataRoot 'text_store\web'), (Join-Path $DataRoot 'search_index\web')) {
        New-Item -ItemType Directory -Force $d | Out-Null
        & icacls $d /grant "NT SERVICE\${WebSvc}:(OI)(CI)M" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "icacls failed on $d" }
    }
}
function Protect-ServiceKey {
    # the web service's environment holds its database connection: only SYSTEM and Administrators may read the key
    $k = "HKLM:\SYSTEM\CurrentControlSet\Services\$WebSvc"
    $acl = Get-Acl $k
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($r in @($acl.Access)) { [void]$acl.RemoveAccessRule($r) }
    foreach ($id in 'NT AUTHORITY\SYSTEM', 'BUILTIN\Administrators') {
        $acl.AddAccessRule((New-Object Security.AccessControl.RegistryAccessRule($id, 'FullControl', 'ContainerInherit', 'None', 'Allow')))
    }
    Set-Acl $k $acl
}
function Role-Pw([string]$role) { (Get-Content -Raw (Join-Path $Secrets "$role.pw")).Trim() }
$WebRole = 'mimamsa_web'   # db-setup's restricted web role (role_prefix + 'web'): DML only, no CREATE (R1.1 5.5)
# db-setup gives each role CONNECTION LIMIT 16 (SiteDatabaseSetup.EnsureRoleAsync). The web's pool (Npgsql default 100),
# including the connection held for the serving-instance lock, must stay below it so callers queue in the pool instead
# of being refused by PostgreSQL; the remainder leaves room for an operator session or an overlapping restart.
$WebMaxPool = 12
# R1.1 5.5: the web's tables are created by the OWNER (`Mimamsa.Web --ensure-schema`), which also grants the web role
# MAINTAIN on the graph tables; the service then runs as the web role and runs no DDL. Re-run whenever the web changes.
function Ensure-WebSchema {
    $env:Mimamsa__Db = Dsn $Owner (Role-Pw $Owner)
    try { $out = & $WebExe --ensure-schema --web-role $WebRole 2>&1; if ($LASTEXITCODE -ne 0) { throw "web schema setup failed: $out" } }
    finally { Remove-Item Env:Mimamsa__Db -ErrorAction SilentlyContinue }
}
function Invoke-Json([string]$exe, [string[]]$argv) {
    $ErrorActionPreference = 'Continue'   # native stderr (log lines) must not become terminating errors mid-change
    $out = & $exe @argv
    $code = $LASTEXITCODE
    $last = ($out | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1)
    $obj = if ($last) { $last | ConvertFrom-Json } else { $null }
    [pscustomobject]@{ Code = $code; Out = $obj; Raw = ($out -join "`n") }
}
function Replace-Dir([string]$src, [string]$dst) {
    # copy the CONTENTS of src to dst without nesting or stale files: build dst.new, then swap (old kept as dst.old until done)
    $new = "$dst.new"; $old = "$dst.old"
    foreach ($d in @($new, $old)) { if (Test-Path $d) { Remove-Item -Recurse -Force $d } }
    New-Item -ItemType Directory -Force $new | Out-Null
    Copy-Item -Recurse -Force (Join-Path $src '*') $new
    if (Test-Path $dst) { Rename-Item $dst (Split-Path -Leaf $old) }
    Rename-Item $new (Split-Path -Leaf $dst)
    if (Test-Path $old) { Remove-Item -Recurse -Force $old }
}
# The search-by-meaning model travels in the package (app\meaning, with its pins in MODEL.json); the vectors come with each release.
function Install-Meaning([string]$pkg) {
    $src = Join-Path $pkg 'meaning'
    if (Test-Path $src) { Replace-Dir $src $MeaningDir } elseif (Test-Path $MeaningDir) { Remove-Item -Recurse -Force $MeaningDir }
}
function Meaning-Pins { $f = Join-Path $MeaningDir 'MODEL.json'; if (Test-Path $f) { Get-Content -Raw $f | ConvertFrom-Json } }
# The Manual of Military Law is private text: it is never in the bundle. The operator hands over its folder (manual_reader.json and the
# three files it names). Checked against its own hashes before anything is copied, and readable afterwards by administrators and the web alone.
$ManualFiles = 'part1_paras.private.json', 'part1_refs_v2.private.json', 'provision_units.private.json'
function Assert-ManualStore([string]$dir) {
    $f = Join-Path $dir 'manual_reader.json'
    if (-not (Test-Path -LiteralPath $f)) { throw "MANUAL_STORE_REFUSED: $dir has no manual_reader.json. Nothing was changed." }
    $m = Get-Content -Raw -Encoding UTF8 -LiteralPath $f | ConvertFrom-Json
    if ($m.schema -cne 'manual-reader-1') { throw 'MANUAL_STORE_REFUSED: manual_reader.json has another format. Nothing was changed.' }
    foreach ($n in $ManualFiles) {
        $p = Join-Path $dir $n; $want = "$($m.files.$n)"
        if (-not (Test-Path -LiteralPath $p) -or $want -notmatch '^[0-9a-fA-F]{64}$' -or (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash -ne $want) {
            throw "MANUAL_STORE_REFUSED: $n is missing or differs from manual_reader.json. Nothing was changed."
        }
    }
}
function Save-ManualStore {
    $new = "$ManualDir.incoming"
    if (Test-Path $new) { Remove-Item -Recurse -Force $new }      # private text of an interrupted run, whether or not a folder is given now
    if (-not $ManualStore) { return }
    Assert-ManualStore $ManualStore
    New-Item -ItemType Directory -Force $new | Out-Null
    Protect-Manual $new      # closed while still empty: the files take the folder's rights as they are written
    foreach ($n in @('manual_reader.json') + $ManualFiles) { Copy-Item -LiteralPath (Join-Path $ManualStore $n) (Join-Path $new $n) }   # these four and nothing else lying there
    Assert-ManualStore $new
    if (Test-Path $ManualDir) { Remove-Item -Recurse -Force $ManualDir }
    Rename-Item $new (Split-Path -Leaf $ManualDir)
}
function Protect-Manual([string]$dir) {
    & icacls $dir /inheritance:r /grant '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "NT SERVICE\${WebSvc}:(OI)(CI)RX" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "icacls failed on $dir" }
}
# What the evaluated search of a release needs from the site. Said here, before the release is staged: the web would refuse to start on it.
function Assert-ReleaseNeeds([string]$gen) {
    $f = Join-Path $Site "generations\$gen\research-profile\profile.json"
    if (-not (Test-Path $f)) { return }
    $p = Get-Content -Raw -Encoding UTF8 $f | ConvertFrom-Json
    if ("$($p.requires.'Mimamsa:Manual:Reader:Enabled')" -eq 'true' -and -not (Test-Path (Join-Path $ManualDir 'manual_reader.json'))) {
        throw "MANUAL_STORE_NEEDED: the search settings of release $gen need the Manual of Military Law, which is not in the bundle. Run this step again with -ManualStore <its folder>. The release was not activated."
    }
    if (@($p.requires.PSObject.Properties.Name) -contains 'Mimamsa:Research:Agent:Improved' -and -not (Meaning-Pins)) {
        throw "SEARCH_MODEL_NEEDED: the search settings of release $gen need the search model, which this installation does not have. Use the bundle that carries it. The release was not activated."
    }
}
function Wait-Web([int]$seconds = 240) {
    # the web service must be listening before a journaled change (it is the activation participant)
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 "http://127.0.0.1:$Port/health"; if ($r.StatusCode -eq 200) { return } } catch { }
        if ((Get-Service $WebSvc).Status -eq 'Stopped') { throw "the web service stopped while starting: see <DataRoot>\logs and the Windows event log" }
        Start-Sleep -Seconds 3
    }
    throw "the web service did not start within $seconds s"
}
function Restart-Web { Restart-Service $WebSvc; Wait-Web }
# The backup role reads every sequence: db-setup grants on those that exist, and the web creates its own later (as the
# owner), so the owner grants on existing sequences and sets default privileges for future ones (no administrator needed)
function Grant-BackupSequences {
    $sql = 'DO $g$DECLARE s text; BEGIN FOREACH s IN ARRAY ARRAY[''public'',''site''] LOOP IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = s) THEN EXECUTE format(''GRANT SELECT ON ALL SEQUENCES IN SCHEMA %I TO mimamsa_backup'', s); EXECUTE format(''ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT SELECT ON SEQUENCES TO mimamsa_backup'', s); END IF; END LOOP; END$g$;'
    $pgb = Get-PgBin; if (-not $pgb) { throw "PostgreSQL 18 is not installed" }
    $env:PGPASSWORD = Role-Pw $Owner
    try { $sql | & (Join-Path $pgb 'psql.exe') -h 127.0.0.1 -U $Owner -d $DbName -v ON_ERROR_STOP=1 -q -f - 2>$null | Out-Null; $code = $LASTEXITCODE }
    finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
    if ($code -ne 0) { throw "granting the backup role read access to sequences failed" }
}
# Restricted-material register: the web refuses to start unless the register file matches the ACTIVE generation's pin,
# and loads it again for the target of an activation or rollback. Every register is archived by hash
# (config\registers\<sha256>.json), and the file the web reads is switched to the generation it is about to use.
function Register-File { Join-Path $Cfg 'restricted_material.json' }
function Save-Register([string]$file) {
    $d = Join-Path $Cfg 'registers'; New-Item -ItemType Directory -Force $d | Out-Null
    $h = (Get-FileHash -Algorithm SHA256 $file).Hash.ToLower()
    $t = Join-Path $d "$h.json"; if (-not (Test-Path $t)) { Copy-Item $file $t }
    $h
}
function Set-RegisterFor([string]$gen) {
    $rel = Get-Content -Raw (Join-Path $Site "generations\$gen\release\RELEASE.json") | ConvertFrom-Json
    $want = $rel.restricted_material.config_sha256
    if (-not $want) { return }
    $cur = Register-File
    if ((Test-Path $cur) -and (Get-FileHash -Algorithm SHA256 $cur).Hash.ToLower() -eq $want) { return }
    $a = Join-Path $Cfg "registers\$want.json"
    if (-not (Test-Path $a)) { throw "the restricted-material register $want pinned by generation $gen is not held (config\registers); supply the bundle that carries it" }
    $tmp = "$cur.tmp"; Copy-Item -Force $a $tmp; Move-Item -Force $tmp $cur
}
# the register a release pins (RELEASE.json restricted_material.config_sha256): from the archive, the bundle or the file
# in place, whichever has that hash (a restored backup brings the archive of the registers its generations used)
function Register-ForRelease([string]$release) {
    $want = (Get-Content -Raw (Join-Path $release 'RELEASE.json') | ConvertFrom-Json).restricted_material.config_sha256
    $cands = @((Join-Path $Cfg "registers\$want.json"), (Join-Path $Bundle 'importer\config\restricted_material.json'), (Register-File))
    foreach ($c in $cands) {
        if ((Test-Path $c) -and (Get-FileHash -Algorithm SHA256 $c).Hash.ToLower() -eq $want) { [void](Save-Register $c); return $c }
    }
    throw "the restricted-material register $want pinned by release $release is not held (config\registers, this bundle); supply the bundle that carries it. Nothing was imported."
}
# Capabilities of the application that is (or, in this run, will be) installed: the bundle's when this run installs its
# application (Install; an update that changes it), otherwise the installed record's. Never the bundle's alone: an
# update that leaves an older application in place must not assume what only a newer one does.
$script:AppFromBundle = $false
function App-Capabilities {
    if ($script:AppFromBundle) { return @($Meta.capabilities) }
    $i = Get-Installed
    if ($i -and $i.capabilities) { return @($i.capabilities) }
    @()
}
function Assert-GenerationChange([string]$what) {
    # A generation change goes through the web service's activation pipe. The R1-RC3 web admits only its own service
    # identity on that pipe, so an operator-run activation client is refused. From R1.1 (register 5.6) the web admits
    # the SIDs in Mimamsa__Activation__AllowedSids, which Setup sets to BUILTIN\Administrators; such an application's
    # bundle declares the capability below. Without it, generation changes are refused here, before anything changes.
    if ((App-Capabilities) -notcontains 'activation-pipe-maintenance-identity') {
        throw "GENERATION_CHANGE_UNAVAILABLE: this application does not admit the maintenance identity on its activation pipe (R1.1 item 5.6), so $what cannot run on a service installation. Nothing was changed; the current generation keeps serving."
    }
}
function Invoke-Change([string]$cmd, [string]$to) {
    Assert-GenerationChange "$cmd to $to"
    # runbook section 2/3: restart, change; on RESTART_REQUIRED or PARTICIPANT_NOT_PREPARED restart once and repeat once.
    # The web restarts on the ACTIVE generation's register; the target's register is put in place for the change.
    $from = (Get-ActivationStatus).knowledge
    function Attempt {
        if ($from) { Set-RegisterFor $from }
        Restart-Web
        Set-RegisterFor $to
        Invoke-Json $Act (@($cmd) + (Activation-Args $to))
    }
    $r = Attempt
    if ($r.Code -ne 0 -and $r.Out.code -in @('RESTART_REQUIRED', 'PARTICIPANT_NOT_PREPARED')) {
        Say "  $cmd refused with $($r.Out.code): restarting the web service and repeating once (runbook)" Yellow
        $r = Attempt
    }
    # not changed: the web keeps (and restarts on) the generation that is still active
    if ($r.Code -ne 0 -and $from) { Set-RegisterFor $from }
    $r
}
# ---- the owner's installation sheet (docs/release/INSTALLATION_SHEET.md): reaches the installer by another route than the media and names
# the bundle, the first exclusion media and every signing key by purpose. Its values are kept in the machine's registry, where only
# administrators write whatever folders were chosen, and never in config\, which a restore replaces with the backup's copy.
$SheetNames = @('site', 'bundle', 'exclusion.TRUST_LIST.json', 'exclusion.u.json', 'exclusion.u.sig', 'exclusion.sequence', 'exclusion.key.register', 'exclusion.key.trust_list', 'corpus.key.release')
# a list may carry keys for other purposes too; without the entry it must have none
$SheetOptional = @('exclusion.key.release', 'corpus.key.register', 'corpus.key.trust_list')
# decided by the sheet for a production site; every program then reads it from the site itself (SITE_KIND)
function Site-Mode { if ($script:Sheet -and $script:Sheet.site -ceq 'production') { 'production' } else { 'development' } }
$SheetKey = 'HKLM:\SOFTWARE\Mimamsa\Setup'
function Get-SheetRecord { (Get-ItemProperty -LiteralPath $SheetKey -Name InstallationSheet -ErrorAction SilentlyContinue).InstallationSheet }
function Set-SheetRecord([string]$json) {
    if (-not (Test-Path -LiteralPath $SheetKey)) { New-Item -Path $SheetKey -Force | Out-Null }
    Set-ItemProperty -LiteralPath $SheetKey -Name InstallationSheet -Value $json
}
function Sheet-Json { $script:Sheet | Select-Object -Property ($SheetNames + $SheetOptional) | ConvertTo-Json -Depth 4 -Compress }
function Read-Sheet([string]$file) {
    $lines = @([IO.File]::ReadAllLines($file) | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
    if (-not $lines.Count -or $lines[0] -cne 'MIMAMSA INSTALLATION SHEET 1') { throw "SHEET_FORMAT: the first line must be MIMAMSA INSTALLATION SHEET 1" }
    $v = [ordered]@{}
    foreach ($l in @($lines | Select-Object -Skip 1)) {
        if ($l -notmatch '^([A-Za-z_.]+)\s*=\s*(.+)$') { throw "SHEET_FORMAT: a line is not 'name = value'" }
        $n = $Matches[1]; $x = $Matches[2]
        if (($SheetNames + $SheetOptional) -cnotcontains $n) { throw "SHEET_FORMAT: unknown entry '$n'" }
        if ($v.Contains($n)) { throw "SHEET_FORMAT: '$n' is written twice" }
        if ($n -eq 'site') { if ($x -cnotin @('production', 'development')) { throw "SHEET_FORMAT: site must be production or development" }; $v[$n] = $x; continue }
        if ($n -eq 'exclusion.sequence') { if ($x -cnotmatch '^[1-9][0-9]{0,9}$') { throw "SHEET_VALUE: 'exclusion.sequence' must be a whole number" }; $v[$n] = [int64]$x; continue }
        # the values are copied from paper: spaces between groups and capital letters are allowed, a shortened value is not
        $h = @($x -split ',' | ForEach-Object { ($_ -replace '\s', '').ToLowerInvariant() })
        if (@($h | Where-Object { $_ -cnotmatch '^[0-9a-f]{64}$' }).Count) { throw "SHEET_VALUE: '$n' must be 64 characters 0-9 a-f" }
        if ($n -notlike '*.key.*' -and $h.Count -ne 1) { throw "SHEET_VALUE: '$n' takes one value" }
        $v[$n] = if ($n -like '*.key.*') { ,@($h | Sort-Object -Unique) } else { $h[0] }
    }
    $missing = @($SheetNames | Where-Object { -not $v.Contains($_) })
    if ($missing.Count) { throw "SHEET_INCOMPLETE: missing $($missing -join ', ')" }
    [pscustomobject]$v
}
function Sheet-Keys($s, [string[]]$lists) { (@($SheetNames + $SheetOptional | Where-Object { $_ -like '*.key.*' -and $lists -ccontains $_.Split('.')[0] } | Sort-Object) | ForEach-Object { "$_=$(@($s.$_ | Where-Object { $_ } | Sort-Object) -join ',')" }) -join ';' }
function Full-Path([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p).TrimEnd('\') }
function Is-Under([string]$p, [string]$root) { $root -and ((Full-Path $p) + '\').StartsWith((Full-Path $root) + '\', [StringComparison]::OrdinalIgnoreCase) }
# Before any step that uses this bundle's files. No sheet: a development installation works as before. A site that was installed with a
# sheet never goes on without one. The record belongs to the installed data: when those are gone, a new installation starts from its own sheet.
function Assert-Sheet {
    $rec = Get-SheetRecord; $kept = if ($rec -and (Test-Path -LiteralPath $InstallJson)) { $rec | ConvertFrom-Json } else { $null }
    if ($InstallSheet) {
        foreach ($m in @($Bundle, $ExclusionMedia) + $CorpusMedia + @($BaseCorpusMedia, $BackupPath)) {
            if ($m -and (Is-Under $InstallSheet $m)) { throw "SHEET_ON_MEDIA: the sheet must not come from the media it checks ($m). Type it from the owner's paper copy." }
        }
        $s = Read-Sheet $InstallSheet
        if ($kept -and $kept.site -cne $s.site) { throw "SHEET_SITE_CHANGED: this site was installed as '$($kept.site)'; a site never changes its kind" }
        # the keys for exclusions change only by the owner-signed list the site itself checked (AcceptTrustList renews the record); the keys
        # of the library's own list come with another bundle, which the owner's sheet names
        $fixed = @('exclusion') + @(if ($kept -and $kept.bundle -ceq $s.bundle) { 'corpus' })
        if ($kept -and (Sheet-Keys $kept $fixed) -cne (Sheet-Keys $s $fixed)) { throw "SHEET_KEYS_CHANGED: the sheet names other signing keys than this site has. A key is replaced with the owner-signed trust list: -Step AcceptTrustList." }
    } elseif ($kept) { $s = $kept }
    elseif (-not $IsDev) { throw "SHEET_REQUIRED: a production-signed bundle is installed only with the owner's sheet (-InstallSheet)" }
    else { $script:Sheet = $null; return }
    if ($s.bundle -cne $script:BundleId) { throw "SHEET_BUNDLE: this bundle is not the one on the sheet (bundle $script:BundleId, sheet $($s.bundle)). Do not install from this copy." }
    if (($s.site -ceq 'production') -eq $IsDev) { throw "SHEET_SITE: the sheet says a $($s.site) site, the bundle is signed $($Meta.signing.class). Nothing is installed." }
    if ($s.site -ceq 'production') { throw "PRODUCTION_NOT_AVAILABLE: production sites are not released for installation yet; the owner decides (docs/release/R11_PRODUCTION_INSTALL_MODE_PROPOSAL.md). Nothing is installed." }
    if ($ExclusionMedia) {
        foreach ($f in 'TRUST_LIST.json', 'u.json', 'u.sig') {
            $p = Join-Path $ExclusionMedia $f
            if (-not (Test-Path -LiteralPath $p)) { throw "SHEET_EXCLUSION: $f is missing from the exclusion media" }
            if ((Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLowerInvariant() -cne $s."exclusion.$f") { throw "SHEET_EXCLUSION: $f is not the file on the sheet. Nothing is imported." }
        }
    }
    $script:Sheet = $s
}
function Save-Sheet {
    if (-not $script:Sheet) { return }
    Set-SheetRecord (Sheet-Json)
}
# Corpus trust lists are archived by hash (config\trust-lists\<sha256>.json; backups carry config\, so a restore brings
# back the lists later updates installed). Imports use the newest list by sequence among this bundle's and the archive's.
function Save-TrustList([string]$file) {
    $d = Join-Path $Cfg 'trust-lists'; New-Item -ItemType Directory -Force $d | Out-Null
    $h = (Get-FileHash -Algorithm SHA256 $file).Hash.ToLower()
    $t = Join-Path $d "$h.json"; if (-not (Test-Path $t)) { Copy-Item $file $t }
}
function Trust-List {
    $c = @(Join-Path $Bundle 'corpus\trust\trust_list.json') + @(Get-ChildItem (Join-Path $Cfg 'trust-lists') -Filter *.json -ErrorAction SilentlyContinue | ForEach-Object FullName) +
         @(Join-Path $Cfg 'trust_list.json')
    $best = $null; $seq = -1
    foreach ($f in $c) {
        if (-not (Test-Path $f)) { continue }
        $q = [int64](Get-Content -Raw $f | ConvertFrom-Json).sequence
        if ($q -gt $seq) { $best = $f; $seq = $q }
    }
    if (-not $best) { throw "no corpus trust list in the bundle or the installation" }
    $best
}
function Get-PgBin {
    foreach ($k in (Get-ChildItem 'HKLM:\SOFTWARE\PostgreSQL\Installations' -ErrorAction SilentlyContinue)) {
        $p = Get-ItemProperty $k.PSPath
        if ("$($p.Version)" -like '18*' -and (Test-Path (Join-Path $p.'Base Directory' 'bin\psql.exe'))) { return (Join-Path $p.'Base Directory' 'bin') }
    }
    $d = Join-Path $env:ProgramFiles 'PostgreSQL\18\bin'
    if (Test-Path (Join-Path $d 'psql.exe')) { return $d }
    $null
}

# ------------------------------------------------------------------------------------------------ Verify (read-only)
function Step-Verify {
    Say "Verifying every file of the bundle against SHA256SUMS (this reads the whole bundle)..." Cyan
    $sumsPath = Join-Path $Bundle 'SHA256SUMS'
    $script:BundleId = (Get-FileHash -Algorithm SHA256 $sumsPath).Hash.ToLower()
    $want = @{}
    foreach ($line in [IO.File]::ReadAllLines($sumsPath)) {
        if ($line -match '^([0-9a-f]{64}) [ *](.+)$') { $want[$Matches[2]] = $Matches[1] } elseif ($line.Trim()) { throw "malformed SHA256SUMS line" }
    }
    $bad = New-Object System.Collections.Generic.List[string]; $n = 0
    foreach ($rel in $want.Keys) {
        $p = Join-Path $Bundle ($rel -replace '/', '\')
        if (-not (Test-Path -LiteralPath $p)) { $bad.Add("missing: $rel"); continue }
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLower() -ne $want[$rel]) { $bad.Add("changed: $rel") }
        $n++; if ($n % 2000 -eq 0) { Say "  $n / $($want.Count)" }
    }
    # a junction or link would bring files from elsewhere that no list names
    foreach ($l in @(Get-Item -LiteralPath $Bundle -Force) + @(Get-ChildItem -LiteralPath $Bundle -Recurse -Force) | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }) { $bad.Add("link: $($l.FullName)") }
    $root = (Resolve-Path $Bundle).Path.TrimEnd('\') + '\'
    foreach ($f in Get-ChildItem -LiteralPath $Bundle -Recurse -File -Force) {
        $rel = $f.FullName.Substring($root.Length) -replace '\\', '/'
        if ($rel -ne 'SHA256SUMS' -and -not $want.ContainsKey($rel)) { $bad.Add("unlisted: $rel") }
    }
    # each component's own manifest must agree with the bundle manifest
    foreach ($c in $Meta.components) {
        if ($c.kind -ne 'tree' -or -not $c.path) { continue }
        $m = $c.identity_basis.Substring(7).TrimEnd(')')
        $inner = Join-Path $Bundle (Join-Path $c.path $m)
        if ((Get-FileHash -Algorithm SHA256 $inner).Hash.ToLower() -ne $c.identity) { $bad.Add("component identity: $($c.name)"); continue }
        foreach ($line in [IO.File]::ReadAllLines($inner)) {
            if ($line -match '^([0-9a-f]{64}) [ *](.+)$' -and $want["$($c.path)/$($Matches[2] -replace '\\','/')"] -ne $Matches[1]) { $bad.Add("component manifest: $($c.name) $($Matches[2])") }
        }
    }
    if ($bad.Count) { $bad | Select-Object -First 20 | ForEach-Object { Say "  $_" Red }; Log 'Verify' 'FAIL' @{ problems = $bad.Count }; throw "bundle verification FAILED ($($bad.Count) problems). Do not install from this copy." }
    Say "Bundle verified: $($want.Count + 1) files; bundle id $script:BundleId" Green
    Say "Release $($Meta.release) ($($Meta.kind)); status $($Meta.status); signing $($Meta.signing.class)" Green
    if ($Meta.status -ne 'COMPLETE') { Say "This bundle is INCOMPLETE and must not be issued: $($Meta.status)" Red }
    Log 'Verify' 'PASS'
}

# ------------------------------------------------------------------------------------------- Prerequisites (read-only)
function Get-PrereqState {
    $r = [ordered]@{}
    $os = [Environment]::OSVersion.Version
    $r['Windows x64 (10.0.19041 or later)'] = [Environment]::Is64BitOperatingSystem -and $os.Build -ge 19041
    $r['Administrator rights'] = Test-Admin
    $dn = Join-Path $env:ProgramFiles 'dotnet\dotnet.exe'
    $rt = if (Test-Path $dn) { & $dn --list-runtimes 2>$null } else { @() }
    $r['.NET 10 runtime (Microsoft.NETCore.App 10.x)'] = [bool]($rt | Where-Object { $_ -match '^Microsoft\.NETCore\.App 10\.' })
    $r['ASP.NET Core 10 runtime (Microsoft.AspNetCore.App 10.x)'] = [bool]($rt | Where-Object { $_ -match '^Microsoft\.AspNetCore\.App 10\.' })
    $vc = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
    if (-not $vc) { $vc = Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue }
    $r['Visual C++ v14 x64 runtime'] = [bool]($vc -and $vc.Installed -eq 1)
    $r['PostgreSQL 18'] = [bool](Get-PgBin)
    $drive = (Split-Path -Qualifier $DataRoot)
    $free = (Get-PSDrive ($drive.TrimEnd(':'))).Free
    $need = [int64]0; foreach ($c in $Meta.components) { if ($c.bytes) { $need += [int64]$c.bytes } }
    $need = [int64]($need * 3)
    $r["Free disk on $drive (about $([math]::Round($need/1GB,1)) GB needed)"] = $free -ge $need
    $mem = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory * 1KB
    $r["Free memory at least 4 GiB (now $([math]::Round($mem/1GB,1)) GiB)"] = $mem -ge 4GB
    $r
}
function Step-Prerequisites {
    Say "Prerequisite check (read-only):" Cyan
    $s = Get-PrereqState
    foreach ($k in $s.Keys) { Say ("  [{0}] {1}" -f $(if ($s[$k]) { ' OK ' } else { 'MISS' }), $k) $(if ($s[$k]) { 'Green' } else { 'Yellow' }) }
    $pj = Join-Path $Bundle 'prerequisites\PREREQUISITES.json'
    if (Test-Path $pj) {
        foreach ($i in (Get-Content -Raw $pj | ConvertFrom-Json).items) {
            Say ("  bundled installer: {0} {1} [{2}]" -f $i.name, $i.version, $i.status) $(if ($i.status -eq 'PRESENT') { 'Gray' } else { 'Red' })
        }
    }
    Log 'Prerequisites' 'REPORTED' @{ state = $s }
    $s
}
function Step-InstallPrerequisites([switch]$Upgrade) {
    # -Upgrade (ApplyUpdate): the bundled runtime installers (.NET, ASP.NET Core, VC++) also run when a runtime of the same
    # major version is present, so a newer patch the updated application needs is installed in place. PostgreSQL is never
    # re-run over an existing cluster.
    Assert-Mutating 'Installing prerequisites'
    $pj = Join-Path $Bundle 'prerequisites\PREREQUISITES.json'
    $items = (Get-Content -Raw $pj | ConvertFrom-Json).items
    $state = Get-PrereqState
    foreach ($i in $items) {
        if ($i.status -ne 'PRESENT') { throw "the bundle lacks $($i.name): this bundle is incomplete" }
        if ($i.kind -in @('bundled-runtime', 'bundled-wheels')) { Say "  $($i.name): unpacked privately by the Install step" Gray; continue }
        if ($i.check -and $state[$i.check] -and -not ($Upgrade -and $i.check -match 'runtime')) { Say "  $($i.name): already present" Green; continue }
        $f = Join-Path $Bundle "prerequisites\$($i.file)"
        if ((Get-FileHash -Algorithm SHA256 $f).Hash.ToLower() -ne $i.sha256) { throw "$($i.file) does not match its recorded hash" }
        if ($PSCmdlet.ShouldProcess($i.name, "run $($i.file) $($i.silent_args)")) {
            if ($i.silent_args) { $p = Start-Process -FilePath $f -ArgumentList $i.silent_args -Wait -PassThru }
            else { Say "  $($i.name): the vendor installer opens now. $($i.operator_note)" Yellow; $p = Start-Process -FilePath $f -Wait -PassThru }
            if ($p.ExitCode -notin @(0, 3010)) { throw "$($i.name) installer exited $($p.ExitCode)" }
            Say "  $($i.name): installed (exit $($p.ExitCode))" Green
            Log 'InstallPrerequisites' 'INSTALLED' @{ item = $i.name; exit = $p.ExitCode }
        }
    }
}

# ------------------------------------------------------------------------------------------------ Install
# Bytes everything Install copies to the application volume: the installer's web and activation publish folders, the model, importer source, setup tools
# and the unpacked Python runtime and libraries (exact uncompressed sizes from the archives). The unpack is staged under
# the data root first. Checked per destination volume, combined, with the install headroom, before anything is written.
function Assert-PayloadSpace {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    function DirBytes([string]$d) { [int64](Get-ChildItem -LiteralPath $d -Recurse -File -Force | Measure-Object Length -Sum).Sum }
    function ZipBytes([string]$z) { $a = [IO.Compression.ZipFile]::OpenRead($z); try { [int64]($a.Entries | Measure-Object Length -Sum).Sum } finally { $a.Dispose() } }
    $unpack = [int64]0
    foreach ($z in @(Get-ChildItem (Join-Path $Bundle 'prerequisites') -Filter 'python-*-embed-amd64.zip') + @(Get-ChildItem (Join-Path $Bundle 'prerequisites\wheels') -Filter '*.whl' -ErrorAction SilentlyContinue)) { $unpack += ZipBytes $z.FullName }
    # the installer's web and activation publish folders are included so the volume holds everything together
    $app = (DirBytes (Join-Path $Bundle 'app\bin\web')) + (DirBytes (Join-Path $Bundle 'app\bin\activation')) + (DirBytes (Join-Path $Bundle 'app\model')) + $(if (Test-Path (Join-Path $Bundle 'app\meaning')) { DirBytes (Join-Path $Bundle 'app\meaning') } else { [int64]0 }) + (DirBytes (Join-Path $Bundle 'importer')) + (DirBytes (Join-Path $Bundle 'setup')) + $unpack
    $need = @{}
    foreach ($e in @(@($AppDir, $app), @($DataRoot, $unpack))) {
        $v = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($e[0])); $need[$v] = [int64]$need[$v] + $e[1]
    }
    foreach ($v in $need.Keys) {
        $want = [int64]([double]$need[$v] * 1.1)
        $free = [int64](New-Object IO.DriveInfo $v).AvailableFreeSpace
        if ($free -lt $want) { throw ("not enough space on {0}: the application, model, importer, setup and Python runtime need {1:N1} GB with headroom, {2:N1} GB is free. Nothing was installed." -f $v, ($want / 1GB), ($free / 1GB)) }
        Say ("  payload space on {0}: {1:N1} GB needed, {2:N1} GB free" -f $v, ($want / 1GB), ($free / 1GB))
    }
}
function Expand-Python {
    $zip = Get-ChildItem (Join-Path $Bundle 'prerequisites') -Filter 'python-*-embed-amd64.zip' | Select-Object -First 1
    if (-not $zip) { throw "the bundled Python runtime is missing" }
    $tmp = Join-Path $DataRoot 'scratch\python-unpack'
    if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
    Expand-Archive -Force $zip.FullName (Join-Path $tmp 'python')
    foreach ($w in Get-ChildItem (Join-Path $Bundle 'prerequisites\wheels') -Filter '*.whl') {
        $z = Join-Path $tmp ($w.BaseName + '.zip'); Copy-Item $w.FullName $z -Force
        Expand-Archive -Force $z (Join-Path $tmp 'libs'); Remove-Item $z
    }
    Replace-Dir (Join-Path $tmp 'python') (Join-Path $AppDir 'python')
    Replace-Dir (Join-Path $tmp 'libs') (Join-Path $AppDir 'python-libs')
    Remove-Item -Recurse -Force $tmp
}
function Step-Install {
    Assert-Mutating 'Install'
    $pg = Get-PgBin; if (-not $pg) { throw "PostgreSQL 18 is not installed (run -Step InstallPrerequisites)" }
    $prev = Get-Installed
    if ($prev -and $prev.bundle_id -ne $script:BundleId) {
        throw "an installation from bundle $($prev.release) $($prev.bundle_id) exists under $DataRoot. Apply an update bundle built on it, or uninstall it first. Nothing was changed."
    }
    Assert-PayloadSpace
    if ($ManualStore) { Assert-ManualStore $ManualStore }
    $script:AppFromBundle = $true
    if (-not $PSCmdlet.ShouldProcess("$InstallRoot and $DataRoot", 'install Mimamsa (services, ACLs, firewall rule, database)')) { return }
    Save-Sheet
    $roots = [ordered]@{ application = $AppDir }
    foreach ($k in 'site', 'text_store', 'search_index', 'vectors', 'uploads', 'config', 'backup', 'logs', 'import', 'scratch') { $roots[$k] = Join-Path $DataRoot $k }
    New-Item -ItemType Directory -Force $Cfg | Out-Null
    $conf = [ordered]@{ format = 'mimamsa-dev-install/1'; mode = (Site-Mode); roots = $roots; headroom_fraction = 0.1; retention = @{ keep_previous = 2 }
                        database = [ordered]@{ name = $DbName; role_prefix = 'mimamsa_'; pg_bin = $pg }
                        # the web stores create their tables in public; backups and the backup role's grants cover both
                        # schemas, as in the accepted restore journeys
                        backup = [ordered]@{ db_schemas = @('public', 'site') } }
    if (-not (Test-Path $InstallJson)) { Write-Text $InstallJson ($conf | ConvertTo-Json -Depth 6) }
    New-Item -ItemType Directory -Force (Split-Path $SettingsFile) | Out-Null
    ([pscustomobject]@{ InstallRoot = $InstallRoot; DataRoot = $DataRoot; Port = $Port; recorded_at = (Get-Date).ToUniversalTime().ToString('o') } |
        ConvertTo-Json) | ForEach-Object { Write-Text $SettingsFile $_ }
    # 1-5: the package's installer (layout, services under virtual accounts, ACLs, firewall)
    $pkg = Join-Path $Bundle 'app'
    Invoke-Installer $pkg (Join-Path $DataRoot 'logs\install-evidence')
    # application payloads the services read: model, importer source, Python runtime, register, setup tools
    Replace-Dir (Join-Path $pkg 'model') (Join-Path $AppDir 'model')
    Install-Meaning $pkg
    Save-ManualStore
    Replace-Dir (Join-Path $Bundle 'importer') (Join-Path $AppDir 'importer-src')
    Replace-Dir (Join-Path $Bundle 'setup') (Join-Path $AppDir 'setup')
    Copy-Item -Force (Join-Path $Bundle 'BUNDLE.json') (Join-Path $AppDir 'BUNDLE.json')
    Expand-Python
    Copy-Item -Force (Join-Path $Bundle 'importer\config\restricted_material.json') (Register-File)
    [void](Save-Register (Register-File))
    Copy-Item -Force (Join-Path $Bundle 'corpus\trust\trust_list.json') (Join-Path $Cfg 'trust_list.json')
    Save-TrustList (Join-Path $Cfg 'trust_list.json')
    # database: a dedicated non-superuser owner role; db-setup then creates the web, backup and loader roles
    New-Item -ItemType Directory -Force $Secrets | Out-Null
    $ownerPwFile = Join-Path $Secrets "$Owner.pw"
    if (-not (Test-Path $ownerPwFile)) { Set-Content -NoNewline -Encoding ASCII $ownerPwFile (New-Password) }
    $env:PGPASSWORD = Read-Secret 'PostgreSQL administrator (postgres) password'
    try {
        $ownerPw = Role-Pw $Owner
        # a role left by an earlier installation (the cluster outlives a clean reinstall) takes the password saved now,
        # as db-setup does for the roles it creates; attributes are reasserted
        $sql = 'DO $m$BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname=''{0}'') THEN CREATE ROLE {0} LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB PASSWORD ''{1}''; ELSE ALTER ROLE {0} LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB PASSWORD ''{1}''; END IF; END$m$;' -f $Owner, (Scram-Verifier $ownerPw)
        $sql | & (Join-Path $pg 'psql.exe') -h 127.0.0.1 -U postgres -d postgres -v ON_ERROR_STOP=1 -q -f - 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "creating the owner role failed" }
        $exists = & (Join-Path $pg 'psql.exe') -h 127.0.0.1 -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DbName'"
        if ("$exists".Trim() -ne '1') { & (Join-Path $pg 'createdb.exe') -h 127.0.0.1 -U postgres -O $Owner $DbName; if ($LASTEXITCODE -ne 0) { throw "createdb failed" } }
        $env:MIMAMSA_PG_ADMIN = Dsn 'postgres' $env:PGPASSWORD
        $env:MIMAMSA_PG_OWNER = Dsn $Owner $ownerPw
        $r = Invoke-Json $Act @('db-setup', '--config', $InstallJson, '--admin-env', 'MIMAMSA_PG_ADMIN', '--owner-env', 'MIMAMSA_PG_OWNER', '--secrets', $Secrets)
        if ($r.Code -ne 0) { throw "db-setup refused: $($r.Out.code) $($r.Out.message)" }
    } finally { Remove-Item Env:PGPASSWORD, Env:MIMAMSA_PG_ADMIN, Env:MIMAMSA_PG_OWNER -ErrorAction SilentlyContinue }
    # the web's tables are NOT created here: a fresh Install must stay an empty restore target (SiteRestore
    # TARGET_NOT_CLEAN). Step-StartService creates them, after LoadCorpus/CreateAdmin or after Restore.
    Grant-BackupSequences
    # control-channel key (random; never printed)
    $ck = Join-Path $Site 'control\channel.key'
    if (-not (Test-Path $ck)) { New-Item -ItemType Directory -Force (Split-Path $ck) | Out-Null; $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); [IO.File]::WriteAllBytes($ck, $b) }
    # backup key (development/test key generated on site, never on the media)
    $bk = Join-Path $Secrets 'backup.key'
    if (-not (Test-Path $bk)) { $r = Invoke-Json $Act @('new-key', '--out', $bk); if ($r.Code -ne 0) { throw "new-key failed" } }
    Set-WebServiceEnvironment
    # re-assert ACLs over everything written above (the installer is idempotent)
    Invoke-Installer $pkg
    Save-Installed ([pscustomobject]@{ bundle_id = $script:BundleId; release = $Meta.release; signing = $Meta.signing.class
        capabilities = @($Meta.capabilities | Where-Object { $_ })
        components = @($Meta.components | ForEach-Object { [pscustomobject]@{ name = $_.name; identity = $_.identity } })
        installed_at = (Get-Date).ToUniversalTime().ToString('o'); pending_update = $null })
    Log 'Install' 'DONE'
    Say "Installed. Next: -Step LoadCorpus" Green
}
function Save-Installed($o) {
    $f = Join-Path $Cfg 'INSTALLED_BUNDLE.json'
    Write-Text "$f.tmp" ($o | ConvertTo-Json -Depth 6)
    Move-Item -Force "$f.tmp" $f
}
function Set-WebServiceEnvironment {
    $kv = [ordered]@{
        # R1.1 5.5: the restricted web role; the owner created the schema (Ensure-WebSchema)
        'Mimamsa__Site' = $Site; 'Mimamsa__Db' = (Dsn $WebRole (Role-Pw $WebRole) $DbName $WebMaxPool); 'Mimamsa__DbSchema' = 'setup'
        'Mimamsa__RestrictedRegister' = (Join-Path $Cfg 'restricted_material.json')
        'Mimamsa__Text__Store' = 'disk'; 'Mimamsa__Text__Dir' = (Join-Path $DataRoot 'text_store\web'); 'Mimamsa__Search__Engine' = 'disk'
        'Mimamsa__Search__IndexDir' = (Join-Path $DataRoot 'search_index\web'); 'Mimamsa__Research__Agent__Enabled' = 'true'
        'Mimamsa__Research__Agent__ModelPath' = (Join-Path $AppDir 'model\cpu-int4-kld-block-128'); 'Mimamsa__Research__Agent__Synthesis' = 'false'
        'Mimamsa__Feedback__Path' = (Join-Path $DataRoot 'uploads\feedback\feedback.jsonl'); 'Mimamsa__Activation__Enabled' = 'true'
        'Mimamsa__Activation__Pipe' = 'mimamsa-activation'; 'Mimamsa__Activation__KeyFile' = (Join-Path $Site 'control\channel.key')
        # R1.1 5.6: the elevated operator's activation tool (BUILTIN\Administrators) may reach the web's pipe; an older
        # web ignores the setting. The channel key and the lock-holder check still apply.
        'Mimamsa__Activation__AllowedSids' = 'S-1-5-32-544'
        'Urls' = "http://127.0.0.1:$Port"
    }
    # R1.1: the evaluated assistant. Its search settings, register and vectors come with the signed release (contract 2.2); the site has the
    # model and the Manual. Every setting the release's profile requires is here, or the web refuses to start.
    # It was evaluated without R1's language model, which would write search queries of its own: that model is not configured here.
    if ($pins = Meaning-Pins) {
        $kv.Remove('Mimamsa__Research__Agent__ModelPath')
        $kv['Mimamsa__Research__Agent__Improved'] = 'true'; $kv['Mimamsa__Research__Agent__Notices'] = 'true'; $kv['Mimamsa__ProvisionView__Enabled'] = 'true'
        $kv['Mimamsa__Research__Agent__Meaning__ModelDir'] = Join-Path $MeaningDir $pins.folder
        $kv['Mimamsa__Research__Agent__Meaning__ModelSha256'] = $pins.model_sha256; $kv['Mimamsa__Research__Agent__Meaning__TokenizerSha256'] = $pins.tokenizer_sha256
    }
    if (Test-Path (Join-Path $ManualDir 'manual_reader.json')) {
        $kv['Mimamsa__Manual__Reader__Enabled'] = 'true'; $kv['Mimamsa__Manual__Reader__StorePath'] = $ManualDir
        $kv['Mimamsa__Manual__Reader__ManifestPath'] = Join-Path $ManualDir 'manual_reader.json'
    }
    if ($IsDev) { $kv['Mimamsa__Activation__DevelopmentTrust'] = 'true' }   # development-signed corpus only (runbook section 7)
    $lines = foreach ($k in $kv.Keys) { "$k=$($kv[$k])" }
    Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\$WebSvc" -Name Environment -Type MultiString -Value $lines
    Protect-ServiceKey
}

# ------------------------------------------------------------------------------------------------ Corpus
function Corpus-Dir { Join-Path $Bundle 'corpus\release' }
function Activation-Args([string]$to) {
    @('--site', $Site, '--to', $to, '--pg-env', 'MIMAMSA_PG_OWNER', '--knowledge-rows', '--development', '--pipe', 'mimamsa-activation',
      '--key', (Join-Path $Site 'control\channel.key'), '--keep-previous', '2', '--headroom', '0.1') | Where-Object { $IsDev -or $_ -ne '--development' }
}
# release id and, for a DELTA, the FULL base it applies to (KNOWLEDGE_RELEASE.json base.base_release_id)
function Release-Info([string]$dir) {
    $k = Get-Content -Raw (Join-Path $dir 'KNOWLEDGE_RELEASE.json') | ConvertFrom-Json
    [pscustomobject]@{ Id = $k.release_id; Base = $(if ($k.base) { $k.base.base_release_id } else { $null }) }
}
# the FULL base media a DELTA needs (the importer verifies them against the bound manifest)
function Base-Media([string]$release, [hashtable]$media) {
    $base = (Release-Info $release).Base
    if (-not $base) { return $null }
    if ($media -and $media.ContainsKey($base)) { return $media[$base] }
    if ($BaseCorpusMedia -and (Release-Info $BaseCorpusMedia).Id -eq $base) { return $BaseCorpusMedia }
    throw "this corpus release is a DELTA on ${base}: supply that FULL release folder with -BaseCorpusMedia and re-run (nothing was imported)"
}
function Import-Corpus([switch]$StageOnly, [string]$Release = (Corpus-Dir), [hashtable]$Media = $null, [string]$DeltaBase = 'active') {
    $argv = @('-I', (Join-Path $AppDir 'setup\import_corpus.py'), '--src', (Join-Path $AppDir 'importer-src'), '--libs', (Join-Path $AppDir 'python-libs'),
              '--site', $Site, '--release', $Release, '--trust', (Trust-List),
              '--register', (Register-ForRelease $Release), '--work', (Join-Path $DataRoot 'scratch\import-work'), '--mode', (Site-Mode))
    if ($script:Sheet) { Save-Sheet; $argv += @('--sheet', [Convert]::ToBase64String($Utf8.GetBytes((Sheet-Json)))) }   # the importer checks the lists it reads, key by key and by hash
    if ($StageOnly) { $argv += '--stage-only' }
    else {
        # first corpus on a new site: the register authority's initial exclusion media (signed exclusion channel)
        if (-not $ExclusionMedia) { throw "LoadCorpus needs -ExclusionMedia <folder>: the register authority's initial exclusion media (TRUST_LIST.json, u.json, u.sig). Nothing was imported." }
        $argv += @('--exclusion-media', $ExclusionMedia)
    }
    $bm = Base-Media $Release $Media
    if ($bm) { $argv += @('--base', $bm, '--delta-base', $DeltaBase) }
    $r = Invoke-Json $Py $argv
    if ($r.Code -ne 0) { throw "corpus import refused: $($r.Raw)" }
    $r.Out
}
function Stage-Generation([string]$gen) {
    Assert-ReleaseNeeds $gen
    $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner); $env:MIMAMSA_PG_LOADER = Dsn 'mimamsa_kr_loader' (Role-Pw 'mimamsa_kr_loader')
    $argv = @('stage', '--config', $InstallJson, '--generation', $gen, '--pg-env', 'MIMAMSA_PG_OWNER', '--loader-env', 'MIMAMSA_PG_LOADER',
              '--contracts', (Join-Path $AppDir 'importer-src\app\contract\fixtures\c16\v2_1\component_contracts'),
              '--contracts-2-2', (Join-Path $AppDir 'importer-src\app\contract\fixtures\c16\v2_2\component_contracts'))
    # the release's vectors are checked by embedding a sample again: with the installed model, from the same words (the Manual's notes included)
    if ($pins = Meaning-Pins) { $argv += @('--meaning-model', (Join-Path $MeaningDir $pins.folder)) }
    if (Test-Path (Join-Path $ManualDir 'manual_reader.json')) { $argv += @('--manual-units', $ManualDir) }
    if ($IsDev) { $argv += '--development' }
    $r = Invoke-Json $Act $argv
    if ($r.Code -ne 0) { throw "stage refused: $($r.Out.code) $($r.Out.message)" }
}
function Step-LoadCorpus {
    Assert-Mutating 'Loading the corpus'
    Step-Verify; Assert-Bound 'LoadCorpus'
    if (-not $PSCmdlet.ShouldProcess($Site, "import and activate corpus release $(($Meta.components | Where-Object name -eq 'corpus').release_id)")) { return }
    if ((Get-Service $WebSvc).Status -ne 'Stopped') { Stop-Service $WebSvc }
    Save-ManualStore; if ($ManualStore) { Set-WebServiceEnvironment }
    try {
        $rid = ($Meta.components | Where-Object name -eq 'corpus').release_id
        # resumable: a generation already imported by an earlier, interrupted run is not imported again (the importer
        # refuses a site that is not new); stage re-verifies its bound files, and init is skipped once the site is
        # initialised (SITE_INIT.json; the journal folder itself is created by the installer's layout)
        if ($rid -and (Test-Path (Join-Path $Site "generations\$rid"))) {
            Say "  generation $rid is already imported: continuing with stage and journal" Yellow
            $res = [pscustomobject]@{ release_id = $rid }
        } else {
            Say "Importing the signed corpus release (signature, hashes and the restricted-material register are checked)..." Cyan
            $res = Import-Corpus
            Say ("  imported {0}: documents {1}" -f $res.release_id, $res.verified.documents) Green
        }
        Stage-Generation $res.release_id
        if (-not (Test-Path (Join-Path $Site 'activation-state\SITE_INIT.json'))) {
            $argv = @('init', '--site', $Site, '--knowledge', $res.release_id); if ($IsDev) { $argv += '--development' }
            $r = Invoke-Json $Act $argv
            if ($r.Code -ne 0) { throw "journal init refused: $($r.Out.code) $($r.Out.message)" }
        }
    } finally { Remove-Item Env:MIMAMSA_PG_OWNER, Env:MIMAMSA_PG_LOADER -ErrorAction SilentlyContinue }
    Invoke-Installer (Join-Path $Bundle 'app')
    Log 'LoadCorpus' 'DONE' @{ generation = $res.release_id }
    Say "Corpus loaded. Next: -Step CreateAdmin, then -Step StartService" Green
}

# A lost or added key for exclusions: the owner's next trust list, signed by a trust_list key the site already has
function Step-AcceptTrustList {
    Assert-Mutating 'Accepting a trust list'
    if (-not $TrustUpdate) { throw "-TrustUpdate <folder> is required: the owner's TRUST_LIST.json and TRUST_LIST.sig" }
    if (-not $PSCmdlet.ShouldProcess($Site, "replace the exclusion trust list with the one in $TrustUpdate")) { return }
    $r = Invoke-Json $Py @('-I', (Join-Path $PSScriptRoot 'accept_trust_list.py'), '--src', (Join-Path $AppDir 'importer-src'), '--libs', (Join-Path $AppDir 'python-libs'),
                           '--site', $Site, '--update', $TrustUpdate, '--mode', (Site-Mode))
    if ($r.Code -ne 0) { throw "trust list refused: $($r.Raw)" }
    if ($script:Sheet) {
        $script:Sheet.'exclusion.TRUST_LIST.json' = $r.Out.sha256
        foreach ($p in 'register', 'release', 'trust_list') { $script:Sheet | Add-Member -Force -NotePropertyName "exclusion.key.$p" -NotePropertyValue @($r.Out.keys.$p) }
        Save-Sheet
    }
    Log 'AcceptTrustList' 'DONE' @{ sequence = $r.Out.sequence; sha256 = $r.Out.sha256 }
    Say "Trust list $($r.Out.sequence) is in force. The next installation sheet must name it: $($r.Out.sha256)" Green
}

# ------------------------------------------------------------------------------------------------ Accounts and service
function Step-CreateAdmin {
    Assert-Mutating 'Creating the first Admin account'
    $user = if ($AdminUser) { $AdminUser } else { Read-Host 'Admin user name' }
    if ($user -notmatch '^[A-Za-z][A-Za-z0-9._-]{2,63}$') { throw "user names are 3-64 characters: letters, digits, . _ -" }
    $p1 = Read-Secret "Password for $user (at least 12 characters)"; $p2 = Read-Secret 'Repeat the password'
    if ($p1 -ne $p2) { throw "the passwords differ" }
    if ($p1.Length -lt 12) { throw "use at least 12 characters" }
    if (-not $PSCmdlet.ShouldProcess($user, 'create Admin account')) { return }
    $env:MIMAMSA_NEW_PASSWORD = $p1; $env:Mimamsa__Db = Dsn $Owner (Role-Pw $Owner)
    try { $out = & $WebExe --add-user $user Admin; if ($LASTEXITCODE -ne 0) { throw "account creation failed" } }
    finally { Remove-Item Env:MIMAMSA_NEW_PASSWORD, Env:Mimamsa__Db -ErrorAction SilentlyContinue; $p1 = $null; $p2 = $null }
    if ("$out".Trim() -eq 'exists') { Say "An account named $user already exists: it was NOT changed (its role may not be Admin)." Yellow }
    else { Say "Admin account ${user}: $out" Green }
    Log 'CreateAdmin' "$out" @{ user = $user }
}
function Step-StartService {
    Assert-Mutating 'Starting the service'
    if ($PSCmdlet.ShouldProcess($WebSvc, 'start')) {
        Ensure-WebSchema; Grant-BackupSequences   # the web role runs no DDL: the owner creates its tables first (5.5; idempotent)
        Start-Service $WebSvc; Say "Started. Open http://127.0.0.1:$Port/ on this computer (allow 35-70 s for start-up)." Green; Log 'StartService' 'STARTED' }
}

# ------------------------------------------------------------------------------------------------ Backup, restore, rollback
function Step-Backup {
    Assert-Mutating 'Backup'
    $dest = if ($BackupPath) { $BackupPath } else { Join-Path $DataRoot "backup\$(Get-Date -Format yyyyMMdd-HHmmss)" }
    if (-not $PSCmdlet.ShouldProcess($dest, 'encrypted site and database backup')) { return }
    Grant-BackupSequences
    $env:MIMAMSA_PG_BACKUP = Dsn 'mimamsa_backup' (Role-Pw 'mimamsa_backup')
    try { $r = Invoke-Json $Act @('backup', '--config', $InstallJson, '--key', (Join-Path $Secrets 'backup.key'), '--db-env', 'MIMAMSA_PG_BACKUP', '--dest', $dest) }
    finally { Remove-Item Env:MIMAMSA_PG_BACKUP -ErrorAction SilentlyContinue }
    if ($r.Code -ne 0) { throw "backup failed: $($r.Out.code) $($r.Out.message)" }
    Say "Backup written to $dest. Keep a copy of $Secrets\backup.key apart from the backup: without it the backup cannot be restored." Green
    Log 'Backup' 'DONE' @{ dest = $dest }
}
function Step-VerifyBackup {
    if (-not $BackupPath) { throw "-BackupPath is required" }
    $r = Invoke-Json $Act @('verify-backup', '--key', (Join-Path $Secrets 'backup.key'), '--backup', $BackupPath)
    if ($r.Code -ne 0) { throw "backup verification FAILED: $($r.Out.code) $($r.Out.message)" }
    Say "Backup verified: $BackupPath" Green; Log 'VerifyBackup' 'PASS' @{ backup = $BackupPath }
}
function Step-Restore {
    # restore onto a CLEAN installation (SiteRestore: TARGET_NOT_CLEAN otherwise): reinstall from the same bundle with
    # -Step Install (do not run LoadCorpus), then restore with the backup's own key. Afterwards the journal-head release
    # (and any other retained release whose media are supplied) is re-imported and staged, then recovered.
    Assert-Mutating 'Restore'
    Step-Verify; Assert-Bound 'Restore'
    if (-not $BackupPath) { throw "-BackupPath is required" }
    if (-not $BackupKey) { throw "-BackupKey is required: the key file saved with the backup (a reinstall generates a new key)" }
    $r = Invoke-Json $Act @('verify-backup', '--key', $BackupKey, '--backup', $BackupPath)
    if ($r.Code -ne 0) { throw "backup verification FAILED: $($r.Out.code) $($r.Out.message)" }
    if (-not $PSCmdlet.ShouldProcess($DataRoot, "restore from $BackupPath onto this clean installation")) { return }
    Stop-Service $WebSvc -ErrorAction SilentlyContinue
    $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
    # checkpoint: once the data are restored, a re-run (after supplying missing media, or after a failed import or stage)
    # resumes re-import, staging and recovery; restoring again would be refused (TARGET_NOT_CLEAN)
    $ckpt = Join-Path $Cfg 'restore-pending.json'
    try {
        if (Test-Path $ckpt) {
            $p = Get-Content -Raw $ckpt | ConvertFrom-Json
            if ($p.backup -ne $BackupPath) { throw "a restore from $($p.backup) is part-way (data restored, recovery pending): re-run -Step Restore with -BackupPath $($p.backup)" }
            Say "Resuming the restore from $($p.backup): data already restored; re-importing, staging and recovering" Yellow
            $head = $p.head; $retained = @($p.retained) | Where-Object { $_ }
        } else {
            $r = Invoke-Json $Act @('restore', '--config', $InstallJson, '--key', $BackupKey, '--backup', $BackupPath, '--db-env', 'MIMAMSA_PG_OWNER', '--secrets', $Secrets)
            if ($r.Code -ne 0) {
                $hint = if ($r.Out.code -eq 'TARGET_NOT_CLEAN') { ' Restore needs a clean installation: uninstall, delete the data folders and database, run -Step Install, then -Step Restore.' } else { '' }
                throw "restore refused: $($r.Out.code) $($r.Out.message).$hint"
            }
            # the restore result names what must be re-imported: on a clean reinstall no generation exists yet and the
            # ACTIVE pointer stays absent until recovery, so the activation status cannot supply the head
            $retained = @($r.Out.retained_set) | Where-Object { $_ } | Select-Object -Unique
            $head = $r.Out.journal_head.knowledge
            if (-not $head) { throw "the restore result names no journal-head release; nothing was re-imported (the restored data are kept). Result: $($r.Raw)" }
            $tmp = "$ckpt.tmp"
            ([pscustomobject]@{ backup = $BackupPath; head = $head; retained = @($retained); restored_at = (Get-Date).ToUniversalTime().ToString('o') } |
                ConvertTo-Json) | ForEach-Object { Write-Text $tmp $_ }
            Move-Item -Force $tmp $ckpt
        }
        # media for re-import: this bundle's corpus plus any -CorpusMedia release folders, matched by release id
        $media = @{}
        foreach ($d in @((Corpus-Dir)) + $CorpusMedia + @($BaseCorpusMedia | Where-Object { $_ })) {
            $id = (Get-Content -Raw (Join-Path $d 'KNOWLEDGE_RELEASE.json') | ConvertFrom-Json).release_id
            $media[$id] = $d
        }
        if (-not $media.ContainsKey($head)) { throw "the journal-head release $head is needed to serve; supply its release folder with -CorpusMedia and re-run -Step Restore with the same -BackupPath (the restored data are kept; it resumes)" }
        # a DELTA generation needs its FULL base imported first (base policy "retained": nothing is active yet)
        $order = [System.Collections.Generic.List[string]]::new()
        function Add-WithBase([string]$g) {
            if ($order.Contains($g) -or -not $media.ContainsKey($g)) { return }
            $b = (Release-Info $media[$g]).Base
            if ($b) { if (-not $media.ContainsKey($b)) { throw "retained release $g is a DELTA on $b; supply $b with -CorpusMedia or -BaseCorpusMedia" }; Add-WithBase $b }
            $order.Add($g)
        }
        foreach ($g in @($head) + @($retained | Where-Object { $_ -ne $head })) {
            if (-not $media.ContainsKey($g)) { Say "  retained release ${g}: no media supplied, so it is not a rollback target until re-imported" Yellow; continue }
            Add-WithBase $g
        }
        foreach ($g in $order) {
            if (-not (Test-Path (Join-Path $Site "generations\$g"))) { [void](Import-Corpus -StageOnly -Release $media[$g] -Media $media -DeltaBase 'retained') }
            Stage-Generation $g
            $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
        }
        $argv = @('recover', '--site', $Site, '--pg-env', 'MIMAMSA_PG_OWNER', '--knowledge-rows'); if ($IsDev) { $argv += '--development' }
        $rc = Invoke-Json $Act $argv
        if ($rc.Code -ne 0 -or $rc.Out.state -ne 'OPEN') { throw "recover did not reach OPEN: $($rc.Raw). Fix the cause and re-run -Step Restore with the same -BackupPath: it resumes" }
        Set-RegisterFor $head           # the web starts on the head generation, with the register it pins
        Remove-Item -Force $ckpt
    } finally { Remove-Item Env:MIMAMSA_PG_OWNER, Env:MIMAMSA_PG_LOADER -ErrorAction SilentlyContinue }
    Copy-Item -Force $BackupKey (Join-Path $Secrets 'backup.key')
    Invoke-Installer (Join-Path $Bundle 'app')
    Say "Restored and recovered (generation $head, state OPEN). Start the service with -Step StartService and check -Step Status." Green
    Log 'Restore' 'DONE' @{ backup = $BackupPath; head = $head }
}
function Get-ActivationStatus {
    $argv = @('status', '--site', $Site); if ($IsDev) { $argv += '--development' }
    (Invoke-Json $Act $argv).Out
}
function Step-Rollback {
    Assert-Mutating 'Rollback'
    Assert-GenerationChange 'Rollback'
    $st = Get-ActivationStatus
    $others = @($st.installed | Where-Object { $_ -ne $st.knowledge })
    if (-not $others.Count) { throw "there is no other installed generation to roll back to (active: $($st.knowledge))" }
    if (-not $ToGeneration) { throw "name the generation with -ToGeneration. Active: $($st.knowledge). Installed: $($others -join ', ')" }
    if ($others -notcontains $ToGeneration) { throw "$ToGeneration is not an installed generation. Installed: $($others -join ', ')" }
    $prev = $ToGeneration
    if (-not $PSCmdlet.ShouldProcess("$($st.knowledge) -> $prev", 'roll back (restart, rollback, restart; runbook section 3)')) { return }
    $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
    try { $r = Invoke-Change 'rollback' $prev } finally { Remove-Item Env:MIMAMSA_PG_OWNER -ErrorAction SilentlyContinue }
    if ($r.Code -ne 0) { throw "rollback refused: $($r.Out.code) $($r.Out.message). The current generation keeps serving." }
    Restart-Web
    Say "Rolled back to $prev." Green; Log 'Rollback' 'DONE' @{ to = $prev }
}

# ------------------------------------------------------------------------------------------------ Update
function Step-ApplyUpdate {
    Assert-Mutating 'Applying an update'
    if ($Meta.kind -ne 'update') { throw "this is a full bundle; use the Install steps" }
    $inst = Get-Content -Raw (Join-Path $Cfg 'INSTALLED_BUNDLE.json') | ConvertFrom-Json
    # version binding: the update applies only to the bundle it was built on, or resumes its own interrupted run
    $resuming = $inst.pending_update -and $inst.pending_update.bundle_id -eq $script:BundleId
    if (-not $resuming -and $inst.bundle_id -ne $Meta.applies_to.bundle_id) {
        throw "this update applies to bundle $($Meta.applies_to.bundle_id); the installed bundle is $($inst.bundle_id). Nothing was changed."
    }
    if (-not $resuming -and $inst.pending_update) { throw "another update ($($inst.pending_update.bundle_id)) is part-applied: finish it with its own bundle, or -Step Restore" }
    $changed = @($Meta.components | Where-Object { -not $_.unchanged_from_base } | ForEach-Object name)
    # a corpus change activates a generation: refused before any component is touched if this application cannot
    if ($changed -contains 'application') { $script:AppFromBundle = $true }   # applied before the corpus below
    if ($changed -contains 'corpus') { Assert-GenerationChange 'a corpus update' }
    if ($ManualStore) { Assert-ManualStore $ManualStore }
    if (-not $PSCmdlet.ShouldProcess(($changed -join ', '), 'apply update')) { return }
    Save-Sheet      # whatever this update changes: from here on the site belongs to this bundle's sheet, a resumed run too
    Say "Back up first (-Step Backup) and keep the backup key: an application failure is reverted automatically, a corpus change can be rolled back (-Step Rollback), and a damaged installation is rebuilt by a clean reinstall plus -Step Restore." Yellow
    if (-not $resuming) { $inst | Add-Member -Force pending_update ([pscustomobject]@{ bundle_id = $script:BundleId; release = $Meta.release; done = @() }); Save-Installed $inst }
    function Done([string]$n) { $inst.pending_update.done = @($inst.pending_update.done) + $n; Save-Installed $inst }
    function IsDone([string]$n) { @($inst.pending_update.done) -contains $n }

    # system runtimes first: the updated application may need them (installers run only for what is missing)
    if ($changed -contains 'prerequisites' -and -not (IsDone 'prerequisites')) { Step-InstallPrerequisites -Upgrade; Expand-Python; Done 'prerequisites' }
    Save-ManualStore      # before the web starts on, or is asked to serve, a release that needs it
    if ($ManualStore -and ($changed -notcontains 'application' -or (IsDone 'application'))) { Set-WebServiceEnvironment; Restart-Web }
    if ($changed -contains 'application' -and -not (IsDone 'application')) {
        # keep the running binaries; on any failure they are put back and the service restarted on them
        $prev = Join-Path $AppDir "previous-$($inst.bundle_id.Substring(0,12))"
        if (Test-Path $prev) { Remove-Item -Recurse -Force $prev }
        New-Item -ItemType Directory -Force $prev | Out-Null
        foreach ($d in 'web', 'activation', 'model', 'meaning') { if (Test-Path (Join-Path $AppDir $d)) { Copy-Item -Recurse (Join-Path $AppDir $d) (Join-Path $prev $d) } }
        Stop-Service $WebSvc -ErrorAction SilentlyContinue
        # the previous application's service environment (its database role and settings), put back with its binaries
        $svcKey = "HKLM:\SYSTEM\CurrentControlSet\Services\$WebSvc"
        $prevEnv = (Get-ItemProperty $svcKey -Name Environment -ErrorAction SilentlyContinue).Environment
        try {
            Invoke-Installer (Join-Path $Bundle 'app')
            Replace-Dir (Join-Path $Bundle 'app\model') (Join-Path $AppDir 'model')
            Install-Meaning (Join-Path $Bundle 'app')
            Ensure-WebSchema; Grant-BackupSequences   # the new web's tables, as the owner (5.5)
            Set-WebServiceEnvironment                  # the web role (5.5) and settings a newer application reads (5.6 AllowedSids)
            Start-Service $WebSvc; Wait-Web
        } catch {
            Say "Application update failed ($($_.Exception.Message)): restoring the previous binaries" Red
            Stop-Service $WebSvc -ErrorAction SilentlyContinue
            foreach ($d in 'web', 'activation', 'model', 'meaning') { if (Test-Path (Join-Path $prev $d)) { Replace-Dir (Join-Path $prev $d) (Join-Path $AppDir $d) } }
            if ($prevEnv) { Set-ItemProperty $svcKey -Name Environment -Type MultiString -Value $prevEnv }
            Start-Service $WebSvc
            throw "application update failed and was reverted; the installation is unchanged apart from the pending-update record ($($_.Exception.Message))"
        }
        Done 'application'
    }
    if ($changed -contains 'importer' -and -not (IsDone 'importer')) {
        Replace-Dir (Join-Path $Bundle 'importer') (Join-Path $AppDir 'importer-src')
        # the new register is archived, not put in place: the active generation keeps its own until a change switches
        [void](Save-Register (Join-Path $Bundle 'importer\config\restricted_material.json'))
        Done 'importer'
    }
    if ($changed -contains 'corpus-trust' -and -not (IsDone 'corpus-trust')) { Copy-Item -Force (Join-Path $Bundle 'corpus\trust\trust_list.json') (Join-Path $Cfg 'trust_list.json'); Save-TrustList (Join-Path $Cfg 'trust_list.json'); Done 'corpus-trust' }
    Replace-Dir (Join-Path $Bundle 'setup') (Join-Path $AppDir 'setup')
    if ($changed -contains 'corpus' -and -not (IsDone 'corpus')) {
        $rid = ($Meta.components | Where-Object name -eq 'corpus').release_id
        if (-not (Test-Path (Join-Path $Site "generations\$rid"))) { $res = Import-Corpus -StageOnly; $rid = $res.release_id }
        $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
        try {
          if ((Get-ActivationStatus).knowledge -eq $rid) {
            Say "  generation $rid is already active (an earlier run activated it): not activating again" Yellow
            Set-RegisterFor $rid
          } else {
            Stage-Generation $rid
            $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
            $pf = Invoke-Json $Act (@('preflight') + (Activation-Args $rid))
            if ($pf.Code -ne 0) { throw "activation preflight FAIL: $($pf.Raw). Nothing was activated; free disk space (runbook section 2: prune) and re-run -Step ApplyUpdate." }
            $r = Invoke-Change 'activate' $rid
            if ($r.Code -ne 0) { throw "activation refused: $($r.Out.code) $($r.Out.message). The current generation keeps serving; re-run -Step ApplyUpdate to resume, or see runbook section 2." }
          }
        } finally { Remove-Item Env:MIMAMSA_PG_OWNER -ErrorAction SilentlyContinue }
        Restart-Web
        Done 'corpus'
    }
    # committed: the installed record now names this bundle and every component identity it carries
    $ids = @{}; foreach ($c in $inst.components) { $ids[$c.name] = $c.identity }
    foreach ($c in $Meta.components) { $ids[$c.name] = $c.identity }
    $caps = if ($changed -contains 'application') { @($Meta.capabilities | Where-Object { $_ }) } else { @($inst.capabilities | Where-Object { $_ }) }
    Save-Installed ([pscustomobject]@{ bundle_id = $script:BundleId; release = $Meta.release; signing = $Meta.signing.class
        capabilities = $caps
        components = @($ids.Keys | Sort-Object | ForEach-Object { [pscustomobject]@{ name = $_; identity = $ids[$_] } })
        installed_at = $inst.installed_at; updated_at = (Get-Date).ToUniversalTime().ToString('o'); previous_bundle_id = $inst.bundle_id; pending_update = $null })
    Log 'ApplyUpdate' 'DONE' @{ changed = $changed }
    Say "Update applied: $($changed -join ', ')." Green
}

function Step-Status {
    $ib = Join-Path $Cfg 'INSTALLED_BUNDLE.json'
    if (Test-Path $ib) {
        $i = Get-Content -Raw $ib | ConvertFrom-Json; Say "Installed bundle: $($i.release) $($i.bundle_id) ($($i.signing))"
        if ($i.pending_update) { Say "PART-APPLIED update $($i.pending_update.release) $($i.pending_update.bundle_id): done [$(@($i.pending_update.done) -join ', ')]. Re-run -Step ApplyUpdate with that bundle to finish, or -Step Restore." Red }
    }
    else { Say "No installation recorded under $DataRoot" Yellow; return }
    $svc = Get-Service $WebSvc -ErrorAction SilentlyContinue; Say "Service ${WebSvc}: $(if ($svc) { $svc.Status } else { 'not installed' })"
    if (Test-Path $Act) { $st = Get-ActivationStatus; Say "Activation: state $($st.state); knowledge $($st.knowledge); in flight $($st.in_flight)" }
}

# ------------------------------------------------------------------------------------------------ main
Say "Mimamsa $($Meta.release) - offline $($Meta.kind) bundle - signing $($Meta.signing.class)" Cyan
if ($IsDev) { Say "DEVELOPMENT-SIGNED: for development, test and demonstration installations only. Deployment qualification: $($Meta.qualification.state)." Yellow }
# run from the bundle media (SHA256SUMS present) or from the installed copy of setup (maintenance steps only)
$sumsFile = Join-Path $Bundle 'SHA256SUMS'
$script:BundleId = if (Test-Path $sumsFile) { (Get-FileHash -Algorithm SHA256 $sumsFile).Hash.ToLower() } else { $null }
if (-not $script:BundleId -and $Step -notin @('Status', 'Backup', 'VerifyBackup', 'Rollback', 'StartService', 'CreateAdmin')) {
    throw "-Step $Step needs the bundle media (this copy of setup has no SHA256SUMS): run it from the bundle"
}
if ($script:BundleId -and $Step -in @('Guided', 'InstallPrerequisites', 'Install', 'LoadCorpus', 'Restore', 'ApplyUpdate', 'AcceptTrustList')) { Assert-Sheet }
switch ($Step) {
    'Verify' { Step-Verify }
    'Prerequisites' { Step-Prerequisites | Out-Null }
    'InstallPrerequisites' { Step-InstallPrerequisites }
    'Install' { Step-Verify; Step-Install }
    'LoadCorpus' { Step-LoadCorpus }
    'CreateAdmin' { Step-CreateAdmin }
    'StartService' { Step-StartService }
    'Backup' { Step-Backup }
    'VerifyBackup' { Step-VerifyBackup }
    'Restore' { Step-Restore }
    'Rollback' { Step-Rollback }
    'ApplyUpdate' { Step-Verify; Step-ApplyUpdate }
    'AcceptTrustList' { Step-Verify; Step-AcceptTrustList }
    'Status' { Step-Status }
    'Guided' {
        Step-Verify
        $s = Step-Prerequisites
        if ($Meta.kind -eq 'update') { Say "Update bundle: run -Step Backup, then -Step ApplyUpdate -AcceptDevelopmentBuild" Cyan; break }
        $go = Read-Host "Install Mimamsa into $InstallRoot with data in $DataRoot ? Type INSTALL to continue"
        if ($go -ne 'INSTALL') { Say "Nothing was changed."; break }
        if (($s.Values | Where-Object { -not $_ }).Count) { Step-InstallPrerequisites }
        Step-Install; Step-LoadCorpus; Step-CreateAdmin; Step-StartService; Step-Status
    }
}
