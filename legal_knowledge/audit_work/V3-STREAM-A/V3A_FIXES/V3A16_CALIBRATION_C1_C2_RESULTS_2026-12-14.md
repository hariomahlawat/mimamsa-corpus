# V3A-16 calibration C1/C2 results (fixture scale, 2026-12-14)

**Authority and status.**
- Owner authorisation (2026-12-14) for C0, C1 and C2. The plan and the supplementary arms were declared before
  execution (`afcd60ed`, `c3e3cd3e`).
- Harness on `claude/v3-successor-lifecycle-diag`, at `681cb230`, `bcd180c4`, `c9f163a9`.
- All runs are fixture scale (SYN site), Release, Workstation GC.
- **These are calibration evidence, not acceptance evidence.** No acceptance threshold or verdict input changed.
- The adverse corpus GROWING result is preserved and not reclassified. V3A-16 stays OPEN and signing stays on HOLD.

**Evidence.**
- `v3a16_calibration/`: per-run samples and summaries, the driver log, the analysis script and its outputs. Paths use
  placeholders.
- The `verdict` field in each summary is the **old** point-slope rule. It is recorded, not used.

## Every run, including failures

| Run | Old-rule verdict | Notes |
|---|---|---|
| c1null N20 ×3 | GROWING ×3 | slope +0.58 MiB/switch in each: still in JIT warm-up |
| c1null N60 ×3 | BOUNDED ×3 | slope −0.16 to −0.20, biased by the slab-cache sawtooth |
| c1slab0 N60 ×3, N100 ×1 | mixed | see below |
| c2leak51 N60 ×3 (default runtime) | BOUNDED/GROWING | slopes negative: the leak is masked |
| c2leak512 N60 r1 | **FAILED at switch 54** | defect in the test-only hook: an ack-file race (`UnauthorizedAccessException` in the hook's `File.Move`) terminated the web process. Kept |
| c2leak512 N60 r1fix | **ABORTED at switch 41** | the mirror-image race on the harness side. Kept |
| c2leak512 N60 r1fix2, r2, r3 | GROWING ×3 | completed |
| c2slab0leak51 N60 ×3, c2slab0leak512 N60 ×1 | — | see below |

- Both failures were in test-only code, fixed in `bcd180c4` and `c9f163a9`. Neither involved product code.
- C0 validity: **0 invalid samples in all 22 runs.**
  - The GC reservation base and the bookkeeping base were constant in every run.
  - Bookkeeping was identified by size after the adjacency rule failed at fixture scale (`681cb230`).

## Findings

1. **The JIT slab cache dominates the noise.**
   - Residual SD of `vm_private_commit_outside_gc_mb` falls from about 3.0 MiB (default) to about 0.6 MiB with
     `DOTNET_JitHostMaxSlabCache=0`, about 95% of the variance.
   - This also shows the setting took effect.
   - In the default runtime the cache fills and flushes in a sawtooth. A straight-line fit cannot model it, and its
     slope is biased by up to −0.19 MiB/switch even after the JIT plateau.
2. **Warm-up must follow JIT activity, not a fixed fraction.**
   - JIT compilation plateaus at switch 18–26: the first switch from which three consecutive switches each add fewer
     than 50 methods.
   - The 20% fixed warm-up leaves N20 runs entirely inside the ramp, so every N20 run shows +0.58 MiB/switch.
   - **This is the most likely explanation of short-run GROWING results generally.** At corpus scale it is not
     established.
3. **Positive control: the injected rates are recovered** (slab cache off, fit from the JIT plateau, AR(1)-adjusted SE,
   one-sided 95% bounds).

   | Arm | Outside-GC slope per run (MiB/switch) | `private_mb` slope | Expected |
   |---|---|---|---|
   | null N60 ×3 | +0.032, +0.006, +0.032 | +0.047, +0.016, +0.039 | ≈ 0 |
   | null N100 | **+0.017 [+0.010, +0.023]** | +0.025 [+0.016, +0.035] | ≈ 0 |
   | leak 0.05 ×3 | +0.070, +0.021, +0.093 | +0.160, +0.028, +0.129 | null + 0.050 |
   | leak 0.5 | **+0.516 [+0.498, +0.533]** | +0.544 [+0.530, +0.558] | null + 0.50 |

   - The fixture null has a real, small upward drift of about +0.017 MiB/switch (N100), below the limit.
   - At N60 the 0.05 leak is detected (lower bound ≥ 0.05) in 2 of 3 runs. The rule's power at the limit is marginal
     at N60. N100 gives SE_AR ≈ 0.004 at fixture scale.
   - `private_mb` exceeds the injected rate in two of the 51 KiB runs. The cause (heap-commit overhead of 51 KiB
     blocks?) is **not established**.
4. **Default-runtime leak detection fails at the limit.** With the default slab cache, the 0.05 leak runs gave slopes
   of −0.10 to −0.15, indistinguishable from the null. With the default runtime the replacement rule could not
   qualify at 0.05.
5. **The private-bytes gap.**
   - Fixture scale: a constant **6.0 MiB**, with SD close to zero.
   - The walk-bracket drift is at most 2.5 MiB, so the gap is not a timing artefact at fixture scale.
   - Writable IMAGE commit (copy-on-write candidates) is 3.6 MiB of it. Writable MAPPED commit is 0.
   - Corpus scale (38–102 MiB, earlier runs without bracket fields): its switch-to-switch changes do not track GC commit
     changes (r = −0.03 adverse, −0.28 bounded). **It remains unidentified at corpus scale.**
   - A corpus run with the bracket fields is needed to characterise it. That run is outside the C1/C2 authorisation
     (fixture only) and goes into the C3 proposal.

## Consequences for C3 (proposals only; owner, Fable and Codex to decide)

- The verdict run should use `DOTNET_JitHostMaxSlabCache=0`.
  - This is a test-environment runtime setting, not a product modification.
  - The JIT slab cache is a byte-capped runtime cache. Its bound would be shown separately: the difference between a
    default-runtime arm and the verdict arm must stay within a stated cap with no trend.
- The fit starts at the JIT plateau.
- The model is OLS with the A/B term.
- AR(1)-adjusted SE.
- One-sided 95%; three outcomes.
- N sized from a **corpus** null under the same settings. Fixture SD does not transfer.

## Independent review by Fable (2026-12-14) and corrections

Fable recomputed everything from all 22 per-run JSONL files with its own code, read-only. The text above is kept as
written. **These corrections take precedence over it.**

**Confirmed.**
- The slab-cache noise reduction (about 96% of variance).
- Every slope, SE_AR and bound, to within ±0.0003.
- The N20 warm-up slopes.
- 0 C0-invalid samples.
- The fixture gap of 5.95–6.12 MiB, with within-run SD 0.06–0.16.
- AR(1) adequacy for the two acceptance metrics with the slab cache off (Newey-West at most 1.15× SE_AR).
- The plan commits precede their first runs: 19:17:00 before 19:17:43, and 19:35:36 before 19:35:42.

**Corrections.** The producer verified items 2 and 7.
1. **"The JIT plateaus at switch 18–26" is wrong.** That is only the first quiet patch.
   - In every run, later switches add 50 or more methods.
   - Bursts of 250–700 methods recur at about switches 30–33 and 59–61 (N100 increments after switch 19 include 286,
     317, 254 and 476). The period is roughly 30 s of wall-clock time.
   - The plateau start is data-dependent.
2. **The sawtooth description is only partly supported.**
   - The slab0 intervention supports the JIT host causally.
   - The shape is a drain from the ramp's high to about 15 MiB by switch 38, with refills tied to the ~30 s bursts. All
     six default N60 runs jump +7 then +4 MiB at switches 59–60. Without those two points the slopes are −0.20 to
     −0.26.
   - The bias is window-dependent and wall-clock-driven, so it will not transfer to corpus switch durations.
   - JIT slabs come from the process heap (reviewer, from memory), so NT heap decommit is the mechanism, not a rival
     cause.
3. **The positive control at the limit is weaker than stated.**
   - Control minus null recovers +0.047, −0.002 and +0.070.
   - Run r2 is flat at 17.71 MiB across switches 43–58, because committed heap headroom absorbed the leak.
   - Under the draft rule (L > limit, Holm) the outside-GC metric detects 1 of 3, not 2.
   - r2, with a true slope of about 0.07, gave U = 0.053: nearly a false BOUNDED.
   - Between-run slope SD in the leak arm (0.037 outside-GC, 0.069 private) is 2–4× the single-run SE_AR.
   - Fable item 10 (heap busy bytes, leak sized above heap headroom) was **not implemented** in C2. That is a gap in C2
     as run.
4. **Null drift and power.** The slab0 null slopes (+0.016 to +0.047 on `private_mb`) make the three N60 nulls
   INCONCLUSIVE, BOUNDED and INCONCLUSIVE under the draft rule. Only N100 passes.
5. **Disclosure.** The replacement runs `r1fix` and `r1fix2` (19:31–19:34) were not in the declared plan, which said
   "none is repeated". They were disclosed only afterwards, in the run table above. This is recorded as a deviation.
   The failed runs themselves are kept.
6. **"3.6 MiB of the gap is writable IMAGE"** is an assumption, not a demonstration.
7. **The walk-bracket drift spans −3.71 to +3.77 MiB**, not "at most 2.5" (verified by the producer). The gap is still
   steady at about 6 MiB, so the conclusion "not a timing artefact at fixture scale" stands.
8. **Evidence.** The plateau-fit script was missing. It is added as `v3a16_calibration/calib_plateau_fit.py`, which
   reproduces `calib_slab0_fits.json` exactly.

C3 is revised in response (revision 2).

## C2b: strengthened positive control (declared in C3 r2 §7 at `541d85f6`, 19:50; run 19:50–19:59)

**Runs.** 6 fixture runs, N100, slab cache off, harness `c9f163a9`. All completed: 0 hard failures, 0 C0-invalid.

**Analysis.** Exactly as declared:
- `v3a16_calibration/c2b_analyse.py`, output `c2b_results.json`;
- fit from switch 40, OLS with the A/B term;
- ρ_U from the pooled null residuals: 0.688 for `private_mb`, 0.577 for outside-GC;
- one-sided 95%, Holm.

| Run | Outcome | `private_mb` slope [L, U] | outside-GC slope [L, U] |
|---|---|---|---|
| null r1 | BOUNDED | +0.026 [+0.015, +0.038] | +0.019 [+0.009, +0.028] |
| null r2 | INCONCLUSIVE | +0.052 [+0.035, +0.068] | +0.041 [+0.027, +0.055] |
| null r3 | INCONCLUSIVE (run ρ̂ > ρ_U) | −0.001 [−0.021, +0.020] | −0.009 [−0.028, +0.009] |
| leak51 r1 | INCONCLUSIVE | +0.045 [+0.027, +0.064] | +0.038 [+0.024, +0.052] |
| leak51 r2 | INCONCLUSIVE | +0.041 [+0.016, +0.067] | +0.030 [+0.006, +0.054] |
| leak51 r3 | INCONCLUSIVE | +0.056 [+0.017, +0.095] | +0.047 [+0.027, +0.068] |

**Findings.**
1. **No false BOUNDED.** No leak run was BOUNDED; the smallest U was 0.052. The rule's errors went to INCONCLUSIVE,
   which is fail-closed.
2. **No detection at the limit.** 0 of 3 leak runs were GROWING. Control minus null recovered only +0.013 to +0.031
   of the 0.050 injected. Free heap headroom absorbs small leaks; this matches the C2 finding.
3. **Between-run variation dominates.**
   - The null slopes vary between runs with SD ≈ 0.026 (`private_mb`) and 0.025 (outside-GC), about 3–4× a single
     run's SE_AR.
   - A single run's interval is therefore too narrow, and the declared power is not achieved.
   - The rule's ρ̂ > ρ_U check fired in 3 of 6 runs. ρ_U from an 80% bound is too tight for the run-to-run variation
     in ρ.
4. **What it would take.** Using between-run SD, with replicate runs and a mean null drift of +0.026 / +0.017
   MiB/switch, BOUNDED at 80% power under the 0.05 limit needs:
   - about **12** replicate N100 runs at fixture scale for `private_mb`;
   - about **7** for outside-GC.
   - Corpus switches are far slower than fixture ones, and corpus between-run variation is unknown.

**Conclusion (calibration).**
- The replacement method is safe: it gave no false BOUNDED in any leak run.
- It is **not qualified** at the owner-fixed parameters with a single run. C3 r2 cannot be frozen as written.
- The way forward is an owner decision among options set out in the C3 review request. Nothing has been changed.
