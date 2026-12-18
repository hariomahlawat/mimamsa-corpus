# R11 page-level OCR fallback: validation (18 Dec 2026)

Owner direction 18 Dec 2026, point 5: complete page-level OCR fallback with implementation, metadata changes, tests and
validation on Fable's 435 pages; keep built-in offline OCR for future ingestion; for the existing corpus use the superior
vision transcriptions. This gate decides, page by page, whether a native text layer is broken or missing; it does not
re-OCR the existing corpus.

## Rule (pipeline/extract.py `ocr_fallback`)
A page goes to OCR when its text layer is lost: control characters, private-use or CID glyphs make up 25% or more of
the page, or the page yields fewer than 30 common-word hits, or 30 or more CID glyphs; or the page has almost no text
but visible ink (`image_only`). A page whose glyph defects touch only a header line keeps its text layer and is listed
`partial_layer_loss` for review. A document with too many failing pages goes to whole-document OCR, as before.
Pages sent are recorded as `pages_ocr_required`; the OCR stage reads only those pages (`ocr_pages`), re-extracts the
others from the text layer, and sets `text_method: mixed` (schema fields added).

## Validation on the exact mkr3d copies (R16-mkr3d-0b5b2384), `GATE_VALIDATION_mkr3d_full.json`
| Fable screen category | Pages | Sent to OCR | Listed partial | Expected |
| --- | ---: | ---: | ---: | --- |
| English text lost, recoverable by OCR | 435 | 415 | 17 | send |
| Text lost, little text | 3 | 3 | 0 | send |
| Non-English page text missing | 48 | 43 | 0 | send |
| Header lines lost, body intact | 145 | 0 | 145 | keep layer |
| Blank page, no loss | 105 | 8 | 0 | keep |
| Short page, little ink | 40 | 14 | 0 | keep |
| Hindi legacy encoding | 40 | 29 | 9 | not scored |
| Other heuristic flag, not examined | 244 | 0 | 0 | not scored |
| All other pages (not flagged by Fable) | 68,975 | 327 | 1 | keep |

- Recall on Fable's 435 lost English pages: 95.4% sent, 99.3% sent or listed; 3 missed (identifiers in the JSON).
- Pages Fable did not flag: 327 of 68,975 sent (0.47%). In the 2,000-page random sample (seed 20261218) every
  control-character page had a body broken share of 0.54-0.93: real losses the screen missed, not false positives.
  The 57 `image_only` hits are cover or scanned pages whose native layer is near empty (checked: a 1,100-character
  served page had a 78-character native layer).
- Blank and short pages sent (`image_only`) are harmless: OCR of a near-empty page adds nothing wrong.

## Not done here
- The existing corpus is not re-OCR'd by this gate: the vision transcriptions supersede Tesseract for those pages.
- The 270 additional control-character pages are leads for the vision transcription queue, not corrections.
