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
| All other pages (not flagged by Fable) | 68,975 | 327 (310 with sound served text) | 1 | keep |

- Recall on Fable's 435 lost English pages: 95.4% sent, 99.3% sent or listed; 3 missed (identifiers in the JSON).
- Pages Fable did not flag: 327 of 68,975 sent (0.47%). **Correction (Fable review, 18 Dec):** an earlier version of
  this record called the 270 control-character pages "real losses the screen missed". They are not losses in the
  existing corpus. Their raw PyMuPDF layer is font-encoded junk, but the text the generation serves for them is sound;
  Fable's screen read the served text and rightly passed them. Fable's Tesseract check of 12 such pages: the served text
  recovers 96-100% of Tesseract's words on 11.
- The validator now checks the served text of every page it sends (control or private-use characters under 2%, at least
  30 letters). Of the 327: 310 are RAW_LAYER_LOST_SERVED_TEXT_SOUND and 17 (`image_only`, near-empty pages) are not.
  Rate of sent pages whose served text is unsound: 0.02%.
- At ingestion the gate is still right for those 310 pages: `pipeline/extract.py` reads the same raw PyMuPDF layer and
  would store the junk. In the existing corpus they are already recovered: they are not vision-queue candidates.
- The soundness check detects garbage, not missing words. CWP-15171-2024 p5 passes it, but Fable's Tesseract
  comparison recovered 13 of 36 words. It is listed for a person to look at.
- Blank and short pages sent (`image_only`) are harmless: OCR of a near-empty page adds nothing wrong.

## Not done here
- The existing corpus is not re-OCR'd by this gate: the vision transcriptions supersede Tesseract for those pages.
- Review lead: CWP-15171-2024 p5 (short served text against the page image).
