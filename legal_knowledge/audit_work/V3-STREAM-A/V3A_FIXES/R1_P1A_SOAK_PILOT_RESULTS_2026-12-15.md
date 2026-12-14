# R1 Path B evidence P1a: single-generation soak pilot, corpus scale. RESULTS (descriptive; no verdict), 2026-12-15

**Declaration:** `R1_P1A_SOAK_PILOT_PREREGISTRATION_2026-12-14.md`, including the Fable amendments (9c529d0a) and
launch attempt 1 (refused before sample 0, so not a run; b38cc701).

**Inputs:**
- code 22475218, clean;
- site `<BUILD>\v3r2_succ_b7_site` (copied);
- generation A `R16-mkr1-devbase-f8a46dfa-20261205-ab2655a3` served throughout.

**Raw evidence:** `r1_p1a/run/` (samples jsonl/csv, the harness summary, the launch log and the analysis, with
SHA256SUMS). Paths are replaced by placeholders.

**Void fields (declaration B2).** The harness summary's verdict, per-switch slopes and limits, and the console
`V3R2_VERDICT` line are void. They are not quoted here, and must not be quoted anywhere else.

## Run validity

The run was **uninterrupted**:
- Started 2026-12-14 23:00:32; soak mode confirmed from the first samples at 23:03:52; the runner exited at
  2026-12-15 02:04:27.
- 181 samples over 3.03 h.
- Interval 60.4–61.2 s (median 60.5); no gap over 120 s.

**Conditions held at every sample:**
- `to = A`;
- `switch_ms = 0`;
- `releases_total = 0`;
- `slots_alive = 0`;
- 0 `c0_invalid` samples.

Result: `valid_soak: true`.

**Load and host:**
- **Readers:** 899,732 requests, all OK: 0 status 503, 0 other errors, 0 unknown generation headers.
- **Reader rate:** 4,613–5,528 per interval, so the load was stationary.
- **Reader latency:** p99 per sample has a median of 37.5 ms and a maximum of 870 ms.
- **Harness:** no hard failures, no abort.
- **Free RAM:** 4,835–5,515 MiB. No other heavy workload ran (top processes recorded at start and end).
- **Natural gen2 collections:** about 7.6 per interval, beyond the forced ones (approximate).

## Results (OLS on elapsed hours; SE unadjusted; batch means by time)

| Metric | Level start → end (min–max) | Slope/h from 30 min (SE) | from 60 min (SE) | 30-min batch-means slope (SE, df 4) | lag-1 ACF |
|---|---|---|---|---|---|
| private_mb | 1264.5 → 966.8 (926–1265) | +1.05 (1.45) | +2.42 (2.00) | −1.77 (1.71) | 0.00 |
| vm_private_commit_outside_gc_mb | 24.9 → 20.5 (18.9–27.0) | +0.36 (0.09) | +0.15 (0.13) | +0.30 (0.12) | 0.51 |
| native_estimate_mb | 65.3 → 39.6 (37.7–65.3) | +0.45 (0.07) | +0.35 (0.10) | +0.12 (0.24) | 0.15 |
| gc_committed_mb | 1199 → 927 | +0.60 (1.44) | +2.07 (1.99) | −1.88 (1.50) | −0.01 |
| gc_heap_size_mb | 528 → 521 | −0.06 (0.19) | −0.18 (0.28) | −0.06 (0.16) | 0.00 |
| working_set_mb | 1329 → 1035 | +2.37 (1.40) | +2.59 (1.82) | −1.26 (1.97) | 0.00 |
| handles | 494 → 485 | +0.95 (0.34) | +0.93 (0.48) | −0.36 (0.67) | 0.30 |
| threads | 25 → 19 | −0.07 (0.06) | +0.07 (0.08) | −0.35 (0.19) | 0.27 |
| jit_methods | 1514 → 8854 | +423 (12) | +352 (16) | +539 (74) | 0.09 |

## Descriptive reading (no verdict)

**1. Private bytes start high, then settle.**
- The process starts high and drops by about 300 MiB within the first 15 minutes. The largest single step is
  −326 MiB, in GC-committed memory. After that the level stays at about 930–970 MiB.
- Slopes after warm-up are within about 1–1.2 SE of zero and change sign between the OLS and batch-means fits.
- 3 h cannot exclude growth of a few MiB/h. A 30-minute warm-up is not sufficient to remove the early
  decommit; the 60-minute fit is the cleaner one.

**2. Memory committed outside the GC (`vm_private_commit_outside_gc_mb`) shows a small positive trend.**
- Measured: +0.15 to +0.36 MiB/h. The OLS fit from 30 min (SE 0.09) and the batch-means fit (SE 0.12, df 4) both
  exclude zero; the 60-minute fit does not.
- The series is autocorrelated (lag-1 0.51), so the unadjusted OLS SE overstates the precision.
- Its level fluctuates between 19 and 22 MiB, ending below its start.
- **This is recorded as an adverse signal to follow up in P1, not dismissed.** Extrapolated, it would be roughly
  4–9 MiB/day, well within a restart-based update cadence. That extrapolation is unverified beyond 3 h.

**3. Native estimate.** It shows a similar small positive OLS slope after warm-up (+0.35 to +0.45 MiB/h), but its
batch-means slope (+0.12, SE 0.24) is not distinguishable from zero.

**4. JIT-compiled methods keep growing, though they are flattening.**
- Most compilation is warm-up: 1,514 to 7,644 methods in the first 15 minutes.
- After that the count rises in occasional steps and flattens: 8,030 at 1 h, 8,554 at 2 h, 8,854 at 3 h.
- Assemblies (121) and modules (161) are constant, so this is not per-request code generation that loads new
  assemblies. The linear slopes in the table overstate a decelerating process.
- P1 should report JIT method count and code-heap size until they reach a plateau.

**5. Handles and threads.** Threads end lower than they start (25 → 19). Handles rise slightly after 30 minutes by
OLS (+0.95/h), but their batch-means slope is negative; no trend is established.

**6. Forced-GC floor.** All memory figures are measured after two forced compacting GCs (declaration M4). They
measure the floor, not normal-use peaks.

## Implications for P1 (the owner sets G and H)

**Required soak length (lower bounds only).** These use the 30-minute batch variance and need
1.645·SE(T) ≤ H. Structure longer than about 30 minutes is invisible in 3 h, so they are lower bounds.

| Metric | H = 1 MiB/h | H = 2 MiB/h | H = 5 MiB/h |
|---|---|---|---|
| private_mb | ≥ 5.9 h | ≥ 3.7 h | ≥ 2.0 h |
| vm_private_commit_outside_gc_mb | ≥ 1.0 h | ≥ 0.6 h | ≥ 0.3 h |

**Other design points for P1:**
- Exclude at least the first 60 minutes as warm-up.
- Report JIT method count and code-heap size until they plateau.
- Treat the outside-GC trend as the primary signal.
- Include an unforced arm, or sparse forced samples (M4).
- Use `-NoCounters`, or fix the counter-join cost, for runs longer than 3 h.
- Use more than one soak: with two soaks, df = 1.

**Not to be inferred from P1a:** that memory is stable or bounded in normal use, that the R1 profile is acceptable,
or anything about V3A-16.
