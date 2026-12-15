# C6-01 v1 addendum: discharge of the owner's conditions (2026-12-09)

**Status:** additive working record. Not a ledger record, not a review record (R-vNNNN), not an owner decision (D-vNNNN) and not effective. Nothing is incorporated. The v1 draft (`C6-01-PROVENANCE/addendum/authentication_addendum_v1_draft.csv`, sha256 `2e5779f0…8ab8f4c`) is not edited. AUTH-LEDGER stays v0. No legal approval is given or implied.

Records the work on the conditions listed in `OWNER_DECISION_C6-01_V1_ADDENDUM_2026-12-09.md`.

## Outputs

| File | What it is |
|---|---|
| `C6_V1_IDENTITY_CHECKS_2026-12-09.csv` | 21 fresh page-image checks, C6V1PIC-01 to -21, all CONFIRMED (review D6) |
| `C6_V1_ADDENDUM_R1_DRAFT_2026-12-09.csv` | The v1 draft with the D6 refs and the D4/D8 limitations appended. Only `identity_refs` and `limitations` differ from v1, and only by appended text. sha256 **`3a34f41e035270dbab8f65e2df7059bc25415fdbb473074568ea4ca85c978059`** |
| `c4_referral_tools/c6_v1_discharge.py` | Builds both files and validates the draft with the C6-01 builder's `validate()` (0 invalid). `--check` rebuilds and compares |

The owner's re-confirmation, if given, should name the r1 draft by that sha256.

## Condition by condition

| Condition | Result |
|---|---|
| **D6** (fresh CONFIRMED check of masthead and S.R.O. line from held bytes) | **Discharged for 21 of the 22 Gazette-type entries held locally.** Each held file was re-hashed to its entry key, then rendered with poppler. The Gazette number, issue date, Part II-Section 4 and the S.R.O. number and date were read from the images and matched each entry's `document_identity`. The 22nd, `be619533`, already has CONFIRMED checks (C6-PIC-01/02, C5PIC-02). **Not discharged for the 10 entries held only on Hugging Face** (see below). |
| **D4** (ACQ-02-only rows) | **Discharged.** The 15 entries whose evidence includes ACQ-02 now state: no record names the archive.org uploader; ACQ-02's scratchpad bytes are not the evidence of record; and, for the 14 whose first-class record is ACQ-02, no retrieval record or retrieval date. `4acdb1a8` has a reviewer-D retrieval record, so it carries only the first two. |
| **D8** (per-row limitations) | **Discharged for the rows in the addendum:** `4acdb1a8` (S-REVD-002 identity mismatch; no chain inference), `0e4b8e47` (S.R.O. 61 on printed p.217; both print 1990), `31fedb68` (historical wording only; r.194 conflict stays open), and the D2 uploader finding for `138c1da0` and `2bdab5b7`. `f1e69a74`, `b1deca27` and `48f52219` are not v1 addendum entries, so their D8 notes do not apply here. **Corrected, not applied:** the D8 note that `682afce5` is "absent from later Government NOTE lists" is contradicted by the held Gazettes (see below). |
| **C6-01 F-02** (affirmative-state L3 rule, P-A) | Owner rule option. Not decidable by an agent. Unchanged. |
| **C6-01 F-10** (legacy external image rows without a result field, P-B) | Owner rule option. The new checks carry a `result` field, so under **B3** the 21 Gazette entries are now covered. Under **B2** the 7 anchor-creating court entries still need a CONFIRMED check, and those files are not available here. **Blocked.** |
| **C6-01 F-17** (URL normalisation, P-C) | Owner rule option. Unchanged. |

## What the checks found beyond a plain match

- `4acdb1a8`: the held file is the 05-01-1963 r.188(e) declaration. The check confirms that instrument only; it does not resolve whether the "S.R.O. 34 dated 5-6-1963" in later notes is the same instrument.
- `0e4b8e47`: S.R.O. 44 is on printed p.214 and S.R.O. 61 on printed p.217. Both short titles print 1990 although both are dated February 1991.
- `5126efa2`: the short title prints a blank ordinal.
- `cce0d06e`: the running head year on p.282 prints poorly; the masthead year 1964 is clear.
- `2bdab5b7`: identity confirmed; it stays non-primary (derivative re-render, review D3).

A CONFIRMED identity check is not authentication, signature verification or legal validity.

## Correction to review D8 (`682afce5`)

Review D8 (in `C5_PROVENANCE_PROPOSAL_REVIEW_2026-12-09.md`) says S.R.O. 116 of 1965 is absent from later Government NOTE lists. The independent check of these images found the opposite. "SRO 116 dated 27 March 1965" is printed in the NOTE lists of the held Gazettes of:

- 1982 (p.413)
- 1985 (pp.60, 97, 531)
- 1987 (pp.197, 367)
- 1988 (p.617)
- 1989 (p.736)
- 1991 (pp.214, 217, 614)

The note may have been meant for the 1993 or 2003 Government notes only. That is unverified, so no D8 limitation is applied to `682afce5`. This record corrects review D8 for that row; the review record itself is not edited.

## Independent check

A separate agent re-read all the images, re-hashed them and re-ran `--check`. It found no field discrepancy in the 21 checks. It confirmed:

- only appended changes in two columns;
- D4 on exactly 15 entries;
- the "not discharged" limitation on exactly the 10 blocked entries;
- no paths, user names or e-mail addresses.

It raised two points, both resolved:

1. The `682afce5` correction above.
2. The `0e4b8e47` Section on p.214 was hard to read at 85 dpi. It was re-rendered at 200 dpi (`hdr_p2`) and reads "Part II-Sec. 4".

It did not re-hash the held bytes. This session did that, using `--cas`.

## Blocked: 10 entries not checkable in this session

These files are held only on the Hugging Face corpus. This session has no network, so the bytes could not be fetched:

- 9 court copies: `ed7cf31f`, `eb442080`, `3b753548`, `3056712c`, `6b495f14`, `970b9680`, `3c50cdb7`, `4f7ea3a4`, `10e1954f`.
- ER 2023: `29f6fa2c`.

Each of these now carries a limitation that D6/F-10 is not discharged for it. To finish: fetch them at HF revision `5524c3d9…`, re-hash, and add checks C6V1PIC-22 onwards in a later additive run. Alternatively, the owner may choose a rule option that does not need them, or withdraw those entries from v1.

## Remaining steps (unchanged)

1. Owner re-confirms the r1 draft by its sha256, or chooses how to handle the 10 blocked entries.
2. Independent review R-v0001.
3. The owner writes D-v0001 and handles the PR and merge.
4. BIND.
5. C4 r4.
