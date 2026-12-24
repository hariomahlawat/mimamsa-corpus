# Starts the internal evaluation build in this folder and opens it in the browser. Closing this window, or Ctrl+C, stops it.
# Accounts and saved work are kept in the build's own database between starts. Nothing is installed and nothing leaves this computer.
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$b = Get-Content -Raw (Join-Path $PSScriptRoot 'build.json') | ConvertFrom-Json -AsHashtable; $l = $b.launch
$url = "http://127.0.0.1:$($l.port)"
function Listening([int]$p) { $c = [Net.Sockets.TcpClient]::new(); try { $c.Connect('127.0.0.1', $p); $true } catch { $false } finally { $c.Dispose() } }
function Secret([string]$file) { (Get-Content -Raw -LiteralPath $file).Trim() }
if (Listening $l.port) { Write-Host "Something already answers at $url. If it is MIMAMSA, it is running: open that address."; if (-not $NoBrowser) { Start-Process $url }; return }

foreach ($line in Get-Content (Join-Path $PSScriptRoot 'SHA256SUMS')) {
    $sha, $rel = $line -split '  ', 2
    if ((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot $rel)).Hash -ne $sha) { throw "This build was changed after it was made: $rel" }
}
if (-not (Listening $l.pgPort)) {
    Write-Host 'Starting the database ...'
    & (Join-Path $l.pgBin 'pg_ctl.exe') start -D $l.pgData -o "-p $($l.pgPort)" -l (Join-Path $PSScriptRoot 'database.log') -w | Out-Null
    if ($LASTEXITCODE) { throw 'The database did not start. See database.log in this folder.' }
}
$psql = Join-Path $l.pgBin 'psql.exe'
try {
    $env:PGPASSWORD = Secret $l.adminPasswordFile
    $sql = { param($q) & $psql -h 127.0.0.1 -p $l.pgPort -U $l.adminRole -d postgres -X -q -t -A -v ON_ERROR_STOP=1 -c $q; if ($LASTEXITCODE) { throw 'The database refused the connection.' } }
    if ((& $sql "SELECT 1 FROM pg_database WHERE datname = '$($l.database)'") -ne '1') { & $sql "CREATE DATABASE `"$($l.database)`" OWNER `"$($l.appRole)`"" }
} finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }

foreach ($k in $b.settings.Keys) { Set-Item "env:$($k -replace ':','__')" ([string]$b.settings[$k]) }
$dsn = [Data.Common.DbConnectionStringBuilder]::new()   # it quotes a password that holds ; or =
$dsn['Host'] = '127.0.0.1'; $dsn['Port'] = $l.pgPort; $dsn['Username'] = $l.appRole; $dsn['Password'] = Secret $l.appPasswordFile; $dsn['Database'] = $l.database; $dsn['Maximum Pool Size'] = 10
$env:Mimamsa__Db = $dsn.ConnectionString; Remove-Variable dsn
$env:ASPNETCORE_URLS = $url
$dll = Join-Path $PSScriptRoot 'app/Mimamsa.Web.dll'
Push-Location (Join-Path $PSScriptRoot 'app')
try {
    $mark = Join-Path $PSScriptRoot 'account-made'
    if (-not (Test-Path $mark)) {
        Write-Host "`nFirst start: choose your own sign-in for this build. It is kept only on this computer."
        do { $name = (Read-Host 'User name').Trim() } until ($name -match '^[A-Za-z0-9._-]{3,40}$')
        do {
            $one = Read-Host 'Password (at least 12 characters)' -MaskInput; $two = Read-Host 'The same password again' -MaskInput
            $ok = $one.Length -ge 12 -and $one -ceq $two; if (-not $ok) { Write-Host 'Too short, or the two differ. Please try again.' }
        } until ($ok)
        try { $env:MIMAMSA_NEW_PASSWORD = $one; $r = dotnet $dll --add-user $name Admin; if ($LASTEXITCODE -or $r -notin 'created', 'exists') { throw 'The account was not made.' } }
        finally { Remove-Item Env:MIMAMSA_NEW_PASSWORD -ErrorAction SilentlyContinue; Remove-Variable one, two -ErrorAction SilentlyContinue }
        Set-Content $mark $name
        if ($r -eq 'exists') { Write-Host 'That user name already existed; its earlier password still applies.' }
    }
    Write-Host 'Starting MIMAMSA. This takes about a minute ...'
    $p = Start-Process dotnet -ArgumentList "`"$dll`"" -NoNewWindow -PassThru -RedirectStandardOutput (Join-Path $PSScriptRoot 'mimamsa.log') -RedirectStandardError (Join-Path $PSScriptRoot 'mimamsa-errors.log')
    [void]$p.Handle
    try {
        $until = (Get-Date).AddMinutes(10)
        while (-not (Listening $l.port)) {
            if ($p.HasExited) { throw 'MIMAMSA stopped while starting. See mimamsa-errors.log and mimamsa.log in this folder.' }
            if ((Get-Date) -gt $until) { throw 'MIMAMSA did not start within ten minutes. See mimamsa.log in this folder.' }
            Start-Sleep -Milliseconds 500
        }
        Write-Host "`nMIMAMSA is ready at $url`nKeep this window open while you use it. Close it to stop."
        if (-not $NoBrowser) { Start-Process $url }
        $p.WaitForExit()
    } finally { if (-not $p.HasExited) { $p.Kill($true) } }
} finally { Pop-Location; Remove-Item Env:Mimamsa__Db -ErrorAction SilentlyContinue }
