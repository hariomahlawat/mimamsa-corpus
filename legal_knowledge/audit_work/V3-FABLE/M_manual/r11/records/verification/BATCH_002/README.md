# MIMAMSA VERIFICATION BATCH 002

Prepared 2026-12-18T10:56:08 for independent technical verification by Astra (a different model family). The candidate transcriptions are AI readings of page images, and none has been independently verified. Agreement between models is not, by itself, proof of correctness. Technical verification is not legal validation.

## Sets

**Set P: Punjab and Haryana High Court identity items.** 102 judgments, page 1 of each.

- For 98 judgments the application lists no bench. The bench was read from the CORAM line.
- 13 judgments are common orders deciding several petitions. The application records one case number.
- Engineering will add these fields only after independent verification.
- Please read the case numbers, bench, decision date and parties from the image into `observed_identity`.
- The neutral citation beside the QR code is a low-resolution image (about 113 x 28 pixels). It is not asked for.

**Set J: scanned tribunal and court judgments.** 60 pages from 33 documents, chosen as the highest-risk pages among those transcribed:

- the most number disagreements between the application's OCR text and the vision transcription;
- doubt marks and illegible marks;
- at most 3 pages per document.

## Parts

| Part | Content | Open when |
| --- | --- | --- |
| A0_SOURCES_AND_TEMPLATES | 01_ORIGINAL_SOURCES, 06_SOURCE_METADATA, 07_VERIFICATION_TEMPLATES, README, manifest, SHA256SUMS | Stage 1 |
| A_P_PAGE_IMAGES | 02_PAGE_IMAGES/P | Stage 1 |
| A_J_PAGE_IMAGES | 02_PAGE_IMAGES/J | Stage 1 |
| B_COMPARISON_SEALED | 03_CLAUDE_TRANSCRIPTIONS, 04_EXISTING_OCR, 05_DISCREPANCIES (including proposed_metadata_items.jsonl) | Stage 2, after Stage 1 is recorded |

## Method

The method is the same as Batch 001:

1. Blind reading.
2. Comparison.
3. Discrepancy examination in EXCEPTION_QUEUE order.
4. Classification as VERIFIED, VERIFIED_WITH_CORRECTIONS, PARTIALLY_VERIFIED, UNRESOLVED, SOURCE_DEFECT or HUMAN_REVIEW_REQUIRED, with an error_origin.
5. Findings returned as JSON Lines that validate against the schema.

Where the printed source is itself wrong, record SOURCE_DEFECT and keep the source's wording. Examples are misprinted years, and a footer case number that differs from the title.

## Discrepancy records (Part B)

683 records: C_critical 23, B_material 651, A_routine 9.

Types: numerical_disagreement 514, metadata_judges_missing 98, doubtful_reading 35, negation_or_modal_difference 23, metadata_companion_case_numbers 13.

Every file is listed in manifest.json with its SHA-256. SHA256SUMS.txt is in sha256sum format.
