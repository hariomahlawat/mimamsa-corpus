# C4 decision record, revision 3: re-derivation after the R4 targeted acquisition (2026-12-09)

**Additive** over r2 (`4546814b`) and the acquisition record `7648b444` (`ACQUISITION_R4/`). The r1 and r2 registers are unchanged.
The new register is `C4_REFERRAL_REGISTER_eb33cf5b_CLASSIFIED_r3.csv`: it adds `previous_category_r2` and the reason code
`R1A_ACQUIRED_OFFICIAL_TEXT`.

This file holds counts, paths, hash prefixes, locators and instrument headings only. No Manual wording appears.

The public comparison set and the private indexes were **not** changed or rebuilt. The acquired texts were used only as *named*
alignment sources for the 401 R4 runs.

## 1. Method

- The 12 acquired PDFs (`FILES_R4.csv`, re-hashed by the acquirer) were read read-only from the held acquisition store.
- Their existing text layers were extracted to a scratch folder with `pdftotext -layout`. No OCR was needed: all 12 have a text layer.
- India Code NOTES blocks were removed before alignment (`c4_notes_lib.py`), so rule N1 still applies.
- Each of the 401 R4 runs was aligned against the 12 texts, with the same token-coverage method and threshold as r1
  (`c4_fuzzy.py` with `C4_DOC_LIST`).
- **New rule R1A:** an R4 run aligning **≥ 0.90** with a named acquired official text becomes VERIFIED, naming that text.
  No other rule changes: no regional exemption, N1 unchanged, R2/R2s/R3 unchanged.
- **T10/T16 identity** (`c4_identity_check.py`): checked from locators. For every run that aligned with the India Code TA
  Rules compilation (D06), I compared the Manual heading the run sits under with the compilation heading at the aligned
  position.

  | Target | Runs | Manual heading | Compilation heading at the aligned position |
  |---|---|---|---|
  | T16 | 3 | "THE TERRITORIAL ARMY ACT RULES 1948" | SCHEDULE I of the document headed "APPENDIX II THE TERRITORIAL ARMY ACT RULES 1948" |
  | T10 | 12 | "MODIFICATION OF ARMY RULES" | SCHEDULE II-B, II-G, II-H and II-I, all under the compilation's own heading "MODIFICATION OF ARMY RULES" |

  All 15 runs correspond, so their identity is confirmed from locators and they are classified R1A.

  **Still open:** rule 1 of the compilation gives a short title naming amendment rules. That bears on what the compilation is
  as an instrument; it does not affect whether the wording is officially published. It is for the legal reviewer, and the
  register notes it.

## 2. Results for the 401 runs

| Target | Instrument | Acquisition status | Runs | r3 VERIFIED (R1A) | Best coverage of the rest |
|---|---|---|---|---|---|
| T10 | Modification of Army Rules (TA Rules Sch. II) | IDENTITY_UNVERIFIED → confirmed from locators | 12 | **12** | – |
| T16 | Territorial Army Act Rules 1948 | IDENTITY_UNVERIFIED → confirmed from locators | 3 | **3** | – |
| T07 | Indian Tolls (Army and Air Force) Act 1901 | OBTAINED (EN D02, HI D03) | 17 | **1** | 0.8 (1 run); others 0.3–0.6 |
| T05 | A&AF (Disposal of Private Property) Rules 1953 | OBTAINED (byte-identical to held) | 24 | 0 | max 0.59 |
| T08 | Indian Soldiers (Litigation) Act 1925 | OBTAINED (EN D04, HI D05) | 16 | 0 | max 0.55 |
| T24 | Army Act 1950 s.3 (amending Acts 19/1955, 13/1975) | OBTAINED | 1 | 0 | 0.44 |
| T25 | Indian Evidence Act 1872 | OBTAINED (byte-identical to held) | 1 | 0 | 0.0 |
| T28 | CrPC 1973 | OBTAINED (byte-identical to held) | 1 | 0 | 0.5 |
| 21 others | see `ACQUISITION_RECORD_R4.csv` | NOT_OBTAINED | 326 | 0 | – |
| **Total** | | | **401** | **16** | 385 remain R4 (UNRESOLVED) |

