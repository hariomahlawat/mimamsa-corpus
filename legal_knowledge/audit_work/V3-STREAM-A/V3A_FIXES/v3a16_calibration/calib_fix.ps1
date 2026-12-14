Remove-Item Env:DOTNET_gcServer, Env:DOTNET_GCDynamicAdaptationMode, Env:DOTNET_JitHostMaxSlabCache -ErrorAction SilentlyContinue
$env:MIMAMSA_V3R2_LEAK_KIB = '512'; $env:MIMAMSA_V3R2_LEAK_HOOK = '<SCRATCH>\v3r2_leakhook_bin3\V3r2LeakHook.dll'
$root = '<SCRATCH>\v3r2_cal_c2leak512_n60_r1fix2'
"$(Get-Date -Format s) START c2leak512_n60_r1fix2 (second replacement for r1, tooling defect)" | Add-Content '<SCRATCH>\v3a16-win\calib_driver.log'
& '<SCRATCH>\succ-lifecycle\app\b1\bench\local\v3r2_lifecycle.ps1' -Root $root -Switches 60 -Configuration Release -NoBuild -UseLocalSecrets -Data '<DATA>' *> "$root.console.log"
"$(Get-Date -Format s) END c2leak512_n60_r1fix2 exit $LASTEXITCODE" | Add-Content '<SCRATCH>\v3a16-win\calib_driver.log'
