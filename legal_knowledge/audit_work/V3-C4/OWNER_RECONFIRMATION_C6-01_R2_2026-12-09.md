# Owner re-confirmation (relayed): C6-01 v1 addendum, r2 draft (2026-12-09)

**Status: OWNER INTENT RECORDED. This is not a ledger decision record and it is not effective.**

- AUTH-LEDGER stays at version 0. No ledger entry, D- or R- record, or BIND line is created.
- No register or draft is edited.
- `scope: AUTHENTICATION_PROVENANCE_ONLY`; `legal_approval: NOT_GIVEN`.

The D-v0001 decision record must be written by the owner personally. This file does not stand in for it.

## 1. The words

The repository owner wrote the following in the chat of the MIMAMSA Opus session on 2026-12-09. That session relayed the words to this one; this session did not see the owner's chat itself.

> "Re-confirm r2 at baa6c29b and start the addendum review"

## 2. What is re-confirmed

| Item | Value |
|---|---|
| Path | `legal_knowledge/audit_work/V3-C4/C6_V1_ADDENDUM_R2_DRAFT_2026-12-09.csv` |
| Commit | `8b706f5b` |
| sha256 of the committed LF blob | `baa6c29b1a2d146d6cee8ac2986459bbd086ac2f31be85e555db4661bc911120` |

The sha256 was recomputed from `git cat-file blob 8b706f5b:<path>` when this record was written, and it matches. On the canonical (LF) value, see `C6_V1_DRAFT_HASH_BASIS_2026-12-09.md` (commit `49309e7a`).

**The re-confirmation covers exactly those bytes and nothing else.** In particular:

- C6-01's own rule options **F-02** (P-A), **F-10** (P-B, options B2/B3) and **F-17** (P-C) remain **open** owner decisions. The r2 checks do not decide them.
- It does not approve v1 or r1 as such, any later revision of r2, or any other file.
- It is not authentication, signature verification or legal validation of any source, and it is not legal approval.

This record continues `OWNER_DECISION_C6-01_V1_ADDENDUM_2026-12-09.md` (commit `66081b2f`). That record approved v1 with conditions. r2 is the additive revision that discharges conditions D4, D6 and D8. It is recorded in `C6_V1_CONDITIONS_DISCHARGE_2026-12-09.md` and `C6_V1_HF_IDENTITY_CHECKS_2026-12-09.md`.

## 3. Steps still to come

1. **Addendum-specific independent review (R-v0001).** This was started from the MIMAMSA Opus session at the owner's request. r2 must not be edited while the review runs.
2. **D-v0001**, written by the owner personally. An agent may not write it or type the owner's name.
3. **A reviewed PR merge** of the addendum tranche.
4. **A BIND PR.** The version stays `PENDING_REPOSITORY_BINDING` until a BIND line is verified by `tools/binding.py`.

Only after these steps may C4 r4 cite `C6-ADD-v1-31fedb68` and `C6-ADD-v1-be7fefc9`.
