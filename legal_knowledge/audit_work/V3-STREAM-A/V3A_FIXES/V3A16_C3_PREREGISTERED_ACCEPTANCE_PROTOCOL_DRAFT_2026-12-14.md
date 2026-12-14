# V3A-16 C3: pre-registered lifecycle acceptance protocol (DRAFT for Fable and Codex review, 2026-12-14)

**Status.** A draft. It takes effect only after:
- focused independent review by Fable and by Codex;
- owner confirmation of the points marked **[OWNER]**.

Until then the existing predicate and the adverse GROWING result stand. Nothing here reclassifies that result.
Signing stays on HOLD. No product modification. No corpus rebuild: C4 uses an existing prepared `v3r2_*` corpus site.

**Basis.**
- Owner decision, 2026-12-14: replacement predicate intended; one-sided 95%, power ≥ 0.8, autocorrelation adjustment,
  limit 0.05 MiB/switch, `private_mb` retained; INCONCLUSIVE and INVALID fail-closed.
- C1/C2 results (`0191fec0`).
- The Fable reviews appended to the diagnosis, validation and calibration records.

## 1. Stages before the verdict run

**C3a — corpus null characterisation. [OWNER: needs authorisation; it is a corpus-scale run]**
- One N60 run on the existing prepared corpus site.
- Settings identical to C4 (section 2).
- Its purpose:
  - the corpus residual SD and ρ of both metrics, to size C4's N;
  - the corpus private-bytes gap with the walk-bracket fields, to characterise the 38–102 MiB gap the owner requires
    explained before the metric is relied on;
  - one default-runtime arm (N60) for the slab-cache bound (section 3).
- No verdict is drawn from C3a.

**C3b — sizing.** N_post = the post-plateau switch count, the smallest value with
2.49 × SE_AR(N_post) ≤ 0.05 (t.95 + t.80 ≈ 1.66 + 0.85), using the C3a residual SD and the upper 80% bound of its ρ.
- C4 N = C3a's JIT plateau + N_post, rounded up to a multiple of 10.
- If that N exceeds **200** (the harness maximum per run is 2,000), C4 does not run. The outcome is INCONCLUSIVE by
  design, reported to the owner. **[OWNER: maximum N]**

## 2. Verdict run C4: fixed settings

| Item | Value |
|---|---|
| Site | the existing prepared corpus site (no rebuild), its generation pair, development trust, disposable `v3r2_*` databases |
| Runtime | Release; Workstation GC; `DOTNET_JitHostMaxSlabCache=0` **[OWNER: verdict measured with the JIT slab cache disabled; section 3 bounds the cache separately]** |
| Load | 2 readers; dotnet-counters attached (as in C1/C2); **no dumps and no native allocation tracing in the verdict run** |
| N | from C3b, declared in writing before the run |
| Warm-up | the fit starts at the JIT plateau: the first switch from which 3 consecutive switches each add < 50 JIT-compiled methods. If there is no plateau by N/2: INVALID |
| Minimum post-plateau samples | max(N_post from C3b, 40) |

## 3. Metrics and the slab-cache bound

**Acceptance metrics (both must pass).**
- `private_mb`: process private bytes; retained by the owner.
- `vm_private_commit_outside_gc_mb`: MEM_PRIVATE commit outside the GC regions reservation and outside its size-identified
  bookkeeping allocation.

**Retained metrics.** `handles`, `threads` and `gc_heap_size_mb` keep their existing per-switch limits, and are moved to
the same method (plateau start, A/B term, AR(1)-adjusted one-sided 95% bounds) **[OWNER: confirm these three move to
the calibrated method too]**.

**JIT slab cache bound.** This is a separate check, not a slope.
- In C3a, the per-switch difference in `vm_private_commit_outside_gc_mb` between the default-runtime arm and the
  slab-off arm must stay under **16 MiB** at every post-plateau switch.
- The difference must have no AR-adjusted slope whose lower one-sided 95% bound exceeds 0.
- If either condition fails, the outcome is INCONCLUSIVE (fail-closed). **[OWNER: cap value; 16 MiB is unverified as
  the runtime default and is used only as a stated bound]**

## 4. Model and decision rule

**Model, per metric.** OLS y = a + b·switch + c·[generation = A] over the post-plateau samples.
- SE_AR = SE_OLS × √((1+ρ̂)/(1−ρ̂)), with ρ̂ the lag-1 autocorrelation of the residuals, floored at 0.
- If ρ̂ > 0.8: INVALID, because the AR(1) model would be untrustworthy.

**Bounds.** U = b + t.95,df × SE_AR and L = b − t.95,df × SE_AR, with df = n − 3.

**Outcome.**
- **INVALID**, the run's only outcome, if any of these holds:
  - any C0-invalid sample (walk incomplete; bookkeeping not uniquely identified; GC margin < 4×; base change);
  - any hard failure;
  - an abort;
  - no plateau;
  - ρ̂ > 0.8.
- **GROWING** if, for any metric, L > its limit, with Holm-adjusted α across the named metrics.
- **BOUNDED** if, for every metric, U < its limit.
- **INCONCLUSIVE** otherwise.

INVALID and INCONCLUSIVE are fail-closed.

**Single run.**
- C4 is declared once.
- An INVALID run is reported, not retried, unless the cause is a demonstrated defect in **test-only** tooling. In that
  case the defect, its fix and the replacement are recorded, as in C1/C2.
- A follow-up after INCONCLUSIVE needs a new pre-registration.

## 5. What the result means

- **BOUNDED** shows no native or private growth at or above 0.05 MiB/switch is detectable at the stated power, in the
  slab-off configuration, at corpus scale, plus a bounded JIT slab cache.
- It does **not** reclassify the earlier adverse GROWING result. That result stays on record as an outcome of the old,
  statistically unreliable predicate.
- Release consequences, including signing, remain the owner's decision.

## 6. Open points for reviewers

1. Is a verdict measured with the slab cache disabled, plus a separate cache bound, acceptable to Codex as the
   replacement?
2. The fixture null drift (+0.017 MiB/switch) is below the limit but real. Should C3a investigate it at corpus scale?
3. `private_mb` exceeded the injected rate in two of the 51 KiB runs. Is that a concern for the metric's validity?
4. Are 50 methods per switch and 3 consecutive switches the right plateau definition?
