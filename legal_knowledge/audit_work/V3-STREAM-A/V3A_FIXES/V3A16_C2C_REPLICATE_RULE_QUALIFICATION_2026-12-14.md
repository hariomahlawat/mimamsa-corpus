# V3A-16 C2c: fixture qualification of a replicate-run (pooled) rule. DECLARED BEFORE EXECUTION, 2026-12-14

**Authority.** Fixture calibration under the owner's C0–C2 authorisation of 2026-12-14. The owner then chose the
"replicate runs" direction (2026-12-14) after C2b showed one run cannot reach 80% power at the 0.05 limit.

**What this is not.**
- It is not C3 or C4, and it is not corpus scale.
- It does not reclassify the adverse GROWING result.
- It has no release or signing consequence; signing stays on HOLD.
- The leak hook remains fixture-only and separate from release candidates.

## Why

C2b (`0f0f3ca1`) found three things:
- **Between-run variation dominates.** The between-run slope SD is about 0.025 MiB/switch, 3–4× the single-run
  SE_AR. A rule whose unit is the run, with between-run variance in the SE, is the natural correction.
- **The null drifts.** Null runs gave slopes of +0.026, +0.052 and −0.001 for `private_mb` (fit from switch 40,
  N100). The null drift consumes about half the margin to the limit.
- **Injected leaks are partly absorbed.** A leak of 51 KiB/switch (0.0498 MiB/switch) raised the measured slope by
  only +0.016 to +0.030 in a 60-switch window, because `NativeMemory.Alloc` reuses free process-heap space before it
  commits more.
  - The measured slope of a leak run therefore sat close to, and on average below, the limit: `private_mb` slopes
    were 0.041–0.056.
  - **A pooled rule can then return BOUNDED for a real leak at the limit once enough runs are pooled.** C2c tests
    whether that happens, and whether a longer window (N200) lets absorption saturate.

## Runs (fixed now)

- **24 runs**, in this order: null r1, leak r1, null r2, leak r2, … up to r12. Alternating spreads time-of-day drift
  across both arms.
- **Settings.** Every run uses:
  - fixture scale, Release, `-NoBuild`, harness `c9f163a9`;
  - `DOTNET_JitHostMaxSlabCache=0`;
  - N = **200**.
- **Leak arm.** `MIMAMSA_V3R2_LEAK_KIB=51`, with hook `V3r2LeakHook.dll` from `v3r2_leakhook_bin3` (the hook used for
  C2b).
- **Run roots.** Each run gets its own `v3r2_cal_c2c_*` root. The existing runner and its free-RAM guard apply.
- **No replacements.** A run that fails, aborts or has any C0-invalid sample is INVALID: it is kept, disclosed and
  excluded, and the arm's R drops. If more than 2 runs in an arm are INVALID, that arm is reported as INVALID and
  every statistic below is descriptive only.

## Analysis (fixed now)

**Acceptance metrics.** `private_mb` and `vm_private_commit_outside_gc_mb`.

**Per run.** For each acceptance metric, fit OLS y = a + b·switch + c·[generation = A] and take the slope b. Fit two
windows:
- **W200:** switches 40–200. This is the primary window.
- **W100:** switches 40–100, for comparison with C2b.

**Pooled rule at R runs.** The run is the unit. For each metric and window:
- b̄ is the mean of the R slopes, s is their SD, and SE = s/√R with df = R − 1.
- U = b̄ + t.95,R−1·SE, and L = b̄ − t.95,R−1·SE.
- **GROWING** if Holm across the two metrics rejects slope ≤ 0.05. The larger z = (b̄ − 0.05)/SE is tested against
  t.975,R−1, then the other against t.95,R−1.
- **BOUNDED** if U < 0.05 for both metrics.
- **INCONCLUSIVE** otherwise.

Within-run autocorrelation needs no ρ model: the runs are independent processes, and s measures the total run-level
variation directly.

**Retained metrics, reported only.** `handles`, `threads` and `gc_heap_size_mb` get a pooled step. This is the mean
over runs of the last-quarter mean minus the first-quarter mean of each run's W200 samples. It is compared with the
limit (0.5, 0.05 or 0.02) × the switches between the quarter midpoints.

**Reported.**
1. The pooled outcome for each arm at R = 12, in W200 and W100.
2. **Recovery** = (b̄_leak − b̄_null) / 0.0498 per metric and window, with a Welch 90% interval.
3. **Bootstrap.** 10,000 resamples of runs with replacement, seed 20261214, at R ∈ {4, 6, 8, 10, 12}:
   - P(BOUNDED) in the null arm, which is the power;
   - P(BOUNDED) in the leak arm, which is the false-BOUNDED rate;
   - P(GROWING) in each arm.

   The bootstrap is descriptive. Resampling 12 runs understates the run-to-run variance a little.

## Qualification criteria (fixed now; in W200)

- **Q1.** The leak arm at R = 12 is **not** BOUNDED.
- **Q2.** The bootstrap false-BOUNDED rate in the leak arm is **≤ 0.05** at every R considered for C4.
- **Q3.** The bootstrap BOUNDED rate in the null arm is **≥ 0.80** at the R proposed for C4.

**Consequences.**
- **Q1 or Q2 fails:** the pooled rule cannot be described as detecting a leak at 0.05 MiB/switch. It would bound
  committed-memory growth only. C3 r3 would record that, and the owner decides whether that is acceptable or the
  window must be longer.
- **Q3 fails:** the rule is underpowered at the fixture with R ≤ 12, and C3 r3 records it.
- In either case, nothing is re-run to pass. Any further fixture arm is declared in writing before it runs.
