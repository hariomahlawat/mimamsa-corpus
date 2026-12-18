# MIMAMSA VERIFICATION BATCH 003

Prepared 2026-12-18T12:12:16 for independent technical verification by Astra (a different model family). The candidate transcriptions are AI readings of page images, and none has been independently verified. Agreement between models is not, by itself, proof of correctness. Technical verification is not legal validation.

## Set

**Set J: scanned tribunal and court judgments.** 80 pages from 43 documents, chosen as the highest-risk pages among those transcribed and not already in Batch 001 or 002:

- the most number disagreements between the application's OCR text and the vision transcription;
- doubt marks and illegible marks;
- at most 3 pages per document.

## Parts

| Part | Content | Open when |
| --- | --- | --- |
| A0_SOURCES_AND_TEMPLATES | 01_ORIGINAL_SOURCES, 06_SOURCE_METADATA, 07_VERIFICATION_TEMPLATES, README, manifest, SHA256SUMS | Stage 1 |
| A_J_PAGE_IMAGES | 02_PAGE_IMAGES/J | Stage 1 |
| B_COMPARISON_SEALED | 03_CLAUDE_TRANSCRIPTIONS, 04_EXISTING_OCR, 05_DISCREPANCIES | Stage 2, after Stage 1 is recorded |

## Method

The method is the same as Batches 001 and 002:

1. Blind reading.
2. Comparison.
3. Discrepancy examination in EXCEPTION_QUEUE order.
4. Classification as VERIFIED, VERIFIED_WITH_CORRECTIONS, PARTIALLY_VERIFIED, UNRESOLVED, SOURCE_DEFECT or HUMAN_REVIEW_REQUIRED, with an error_origin.
5. Findings returned as JSON Lines that validate against the schema.

Where the printed source is itself wrong, record SOURCE_DEFECT and keep the source's wording. Examples are misprinted years, and a footer case number that differs from the title.

New in this batch: for each SOURCE_DEFECT, set `misleading_if_quoted`. Use true only if quoting the passage as printed would make a legal proposition misleading. Use false if a visible discrepancy note is enough. Use null if you have not judged it.

## Discrepancy records (Part B)

523 records: C_critical 40, B_material 462, A_routine 21.

Types: numerical_disagreement 454, negation_or_modal_difference 40, doubtful_reading 29.

Every file is listed in manifest.json with its SHA-256. SHA256SUMS.txt is in sha256sum format.
