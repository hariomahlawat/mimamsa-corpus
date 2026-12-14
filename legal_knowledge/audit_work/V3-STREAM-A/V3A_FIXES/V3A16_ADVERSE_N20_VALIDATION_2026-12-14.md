# V3A-16: validation against Codex's adverse Windows corpus N20 (2026-12-14)

**Status.** For Fable and Codex review. **V3A-16 stays OPEN.**

**Preserved, not changed:** the original acceptance result (Codex corpus N20: **GROWING**), the predicate, the limits
and every adverse record. Signing stays on HOLD.

**No heavy execution.** No N20, fixture run or corpus build was started for this analysis.

This record follows `V3A16_WINDOWS_LIFECYCLE_DIAGNOSIS_2026-12-14.md`, which was built from the earlier bounded
producer run. Following the owner's instruction, **that run is not assumed to explain the adverse run.** Each finding
below states which run it rests on.

## 1. Evidence received

Codex's handover is held privately at `<SCRATCH>/codex-n20-handover`:
- 26 files, all verified against its `SHA256SUMS` (CRLF-normalised; the file's own sha256 is `7103e339…`);
- `run/`: samples (21), summary, about 20,000 dotnet-counters rows at roughly 1 Hz, and the harness log;
- `context/`: execution ledger, launch scripts and controller logs.

**Its README states that the run captured 0 dumps and no ETW or UMDH allocation trace.** Allocation-level
decomposition of *the adverse run itself* is therefore impossible. Findings about it rest on its samples and counters.

**Recorded run facts.**

| Item | Value |
|---|---|
| Switches | 20/20 |
| Wall time | 772.3 s |
| Workstation GC | Yes (`gc_server` False throughout) |
| Hard failures | 0 |
| Minimum free RAM | 4,128 MiB |
| Readers | 39,391 OK, 174 `503 not-serving`, 0 other |
| Verdict | GROWING, on `native_estimate_mb` slope 2.083 ≥ 0.05 |
| `private_mb` slope | −0.119 MiB/switch |

The sample schema is identical to the bounded producer run.

## 2. The adverse run on its own evidence

Statistics are computed over the post-warm-up switches 5–20 (16 points, OLS, t(0.975, 14) = 2.145). The permutation
p-value is the share of 20,000 order shuffles with a slope at least as large as observed. Tools are in
`v3a16_adverse/`.

| Metric (adverse run) | Slope MiB/switch | SE | 95% CI | Permutation p | SD of level |
|---|---|---|---|---|---|
| `native_estimate_mb` | **+2.083** | 3.266 | **−4.92 to +9.09** | 0.27 | 57.2 |
| `private_mb` | −0.119 | 6.45 | −13.96 to +13.72 | 0.50 | 111.3 |
| `gc_committed_mb` | −2.202 | 6.81 | −16.81 to +12.40 | 0.62 | 117.9 |
| `vm_private_commit_mb` | +1.986 | 6.50 | −11.95 to +15.92 | 0.38 | 112.4 |

**Dense independent series.** From the run's own about-1 Hz counters I took working set minus GC committed: 476
points after switch 5. Its lag-1 autocorrelation is 0.54, giving an AR(1) effective sample size of 141.
- Slope **+1.10 MiB/switch**, 95% CI **−1.41 to +3.61**.
- The series includes image and mapped pages, so it is a cross-check, not a native measure.

**Other adverse-run observations.**
- Threads: 21–23.
- Handles: 497–498.
- JIT-mapped (W^X) code commit: 142.2 → 143.9 MiB.
- JIT compilation was still running and decaying: 946 methods in the first half of the post-warm-up period, 401 in
  the second.

**Finding A1 (supported by the adverse run itself).** The run's "native" trend is **not statistically distinguishable
from zero**, on either the sampled metric or the independent dense series. Its private commit has no upward trend.

The run equally **cannot exclude** a real drift of roughly 1–3 MiB/switch, and the JIT was still warming up. **Neither
a native leak nor its absence at the 0.05 MiB/switch scale can be established from this run.**

**Finding A2 (measurement structure, adverse run).** `native_estimate_mb = private_mb − gc_committed_mb` subtracts two
quantities that are:
- **read at different moments.** The GC figure comes from `/api/diag/memory?gc=1`, after two forced compacting
  collections. Private bytes are read afterwards, while two readers keep serving;
- **highly correlated** (r = 0.877);
- **individually noisy** (SDs of about 111–118 MiB).

The harness's two private-commit readings in the same sample also disagree:
`private_mb − vm_private_commit_mb` has mean 70.8 MiB and SD 32.7 MiB. That shows the scale of sampling skew between
near-simultaneous process readings.

## 3. Comparison with the bounded producer run (not assumed to be the same mechanism)

| Measure | Adverse (Codex) | Bounded (producer) |
|---|---|---|
| `native_estimate_mb` slope, 95% CI | +2.08, −4.92 to +9.09 | −1.88, −9.13 to +5.37 |
| Dense (WS − GC committed) slope, 95% CI | +1.10, −1.41 to +3.61 | +0.73, −2.14 to +3.60 |
| JIT methods, first versus second half after switch 5 | 946 versus 401 | 951 versus 422 |
| Gen-2 GCs after switch 5 | 112 | 117 |
| Verdict | GROWING | BOUNDED |

The difference in native slopes is 3.96 with a combined SE of about 4.7. The two runs are statistically
indistinguishable on every trend measured. Both identical intervals include zero, and both include drifts of a few
MiB/switch.

**Finding A3 (decision reliability).** The two runs give opposite verdicts on evidence that does not differ. The
predicate is a point-slope comparison: GROWING when the OLS slope is at least 0.05. The observed SE is 3.27–3.38
MiB/switch, so with a true slope of zero:

P(slope ≥ 0.05) = 1 − Φ(0.05 / 3.3) ≈ **0.49**

**Applied to `native_estimate_mb`, the rule is about a coin flip at zero true growth.** This is a property of the
measure and the predicate. It is not evidence for or against a leak. **The GROWING result stays recorded as it is.**

## 4. What the earlier dump analysis can and cannot add

The allocation-level findings come **from the bounded run only**:
- about 200 MiB of the "native" figure is GC-owned commit;
- non-GC commit is 44.7 → 56.0 MiB, mostly the JIT host slab cache.

The two runs share code, harness, corpus generations and a comparable host, and are statistically indistinguishable
(section 3). **That makes the bounded-run mechanism a reasonable hypothesis for the adverse run, not a demonstration.**
Without a dump, the adverse run's composition is unknown.

## 5. Independent validation of the GC-reservation identification

**Method.** The GC reservation is taken to be the largest private allocation by span (`AllocationBase` grouping of a
`VirtualQueryEx` walk). The check below is against SOS `eeheap`, which is independent of the heuristic, on the two
bounded-run dumps.

| Check | Switch 5 | Switch 20 |
|---|---|---|
| `eeheap` GC segments inside the identified allocation | 142 / 143 | 119 / 120 |
| The one outside | NonGC (frozen) heap, 0.5 MiB committed, constant | same |
| Identified allocation | base `0x2e611f20000`, 31.53 GiB | same base |
| Next-largest private reservation | 4.000 GiB, **0 MiB committed**, far above the GC range | same |
| Span margin | 8× | 8× |
| Outside-GC commit reproduced from the allocation-level analysis | 44.7 MiB | 56.0 MiB |

**Validated (within scope).** On this runtime (.NET 10.0.16, Workstation GC with regions), this host and these dumps,
the heuristic picks out exactly the GC regions reservation, with a large margin. Every GC segment except the small,
constant non-GC heap lies inside it.

**Limitations.**
1. **Scope of validation.** Two dumps of one run on one host: no adverse-run dump, and no Linux run. The heuristic
   depends on regions mode reserving one contiguous range. It would mis-identify under segments mode (for example
   `clrgc.dll`, or configurations that disable regions), or if a native component reserved a larger private range.
   **Mitigation, added in harness `a17e4d1c`:** each sample now records the reservation base (which must stay constant
   across a run) and the next-largest span (the margin). A run where either check fails must not use the metric.
2. **Attribution boundary.** The NonGC heap (0.5 MiB) counts as outside. Any GC bookkeeping committed outside the
   regions range would also count as native, which makes the metric conservative (it overstates native). The constant
   20 MiB private allocation (`0x2edf4280000`, 293 MiB span) is unidentified. It does not change between the dumps.
3. **Non-atomic sampling.** The walk runs while the process runs. Commit can change during the walk, and between the
   walk and the other readings. The size of this error on live runs is unmeasured.

## 6. Reliability and uncertainty of the proposed replacement metric (`vm_private_commit_outside_gc_mb`)

**What it measures.** All private commit outside the GC reservation: native heaps, thread stacks, JIT and loader heaps,
the JIT host slab cache, SQLite and other native caches, and the NonGC heap.
- **Better attributed** than `private − gc_committed`. It excludes GC-owned commit by address, not by subtracting a
  separately timed GC counter.
- **A single reading.** No cross-source subtraction, so finding A2's timing skew is removed at source.

**What is not yet known.**
- **Its live-run noise.** It exists in only two dump-derived points (44.7 and 56.0 MiB). Its SE over a 16-point window
  is unmeasured, so **there is no evidence yet that it can resolve 0.05 MiB/switch.**
- **Warm-up.** It includes legitimate, bounded caches that grow during warm-up, notably the JIT host slab cache while
  JIT compilation is still decaying (section 2). A positive slope over switches 5–20 can come from warm-up rather than
  retention. A short window cannot separate the two without an uncertainty-aware test and a warm-up criterion.

## 7. Proposed measurement correction (for Fable and Codex review; not applied)

No threshold, limit, predicate or verdict changes here.
1. **Keep the GROWING result on record.** Re-classify nothing retrospectively.
2. **Calibrate before use.** Characterise `vm_private_commit_outside_gc_mb` with the new fields on the next authorised
   corpus run(s): its per-switch noise, the base-stability and margin checks, and dumps at, for example, switches 5, 12
   and 20 to cross-check against `eeheap`.
3. **Make the decision rule uncertainty-aware** (for reviewers to choose). Candidates:
   - (a) BOUNDED requires the upper 95% bound of the slope to be under the limit, and GROWING requires the lower bound
     above it, with otherwise INCONCLUSIVE;
   - (b) a longer run, or a warm-up exclusion tied to JIT compilation rate, so the window measures steady state.
   With SEs near 3 MiB/switch, no 16-point window can confirm 0.05 MiB/switch under (a). The limit or the evidence
   design has to be reconsidered by reviewers, not by the producer.
4. **Remove the timing skew at source.** Read private bytes and GC committed in the same request inside the host
   process, or rely only on the attributed walk. This is a measurement change for review.
5. **Capture allocation-level evidence in any further adverse run** (dumps or a native allocation trace), so its
   composition is observed rather than inferred.

## 8. Limits of this record

- The adverse run has no dumps, so section 4 is a hypothesis for that run.
- The JIT host slab-cache cap is unknown, and no default is assumed.
- The dense series is not a native measure.
- All statistics use 16 points (or 476 autocorrelated points). Normal and t approximations are stated where used.
