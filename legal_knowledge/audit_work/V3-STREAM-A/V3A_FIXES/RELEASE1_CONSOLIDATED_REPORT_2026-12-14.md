# Mimamsa Release 1: consolidated report on the autonomous execution period (2026-12-14)

Requested by the owner's autonomous execution directive of 2026-12-14. The ledger is
`<SCRATCH>\successor\LEDGER.md`; the records are on branch `claude/v3-successor`.

**Constraints kept throughout:**
- signing remains on HOLD;
- no production activation;
- no merge to main;
- no HF modification;
- no access to the protected evaluation set;
- no promotion of legal authority;
- no threshold changed;
- no adverse result suppressed;
- no system-wide configuration change;
- one heavy workload at a time.

## 1. Work completed

| Priority | Item | Outcome |
|---|---|---|
| P1 V3A-16 | C2c synthetic calibration (24 fixture runs, declared before execution) | Done; the pooled replicate rule was calibrated. Results at f7f5ba64, with a later correction. |
| P1 V3A-16 | C3 revision 3, then r4 and r4.1 (replicate protocol and both acceptance paths) | Done. Fable review (3 BLOCKING) led to r4; the differential re-review found no BLOCKING and N1–N8 were corrected in r4.1 (dd2029d3). |
| P1 V3A-16 | Operational relevance of 0.05 MiB/switch | Done, with a correction appended: the R1 profile allows one in-process change in total. |
| P2 R1 | Restricted live-switch profile, technically enforced | Done on a dev branch. Two Fable reviews (BLOCKING fixed, then a lockout fixed). Full suite 973/973 at 22475218. |
| P2 R1 | Path B evidence P1a (single-generation soak pilot, corpus scale) | Declared, reviewed (2 BLOCKING amended before execution) and run: valid, uninterrupted 3.03 h. Results in §2.4. |
| P3 | Release-preparation inventory | Done (read-only). It feeds §5 and §7. |
| P4 | Offline AI-assisted research, increment 1: deterministic claim/anchor verifier v0 | Done on a dev branch. Two Fable reviews (2 BLOCKING fixed, then 3 MATERIAL fixed). Full suite 927/927 at 8cbc4760. Not wired, no model. |

## 2. Engineering and research results

### 2.1 V3A-16 calibration (C2c)

**What the rule does.** The pooled replicate rule treats each run as the unit. It fits a per-run slope, pools the
runs, and takes a one-sided upper bound U. It is read as a bound on **measured committed growth**.

**Fixture results:**
- **Null runs (W200):** BOUNDED. Private bytes slope 0.0124, U 0.0169; outside-GC 0.0058, U 0.0104 MiB/switch.
- **Injected leak:** GROWING, 0.0541 [0.0519, 0.0562].
- **False-BOUNDED rates:** 0 to 0.0036.
- **Recovery of the injected leak:** about 0.84 (private) and 0.80 (outside-GC).

**What this does not show.** At corpus scale the rule does **not** establish leak *detection* at 0.05. The
producer's earlier corpus N20 run had a residual SD of 134.7 MiB, which projects a per-run SE of about 0.23–0.29. The
feasibility ceilings on between-run s are 0.0094–0.0202, so corpus acceptance (Path A) may be infeasible.

**Safeguard.** C3a-S1 now has a futility stop (§3.2 of C3 r4.1).

### 2.2 Acceptance paths (C3 r4.1, §3–§5)

**Path A: corpus acceptance of V3A-16 as written.**
- Cost: C3a about 15 h, then C4 at 11–22 h.
- C4 needs Codex's prior approval.
- Risk: may be infeasible at corpus noise.

**Path B: Release 1 without repeated live switching.**
- Evidence: one in-process generation change, then a controlled restart.
- Evidence items P1–P6: soak, activate-and-restart cycles, rollback, update refusal, and two-generation peak.
- **Recommended.** It changes no criterion: V3A-16 stays OPEN for repeated live switching, which becomes a
  separately qualified capability.

### 2.3 R1 enforcement (22475218)

**Enforcement.** RESTRICTED is the default. The web host refuses to start with UNQUALIFIED_ENABLED unless it is
explicitly opted in.

**Where the one-change budget is checked.** The participant budget bounds generation **loads**, not only swaps. It
covers loads at:
- reserve, settle and free;
- PREPARE;
- OPEN;
- roll-forward;
- start-up.

**Second, independent cap.** GenerationHost has its own `MaxLoadAttempts` cap.

**Refusal.** The refusal code is `RESTART_REQUIRED`.

**Fixes from the second review:**
- **Lockout fixed:** an unservable start-up slot could burn the host cap and block recovery permanently.
- **Double reservation fixed:** OPEN without PREPARE reserved the change twice.

