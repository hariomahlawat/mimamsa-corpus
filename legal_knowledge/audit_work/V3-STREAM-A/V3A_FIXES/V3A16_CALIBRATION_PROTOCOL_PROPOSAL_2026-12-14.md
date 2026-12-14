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

## Independent review by Fable (2026-12-14) and corrections

Fable reviewed this proposal read-only and recomputed the power table. The text above is kept as written. **These
corrections take precedence over it.**

**Confirmed.**
- All nine table rows.
- The residual SD of about 60 MiB (60.2 adverse, 62.3 bounded).
- `NativeMemory.Alloc` falls inside the candidate metric's scope.
- The replace-or-supplement choice is left to the owner.

**Corrections.** The producer verified items 2 and 4.
1. **SD 0.4 at N = 20 does not meet the limit** (MDS 0.057). The MDS criterion needs an SD of at most 0.35 at n = 16,
   1.22 at n = 36, 2.40 at n = 56 and 5.42 at n = 96.
2. **The warm-up is 20% of switches, not 4** (`LifecycleHarnessCore.cs:29`, `WarmupFraction` 0.2). Under it:
   - N = 60 gives n = 48 (MDS ≈ 0.053 at SD 2);
   - N = 100 gives n = 80 (MDS ≈ 0.061 at SD 5).
   - **Both §1 conclusions fail. N must be planned on the post-warm-up count.**
3. **Autocorrelation cannot be ignored.** With naive OLS intervals, the one-sided 5% false-GROWING rate rises to
   10–12% at ρ = 0.3, 15–18% at 0.5 and 23–25% at 0.7.
   - The table is a lower bound on SE.
   - C3 must pre-declare OLS with the A/B term plus AR(1) GLS, or an SE inflation of √((1+ρ)/(1−ρ)) using the upper
     confidence bound of ρ from C1, with ρ estimated after removing the A/B term.
   - Only the N60 arm can estimate ρ.
4. **The private-bytes gap hypotheses are revised.**
   - Shared-section commit is not charged to process PrivateUsage (reviewer, from memory), and the writable MAPPED
     commit is constant (26–27 MiB), so it cannot explain a 38–102 MiB swing. The hypothesis is withdrawn.
   - In the dumps the writable IMAGE commit (copy-on-write candidates) is only 1.9 MiB RW plus 1.7–1.8 MiB WRITECOPY.
     That too is far below the gap.
   - The remaining candidate is timing against GC commit swings. The bracket fields (`e08361dd`) test it.
   - The gap stays **unidentified**.
5. **Which predicate governs C4 must be decided before C3 (blocking for C3).** If the current point-slope limits still
   apply alongside the new rule, C4 returns GROWING at least about half the time at null. This is an owner decision.
6. **The interval level must be stated.** One-sided 95% is proposed (t.95, as used in the table).
7. **What MDS ≤ limit buys.** It gives 80% BOUNDED only at a true slope of 0. A true 0.025 is mostly INCONCLUSIVE, and
   GROWING needs about the limit plus the MDS.
8. **Multiplicity.** BOUNDED requires every named metric to pass, which needs no correction. GROWING on any one metric
   uses Holm. The metric set must be named in C3.
9. **Gaming holes closed.**
   - The model is fixed as OLS with the A/B term. The "within a generation" option is dropped.
   - The JIT-rate warm-up has a fixed counter and threshold, a minimum post-warm-up n and a maximum N.
   - Any invalid sample makes the run INVALID, and that **consumes** the single run.
   - INCONCLUSIVE is fail-closed. Any follow-up needs new pre-registration.
10. **Positive control.**
    - Use stated block sizes (for example 64 KiB) that are touched after allocation.
    - Report heap busy bytes.
    - Size the leak above the observed about 10 MiB of free heap-segment headroom, so that new commit is forced.
    - Report the recovered slope as control minus null, since the null may hold a real ~0.10 MiB/switch.
    - Pre-declare the number of replicates.
11. **Fixture-to-corpus transfer.** The C1 SD may understate the corpus SD. Fallback: if the C4 SE exceeds the C3
    assumption, the result is INCONCLUSIVE, not re-run.
12. **C4 instrumentation.** Native allocation tracing perturbs the metric. Keep traces out of the verdict run, and use
    only pre-declared dump points.
13. **The `DOTNET_JitHostMaxSlabCache=0` arm.** It isolates the slab cache only.
    - The value is parsed as hex.
    - Verify the setting took effect.
    - Never size a default-configuration C4 from it.
14. **C0 enforcement.**
    - The harness records the assertions but does not enforce them.
    - Assert the walk reached the top of user space.
    - Mark a missing adjacent bookkeeping allocation as an invalid sample, not 0.
