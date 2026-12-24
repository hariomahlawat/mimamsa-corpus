# The owner's installation sheet in Setup: Read-Sheet, Assert-Sheet and Save-Sheet on real files in a temporary folder. Setup's functions
# are loaded from its syntax tree; no step runs and nothing on the host changes. Prints OK or the refusal.
param([string]$Script, [string]$Root, [string]$SheetFile = '', [string]$Class = 'DEVELOPMENT', [string]$Media = '', [string]$Backup = '', [switch]$Save, [switch]$Accept, [switch]$Mutating)
$ErrorActionPreference = 'Stop'
$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)
foreach ($f in $ast.FindAll({ $args[0] -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) {
    if ($f.Parent.Parent -eq $ast -and $f.Name -in 'Sheet-Json', 'Read-Sheet', 'Sheet-Keys', 'Full-Path', 'Is-Under', 'Assert-Sheet', 'Save-Sheet', 'Write-Text', 'Site-Mode', 'Assert-Mutating', 'Say') { . ([scriptblock]::Create($f.Extent.Text)) }
}
foreach ($n in $ast.FindAll({ $args[0] -is [System.Management.Automation.Language.AssignmentStatementAst] -and $args[0].Left.Extent.Text -in '$SheetNames', '$SheetOptional' }, $false)) { . ([scriptblock]::Create($n.Extent.Text)) }
$Utf8 = New-Object System.Text.UTF8Encoding($false)
$Bundle = Join-Path $Root 'bundle'; $InstallRoot = Join-Path $Root 'program'; $InstallSheet = $SheetFile; $ExclusionMedia = $Media; $CorpusMedia = @(); $BaseCorpusMedia = ''; $BackupPath = $Backup
$IsDev = $Class -ne 'PRODUCTION'; $Meta = [pscustomobject]@{ signing = [pscustomobject]@{ class = $Class } }
$Meta | Add-Member status COMPLETE; $AcceptDevelopmentBuild = $Accept
function Test-Admin { $true }
if ($Mutating) { try { Assert-Mutating 'Install'; 'OK' } catch { "REFUSED $($_.Exception.Message)" }; return }
$script:BundleId = (Get-FileHash -Algorithm SHA256 (Join-Path $Bundle 'SHA256SUMS')).Hash.ToLower()
# the registry is stood in for by a file; the installed data by install.json
$rec = Join-Path $Root 'record.json'; $InstallJson = Join-Path $Root 'install.json'
function Get-SheetRecord { if (Test-Path $rec) { [IO.File]::ReadAllText($rec) } }
function Set-SheetRecord([string]$json) { [IO.File]::WriteAllText($rec, $json) }
try { Assert-Sheet; if ($Save) { Save-Sheet }; "OK $(if ($script:Sheet) { $script:Sheet.site } else { 'no sheet' })$(if ((Site-Mode) -ne 'development') { ' ' + (Site-Mode) })" } catch { "REFUSED $($_.Exception.Message)" }
