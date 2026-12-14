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


## Independent review by Fable (2026-12-14) and corrections

Fable (an independent reviewer, read-only) recomputed the key figures with its own code: numpy statistics, its own
minidump parser, and a raw memory scan that does not depend on the NT heap decoding. The original text above is kept
as written. **These corrections take precedence over it.** The producer re-checked the items marked "verified".

**Confirmed.**
- The OLS figures, slopes, standard errors and confidence intervals for both runs.
- The point-slope rule returning GROWING about 49% of the time at zero trend: 0.487 and 0.493 by permutation, 0.50 by
  AR(1) simulation. Autocorrelation cannot change this, because the limit is about 0.015 SE from zero.
- The dense-series slopes. Newey-West SEs of 0.62–1.10 MiB/switch show that the AR(1) SEs used here are conservative.
- The minidump parsing (MEMORY_INFO 48-byte entries contiguous over the address space; the Memory64 list ends at the
  file size).
- The GC regions reservation: 142/143 and 119/120 segments inside, the outlier being the NonGC heap.
- `native_estimate_mb` is not a native-allocation measure.
- GROWING versus BOUNDED is not a real difference between the runs.

**Corrections.**
1. **The `private_mb` rule is equally unreliable.**
   - With SE 6.5–8.3 MiB/switch, the same point-slope rule on `private_mb` fires about 49–50% of the time at zero
     trend. With two limited metrics the verdict is worse than a coin flip.
   - Diagnosis §5 item 2 ("keep `private_mb` unchanged") is therefore qualified. It stays a limited metric only because
     the producer does not change criteria, and finding A3 applies to it equally.
2. **The generation effect was omitted.**
   - Bounded run: `native_estimate_mb` is about 80 ± 24 MiB higher when switching to A than to B (t ≈ 3.3); the slope
     adjusted for this is −2.82 ± 2.58.
   - Adverse run: the effect is 17 ± 31; the adjusted slope is +1.88 ± 3.37.
   - Conclusions are unchanged. A future rule should fit within a generation or include the term.
3. **"About 200 MiB GC-owned" was a subtraction that hid a third component.**
   - The directly supported figures for GC-reservation commit that `TotalCommittedBytes` does not count are **124 MiB
     at switch 5 and 214 MiB at switch 20** (dump versus sample), or 144 and 228 MiB using same-sample readings.
   - Separately, `PrivateMemorySize64` exceeds the summed MEM_PRIVATE commit by **38–102 MiB in every sample of both
     runs**. That gap is systematic and **unidentified**; it is not "sampling skew" as A2 suggested.
4. **The constant 20 MiB allocation is GC bookkeeping, outside the regions reservation (verified by the producer).**
   - It begins exactly at the GC range's end (`0x2edf4280000`). Its 293 MiB span matches the mark-array, card and brick
     tables for a 31.5 GiB range.
   - **True non-GC private commit is therefore 24.0 → 35.7 MiB, not 44.7 → 56.0.** The +11.3 MiB change is unaffected.
   - Bookkeeping does not explain the 124–214 MiB uncounted commit inside the reservation. Its mechanism (decommit
     queue, or a stale last-GC snapshot) is **unestablished**.
   - The harness's outside-GC metric was corrected to exclude this allocation (`3dd6e697`, field
     `vm_gc_bookkeeping_commit_mb`).
5. **JIT slab chain structure: not reproduced exactly.**
   - Fable's raw scan finds 24 → 179 slabs (178 × 64 KiB plus 1 × 128 KiB; +9.75 MiB) in **two** chains (55 and 124),
     with heads referenced from adjacent `coreclr.dll` globals, consistent with JitHost's current and previous cached
     lists. Affinity is mixed within a chain, and all three affinity values are `clrthreads` ThreadOBJ addresses.
   - The producer's heap walk still finds 177 slabs in three chains (123, 39, 15). It misses the linking 128 KiB slab
     that Fable's raw scan finds.
   - **The JitHost identification stands on both analyses. The "three per-thread chains" description is withdrawn.**
6. **Native retention is not excluded.**
   - Excluding the slab cache leaves about 1.55 MiB over 15 switches, about 0.10 MiB/switch, which is twice the limit
     and unattributed (the large blocks containing corpus text).
   - The NT heap segments are at their high-water mark.
   - "Not shown" must be read as "not shown and not excluded".
7. **The bounded cache.** "Byte-capped by design, cap unread" stands. Fable's recollection of a 16 MiB default is
   unverified and not relied on. The two dumps show a transient state, not a trajectory.
8. **The timing skew is real and avoidable.**
   - `/api/diag/memory` already returns in-process private bytes in the same response as `TotalCommittedBytes`. The
     harness discarded them and read private bytes out of process afterwards.
   - The harness now records them (`private_mb_inprocess`, `3dd6e697`).
9. **The replacement metric probably cannot resolve 0.05 either.**
   - The slab cache alone can swing by about 0–11 MiB with sampling phase.
   - A residual SD of about 5 MiB gives a slope SE of about 0.27 at n = 16. An upper 95% bound below 0.05 needs a
     residual SD of about 0.4 MiB or less.

**Calibration required before any use of the metric or an uncertainty-aware rule.** Reviewer proposal, adopted here
as the producer's recommendation; nothing is applied.
- The corrected metric definition (bookkeeping excluded; base and span-margin asserted per sample).
- The JIT slab cache removed (`DOTNET_JitHostMaxSlabCache=0` in a calibration arm) or reported separately.
- A measured null: 3–5 no-change N20 runs, or one run of 60 or more switches, to obtain the metric's SD and generation
  effect.
- A positive control with injected native leaks of, for example, 0.05 and 0.5 MiB/switch, showing the detection rate.
- A warm-up rule tied to the JIT compilation rate.
- A pre-registered three-outcome rule (BOUNDED, GROWING, INCONCLUSIVE) with a stated minimum detectable slope. The limit
  is set at or above it, or the run is lengthened (Sxx grows as N³). No re-running to pass.

The GROWING result remains on record. V3A-16 stays OPEN, and signing stays on HOLD.
