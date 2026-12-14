# R1 Path B evidence P1a: single-generation soak pilot at corpus scale. DECLARED BEFORE EXECUTION, 2026-12-14

**Authority.** Owner autonomous directive of 2026-12-14, Priority 2 (R1 stable single-generation operation) and the
general clause allowing proportionate corpus characterisation after pre-registration and Fable review. Path B is the
recommendation of C3 r4.1 (`V3A16_C3_R4_…`, dd2029d3) §6; P1a is listed there in §4.2.

**What P1a is.** A **pilot**: descriptive only, no verdict, no pass/fail. It exists to (1) prove the soak tooling end
to end at corpus scale on the restricted-profile build, and (2) measure the noise structure needed to write P1's
decision rule (which needs the owner's allowance G/H). P1a cannot be used as P1, cannot be re-run to obtain a
"better" result, and its numbers cannot change the 0.05 MiB/switch V3A-16 criterion or any existing result.

## Fixed now

- **Code:** branch `claude/r1-restricted-profile` at **22475218** (R1 enforcement + V3r2 harness with soak mode).
  Clean worktree `<SCRATCH>\r1-profile`; Release build by the runner.
- **Site:** a fresh copy (by the runner) of `<BUILD>\v3r2_succ_b7_site` (existing prepared site; read-only source).
  Generation A served throughout: `R16-mkr1-devbase-f8a46dfa-20261205-ab2655a3`. Generation B is staged but never
  activated (no switch in soak mode).
- **Web host:** live-switch policy **explicitly set to RESTRICTED** by the harness in soak mode (not echoed back by the
  web process). Runtime: JIT slab cache at its default and GC mode as configured by the product, BUT this is a test
  host, not the production configuration: `DevelopmentTrust`, `Test:Enabled` and diagnostics are on, and the runner's
  BelowNormal process priority is probably inherited by the web host (review M3).
- **Load:** 2 harness readers issuing requests continuously against generation A (harness default).
- **Sampling:** `MIMAMSA_V3R2_SOAK_INTERVAL_S=60`, 180 samples (`-Switches 180`) → ≈ 3 h. Each sample is taken after a
  full blocking compacting GC in the web process (harness behaviour, disclosed: this is a measurement intervention,
  not normal use). dotnet-counters on. **No dumps. No leak injector** (refused by the harness in soak mode).
- **Root:** `<SCRATCH>\v3r2_p1a_soak_22475218` (harness requires a `v3r2_*` root). Free-RAM guard 3 GiB (harness
  default); C: disk floor per the runner.
- **One heavy workload:** nothing else heavy runs on the host during P1a.
- **Invalid / aborted:** if the run aborts (guard, crash, hard failure) it is recorded as aborted with its partial
  samples; it is **not** resumed and presented as complete, and it is **not** re-run under this declaration. A re-run
  needs a new declaration stating why.

## Reported (all descriptive)

For `private_mb` and `vm_private_commit_outside_gc_mb`, and for handles, threads, gc_heap_size_mb:
1. OLS slope per hour over all samples and over samples after the first 30 min, with OLS SE (stated as unadjusted).
2. Residual SD and lag-1…5 autocorrelation of the residuals.
3. Batch means over 6 non-overlapping 30-min batches, and the batch-means slope and its SE.
4. Level at start, end, min and max; reader latency percentiles; reader status counts; hard checks of the harness.
5. The implication for P1 design: required soak length or number of soaks for a given allowance H MiB/h, stated
   for illustrative H values only (the owner sets H).

## Review and records

Fable reviews this declaration before execution; the review and its disposition are appended below before the run
starts. Results go to a separate results record with the raw samples/summary copied (placeholders for paths) and
SHA256SUMS.

## Independent review (Fable, 2026-12-14) and amendments, made before execution

Verdict: may run once B1 and B2 are fixed in the declaration; no code change needed (22475218 stays fixed).

**B1 (BLOCKING) soak mode fails open.** The runner neither sets nor clears `MIMAMSA_V3R2_SOAK_INTERVAL_S`; if unset,
the harness would run 180 real corpus switches under UNQUALIFIED_ENABLED. **Amended:** the run is launched ONLY by
`r1_p1a/p1a_launch.ps1` (hashed in `r1_p1a/SHA256SUMS`), which refuses a dirty or wrong head or an existing root, sets
and asserts the interval = 60 in its own process (inherited by the child), passes `-GenA`/`-GenB` explicitly, checks
the first two sample rows (`to = A`, `switch_ms = 0`, `releases_total = 0`) and otherwise kills the process tree it
started and records **NOT_A_RUN**, and removes the variable afterwards.

**B2 (BLOCKING) the harness still emits a per-switch verdict.** **Amended:** in P1a the harness summary fields
`verdict`, `verdict_reasons`, `slopes.*.slope_per_switch`, `limits_per_switch`, `within_limit`, `switches_completed`,
`record_kind`, the runner's console `V3R2_VERDICT`/"…/switch" lines and the test exit code are **void**: they compare
per-sample slopes with per-switch limits, and must never be quoted as P1, V3A-16 or any other evidence. The harness
mode string says "R1 evidence P1"; that is a labelling defect (this is P1a). The results record uses only the
external analysis `r1_p1a/p1a_analyse.py`, which regresses on `elapsed_s` and prints no verdict.

**M1 analysis not fixed.** Amended: `p1a_analyse.py` is committed and hashed before the run. A sample whose
`c0_invalid` lists a metric is excluded for that metric only, and the count is reported. It was self-tested on a
fixture switching run, which it correctly reported as `valid_soak: false`.

**M2 interval is not 60 s.** Amended: regress on elapsed time; report the interval distribution; define batches by
time; flag any gap over 120 s.

**M3 positive checks.** Amended: invalidity requires `to = A`, `switch_ms = 0`, `releases_total = 0` and
`slots_alive = 0` at **every** sample. Any failure makes the run INVALID, reported as such. Policy and runtime
wording corrected above.

**M4 representativeness.** Stated limits:
- **Forced GC.** Two blocking compacting GCs per sample measure the post-GC floor and suppress natural gen2
  cadence, fragmentation and LOH growth. This suits leak detection but is not normal use. P1 needs an unforced arm,
  or sparse forced samples, which the harness cannot do yet.
- **Reader load.** It is high-rate but narrow: fixed URLs, one query, one session.
- **Counters.** The 1 s EventPipe session is a constant non-product intervention.

**M5 duration.** Amended: P1a yields only a **lower bound** on P1's required duration. Structure longer than about
30 minutes is invisible in 3 h. The analysis reports:
- residual autocorrelation at lags 1–10, 15, 20, 25 and 30;
- batch-means variance and slope at 5, 10, 15 and 30 minutes;
- first-difference steps (|Δ| ≥ 1 MiB: count, direction, size).

**M6 missing quantities.** Amended: the analysis also reports `working_set_mb`, `gc_committed_mb`,
`gc_fragmented_mb`, `native_estimate_mb`, `vm_private_commit_mb`, `jit_methods`, natural gen2 count per interval
(gen2 delta minus 2 per diagnostic call, approximate), CPU, `reader_n` per interval (load stationarity), the
free-RAM series and the c0-invalid count. Fits are made from 0, 30 and 60 minutes (the warm-up is not assumed).

**Minor.**
- The launcher keeps the system awake for its own process only, not as a system setting.
- A refusal before the first sample is not a run.
- A reader transport error makes the harness report FAILED. That is recorded and does not void the samples.
- Top processes and free RAM are recorded at start and end.
- The runner console is silent in soak mode, so progress is read from the log.
- The counter-join cost and `-NoCounters` are noted for a longer P1.

Scheduling: P1a starts only when no other heavy workload is running.

**Launch attempt 1 (2026-12-14 22:59): REFUSED before sample 0, not a run.** The launcher omitted `-Data`; the runner
refused at its first guard (no root created, nothing built or started). The launcher now passes `-Data` explicitly (re-hashed);
no other change. Record: `r1_p1a/refused_1/launch.jsonl`.
