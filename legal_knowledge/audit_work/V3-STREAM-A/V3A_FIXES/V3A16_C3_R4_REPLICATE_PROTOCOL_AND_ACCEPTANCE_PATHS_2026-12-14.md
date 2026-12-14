# V3A-16 C3 revision 4: replicate-run protocol and the two acceptance paths (DRAFT, 2026-12-14)

**Revision history.**
- r2 (`V3A16_C3_PREREGISTERED_ACCEPTANCE_PROTOCOL_DRAFT_…`): single-run AR(1) rule. Kept on record.
- r3 (`V3A16_C3_R3_…`, e2b255c9): run-as-unit pooled rule from C2c; Paths A and B. Kept on record unchanged.
- **Fable focused review of r3** (recorded in §10): 3 BLOCKING, 8 MATERIAL, 2 MINOR. r3 over-transferred C2c
  (leak-detection claim, window length, r2's single-run gates) and understated power loss, feasibility and Path B cost.
- **r4.1** (this text, after Fable's differential re-review: no BLOCKING; N1–N8 corrected in place, see §10).
- **r4** corrected every item; each change cites its review item (R3-1 … R3-13). r4 still needs Fable's
  differential re-review, Codex's review and the owner's decisions on every **[OWNER]** item. C4 additionally needs
  Codex's prior approval.

**Status.** Draft, not in effect. The existing predicate and the adverse GROWING N20 result stand; nothing here
reclassifies them. The 0.05 MiB/switch limit is unchanged and no acceptance criterion is changed by this document.
Signing stays on HOLD. Path A needs no product change and no corpus rebuild (existing prepared site
`v3r2_succ_b7_site`). Path B **is** a product change (R3-11): see §4.

## 1. What is being decided

- **Path A — qualify repeated live switching** at corpus scale with the pooled replicate rule. Closes V3A-16 as
  written if BOUNDED.
- **Path B — restrict R1** to one in-process generation change per web-process lifetime, then a controlled restart,
  and qualify normal-use (no-switch) stability over time. V3A-16 stays **open** against the separately named
  capability "repeated live switching without restart".

The paths are not exclusive, but they **cannot share the host** (R3-11): run serially, B then A is ≈ 2.5 days plus
A's cost.

## 2. What a BOUNDED verdict would and would not mean (R3-1)

The rule measures **committed-memory growth per switch** (drift plus whatever part of any leak becomes new commit).
BOUNDED means *measured* growth of both acceptance metrics is below 0.05 MiB/switch with the stated confidence. It
does **not** mean "no leak at or above 0.05" or "no leak above 0.06":

- In C2c the leak arm was detected because the fixture's null drift (+0.0124 private) added to the recovered leak
  (0.0417 = 0.84 × 0.0498). With zero drift, the same at-limit leak would have measured ≈ 0.042 (private) and ≈ 0.040
  (outside-GC) and been called **BOUNDED**. The C2c results record's finding 2 ("the conjunction made the rule
  correct"; "effective threshold ≈ 0.06") is **withdrawn** by a correction appended to that record.
- At zero drift the true-leak threshold is (0.05 − δ)/r less the t·SE margin: ≈ 0.060–0.063 at the C2c recovery
  point estimates, ≈ 0.068–0.071 at their 90% lower bounds, higher if the corpus null slope is negative.
- Corpus recovery is **unmeasured** and may be much lower (51 KiB/switch against a process swinging 1.6–2.2 GiB).
- Per the C2c declaration's own consequence clause: **leak detection at 0.05 MiB/switch is not established at corpus
  scale** without a corpus positive-control arm. If V3A-16 is read as a bound on measured committed growth, nothing is
  relaxed; if it is read as leak detection, Path A cannot meet it without that arm. **[OWNER: which reading; whether to
  add a corpus positive-control arm]**

## 3. Path A protocol

### 3.1 Rule, and what changed from C2c (R3-4, R3-13)

Run as unit; per run and metric, one OLS slope b_i (with the A/B generation term) over the declared window; with R
runs b̄, s, SE = s/√R, df = R − 1; U = b̄ + t.95,df·SE. Acceptance metrics `private_mb` and
`vm_private_commit_outside_gc_mb`.
- **GROWING:** Holm across the two metrics on z = (b̄ − 0.05)/SE (largest against t.975,df, then t.95,df). L is
  reported but is not itself a verdict criterion.
- **BOUNDED:** U < 0.05 for both acceptance metrics, and every retained metric passes.
- **INCONCLUSIVE:** otherwise.

**Changes from C2c, stated as changes:**
1. *Retained metrics* (handles, threads, gc_heap) were reported only in C2c; here they gate the verdict. Rule, run as
   unit: per run, mean of the last quarter of the window minus mean of the first quarter; pooled over runs, the
   one-sided 95% upper bound (t.95,df) must be ≤ limit × switches between quarter midpoints, limits 0.5, 0.05, 0.02
   per switch. **[OWNER: retained-metric gate]**
2. *INVALID:* any INVALID C4 run (exit ≠ 0, missing summary, fewer samples than declared, C0-invalid sample)
   consumes the whole C4 set (C2c tolerated ≤ 2 per arm).
3. *Window:* fixed length (§3.3), not C2c's switch numbers.
4. *R:* C2c's bootstrap covered R ∈ {4, 6, 8, 10, 12}; **R ≥ 4**, and R = 5, 7 are disclosed as interpolated, not
   directly qualified.

### 3.2 Feasibility, before any corpus run (R3-6)

Sizing (§3.4) implies ceilings on the between-run SD s. Because δ_U = δ̂ + t.90,2·s/√3 = δ̂ + 1.09·s, the
"δ_U = 0" row is the **best case** (δ̂ ≤ −1.09·s); at δ̂ = 0 the ceiling is s ≤ 0.05/(k_R + 1.09), with
k_R = t.95,R−1 + t.90,R−1 (N1):

| R | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- |
| s ≤, best case δ_U = 0 | 0.0118 | 0.0144 | 0.0166 | 0.0185 | 0.0202 |
| s ≤, at δ̂ = 0 | 0.0094 | 0.0108 | 0.0120 | 0.0131 | 0.0140 |

Over a 160-switch window, s = 0.02 is ≈ 3 MiB of run-to-run drift on a ~2 GiB process.

**Projection from existing evidence** (no new run): the producer's corpus N20 run on this site
(`v3r2_succ_b7_life`, switches 5–20, OLS with the A/B term) has residual SD 134.7 MiB for `private_mb`, lag-1 ≈ 0.25. (The 142.4 MiB figure in r4 was `vm_private_commit_mb`,
which includes the GC heap; the N20 samples have no `vm_private_commit_outside_gc_mb`, so outside-GC noise at corpus
scale is **unknown** and may be much smaller — N3.) Under white noise a single run's unadjusted OLS slope SE over a
161-sample window would be ≈ **0.23** MiB/switch for `private_mb`; lag-1 +0.25 makes the true SE ≈ 1.3× larger
(≈ 0.29). Between-run s is at least the within-run SE, so s would be ≈ 11× the most lenient ceiling and R ≈ 800 runs
would be needed. **Caveats:** the N20 run used a different configuration (default slab cache), took dumps at
switches 5 and 20, and covers switches 5–20, inside the start-up JIT transient. The projection is pessimistic if the N20 residuals are dominated by early transients
that steady state does not have, which is the one thing C3a can show cheaply.

Hence a **pre-registered futility stop**: C3a runs S1 first. If S1's **unadjusted OLS** slope SE (A/B term) over S1's
own window W₀(S1) … W₀(S1) + 160, for **either** acceptance metric, exceeds **0.0202** (the most lenient ceiling over
all R ≤ 8 and δ̂, so a necessary condition), C3a stops after S1 (unadjusted SE is conservative for stopping: positive
autocorrelation only raises the true SE). If S1's W₀ > 80, C3a also stops (no C4 window); both are reported as Path A
infeasible and Path A is recorded as **infeasible at R ≤ 8** (not
INCONCLUSIVE about the product). Cost of finding that out: one run, ≈ 2.7 h.

### 3.3 C3a: corpus characterisation (needs pre-registration of this section, Fable re-review; not a verdict)

| Run | Runtime | N | Dumps | Purpose |
| --- | --- | --- | --- | --- |
| C3a-S1 → futility check → S2, S3 | slab cache off | 240 | none | W₀, between-run s, δ̂, δ_U |
| C3a-D1, D2 | default slab | 240 | none | slab-cache bound, run as unit (R3-2) |
| C3a-G | slab cache off | 120 | at 30, 75, 120 | gap attribution and GC margin, **descriptive** (R3-2) |

**Run independence (R3-7).** Every run is a fresh web process on a fresh copy of the site's disposable databases;
before each run the host must be quiescent (no other heavy workload, free RAM ≥ the established floor, recorded); runs
are spread over at least two sessions (calendar days), or the verdict is scoped "within-session".

**INVALID in C3a (R3-7, N5).** An INVALID S or D run is replaced once (recorded); a second INVALID run of the same
kind ends C3a with Path A not characterised. σ_U = s·√(df/χ²₀.₂₀,df) with df = n − 1 over the n valid S runs (n = 3).

**Outputs (reported in full; they cannot change the rule).**
1. **Window (R3-3).** W₀ per S run by r2 §1 item 1 (last ≥ 200-method JIT burst + 10, rounded up to 10); the C4 W₀ is
   the **maximum** over S1–S3. **W₀ ≤ 80**, else no C4. The window is **W₀ … W₀ + 160** (the length C2c qualified;
   the qualification transfers by length only, because fixture switches take ~1 s and corpus switches ~39 s and r2 §6
   records wall-clock-periodic JIT/slab behaviour). C4 N = W₀ + 160.
2. **σ_U** per metric = s·√(df/χ²₀.₂₀,df) (2.117 at df = 2).
3. **δ̂ and δ_U** per metric: mean null slope of the n valid S runs and its one-sided 90% upper bound
   δ̂ + t.90,n−1·s/√n.
   **If δ̂ ≥ 0.05 this is adverse evidence about the product** (the null runs *are* the product) and is reported as
   such, not as "INCONCLUSIVE by design" (R3-7).
4. **Slab-cache bound (R3-2, N2).** Metric: `vm_private_commit_outside_gc_mb` (as r2). Run as unit, equal variance
   assumed, pooled SD with df = 3 (2 D + 3 S − 2):
   - **Level (carries the argument):** the one-sided 95% upper bound of (mean level of D over the window − mean level
     of S over the window) must be ≤ the verified cap + 2 MiB (cap verified as r2 §3 item 1). Not per sample: two
     independent runs differ per sample by ~±190 MiB of noise.
   - **Slope:** the one-sided 95% upper bound of (b̄_D − b̄_S) must be < 0.05. This bounds the *difference*, not the
     default-configuration slope.
   Failure of either: the verdict cannot be scoped to slab-off, and Path A stops. **[OWNER: verdict scoped to
   slab-off + bound]**
5. **Gap attribution and GC margin (R3-2).** As r2 §1 items 3–4, but **descriptive**: one dump run cannot support a
   go/no-go on a slope. The owner decides on the attribution before C4 **[OWNER]**.

**Cost (R3-12).** 240 switches × 38.6 s ≈ 2.6 h per run plus start-up/settling ≈ 2.7 h:
S1 2.7 h (then possible futility stop) + S2, S3, D1, D2 10.8 h + G 1.4 h ≈ **15 h**, plus dump analysis
(~6 GiB of dumps on C:, deleted only after the owner accepts the record) and the C3a → C4 gate evaluation (~2 h of
analysis).

### 3.4 C4 sizing and verdict (Codex prior approval required; not run under this directive) (R3-5)

Per-metric power is set to **0.90** so that joint power is ≥ 0.8 for any correlation between the two metrics
(0.9² ≈ 0.81 at independence, higher with positive correlation), matching r2's owner condition:

  R = smallest R ≥ 4 with (t.95,R−1 + t.90,R−1)·σ_U/√R ≤ 0.05 − max(δ_U, 0), for both metrics.

**R ≤ 8 [OWNER: cap].** If none, or δ_U ≥ 0.05, C4 does not run (Path A infeasible / adverse, as §3.3). The power
statement is **conditional** on δ = δ_U and σ ≤ σ_U, and covers the two acceptance metrics only: the retained-metric
gates are not in it, so the joint probability of BOUNDED may be below 0.8 (N8). A failed retained gate gives
**INCONCLUSIVE** (r4 changed r3's GROWING deliberately: the retained gate is an upper bound on a step, which shows
"not bounded", not "growing"); a GROWING verdict still comes only from the acceptance-metric Holm test. C4 is declared once (commit id, R, W₀, N) before its first run;
all runs slab-off, no injected leak, no dumps; none replaced or repeated.

Cost: R × 2.7 h = **11–22 h** for R = 4–8.

### 3.5 Path A cost, evidence and residual risks

- **Cost:** ≈ 2.7 h to the futility decision; if it passes, ≈ 15 h C3a + 11–22 h C4 ≈ **26–37 h** of exclusive host
  time over ≥ 2 days, plus Codex review and prior approval of C4. On present evidence (§3.2) the most likely outcome
  is the futility stop after S1.
- **Evidence:** corpus pooled slopes with between-run variance, slab bound run as unit, gap and GC-margin record,
  retained-metric gates.
- **Residual risks:** (1) leak detection at 0.05 not established at corpus scale (§2); (2) σ from df = 2;
  (3) configuration scope slab-off + bound; (4) host scope (R3-8): runs are on the **development desktop**
  (Windows 11, .NET runtime 10.0.16); OG-1 is unmeasured, so the verdict is scoped to that host, OS and runtime;
  (5) 161-switch-window extrapolation to many years of releases is model-based.

## 4. Path B profile (R1)

### 4.1 Enforcement (built on a development branch, not merged)

Branch `claude/r1-restricted-profile` (base candidate 1e6b88dd). After the Fable review of the enforcement
(`R1_RESTRICTED_PROFILE_ENFORCEMENT_2026-12-14.md` §5) the budget bounds generation **loads**, not only swaps: every
attempt to make another generation resident (successful, failed or abandoned PREPARE; roll-forward OPEN; reconnect)
consumes the one change; the start-up generation is the baseline; `GenerationHost` has an independent cap on load
attempts; the refusal is `RESTART_REQUIRED` before anything is journaled. This is a **product change** (R3-11): it
needs a new candidate, the candidate gates re-run, and Codex review before it can be released.

**Correction (R3-10).** `MaxLiveSwitches = 1` allows one change in total. The operational-relevance record's "one
activation, or one activation plus one rollback, per process lifetime" is wrong for the built profile: an emergency
rollback after an activation is **restart → rollback → restart**, and the bad head is served between the restarts.
Whether an offline journal rollback with the web service stopped (one restart, no bad-head window) is supported by the
production tool is **not yet verified** and is listed as a Path B residual risk until P4 shows it (N7). A correction
is appended to the operational-relevance record.

### 4.2 Evidence for Path B (each item pre-registered before it runs)

| Item | What | Machine time |
| --- | --- | --- |
| P1a | single-generation soak pilot at corpus scale (harness soak mode, RESTRICTED policy) | ~3 h |
| P1 | 2 × 24 h soak, **decision rule to be pre-registered** (G/H MiB/h [OWNER]); df = 1 between soaks is weak, so P1's rule must be stated with that limitation or use more, shorter soaks | 48 h |
| P1s | **post-switch soak (R3-10, N6):** one activation, then ≥ 12 h serving without restart. One run: **within-run and descriptive** (df = 0 as a unit), reported against P1, unless replicated | 12 h |
| P2 | 10 activate → controlled restart cycles; head and serving verified after each | ~2 h |
| P3 | before every P2 restart, after a declared settle (full blocking GC + 60 s): released slots = 0, and level within a **per-generation fresh-start band** (that generation's level after a fresh start, plus a tolerance declared in P3's pre-registration) | in P2 |
| P4 | rollback journey: activate, refused second change, restart, rollback, restart, verify | ~0.5 h |
| P5 | refusal of tampered, unsigned, wrong-base bundles (fixtures N23–N28) | < 0.5 h |
| P6 | two-generation peak memory on the development desktop during the one live switch (OG-1 unmeasured) | in P2 |

Total ≈ **3 days** of host time, mostly unattended; plus the new-candidate gates and Codex review (R3-11).

### 4.3 Residual risks (Path B)

1. V3A-16 remains open; R1 documentation states that repeated live switching is unqualified and disabled.
2. Each activation (and each emergency rollback) costs a controlled restart — an availability cost **[OWNER]**.
3. The one live switch's retention is present; P3 records and gates it, so a restart never hides it.
4. Enforcement refuses a second change but does not force the restart after the first; P1s qualifies that state.
5. P1 tests no-switch stability over 48 h with a weak df; slower growth over months is not excluded (R3-9: P1 is
   **not** "stricter" than Path A; it tests a different property).
6. Host scope: P6 and all soaks run on the development desktop; OG-1 is unmeasured (N7).
7. Emergency rollback serves the bad head between two restarts unless an offline rollback is shown (§4.1).
8. The unqualified opt-in is blocked outside development trust, but development trust is a configuration boolean;
   an installer/release-profile check rejecting `DevelopmentTrust=true` is proposed **[CODEX]**.

## 5. Comparison

| | Path A | Path B |
| --- | --- | --- |
| Closes V3A-16 | yes, if BOUNDED (measured growth reading, §2) | no (scoped out of R1) |
| Host time | 2.7 h to futility decision; 26–37 h if feasible | ≈ 3 days, mostly unattended |
| Likely outcome on present evidence | futility stop (§3.2) | open: depends on P1/P1s |
| Product change | none | yes: new candidate, gates, Codex review |
| Codex involvement | protocol review + C4 prior approval | enforcement review, P-protocols, new candidate |
| Main residual risks | leak detection unestablished; df = 2 σ; host scope | V3A-16 open; restart per change; weak P1 df |

## 6. Recommendation

Ship R1 on **Path B**. For Path A, authorise only **C3a-S1 with the futility stop** (≈ 2.7 h) once this protocol is
re-reviewed and pre-registered: it either removes Path A from consideration cheaply or justifies the rest. Path B does
not waive normal-use stability (P1, P1s, P3 test it) but it does not establish the V3A-16 property either.

## 7. [OWNER] decisions

1. Path B for R1, with activation-triggered controlled restart and restart → rollback → restart for emergencies.
2. P1/P1s decision rule: G and G/H.
3. Reading of V3A-16 (measured growth vs leak detection) and whether to add a corpus positive-control arm.
4. σ_U confidence (80%), per-metric power 0.90, R cap 8, W₀ cap 80, retained-metric gate.
5. Authorise C3a-S1 with the futility stop.

## 8. [CODEX] items

Review of this protocol and the R1 enforcement; prior approval of any C4; the new R1 candidate and its gates; the
installer check against `DevelopmentTrust=true`.

## 9. Not done under the autonomous directive

No C3a or C4 run (C3a awaits pre-registration and re-review; C4 needs Codex). No P-item run yet.

## 10. Independent review

**Fable focused review of r3** (2026-12-14). Dispositions:

| Item | Severity | Disposition |
| --- | --- | --- |
| R3-1 leak "effective threshold ≈ 0.06"; detection carried by null drift | BLOCKING | Accepted. §2; C2c results finding 2 withdrawn by appended correction |
| R3-2 r2 gates still single-run AR | BLOCKING | Accepted. Slab bound run as unit with 2 default runs; gap/GC descriptive + [OWNER] (§3.3) |
| R3-3 window length unbounded; W₀ combination | BLOCKING | Accepted. Fixed 160-switch window, W₀ = max, W₀ ≤ 80 (§3.3) |
| R3-4 "unchanged from C2c" inaccurate; R = 3,5,7 | MATERIAL | Accepted. Changes listed; R ≥ 4 (§3.1) |
| R3-5 joint power below r2's 0.8; δ̂ gate | MATERIAL | Accepted. t.90 per metric; δ_U (§3.4) |
| R3-6 feasibility unquantified | MATERIAL | Accepted. Ceilings, projection from existing N20, futility stop (§3.2) |
| R3-7 C3a INVALID, δ̂ adverse, independence | MATERIAL | Accepted (§3.3) |
| R3-8 "OG-1 host" wrong | MATERIAL | Accepted. Development desktop; scope stated (§3.5, P6) |
| R3-9 "P1 is stricter" unjustified | MATERIAL | Accepted. Withdrawn (§4.3 item 5) |
| R3-10 post-switch state unqualified; rollback contradiction | MATERIAL | Accepted. P1s, P3 gate, correction (§4.1–4.2) |
| R3-11 "no product modification"; serial host use | MATERIAL | Accepted (status, §1, §4.1) |
| R3-12 cost omissions | MINOR | Accepted (§3.3 cost) |
| R3-13 L unused | MINOR | Accepted (§3.1) |

**Fable differential re-review of r4** (2026-12-14): R3-1, 3, 4, 5, 6, 8, 9, 11, 12, 13 resolved; R3-2, 7, 10
resolved in substance with residual defects. No BLOCKING. "r4 relaxes nothing… the futility stop is logically sound
and correctly directed." New findings, all corrected in place as r4.1:

| Item | Severity | Disposition |
| --- | --- | --- |
| N1 ceiling table optimistic (δ_U = 0 needs δ̂ ≤ −1.09·s) | MATERIAL | Accepted; δ̂ = 0 row added, best case labelled (§3.2) |
| N2 per-sample level gate fails by noise | MATERIAL | Accepted; run-mean level, run as unit, metric named, equal variance stated, D INVALID handling (§3.3) |
| N3 142.4 MiB was vm_private_commit_mb; outside-GC noise unknown; N20 configuration differs | MATERIAL | Accepted; projection valid for private_mb only; caveats disclosed (§3.2) |
| N4 futility wording (unadjusted SE, own window, W₀ > 80, AR ×1.3, R ≈ 800) | MINOR | Accepted (§3.2) |
| N5 df contradiction; √3 → √n | MINOR | Accepted (§3.3) |
| N6 P1s df = 0; P3 band and measurement point undefined | MATERIAL | Accepted (§4.2) |
| N7 bad-head window in emergency rollback; operational record not corrected; P6 host scope | MINOR | Accepted (§4.1, §4.3; correction appended to the operational-relevance record) |
| N8 retained gates outside the power statement; INCONCLUSIVE vs GROWING; "200-switch" | MINOR | Accepted; INCONCLUSIVE confirmed as intended (§3.4, §3.5) |

Pre-registration of C3a-S1 with the futility stop needs only N3/N4 (done). It still needs owner authorisation.
