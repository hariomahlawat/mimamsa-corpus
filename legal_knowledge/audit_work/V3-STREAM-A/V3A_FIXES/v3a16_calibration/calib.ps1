# V3A-16 C1/C2 fixture calibration driver (declared plan). Sequential; each run in its own new v3r2_* root.
$runs = @(
  @{name='c1null_n20_r1';sw=20},@{name='c1null_n20_r2';sw=20},@{name='c1null_n20_r3';sw=20},
  @{name='c1null_n60_r1';sw=60},@{name='c1null_n60_r2';sw=60},@{name='c1null_n60_r3';sw=60},
  @{name='c1slab0_n60_r1';sw=60;slab0=1},@{name='c1slab0_n60_r2';sw=60;slab0=1},
  @{name='c2leak51_n60_r1';sw=60;leak=51},@{name='c2leak51_n60_r2';sw=60;leak=51},@{name='c2leak51_n60_r3';sw=60;leak=51},
  @{name='c2leak512_n60_r1';sw=60;leak=512},@{name='c2leak512_n60_r2';sw=60;leak=512},@{name='c2leak512_n60_r3';sw=60;leak=512}
)
$log = '<SCRATCH>\v3a16-win\calib_driver.log'
foreach ($r in $runs) {
  Remove-Item Env:DOTNET_gcServer, Env:DOTNET_GCDynamicAdaptationMode, Env:DOTNET_JitHostMaxSlabCache, Env:MIMAMSA_V3R2_LEAK_KIB, Env:MIMAMSA_V3R2_LEAK_HOOK -ErrorAction SilentlyContinue
  if ($r.slab0) { $env:DOTNET_JitHostMaxSlabCache = '0' }
  if ($r.leak) { $env:MIMAMSA_V3R2_LEAK_KIB = "$($r.leak)"; $env:MIMAMSA_V3R2_LEAK_HOOK = '<SCRATCH>\v3r2_leakhook_bin\V3r2LeakHook.dll' }
  $root = "<SCRATCH>\v3r2_cal_$($r.name)"
  "$(Get-Date -Format s) START $($r.name)" | Add-Content $log
  & '<SCRATCH>\succ-lifecycle\app\b1\bench\local\v3r2_lifecycle.ps1' -Root $root -Switches $r.sw -Configuration Release -NoBuild -UseLocalSecrets -Data '<DATA>' *> "$root.console.log"
  "$(Get-Date -Format s) END $($r.name) exit $LASTEXITCODE" | Add-Content $log
}
Remove-Item Env:DOTNET_JitHostMaxSlabCache, Env:MIMAMSA_V3R2_LEAK_KIB, Env:MIMAMSA_V3R2_LEAK_HOOK -ErrorAction SilentlyContinue
"$(Get-Date -Format s) ALL_DONE" | Add-Content $log
