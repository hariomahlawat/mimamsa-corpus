# Reader calibration on fresh reference pages, 18 December 2026 (second round)

Status: self-audit by Fable. This is not independent verification and not legal validation.

## Purpose

Directive section 2 asks for periodic calibration on fresh reference material. This round checks whether the Claude Opus 5.5 reader, working from page images alone, is still accurate after the 1,566-page production run.

## Method

- **Pages:** 22 judgment pages from 22 documents not used in any earlier transcription or calibration batch.
  - Sources: SC 1955–2025, the Delhi, Allahabad, J&K and P&H High Courts, the AFT Guwahati bench and CDA pension.
  - Selection: seeded random choice (seed 1218), one page per source group in turn. Pages had to have a native text layer that the native-text screen did not flag, 1,500–3,200 characters, and at least 15 numbers.
- **Reading:** two blind batches of 11 pages (cb01, cb02), using the same prompt and file-access rules as production. Readers saw only the 200 dpi images: no text layer, no OCR.
- **Reference:** the stored native text for the same page. Every difference was traced, and where it mattered I looked at the page image myself.
- **Scorer:** `score_cal2.py`, using the same normalisation as the earlier opcal scorer.

## Results

| Measure | Value |
| --- | --- |
| Pages | 22 |
| Reference words | 7,675 |
| Reference words absent from the transcription | 147 (1.9%) |
| Transcription words absent from the reference | 80 |
| Reference numbers | 550 |
| Numbers absent from the transcription / extra in it | 13 / 11 |
| Negation words absent / extra | 0 / 1 |
| Doubt marks / illegible marks | 0 / 0 |
| Median word error rate (order-sensitive) | 0.041 |

### Where the differences come from

- **Stored text is old OCR (most of the 147).** On c209 (SC 1978) and c210 (SC 1985) the stored text is an earlier OCR layer with broken words, such as letters dropped or split from inside words. The reader's words are the correct dictionary forms.
- **Margin letters.** SCR/SCC margin letters (A–H) appear in the stored text. The prompt leaves them out.
- **Image-only content.** Neutral-citation stamps (e.g. 2025:DHC:…, 2026:PHHC:…) are printed on the image but absent from the text layer. The reader recorded them, which accounts for 6 of the 11 extra numbers.
- **Text-layer encoding faults.**
  - c205: curly quotes are stored as the digits 8 and 9 around a disease name, which accounts for 2 of the 13 missing numbers.
  - c212: the stored text reads Rule "458". I checked the image, which reads 45B, and the reader is correct.
- **Text layer differs from the printed page.** On c201 the printed word is the archaic spelling "tenderor", and the reader kept it. The stored text has the modern spelling "tenderer". This is a case of the published text layer departing from the printed page, not a reader error.
- **Order only.** c218 (a table) and c219 have high order-sensitive error rates but no word or number differences: reading order differs, content does not.

**Reader errors confirmed:** none among the differences I examined. That covers every number difference on the 22 pages and the word differences on the seven pages with the largest word gaps.

The extra negation word (c210) and one missing "1" (c221, side-note layout) were not examined against the image.

## Interpretation (preliminary)

- Against a clean reference, the reader's measurable error rate on these 22 pages is below what this reference can resolve. The differences that do remain are mostly faults in the reference.
- This is consistent with the earlier calibration rounds. It supports, but does not prove, the 1,566-page production run.
- Limits:
  - It is still the same model family checking itself, and the reference has its own errors.
  - Independent verification remains with Astra (Batches 001–003).
- **Side finding:** the stored native text on older SC pages (c209, c210) is itself OCR-quality. This fits the native-text screen finding. The screen's thresholds pass these pages, so a word-error rate of roughly 5–10% sits undetected in "native" text.
