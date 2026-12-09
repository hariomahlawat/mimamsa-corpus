# Owner decision (relayed): C6-01 v1 authentication addendum, approved with conditions (2026-12-09)

**Status: OWNER INTENT RECORDED. Not a ledger decision record and not effective.**

- AUTH-LEDGER stays at version 0, and no ledger entry, D- or R- record, or BIND line is created.
- No register is edited.
- `scope: AUTHENTICATION_PROVENANCE_ONLY`; `legal_approval: NOT_GIVEN`.

## 1. The decision

The repository owner wrote in the chat of the C4 review session on 2026-12-09:

> "Approve the C6-01 v1 addendum with those conditions"

"Those conditions" refers to the review record `C5_PROVENANCE_PROPOSAL_REVIEW_2026-12-09.md` (commit `a41682c0`), §6.1:
- C6-01's own conditions; plus
- that record's D4, D6 and D8 as additional conditions.

**Object approved:** the 32 draft entries in `C6-01-PROVENANCE/addendum/authentication_addendum_v1_draft.csv`, exactly as committed. The sha256 of the file is `2e5779f0df990a14fee97f363ed8246570f88dae7bb9c476fd15570688ab8f4c`; it was last changed in `2964a477`.

Those entries are:
- 28 primary: 20 Gazette facsimiles and 8 SC court copies;
- 4 non-primary: TRA 2026, ER 2023 13 MB, the 2022 archive.org derivative e-Gazette (`2bdab5b7`), and the Rajbir court-system rendition.

The intent covers the classes as drafted. In particular, `2bdab5b7` and `be619533` stay **non-primary**. Any change to the file's bytes needs a fresh decision.

## 2. Why this memo is not the ledger decision

The ledger's controls (`AUTH-LEDGER/APPROVAL_CONTROLS.md`, `AUTH-LEDGER/decisions/README.md`) require four things before an approval counts:

1. **An owner decision record written by a person.** The owner decision `D-vNNNN.md` must have `decided_by` set to a person. A name typed by an agent is the residual identity-spoofing threat named there. So this session does not write that record, and does not write the owner's name.
2. **A review record with its conditions discharged.** The independent review `R-vNNNN.md` counts with `ACCEPT_WITH_CONDITIONS` only when `conditions_status: DISCHARGED`. The conditions below are **not yet discharged**.
3. **A reviewed PR merge.** Activation needs a reviewed PR merged as an ordinary two-parent merge.
4. **A BIND line.** A later BIND line verified by `tools/binding.py`.

## 3. Conditions to discharge (all open)

| Condition | Applies to | What discharges it |
|---|---|---|
| C6-01's own conditions | as recorded in `C6-01-PROVENANCE/review/` (Fable re-review, ACCEPT WITH CONDITIONS) | as stated there |
| D4 | the 15 ACQ-02-only Gazette rows | Add this limitation to each entry: no record names the archive.org uploader; no retrieval record or retrieval date (integrity checks only); scratchpad bytes are not the evidence of record. |
| D6 | Gazette rows whose identity rests only on legacy checks | A CONFIRMED page-image check, from the held bytes, of the masthead (Gazette number, date, Part/Section) and of the S.R.O. line. Alternatively, the owner adopts rule option B2, under which only anchor-creating entries need a fresh check and the rest carry a limitation (`AUTH-LEDGER/RULE_DECISION_PACK.md`, P-B). |
| D8 | named rows | Add the per-row limitations listed in the review record, for example:<br>• `4acdb1a8`: identity uncertainty;<br>• `0e4b8e47`: page and year notes;<br>• `682afce5`: absent from the NOTE lists. |

## 4. Remaining steps

The C4 effect stays a projection until the BIND line exists.

1. Discharge D4, D6 and D8, plus C6-01's own conditions, as an additive revision of the draft entries. Changing entry bytes needs the owner to re-confirm the revised file by its sha256.
2. Prepare an addendum-specific independent review `R-v0001.md` against the revised entries, with `conditions_status: DISCHARGED`.
3. The owner writes `D-v0001.md` personally, then opens and approves the PR.
4. The owner merges the PR. A follow-up PR then adds the BIND line.
5. Then do an additive C4 r4 citing `C6-ADD-v1-31fedb68` and `C6-ADD-v1-be7fefc9`. The projected effect is: VERIFIED matches 505→525; rows 51/94→64/81.
