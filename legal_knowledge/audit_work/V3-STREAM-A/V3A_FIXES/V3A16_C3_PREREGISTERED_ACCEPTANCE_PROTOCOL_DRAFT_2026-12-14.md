# V3A-16 C3: pre-registered lifecycle acceptance protocol (DRAFT revision 2, 2026-12-14)

**Revision history.**
- **r1** (`c6b7fb8c`) was reviewed by Fable. The review found three blocking and five material issues; they are
  recorded in the C1/C2 results record.
- **r2** (this text) addresses them. Each change cites its review item (F1–F9).
- r2 is still a draft. It needs:
  - a focused re-review by Fable;
  - review by Codex;
  - owner decisions on every **[OWNER]** item.

**Status.**
- Not in effect. The existing predicate and the adverse GROWING result stand, and nothing here reclassifies that
  result.
- Signing stays on HOLD.
- No product modification, and no corpus rebuild: C3a and C4 use an existing prepared `v3r2_*` corpus site.

**Basis.**
- Owner decision of 2026-12-14:
  - the replacement predicate is intended;
  - one-sided 95%, power ≥ 0.8, autocorrelation adjustment;
  - limit 0.05 MiB/switch; `private_mb` retained;
  - INCONCLUSIVE and INVALID are fail-closed;
  - single declared run.
- C1/C2 results (`0191fec0`, with the Fable corrections).

## 0. Freeze

This protocol, once its [OWNER] items are settled and both reviews are recorded, is committed and its sha256 recorded
**before C3a runs**.
- C3a is a preview of C4 on the same site and settings, so its slopes and bounds are reported in full and cannot be
  used to adjust the rule (F8).
- Any change after the freeze needs a new pre-registration and owner approval.

## 1. C3a: corpus characterisation. [OWNER: authorisation needed; it is corpus scale]

Two arms on the existing prepared corpus site. Both use Release, Workstation GC, 2 readers and dotnet-counters, and
both use N = **120**. **[OWNER: N]**

| Arm | Runtime | Dumps |
|---|---|---|
| C3a-S | `DOTNET_JitHostMaxSlabCache=0` | at switches 30, 75, 120 |
| C3a-D | default | none |

**Outputs (all reported; none is a verdict).**
1. **Start switch for C4.** From C3a-S's JIT series: the last switch with a ≥ 200-method burst, plus 10, rounded up to
   a multiple of 10. If there is a burst in the last quarter, the start is "none", and C4 does not run (F4).
   - The C4 start switch is a fixed number declared before C4, not data-dependent in C4.
   - **[OWNER: the 200-method and +10 constants]**
2. **Noise.** For both acceptance metrics from that start: the residual SD, ρ̂, and ρ_U, the upper one-sided 80% bound
   of ρ (by Fisher z). Also the null slope δ̂ and its upper bound δ_U.
3. **The private-bytes gap (F8).**
   - Walk-bracket fields for every sample.
   - At the three dump points: private bytes versus the dump's MEM_PRIVATE commit, writable IMAGE and MAPPED commit,
     and the remaining candidates.
   - **Pass criterion:** at least 80% of the mean gap is attributed to named, non-growing components, and the
     unattributed remainder has an AR-adjusted slope with U < 0.05.
   - If not met, the gap is "not characterised", and C4 does not run until the owner decides. That follows the owner's
     condition. **[OWNER: the 80% threshold]**
4. **GC margin validation (owner condition).**
   - At each dump, `eeheap` GC segments lie inside the identified reservation, and only the NonGC heap lies outside.
   - Bookkeeping is identified uniquely by size.
   - The second-largest private span is below 1/4 of the reservation.
   - Any failure means the metric is not validated, and C4 does not run.
5. **Slab-cache bound (F7).** See section 3.

## 2. C4 sizing (F2)

Each acceptance metric needs power at least 0.9, which gives joint power ≥ 0.8 (0.9² ≈ 0.81) **[OWNER: joint power
read this way]**. The required N_post is the smallest n with:

  (t.95,n−3 + t.90,n−3) × SE_AR(n) ≤ 0.05 − max(δ̂, 0)

where:
- SE_AR uses C3a-S's residual SD and ρ_U;
- δ̂ is C3a-S's null slope for that metric;
- the larger N_post of the two metrics is taken.

C4 N = start switch + N_post, rounded up to a multiple of 10.
- If δ_U ≥ 0.05, or N > **300**, C4 does not run and the outcome is INCONCLUSIVE by design.
- **[OWNER: maximum N; "power" is defined as the probability of BOUNDED at the C3a null slope]**

## 3. JIT slab cache: verdict scope and bound (F7)

The C4 verdict is measured with `DOTNET_JitHostMaxSlabCache=0`. **The result is stated as applying to that
configuration only.**

