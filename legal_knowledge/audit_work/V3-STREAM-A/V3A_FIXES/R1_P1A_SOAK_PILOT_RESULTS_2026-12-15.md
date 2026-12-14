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

## Descriptive reading (no verdict), as corrected after the Fable review (see the last section)

**All declared quantities.** Every quantity declared for this pilot is in `r1_p1a/run/p1a_analysis.json`. That
includes:
- the slopes fitted over all samples, and the residual SD;
- autocorrelation (ACF) of the residuals at lags 1–10, 15, 20, 25 and 30;
- batch means over 5, 10, 15 and 30 minutes;
- step counts;
- reader p50, p95 and p99;
- `gc_fragmented_mb`, `vm_private_commit_mb` and CPU.

The table above is a subset. **Its lag-1 ACF column comes from the residuals over all samples.** After warm-up,
lag-1 is higher for some metrics (native about 0.55; JIT about 0.93). Figures marked *(reviewer recomputation)* are
supplementary. They are not part of the declared analysis.

**1. Private bytes**
- The 326 MiB decommit is a **single step between sample 0 (120 s) and sample 1 (181 s)**. From sample 1 onward the
  range is 926–979 MiB.
- Slopes from 30 and 60 minutes are about 0.7–1.2 SE from zero.
- The negative batch-means slope in the table is an artefact of sample 0 falling in batch 0. Batch means from
  30 minutes give +0.38 (SE 1.79) *(reviewer recomputation)*.
- No trend is established. Three hours cannot exclude growth of a few MiB/h.

**2. Memory committed outside the GC (`vm_private_commit_outside_gc_mb`): an adverse signal, followed up in P1**
- The OLS slope from 30 minutes is +0.36 (unadjusted SE 0.09; about 0.15 with an AR(1) adjustment
  *(reviewer recomputation)*). The fit from 60 minutes is +0.15 (SE 0.13). The fit from 90 minutes is +0.00
  (SE 0.14) *(recomputed)*.
- The 30-minute batch-means slope, +0.30 (SE 0.12, df 4, t = 2.44), excludes zero **one-sided only**. The two-sided
  95% critical value at df 4 is 2.78.
- The batch means are 19.74, 20.23, 20.43, 20.78 and 20.57. That shape is consistent with a recovery that levels off
  as well as with a line.
- The series dips to about 12 minutes and recovers until about 2.5 hours.
- One sample spikes by 7.0 MiB, to 27.0 at 61.5 minutes. It is the first point of the from-60 fit and probably biases
  that slope down.
- The full range is 18.9–27.0 MiB.
- No per-day extrapolation is offered. The late-window slope is about zero, while the upper confidence limits reach
  about 14 MiB/day. Whether any rate is acceptable depends on the allowance the owner has not yet set.

**3. Native estimate: the same signal as item 2, read with it**
- From 30 minutes the OLS slope is +0.45 (SE 0.07), and batch means give +0.50 (SE 0.15) *(reviewer recomputation)*.
- After warm-up, lag-1 ACF is about 0.55.
- The table's batch-means slope (+0.12) is diluted by sample 0 (65.3).

**4. JIT-compiled methods: growth is bursty after warm-up; flattening is not established**
- About 7,600 methods are compiled in the first 15 minutes.
- After that, the increments per 30 samples are 127, 259, 504, 20, 268 and 32. Single steps reach +358 and +224.
- Any slowdown rests on one hourly comparison, and the last 20 samples add only 1 method.
- Per-request compilation is excluded: about 1,200 methods were compiled against about 900,000 requests.
- Assemblies (121) and modules (161) are constant at all 181 samples. That does **not** exclude episodic
  dynamic-method compilation, which adds neither, and it does not distinguish that from tiered re-JIT.
- `vm_private_exec_mb` stays at 0.01 throughout, so it does not capture the code heap. **P1 needs a real code-heap
  measure.**

**5. Handles and threads.** Threads fall from 25 to 19. Handles rise slightly by OLS from 30 minutes (+0.95/h), but
their batch-means slope is negative. No trend is established.

**6. Every memory figure is a floor.** Each sample follows two forced compacting GCs (declaration M4), so these
figures measure the floor, not peaks in normal use.

## Implications for P1 (the owner sets G and H)

**Required soak length (lower bounds only).** Here T is the soak duration after warm-up. These bounds use the
30-minute batch variance and need 1.645·SE(T) ≤ H, where SE(T)² = 12·s_b²·L/T³.

How to read them:
- 1.645 is a one-sided normal z, not a t value, so the bounds are optimistic at low df.
- The criterion is a precision target. It gives about 50% power when the true slope is zero; it is not a guarantee
  of detection.
- Structure longer than about 30 minutes is invisible in 3 h.
- For private bytes, s_b² includes sample 0. Without it, the bound for H = 1 is about 5.1 h rather than 5.9 h
  *(reviewer recomputation)*.

| Metric | H = 1 MiB/h | H = 2 MiB/h | H = 5 MiB/h |
|---|---|---|---|
| private_mb | ≥ 5.9 h | ≥ 3.7 h | ≥ 2.0 h |
| vm_private_commit_outside_gc_mb | ≥ 1.0 h | ≥ 0.6 h | ≥ 0.3 h |

**Other design points for P1:**
- Exclude at least the first 60 minutes as warm-up. The outside-GC and native series are still recovering, and JIT is still compiling.
- Report JIT method count, plus a real code-heap measure, until they plateau.
- Treat the outside-GC trend as the primary signal.
- Include an unforced arm, or sparse forced samples (M4).
- Use `-NoCounters`, or fix the counter-join cost, for runs longer than 3 h.
- Use more than one soak: with two soaks, df = 1.

**Not to be inferred from P1a:** that memory is stable or bounded in normal use, that the R1 profile is acceptable,
or anything about V3A-16.

## Independent review (Fable, 2026-12-15) and corrections

Verdict: ACCEPT WITH CORRECTIONS. There were no BLOCKING findings. The table and the validity figures reproduce from
the raw data. The descriptive reading above was rewritten. The original wording is in git at 55ed9455.

| Item | Severity | Correction |
|---|---|---|
| M1 private-bytes warm-up mis-described | MATERIAL | Corrected: a single-step decommit between samples 0 and 1; "30 min insufficient" withdrawn; the batch sign is an artefact |
| M2 outside-GC "both exclude zero" overclaimed; spike omitted; range misstated | MATERIAL | Corrected: one-sided only; AR SE, from-90 slope, spike, shape and range added; disposition kept as an adverse signal for P1 |
| M3 "well within a restart cadence" was a soft verdict; the per-day range was misleading | MATERIAL | Deleted |
| M4 native estimate underclaimed; ACF column unlabelled | MATERIAL | Corrected and labelled |
| M5 JIT "flattening" weakly supported; dynamic methods not excluded; no code-heap metric | MATERIAL | Corrected; P1 requirement added |
| M6 declared quantities missing from the record | MATERIAL | `p1a_analysis.json` cited as the complete declared output |
| Formula labelling; sample-0 effect on s_b² | MINOR | Labelled |
| Void verdict leakage | — | None found |