**Tests.** 19 R1 tests, each guarding mutation verified. Full suite 973/973.

### 2.4 P1a soak pilot

Record: `R1_P1A_SOAK_PILOT_RESULTS_2026-12-15.md` (55ed9455). Descriptive only: no verdict; the harness's own verdict
fields are void.

**Run.** Valid and uninterrupted: 3.03 h, 181 samples, generation A only, no switch, no release. Every sample met
the soak conditions. All 899,732 reader requests succeeded. This is the second launch: the first was refused before
sample 0 because the launcher omitted the data path, which is recorded and is not a run.

**Private bytes.** A single 326 MiB decommit between the first two samples, then 926–979 MiB. No trend is
established; 3 hours cannot exclude growth of a few MiB/h.

**Adverse signal.** Memory committed outside the GC, and the native estimate, rise after warm-up (+0.36 and
+0.45 MiB/h from 30 min). Zero is excluded one-sided only; the slope from 90 min is about 0, and the shape is
consistent with a recovery that levels off. This is to be followed up in P1, not dismissed.

**JIT-compiled methods.** Mostly warm-up, then bursty growth; flattening is not established. P1 needs a real
code-heap measure.

**P1 soak length.** At least about 6 h for H = 1 MiB/h on private bytes, and at least 3.7 h for H = 2. These are
lower bounds. P1 should also exclude at least the first 60 minutes.

### 2.5 Claim verifier v0 (8cbc4760)

**What it accepts.** Only verbatim, anchored, servable and quotable passages survive. All generated prose is
withheld.

**Quote checks:**
- spans must not cut inside a token;
- quotes are at least 3 words;
- overlapping spans are merged;
- an omission marker separates any two excerpts;
- mid-sentence flags are conservative;
- excerpt limits are always disclosed.

**Delivery.** The request context is built by the server. The pack is delivered only by reference and digest, with
the whole page re-checked. The registry is bounded, with expiry and a per-owner quota.

**What it does not meet (disclosed).** CLAIM-01/03 and INT-12 are **not** met.

## 3. Independent review dispositions (Fable)

| Review | Findings | Disposition |
|---|---|---|
| C3 r3 | 3 BLOCKING, 8 MATERIAL, 2 MINOR | All accepted, giving r4; differential re-review: no BLOCKING, N1–N8 accepted, giving r4.1 |
| R1 8d22c218 | 1 BLOCKING (loads uncounted), 4 MATERIAL, 6 MINOR | Fixed in 15c4cf9f. E6 (dev-trust gate) goes to [CODEX] |
| R1 15c4cf9f (differential) | N1 MATERIAL lockout, N2–N4 MINOR | N1 and N2 fixed (22475218); N3 and N4 documented |
| Claim verifier c44b76bd | 2 BLOCKING, 5 MATERIAL, 4 MINOR | Fixed in r2 (355780e6); registry durability disclosed |
| Claim verifier r2 (differential) | R1, R2, R5 MATERIAL; R3, R4, R6 MINOR | Fixed in r3 (8cbc4760) |
| P1a declaration | B1 fail-open soak mode, B2 per-switch verdict emitted; M1–M6 | All amended before execution (9c529d0a) |
| P1a results | 0 BLOCKING; M1–M6 MATERIAL (prose readings overclaimed or misdescribed) | Corrected in the results record; ACCEPT WITH CORRECTIONS |

## 4. Repository pins

| What | Branch | Commit |
|---|---|---|
| Independently accepted candidate (untouched) | — | 1e6b88dd |
| R1 restricted profile (dev) | `claude/r1-restricted-profile` | 22475218 |
| Claim verifier v0 (dev) | `claude/ai-claim-verifier` | 8cbc4760 |
| Records | `claude/v3-successor` | 55ed9455 + this record |
| Preserved, unchanged | — | 88dfcc5d, 46464edd, MKR-1, Stage 1 R16-mkr2e (pin 773a689f), 67f0d147 build |

## 5. Remaining release blockers

All of these are recorded in PROGRESSIVE_RELEASE_ASSESSMENT §1 and CLOSURE_REGISTER:

1. Integrity-boundary closure acceptance (Codex).
2. Stage 1 build acceptance, or a rebuild (Codex). The signing HOLD stands.
3. V3A-16: either corpus acceptance (Path A) or the owner's scoping to R1 Path B, with the Path B evidence P1–P6
   run and accepted.
4. Adoption of the exception register (owner, then Codex review).
5. Offline install on an isolated target, with backup and restore (owner host; Codex run).
6. An R1 runbook and release notes. The runbook must require a restart after every activation or rollback, and the
   emergency sequence restart → rollback → restart.
7. A release-profile check rejecting `DevelopmentTrust=true` (Codex).
8. An operator command, procedure and evidence for accepting document exclusions (withdrawals). Today only tests
   exercise `ActivationEngine.AcceptExclusion`. This was found by the Fable runbook review (2026-12-15).

