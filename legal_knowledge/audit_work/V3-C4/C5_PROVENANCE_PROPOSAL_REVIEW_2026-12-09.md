# Independent review of the C5 provenance recovery proposal (r1 `d8a50427`, r2 `80234fa0`), 2026-12-09

This is a review record. It is not a sign-off and not a legal approval. It edits no register; AUTH-LEDGER stays at v0.

The review used two independent agents. Neither was given the proposer's conclusions, and neither had network access.

| Reviewer | Method |
|---|---|
| Deterministic validator (`database-validator`) | Re-hashed all 31 held files. Recomputed md5 against every archive.org md5 recorded in git. Checked that every cited record exists and carries this sha256. Searched git for contradicting records (shas, archive identifiers and bitstream UUIDs; 4,346 lines). Checked the population. Reproduced the CSV. |
| Red-team evidence reviewer (`independent-reviewer`) | Read the evidence policy, the CALIBRATION-02 precedent, C6-01 and AUTH-LEDGER T1. Read all 9 page images and spot-checked the G1 image-check records. |

The proposer then re-checked the reviewers' decisive claims against the files (§3).

## 1. Verdict

**The r1 and r2 proposals are WITHDRAWN as register-addendum inputs. They are superseded by the existing reviewed package `C6-01-PROVENANCE/`.**

That package was last committed at `088b1275`, with a Fable 5.2 re-review verdict of "ACCEPT WITH CONDITIONS". It already proposes 22 of the 31 copies, and it is already in addendum form (`addendum/authentication_addendum_v1_draft.csv`). The C5 proposal neither cited nor reconciled it, and it silently reversed C6-01's class for two rows. No register decision should rest on r1 or r2. The r1 and r2 files stay in git as history; nothing is deleted.

**What survives as candidate input to the C6-01 owner** (for it to adopt or reject):
- The eight identity page-image checks `C5_IDENTITY_PAGE_CHECKS_2026-12-09.csv`, with the observations corrected in §4.
- Provenance evidence for the 9 copies outside C6-01's 22. All 9 are India Code texts: `a5943b72`, `f1e69a74`, `b1deca27`, `665863d1`, `48f57c81`, `e47a4265`, `48f52219`, `572c7988` and `554b2b4a`. Their proposed classes must be re-derived under C6-01's method and conditions, not taken from r2.
- The C4 measurement (r1 record §3). It is unaffected: both copies that clear C4 runs, `31fedb68` (S.R.O. 332/1989) and `be7fefc9` (S.R.O. 215/1965), are in the C6-01 v1 draft addendum as PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE. **A future C4 r4 must cite the C6-01 addendum entries `C6-ADD-v1-31fedb68` and `C6-ADD-v1-be7fefc9` once the owner approves them, not this proposal.**

## 2. What passed

- **Reproducibility:** the tool output is byte-identical to the committed r2 CSV.
- **Integrity:**
  - sha256 equal for 31/31.
  - md5 equal to every archive.org md5 recorded in git for all 21 G1 rows. These are ACQ-02, WS-A and the ACQ-01 snapshot. The ACQ-01 snapshot was not used by the tool.
  - No md5 mismatch anywhere.
- **References:** every cited retrieval record and image-check record exists and carries the sha256, except D5.
- **Population:** exactly 31 of the 54 PROVENANCE_UNDOCUMENTED_COPY rows are PDFs in the content-addressed store. The other 23 are not in that store.
- **Images:** the red-team reviewer independently confirmed what the 8 C5PIC images show, including the regrouping of `b1deca27` as an updated India Code text.

## 3. Defects (each verified by the proposer against the cited file)

