# MIMAMSA VERIFICATION BATCH 001

Prepared 2026-12-18T10:15:59 by the Fable / Claude research session for independent technical verification by Astra (a different model family).
All candidate transcriptions here are AI readings of page images. None is independently verified. Agreement between models is not, on its own, proof of correctness.
Technical transcription verification is not legal validation.

## Contents and parts

The batch is split into ZIP parts. Each ZIP extracts into the same folder, `MIMAMSA_VERIFICATION_BATCH_001/`.

| Part | Folders | Open when |
| --- | --- | --- |
| A0_SOURCES_AND_TEMPLATES | 01_ORIGINAL_SOURCES, 06_SOURCE_METADATA, 07_VERIFICATION_TEMPLATES, README, manifest, SHA256SUMS | Stage 1 |
| A1_ENTITLEMENT_RULES | 02_PAGE_IMAGES for the 2008 file (23 pages) and the 2023 file PDF pages 1-35 | Stage 1 |
| A2_GUIDE_TO_MEDICAL_OFFICERS | 02_PAGE_IMAGES for 15 Guide pages, each with 400 dpi top and bottom crops | Stage 1 |
| A3_ARMY_RULES | 02_PAGE_IMAGES for 28 typed-copy pages and 37 Gazette pages | Stage 1 |
| B_COMPARISON (sealed) | 03_CLAUDE_TRANSCRIPTIONS, 04_EXISTING_OCR, 05_DISCREPANCIES | Stage 2, only after Stage 1 is recorded |

**Blind reading.** Parts A0 to A3 contain no candidate transcription, OCR output or discrepancy finding. Part B contains all three. Please complete Stage 1 before opening Part B.

## Scope

| Document | Pages | What is in the batch |
| --- | --- | --- |
| Entitlement Rules 2008 (held file) | 23 | all pages |
| Entitlement Rules 2023 | 35 | PDF pages 1-35: covering letter, Rules, annexures |
| Guide to Medical Officers (in the 2023 file) | 15 | PDF pages 138, 140, 141, 147, 148, 149, 150, 153, 154, 156, 163, 179, 180, 184, 187 |
| Army Rules 1954, typed copy | 28 | pages carrying the 33 meaning-changing discrepancies |
| Army Rules 1954, Gazette print (S.R.O. 484) | 37 | the pages holding the 33 rules, plus each following page |

Page numbers are physical PDF page numbers (1-based). Printed page numbers were not established, and are null.

## Not included, and why

- **Manual of Military Law text** for the 33 rules. It is held under external-disclosure controls and is not transmitted. The owner may supply it separately.
- **Amendment notification PDFs.** The 33 discrepancies were classified as typed-copy errors after comparison with the held amendment notifications. Those PDFs can be supplied in a later batch if a finding turns on an amendment.
- **Claude transcriptions of the typed copy.** The typed copy is a born-digital text layer, so its existing text in 04_EXISTING_OCR is itself the published wording under examination.

## Method stages

1. **Independent source reading (blind).** Read each page image in 02_PAGE_IMAGES, using the original PDF in 01 if needed. Record observations in `07_VERIFICATION_TEMPLATES/stage1_blind_reading_template.jsonl` (or the CSV). The template has one row per page, prefilled with identity fields.
2. **Comparison.** Open Part B. Compare your reading with `03_CLAUDE_TRANSCRIPTIONS` (index: `candidate_index.json`) and with the application text and Tesseract text in `04_EXISTING_OCR`.
3. **Discrepancy examination.** Work through `05_DISCREPANCIES/EXCEPTION_QUEUE.csv` in priority order (C, then B, then A), checking each against the image and its context.
4. **Technical classification.** Give each finding one status: VERIFIED, VERIFIED_WITH_CORRECTIONS, PARTIALLY_VERIFIED, UNRESOLVED, SOURCE_DEFECT or HUMAN_REVIEW_REQUIRED. Also record its error_origin: existing_ocr, candidate_transcription, published_source, edition_or_amendment or undetermined.
5. **Engineering integration.** Return findings as JSON Lines that validate against `07_VERIFICATION_TEMPLATES/verification_finding.schema.json`. Engineering ingests them; nothing is applied without that route.

Historical wording must not be reconciled silently with later amendments. Where the published source itself is wrong, record SOURCE_DEFECT and keep the source's wording.

## Discrepancy records (Part B)

1189 records: C_critical 283, B_material 684, A_routine 222.

Types: numerical_disagreement_tesseract 557, numerical_disagreement 234, doubtful_reading 187, word_difference 77, missing_text_in_application 36, published_copy_differs_from_gazette 33, missing_or_extra_text 31, illegible 21, negation_or_modal_difference 13.

suspected_origin is a first sort, not a finding:
- `likely_existing_ocr_error`: Tesseract agrees with the candidate against the application text.
- `possible_transcription_error_or_ocr_error`: Tesseract does not support the candidate.
- `error_already_present_in_published_typed_copy`: the 33 Army Rules items.

Risk categories follow the owner's directive:
- **A** routine.
- **B** material: dates, amounts, numbers, references, missing text.
- **C** critical: negations and modal words, Guide table numbers, and the Army Rules wording differences.

## Integrity

Every file is listed in `manifest.json` with its SHA-256, size, part and page. `SHA256SUMS.txt` uses standard sha256sum format. Source copy hashes match the copies held in the corpus.
