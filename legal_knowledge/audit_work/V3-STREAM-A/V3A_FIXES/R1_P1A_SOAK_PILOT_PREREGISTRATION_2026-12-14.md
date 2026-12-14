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
- **Web host:** default **RESTRICTED** live-switch policy (soak mode sets it), production runtime configuration
  (JIT slab cache at its default, Workstation GC as configured by the product), `Mimamsa:Activation:Enabled=true`.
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

## Independent review

To be recorded before execution.
