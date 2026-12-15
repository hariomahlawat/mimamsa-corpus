# Cycle 16 completion package: executive report

**Status: COMPLETE for this cycle's development scope (2026-12-06).** Independent review, legal approval, target-host commissioning and merge remain outstanding (§1, §7).

| | |
| --- | --- |
| Code | `hariomahlawat/mimamsa-corpus`, branch `claude/c16-s4-integration`, draft PR #101 (CI only; **not merged**). Base `claude/c16-stage4` = `fa69e18b` (#97 head) |
| Corpus | `hariomahlawat/mimamsa-corpus` (HF dataset) @ `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (owner pin); v7 reference @ `217020dbd969e14c2373697f4094fa00557962a6`. **No HF writes this cycle** |
| Release | MKR-1 `R16-real-full-f8a46dfa-20261205-d4b30c9c`: FULL, lexical-only, **development-signed** |
| Machine-readable | `app/b1/evidence/c16_mkr1/*.json`, `app/b1/evidence/c16_s4_integration/S4_INTEGRATION_RESULTS.json`, `docs/architecture/c16/CYCLE16_COMPLETION.json` (to be generated with the final figures) |

## 1. What is implemented, tested, accepted, approved and commissioned

The five categories are kept separate. Nothing in a later column is implied by an earlier one.

| Item | Implemented | Tested (level) | Independently accepted | Legally approved | Operationally commissioned |
| --- | --- | --- | --- | --- | --- |
| Stage 4 integration (#98 + #99 + #100) | Yes | FIXTURE; CI on Linux and Windows | **No.** #97 and OG-6 reviews pending | n/a | n/a |
| MKR-1 build (4,314 selected / 4,302 served) | Yes | FULL-CORPUS development build; byte-reproduced | **No** | **No.** All documents `T0_RESEARCH_ONLY` | **No** |
| Commissioning on an isolated development install | Yes | FULL-CORPUS, 124/124, shared development host | **No** | n/a | **No.** Isolated development only; not the target host |
| Performance (import, load 1/10/25) | Measured | FULL-CORPUS on a shared non-target host | **No** | n/a | **No** |
| DELTA (site-side) at scale | Yes | FULL-CORPUS isolated dev pair; equivalence and refusals | **No** | n/a | **No** |
| Switch, backup, restore, rollback at scale | Yes (journey) | FULL-CORPUS isolated installs: 376/376 (runs 3 and 4) | **No** | n/a | **No** |
| MKR1-ACT-01 fix (writer keep-alive) | Yes | FIXTURE regression tests; FULL-CORPUS switch | **No. Review required** (safety mechanism) | n/a | **No** |
| Offline installation package | FIXTURE kit (#98) only | FIXTURE | **No** | n/a | **No.** Target host not tested |

**Gates.** Every FG gate in `app/kbuild/config/GATE_STATUS.json` stays **OPEN**. This cycle's evidence is cited below as *candidate* closure evidence only.

## 2. Deliverables (owner brief §18)

| # | Deliverable | Where | State |
| --- | --- | --- | --- |
| 1 | Integrated application and corpus build | #101; `app/b1/evidence/c16_mkr1/MKR1_REPORT.md` | Built, reproduced, commissioned (development) |
| 2 | Exact GitHub and HF revision references | Header; `MKR1_REPORT.md`; `BUILD_WINDOW.json` | Done |
| 3 | Final MKR-1 population and disposition register | `OUTCOME_REGISTER.md` / `.json`; `UNOPENABLE_ORIGINALS.json` | Done: 4,297 served + 5 served without lexical passages + 12 excluded (source defect) = 4,314 |
| 4 | Full-corpus build and reproducibility evidence | `RUN_build1.json`, `RUN_build2.json`, `REPRODUCIBILITY.json` | Done: byte-identical, 8,325 files, signature bytes equal |
| 5 | Application integration evidence | `COMMISSION_JOURNEY.json` | Done: 124/124 |
| 6 | Performance and resource measurements | `MKR1_REPORT.md` §2, §4, §6, §7; `SERVING_SITE.json`; `load-test-*.json`; `OPS_JOURNEY.json` | Done |
| 7 | FULL and DELTA acceptance evidence | `DELTA_EQUIVALENCE.json`, `REFUSAL_MATRIX.json` | Done (development; not acceptance) |
| 8 | Offline installation package | `app/b1/build/c16_s4_offline_kit.py`; `docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md` | FIXTURE media only. A FULL-CORPUS kit variant is **not built** |
| 9 | Backup, restoration and rollback evidence | `OPS_JOURNEY.json` (run 4), `OPS_JOURNEY_run3_aa17f9c9.json` | Done: 376/376 (development host) |
| 10 | Security and integrity verification | S9 `VERIFY.json`; `REFUSAL_MATRIX.json`; `DELTA_EQUIVALENCE.json`; `COMMISSION_JOURNEY.json` | Done (development keys) |
| 11 | Independent review and corrective-action registers | `docs/architecture/c16/CYCLE16_CORRECTIVE_ACTION_REGISTER.md` | 7 self-identified findings closed in implementation; independent findings pending |
| 12 | Updated architecture and operational documentation | `STAGE4_EXECUTION_PLAN.md` §4.2; this package | Partial (§6 below) |
| 13 | Outstanding gate and owner-decision register | §7 below | Done |
| 14 | Remaining limitations and risks | §8 below | Done |
| 15 | Subsequent Codex handover plan | `docs/architecture/c16/CODEX_HANDOVER_PLAN.md` | Prepared; not started |

## 3. Headline results (all FULL-CORPUS development; shared non-target host)

**Build** (S0–S9 BUILT):
- 4,421 s cold, of which fetch was 3,043 s.
- Peak memory 3.47 GB against a 4 GiB hard stop.
- Peak disk: 13.6 GB tree and 1.7 GB cache.
- An independent clean rebuild is **byte-identical** (full-state digest `5c68000b…8860`).

**Accounting.** Every one of the 4,314 selected documents has exactly one outcome:
- None missing, and none unselected shipped.
- None carries legal approval.
- The 12 truncated preserved originals are excluded and accounted for. Re-acquisition needs owner approval.

**Commissioning.** 124/124 on an isolated install with disposable databases:
- Withdrawal through the signed channel is enforced on every route.
- The application keeps the legal-authority labels: `T0_RESEARCH_ONLY`, `NOT_ESTABLISHED`.

**Import.** Streaming FULL import took 227 s with a **182 MB** peak (137 MB at 290 documents). Marker revalidation took 1.2 s. *Corrected (C16-IR101-06):* record payloads are streamed, but memory is not O(1). In-memory identifier and cross-record indexes grow linearly, at roughly 11 KB per document on these two measurements. A 100,000-document estimate of about 1.3 GB is an extrapolation, not a measured bound.

**Load (1/10/25 users)**, 0 errors in every profile:
- Disk engine: search p95 28 / 98 / 267 ms, ≤ 1.75 GB.
- Memory engine: search p95 35 / 155 / 514 ms, up to 4.2 GB.
- ADR-0007's ≤ 300 ms at 10 readers is met by the disk engine.

**DELTA.** The 602-judgment DELTA is 605 MB against 2.19 GB FULL. Applying it on site reproduces the FULL generation byte-identically except for provenance. 5/5 refusals.

**Refusal matrix.** 13/13 on the MKR-1 bundle.

**Operations** (run 4, 376/376): live switch 68.7 s with admission stopped ≈ 5.2 s and 0 mixed responses; peak 2.10 GB. Encrypted backup 35 s. Restore 761 s end to end. Rollback 45 s. Withdrawals persist through restore and rollback; user data preserved.

## 4. Defects found and fixed this cycle

See the corrective-action register for full rows.

| ID | Severity | Summary |
| --- | --- | --- |
| MKR1-ACT-01 | **P1** | The live switch fenced its own writer at full scale: the lease went stale during PREPARE. Fixed with a scoped authorised keep-alive. **Independent review required** |
| S4-INT-01 | P2 | The offline kit dropped DELTA bundles, so kit runs silently became FULL imports |
| MKR1-J-01 | P2 | The journey's graph control node was attested only by the withdrawn document |
| MKR1-CFG-01 | P2 | Hash-pinned fetch plans were not protected against CRLF rewriting |
| MKR1-SRC-01 | SRC | 12 truncated preserved originals in the canonical corpus |
| MKR1-OBS-01 / -EVL-01 | P3 | Evidence level labels |
| (test harness) | P3 | Unlocked web-log reads (intermittent CI race); a keep-alive test timing margin; the ops journey's user-data note owner |

## 5. Switch, backup, restore and rollback at full scale

Run 4 used the final code `293a166e`: **376/376 checks** (`OPS_JOURNEY.json`; details in `MKR1_REPORT.md` §7).

| Measure | Result |
| --- | --- |
| Live switch with readers | 68.7 s; admission stopped ≈ 5.2 s; 0 mixed responses |
| Peak memory during the switch | 2.10 GB |
| Encrypted backup | 35 s; 1.59 GB media; verify 5.9 s |
| Restore into a fresh install | 761 s end to end; recover 5.8 s |
| Rollback | 45.2 s |
| Re-activation | 36.0 s |

**Verified after restore and rollback:**
- Withdrawals persist; rollback does not resurrect excluded material.
- User data is preserved.
- Retention keeps the active and the previous generation.

Run 3, on the first keep-alive version, also passed 376/376.

## 6. Documentation updated this cycle

- `docs/architecture/c16/STAGE4_EXECUTION_PLAN.md` §4.2: owner directions of 2026-12-05.
- `app/kbuild/specs/real-full-f8a46dfa.authorisation.json`: superseding build authorisation; pin, spec and plan unchanged.
- `app/b1/evidence/c16_s4_integration/`: Stage 4 integration report and results.
- `app/b1/evidence/c16_mkr1/MKR1_REPORT.md`: the full-corpus evidence report.
- `docs/architecture/c16/CYCLE16_CORRECTIVE_ACTION_REGISTER.md`, `docs/architecture/c16/CODEX_HANDOVER_PLAN.md`.
- `docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md` §8: FULL-CORPUS planning figures.

## 7. Outstanding gates and owner decisions

**Open gates.** All of these stay OPEN; candidate evidence is listed.

| Gate | Candidate evidence this cycle | Why it stays open |
| --- | --- | --- |
| FG-SITE-IMPORTER | Streaming import and refusal matrices at FULL-CORPUS | Acceptance level and independent review |
| FG-ROW-LOADER | Commissioning staging, KNOWLEDGE_ROWS VERIFIED | Same |
| FG-JOURNAL-DURABILITY | Live switch at scale; the MKR1-ACT-01 fix | Review of MKR1-ACT-01; no power-loss testing on this host (OD-S4-07) |
| FG-CALIBRATED-SAMPLES | S9 runs the sampled checks at full population, but they are not a calibration | OG-5: full-scale *and* target-host calibration required |
| FG-REAL-RESTORE-TEST | FULL-CORPUS restore, run 4 (development host) | The designated offline target host is not tested |
| FG-DISK-PREFLIGHT | Measured preflight PASS | Target-host preflight |
| FG-RECEIPTS, FG-MODEL-TRUST-PURPOSE | Not exercised (no producer generations; lexical-only) | Out of MKR-1 scope |

**Owner decisions needed:**
1. Independent review of MKR1-ACT-01 (writer-lease liveness change) and of the contract 2.1 additions (OG-6).
2. #97 independent review findings.
3. Re-acquisition of the 12 truncated Delhi High Court originals from the official source.
4. The default search engine: disk engine at full corpus (ADR-0007 keeps `memory` as the default).
5. Designation and availability of the offline target host (OD-S4-06) for the target-host install, restore and calibration (OG-5).
6. Merge path for #97 and #101. Neither is merged.

## 8. Limitations and risks

- **Host.** All measurements were taken on a shared development host. They are not target-host or capacity claims. No physical power-loss testing was done (OD-S4-07).
- **Build memory headroom.** The build peaked at 3.47 GB against a 4 GiB stop.
- **DELTA site time.** Applying a DELTA takes about 2.4× the FULL import time (full re-verification).
- **Lexical coverage.** 5 Hindi Act editions are served but not lexically searchable.
- **Source defect.** 545 pages are absent (the 12 truncated originals). The same defect class may exist in material not yet built.
- **Signing.** Development signing keys only. No production key ceremony (OD-S4-12).
- **Offline kit.** It carries FIXTURE media only. A FULL-CORPUS kit is not built.
- **MKR1-ACT-01 residuals.**
  - A hang *inside* PREPARE holds the lease until the channel timeout.
  - Long steps under the guard are not covered by the keep-alive.
