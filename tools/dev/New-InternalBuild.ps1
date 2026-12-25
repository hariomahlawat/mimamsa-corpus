<#
Makes a self-contained internal evaluation build that one person can start with a double click. Development machine only: it is
not the installer, not signed, and not a release.

  pwsh tools/dev/New-InternalBuild.ps1 -Settings <local.json> -PdfjsDist <pdfjs-dist 6.5.438 folder> -Out <new folder> -Launch <launch.json>

-Settings: as for Start-ResearchCandidate.ps1. -Launch: this machine's database facts, by path and never by value:
  { "port": 5402, "pgBin": "<PostgreSQL>/bin", "pgPort": 55499, "pgData": "<cluster folder>", "adminRole": "...", "adminPasswordFile": "...",
    "appRole": "...", "appPasswordFile": "...", "database": "..." }
The register, vectors and the profile's tables are copied into the folder by hash, so later work on the originals cannot change it.
The search model is copied too. The library, search index and Manual store stay where they are (they are large) and are read only.
#>
param([Parameter(Mandatory)][string]$Settings, [Parameter(Mandatory)][string]$PdfjsDist, [Parameter(Mandatory)][string]$Out, [Parameter(Mandatory)][string]$Launch)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../..").Path
$Out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)   # the start file runs from another folder
if (Test-Path $Out) { throw "OUT_EXISTS: $Out" }
if (git -C $repo status --porcelain --untracked-files=no) { throw 'DIRTY: an internal build is made from a commit' }
$l = Get-Content -Raw -LiteralPath $Launch | ConvertFrom-Json -AsHashtable
$need = 'port', 'pgBin', 'pgPort', 'pgData', 'adminRole', 'adminPasswordFile', 'appRole', 'appPasswordFile', 'database'
if ($bad = @($need | Where-Object { -not $l[$_] }) + @($l.Keys | Where-Object { $_ -notin $need })) { throw "LAUNCH: missing or unknown: $($bad -join ', ')" }
if ($l.database -notmatch '^[a-z][a-z0-9_]{2,40}$') { throw 'LAUNCH: database name' }

$app = Join-Path $Out 'app'; $data = Join-Path $Out 'data'; New-Item -ItemType Directory $data | Out-Null
& (Join-Path $PSScriptRoot 'Start-ResearchCandidate.ps1') -Settings $Settings -PdfjsDist $PdfjsDist -Out $app -BuildOnly

function Sha([string]$p) { (Get-FileHash -LiteralPath $p).Hash.ToLower() }
function Keep([string]$from, [string]$name, [string]$sha) {
    $to = Join-Path $data $name; Copy-Item -LiteralPath $from $to
    if ((Sha $to) -ne $sha.ToLower()) { throw "HASH: $name is not the pinned file" }
    $to
}
$s = Get-Content -Raw -LiteralPath $Settings | ConvertFrom-Json -AsHashtable
$profileFile = Join-Path $repo 'config/research/wp7.json'; $psha = Sha $profileFile
foreach ($t in (Get-Content -Raw $profileFile | ConvertFrom-Json -AsHashtable).tables.Values) { [void](Keep (Join-Path $s['Mimamsa:Research:Agent:ProfileData'] $t.file) $t.file $t.sha256) }
$s['Mimamsa:Quotation:PolicyFile'] = Keep $s['Mimamsa:Quotation:PolicyFile'] 'register.json' $s['Mimamsa:Quotation:PolicySha256']
# a register written for an earlier library would label pages wrongly: scanner text for a transcription, or the other way round
$gen = Join-Path $s['Mimamsa:Site'] 'generations' (Get-Content -Raw -LiteralPath (Join-Path $s['Mimamsa:Site'] 'ACTIVE')).Trim()   # the one served; older ones may be kept for rollback
python -X utf8 (Join-Path $repo 'tools/quotation/check_register.py') --register (Join-Path $data 'register.json') --generation $gen --uncut
if ($LASTEXITCODE) { throw 'REGISTER: it was not made for this library' }
python -X utf8 (Join-Path $repo 'tools/release/check_library_fit.py') --generation $gen
if ($LASTEXITCODE) { throw 'LIBRARY: this program and this library do not belong together' }
$s['Mimamsa:Research:Agent:Meaning:VectorsFile'] = Keep $s['Mimamsa:Research:Agent:Meaning:VectorsFile'] 'meaning.mvs' $s['Mimamsa:Research:Agent:Meaning:VectorsSha256']
$model = Join-Path $data 'model'; Copy-Item -LiteralPath $s['Mimamsa:Research:Agent:Meaning:ModelDir'] $model -Recurse
if ((Sha (Join-Path $model 'onnx/model_int8.onnx')) -ne $s['Mimamsa:Research:Agent:Meaning:ModelSha256']) { throw 'HASH: the search model is not the pinned file' }
$s['Mimamsa:Research:Agent:Meaning:ModelDir'] = $model
$s['Mimamsa:Research:Agent:Profile'] = Keep $profileFile 'profile.json' $psha
$s['Mimamsa:Research:Agent:ProfileSha256'] = $psha
$s['Mimamsa:Research:Agent:ProfileData'] = $data
$rm = Join-Path $repo 'config/restricted_material.json'; $s['Mimamsa:RestrictedRegister'] = Keep $rm 'restricted_material.json' (Sha $rm)
# the recorded annexures and the provisions that refer to them, against this library (nothing is written; no database is used)
$env:Mimamsa__Db = 'Host=127.0.0.1;Port=1;Database=none;Username=none'
Push-Location $app; try {
    dotnet (Join-Path $app 'Mimamsa.Web.dll') --check-annexures; if ($LASTEXITCODE) { throw 'ANNEXURES: the record names a page or a provision that this library does not have' }
    dotnet (Join-Path $app 'Mimamsa.Web.dll') --check-held-parts; if ($LASTEXITCODE) { throw 'HELD PART: an Act is held for one part only, and that part was not found' }
    # a right hash is not enough: a file made for another library leaves texts out, and the program then searches by words alone
    dotnet (Join-Path $app 'Mimamsa.Web.dll') --check-meaning; if ($LASTEXITCODE) { throw 'MEANING: the search data does not cover this library' }
} finally { Pop-Location; Remove-Item env:Mimamsa__Db }
$commit = git -C $repo rev-parse HEAD
@{ commit = $commit; made = (Get-Date -Format s); launch = $l; settings = $s } | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $Out 'build.json')
Copy-Item (Join-Path $PSScriptRoot 'internal-build/*') $Out
# the settings and the start scripts are listed too: a changed one must stop the start like a changed data file
$lines = @(Get-ChildItem $Out -File) + @(Get-ChildItem $app, $data -Recurse -File) | Sort-Object FullName | ForEach-Object { "$(Sha $_.FullName)  $([IO.Path]::GetRelativePath($Out, $_.FullName).Replace('\', '/'))" }
Set-Content (Join-Path $Out 'SHA256SUMS') $lines
Write-Host "internal build of $($commit.Substring(0,12)): $($lines.Count) files in $Out"
