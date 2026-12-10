# V3 consolidated replacement r2: integration record (2026-12-10)

Branch `claude/v3-replacement-r2`, base replacement r1 `305d045b`. Integrates the corrective packages for the owner's
decisions of 2026-12-10 (`CLOSURE_REGISTER.md` on `claude/v3-streamA-exec`, section "Owner decisions, 2026-12-10").
Development branch only: no merge into `main`, no activation, no legal-authority promotion, no protected evaluation.
Codex keeps every acceptance disposition; nothing here is a closure.

## 1. Merges (all clean, no conflict resolution)

| # | Package | Branch tip | Owner decision | Record |
|---|---|---|---|---|
| 1 | CommittedPin false positive narrowed | `aa7a0f2d` | B10 | `V3A_FIXES/R2_B10_COMMITTEDPIN.md` |
| 2 | MIML indexes rebuilt, D02/D04/D06 added, authenticated pins | `a2105256` (C4) | B3, C3 | `V3A_FIXES/R2_B3_C3_MIML_INDEX.md` |
| 3 | Soft masks fail closed (`SMASK_NOT_BOUND`, `GSTATE_SMASK_NOT_BOUND`) | `aaaa52b4` | B2 | `V3A_FIXES/R2_B2_SOFTMASK.md` |
| 4 | Application-release fingerprint; wwwroot detached from the corpus digest | `cfa448db` | B6 | `V3A_FIXES/R2_B6_APP_RELEASE_FINGERPRINT.md` |
| 5 | Quotation gate: `QUOTE_PERMISSION_CONFLICT`, `SOURCE_COMPLETENESS_NOT_ESTABLISHED` | `71be4b34` | B1, B8 | `V3A_FIXES/R2_B1_QUOTATION_GATE.md` |
| 6 | Controlled acquisition: 19 re-fetches, 9 Army Rules Gazettes | `a68a7368` | B4, C1, C2 | `V3A_FIXES/R2_ACQ_RECORD.md` |

B5 (GS-0209/0216 held), B7 (lifecycle, window Stage 2) and B9 (`399de8b3`, already on r1) need no merge.

## 2. Regression (r2 `7761ecbc`, this host, 2026-12-10)

| Suite | r1 `305d045b` | r2 | Note |
|---|---|---|---|
| kbuild (clean checkout, before any .NET build) | 342 passed, 1 skipped | **395 passed, 1 skipped** | +50 B6, +3 B1 |
| importer | 453 passed | **479 passed** | +26 B2 |
| MIML release gate, builder guard, store, copy links (real store configured) | CommittedPin failed with the store set | **45 passed** | B10; real pins from B3 |
| .NET Release, no database (`MIMAMSA_TEST_SITE` synthetic site) | 116 failed (re-run today) | 742 passed, **116 failed** | **identical failing set** on r1, r2 and the B1 branch (compared by test id). Today's set is larger than the B1 producer's earlier 103 because the host state changed (database down); it is not caused by r2 |

Package-level checks also re-run by the coordinator before each push: B2 importer 479; B6 kbuild 193; B3 pin verify
exit 0 (both `BUILT_BY_TOOL`, manifests `aed37d25…`, `940eb092…`) and strict disclosure gate PASS on the real store;
ACQ 16 tests and 31/31 stored files re-hash; B10 mutation run on the real pin file.

Not run here: the database-backed .NET HTTP tests (test cluster down; starting it needs the secrets files) and the
contract suite (unchanged code).

## 3. Effects the reviewer should know

- **B8 refuses almost all quotation.** All 1,069 route-B identities and most v1 copies are `NOT_CHECKED`, so they are
  discovery-only until completeness is established (owner wording). The 763 conflicting-flag copies are refused with
  `QUOTE_PERMISSION_CONFLICT`; that figure is inferred from committed data (`text_method` plus the OCR rule) and will be
  read directly by the new S4 audit in window Stage 1.
- **B6 changes every existing S1 digest once**, because wwwroot had been counted in `code:b1_src`. Afterwards UI
  changes no longer change the corpus digest.
- **B2** may quarantine between 1 and 406 currently served copies; the exact population is measured in Stage 1 before
  any regeneration.
- **B3** leak-guard scan still exits 1 on C4's known residue (842 twelve-word matches).

## 4. Screen

Each merged package was screened before its push: MIML disclosure check 0 failing, no private paths, no e-mail
addresses added (the crawler contact line in `config/sources.yaml` pre-dates r2), no cookies or tokens in the
acquisition logs. This record was screened the same way before the r2 push.
