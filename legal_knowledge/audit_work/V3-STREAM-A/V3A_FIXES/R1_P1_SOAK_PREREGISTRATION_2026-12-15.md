# R1 Path B evidence P1: single-generation memory floor under sustained load, corpus scale. DECLARED BEFORE EXECUTION, r3 (2026-12-15)

**Authority:**
- the owner's approval of Path B;
- the owner's growth-rate limit **L = 2 MiB/h**;
- C3 r4.1 §4.2;
- the standing execution policy of 2026-12-15 (statistical design delegated, subject to Fable review).

**What P1 does and does not decide.** P1 is evidence toward Release 1 Path B. It is not acceptance, it changes no
other criterion, and V3A-16 stays OPEN. r1 of this declaration was never run; r2 corrects the Fable review below.

**The claim P1 can support (narrowed, review M1).** The post-forced-GC floor of the decision metrics does not grow
faster than its limit, on average over hours 1–8 of a soak. This holds:
- under a fixed load of four URLs, one query and one session;
- on a test-host configuration on the development desktop.

It does **not** establish, on its own:
- "normal-use memory stability" in general;
- per-query, per-document or per-session growth, which this load does not exercise;
- fragmentation or peak behaviour, which forced compaction hides.

`private_mb` includes the code heap, so code-heap growth is detected but not attributed.

## Deviations from the operational-relevance record §3 (disclosed, not hidden)

1. **Duration.** "2 × 24 h" is replaced by **4 × 8 h**. Fable's allocation analysis shows this is near-optimal for
   the same host time; it also gives df = 3 instead of df = 1.
2. **No G or maximum uptime.** The owner set the rate L directly, with no G or maximum uptime H. So the record's
   mitigation, "a rate limit tied to the declared maximum uptime", is **not met** by P1. It stays open until a release
   cadence or maximum uptime is stated.
3. **Handles and threads.** These are **decisional**, but they use a **pooled slope test**, not the step test the
   record names. §Decision rule gives their limits and rule.

## Fixed now

**Code:**
- Branch `claude/r1-restricted-profile`. The launcher refuses:
  - a wrong branch;
  - a dirty worktree;
  - any HEAD whose `app/` tree differs from **c6180f0c**. That is 22475218 plus the operator `accept-exclusion`
    command, which the web host does not use; the full suite is run on it before soak 1.
  - any mismatch between its own hash or the analyser's hash and `r1_p1/SHA256SUMS`.

**Site and serving:**
- Each attempt uses a fresh copy of `<BUILD>\v3r2_succ_b7_site`.
- Generation A is served throughout, with no switch.
- The policy is explicitly set to RESTRICTED. This is a test host, not the production configuration: development
  trust, test endpoints and diagnostics are on.
- Load: 2 readers. Interval: 60 s.
- Each sample is taken after two forced compacting GCs.
- **dotnet-counters stays on**, for the `jit_methods` proxy. At 8 h the join cost is acceptable, and a join failure
  does not invalidate a soak.

**Soaks:**
- **R = 4**, run one after another. Each is 480 samples (about 8.1 h), giving about 33 h in total.
- One heavy workload at a time; nothing else heavy runs on the host.
- Each attempt is launched only by `r1_p1/p1_launch.ps1 -Soak k -Attempt n`, with root
  `<SCRATCH>\v3r2_p1_soak<k>_a<n>`. The launcher logs every attempt and every refusal.

**Not a soak** (relaunch with the next attempt number):
- a refusal before sample 0, for example a pin check, LOW_RAM at start or a build failure;
- NOT_A_RUN, meaning the first two samples are not soak samples, or there are no samples within 45 minutes.

**Validity of a soak.** It is decided from run conditions only, never from memory values; the list is
**exhaustive**. All of these must hold:
- every sample has `to = A`, `switch_ms = 0`, `releases_total = 0` and `slots_alive = 0`;
- at most 3 sample gaps longer than 120 s;
- the soak spans **at least 8.0 h**, and **exactly 14** full 30-minute batches exist for every decision metric;
- at most 5% of window samples have a non-empty `c0_invalid`. Such samples are excluded from every walk-derived
  `vm_*` metric (review B1: `c0_invalid` holds reason codes, not metric names);
