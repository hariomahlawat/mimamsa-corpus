# V3A-16 C3 revision 3: replicate-run protocol and the two acceptance paths (DRAFT, 2026-12-14)

**Supersedes for planning:** C3 r2 (`V3A16_C3_PREREGISTERED_ACCEPTANCE_PROTOCOL_DRAFT_2026-12-14.md`), which stays on
record unchanged. r2's single-run AR(1) rule is replaced by the run-as-unit pooled rule the owner chose ("Replicate
runs") and that C2c qualified at fixture scale (`V3A16_C2C_RESULTS_2026-12-14.md`, f7f5ba64).

**Status.**
- Draft. It needs Fable's focused review (recorded in §9), then Codex's review, then owner decisions on every
  **[OWNER]** item. C4 additionally needs Codex's prior approval.
- Not in effect. The existing predicate and the adverse GROWING N20 result stand; nothing here reclassifies them.
  The 0.05 MiB/switch limit is unchanged. No acceptance criterion is changed by this document.
- Signing stays on HOLD. No product modification and no corpus rebuild: runs use an existing prepared `v3r2_*`
  corpus site (`v3r2_succ_b7_site`: A = MKR1 devbase, B = successor MKR2E).

## 1. What is being decided

Two ways to close the memory-stability question for the first Research Edition (R1):

- **Path A — qualify repeated live switching.** Show at corpus scale, with the pooled replicate rule, that committed
  memory grows by less than 0.05 MiB per generation switch. Closes V3A-16 as written.
- **Path B — restrict R1 so repeated live switching does not occur.** At most one in-process generation change per
  web-process lifetime, then a controlled restart; qualify single-generation stability over time instead. V3A-16 stays
  **open** against the separately named capability "repeated live switching without restart".

The two paths are not exclusive: B can ship R1 while A continues as the qualification of the separate capability.

## 2. Operational relevance (summary of 8fd3c573)

- Generation switches come only from offline release activation or rollback; Admin publication does not create one.
- At the limit, retained growth is 0.6 / 2.6 / 18 MiB per year at 12 / 52 / 365 switches per year, against a
  1.6–2.2 GiB web process and ~1 GiB per generation.
- The adverse N20 run's interval (−14.0 to +13.7 MiB/switch) already excludes whole-generation retention.
- So 0.05 MiB/switch is a sensitive regression guard, not an operational ceiling. It is kept unchanged; an operational
  alternative (an annual allowance G) is shown in 8fd3c573 for the owner and is **not** adopted here.

## 3. Path A protocol

### 3.1 Rule (as qualified in C2c, unchanged)

The run is the unit. For each acceptance metric (`private_mb`, `vm_private_commit_outside_gc_mb`), each run gives one
OLS slope b_i (with the A/B generation term) over the declared window. With R runs: b̄, s, SE = s/√R, df = R − 1;
U, L = b̄ ± t.95,df·SE.
- **GROWING:** Holm across the two metrics (largest z = (b̄ − 0.05)/SE tested against t.975,df, then t.95,df), or any
  retained metric (handles, threads, gc_heap) fails the C2c step test.
- **BOUNDED:** U < 0.05 for both acceptance metrics and every retained metric passes.
- **INCONCLUSIVE:** otherwise.
- **INVALID run:** exit ≠ 0, missing summary, fewer samples than declared, or C0-invalid sample. **Any INVALID run
  consumes the whole C4 set** (stricter than C2c's per-arm tolerance, because C4 is a verdict).

### 3.2 C3a: corpus characterisation (needs pre-registration of this section + Fable review; not a verdict)

| Run | Runtime | N | Dumps | Purpose |
| --- | --- | --- | --- | --- |
| C3a-S1, S2, S3 | slab cache off | 200 | none | between-run σ_b, null mean δ̂, start switch, ρ for information |
| C3a-D | default slab | 200 | none | slab-cache bound (r2 §3, paired with S1 by switch) |
| C3a-G | slab cache off | 120 | at 30, 75, 120 | private-bytes gap attribution and GC margin (r2 §1 items 3–4) |

Outputs (reported in full, none a verdict; they cannot be used to change the rule):
1. **Start switch W₀**: r2 §1 item 1 rule on S1–S3's JIT series (last ≥ 200-method burst + 10, rounded up to 10;
   a burst in the last quarter means no C4). The C4 window is W₀…N.
2. **σ_U** per metric: s of the three window slopes, inflated to its one-sided 80% upper bound,
   σ_U = s·√(2/χ²₀.₂₀,₂) ≈ 2.12·s. **[OWNER: 80% confidence for σ_U]**
3. **δ̂** = mean null slope of S1–S3 per metric.
4. **Gap attribution, GC margin and slab bound**: as r2 §1 items 3–4 and §3. Any failure: C4 does not run.

Estimated machine time: 4 × ~2.3 h + ~1.4 h ≈ **10.5 h**, one run at a time, unattended, on the OG-1 host.

### 3.3 C4 sizing and verdict (needs Codex's prior approval; not run under this directive)

R = smallest R ≥ 3 with (t.95,R−1 + t.80,R−1)·σ_U/√R ≤ 0.05 − max(δ̂, 0), for both metrics, with N = 200 and
window W₀…200. **R ≤ 8 [OWNER: cap]**. If no R ≤ 8 satisfies it, or δ̂ ≥ 0.05, C4 is not run and Path A is
INCONCLUSIVE by design. C4 is declared once (commit id, R, W₀) before its first run. All C4 runs are slab-off
(r2 §3) with no injected leak and no dumps; no run is replaced or repeated.

