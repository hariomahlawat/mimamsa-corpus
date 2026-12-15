# C4 decision record: classification of the MIML disclosure referral (2026-12-09)

**Owner direction (2026-12-09), relayed by the Stream A coordinating session:** "Assign C4 to classify all 941 residual fingerprint
matches across the 93 files. Prioritise the 22 V3 files."

This record and the classified register hold paths, line numbers, counts, hash prefixes and source labels only. No Manual wording
and no wording of any examined file appears here or in the register. All evidence that pairs text with text stays in the private
store (`<private store>/c4review/`, `<private store>/c4review_short/`). It was not printed, logged or sent anywhere.

## 1. Inputs

| Input | Identity |
|---|---|
| Referral register | `C4_REFERRAL_REGISTER_eb33cf5b.csv` (Stream A, `V3-STREAM-A/MIML_DISCLOSURE/`), sha256 `5d69b281b964…`, 159 rows |
| Per-match findings | `RESCAN_FINDINGS_eb33cf5b.jsonl`, sha256 `3f8468317e3d…` (941 matches in 93 files) |
| Strict gate result | `STRICT_DISCLOSURE_eb33cf5b.json`, sha256 `62699cc29bf5…` |
| Revision examined | `claude/v3-integration` at `eb33cf5b`, read from a read-only checkout |
| Private indexes | `fingerprints.json` sha256 `6067b552…` and `disclosure_index.json` sha256 `42867fa5…`: the 2026-12-09 rebuilds, with the restricted held text excluded |
| Verified public comparison set | the Stream A 2026-12-09 corrected set (held corpus at HF `f8a46dfa` without restricted items, the 9 acquired SC bodies, and the 4 C5 `DOCUMENTED_PRIMARY` copies) |

The 31 C5 `PROVENANCE_UNDOCUMENTED_COPY` items were **not** used to clear anything. Restricted-register material was not used.

## 2. Method (tools in `c4_referral_tools/`, all run locally)

1. **Re-derive every run** (`c4_evidence.py`).
   - For the 93 files with 12-word matches: maximal runs of consecutive keyed 12-word fingerprint hits. This gives 1,266 runs,
     covering all 941 matches.
   - For the 66 rows with no 12-word match: runs of the strict 9-gram index. This gives 98 runs.
2. **Find where each run sits in the Manual.** Each run is placed by rendition and page:
   - `PART_I_COMMENTARY` (MML Part I);
   - `NOTES_COMMENTARY` (under a "NOTE(S)" heading after a provision);
   - `REPRODUCED_LEGAL_TEXT` (provision text reproduced in Part II/III);
   - `APPENDIX_FORMS` (MML 2.pdf pp. 232–327);
   - `GENERAL_INDEX`;
   - `VOL3_REPRODUCED_OTHER_INSTRUMENT`;
   - `AMENDMENT_FOOTNOTE`;
   - `UNPLACED`.

   Where the typeset PDF and a .doc rendition both carry a run, the typeset PDF is used.
3. **Align against public text** (`c4_fuzzy.py`). Each run is aligned against every *named* verified public document, using
   word 4-gram seeding and then sequence matching. This tolerates OCR and typesetting differences, which are why exact 12-grams
   survive subtraction. The result is token coverage against the best single public document, and that document's name.
4. **Apply the rules** below. The file takes its most serious run category (MANUAL_DERIVED, then UNRESOLVED, then VERIFIED)
   (`c4_classify.py`).

## 3. Decision rules (cited in the register's `decision_ref` as `#R…`)

| Rule | Condition | Run category |
|---|---|---|
| **R1** | The run aligns with **≥ 0.90 token coverage** to a named verified public document. That document is named in `reuse_basis`. | VERIFIED_PUBLIC_STATUTORY_OR_JUDICIAL_WORDING |
| **R2** | The run is in Manual commentary (Part I or notes), is **12 or more words**, and aligns **< 0.60** with any verified public text. | MANUAL_DERIVED_REMOVE_OR_RESTRICT |
| **R2s** | Same as R2, but the run is under 12 words (strict 9-gram only). | UNRESOLVED_PROVENANCE: too short to attribute derivation deterministically; held open, **not cleared** |
| **R3** | Manual commentary with 0.60–0.90 alignment (partial correspondence with public text). | UNRESOLVED_PROVENANCE |
| **R4** | Statutory-type Manual location (reproduced provision, appendix form, Vol 3 instrument, amendment footnote, unplaced) without R1. | UNRESOLVED_PROVENANCE: statutory in nature, but no verified public copy of that wording is held |

`LEGITIMATE_QUOTATION_ESTABLISHED_REUSE_BASIS` was **not** assigned to any file. No reuse basis (authorisation, licence or owner
decision) is on record for Manual wording, and the reviewer cannot create one. No regional exemption was applied: appendix-form
runs were judged run by run like every other run.

## 4. Results

**Runs (1,364):**

| | R1 verified | R2 manual-derived | R2s | R3 | R4 |
|---|---|---|---|---|---|
| 12-word runs (1,266) | 804 | 82 | – | 11 | 369 (forms 233, Vol 3 87, reproduced text 43, footnote 4, unplaced 2) |
| 9-gram-only runs (98) | 18 | – | 6 | 42 | 32 |

**R1 sources** (12-word runs):

| Source | Runs |
|---|---|
| Gazette of India 1954 facsimile of the Army Rules with appendix forms (C5 sha256 `c5ef95a9`) | 415 |
| India Code Army Rules 1954 held text | 191 |
| Gazette facsimile of S.R.O. 17(E)/1993 (C5 sha256 `e9bf2114`) | 98 |
| held and acquired judgments | 87 |
| other held statutory texts and C5 primaries | 13 |