**R1 runbook and release notes:** draft r2 at `docs/ops/r1/` on `claude/r1-restricted-profile` (76dc7691), corrected
after a Fable review. It has 2 BLOCKING findings: the offline rollback it described is impossible, and withdrawal is
not a generation change.

## 6. Recommended release path

R1 Research Edition on Windows, under Path B:
- single-generation serving;
- authenticated offline updates applied by controlled restart;
- verified withdrawal, rollback, backup and restore;
- repeated live switching technically refused.

Steps:
1. **Owner decisions in §8.**
2. **Path B evidence P1 and P2–P6.** Each is pre-registered and reviewed, and run one at a time on the development
   desktop.
3. **R1 candidate.** Cut from 22475218 onto the accepted candidate's corpus outputs.
4. **Codex acceptance.**
5. **Lift the signing HOLD** (owner).

V3A-16 continues as a separate qualification for repeated live switching, starting with C3a-S1 and its futility stop
if authorised.

## 7. Minimum tasks requiring Codex

- Review of C3 r4.1 and the R1 enforcement (22475218), including N3.
- Integrity-closure and Stage 1 acceptance.
- The installer and release-profile check against `DevelopmentTrust=true`.
- Prior approval of any C4 run (Path A only).
- An independent install run on an isolated target.
- Acceptance of the R1 candidate and its Path B evidence.

## 8. Decisions requiring the owner

1. **Path B for R1. APPROVED by the owner, 2026-12-15** (`OWNER_DECISION_R1_PATH_B_2026-12-15.md`); the release cadence is still to be stated. Accept an activation-triggered controlled restart, the emergency sequence
   restart → rollback → restart, and the expected release cadence.
2. **P1 decision rule.** Set the allowances G and H (MiB/h). P1a gives only a lower bound on the duration needed.
3. **Reading of V3A-16.** Measured growth versus leak detection, and whether to add a corpus positive-control arm.
4. **C3a parameters.** 80% σ_U confidence, power 0.90, R ≤ 8, W₀ ≤ 80, and the retained-metric gate.
5. **C3a-S1.** Whether to authorise it, with the futility stop.
6. **Exception register.** Its format, location (public or private), and who decides; then adoption.
7. **Isolated-target host.** A host and window for the offline install, backup and restore run.
8. **AI work.** Approval of any model download and licence before an LLM proof of concept behind the verifier.

## 9. Status update, 2026-12-15 (after the owner's redirect)

The sections above are kept as written. This section records changes since.

**Owner decisions made.**
- §8.1: Path B is approved.
- §8.2: the P1 limit is 2 MiB/h (`OWNER_DECISION_R1_P1_GROWTH_LIMIT_2026-12-15.md`).
- §8.6: the exception-register format was delegated to and decided by the engineering lead under the standing
  authority. It is a hash-chained, append-only JSONL file on the records branch, with private identities referenced
  only by hash (`R1_EXCEPTION_REGISTER_2026-12-14.md` … `_2026-12-15.md`, 098ecd39). Adoption as a release control is
  still the owner's.

**P1: INCOMPLETE.** This is not a pass or a fail (`R1_P1_SOAK_TERMINATION_2026-12-15.md`, fba810dc).
- Declaration r3 was reviewed twice by Fable.
- Soak 1 was ended by the harness free-RAM floor at sample 203 of 480.
- The owner then terminated the campaign and cancelled soaks 2–4. No soak, calibration or stress campaign will run
  without explicit owner authorisation.
- The R1 memory requirement is therefore **unqualified**. The P1a pilot, with its adverse outside-GC signal, is the
  only evidence. This is an open item for R1 acceptance, which is reserved to the owner.

**Blocker 8 (exclusion command): implemented, reviewed and hardened; second review pending.**
- `accept-exclusion` was implemented at c6180f0c; full suite 983/983.
- The Fable review returned NOT READY (B1, M1–M6).
- r2 is on `claude/r1-exclusion-hardening` (d0df3d6b). Before any write it now applies:
  - a port of the v1 schema and the register check;
  - a dry run on a temporary copy of the store that must read back healthy;
  - a health gate and a pending-lower-pair refusal;
  - refusal codes for IO errors;
  - refusal of development signing on production sites.
- Runbook §4 is corrected. 32/32 exclusion tests pass.
- Still open: the Fable differential review, the full suite, an end-to-end rehearsal (withdraw → every surface
  excludes → readmit), and a Python cross-read (the `jsonschema` package is not installed here).

**Blocker 6 (runbook and release notes):** r3 at 40bbdda5; §4 updated on the hardening branch.

**Signing HOLD:** unchanged. No merge to main, no activation, no HF change.
