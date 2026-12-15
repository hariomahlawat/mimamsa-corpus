# C6-01 v1 addendum: identity checks for the 10 HF-held entries (r2, 2026-12-09)

**Status:** additive working record. It is not a ledger, review or decision record, and it is not effective. v1, r1 and their records are not edited. AUTH-LEDGER stays v0. No legal approval is given or implied. The owner's rule options F-02, F-10 and F-17 are not touched.

This record continues `C6_V1_CONDITIONS_DISCHARGE_2026-12-09.md`, which left 10 entries blocked because their bytes are held only on the Hugging Face corpus.

## Byte source

- The bytes were fetched read-only from the project's HF corpus dataset at revision `5524c3d99b6a069249012fecea75093b875a22c7`, then re-hashed. All 10 equal their entry keys.
- Nine came from `legal_knowledge/preservation/c5_working_store/<xx>/<sha256>/…`. Navjot (`3b753548`) came from `legal_knowledge/judgment_originals/sci/historical/v3.3/navjot_sandhu_2005.pdf`.
- Each check row records the exact HF path and byte count.
- The copy register's held_path for these copies is a `downloads/…` path, which is not an HF path. The HF file was therefore found by file name, and identity rests on the sha256 match. Each entry's limitations say so.

## Outputs

| File | What it is |
|---|---|
| `C6_V1_IDENTITY_CHECKS_HF_2026-12-09.csv` | Checks C6V1PIC-22 to -31, all CONFIRMED |
| `C6_V1_ADDENDUM_R2_DRAFT_2026-12-09.csv` | Built from v1, not from r1. It differs from v1 only by appended text in `identity_refs` and `limitations`. The 22 local entries are identical to r1. For the 10, the r1 "not discharged" limitation is replaced by the CONFIRMED check and the byte-source limitation. sha256 **`baa6c29b1a2d146d6cee8ac2986459bbd086ac2f31be85e555db4661bc911120`** |
| `c4_referral_tools/c6_v1_discharge_hf.py` | Builds both files and validates r2 with the C6-01 builder (0 invalid). `--check` rebuilds and compares |

## Method

The method and standard are the same as for the 21 Gazette checks:

1. Re-hash the held file to the entry key.
2. Render the pages with poppler.
3. Read the identity fields from the images and match them to the entry's `document_identity`.

For court copies, the fields are the court, the case number, the parties, and the judgment date as printed (on the three JUDIS prints, the p.1 "Date of Judgment" field; on the other SCI copies, the dated signature block). For ER 2023, they are the letter number, the date, the issuing Department and the Appendix-I heading.

## Results

| Check | Entry | Observed | Result |
|---|---|---|---|
| 22 | `ed7cf31f` | Ranjit Thakur v UoI; JUDIS print, date of judgment 15/10/1987 | CONFIRMED |
| 23 | `eb442080` | S.N. Mukherjee v UoI; JUDIS print, date of judgment 28/08/1990 | CONFIRMED |
| 24 | `3b753548` | State (NCT of Delhi) v Navjot Sandhu; Appeal (crl.) 373-375/2004; JUDIS print, 04/08/2005 | CONFIRMED |
| 25 | `3056712c` | Dharamvir Singh v UoI; C.A. 4949/2013; signed 2 July 2013 | CONFIRMED |
| 26 | `970b9680` | UoI v Rajbir Singh; C.A. 2904/2011; signed 13 February 2015 | CONFIRMED |
| 27 | `6b495f14` | Same judgment as row 26, as a plain-text rendition with the record of proceedings dated 13/02/2015; stays non-primary | CONFIRMED |
| 28 | `3c50cdb7` | Ex Cfn Narsingh Yadav v UoI; C.A. 7672/2019; signed 3 October 2019 | CONFIRMED |
| 29 | `4f7ea3a4` | UoI v Sgt Girish Kumar; 2026 INSC 149; C.A. 6820-6824/2018; signed 12 February 2026 | CONFIRMED |
| 30 | `10e1954f` | UoI v Balakrishnan Mullikote (Ex Hav); 2026 INSC 286, marked CORRECTED; signed 24 March 2026 | CONFIRMED |
| 31 | `29f6fa2c` | MoD/DESW F.No. 16(3)/2023/D(Pen/Pol)/Vol-II dated 21.09.2023; Appendix-I heading cites the same letter; stays non-primary | CONFIRMED |

**Notes:**
- The JUDIS numbers (8566, 7439, 40493) are not printed in the page images; they rest on the file names and registers.
- Three copies print a "Signature Not Verified" stamp. A CONFIRMED identity check is not signature verification, authentication or legal validity.
- The judges' names were seen in the images but are not recorded, because the entries' identities do not use them.

## Independent check

A separate agent re-read all 23 cited images, re-hashed the PDFs and images, checked the byte sources against the fetch record and re-ran both builders. It found no substantive discrepancy. Its four wording points were corrected before commit: "Defense" as printed on the ER 2023 letter; the full Girish appellant description; Navjot's case number as printed ("Appeal (crl.)"); and the Method wording for JUDIS prints. None changes a result or the r2 sha256.

## Effect on the owner's conditions

- D6 now has a CONFIRMED check with a result field for all 32 v1 entries: 21 + 10 new, plus `be619533`'s earlier C6-PIC-01/02.
- F-10 under option B2 needed CONFIRMED checks for the 7 anchor-creating court entries. Those checks now exist. Choosing B2 or B3 is still the owner's decision.

**Remaining:**
1. The owner re-confirms r2 by its sha256.
2. Independent review R-v0001.
3. The owner writes D-v0001 and handles the PR and merge.
4. BIND.
5. C4 r4.
