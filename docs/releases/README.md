# Releases

| Release | State | Application | Corpus | Package | Record |
| --- | --- | --- | --- | --- | --- |
| **R1 RC-3** (Research Edition) | **Conditionally accepted technical baseline** (Codex d484e3f4; media condition 1 satisfied apart from signing, ccbe356c). **Not an operational release**; signing and commissioning on HOLD | tag `r1-rc3-app` → `13767a33` | tag `r1-rc3-corpus` → `31f96492`; generation `R16-mkr2g-0be2b74d-20261215-21b41146` | `pkg-13767a33`, `SHA256SUMS` `410dd38d…8531178`, 339 files (held offline, read-only) | [Codex handover](../ops/r1/R1_CODEX_HANDOVER.md), [RC-3 record](../ops/r1/R1_RC2_RECORD.md) |
| R1 RC-2 | Superseded by RC-3 | `2f181044` | as RC-3 | `pkg-2f181044` (`89b33485…`) | [RC-2 record](../ops/r1/R1_RC2_RECORD.md) |
| R1 RC-1 | Frozen baseline; superseded | tag `r1-rc1-app` → `acdc424e` | tag `r1-rc1-corpus` → `31f96492` | `pkg-acdc424e` (`7a18948e…`) | [RC-1 record](../ops/r1/R1_RC_RECORD.md) |

**Integration branch:** `release/r1-integration` brings together:
- the RC-3 application tree, byte-identical to `r1-rc3-app`;
- the RC-3 corpus build tree, identical to `r1-rc3-corpus`;
- the R1 documentation;
- the assurance records;
- the single commit that was only on `main`.

It is the branch proposed for merging into `main` once Codex accepts RC-3 and the owner authorises it. See
[HOUSEKEEPING_2026-12-15.md](../repository/HOUSEKEEPING_2026-12-15.md).

## Release 1 documents

| Document | Purpose |
| --- | --- |
| [R1_RC3_ACCEPTANCE_RECORD.md](../ops/r1/R1_RC3_ACCEPTANCE_RECORD.md) | **Closing record of the RC-3 technical acceptance**: identities, Codex trail, conditions and their status |
| [R1_CODEX_HANDOVER.md](../ops/r1/R1_CODEX_HANDOVER.md) | Consolidated acceptance handover covering identities, review scope, verification on record, limitations and deployment qualifications |
| [R1_RELEASE_NOTES_DRAFT.md](../ops/r1/R1_RELEASE_NOTES_DRAFT.md) | Release notes draft. It was written at RC-1, and the RC-2/RC-3 corrections are listed in the defect register |
| [R1_OPERATOR_RUNBOOK.md](../ops/r1/R1_OPERATOR_RUNBOOK.md) | Installation, activation, backup, restore and rollback for the operator |
| [R1_DEFECT_REGISTER.md](../ops/r1/R1_DEFECT_REGISTER.md) | Every defect and evaluation finding, with its disposition and evidence |
| [R1_1_IMPROVEMENT_REGISTER.md](../ops/r1/R1_1_IMPROVEMENT_REGISTER.md) | Prioritised improvements queued for R1.1 |
| [R1_CANDIDATE_BUILD_PLAN.md](../ops/r1/R1_CANDIDATE_BUILD_PLAN.md) | How the candidate was assembled |
| [R1_RELEASE_MEDIA_ACCEPTANCE.md](../ops/r1/R1_RELEASE_MEDIA_ACCEPTANCE.md) | Codex condition 1: package inventory, third-party notices and host prerequisites (companion files beside the unchanged package) |

## Outstanding before operational use

- **DQ-1:** an isolated Windows service-installation rehearsal. It needs a separate host and must not run on a
  development machine.
- **Host prerequisites, checked in DQ-1:** the .NET and ASP.NET Core x64 runtimes, and the **Microsoft Visual C++ v14 x64 Redistributable** that ONNX Runtime needs. Neither is shipped; see `MEDIA_INVENTORY.json` `host_prerequisites`.
- **FG-REAL-RESTORE-TEST:** a restore on the offline host.
- **Production signing:** on HOLD.
- **V3A-16:** one generation change per service start.

## Governance

- [Disclosure and evaluation-integrity register](../governance/DISCLOSURE_AND_EVALUATION_REGISTER.md): the open concerns, and the classification of evaluation sets.
- [Disclosure assurance record](../governance/DISCLOSURE_ASSURANCE_RECORD.md): historical findings and why they were closed.