Excluding the cache is acceptable only if all three of these hold:
1. **The cap is verified.** The default `JitHostMaxSlabCache` value is read from the .NET runtime source matching the
   C4 runtime (10.0.16), and recorded with its source reference. If it cannot be verified, the bound fails.
2. **Level.** In C3a-D minus C3a-S, the per-switch difference of `vm_private_commit_outside_gc_mb` after the start
   switch is at most the verified cap plus 2 MiB at every sample.
3. **No trend, shown as equivalence.**
   - The difference series (paired by switch number across the two runs) has an AR-adjusted slope with **U < 0.05**.
   - If the default arm's SE makes that unattainable at N = 120, the bound is not shown, and the outcome is
     INCONCLUSIVE.

**[OWNER: accepting a verdict scoped to the slab-off configuration plus this bound as the replacement for measuring
the production configuration]**

## 4. C4 verdict run

**Settings.**
- C3a-S's settings, at the C3b N and start switch, declared in writing (with the commit id) before the run.
- **No dumps and no native allocation tracing.** They perturb the metric (Fable, earlier review item 12).
  **[OWNER: dumps dropped from C4]**

**Acceptance metrics.**
- `private_mb`;
- `vm_private_commit_outside_gc_mb`.

**Model, per acceptance metric.**
- OLS y = a + b·switch + c·[generation = A] over the switches from the start switch.
- SE_AR = SE_OLS × √((1+ρ_U)/(1−ρ_U)), with ρ_U **fixed from C3a** (F1, F6).
- If C4's own ρ̂ exceeds ρ_U, the outcome is INCONCLUSIVE: the noise model did not hold.
- Bounds: U = b + t.95,df·SE_AR and L = b − t.95,df·SE_AR, with df = n − 3.

**Retained metrics (F1).** `handles`, `threads` and `gc_heap_size_mb` are not fitted with the AR rule (ρ̂ 0.54–0.96 on
the fixture). A step test applies instead:
- the mean of the last quarter of the post-start samples, minus the mean of the first quarter, must be at most
  limit × (switches between the quarter midpoints);
- limits are 0.5, 0.05 and 0.02 per switch.
- **[OWNER: the step test replaces the point-slope rule for these three]**

**Outcome.**
- **INVALID**, the run's only outcome, if any of these holds:
  - any C0-invalid sample;
  - a hard failure;
  - an abort;
  - fewer post-start samples than N_post.
- **GROWING** if, for either acceptance metric, L > 0.05 with Holm-adjusted α across the two, or if any retained metric
  fails its step test.
- **BOUNDED** if, for both acceptance metrics, U < 0.05, and every retained metric passes.
- **INCONCLUSIVE** otherwise, including when ρ̂ > ρ_U.

**Single run (F3).**
- C4 is declared once. An INVALID result consumes the run, **whatever the cause**.
- Any further run, including after a tooling defect, needs owner authorisation and a new pre-registration.
- The two C1/C2 replacement runs were calibration and are recorded as a disclosed deviation. They set no precedent
  for C4.

## 5. Meaning of the result

- **BOUNDED** shows that no growth at or above 0.05 MiB/switch is detectable at the stated power:
  - at corpus scale;
  - in the slab-off configuration;
  - with the JIT slab cache shown bounded at its verified cap.
- It does **not** reclassify the earlier adverse GROWING result. That stays on record as an outcome of the old,
  statistically unreliable predicate.
- Release and signing consequences remain the owner's decision.

## 6. Known limits

- **Positive control at the limit (F6).** At the fixture, detection at 0.05 was weak: control minus null recovered
  +0.047, −0.002 and +0.070.
  - Free heap headroom absorbs small leaks without new commit. A real leak behaves the same way, so this limits
    detection rather than biasing it.
  - Between-run slope SD was 2–4× SE_AR. Power claims are therefore model-based.
  - C2b (section 7) measures detection at a longer N.
- **Wall-clock dependence (F4/F5).** Fixture JIT and slab behaviour followed a ~30 s period, so corpus behaviour must
  come from C3a, not the fixture.

## 7. Strengthened positive control C2b (fixture, within the C2 authorisation; declared before execution)

**Runs.** Slab cache off, N100:
- 3 null runs;
- 3 runs leaking 51 KiB/switch.

The harness is unchanged (`c9f163a9`).

**Analysis, fixed now.**
- Fit from switch **40**, past the fixture bursts at ~30–33.
- Model: OLS with the A/B term.
- SE inflation with ρ_U: the upper one-sided 80% Fisher-z bound of the pooled lag-1 ρ of the three null arms, per
  metric.
- One-sided 95% bounds.

**Reported.**
- Per run: the outcome under section 4's acceptance-metric rule.
- The detection rate (L > 0.05) for the leak arm.
- The BOUNDED rate for the null arm.
- Control minus null-mean slope.
