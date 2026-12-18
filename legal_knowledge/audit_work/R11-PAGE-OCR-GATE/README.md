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
| All other pages (not flagged by Fable) | 68,975 | 327 (245 with sound served text) | 1 | keep |

- Recall on Fable's 435 lost English pages: 95.4% sent, 99.3% sent or listed; 3 missed (identifiers in the JSON).
- Pages Fable did not flag: 327 of 68,975 sent (0.47%). **Correction (Fable review, 18 Dec):** an earlier version of
  this record called the 270 control-character pages "real losses the screen missed". They are not losses in the
  existing corpus. Their raw PyMuPDF layer is font-encoded junk, but the text the generation serves for them is sound;
  Fable's screen read the served text and rightly passed them. Fable's Tesseract check of 12 such pages: the served text
  recovers 96-100% of Tesseract's words on 11.
- The validator now checks the served text of every page it sends: control or private-use characters under 2%, at
  least 30 letters, and (Fable's second review) at least half the document's median readable words per page, so a clean
  header or stamp above a lost page does not pass. With the coverage test, none of Fable's 435 lost pages or 48
  non-English pages counts as recovered (23 and 24 had passed the first, cruder check on a short clean header).
  Of the 327 unflagged pages sent: 245 have sound served text (RAW_LAYER_LOST_SERVED_TEXT_SOUND: 242 control-character
  pages and 3 `image_only`); 82 do not (28 control-character pages and 54 near-empty `image_only` pages). The 28 are
  review leads (some may simply be short closing pages below the document median); they are identified in the JSON.
- Fable's check of the 28 (Tesseract at 300 dpi against the 5396 served text; 20 fetched): 19 hold 98-100% of
  Tesseract's words and fail only the median-based coverage test (17 short last pages, 3 first pages of about 106
  words); 1 is a real loss (CWP-15171-2024 p5, 13 of 36 words). 8 pages in 6 P&H 2026 documents could not be fetched
  from 5396 (404): the site quarantines them at import (C16 verdict QUARANTINED, codes C16_IMAGE_CLASS_INLINE_IMAGE,
  C16_IMAGE_EMPTY_LIST_CONTRADICTED, C16_SUBJECT_NOT_SERVABLE: the identity record lists no images but the PDF holds
  inline images), so their text is not served at all (29 copies in this class on mkr3d). Fail-closed by design, not a
  serving defect; they need a corrected identity record and re-admission. Net, among the 327 unflagged pages the gate sends: one real loss found in the served text. The
  median-based coverage test over-reports short first and last pages; an OCR word-count comparison would not.
- At ingestion the gate is still right for those 245 pages: `pipeline/extract.py` reads the same raw PyMuPDF layer and
  would store the junk. In the existing corpus the 245 are already recovered and are not vision-queue candidates.
- CWP-15171-2024 p5 (Fable's Tesseract comparison: 13 of 36 words) now fails the coverage test and is a review lead.
- Blank and short pages sent (`image_only`) are harmless: OCR of a near-empty page adds nothing wrong.

## Not done here
- The existing corpus is not re-OCR'd by this gate: the vision transcriptions supersede Tesseract for those pages.
- Review lead: CWP-15171-2024 p5 (short served text against the page image).
