<#
Mimamsa offline bundle: guided setup and maintenance (docs/release/OFFLINE_DISTRIBUTION_STANDARD.md section 4).

  Setup.cmd                                   guided: Verify, Prerequisites, then the install steps with confirmation
  Setup.cmd -Step Verify | Prerequisites | Status                           read-only
  Setup.cmd -Step InstallPrerequisites | Install | LoadCorpus | CreateAdmin | StartService |
            Backup | VerifyBackup | Restore | Rollback | ApplyUpdate  -AcceptDevelopmentBuild [-WhatIf]

No internet access is used. Secrets are never written to the console, the command line or a log: the PostgreSQL
administrator password and the first Admin password are read from hidden prompts into process-scoped environment
variables and cleared afterwards; generated role passwords stay in <DataRoot>\config\secrets (installer ACLs).
A DEVELOPMENT-signed bundle installs a development/test installation only (never an operational site).
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateSet('Guided', 'Verify', 'Prerequisites', 'InstallPrerequisites', 'Install', 'LoadCorpus', 'CreateAdmin', 'StartService',
                 'Backup', 'VerifyBackup', 'Restore', 'Rollback', 'ApplyUpdate', 'Status')]
    [string] $Step = 'Guided',
    [string] $InstallRoot = (Join-Path $env:ProgramFiles 'Mimamsa'),
    [string] $DataRoot = (Join-Path $env:SystemDrive 'MimamsaData'),
    [string] $BackupPath = '',
    [string] $AdminUser = '',
    [string] $ToGeneration = '',
    [int] $Port = 8080,
    [switch] $AcceptDevelopmentBuild
)
$ErrorActionPreference = 'Stop'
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
$DbName = 'mimamsa'; $Owner = 'mimamsa_owner'; $WebSvc = 'MimamsaWeb'

