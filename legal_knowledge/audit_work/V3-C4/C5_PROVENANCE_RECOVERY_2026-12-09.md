# Provenance recovery for the 31 undocumented C5 copies (proposal, 2026-12-09)

**Status: PROPOSAL ONLY. Nothing here is in effect.**

- No register is edited. CALIBRATION-02, SOURCE-LIBRARY-C5, AUTH-LEDGER and the C4 r1, r2 and r3 registers are unchanged.
- No copy is promoted.
- No download was made.
- The C4 classification is **not** changed. The 31 copies still clear nothing.

The method follows work package C6-01 (`SOURCE-LIBRARY-C5/reports/C6_WORK_PACKAGES.md`):
- source-specific evidence only;
- never a reconstructed acquisition history;
- the output is a proposal CSV with the CALIBRATION-02 `source_authentication_register.csv` columns;
- it is gated on independent review, then a reviewed addendum, never an in-place edit.

| Item | Location |
|---|---|
| Proposal | `C5_PROVENANCE_RECOVERY_PROPOSAL_2026-12-09.csv` (31 rows; the CALIBRATION-02 columns plus proposal columns) |
| Tool | `c4_referral_tools/c5_provenance_proposal.py` (read-only over committed registers; re-hashes the held bytes from the local content-addressed store) |

## 1. Population

The rows of `SOURCE-LIBRARY-C5/registers/source_copy_register.csv` with `copy_evidence_class = PROVENANCE_UNDOCUMENTED_COPY` that are PDFs held in local custody: **31 copies**. These are the "31 undocumented C5 copies" the C4 records excluded.

The other 23 undocumented rows (54 − 31) were not examined: Word files, judgments, or copies not in local custody. C6-01's own wider scope of 34 items includes the SC judgments; that remains open.

**Why they were undocumented.** The C5 build set `acquisition_provenance = NOT_DOCUMENTED` whenever a copy had no row in the CALIBRATION-02 authentication register. Source-specific evidence nevertheless exists in git for every one of the 31.

## 2. Evidence found (all 31: held bytes re-hashed, sha256 equal)

| Group | Copies | Retrieval evidence | Checksum corroboration | Identity page-image check | Proposed state | Proposed class |
|---|---|---|---|---|---|---|
| G1 archive.org Gazette facsimiles (Army Rules amendment, corrigendum and r.188(e) Gazettes, 1961–2022) | 21 | R23-VERIFY-01 retrieval records (S-REVD-*) and/or ACQ-02 acquisition rows with archive.org size and md5 checks | **md5 equals archive.org metadata, 21/21** | yes, 21/21 (ACQ-02, R23-VERIFY-01, ARMY-RULES-CHAIN-01, WS-A) | PROPOSED_PROVENANCE_DOCUMENTED | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE: the same basis as the four archive.org rows already in CALIBRATION-02 |
| G2 India Code Gazette scans (Act 37/1992 Gazette `a5943b72`; Tribunals Reforms Act 2026 Gazette `be619533`) | 2 | PILOT-01 retrieval records with an India Code bitstream locator and sha256 | none available | **none** | PROPOSED_..._IDENTITY_CHECK_PENDING | PRIMARY_GAZETTE_GOVERNMENT_HOSTED_SCAN (as for `f11d443e`), only after the masthead is read on a page image |
| G3 India Code enactment texts (Act 37/1992 text copy `f1e69a74`; Act 19/1955 `b1deca27`) | 2 | PILOT-01 retrieval records | none available | **none** | PROPOSED_..._IDENTITY_CHECK_PENDING | OFFICIAL_HOST_ENACTMENT_TEXT_NOT_GAZETTE (not primary) |
| G4 India Code consolidated compilations (Army Act, Army Rules, AFT Act EN/HI, BNSS, BSA) | 6 | PILOT-01 retrieval records (1 to 39 per copy) | none available | Army Act and Army Rules yes; the other 4 none | DOCUMENTED (2) / IDENTITY_CHECK_PENDING (4) | OFFICIAL_CONSOLIDATED_COMPILATION_NOT_PRIMARY |

**No copy is NO_RECOVERABLE_PROVENANCE.** No conflicting locators were found for any copy. The Isaac-type contested-provenance pattern does not occur.

**Limitations:**
- G2, G3 and G4 retrieval records were reported by the agents that made them. No network log is held for them.
- G1 is stronger because each file's md5 is independently equal to archive.org's metadata.
- Documenting a G4 compilation's provenance does not make it a primary instrument. Its India Code NOTES remain under rule N1 (`INDIACODE_EDITORIAL_NOTES_BASIS_PENDING`).

**AUTH-LEDGER cross-reference (not modified):** 20 of the 21 G1 copies (all but `2bdab5b7`, S.R.O. 6(E) of 2022) already have tranche-1 (T1-GAZETTE) assessments with `rule1 = PASS` and `proposed_class = PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE`. Those are pending owner decisions. This proposal is consistent with them and does not substitute for them. AUTH-LEDGER stays at v0.

## 3. What acceptance would change for C4 (measured; not applied)

The 401 R4 runs were aligned against the 31 copies' text layers (NOTES stripped; private, no wording). Results:

- **Only two copies clear anything.** Both are G1 Gazettes:
  - `31fedb68`, S.R.O. 332 of 26-09-1989 (archive.org `in.gazette.central.w.1989-12-02.25809`): Army Rules **r.194**, **15 runs**, each ≥ 0.90.
  - `be7fefc9`, S.R.O. 215 of 17-06-1965 (archive.org `in.gazette.central.w.1965-07-03.79361`): Army Rules **r.192**, **6 runs**, each ≥ 0.90.

  These are exactly the 21 runs the r2 record (§3) said need no acquisition.
- No other of the 385 remaining R4 runs reaches 0.90 against any of the 31 copies.

A what-if re-run of `c4_classify_r3.py` (scratch output only), treating those two copies as verified sources, gives:

| Unit | r3 (committed) | if `31fedb68` and `be7fefc9` are accepted |
|---|---|---|
| 12-word matches (941): VERIFIED / UNRESOLVED / MANUAL_DERIVED | 505 / 358 / 78 | **525 / 338** / 78 |
| runs: VERIFIED / UNRESOLVED / MANUAL_DERIVED | 750 / 532 / 82 | **771 / 511** / 82 |
| rows (159): VERIFIED / UNRESOLVED / MANUAL_DERIVED | 51 / 94 / 14 | **64 / 81** / 14 |
| V3 rows (23) | 15 / 8 | 15 / 8 |
| R4 runs | 385 | 364 |

The same check with the committed inputs reproduces r3 exactly, which validates the what-if.

## 4. Decisions needed (none taken)

1. **Independent review** of the proposal CSV. Then the owner decides whether to record a reviewed addendum to the CALIBRATION-02 register for:
   - the 23 PROPOSE_PROVENANCE_DOCUMENTED rows (21 G1, plus the Army Act and Army Rules compilations as non-primary);
   - at minimum the two rows that matter to C4, `31fedb68` and `be7fefc9`.
2. **Page-image identity checks** for the 8 IDENTITY_CHECK_PENDING rows, from held bytes only. This needs no download.
3. **After an addendum exists:** an additive C4 r4 classification that adds the two Gazettes to the named verified sources. The numbers in §3 show the expected effect. Until then, the C4 exclusion of the 31 copies stands.
