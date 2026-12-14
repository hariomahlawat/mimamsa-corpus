# R1 Path B evidence P1: normal-use memory stability, single generation, corpus scale. DECLARED BEFORE EXECUTION, 2026-12-15

**Authority:**
- the owner's approval of Path B (`OWNER_DECISION_R1_PATH_B_2026-12-15.md`);
- the owner's growth-rate limit **L = 2 MiB/h** (`OWNER_DECISION_R1_P1_GROWTH_LIMIT_2026-12-15.md`);
- C3 r4.1 §4.2;
- the autonomous directive (Path B evidence after pre-registration plus Fable review).

**What P1 does and does not decide.** P1 is evidence toward Release 1 Path B. It is **not** acceptance: Codex accepts
the R1 candidate and its evidence. P1 changes no other criterion, and V3A-16 stays OPEN. Its design uses the
descriptive P1a pilot (`R1_P1A_SOAK_PILOT_RESULTS_2026-12-15.md`, corrected after review).

## Fixed now

**Code, site and serving:**
- Branch `claude/r1-restricted-profile`. The launcher refuses any HEAD whose `app/` tree differs from **22475218**
  (only docs commits follow it), and refuses a dirty worktree.
- Each soak uses a fresh copy of `<BUILD>\v3r2_succ_b7_site`.
- Generation A `R16-mkr1-devbase-f8a46dfa-20261205-ab2655a3` is served throughout; there is no switch.
- The web host's policy is explicitly set to RESTRICTED. It is a test host, not the production configuration:
  `DevelopmentTrust`, `Test:Enabled` and diagnostics are on, and BelowNormal priority is probably inherited.
- Load: 2 harness readers. The soak interval is 60 s.
- Each sample is taken after two forced compacting GCs, so it measures the floor (P1a M4). dotnet-counters stays on.

**Soaks:**
- **R = 4 soaks**, run one after another: one heavy workload at a time, nothing else heavy on the host.
- Each soak is 480 samples, about 8.1 h. Total about 33 h of host time.
- Each soak is launched only by `r1_p1/p1_launch.ps1 -Soak k` (hashed). It inherits every P1a launcher safeguard:
  - fail-closed soak mode, with the variable asserted and removed afterwards;
  - a first-sample kill check (`to = A`, `switch_ms = 0`, `releases_total = 0`), otherwise NOT_A_RUN;
  - `-GenA`/`-GenB` and `-Data` passed explicitly;
  - a process-scoped keep-awake;
  - host snapshots at start and end;
  - refusal of an existing root.

**Validity.** It is judged per soak from **run conditions only, never from memory values**. All of these must hold:
- every sample has `to = A`, `switch_ms = 0`, `releases_total = 0` and `slots_alive = 0`;
- at most 3 sample gaps longer than 120 s;
- at least 95% of the expected samples are present in the analysis window.

**Invalid soaks.** At most one invalid soak may be replaced. The replacement runs as soak 5 and is recorded. A second
invalid soak makes P1 **INCOMPLETE**, and it needs a new declaration. A refusal before sample 0 is not a soak. No
soak is resumed, and no valid soak is repeated.

## Decision rule (fixed in `r1_p1/p1_analyse.py`, hashed)

**Window.** From 60 minutes elapsed to the end. The first hour is warm-up (P1a: decommit, recovery and JIT).

**Per soak and metric.**
- 30-minute batch means, by time. A batch counts only if it lies wholly inside the window and has at least
  25 samples.
- The soak slope is the OLS fit of the batch means on batch mid-time, in MiB/h.
- Samples whose `c0_invalid` flag lists the metric are excluded.

**Pooled over the R = 4 valid soaks (the soak is the unit).**
- Mean slope b̄, between-soak SD s, SE = s/√4, df = 3.
- **U = b̄ + t.95,3 · SE**, with t.95,3 = 2.353.
- **Lo = b̄ − t.975,3 · SE**, with t.975,3 = 3.182. This is Bonferroni over the 2 metrics.

**Outcome per decision metric** (`private_mb`, `vm_private_commit_outside_gc_mb`):

| Outcome | Condition |
|---|---|
| **BOUNDED** | U < 2 MiB/h |
| **GROWING** | Lo > 2 MiB/h |
| **INCONCLUSIVE** | otherwise |

**P1 outcome:**

| P1 outcome | Condition |
|---|---|
| **BOUNDED** | both metrics are BOUNDED |
| **GROWING** | either metric is GROWING |
| **INCONCLUSIVE** | otherwise |
| **INCOMPLETE** | fewer than 4 valid soaks |

INCONCLUSIVE or GROWING is reported as such. There is no extension, re-run or threshold change without a new
declaration and the owner's decision.

**Descriptive only (not decisional).** These are reported with the same per-soak and pooled statistics:
- `native_estimate_mb` (P1a showed it carries the same signal as outside-GC);
- `gc_heap_size_mb`, `gc_committed_mb`, `working_set_mb`, `vm_private_commit_mb`, `gc_fragmented_mb`;
- `jit_methods`;
- for `handles` and `threads`, also a step check: the median of the last hour against the median of the first
  window hour.

## Expected sensitivity (from P1a; stated, not assumed)

**Within one soak.** P1a's 30-minute batch variance for `private_mb` (12.7 MiB², which includes sample 0) gives a
within-soak SE of about 0.47 MiB/h over a 7-hour window.

**Between soaks.** This variance is **unknown**; P1a was a single soak.

| Between-soak SD | U ≈ b̄ + | BOUNDED when the true slope is below about |
|---|---|---|
| 0.6 | 0.7 | 1.3 MiB/h |
| 1.0 | 1.2 | 0.8 MiB/h |

`vm_private_commit_outside_gc_mb` is far less noisy: within-soak SE about 0.05 MiB/h.

**Self-tests** (`p1_analyse.py` on P1a-derived synthetic series, four soaks, mechanics only):

| Synthetic case | Outcome |
|---|---|
| +4 MiB/h added | GROWING |
| 0 MiB/h added | BOUNDED |
| a switching run | invalid |

## Limits declared now

**Measurement:**
- It measures the forced-GC floor. There is no unforced arm; the harness cannot do one. Normal-use peaks are not
  measured.
- Reader load is narrow: fixed URLs, one query, one session.
- No real code-heap measure is available. `jit_methods` is the only proxy; this was a P1a review point and remains
  an open measurement gap.

**Design:**
- 8 hours per soak cannot see structure longer than a few hours.
- Uptime beyond 8 hours is extrapolated.
- df = 3.

**Host.** This is the development desktop, not OG-1.

## Review and records

Fable reviews this declaration before any soak starts. The review and its dispositions are appended here before
soak 1. Results go to a separate results record, with raw files (paths replaced by placeholders) and SHA256SUMS.

## Independent review

To be recorded before execution.
