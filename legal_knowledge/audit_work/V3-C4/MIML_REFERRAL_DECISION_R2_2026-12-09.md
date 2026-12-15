# C4 decision record, revision 2: India Code editorial NOTES, reconciliation, acquisition targets (2026-12-09)

This record **adds to** `MIML_REFERRAL_DECISION_2026-12-09.md` and the r1 register `C4_REFERRAL_REGISTER_eb33cf5b_CLASSIFIED.csv`
(commit `408f507a`). Both stay unchanged. It holds paths, line numbers, counts, hash prefixes, locators and instrument titles only.
No Manual wording, no fingerprint or index material, and no copy of corrected content appears here.

## 1. Owner decision 2: India Code editorial NOTES

> "Do not automatically classify India Code editorial notes as unrestricted public statutory wording. Establish their provenance
> and permitted-reuse basis separately. Until established, retain affected matches as unresolved."

**NOTES detection** (`c4_referral_tools/c4_notes_lib.py`). A NOTES block in an India Code held text:
- starts at a `NOTES` heading;
- continues through notes numbered 1, 2, 3, …;
- ends at a line numbered out of that sequence (the next rule), an all-caps heading, or another `NOTES` heading.

NOTES blocks were found in three held India Code statutory texts:

| Held text | NOTES lines |
|---|---|
| Army Rules 1954 | 4,263 of 9,129 |
| Regulations for the Navy Part II | 205 |
| Regulations for the Navy Part III | 13 |

All three are treated alike. (Two held judgments contain a "NOTES" line; they are judgment text and were not altered.)

**Rule N1.** A run becomes UNRESOLVED with reason `INDIACODE_EDITORIAL_NOTES_BASIS_PENDING` if either test holds:
- **(a)** it was R1, and it falls below 0.90 alignment once the NOTES blocks are removed from the public side (22 runs);
- **(b)** it sits in a Manual NOTES block and was verified against the India Code Army Rules text: the 72-run set reported on
  `408f507a`.

The union is **88 runs in 20 files**; 6 runs meet both tests. Note that 66 of the 72 test-(b) runs still align at 0.90 or more
with India Code text *outside* NOTES blocks. They are nevertheless held UNRESOLVED, as the owner directed, until the NOTES basis is
established.

N1 takes precedence over every other rule, so a NOTES-affected run is never counted as manual-derived or verified.

**Revised register:** `C4_REFERRAL_REGISTER_eb33cf5b_CLASSIFIED_r2.csv`. It adds the columns `reason_codes`,
`classification_revision` and `previous_category_r1`. Rows that changed say so in `reuse_basis`, with the affected lines.

### 1.1 NOTES-hidden matches, outside the 941 (rule N2)

The 2026-12-09 fingerprint index subtracted every 12-word sequence that also appears in the public set, **including the India Code
NOTES**. So Manual sequences whose *only* public occurrence is those NOTES never reached the 941.

Recomputed privately (`c4_notes_hidden.py`; the extra fingerprint set stays in the private store):
- 25,851 Manual 12-grams occur in NOTES and are absent from the index;
- 24,971 of them occur nowhere else in the public set.

At `eb33cf5b` they produce **585 twelve-word matches in 160 files**:

| Group | Files | Matches |
|---|---|---|
| under a V3 folder | 141 | 537 (almost all V3-C1 Army Rules section records built from the India Code text) |
| in the referral register | 24 | |
| new to the referral | 136 | |

They are listed in `C4_INDIACODE_NOTES_EXPOSURE_eb33cf5b.csv`, all UNRESOLVED with reason `INDIACODE_EDITORIAL_NOTES_BASIS_PENDING`.
**This population is additional to the 941.** It is not merged into the reconciliation counts below.

## 2. Owner decision 4: reconciliation

### 2.1 Population

| Measure | Count | Note |
|---|---|---|
| register rows | 159 | one row per unique path; 159 unique paths, so no file has two rows |
| rows with 12-word matches | **93** | the original referral population (941 matches) |
| rows with strict 9-gram runs only | 66 | added because they are in the strict gate's SHORT class; they have no 12-word match. 4 of them entered with the 2026-12-09 restricted-item correction (155 rows became 159) |
| 12-word matches | 941 | every one assigned to a run and a class (using the scanner's rule: one match per hit whose start line differs from the previous hit's) |
| C4 runs | 1,364 | 1,266 twelve-word runs (93 files) and 98 nine-gram runs (66 files) |

The two populations differ because of rows per file, not region. Each file has exactly one row. The 66 extra rows are files with only
9-gram (strict-index) residue.

### 2.2 Counts before (r1, `408f507a`) and after (r2) decision 2

