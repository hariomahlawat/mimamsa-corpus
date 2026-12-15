# AFT copies held only for images: what the images are (generation 5be469e2)

**Status:** engineering finding, T0_RESEARCH_ONLY. Decided under the owner's overnight directive of 2026-12-06 ("Prioritise resolution of all 189 outstanding AFT judgment image holds"; targeted OCR authorised): option 2 for all 1,542 images. See "Decision taken" at the end.

## Population

There are 189 AFT Guwahati copies whose only hold is `HELD_OCR_REQUIRED`. None of their remaining images is decorative.

| What | Copies | Pages / images | Text in the route B derivative |
| --- | --- | --- | --- |
| Scanned PDF with an **invisible OCR text layer** written by the scanner software (producers: Canon "Adobe PSL", Adobe Scan, Haru) | 125 | 536 full-page images | the PDF's own invisible layer (render mode 3), read as native text |
| Scanned PDF with **no text layer** | 64 | 1,006 full-page images | C14's own OCR: `tesseract -l eng` in the C14 AFT screening (`C14-CA02-JUDICIAL/consolidation`, branch `corpus/c14-collection-discovery-20261126`), stored in the preserved `text.txt`. The screening row records only the count of OCR pages (for example `"ocr": 11` of 11). No page list, confidence or engine version was kept |

How these figures were reached:
- Every one of the 1,542 images covers the full page (area share above 0.6, mostly exactly 1.0).
- Every image is unique: the same bytes never appear in two copies.
- No image can be accounted as decorative.

## Defect found: the derivative method label

In this generation, the identity records of 66 copies label their derivative `NATIVE_TEXT_LAYER`, although the PDF pages have no text layer and the text is C14 OCR. They are 64 AFT copies and 2 HC copies, all held, and none is eligible. No admitted copy is affected: for all 628, every page with derivative text has a PDF text layer. The label will be corrected to an OCR method in the next generation. The README of the HF batch records the limitation.

## Options for G07 (owner decision)

1. **Count the existing OCR as read.** Mark each image `DONE`. Its OCR derivative is that page's text, with the method stated: the producer's embedded OCR layer, or C14 Tesseract eng with its version unrecorded. This needs no new OCR. But the reliability of the OCR is not measured: there is no confidence, so pages below the threshold cannot be listed for review.
2. **Targeted re-OCR with a pinned configuration**, as P2-4 did for the Hindi gaps. Each page image is OCR'd, with the configuration hashed and per-page confidence stored, and pages below the threshold are flagged. That is 1,542 pages in 189 copies, about a third of the size of a bulk run. It needs no installation, because Tesseract is already in use here.
3. **Keep them held** until a later phase.

Recommendation: option 2 for the 64 copies with no text layer, because their text has no recorded provenance quality. For the 125 copies with a producer layer, either option 1 or option 2.

## Decision taken (2026-12-06)

Option 2 was applied to **all 189 copies** (both the 64 no-layer copies and the 125 producer-layer copies), so that every image has an OCR derivative with a pinned, hashed configuration and per-image confidence:
- the tool is `image_ocr.py` (Tesseract 5.3.0, eng, psm 1, 300 dpi page render where one image covers the page, grayscale and autocontrast, low-confidence threshold 60);
- the result is `IMAGE_OCR_REGISTER.jsonl` with `IMAGE_OCR_SUMMARY.json`, which carry the configuration sha256 and the register sha256;
- in the next route B generation:
  - each image becomes `DONE` with its `ocr_derivative_sha256`;
  - a copy with any image below the threshold stays `HELD_OCR_REQUIRED`, with those images listed for review;
  - the C14 or producer text is labelled as an OCR method (fixing the 66-copy label defect).

OCR text is search-only (`OCR_TEXT_SEARCH_ONLY`, quoting not permitted), as for P2-4.
