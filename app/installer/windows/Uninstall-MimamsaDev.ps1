<#
C16 S3-C (B07): DEVELOPMENT/TEST uninstaller. Removes the services (and with them the virtual accounts), the firewall rule
and the application binaries. It PRESERVES every site data root, the vault, the generations and the append-only stores
(journal, activation log, exclusions): architecture section 10, plan B07 "Uninstall preserves site data".
  Uninstall-MimamsaDev.ps1 -Config <install.json>
#>
[CmdletBinding()]
param([Parameter(Mandatory)] [string] $Config)
$ErrorActionPreference = 'Stop'
$cfg = Get-Content -Raw $Config | ConvertFrom-Json
$R = $cfg.roots
$web = if ($cfg.identities.web) { $cfg.identities.web } else { 'MimamsaWeb' }
$act = if ($cfg.identities.activation) { $cfg.identities.activation } else { 'MimamsaActivation' }
# "Stopped" is reported a moment before the process lets go of its files, so its exit is waited for as well. Only the two
# installed services are stopped; any other process running from the application folder is waited for, never ended.
function Stop-MimamsaService([string[]]$Names, [string]$Folder, [int]$TimeoutSeconds = 60) {
    foreach ($n in $Names) {
        $s = Get-Service -Name $n -ErrorAction SilentlyContinue
        if ($s -and $s.Status -ne 'Stopped') { Stop-Service -Name $n -Force; $s.WaitForStatus('Stopped', [TimeSpan]::FromSeconds($TimeoutSeconds)) }
    }
    $prefix = [IO.Path]::GetFullPath($Folder).TrimEnd('\') + '\'; $until = (Get-Date).AddSeconds($TimeoutSeconds)
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) })
        if ($busy.Count -eq 0) { return }
        if ((Get-Date) -gt $until) { throw "still running from ${Folder} after $TimeoutSeconds s: $(($busy | ForEach-Object { "$($_.Name) ($($_.ProcessId))" }) -join ', '). Nothing was replaced or removed." }
        Start-Sleep -Milliseconds 250
    }
}
Stop-MimamsaService @($web, $act) $R.application
foreach ($s in @($web, $act)) {
    if (Get-Service -Name $s -ErrorAction SilentlyContinue) {
        sc.exe delete $s | Out-Null
    }
}
Get-NetFirewallRule -Group 'Mimamsa' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
foreach ($d in @('web', 'activation')) {
    $p = Join-Path $R.application $d
    if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}
$kept = foreach ($k in @('site', 'text_store', 'search_index', 'vectors', 'import', 'uploads', 'config', 'backup', 'logs')) { "$k=$($R.$k)" }
"uninstalled services and binaries; preserved: " + ($kept -join '; ')