| Unit | Class | r1 | r2 |
|---|---|---|---|
| 12-word matches (941) | VERIFIED | 560 | **489** |
| | UNRESOLVED | 303 | **374** |
| | MANUAL_DERIVED | 78 | 78 |
| runs (1,364) | VERIFIED (R1) | 822 | **734** |
| | UNRESOLVED | 460 (R4 401, R3 53, R2s 6) | **548** (R4 401, N1 88, R3 53, R2s 6) |
| | MANUAL_DERIVED (R2) | 82 | 82 |
| files: rows with 12-word matches (93) | VERIFIED | 47 | **37** |
| | UNRESOLVED | 32 | **42** |
| | MANUAL_DERIVED | 14 | 14 |
| files: all rows (159) | VERIFIED | 60 | **50** |
| | UNRESOLVED | 85 | **95** |
| | MANUAL_DERIVED | 14 | 14 |
| | LEGITIMATE_QUOTATION | 0 | 0 |
| V3 rows (23) | VERIFIED | 20 | **15** |
| | UNRESOLVED | 3 | **8** |
| | MANUAL_DERIVED | 0 | 0 |

**Rows moving from VERIFIED to UNRESOLVED (10):**
- V3: `V3-C1/records/rules-army-rules-1954/` `r15`, `r16a`, `r44`, `r48`, `r187`;
- C12: `statutory_citations/outputs/PRIORITY_VERIFICATION.csv` and `statutory_citations/tools/page_evidence_c12.csv`;
- C13-A4: `outputs/VERIFICATION_CHANGED_ITEMS_C13.csv` and `inputs/page_evidence_c13.csv`;
- `PILOT-01/findings/procedure-auditor.json`.

The other 10 N1-affected files were already UNRESOLVED.

The 14 MANUAL_DERIVED files are those corrected on `claude/v3-c4-miml-remediation`. Decision 2 does not change that set: no R2
run was R1 before.

## 3. Owner decision 3: acquisition targets for the 401 R4 runs

The list is `C4_ACQUISITION_TARGETS_R4_2026-12-09.csv`: 29 targets covering all 401 runs. It gives titles, years, probable sources,
run counts, files affected and Manual locators only. The instrument was identified from Manual headings, appendix numbers, provision
numbers and footnote citations. Only identifiers were extracted (`c4_targets.py`, `c4_targets_aggregate.py`).

| Acquirability | Targets | Runs |
|---|---|---|
| ACQUIRABLE | 24 | 357 |
| IDENTIFY_FIRST: the instrument behind the run is not machine-identified, so a reviewer must look it up by locator before acquisition | 4 | 43 |
| HELD_FOOTNOTE_IS_EDITORIAL: Act 37 of 1992 is already held, and the footnote wording is Manual editorial | 1 | 1 |
| NOT_ACQUIRABLE: no target points to a restricted manual or internal instrument, and none matches `config/restricted_material.json` | 0 | 0 |

**Largest targets:**

| Target | Runs |
|---|---|
| Army Rules 1954 appendix forms as amended after 1954: Appendix III / IV / V / II / I | 103 / 75 / 30 / 21 / 4 (233 together) |
| Army and Air Force (Disposal of Private Property) Rules 1953 | 24 |
| Indian Tolls (Army and Air Force) Act 1901 | 17 |
| Indian Soldiers (Litigation) Act 1925 | 16 |
| Army Rules r.194 | 15 |
| notifications modifying the Army Rules | 12 |
| Army Rules amendment notifications cited in footnotes | 12 |
| Indian Soldiers (Litigation) Rules 1938 | 9 |

**21 runs need no acquisition:** Army Rules r.194 (15) and r.192 (6) already overlap the existing C5
`PROVENANCE_UNDOCUMENTED_COPY` items. Establishing those copies' provenance would resolve them.

**Limits:**
- The split between Army Act and Army Rules within `MML 2.pdf` is inferred from page ranges: before p.124 is taken as the Army Act,
  and pp.124–231 as the Army Rules.
- Provision numbers are the nearest preceding provision heading.
- One title is only partly captured (T17, "… Rifles Act, 1941").

All of these are for the acquirer to confirm.

## 4. Tools (`c4_referral_tools/`; all run locally against the private store)

| Tool | Purpose |
|---|---|
| `c4_notes_lib.py` | India Code NOTES detection |
| `c4_fuzzy.py` | `C4_STRIP_NOTES=1`, `C4_OUT_NAME=runs3_nonotes.json`: re-alignment without NOTES |
| `c4_classify_r2.py` | revised register and reconciliation counts |
| `c4_notes_hidden.py` | the NOTES-hidden population |
| `c4_targets.py`, `c4_targets_aggregate.py` | acquisition targets (the second one reproduces the committed CSV byte for byte) |
