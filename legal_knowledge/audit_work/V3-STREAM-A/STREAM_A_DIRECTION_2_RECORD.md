# Stream A: owner direction 2 (after the P0 addendum `a3217e54`), record and status

Recorded 2026-12-06. WP-0 formal acceptance is still pending. No real-corpus construction, admission, reprocessing, OCR, fetch or upload was done.

## Decisions recorded

| # | Owner direction | How it is applied |
| --- | --- | --- |
| 1 | The C5 statutory subset is in MKR-2, subject to H-G1 and H-G2. Priority: the original Army Rules Gazette, the amendment S.R.O.s and the Army Act amendment Acts | MKR-2 scope is now C14 core + C13 + C5 statutory subset + Hindi-gap diagnosis. Other C5 material and C12 stay in the reconciliation plan (SA-F1 drafts) |
| 2 | The reconciliation method for the 301 local differences is accepted. All holds are preserved; the 222 candidates may be reconsidered against r2 evidence by recorded reviewer decisions; no automatic admission | The P1 register will carry the 222 as `RECONSIDERATION_CANDIDATE` with the r2 evidence digest. The 79 stay held |
| 3–4 | Build-side streaming and memory instrumentation on a separate branch, fixture-tested before WP-0, with no contention with Codex. Priorities: bound KBuildVerify, evaluate the disk text store, release parent state, measure committed memory, keep outputs deterministic | Branch `claude/v3-kbuild-streaming` (from `88dfcc5d`). See §2 |
| 5 | A prioritised official-source acquisition plan; no acquisition before scope and source permissions | `ACQUISITION_PLAN_DRAFT.md` (packages P1–P9, admission path, owner decisions) |
| 6 | Golden-set development goes to Astra. Prepare the evaluation interface and coverage reporting; no holdout; keep coverage separate from reasoning evaluation | `coverage/` (schema, report tool, synthetic demo, tests) |
| 7 | WP-0 restrictions continue | Observed |

## 2. Build memory work (branch `claude/v3-kbuild-streaming`)

STREAMING_RESULTS_PLACEHOLDER

## 3. Acquisition plan: summary

Full draft: `ACQUISITION_PLAN_DRAFT.md`. Priority order:

1. **P1, pension layer from DESW.** Five exactly located files. Needs `desw.gov.in` on the allow-list with pinned paths.
2. **P2, the ten missing AFT benches.** Every known host returned 503 in C14; several bench addresses are unknown. Collect one bench and one year first, in quiet hours.
3. **P2a, the AFT Guwahati remainder.** 68 refetches.
4. **P3, 31 Army Act amendment Gazette issues.** archive.org redirect scopes, once patch 0003 is fixed.
5. **P4, Army Act notifications.** e-Gazette TLS pinning, and manual locator searches.
6. **P5, Supreme Court gaps.** Includes an official copy of 2026 INSC 993. The SCI search CAPTCHA is excluded; use exact person-supplied URLs and recheck the open-data bucket.
7. **P6, Regulations for the Army 1987.** No public official copy is known, so this needs a custodian or Admin route.
8. **P7, Entitlement Rules 1982.**
9. **P8, Air Force Rules 1969 and Regulations for the Air Force 1964 (FOUO reported).**
10. **P9, the 12 truncated DHC originals (MKR-3, approved).**

Correction found while preparing the plan: the Navy Regulations Parts I–IV **are** in MKR-1. The source master register's "NOT_HELD" rows for them are stale.

## 4. Evaluation interface

See `coverage/README.md`. It holds a citation-set schema (no answers, reasoning or rubrics; `protected` must be `false`) and a report tool with seven exact-match statuses, which refuses protected paths and sets. A synthetic demo exercises every status (9 tests). It is ready for the golden citation list when Astra supplies it. Section-level and temporal checks are planned extensions.

## 5. Blockers and dependencies

- WP-0 formal acceptance (Codex's execution report).
- The golden citation list (Astra).
- Owner source permissions for the acquisition packages.
- Codex's SA-F1/SA-F2 confirmation.
