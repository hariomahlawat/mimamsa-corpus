# C16 MKR-1: full-scale operations journey (switch, DELTA, backup, restore, rollback, retention) on ISOLATED installs:
# c16_s3_acceptance.py mkr1-ops -> S3cRestoreJourneyTests.Mkr1ScaleOperations. Local helper (paths of this host).
# Private development cluster 127.0.0.1:55499 only; the journey creates and drops its own c16s3c_mk*_* databases and
# roles; the connection base is c16mkr1_base (owned by the app role). No other database and no service is touched.
# Credentials go only into this process's environment; nothing prints them.
# Usage: c16_mkr1_ops.ps1 -Work <new dir on E:> -Evidence <json>
param([Parameter(Mandatory)][string]$Work, [Parameter(Mandatory)][string]$Evidence,
      [string]$BaseBuild = 'E:\Mimamsa-Data\c16mkr1\devbase\build\B-20261205-mkr1-devbase-f8a46dfa',
      [string]$DeltaBuild = 'E:\Mimamsa-Data\c16mkr1\devdelta\build\B-20261205-mkr1-devdelta-f8a46dfa',
      [string]$Key = 'E:\Mimamsa-Data\c16mkr1\dev-keys\release-dev.key')
$ErrorActionPreference = 'Stop'
$D = 'E:\Mimamsa-Data'; $W = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path
$py = "$D\venv\Scripts\python.exe"; $pgbin = 'C:\Program Files\PostgreSQL\18\bin'
if (Test-Path $Work) { throw "--Work must be a new directory" }
$su = (Get-Content -Raw "$D\secrets\pg_superuser.pw").Trim(); $app = (Get-Content -Raw "$D\secrets\pg_mimamsa.pw").Trim()
New-Item -ItemType Directory -Force $Work, "$Work\s3c", "$Work\tmp" | Out-Null
$env:MIMAMSA_TEST_DB = "Host=127.0.0.1;Port=55499;Username=mimamsa;Password=$app;Database=c16mkr1_base;Maximum Pool Size=20"
$env:MIMAMSA_TEST_PG_ADMIN = "Host=127.0.0.1;Port=55499;Username=mimamsa_su;Password=$su;Database=postgres"
$env:MIMAMSA_PG_BIN = $pgbin
$env:MIMAMSA_S3C_DIR = "$Work\s3c"
$env:TEMP = "$Work\tmp"; $env:TMP = "$Work\tmp"
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
& $py -I "$W\app\b1\build\c16_s3_acceptance.py" mkr1-ops --base-build $BaseBuild --delta-build $DeltaBuild --key $Key --work $Work `
    --configuration Release --evidence $Evidence `
    --level 'FULL-CORPUS: MKR-1 scale operations on isolated dev releases devbase (3,712) -> devdelta (DELTA, 4,302 served); development-signed; not target-host, not production'
$rc = $LASTEXITCODE
Remove-Item Env:MIMAMSA_TEST_DB, Env:MIMAMSA_TEST_PG_ADMIN -ErrorAction SilentlyContinue
exit $rc
