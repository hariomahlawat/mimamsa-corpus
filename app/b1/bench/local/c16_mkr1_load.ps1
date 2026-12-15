# C16 MKR-1: development load test (1, 10, 25 users; OD-S4-15) against the FULL-CORPUS serving site. Local helper.
# Same harness and settings as app/b1/evidence/c16_s4_site/LOAD_TEST.md (REAL-SAMPLE), so the figures compare:
# b1server.py (TEST mode, seeded test accounts) + load_test.py, disposable database on the private dev cluster
# 127.0.0.1:55499 (created here, dropped at the end), below-normal priority, affinity 6 of 12 CPUs for service AND
# load generator. Test mode resets state, so it is pointed ONLY at the disposable database created here.
# Usage: c16_mkr1_load.ps1 -Site <serving site> -Out <result json> -Log <svc log> [-Engine memory|disk] [-Label FULL-CORPUS]
param([Parameter(Mandatory)][string]$Site, [Parameter(Mandatory)][string]$Out, [Parameter(Mandatory)][string]$Log,
      [string]$Engine = 'memory', [string]$Label = 'FULL-CORPUS', [int]$Seconds = 60, [int]$Warmup = 10, [int]$Port = 5881)
$ErrorActionPreference = 'Stop'
$D = 'E:\Mimamsa-Data'; $W = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path
$py = "$D\venv\Scripts\python.exe"; $psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
$db = 'c16mkr1_lt_' + $Engine
function Db($sql) {
  $env:PGPASSWORD = (Get-Content -Raw "$D\secrets\pg_superuser.pw").Trim()
  & $psql -h 127.0.0.1 -p 55499 -U mimamsa_su -d postgres -q -c $sql 2>&1 | Out-Null
  Remove-Item Env:PGPASSWORD
}
Db "DROP DATABASE IF EXISTS $db WITH (FORCE);"; Db "CREATE DATABASE $db OWNER mimamsa;"
$app = (Get-Content -Raw "$D\secrets\pg_mimamsa.pw").Trim()
$dsn = "Host=127.0.0.1;Port=55499;Username=mimamsa;Password=$app;Database=$db;Maximum Pool Size=100"
$env:Mimamsa__Diagnostics__Enabled = 'true'
$env:Mimamsa__Search__Engine = $Engine
if ($Engine -eq 'disk') { $env:Mimamsa__Text__Store = 'disk' }
$me = Get-Process -Id $PID; $me.PriorityClass = 'BelowNormal'; $me.ProcessorAffinity = [IntPtr]0x3F   # children inherit
try {
  & $py -I "$W\app\b1\tests\b1server.py" --site $Site --db $dsn --port $Port --log $Log -- `
      $py -I "$W\app\b1\bench\load_test.py" --label $Label --profiles 1,10,25 --seconds $Seconds --warmup $Warmup --service-log $Log --out $Out
  $rc = $LASTEXITCODE
} finally {
  Remove-Item Env:Mimamsa__Search__Engine, Env:Mimamsa__Text__Store -ErrorAction SilentlyContinue
  Db "DROP DATABASE IF EXISTS $db WITH (FORCE);"
}
exit $rc
