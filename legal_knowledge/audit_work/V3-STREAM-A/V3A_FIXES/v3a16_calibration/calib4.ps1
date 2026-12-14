# V3A-16 C2c driver (declared in 79910b89). Sequential, alternating null/leak; each run in its own v3r2_* root.
$runs = foreach ($i in 1..12) { @{name="c2c_null_n200_r$i";sw=200}; @{name="c2c_leak51_n200_r$i";sw=200;leak=51} }
$log = '<SCRATCH>\v3a16-win\calib_driver.log'
foreach ($r in $runs) {
  Remove-Item Env:DOTNET_gcServer, Env:DOTNET_GCDynamicAdaptationMode, Env:DOTNET_JitHostMaxSlabCache, Env:MIMAMSA_V3R2_LEAK_KIB, Env:MIMAMSA_V3R2_LEAK_HOOK -ErrorAction SilentlyContinue
  $env:DOTNET_JitHostMaxSlabCache = '0'
  if ($r.leak) { $env:MIMAMSA_V3R2_LEAK_KIB = "$($r.leak)"; $env:MIMAMSA_V3R2_LEAK_HOOK = '<SCRATCH>\v3r2_leakhook_bin3\V3r2LeakHook.dll' }
  $root = "<SCRATCH>\v3r2_cal_$($r.name)"
  "$(Get-Date -Format s) START $($r.name)" | Add-Content $log
  & '<SCRATCH>\succ-lifecycle\app\b1\bench\local\v3r2_lifecycle.ps1' -Root $root -Switches $r.sw -Configuration Release -NoBuild -UseLocalSecrets -Data '<DATA>' *> "$root.console.log"
  "$(Get-Date -Format s) END $($r.name) exit $LASTEXITCODE" | Add-Content $log
}
Remove-Item Env:DOTNET_JitHostMaxSlabCache, Env:MIMAMSA_V3R2_LEAK_KIB, Env:MIMAMSA_V3R2_LEAK_HOOK -ErrorAction SilentlyContinue
"$(Get-Date -Format s) ALL_DONE" | Add-Content $log