function Say([string]$m, [string]$c = 'Gray') { Write-Host $m -ForegroundColor $c }
function Log([string]$step, [string]$result, [hashtable]$extra = @{}) {
    $d = Join-Path $DataRoot 'setup-log'
    if (-not (Test-Path $DataRoot)) { return }
    New-Item -ItemType Directory -Force $d | Out-Null
    $o = [ordered]@{ at = (Get-Date).ToUniversalTime().ToString('o'); step = $step; result = $result; bundle_id = $script:BundleId; release = $Meta.release }
    foreach ($k in $extra.Keys) { $o[$k] = $extra[$k] }
    ($o | ConvertTo-Json -Compress -Depth 5) | Add-Content -Encoding UTF8 (Join-Path $d 'setup-runs.jsonl')
}
function Test-Admin { ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) }
function Assert-Mutating([string]$what) {
    if (-not (Test-Admin)) { throw "$what needs an elevated (Administrator) PowerShell" }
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
function Dsn([string]$user, [string]$pw, [string]$db = $DbName) { "Host=127.0.0.1;Port=5432;Database=$db;Username=$user;Password=$pw" }
function Role-Pw([string]$role) { (Get-Content -Raw (Join-Path $Secrets "$role.pw")).Trim() }
function Invoke-Json([string]$exe, [string[]]$argv) {
    $out = & $exe @argv
    $code = $LASTEXITCODE
    $last = ($out | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1)
    $obj = if ($last) { $last | ConvertFrom-Json } else { $null }
    [pscustomobject]@{ Code = $code; Out = $obj; Raw = ($out -join "`n") }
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
function Step-InstallPrerequisites {
    Assert-Mutating 'Installing prerequisites'
    $pj = Join-Path $Bundle 'prerequisites\PREREQUISITES.json'
    $items = (Get-Content -Raw $pj | ConvertFrom-Json).items
    $state = Get-PrereqState
    foreach ($i in $items) {
        if ($i.status -ne 'PRESENT') { throw "the bundle lacks $($i.name): this bundle is incomplete" }
        if ($i.kind -in @('bundled-runtime', 'bundled-wheels')) { Say "  $($i.name): unpacked privately by the Install step" Gray; continue }
        if ($i.check -and $state[$i.check]) { Say "  $($i.name): already present" Green; continue }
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
function Expand-Python {
    $pyDir = Join-Path $AppDir 'python'
    $zip = Get-ChildItem (Join-Path $Bundle 'prerequisites') -Filter 'python-*-embed-amd64.zip' | Select-Object -First 1
    if (-not $zip) { throw "the bundled Python runtime is missing" }
    New-Item -ItemType Directory -Force $pyDir | Out-Null
    Expand-Archive -Force $zip.FullName $pyDir
    $libs = Join-Path $AppDir 'python-libs'
    New-Item -ItemType Directory -Force $libs | Out-Null
    foreach ($w in Get-ChildItem (Join-Path $Bundle 'prerequisites\wheels') -Filter '*.whl') {
        $tmp = Join-Path $libs ($w.BaseName + '.zip'); Copy-Item $w.FullName $tmp -Force
        Expand-Archive -Force $tmp $libs; Remove-Item $tmp
    }
}
function Step-Install {
    Assert-Mutating 'Install'
    $pg = Get-PgBin; if (-not $pg) { throw "PostgreSQL 18 is not installed (run -Step InstallPrerequisites)" }
    if (-not $PSCmdlet.ShouldProcess("$InstallRoot and $DataRoot", 'install Mimamsa (services, ACLs, firewall rule, database)')) { return }
    $roots = [ordered]@{ application = $AppDir }
    foreach ($k in 'site', 'text_store', 'search_index', 'vectors', 'uploads', 'config', 'backup', 'logs', 'import', 'scratch') { $roots[$k] = Join-Path $DataRoot $k }
    New-Item -ItemType Directory -Force $Cfg | Out-Null
    $conf = [ordered]@{ format = 'mimamsa-dev-install/1'; mode = 'development'; roots = $roots; headroom_fraction = 0.1; retention = @{ keep_previous = 2 }
                        database = [ordered]@{ name = $DbName; role_prefix = 'mimamsa_'; pg_bin = $pg } }
    if (-not (Test-Path $InstallJson)) { ($conf | ConvertTo-Json -Depth 6) | Set-Content -Encoding UTF8 $InstallJson }
    # 1-5: the package's installer (layout, services under virtual accounts, ACLs, firewall)
    $pkg = Join-Path $Bundle 'app'
    & (Join-Path $pkg 'installer\Install-MimamsaDev.ps1') -Config $InstallJson -WebPublish (Join-Path $pkg 'bin\web') -ActivationPublish (Join-Path $pkg 'bin\activation') -Evidence (Join-Path $DataRoot 'logs\install-evidence')
    # application payloads the services read: model, importer source, Python runtime, register, setup tools
    Copy-Item -Recurse -Force (Join-Path $pkg 'model') (Join-Path $AppDir 'model')
    Copy-Item -Recurse -Force (Join-Path $Bundle 'importer\*') (Join-Path $AppDir 'importer-src')
    Copy-Item -Recurse -Force (Join-Path $Bundle 'setup') (Join-Path $AppDir 'setup')
    Copy-Item -Force (Join-Path $Bundle 'BUNDLE.json') (Join-Path $AppDir 'BUNDLE.json')
    Expand-Python
    Copy-Item -Force (Join-Path $Bundle 'importer\config\restricted_material.json') (Join-Path $Cfg 'restricted_material.json')
    # database: a dedicated non-superuser owner role; db-setup then creates the web, backup and loader roles
    New-Item -ItemType Directory -Force $Secrets | Out-Null
    $ownerPwFile = Join-Path $Secrets "$Owner.pw"
    if (-not (Test-Path $ownerPwFile)) { Set-Content -NoNewline -Encoding ASCII $ownerPwFile (New-Password) }
    $env:PGPASSWORD = Read-Secret 'PostgreSQL administrator (postgres) password'
    try {
        $ownerPw = Role-Pw $Owner
        $sql = "DO `$`$BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='$Owner') THEN CREATE ROLE $Owner LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB PASSWORD '$ownerPw'; END IF; END`$`$;"
        $sql | & (Join-Path $pg 'psql.exe') -h 127.0.0.1 -U postgres -d postgres -v ON_ERROR_STOP=1 -q -f - | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "creating the owner role failed" }
        $exists = & (Join-Path $pg 'psql.exe') -h 127.0.0.1 -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DbName'"
        if ("$exists".Trim() -ne '1') { & (Join-Path $pg 'createdb.exe') -h 127.0.0.1 -U postgres -O $Owner $DbName; if ($LASTEXITCODE -ne 0) { throw "createdb failed" } }
        $env:MIMAMSA_PG_ADMIN = Dsn 'postgres' $env:PGPASSWORD
        $env:MIMAMSA_PG_OWNER = Dsn $Owner $ownerPw
        $r = Invoke-Json $Act @('db-setup', '--config', $InstallJson, '--admin-env', 'MIMAMSA_PG_ADMIN', '--owner-env', 'MIMAMSA_PG_OWNER', '--secrets', $Secrets)
        if ($r.Code -ne 0) { throw "db-setup refused: $($r.Out.code) $($r.Out.message)" }
    } finally { Remove-Item Env:PGPASSWORD, Env:MIMAMSA_PG_ADMIN, Env:MIMAMSA_PG_OWNER -ErrorAction SilentlyContinue }
    # control-channel key (random; never printed)
    $ck = Join-Path $Site 'control\channel.key'
    if (-not (Test-Path $ck)) { New-Item -ItemType Directory -Force (Split-Path $ck) | Out-Null; $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); [IO.File]::WriteAllBytes($ck, $b) }
    # backup key (development/test key generated on site, never on the media)
    $bk = Join-Path $Secrets 'backup.key'
    if (-not (Test-Path $bk)) { $r = Invoke-Json $Act @('new-key', '--out', $bk); if ($r.Code -ne 0) { throw "new-key failed" } }
    Set-WebServiceEnvironment
    # re-assert ACLs over everything written above (the installer is idempotent)
    & (Join-Path $pkg 'installer\Install-MimamsaDev.ps1') -Config $InstallJson -WebPublish (Join-Path $pkg 'bin\web') -ActivationPublish (Join-Path $pkg 'bin\activation') | Out-Null
    @{ bundle_id = $script:BundleId; release = $Meta.release; components = $Meta.components | ForEach-Object { @{ name = $_.name; identity = $_.identity } }
       installed_at = (Get-Date).ToUniversalTime().ToString('o'); signing = $Meta.signing.class } | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 (Join-Path $Cfg 'INSTALLED_BUNDLE.json')
    Log 'Install' 'DONE'
    Say "Installed. Next: -Step LoadCorpus" Green
}
function Set-WebServiceEnvironment {
    $kv = [ordered]@{
        'Mimamsa__Site' = $Site; 'Mimamsa__Db' = (Dsn $Owner (Role-Pw $Owner)); 'Mimamsa__RestrictedRegister' = (Join-Path $Cfg 'restricted_material.json')
        'Mimamsa__Text__Store' = 'disk'; 'Mimamsa__Text__Dir' = (Join-Path $DataRoot 'text_store\web'); 'Mimamsa__Search__Engine' = 'disk'
        'Mimamsa__Search__IndexDir' = (Join-Path $DataRoot 'search_index\web'); 'Mimamsa__Research__Agent__Enabled' = 'true'
        'Mimamsa__Research__Agent__ModelPath' = (Join-Path $AppDir 'model\cpu-int4-kld-block-128'); 'Mimamsa__Research__Agent__Synthesis' = 'false'
        'Mimamsa__Feedback__Path' = (Join-Path $DataRoot 'uploads\feedback\feedback.jsonl'); 'Mimamsa__Activation__Enabled' = 'true'
        'Mimamsa__Activation__Pipe' = 'mimamsa-activation'; 'Mimamsa__Activation__KeyFile' = (Join-Path $Site 'control\channel.key')
        'Urls' = "http://127.0.0.1:$Port"
    }
    if ($IsDev) { $kv['Mimamsa__Activation__DevelopmentTrust'] = 'true' }   # development-signed corpus only (runbook section 7)
    $lines = foreach ($k in $kv.Keys) { "$k=$($kv[$k])" }
    Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\$WebSvc" -Name Environment -Type MultiString -Value $lines
}

# ------------------------------------------------------------------------------------------------ Corpus
function Corpus-Dir { Join-Path $Bundle 'corpus\release' }
function Activation-Args([string]$to) {
    @('--site', $Site, '--to', $to, '--pg-env', 'MIMAMSA_PG_OWNER', '--knowledge-rows', '--development', '--pipe', 'mimamsa-activation',
      '--key', (Join-Path $Site 'control\channel.key'), '--keep-previous', '2', '--headroom', '0.1') | Where-Object { $IsDev -or $_ -ne '--development' }
}
function Import-Corpus([switch]$StageOnly) {
    $argv = @('-I', (Join-Path $AppDir 'setup\import_corpus.py'), '--src', (Join-Path $AppDir 'importer-src'), '--libs', (Join-Path $AppDir 'python-libs'),
              '--site', $Site, '--release', (Corpus-Dir), '--trust', (Join-Path $Bundle 'corpus\trust\trust_list.json'),
              '--register', (Join-Path $Cfg 'restricted_material.json'), '--work', (Join-Path $DataRoot 'scratch\import-work'), '--mode', 'development')
    if ($StageOnly) { $argv += '--stage-only' }
    $r = Invoke-Json $Py $argv
    if ($r.Code -ne 0) { throw "corpus import refused: $($r.Raw)" }
    $r.Out
}
function Stage-Generation([string]$gen) {
    $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner); $env:MIMAMSA_PG_LOADER = Dsn 'mimamsa_kr_loader' (Role-Pw 'mimamsa_kr_loader')
    $argv = @('stage', '--config', $InstallJson, '--generation', $gen, '--pg-env', 'MIMAMSA_PG_OWNER', '--loader-env', 'MIMAMSA_PG_LOADER',
              '--contracts', (Join-Path $AppDir 'importer-src\app\contract\fixtures\c16\v2_1\component_contracts'))
    if ($IsDev) { $argv += '--development' }
    $r = Invoke-Json $Act $argv
    if ($r.Code -ne 0) { throw "stage refused: $($r.Out.code) $($r.Out.message)" }
}
function Step-LoadCorpus {
    Assert-Mutating 'Loading the corpus'
    if (-not $PSCmdlet.ShouldProcess($Site, "import and activate corpus release $(($Meta.components | Where-Object name -eq 'corpus').release_id)")) { return }
    if ((Get-Service $WebSvc).Status -ne 'Stopped') { Stop-Service $WebSvc }
    try {
        Say "Importing the signed corpus release (signature, hashes and the restricted-material register are checked)..." Cyan
        $res = Import-Corpus
        Say ("  imported {0}: documents {1}" -f $res.release_id, $res.verified.documents) Green
        Stage-Generation $res.release_id
        $argv = @('init', '--site', $Site, '--knowledge', $res.release_id); if ($IsDev) { $argv += '--development' }
        $r = Invoke-Json $Act $argv
        if ($r.Code -ne 0) { throw "journal init refused: $($r.Out.code) $($r.Out.message)" }
    } finally { Remove-Item Env:MIMAMSA_PG_OWNER, Env:MIMAMSA_PG_LOADER -ErrorAction SilentlyContinue }
    & (Join-Path $Bundle 'app\installer\Install-MimamsaDev.ps1') -Config $InstallJson -WebPublish (Join-Path $Bundle 'app\bin\web') -ActivationPublish (Join-Path $Bundle 'app\bin\activation') | Out-Null
    Log 'LoadCorpus' 'DONE' @{ generation = $res.release_id }
    Say "Corpus loaded. Next: -Step CreateAdmin, then -Step StartService" Green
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
    Say "Admin account ${user}: $out" Green
    Log 'CreateAdmin' "$out" @{ user = $user }
}
function Step-StartService {
    Assert-Mutating 'Starting the service'
    if ($PSCmdlet.ShouldProcess($WebSvc, 'start')) { Start-Service $WebSvc; Say "Started. Open http://127.0.0.1:$Port/ on this computer (allow 35-70 s for start-up)." Green; Log 'StartService' 'STARTED' }
}

# ------------------------------------------------------------------------------------------------ Backup, restore, rollback
function Step-Backup {
    Assert-Mutating 'Backup'
    $dest = if ($BackupPath) { $BackupPath } else { Join-Path $DataRoot "backup\$(Get-Date -Format yyyyMMdd-HHmmss)" }
    if (-not $PSCmdlet.ShouldProcess($dest, 'encrypted site and database backup')) { return }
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
    Assert-Mutating 'Restore'
    if (-not $BackupPath) { throw "-BackupPath is required" }
    Step-VerifyBackup
    if (-not $PSCmdlet.ShouldProcess($DataRoot, "restore from $BackupPath (the service is stopped first)")) { return }
    Stop-Service $WebSvc -ErrorAction SilentlyContinue
    $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
    try { $r = Invoke-Json $Act @('restore', '--config', $InstallJson, '--key', (Join-Path $Secrets 'backup.key'), '--backup', $BackupPath, '--db-env', 'MIMAMSA_PG_OWNER', '--secrets', $Secrets) }
    finally { Remove-Item Env:MIMAMSA_PG_OWNER -ErrorAction SilentlyContinue }
    if ($r.Code -ne 0) { throw "restore refused: $($r.Out.code) $($r.Out.message)" }
    Say "Restored. Start the service with -Step StartService and check -Step Status." Green; Log 'Restore' 'DONE' @{ backup = $BackupPath }
}
function Get-ActivationStatus {
    $argv = @('status', '--site', $Site); if ($IsDev) { $argv += '--development' }
    (Invoke-Json $Act $argv).Out
}
function Step-Rollback {
    Assert-Mutating 'Rollback'
    $st = Get-ActivationStatus
    $others = @($st.installed | Where-Object { $_ -ne $st.knowledge })
    if (-not $others.Count) { throw "there is no other installed generation to roll back to (active: $($st.knowledge))" }
    if (-not $ToGeneration) { throw "name the generation with -ToGeneration. Active: $($st.knowledge). Installed: $($others -join ', ')" }
    if ($others -notcontains $ToGeneration) { throw "$ToGeneration is not an installed generation. Installed: $($others -join ', ')" }
    $prev = $ToGeneration
    if (-not $PSCmdlet.ShouldProcess("$($st.knowledge) -> $prev", 'roll back (restart, rollback, restart; runbook section 3)')) { return }
    Restart-Service $WebSvc; Start-Sleep -Seconds 5
    $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
    try { $r = Invoke-Json $Act (@('rollback') + (Activation-Args $prev)) } finally { Remove-Item Env:MIMAMSA_PG_OWNER -ErrorAction SilentlyContinue }
    if ($r.Code -ne 0) { throw "rollback refused: $($r.Out.code) $($r.Out.message). The current generation keeps serving." }
    Restart-Service $WebSvc
    Say "Rolled back to $prev." Green; Log 'Rollback' 'DONE' @{ to = $prev }
}

# ------------------------------------------------------------------------------------------------ Update
function Step-ApplyUpdate {
    Assert-Mutating 'Applying an update'
    if ($Meta.kind -ne 'update') { throw "this is a full bundle; use the Install steps" }
    $inst = Get-Content -Raw (Join-Path $Cfg 'INSTALLED_BUNDLE.json') | ConvertFrom-Json
    if ($inst.bundle_id -ne $Meta.applies_to.bundle_id) { throw "this update applies to bundle $($Meta.applies_to.bundle_id); the installed bundle is $($inst.bundle_id). Nothing was changed." }
    $changed = @($Meta.components | Where-Object { -not $_.unchanged_from_base } | ForEach-Object name)
    if (-not $PSCmdlet.ShouldProcess(($changed -join ', '), 'apply update')) { return }
    Say "Back up first (-Step Backup) if you have not: a failed update is undone by -Step Restore." Yellow
    if ($changed -contains 'application') {
        Stop-Service $WebSvc
        & (Join-Path $Bundle 'app\installer\Install-MimamsaDev.ps1') -Config $InstallJson -WebPublish (Join-Path $Bundle 'app\bin\web') -ActivationPublish (Join-Path $Bundle 'app\bin\activation')
        Copy-Item -Recurse -Force (Join-Path $Bundle 'app\model') (Join-Path $AppDir 'model')
        Start-Service $WebSvc
    }
    if ($changed -contains 'importer') { Copy-Item -Recurse -Force (Join-Path $Bundle 'importer\*') (Join-Path $AppDir 'importer-src') }
    Copy-Item -Recurse -Force (Join-Path $Bundle 'setup') (Join-Path $AppDir 'setup')
    if ($changed -contains 'corpus') {
        $res = Import-Corpus -StageOnly
        Stage-Generation $res.release_id
        Restart-Service $WebSvc; Start-Sleep -Seconds 5
        $env:MIMAMSA_PG_OWNER = Dsn $Owner (Role-Pw $Owner)
        try {
            $pf = Invoke-Json $Act (@('preflight') + (Activation-Args $res.release_id))
            if ($pf.Code -ne 0) { throw "activation preflight FAIL: $($pf.Raw). Nothing was activated." }
            $r = Invoke-Json $Act (@('activate') + (Activation-Args $res.release_id))
            if ($r.Code -ne 0) { throw "activation refused: $($r.Out.code) $($r.Out.message). The current generation keeps serving; see runbook section 2." }
        } finally { Remove-Item Env:MIMAMSA_PG_OWNER -ErrorAction SilentlyContinue }
        Restart-Service $WebSvc
    }
    $inst.bundle_id = $script:BundleId; $inst.release = $Meta.release
    $inst | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 (Join-Path $Cfg 'INSTALLED_BUNDLE.json')
    Log 'ApplyUpdate' 'DONE' @{ changed = $changed }
    Say "Update applied: $($changed -join ', ')." Green
}

function Step-Status {
    $ib = Join-Path $Cfg 'INSTALLED_BUNDLE.json'
    if (Test-Path $ib) { $i = Get-Content -Raw $ib | ConvertFrom-Json; Say "Installed bundle: $($i.release) $($i.bundle_id) ($($i.signing))" }
    else { Say "No installation recorded under $DataRoot" Yellow; return }
    $svc = Get-Service $WebSvc -ErrorAction SilentlyContinue; Say "Service ${WebSvc}: $(if ($svc) { $svc.Status } else { 'not installed' })"
    if (Test-Path $Act) { $st = Get-ActivationStatus; Say "Activation: state $($st.state); knowledge $($st.knowledge); in flight $($st.in_flight)" }
}

# ------------------------------------------------------------------------------------------------ main
Say "Mimamsa $($Meta.release) - offline $($Meta.kind) bundle - signing $($Meta.signing.class)" Cyan
if ($IsDev) { Say "DEVELOPMENT-SIGNED: for development, test and demonstration installations only. Deployment qualification: $($Meta.qualification.state)." Yellow }
$script:BundleId = (Get-FileHash -Algorithm SHA256 (Join-Path $Bundle 'SHA256SUMS')).Hash.ToLower()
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
