# V3A-16 lifecycle metric calibration protocol (proposal for Fable and Codex review, 2026-12-14)

**Status.** A proposal only. It changes no acceptance threshold and no harness verdict input. It authorises no run.
The adverse GROWING result stays on record, V3A-16 stays OPEN and signing stays on HOLD. Every run below needs
separate authorisation under the existing resource and HOLD rules.

**Basis.**
- The V3A-16 diagnosis and adverse-run validation records, with the Fable corrections appended to both (`7d1529d2`).
- Harness diagnostic fields on `claude/v3-successor-lifecycle-diag`:

  | Field | Added in |
  |---|---|
  | `vm_private_commit_outside_gc_mb` | `e6b84347` |
  | `vm_gc_bookkeeping_commit_mb` | `3dd6e697` |
  | `private_mb_inprocess` | `3dd6e697` |
  | `private_mb_walk_before`, `private_mb_walk_after` | `e08361dd` |

## 1. Why the current rule cannot decide at 0.05 MiB/switch

The rule is an OLS slope over switches 5–20 (n = 16). The standard error is SE = residual SD / √Sxx, where
Sxx = n(n²−1)/12, which is 340 for n = 16.

The table assumes independent residuals; autocorrelation inflates SE. MDS is the minimum detectable slope, one-sided,
with α = 0.05 and power 0.8.

| Switches (N) | Residual SD (MiB) | SE (MiB/switch) | MDS | Upper 95% bound at zero trend |
|---|---|---|---|---|
| 20 | 0.4 | 0.022 | 0.057 | 0.038 |
| 20 | 1 | 0.054 | 0.143 | 0.096 |
| 20 | 5 | 0.271 | 0.713 | 0.478 |
| 20 | 25 | 1.356 | 3.56 | 2.39 |
| 40 | 1 | 0.016 | 0.041 | 0.027 |
| 40 | 5 | 0.080 | 0.204 | 0.136 |
| 60 | 2 | 0.017 | 0.042 | 0.028 |
| 60 | 5 | 0.041 | 0.104 | 0.069 |
| 100 | 5 | 0.018 | 0.046 | 0.031 |

The observed residual SD of `native_estimate_mb` is about 60 MiB (SE 3.27 at n = 16). Neither N20 run can therefore
resolve 0.05 on that metric. A metric with a residual SD of about 5 MiB could resolve 0.05 at about N = 100. One with
about 2 MiB could at about N = 60. One with 0.4 MiB could at N = 20.

## 2. Proposed calibration stages (each needs separate authorisation)

**C0 — Metric definition, fixed before any run.**
- The candidate metric is `vm_private_commit_outside_gc_mb`: MEM_PRIVATE commit outside the largest private allocation
  and outside the GC bookkeeping allocation adjacent to it.
- Per-sample validity assertions (a sample failing one is invalid, never dropped silently):
  - the base of the GC reservation is constant;
  - its span is at least 4× the second-largest private span;
  - the bookkeeping allocation is present.
- Reported separately and never subtracted by inference:
  - JitHost slab bytes;
  - the gap between `private_mb_walk_before`/`private_mb_walk_after` and the walk.

**C1 — Null calibration on synthetic data.** Synthetic or fixture data only; no corpus.
- 3 N20 runs with no change between generations, plus 1 N60 run.
- Arms: default runtime settings, and `DOTNET_JitHostMaxSlabCache=0`.
- Outputs:
  - the metric's residual SD;
  - its lag-1 autocorrelation;
  - the generation (A/B) effect;
  - the JIT compilation rate per switch;
  - the share of the 38–102 MiB private-bytes gap explained by timing, from the bracket fields.

**C2 — Positive control.** Same fixture.
- A test-only build injects a known native leak through `NativeMemory.Alloc`, retained per switch, at 0.05 and
  0.5 MiB/switch.
- Report the detection rate and the recovered slope ± SE for each arm.
- The leak code is test-only and absent from product builds.

**C3 — Rule pre-registration.** Written and signed off by Fable and Codex before any corpus run.
- Three outcomes:
  - BOUNDED: upper 95% bound below the limit;
  - GROWING: lower 95% bound above the limit;
  - INCONCLUSIVE: otherwise.
- N chosen from the C1 SD so that the MDS is at or below the limit.
- The model fits within a generation, or includes the A/B term.
- The warm-up exclusion is tied to the JIT rate falling below a stated level, not to a fixed switch count.
- A single pre-declared run. No re-running to obtain a pass.

**C4 — One corpus run under the pre-registered rule.**
- Dumps or a native allocation trace at 3 points.
- Its result is reported as is, including INCONCLUSIVE.

## 3. What would change the existing criterion

Nothing in this proposal changes the existing criterion. If Fable and Codex accept C3, the owner decides whether the
pre-registered rule replaces or supplements the current `native_estimate_mb` and `private_mb` point-slope limits.
Until then the current predicate and its GROWING result stand.

## 4. Open points

- The 38–102 MiB excess of `PrivateMemorySize64` over MEM_PRIVATE commit is unidentified.
  - Dumps at switches 5 and 20 hold about 26–27 MiB of writable MAPPED commit (pagefile-backed sections are
    candidates).
  - Page-table and other commit charges are also candidates.
  - Nothing is concluded until the C1 bracket fields are read.
- The JitHost slab-cache cap default is unread and must not be assumed.
