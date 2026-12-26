# R1.1 integration of 5.5 (web role, schema by Setup) and 5.6 (maintenance identity) in Setup's update/start/gate paths.
# Loads Setup's top-level functions from the script's AST and stubs every system call; nothing on the host changes.
[CmdletBinding(SupportsShouldProcess)] param([string]$Script, [string]$Case)
$ErrorActionPreference = 'Stop'
$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)
foreach ($f in $ast.FindAll({ $args[0] -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) {
    if ($f.Parent.Parent -eq $ast -and $f.Name -notin 'Done','IsDone','Attempt') { . ([scriptblock]::Create($f.Extent.Text)) }
}
$script:calls = New-Object System.Collections.Generic.List[string]
function rec($s) { $script:calls.Add($s) }
# environment of an installed RC-3 site (all paths fake; nothing touches the system)
$Secrets = 'C:\fake\cfg\secrets'; $Site = 'C:\fake\site'; $Cfg = 'C:\fake\cfg'; $DataRoot = 'C:\fake\data'; $AppDir = 'C:\fake\app'; $Port = 8080; $IsDev = $true
$DbName = 'mimamsa'; $Owner = 'mimamsa_owner'; $WebSvc = 'MimamsaWeb'; $WebRole = 'mimamsa_web'; $WebMaxPool = 12; $Bundle = 'C:\fake\bundle'; $MeaningDir = 'C:\fake\app\meaning'; $ManualDir = 'C:\fake\data\manual'; $ManualStore = ''; $WebExe = 'C:\fake\app\web\Mimamsa.Web.exe'
$script:BundleId = 'r11bundle'; $script:AppFromBundle = $false
$Meta = [pscustomobject]@{ kind = 'update'; applies_to = @{ bundle_id = 'rc3bundle' }; release = 'R1.1'; capabilities = @('activation-pipe-maintenance-identity')
    components = @([pscustomobject]@{ name = 'application' }, [pscustomobject]@{ name = 'corpus'; unchanged_from_base = $true }) }
$script:installed = [pscustomobject]@{ bundle_id = 'rc3bundle' + ('0' * 20); capabilities = $null }
$Meta.applies_to.bundle_id = $script:installed.bundle_id
function Get-Content { param([switch]$Raw, $Path) ; if ("$Path" -like '*INSTALLED_BUNDLE.json') { return ($script:installed | ConvertTo-Json -Depth 5) } ; 'pw-' + [IO.Path]::GetFileNameWithoutExtension("$Path") }
function Get-Installed { $script:installed }
function Save-Installed($i) { $script:installed = $i }
function Say { }
function Test-Path { $false }
function New-Item { } ; function Remove-Item { } ; function Copy-Item { }
function Stop-Service { rec 'stop' }
function Start-Service { rec 'start' }
function Wait-Web { rec 'wait' }
function Invoke-Installer { rec 'installer' }
function Replace-Dir { param($a, $b) rec "replace:$([IO.Path]::GetFileName($b))" }
function Protect-ServiceKey { }
function Get-ItemProperty { [pscustomobject]@{ Environment = @('Mimamsa__Db=OWNER-DSN') } }
function Set-ItemProperty { param($Path, $Name, $Type, $Value) $script:env = $Value; rec "env:$(($Value | Where-Object { $_ -like 'Mimamsa__Db=*' }) -replace 'Password=[^;]*','Password=***')" }
function Ensure-WebSchema { rec 'ensure-schema'; if ($Case -eq 'schema-fails') { throw 'WEB_ROLE_NEEDS_POSTGRESQL_17' } }
function Grant-BackupSequences { rec 'grant-backup' }
function Step-InstallPrerequisites { } ; function Expand-Python { } ; function Save-Register { } ; function Assert-Mutating { }
function Log { }
function Save-Sheet { rec 'sheet' }
switch ($Case) {
  'update' { Step-ApplyUpdate }
  'schema-fails' { try { Step-ApplyUpdate } catch { rec "threw:$($_.Exception.Message.Substring(0,40))" } }
  'start' { Step-StartService }
  'gate-rc3' { $script:AppFromBundle = $false; $script:installed.capabilities = $null; try { Assert-GenerationChange 'rollback'; rec 'allowed' } catch { rec ($_.Exception.Message.Split(':')[0]) } }
  'gate-r11' { $script:AppFromBundle = $false; $script:installed.capabilities = @('activation-pipe-maintenance-identity'); try { Assert-GenerationChange 'rollback'; rec 'allowed' } catch { rec ($_.Exception.Message.Split(':')[0]) } }
}
"$Case => " + ($script:calls -join ' > ')
if ($Case -eq 'update') { "  env: " + (($script:env | Where-Object { $_ -match 'DbSchema|AllowedSids|Mimamsa__Db=' }) -replace 'Password=[^;]*','Password=***' -join ' | ') ; "  installed capabilities: " + ($script:installed.capabilities -join ',') }
