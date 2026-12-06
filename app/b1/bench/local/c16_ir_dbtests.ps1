# C16 independent-review corrective actions: run the database-backed test classes (real web process journeys: S3-D web,
# CP-1 slice, S3-C restore fixture journey) against the PRIVATE development cluster 127.0.0.1:55499 only. Each test
# creates and drops its own disposable c16s3d_*/c16s3c_* databases (guarded by prefix); the connection base is
# c16mkr1_base. No operational database and no service is touched. Credentials go only into this process's
# environment; nothing prints them. Local helper (paths of this host).
# Usage: c16_ir_dbtests.ps1 -Filter <dotnet test filter> [-Site <fixture site>] [-Configuration Debug|Release]
param([Parameter(Mandatory)][string]$Filter, [string]$Site = 'E:\Mimamsa-Data\ir-syn', [string]$Configuration = 'Debug')
$ErrorActionPreference = 'Stop'
$D = 'E:\Mimamsa-Data'; $W = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path
$su = (Get-Content -Raw "$D\secrets\pg_superuser.pw").Trim(); $app = (Get-Content -Raw "$D\secrets\pg_mimamsa.pw").Trim()
$env:MIMAMSA_TEST_DB = "Host=127.0.0.1;Port=55499;Username=mimamsa;Password=$app;Database=c16mkr1_base;Maximum Pool Size=20"
$env:MIMAMSA_TEST_PG_ADMIN = "Host=127.0.0.1;Port=55499;Username=mimamsa_su;Password=$su;Database=postgres"
$env:MIMAMSA_PG_BIN = 'C:\Program Files\PostgreSQL\18\bin'
$env:MIMAMSA_TEST_SITE = "$Site\site"; $env:MIMAMSA_TEST_MAP = "$Site\fixture_map.json"
$tmp = "$D\ir-tmp"; New-Item -ItemType Directory -Force $tmp | Out-Null
$env:TEMP = $tmp; $env:TMP = $tmp
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
try {
    dotnet test "$W\app\b1\tests\Mimamsa.Tests" -c $Configuration --filter $Filter 2>&1 |
        Select-String -Pattern 'error CS|Failed |Passed!|Failed!|Error Message|  Expected|  Actual' -Context 0,3
}
finally { Remove-Item Env:MIMAMSA_TEST_DB, Env:MIMAMSA_TEST_PG_ADMIN -ErrorAction SilentlyContinue }