| # | Row(s) | Defect | Evidence |
|---|---|---|---|
| D0 | all | The reviewed C6-01 package was ignored. The record's §1 statement that C6-01's wider scope "remains open" is inaccurate. The tool also skips `C6-01-PROVENANCE/inputs/page_image_checks_c6.csv` (C6-PIC-01/02, CONFIRMED for `be619533`). | `C6-01-PROVENANCE/registers/source_authentication_proposals.csv` (32 rows); `addendum/authentication_addendum_v1_draft.csv` |
| D1 | `a5943b72` | The record's statement "no conflicting locators" is wrong. The same India Code bitstream `7a05a1f5…` is recorded with sha `f11d443e…`. The copies differ by 122 bytes in the PDF trailer /ID. The C5 register states "Page-equivalent is NOT provenance-equivalent". The row must link to `f11d443e` and state this. | `PILOT-01/sources/statutory-auditor.json#S-STAT-008`; `SOURCE-LIBRARY-C5/registers/source_copy_register.csv`; `AUTH-LEDGER/RULE_DECISION_PACK.md` |
| D2 | `138c1da0`, `2bdab5b7` | The carrier was hardcoded as "archive.org / Public.Resource.Org". The archive.org uploader field names an Indian Kanoon account (a commercial legal publisher; see the ACQ-01 metadata snapshot), with collection JaiGyan. So the "same basis as the CALIBRATION-02 archive.org rows" claim is false for these two; those precedent rows were Public.Resource.Org uploads. | `R23-VERIFY-01/sources/independent-reviewer-D.json` S-REVD-009/010; `ACQ-01/archive_org_metadata_snapshot.json` |
| D3 | `2bdab5b7`, `be619533` | r2 proposed primary classes. C6-01 and AUTH-LEDGER class both NON_PRIMARY_OFFICIAL_PUBLICATION_COPY under rule F-04:<br>• `2bdab5b7`: archive.org marks the file `source: derivative`, and it has no signature.<br>• `be619533`: the signature byte range does not cover the whole file, and the file was rewritten by iTextSharp. It is also born-digital, so "SCAN" was wrong.<br>The conflict was not flagged. | `C6-01-PROVENANCE/registers/source_authentication_proposals.csv`; `C6-01-PROVENANCE/reports/TRA2026_CLASS_COMPARISON.md`; `AUTH-LEDGER/evidence/copy_structure.csv` |
| D4 | 15 ACQ-02-only G1 rows | No record names the archive.org uploader, so the Public.Resource.Org attribution is unverified. These rows have integrity checks but no retrieval record or date (T1 F-T1-4). ACQ-02 also states its scratchpad bytes are not the evidence of record, a limitation that r2 dropped. | `ACQ-02/README.md`; `AUTH-LEDGER/tranches/T1-GAZETTE/TRANCHE1_FINDINGS.md` |
| D5 | `31fedb68` | The cited R23 PIC-12 binds to this file only through the archive identifier (its sha column points to another file). The other two cited checks, ARMY-RULES-CHAIN-01 PIC-39 and WSA-PIC-57, bind directly. | `R23-VERIFY-01/registers/page_image_checks.csv` |
| D6 | many G1 | **Identity matching was too loose.** The tool counted any check record that mentioned the sha or archive identifier, but many legacy checks transcribe provision text, not the masthead or S.R.O. line. The open owner decision on legacy checks without a result field (RULE_DECISION_PACK, options B2/B3) was not mentioned. | `AUTH-LEDGER/RULE_DECISION_PACK.md` |
| D7 | G3/G4 | New classes (OFFICIAL_HOST_ENACTMENT_TEXT_NOT_GAZETTE, OFFICIAL_CONSOLIDATED_COMPILATION_NOT_PRIMARY) have no precedent in any register. C6-01 excludes compilations from scope, and the proposal called itself the "C6-01 method" without stating this deviation. | `SOURCE-LIBRARY-C5/reports/C6_WORK_PACKAGES.md` |
| D8 | per-row notes | Missing limitations:<br>• `f1e69a74`: India Code lists it as "Rep., Act 30 of 2001" (S-STAT-009); its identity string wrongly calls it a Gazette.<br>• `b1deca27`: "Rep., Act 4 of 2018" (S-STAT-010).<br>• `4acdb1a8`: S-REVD-002 records an identity mismatch (DOCUMENTED_UNCERTAINTY), so no amendment-chain inference may rest on it.<br>• `0e4b8e47`: S.R.O. 61 is on printed p.217; both instruments print the year 1990.<br>• `682afce5`: absent from later Government NOTE lists.<br>• `48f52219`: Army Rules compilation conflicts with the Gazette (r.23(3), r.194). | named source records |

## 4. Corrections to the identity-check observations (`C5_IDENTITY_PAGE_CHECKS_2026-12-09.csv`)

The check file is not rewritten. These corrections apply to it:

- **C5PIC-06 (`48f57c81`):** the observation is right (Hindi text, Act 55 of 2007, [25 December 2007], no "As on" date). The group "consolidated compilation" is **not supported**. Read it as an official-host Hindi text whose authoritative-text status is unverified (S-REVA-015 describes a Word-typeset file).
- **C5PIC-02 (`be619533`):** the observation is right. The earlier r2 class is withdrawn; see D3.
- **C5PIC-01 (`a5943b72`):** the observation is right. Add the D1 relation to `f11d443e`.

## 5. Corrections to the earlier records

Additive; the earlier text is not rewritten.

- `C5_PROVENANCE_RECOVERY_2026-12-09.md` §1: "C6-01's own wider scope … remains open" is wrong. C6-01 is a reviewed package covering 22 of these copies, plus 4 more in its unresolved register.
- `C5_PROVENANCE_RECOVERY_2026-12-09.md` §2: "No conflicting locators were found" is wrong for `a5943b72` (D1). "Same basis as the four CALIBRATION-02 rows" is wrong for `138c1da0` and `2bdab5b7` (D2).
- The commit message of `d8a50427` repeats the r1 claims. It is superseded by this record and is not rewritten.

## 6. Next steps (owner decisions; none taken)

1. Decide the C6-01 v1 draft addendum as it stands, with C6-01's own conditions plus D4, D6 and D8 as additional conditions. This addendum already includes `31fedb68` and `be7fefc9`.
2. Optionally have the C6-01 owner consider the 9 India Code copies outside its scope, using the C5PIC checks as input. Compilations stay non-primary.
3. After approval, an additive C4 r4 that cites the C6-01 addendum entries. The expected effect is unchanged: the r1 record §3 projects matches VERIFIED 505→525 and rows 51/94→64/81.

**Correlation limitation:** both reviewers and the proposer read the same agent-produced records. No human-confirmed evidence exists, so errors shared across those records cannot be ruled out.