**Files (159):**

| Category | All | V3 (23 rows) | With 12-word matches (93) |
|---|---|---|---|
| VERIFIED_PUBLIC_STATUTORY_OR_JUDICIAL_WORDING | 60 | 20 | 47 |
| UNRESOLVED_PROVENANCE | 85 | 3 | 32 |
| MANUAL_DERIVED_REMOVE_OR_RESTRICT | 14 | **0** | 14 |
| LEGITIMATE_QUOTATION_ESTABLISHED_REUSE_BASIS | 0 | 0 | 0 |

### 4.1 V3 files (done first)

- **20 VERIFIED.** These are 19 V3-C1 Army Rules section records and `candidates.json`:
  - 17 records align with the India Code Army Rules 1954 text;
  - `r13.json` aligns with a held J&K HC judgment;
  - `r54.json` aligns with the 1954 Gazette facsimile;
  - `candidates.json` aligns with the India Code Air Force Act sections.
- **3 UNRESOLVED:**
  - `V3-C1/APPENDIX_UNITS.json`: 2 runs. One is reproduced provision text and one is unplaced; neither has a verified public copy.
  - `V3-C1/SOURCE_DEFECTS_Q10.json`: 1 notes-commentary run, partial alignment (R3).
  - `V3-C3/ACQUISITION/explore_indiacode_results.json`: 1 nine-word Vol 3 run, no 12-word match (R4).
- **No V3 file is MANUAL_DERIVED.**

### 4.2 MANUAL_DERIVED files (14, all pre-V3; remediation by additive commit only)

| File | Runs: manual-derived / total |
|---|---|
| `WS-C-MML/mml1_para_index.csv` | 31 / 34 |
| `WS-C-MML/mml_provision_crosswalk.csv` | 14 / 15 |
| `WS-C-MML/mml_provision_crosswalk_v2_cycle3.csv` | 14 / 15 |
| `COORDINATION/CALIBRATION-01/calibration_package.csv` | 7 / 7 |
| `WS-C-MML/page_image_checks_wsc.csv` | 4 / 20 |
| `C12-CONSOLIDATION/hf_verification_c12/MARKING_HITS.csv` | 4 / 6 |
| `C12-CONSOLIDATION/forms_registry/tools/spec_forms.py` | 1 / 95 |
| `C13-A6-FORMS/outputs/FORM_FIELDS_C13_v2.csv` | 1 / 72 |
| `C12-CONSOLIDATION/forms_registry/outputs/FORM_FIELDS.csv` | 1 / 24 |
| `WS-C-MML/procedural_contradictions_cycle3.csv` | 1 / 4 |
| `WS-C-MML/mml_edition_status.csv` | 1 / 2 |
| `PILOT-01/sources/independent-reviewer-C.json` | 1 / 3 |
| `PILOT-01/findings/remediation-orchestrator.json` | 1 / 1 |
| `WS-A-STATUTORY/r187_evidence_dossier_cycle3.md` | 1 / 1 |

The line numbers are in the register.

**Remediation recommended (not performed here; it needs the folder owner and an additive commit):**
- Replace each listed line's Manual wording with a locator: rendition, page and paragraph, and a sha256 of the replaced span.
- Alternatively, move the file to restricted storage and leave a locator stub.
- No history rewrite.

## 5. Limits and points for the owner

1. **The R1 threshold (0.90) is a reviewer choice.** Up to 10% of a run's words may differ from the public copy and match the
   Manual instead. These are mostly OCR or typesetting differences, but a Manual-specific edit inside statutory wording cannot be
   ruled out by alignment alone. Raising the threshold moves runs from R1 to R3/R4, never to clearance.
2. **72 R1 runs depend on the India Code editorial NOTES** in the held Army Rules text. The referral kept those notes as public.
   The runs are in 17 files: 10 VERIFIED, of which 5 are V3. They are Manual note runs that India Code also prints. If the owner
   reverses that choice, these runs become R3 and those files UNRESOLVED.
3. **R4 is the largest unresolved group** (401 runs): mostly appendix forms not matching the 1954 facsimile (later-amended forms)
   and Vol 3 instruments. Both are gaps listed in the referral: no later Gazette form sets, no Vol 3 source texts. Closing them
   needs new acquisition, which needs its own approval. The 31 undocumented C5 copies were not used.
4. **Sound categories, not legal judgements.** VERIFIED means the wording is in a named verified public text. It says nothing about
   currency or authority. The Manual stays unverified as to edition and authenticity and is never current law by default.
5. **Reviewer identity.** The `reviewer` field names this C4 session. Classification was deterministic over private evidence; no
   human legal review is implied.

## 6. Reproduce

```
MIMAMSA_MIML_STORE=<private store> python -I c4_referral_tools/c4_evidence.py <REPO>/tools/legal_audit <checkout eb33cf5b> <referral folder> <miml-public-r2> <miml-public-tierB> <private store>/c4review
MIMAMSA_MIML_STORE=<private store> python -I c4_referral_tools/c4_fuzzy.py <REPO>/tools/legal_audit <checkout eb33cf5b> <miml-public-r2> <private store>/c4review
(repeat both with C4_MODE=short and <private store>/c4review_short)
python -I c4_referral_tools/c4_classify.py <private store>/c4review/runs2.json <referral register> C4_REFERRAL_REGISTER_eb33cf5b_CLASSIFIED.csv all <private store>/c4review_short/runs2.json
```

The tier-B folder is read only to measure overlap with the undocumented copies (the `near_undocumented` fields). It never clears a run.
