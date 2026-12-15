# Correction 1: OCR text layers labelled as native text; 55 qualified copies withdrawn

Date: 2026-12-15. Preliminary; read-only; nothing applied. This corrects increments 1 and 2. The earlier subset
files are kept unchanged for the record and are superseded by `records/QUALIFIED_POOL_CURRENT.jsonl`.

## 1. What was wrong

Increments 1 and 2 treated a copy's text as native when its metadata said `text_method: pdf_text`. That label is
not reliable. In **337 originals labelled `pdf_text`, the text is an OCR layer**: characters drawn invisibly
over a page image (334 wholly, 3 partly). My text-fidelity check compared the held text with that same layer, so
it passed. It showed the two agree, not that either matches the page.

OCR text is never quotable. **55 of the 2,414 copies I had qualified are affected and are withdrawn:**

| Rule | Withdrawn | Remaining |
|---|---|---|
| SC-3 Supreme Court reports | 53 | 112 |
| SC-1 printed total | 1 (`hc-delhi-2011-w-p-c-7301-2011-…`) | 1,676 |
| SC-4 court-signed | 1 (`hc-delhi-2004-w-p-c-8573-2003-…`) | 524 |
| SC-1b, SC-2 | 0 | 39, 8 |

**The qualified pool is 2,359, not 2,414.** Their source completeness still stands; it is their text that
cannot be quoted. `records/WITHDRAWN_OCR_LAYER.jsonl` lists them.

**Action for the producer:** the 68-copy demonstration build draws on SC-1 and SC-2 copies. Check it for
`hc-delhi-2011-w-p-c-7301-2011-dlhc011461962011-1-2011-10-05`. The eight SC-2 Acts are native text and unaffected.

## 2. The wider finding

This is not only a problem with my records. The application's `OCR_TEXT` refusal and the v1 rule that OCR text
may not carry `quoting_permitted: true` both key on the same label. For these 337 copies the label says native,
so those protections do not engage. Today every copy is discovery-only for other reasons, so nothing wrong is
being quoted. Once completeness records are applied, this label becomes the only thing standing between OCR
text and a quotation.

Where the 337 are:

| Group | Mislabelled | Note |
|---|---|---|
| Supreme Court | 243 of 376 | Report scans with a publisher's OCR layer |
| Delhi High Court | 37 | Older scanned judgments |
| Gazette notifications | 30 | Archive facsimiles, including the Army Rules amendment series and the 1954 Army Rules print |
| Other (`c13-*`) | 14 | |
| AFT rules and orders | 9 | Includes the AFT (Procedure) Rules 2008, (Practice) Rules 2009 and the Removal of Difficulties Order |
| Acts | 4 | The three Army (Amendment) Act 1992 copies and `act-crpc-1973` |

So for the priority AFT rules, no quotable text is held at all: the only copies are scans.

In the other direction, 149 copies labelled `ocr` have native text. That errs on the safe side.

## 3. Requirement added to the integration list

**R11. Decide OCR from the original, not from the label.** Before any copy is made quotable, read the text
render mode of the original's pages. Text drawn invisibly over an image is OCR whatever the metadata says. Apply
the existing OCR rule to it: `quoting_permitted: false`, method `OCR_PAGE_IMAGE`, refusal `OCR_TEXT`. The
metadata label should be corrected through the normal metadata-correction route, not silently.
`records/TEXT_LAYER_SCAN.jsonl` gives a per-copy result for all 5,471 originals that open.

## 4. Method and limits

`tools/scan_ocr_layer.py` samples up to six evenly spaced pages of each original and counts characters drawn in
render mode 3 (invisible). 90% or more is `OCR_LAYER`; 5% to 90% is `MIXED`; below 5% is `NATIVE_TEXT`.

- It samples pages. A copy with one scanned page among many native ones could be missed. The build-side check in
  R11 should read every page.
- Invisible text is the usual way OCR layers are stored, not the only one. A scan whose OCR text is drawn
  visibly would not be caught. No such copy was noticed, and none was looked for.
- `tools/build_pool.py` rebuilds the pool from the two subsets and the scan.

## 5. Files

| File | Content |
|---|---|
| `records/QUALIFIED_POOL_CURRENT.jsonl` | The 2,359 copies currently qualified; use this, not the earlier subsets |
| `records/WITHDRAWN_OCR_LAYER.jsonl` | The 55 withdrawn copies |
| `records/TEXT_LAYER_SCAN.jsonl` | Text-layer class for every original |
