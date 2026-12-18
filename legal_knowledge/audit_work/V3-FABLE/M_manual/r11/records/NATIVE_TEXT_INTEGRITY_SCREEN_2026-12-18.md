# Native-text integrity screen, 18 December 2026

Fable, under section 12 of the owner directive of 18 December 2026. This is an AI screen, labelled self-audit, and has not been independently verified. No stored text was changed.

## What was screened

Every document whose text the application takes from the PDF text layer (`text_method: pdf_text`): 4,816 documents and 69,281 pages, read through the owner's evaluation application with the User account.

Each page was tested for seven signals:

- empty text;
- control or private-use characters (more than 1% of the page);
- mis-decoded characters ("mojibake");
- mostly words outside a vocabulary drawn from the corpus itself;
- letter-spaced text;
- run-together words;
- a page far shorter than the document's other pages.

1,060 pages in 276 documents carried at least one signal.

Each flagged page was then checked against its own image:

- ink coverage of the rendered page;
- for pages whose text looked lost, Tesseract 5.3.0 (English, 300 dpi), to see whether English text is printed there and how much of it.

Per-page results are in `NATIVE_TEXT_INTEGRITY_SCREEN_2026-12-18.jsonl`. It holds identifiers, signals and counts only, with no source text.

## Findings

| Finding | Pages | Documents |
| --- | --- | --- |
| English text lost from the stored text; the page image carries it | 435 | 89 |
| Header or margin line lost; body text intact | 145 | 56 |
| Blank page (no ink); empty text is correct | 105 | 103 |
| Hindi page with no stored text | 48 | 13 |
| Hindi in a legacy font encoding | 40 | 9 |
| Short page with little ink | 40 | 20 |
| Lost text, but little text on the page | 3 | 3 |
| Other signals (run-together words, unfamiliar vocabulary, letter-spacing) not examined page by page | 244 | 28 |

**The main defect: 435 English judgment pages are unsearchable in their stored text.**

- On these pages the stored text holds 11,902 readable words. Tesseract reads 81,156 words from the same page images.
- 404 pages are Punjab and Haryana High Court judgments: 323 under `hc-ph-` identifiers and 81 under `c13-g5-exc-`. All are marked as having a reliable text layer.
- Most of these files are word-processor PDFs whose embedded fonts lack a Unicode map, so extraction returns control codes. It is the same mechanism found earlier in the 121 image-only P&H files.
- 26 further pages, in Supreme Court and Delhi High Court judgments, are scanned images inside otherwise native PDFs, so they have no text at all.
- 5 pages are in a Jammu and Kashmir High Court judgment.

**Example (self-audit).** I examined one page by eye: page 16 of the P&H writ petition judgment `c13-g5-exc-0215`.

- The image clearly shows the operative order: the writ petition is dismissed and the Tribunal's order is maintained.
- The stored text for that page is control codes, so search cannot find these words and quotation cannot show them.
- Tesseract's reading of the body text agrees with the image word for word. It misread one character only, in the neutral-citation stamp beside the QR code.

**Header lines.** On 145 P&H pages only the running header is lost. That line carries the case number, page number and, on many, the neutral citation. The body text is intact. This loses the printed neutral citation, which the application now holds as null for these judgments.

**Blank pages.** All 105 empty-text pages have no ink on the image: genuinely blank pages, not missing text.

**Hindi.** The 88 Hindi pages are Gazette and rules pages:

- 48 have no stored text;
- 40 are in a legacy Hindi font encoding.

Each page was assigned to English or non-English by how many of Tesseract's English-model words fell in the corpus vocabulary; that test is crude, and Tesseract was run with the English model only. These pages are not transcribed, and no English legal text is known to exist only on them.

**Not examined.** The 244 pages with other signals were not examined page by page, so I make no claim about them. Spot checks found:

- dotted form leaders in the Bharatiya Nagarik Suraksha Sanhita schedules, which are not a defect;
- place-name lists in the Navy pension regulations, which are not a defect;
- garbled Hindi in the AFT procedure rules Gazette.

## Proposed remedy (engineering; not applied)

This is a generic remedy, not a correction to particular documents.

Apply a per-page sanity test to the text layer during extraction:

- control or private-use characters above a threshold;
- no readable words on a page that has printed ink.

Pages that fail should fall back to OCR, with their method recorded as OCR and their confidence kept. This is what the project brief already requires: use the text layer only when it "looks sane".

The published wording is not changed; only its extraction is. Each corrected page should be pinned to the source copy hash and the physical page, as the scanned-page candidates are. The 435 pages, and the measured word recovery, can serve as the regression set for that change.

## Limits

- The signals are heuristics, and the thresholds were chosen by me, not measured against a labelled set.
- Tesseract was used only to show that text is present and recoverable. It is not a verified transcription.
- One page was examined by eye. The rest rest on the signals and on Tesseract.
