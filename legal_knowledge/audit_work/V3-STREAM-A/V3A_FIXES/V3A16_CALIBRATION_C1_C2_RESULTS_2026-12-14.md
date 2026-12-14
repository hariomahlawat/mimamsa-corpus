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