- **reader load:** `reader_n` is at least 2,300 in every interval after sample 0, and the summary shows 0 unexpected
  reader statuses and 0 unknown generation headers;
- a summary exists, and the harness did not abort.

**Replacement:**
- At most **one** invalid soak may be replaced, by the next soak index.
- An operator kill after sample 1 makes that soak invalid and uses up the replacement.
- **A soak ended by any harness abort is not replaceable**, whether the free-RAM floor, a web-process crash or any
  other non-null `abort_reason` (reviews B2 and N3: aborts may be outcome-dependent). P1 then becomes
  **INCOMPLETE**, and the truncated data are reported.
- A second invalid soak also makes P1 INCOMPLETE.

## Decision rule (fixed in `r1_p1/p1_analyse.py` r2, hashed)

**Inputs.** The analyser is given every attempt root, in launch order. It counts as a soak **only** an attempt whose
launch log records `SOAK_CONFIRMED` and no `NOT_A_RUN`; the other attempts are listed as `not_a_soak` (review N2). It
uses the first 4 valid soaks.

**Per soak and metric:**
- Window: from 60 minutes to the end.
- 14 full 30-minute batch means.
- The slope is the OLS fit of the batch means on batch mid-time, per hour.

**Pooled over the 4 valid soaks:**
- mean b̄, between-soak SD s, SE = s/2, df = 3;
- U = b̄ + 2.353·SE;
- Lo = b̄ − 4.177·SE, where 4.177 is t(.9875, 3): a one-sided Bonferroni over the 4 decision metrics, so the
  familywise false-GROWING rate is at most 5%.

**Decision metrics and limits:**

| Metric | Limit | Basis |
|---|---|---|
| `private_mb` | 2 MiB/h | owner limit |
| `vm_private_commit_outside_gc_mb` | 2 MiB/h | owner limit |
| `handles` | 5 /h | declared now: P1a post-60 SD about 3.2; 40 handles over 8 h is about 8% of the level; about 3,600 a month |
| `threads` | 0.5 /h | declared now: P1a post-60 SD about 0.5; 4 threads over 8 h; about 360 a month |

The handles and threads limits are routine statistical parameters set under the standing policy, before any P1 data
exist.

**Outcome per metric:**

| Outcome | Condition |
|---|---|
| BOUNDED | U < limit |
| GROWING | Lo > limit |
| INCONCLUSIVE | otherwise |

**P1 outcome:**

| P1 outcome | Condition |
|---|---|
| **BOUNDED** | every decision metric is BOUNDED (an intersection-union test, each at 5%) |
| **GROWING** | any metric is GROWING (Bonferroni) |
| **INCONCLUSIVE** | otherwise |
| **INCOMPLETE** | the replacement rule above applies; no per-metric outcome and no bound is then reported |

No extension, re-run or threshold change is made without a new declaration.

**Descriptive only:**
- `native_estimate_mb`, `gc_heap_size_mb`, `gc_committed_mb`, `working_set_mb`, `vm_private_commit_mb`,
  `gc_fragmented_mb`, `jit_methods`.
- The harness's own verdict and exit code are void, and no analysis runs between soaks.

## Expected sensitivity (from P1a; stated, not assumed)

**Within one soak.** The within-soak SE for `private_mb` over the 7 h window is about 0.38–0.47 MiB/h. The lower
figure uses the post-60-minute batch variance (about 8–10 MiB²); the upper figure includes sample 0.

**Between soaks.** This variance is unknown, so the total SD of the soak slopes is at least about 0.4.

**Simulated power for BOUNDED** on `private_mb` (Fable). "Total SD" is the SD of the soak slopes.

| Total SD | True slope 0 | True slope 1.0 MiB/h |
|---|---|---|
| 0.6 | 1.00 | 0.81 |
| 1.0 | 0.91 | 0.46 |
| 2.0 | 0.46 | 0.19 |

**Where the 50%-power point falls.** It is a true slope of about 2 − 2.353·SD/2. For example, about 1.3 MiB/h at an
SD of 0.6, and about 0.8 MiB/h at an SD of 1.0.

**Other metric.** `vm_private_commit_outside_gc_mb` is far less noisy: within-soak SE about 0.05 MiB/h.

**Analyser self-tests** (synthetic 8 h series built from P1a; mechanics only):

