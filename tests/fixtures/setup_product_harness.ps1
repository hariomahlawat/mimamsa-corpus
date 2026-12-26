# What Setup gives a site for the evaluated search: the model, the Manual and their settings. Real files in a temporary folder; services,
# registry and access rights are stubbed, and nothing on the host changes.
param([string]$Script, [string]$Root, [string]$Case, [string]$ManualStore = '')
$ErrorActionPreference = 'Stop'
$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)
foreach ($f in $ast.FindAll({ $args[0] -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) {
    if ($f.Parent.Parent -eq $ast) { . ([scriptblock]::Create($f.Extent.Text)) }
}
# the lists and folders Setup defines at the top of the script, taken from it
foreach ($a in $ast.EndBlock.Statements) { if ($a.Extent.Text -match '^\$(ManualFiles|MeaningDir|ManualDir)\s*=') { $keep += @($a.Extent.Text) } }
$DataRoot = Join-Path $Root 'data'; $AppDir = Join-Path $Root 'app'; $Site = Join-Path $DataRoot 'site'; $Cfg = Join-Path $DataRoot 'config'; $InstallJson = 'install.json'
$WebSvc = 'MimamsaWeb'; $WebRole = 'mimamsa_web'; $DbName = 'mimamsa'; $Owner = 'mimamsa_owner'; $WebMaxPool = 12; $Port = 8080; $IsDev = $true; $Act = 'activation'
foreach ($k in $keep) { . ([scriptblock]::Create($k)) }
$script:argv = @(); $script:env = @(); $script:readable = 0
function icacls { $global:LASTEXITCODE = 0; $script:rights += @("$args"); $script:readable += @(Get-ChildItem $args[0]).Count }
function Role-Pw { 'x' } ; function Protect-ServiceKey { } ; function Set-ItemProperty { param($Path, $Name, $Type, $Value) $script:env = $Value }
function Invoke-Json([string]$exe, [string[]]$argv) { $script:argv = $argv; [pscustomobject]@{ Code = 0; Out = $null; Raw = '' } }
$err = ''
try {
    if ($Case -match 'model') { Install-Meaning (Join-Path $Root 'package') }
    Save-ManualStore
    Set-WebServiceEnvironment
    if ($Case -match 'stage') { Stage-Generation 'G1' }
} catch { $err = $_.Exception.Message }
[ordered]@{ error = $err; env = @($script:env | Where-Object { $_ -notmatch '__Db=' }); argv = @($script:argv); rights = @($script:rights); readable = $script:readable; left = (Test-Path (Join-Path $DataRoot 'manual.incoming'))
    manual = @(Get-ChildItem (Join-Path $DataRoot 'manual') -ErrorAction SilentlyContinue | ForEach-Object Name) } | ConvertTo-Json -Depth 4