Estimated machine time: R × ~2.3 h, i.e. **7–18 h** for R = 3–8.

### 3.4 Path A cost, evidence and residual risks

- **Cost:** ~10.5 h (C3a) + 7–18 h (C4) ≈ **18–29 h** of exclusive host time over 2–3 days, plus Codex review of
  this protocol and prior approval of C4. Every INVALID run consumes the C4 set; a second attempt needs a new
  pre-registration and owner approval.
- **Evidence produced:** corpus-scale pooled slopes with between-run variance, gap attribution, GC margin
  validation, slab-cache bound, step tests for handles/threads/gc_heap.
- **Residual risks:**
  1. **Leak under-recovery.** C2c recovered 0.84 (private) and 0.80 (outside-GC) of a real at-limit leak. A true
     leak between 0.05 and ~0.06 MiB/switch can be called BOUNDED. Corpus recovery is not measured (that would need a
     corpus positive-control arm, roughly doubling C4). Correcting for it would change the criterion
     **[OWNER]**.
  2. **σ from three runs.** σ_U from df = 2 is wide; that is why the 2.12 inflation exists. If the corpus σ is large,
     R hits the cap and the outcome is INCONCLUSIVE by design — Path A can end with no answer after ~10 h.
  3. **Configuration scope.** The verdict is for the slab-off configuration plus the slab bound (r2 §3).
  4. **Switch count.** 200 switches correspond to 4–16 years of releases at 12–52/year; the extrapolation beyond
     that is model-based.

## 4. Path B profile (R1)

Detailed in 8fd3c573 and the R1 enforcement record (`R1_RESTRICTED_PROFILE_ENFORCEMENT_2026-12-14.md`).

### 4.1 Enforcement (built, not merged)

Branch `claude/r1-restricted-profile` (base candidate 1e6b88dd; head 8d22c218): the web participant allows one
in-process generation change per process lifetime by default (`Mimamsa:Activation:RepeatedLiveSwitching` absent or
`RESTRICTED`). The next activation or rollback is refused with `RESTART_REQUIRED` **before anything is journaled**;
a head moved by another writer is not loaded and is served as 503 `restart_required`; the opt-in
`UNQUALIFIED_ENABLED` is refused at start-up outside development trust. Full Release suite 964/964 at 8d22c218.

### 4.2 Evidence for Path B (each pre-registered before it runs)

| Item | What | Machine time |
| --- | --- | --- |
| P1a | single-generation soak pilot at corpus scale (harness soak mode, RESTRICTED policy) | ~3 h |
| P1 | 2 × 24 h soak; batch-means slope of private and outside-GC per hour; limit G/H MiB/h **[OWNER]** | 48 h |
| P2 | 10 activate → controlled restart cycles at corpus scale; head and serving verified after each | 1.5–2 h |
| P3 | retained memory recorded before every P2 restart (reported, so restart never hides retention) | in P2 |
| P4 | rollback journey: activate, refuse second change, restart, rollback, restart, verify | ~0.5 h |
| P5 | refusal of tampered, unsigned and wrong-base bundles (fixtures N23–N28) | < 0.5 h |
| P6 | two-generation peak memory on the OG-1 host during the one live switch | in P2 |

Total ≈ **2.5 days**, dominated by P1, which needs no switching and so is cheap in attention but long in time.

### 4.3 Residual risks (Path B)

1. V3A-16 remains open; R1 documentation must state that repeated live switching is unqualified and disabled.
2. Restart frequency is tied to release cadence; each activation costs a controlled restart (start-up ~minutes at
   corpus scale) — an availability cost the owner must accept **[OWNER]**.
3. Per-switch retention is still present in the single switch; P3 records it so it is visible, not hidden.
4. The soak measures normal use over 48 h; slower growth than G/H over months is not excluded.
5. Enforcement depends on the configuration key; the opt-in is blocked outside development trust, but a mis-set
   development-trust flag in production would re-enable it (start-up warning logged) **[CODEX: review]**.

## 5. Comparison

| | Path A | Path B |
| --- | --- | --- |
| Closes V3A-16 | yes, if BOUNDED | no (scoped out of R1) |
| Exclusive host time | 18–29 h, can end INCONCLUSIVE | ~2.5 days, mostly unattended soak |
| Codex involvement | protocol review + C4 prior approval | review of enforcement and P-protocols |
| Product change | none | small, enforced restriction (3 product files) |
| Main residual risk | leak recovery ~0.84; df = 2 σ | V3A-16 open; restart per activation |
| Can fail with no answer | yes (by design) | P1 can show growth → R1 blocked, which is the intended guard |

## 6. Recommendation

Ship R1 on **Path B**; continue Path A as the qualification of the separate capability, starting with C3a only after
this protocol is reviewed and pre-registered, and C4 only with Codex's prior approval. Path B does not waive
normal-use memory stability: P1 is a stricter, time-based test of exactly that.

## 7. [OWNER] decisions

1. Path B for R1, with activation-triggered controlled restart.
2. G (annual allowance) and the P1 hourly limit G/H.
3. σ_U confidence (80%), R cap (8), and whether to add a corpus positive-control arm to Path A.
4. Whether leak under-recovery is accepted as a residual risk or corrected for (a criterion change).

## 8. [CODEX] items

Review of this protocol and of the R1 enforcement; prior approval before any C4 run.

## 9. Independent review

To be recorded: Fable focused review, dispositions, and the differential re-review.