15. **Parameters needing owner approval.** α and power, the interval level, the span margin, INCONCLUSIVE as a
    signing-gating verdict, and keeping the test-only leak build separate from any signing candidate. These are new
    acceptance parameters. **None is adopted here.**

**Status.** Proposal only. Points 5 and 15 are for the owner, and C3 cannot be finalised until they are decided.

## Owner decision (2026-12-14, pasted in chat)

**Replacement predicate.**
- The new calibrated rule is approved as the **intended replacement acceptance predicate**, subject to successful
  calibration and independent approval before the corpus run.
- Once the replacement is qualified, the old point-slope predicate is **not** kept as an additional veto.
- All old measurements and adverse results are kept for diagnostic and historical purposes.

**Parameters approved.**
- one-sided 95% confidence;
- minimum 80% power;
- autocorrelation adjustment;
- the 0.05 MiB/switch growth limit is retained;
- total process private memory is retained as an acceptance metric under the calibrated methodology.

**GC reservation margin.**
- Approved for calibration, subject to validation against independently attributed memory regions.
- The unexplained accounting gap must be characterised before the replacement metric is relied on.

**Outcomes and separation.**
- INCONCLUSIVE and INVALID are fail-closed.
- The injected-leak build is kept strictly separate from release candidates.

**Authorised now.**
- C0, C1 and C2, autonomously, under the existing resource safeguards.
- C3 is to be prepared after calibration, with focused independent review by Fable and Codex before C4.

**Unchanged.**
- The original adverse result is preserved and not reclassified.
- Signing stays on HOLD.
- No product modification and no unnecessary corpus rebuild.

## C1/C2 run plan, declared before execution (2026-12-14)

**Harness.** `681cb230` on `claude/v3-successor-lifecycle-diag`.

**C0 changes made before calibration.**
- JSONL now keeps every diagnostic field. Before this, only the fixed CSV columns were written, so the `vm_gc_*` fields
  would have been lost. No earlier run used them.
- Per-sample `c0_invalid`.
- GC bookkeeping is identified by **size**: the unique private allocation at 0.85–0.95% of the range span.
  - The adjacency rule failed at fixture scale, where the 292.98 MiB allocation preceded the range.
  - On both corpus dumps the size rule selects the same allocation the adjacency rule did.

**Test-only leak hook.**
- `app/b1/tests/V3r2LeakHook`: not in the solution and not referenced by any project.
- Loaded only into the web process, and only at fixture scale (the harness refuses it at corpus scale).

**Runs.** All fixture scale (SYN site), Release, Workstation GC, 2 readers, warm-up 20%. Every run is kept; none is
repeated or dropped.

| Arm | Runs | Purpose |
|---|---|---|
| C1-null, default runtime | 3 × N20, 3 × N60 | residual SD, lag-1 ρ after the A/B term, A/B effect, JIT rate, private-bytes gap |
| C1-slab0, `DOTNET_JitHostMaxSlabCache=0` | 2 × N60 | slab-cache share of the noise. That the setting took effect is not verifiable from outside the process and is reported as such |
| C2-leak, 51 KiB/switch (≈0.05 MiB) | 3 × N60 | detection at the limit |
| C2-leak, 512 KiB/switch (0.5 MiB) | 3 × N60 | detection at 10× the limit |

**Analysis, fixed in advance.**
- Metrics: OLS with the A/B term on `private_mb` and on `vm_private_commit_outside_gc_mb`, over the post-warm-up
  switches.
- AR(1)-adjusted SE, with ρ taken from the C1 N60 runs.
- C2 recovered slope reported as the control minus the mean null slope.

**Limitation.** Fixture SD is not corpus SD (Fable item 11). This calibration sizes the method; it does not size a
corpus N.

## Supplementary C1/C2 arms, declared before execution (2026-12-14, after the first 14 runs)

**Why.** The first runs showed two things:
- Under the default runtime, the JIT slab cache's fill-and-flush sawtooth biases the null slope negative and masks a
  0.05 leak.
- With `DOTNET_JitHostMaxSlabCache=0` the null is flat.

The decisive missing arm is therefore detection at the limit with the slab cache off.

**Harness.** `c9f163a9` (the test-only hook's control-file race fixed).

| Arm | Runs |
|---|---|
| C1-slab0 null | 1 more N60 (making 3), plus 1 × N100 (does any drift settle?) |
| C2-slab0, 51 KiB/switch | 3 × N60 |
| C2-slab0, 512 KiB/switch | 1 × N60 |

The analysis is as declared above. The fit additionally starts at the JIT plateau, defined as the first switch from
which three consecutive switches each add fewer than 50 JIT-compiled methods. This is reported next to the harness's
20% warm-up.