### 2.1 Why T05, T25 and T28 did not clear, although held copies were in the comparison set

The held copies **were** in the comparison set:
- `held_filtered/text/rules-the-army-and-air-force-disposal-of-private-property-rules-1953.txt`;
- the section records of `act-evidence-1872` and `act-crpc-1973`.

These runs were aligned against both the held texts and the byte-identical acquired copies. They reach at most 0.59 (T05), 0.0
(T25) and 0.5 (T28) against either. So their wording is **not** in those instruments as India Code publishes them. They did not
fail through any defect in the comparison set: the r2 target attribution, which used the nearest preceding Vol 3 heading, was too
coarse for them.

Private evidence (no wording read out):
- **T05:** for 11 of the 24 runs, the Manual text immediately before the run aligns ≥ 0.8 with the DPP Rules, but the run itself
  does not. The runs are probably in Manual parts that India Code's text lacks, such as forms or earlier wording.
- **T07 and T08:** for all 32 remaining runs, the surrounding Manual text also does not align. This is consistent with the Manual
  reproducing an earlier version, as enacted or before later adaptations and amendments, rather than the current India Code text.
- **No Manual NOTE heading** was found within 300 lines above any of these runs.

These are reviewer hypotheses, not findings. The runs stay UNRESOLVED (R4).

## 3. Counts, r2 → r3 (the 941-match population and the 159 rows)

| Unit | Class | r2 | r3 |
|---|---|---|---|
| 12-word matches (941) | VERIFIED | 489 | **505** |
| | UNRESOLVED | 374 | **358** |
| | MANUAL_DERIVED | 78 | 78 |
| runs (1,364) | VERIFIED (R1 734 + R1A) | 734 | **750** |
| | UNRESOLVED | 548 (R4 401, N1 88, R3 53, R2s 6) | **532** (R4 385, N1 88, R3 53, R2s 6) |
| | MANUAL_DERIVED | 82 | 82 |
| files with 12-word matches (93) | VERIFIED / UNRESOLVED / MANUAL_DERIVED | 37 / 42 / 14 | **38 / 41** / 14 |
| all rows (159) | VERIFIED / UNRESOLVED / MANUAL_DERIVED | 50 / 95 / 14 | **51 / 94** / 14 |
| V3 rows (23) | VERIFIED / UNRESOLVED | 15 / 8 | 15 / 8 |

- **R1A runs fall in 4 rows.** Only `C13-A1-OCR/inputs/TEXT_LAYER_USABLE_PAGES.jsonl` changes file category, from UNRESOLVED to
  VERIFIED. The other 3 still have other unresolved runs.
- **The NOTES-hidden population** (585 matches in 160 files, r2 §1.1) is not changed by this acquisition. It stays UNRESOLVED
  under `INDIACODE_EDITORIAL_NOTES_BASIS_PENDING`.

## 4. Proposals (not executed; each needs an owner decision)

1. **Add to the public comparison set, with their acquisition provenance:**
   - D02 (Indian Tolls Act 1901, English text);
   - D04 (Indian Soldiers (Litigation) Act 1925, English text);
   - D06 (TA Rules compilation, NOTES blocks excluded under rule N1, with the short-title caveat recorded).

   Then rebuild the fingerprints and the strict index. This would turn the 16 R1A runs into exact subtractions, and possibly a
   few near-matches. The Hindi texts (D03, D05) would add nothing for English matching.
2. **Version-specific acquisition.** For T05, T07 and T08, the evidence points to older versions: as enacted, or as the Manual
   reproduces them. Most of these sit, with the 1956–1974 Army Rules amendment Gazettes, on archive.org storage hosts or behind
   egazette form post-backs. Both routes need owner decisions; the acquirer has already noted this.
3. **Undocumented C5 copies.** Documenting their provenance still clears Army Rules r.194 and r.192 (21 runs) without
   acquisition (r2 §3).

## 5. Tools (`c4_referral_tools/`)

| Tool | Purpose |
|---|---|
| `c4_fuzzy.py` | new `C4_DOC_LIST` option: align against a named document list |
| `c4_identity_check.py` | the T10/T16 heading-correspondence check |
| `c4_classify_r3.py` | the r3 register and counts |
