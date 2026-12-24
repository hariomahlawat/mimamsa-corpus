<#
Builds and starts a research candidate from this checkout alone, for internal evaluation on a development machine.
Nothing outside the checkout is used except the data named in the settings file, and nothing is installed.

  pwsh tools/dev/Start-ResearchCandidate.ps1 -Settings <local.json> -PdfjsDist <pdfjs-dist 6.5.438 folder> -Out <build folder> [-Port 5401] [-BuildOnly]

-Settings: a copy of research-candidate.settings.example.json with this machine's paths. It holds no secret: database
connection and accounts come from environment variables the caller has already set, and a file that carries one is refused.
#>
param([Parameter(Mandatory)][string]$Settings, [Parameter(Mandatory)][string]$PdfjsDist, [Parameter(Mandatory)][string]$Out, [int]$Port = 5401, [switch]$BuildOnly)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../..").Path; $web = Join-Path $repo 'app/b1/src/Mimamsa.Web'
$cfg = Get-Content -Raw -LiteralPath $Settings | ConvertFrom-Json -AsHashtable
$secret = @($cfg.Keys | Where-Object { $_ -match '(?i)password|secret|connectionstring|:users|:db' })
if ($secret) { throw "SETTINGS_SECRET: $($secret -join ', ') belongs in the environment, not in a file" }
$dirty = @(git -C $repo status --porcelain --untracked-files=no); if ($LASTEXITCODE) { throw 'not a git checkout' }
if ($dirty) { Write-Warning "this checkout has $($dirty.Count) changed file(s): the build is not reproducible from its commit" }

# 1. PDF.js is pinned but not in the repository; without it the page stays blank
node (Join-Path $repo 'app/b1/web/vendor.mjs') (Resolve-Path $PdfjsDist).Path; if ($LASTEXITCODE) { throw 'PDFJS: vendoring failed' }
# 2. build
dotnet publish $web -c Release -o $Out --nologo -v q; if ($LASTEXITCODE) { throw 'BUILD failed' }
if (-not (Test-Path (Join-Path $Out 'wwwroot/vendor/pdfjs/pdf.min.mjs'))) { throw 'BUILD: the published page has no PDF.js' }
# 3. the profile of this checkout, by its own hash
$profileFile = Join-Path $repo 'config/research/wp7.json'; $sha = (Get-FileHash $profileFile).Hash.ToLower()
$all = @{} + $cfg
$all['Mimamsa:Research:Agent:Profile'] = $profileFile; $all['Mimamsa:Research:Agent:ProfileSha256'] = $sha
foreach ($k in $all.Keys) { Set-Item "env:$($k -replace ':','__')" ([string]$all[$k]) }
$env:ASPNETCORE_URLS = "http://127.0.0.1:$Port"
Write-Host "candidate wp7, commit $(git -C $repo rev-parse --short=12 HEAD), profile $($sha.Substring(0,12)), http://127.0.0.1:$Port"
if ($BuildOnly) { return }
Push-Location $Out; try { dotnet (Join-Path $Out 'Mimamsa.Web.dll') } finally { Pop-Location }
