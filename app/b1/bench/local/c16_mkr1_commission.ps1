# C16 MKR-1: commission the full-corpus development release on an ISOLATED site through the existing acceptance
# journey (c16_s3_acceptance.py real-sample -> S3cRestoreJourneyTests.S3AcceptanceRealSample). Local helper (paths of
# this host). Private development cluster 127.0.0.1:55499 only; the journey creates and drops its own c16s3c_acc*_*
# databases and roles. The connection base is a NEW database c16mkr1_base owned by the app role. No existing database
# (mimamsa_b1*, c15int_*, c16int_*, ...) and no installed service is touched. Credentials go only into this process's
# environment; nothing prints them.
# Usage: c16_mkr1_commission.ps1 -Work <dir on E:> -Evidence <json> [-SkipRefusals]
param([Parameter(Mandatory)][string]$Work, [Parameter(Mandatory)][string]$Evidence, [switch]$SkipRefusals,
      [string]$Build = 'E:\Mimamsa-Data\c16mkr1\build1\build\B-20261205-real-full-f8a46dfa',
      [string]$Key = 'E:\Mimamsa-Data\c16mkr1\dev-keys\release-dev.key')
$ErrorActionPreference = 'Stop'
$D = 'E:\Mimamsa-Data'; $W = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path
$py = "$D\venv\Scripts\python.exe"; $pgbin = 'C:\Program Files\PostgreSQL\18\bin'
$su = (Get-Content -Raw "$D\secrets\pg_superuser.pw").Trim(); $app = (Get-Content -Raw "$D\secrets\pg_mimamsa.pw").Trim()
$env:PGPASSWORD = $su
$exists = & "$pgbin\psql.exe" -h 127.0.0.1 -p 55499 -U mimamsa_su -d postgres -At -c "select 1 from pg_database where datname='c16mkr1_base';"
if (-not $exists) { & "$pgbin\psql.exe" -h 127.0.0.1 -p 55499 -U mimamsa_su -d postgres -q -c "CREATE DATABASE c16mkr1_base OWNER mimamsa;" | Out-Null }
Remove-Item Env:PGPASSWORD
New-Item -ItemType Directory -Force $Work, "$Work\s3c" | Out-Null
$env:MIMAMSA_TEST_DB = "Host=127.0.0.1;Port=55499;Username=mimamsa;Password=$app;Database=c16mkr1_base;Maximum Pool Size=20"
$env:MIMAMSA_TEST_PG_ADMIN = "Host=127.0.0.1;Port=55499;Username=mimamsa_su;Password=$su;Database=postgres"
$env:MIMAMSA_PG_BIN = $pgbin
$env:MIMAMSA_S3C_DIR = "$Work\s3c"          # journey scratch on E:, not %TEMP% on C:
$env:TEMP = "$Work\tmp"; $env:TMP = "$Work\tmp"; New-Item -ItemType Directory -Force "$Work\tmp" | Out-Null   # importer record store
$args2 = @('-I', "$W\app\b1\build\c16_s3_acceptance.py", 'real-sample', '--build', $Build, '--key', $Key, '--work', $Work,
           '--configuration', 'Release', '--evidence', $Evidence,
           '--level', 'FULL-CORPUS: MKR-1 development build B-20261205-real-full-f8a46dfa (4,302 served, development-signed), isolated local site; not target-host, not production')
if ($SkipRefusals) { $args2 += '--skip-refusals' }
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'   # children (python, dotnet, the web host) inherit it
& $py @args2
$rc = $LASTEXITCODE
Remove-Item Env:MIMAMSA_TEST_DB, Env:MIMAMSA_TEST_PG_ADMIN -ErrorAction SilentlyContinue
exit $rc