| Case | Outcome |
|---|---|
| 0 MiB/h added | BOUNDED |
| +4 MiB/h added | GROWING |
| a truncated soak replaced by a fifth soak | BOUNDED, with 1 invalid soak |
| a soak ended by the free-RAM floor | INCOMPLETE, not replaceable |
| three soaks only | INCOMPLETE |

## Limits declared now

**Measurement:**
- It measures the forced-GC floor. There is no unforced arm; the harness cannot do one. Normal-use peaks are not
  measured.
- Reader load is narrow: fixed URLs, one query, one session.
- No real code-heap measure is available. `private_mb` includes the code heap, so detection is covered;
  attribution is not.

**Design:**
- 8 hours per soak cannot see structure longer than a few hours.
- Uptime beyond 8 hours is extrapolated.
- df = 3.

**Host.** This is the development desktop, not OG-1.

## Review and records

Fable reviews this declaration before any soak starts. The review and its dispositions are appended here before
soak 1. Results go to a separate results record, with raw files (paths replaced by placeholders) and SHA256SUMS.

## Independent review (Fable, 2026-12-15) of r1, and dispositions in r2

The r1 verdict was "do not run as drafted". Fable confirmed as sound: the t values, the intersection-union test for
BOUNDED with a Bonferroni GROWING, the batching (exactly 14 batches), and the 4 × 8 h allocation as near-optimal.

| Item | Severity | Disposition (r2) |
|---|---|---|
| B1 `c0_invalid` exclusion was a no-op (reason codes, not metric names) | BLOCKING | Fixed: any flagged sample is excluded from `vm_*`; a 5% validity cap |
| B2 a truncated soak counted as valid; the free-RAM abort is outcome-dependent | BLOCKING | Fixed: at least 8.0 h and 14 batches required; a free-RAM abort means INCOMPLETE, not replaceable; the list is exhaustive; an operator kill uses up the replacement |
| B3 handles and threads made descriptive against the ops record; other deviations undisclosed | BLOCKING | Fixed: decisional limits of 5/h and 0.5/h; the deviations section discloses 4 × 8 h and the missing G and uptime |
| M1 claim too broad | MATERIAL | Narrowed (title and claim section) |
| M2 validity ignored reader load | MATERIAL | Fixed: `reader_n` floor of 2,300; zero unexpected statuses |
| M3 relaunch impossible; NOT_A_RUN undefined | MATERIAL | Fixed: `-Attempt` roots; NOT_A_RUN is not a soak; every attempt and refusal logged |
| M4 sensitivity incomplete | MATERIAL | Power table added; the 50%-power point labelled |
| M5 analyser accepted arbitrary files | MATERIAL | Fixed: all attempt roots; INCOMPLETE rules |
| Minor: unpinned descriptive call between soaks; shared record folder; pin refusals not logged; branch and hash checks; counters | MINOR | Removed or fixed (`<SCRATCH>\p1run`); counters retained, with the reason stated |

A differential re-review of r2 is recorded below before soak 1.

## Differential re-review of r2 (Fable, 2026-12-15) and r3

Verdict: soak 1 may start after N1 and N2 are fixed and re-hashed, and the full suite has finished. B1–B3 and M1–M5
are resolved in code as declared, and the handles and threads limits are judged defensible.

| Item | Severity | Disposition (r3) |
|---|---|---|
| N1 the Bonferroni constant was stale for 4 metrics | MATERIAL | Fixed: t(.9875, 3) = 4.177 (checked numerically) |
| N2 a NOT_A_RUN root would be counted as an invalid soak | MATERIAL | Fixed: only `SOAK_CONFIRMED` attempts are soaks; the analyser reads the launch logs |
| N3 other outcome-dependent aborts were replaceable | MINOR | Fixed: every harness abort is non-replaceable |
| N4 step-test wording; bounds written when INCOMPLETE; runner exit before samples; operator reading the log mid-soak | MINOR | Fixed: wording; bounds suppressed; NOT_A_RUN logged. **The operator does not consult the harness log or samples mid-soak.** |

Self-tests at r3 (synthetic):

| Case | Outcome |
|---|---|
| no growth | BOUNDED |
| +4 MiB/h | GROWING |
| a NOT_A_RUN attempt | skipped |
| a truncated soak | replaced |
| a crash abort | INCOMPLETE, with no outcomes or bounds |
