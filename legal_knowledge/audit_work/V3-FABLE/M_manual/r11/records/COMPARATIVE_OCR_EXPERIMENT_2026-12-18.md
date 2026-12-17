# Comparative OCR experiment: Tesseract and Claude vision

Fable, 18 December 2026. Done under the owner's directive on AI-assisted corpus preparation (dated 17 December 2026). Working files are in the research scratch area under `fable-qual/ocrx/`; none of the page text is committed here.

## 1. Result in brief

| Arm | What it is | Words wrong, exact-reference pages | Numbers wrong or missing | Clause labels wrong or missing |
| --- | --- | --- | --- | --- |
| A | Tesseract as the pipeline runs it (300 dpi, automatic layout) | 14.1% | 236 of 1,066 | 78 of 260 |
| B | Tesseract at 400 dpi, contrast stretched, best of three layout modes by confidence | 13.5% | 386 of 1,066 | 90 of 260 |
| C | Claude vision transcription from the page image only | 1.4% (see 3.1: nearly all of it is footer position) | 0 of 1,066 | 0 of 260 |
| D | Claude correcting the arm B text against the page image | 1.4% | 1 of 1,066 | 1 of 260 |
| E | Arm C, with every disagreement against arm B flagged for a person | same text as C | same as C | same as C |

Best practical method: **arm C, direct vision transcription, with arm B run alongside only as a disagreement detector for numbers.** Arm D gives the same text as C at a higher cost and inherits nothing useful from Tesseract. Arm B is not a general improvement on A: it is better on degraded prose and much worse on tables.

These figures come from 16 pages with an exact reference. On the 62 scanned pages no exact reference exists, and the figures there are disagreement counts and my own adjudication, which is AI assessment and not human verification.

## 2. Design

**Pages (82).**

| Set | Pages | Reference |
| --- | --- | --- |
| Seen before: the 22 Guide pages and 23 pages of the second sample | 45 | Earlier reader's error lists (AI) |
| Unseen scans: Guide 5, 2023 Rules 2, 2008 Rules 2, 1954 Gazette 4, 1993 Gazette 2, tribunal orders 2, High Court judgments 4 | 21 | None |
| Born-digital pages rendered to an image, clean | 8 | The PDF's own text: exact |
| The same 8 pages degraded (55% scale, 1.3° skew, blur, noise, heavy JPEG) | 8 | The PDF's own text: exact |

The 8 born-digital pages are two table pages and two prose pages of the 2008 pension regulations, two pages of the Army Act and two of the Regulations for the Army. They are the only pages where the right answer is known independently of any reader.

**Arms.** A is the text the application stores (for the born-digital pages, a Tesseract run with the pipeline's settings). B is my Tesseract run. C and D were done by separate reader agents, in batches of 11 or 12 pages, each page shown as two overlapping half-page images at 200 dpi. C readers were told to open only the images. D readers were given the arm B text and the images. Readers were told to copy the print exactly, to mark doubt as `[?..?]` and unreadable text as `[illegible]`, and never to guess.

**Limits of the design.**

- The readers' file-access logs were empty, so I could not audit that C readers opened no other file. The evidence that they did not is indirect: their text differs from the exact reference in the way a visual reading would (footer order, watermark), and one C file was written a fifth of a second after the D file it is identical to.
- 39 of the 82 C and D files are byte-identical although different agents wrote them. The same model reading the same image gives the same text. **A second Claude pass is therefore not an independent check**, and agreement between C and D is not evidence of correctness.
- Three readings were not independent and were redone by fresh agents: two C pages and one D page where the clean and degraded copy of one page fell in the same batch. One D reader wrote the clean copy of a page as a copy of its reading of the degraded copy; that page is kept and noted.
- Synthetic degradation is not the same as an old or faxed original. The hardest real pages in the sample (a faint typewritten annexure, a carbon copy with a cut edge, a warped judgment page) are in the scanned set, where there is no exact reference.

## 3. Results

### 3.1 Pages with an exact reference

Weighted by words. "Numbers" are digit groups; "labels" are bracketed clause labels such as (b) and (iii); "limiting words" are not, no, nor, unless, except, only, without and similar.

| Pages | Arm | Characters wrong | Words wrong | Numbers missing or wrong | Limiting words lost | Labels lost |
| --- | --- | --- | --- | --- | --- | --- |
| Clean prose, 6 | A | 1.0% | 1.1% | 2 of 101 | 0 of 41 | 2 of 68 |
| | B | 1.0% | 1.1% | 2 of 101 | 0 of 41 | 5 of 68 |
| | C | 0.9% | 0.9% | 0 | 0 | 0 |
| | D | 0.9% | 0.9% | 0 | 0 | 0 |
| Degraded prose, 6 | A | 15.1% | 18.6% | 8 of 101 | 7 of 41 | 27 of 68 |
| | B | 6.5% | 9.2% | 9 of 101 | 2 of 41 | 16 of 68 |
| | C | 1.0% | 0.9% | 0 | 0 | 0 |
| | D | 1.0% | 0.9% | 1 of 101 | 0 | 1 of 68 |
| Clean tables, 2 | A | 7.9% | 5.8% | 1 of 432 | 0 of 48 | 2 of 62 |
| | B | 26.2% | 26.0% | 97 of 432 | 8 of 48 | 15 of 62 |
| | C | 4.4% | 3.0% | 0 | 0 | 0 |
| | D | 4.4% | 3.0% | 0 | 0 | 0 |
| Degraded tables, 2 | A | 37.6% | 53.7% | 225 of 432 | 11 of 48 | 47 of 62 |
| | B | 53.7% | 62.4% | 278 of 432 | 24 of 48 | 54 of 62 |
| | C | 4.5% | 3.0% | 0 | 0 | 0 |
| | D | 4.7% | 3.0% | 0 | 0 | 0 |

What the residual in arm C is. I listed every word-level difference between C and the reference on all 16 pages. They are: the running footer, which the PDF's text places first and the reader places last (12 pages); the diagonal watermark, which the reader did not transcribe (4 pages); and **one real error in about 10,300 words**: on a degraded page the reader wrote "his" where the print has the misprint "bis". That is a silent correction of the source, which the fidelity rule forbids. The same reader copied "bis" correctly from the clean image. So the percentages for C above are almost entirely an artefact of where the footer sits, and its true word error on these pages is about 0.01%.

Doubt marks. C marked 41 readings as unsure and D 38, almost all on the two degraded tables. Every marked number was in fact right. On these pages the marks cost review time and caught nothing.

Tesseract confidence. Two of the eight degraded pages fell below the pipeline's review threshold of 70. The other six, with 9% to 19% of words wrong, did not. This repeats the earlier finding that confidence does not find bad pages.

### 3.2 Scanned pages (no exact reference)

62 pages compared (four more lack one arm: three pages of the 2023 document have no stored text at all, and one near-empty page gave Tesseract nothing).

| Document kind | Pages | Numbers on the page (C) | Places where stored text and C differ on a number |
| --- | --- | --- | --- |
| Guide to Medical Officers | 25 | 729 | 76 |
| Entitlement Rules 2008 | 4 | 66 | 18 |
| Entitlement Rules 2023 | 7 | 77 | 12 |
| Tribunal orders | 11 | 147 | 11 |
| Judgments | 9 | 200 | 21 |
| Gazette 1954 | 4 | 96 | 2 |
| Gazette 1993 | 2 | 36 | 3 |
| All | 62 | 1,351 | 143 |

About one number-bearing passage in ten differs between the stored text and the vision reading. C and D never differ on a number.

Against the earlier reader's lists for the 45 seen pages: I extracted 54 recorded misreadings of the form "printed X, stored Y". The printed form is present in C for 47. I checked three of the remaining seven and each was my extraction of the pair picking up extra words, the printed value being present in C; the other four are unchecked.

My own reading of high-resolution crops, for three figures where the arms disagree (AI adjudication):

| Page | Stored or Tesseract | C and D | What I read |
| --- | --- | --- | --- |
| 2023 document, annexure, monthly rate | Rs. 475 | Rs. 375 | 375 |
| Tribunal order, date of an order | 29.12.2018 (arm B) | 25.12.2018 | 25.12.2018 |
| High Court judgment, date | 74.02.2003 (stored), 2005 marked unsure by D | 28.02.2005 | 28.02.2005 |

Things the readers reported that matter for fidelity:

- A table on a skewed Guide page (limb impairment values) appears to be printed one row out of step. Both readers copied it as printed and said so. It needs a person before any figure from it is quoted.
- One reader rendered an underlined "<" as "≤". That is an interpretation of the print and should be recorded as such, not silently applied.
- Printed digital-attestation blocks on High Court pages were transcribed as text; QR codes, seals and signatures were replaced by a marker. The stored text has invented words in those places ("Beene", "sasaaee").
- A wholly Hindi Gazette page was returned as a single non-English marker. The stored text for such pages is noise.

### 3.3 Arm E, reconciliation

Arm E keeps the C text unchanged and flags every place where B disagrees. It cannot do more than that without looking at the image again, and a rule that preferred Tesseract anywhere would have made the text worse on every page with an exact reference.

- Number flags: 188 on the 62 scanned pages (about three a page); 19 pages have none; the worst page has 32.
- On the exact-reference pages every number flag was a Tesseract error, so the flags would have sent a reviewer to check correct text.
- The one real C error, "his" for "bis", was flagged, because Tesseract read the misprint correctly. That is the use of the second engine: it does not share Claude's tendency to read the word that should be there.

### 3.4 Time and cost

| Arm | Per page | Notes |
| --- | --- | --- |
| A | 2.7 s | 4 worker threads on this machine |
| B | 9.9 s | three layout passes |
| C | about 12 s elapsed, about 12,000 tokens | 2 to 3 minutes per batch of 12; batches run in parallel |
| D | about 13 s, about 13,000 tokens | |

No paid service was used; the readers ran inside the existing Claude allowance.

## 4. Method to adopt

1. Render each page at 200 dpi as two overlapping halves; add a 300 dpi crop for a table, footnote block or faint passage.
2. One vision reader transcribes from the image only, under the faithful-copy rules, marking doubt.
3. Run Tesseract on the same page and flag number and limiting-word disagreements. Treat a flag as a request for a person or a higher-resolution re-read, never as a correction.
4. Keep clean and degraded copies, or two editions, of the same page out of the same reader's batch.
5. Store per page: source SHA-256, page number, render settings, reader output, doubt marks, flags, and whether a person has checked it.
6. A person checks every doubt mark, every flag on a number that carries legal weight (rates, percentages, dates, paragraph and rule numbers), and any table the reader reports as oddly printed.

What remains for a person even after this: the method has shown no wrong number on 1,066, but that is 16 pages; the scanned pages have no independent reference; and a reader will occasionally tidy a misprint.

For the application's own offline OCR, the Tesseract findings stand on their own: 400 dpi and contrast help degraded prose, choosing the layout mode by confidence wrecks tables, and confidence does not find bad pages.

## 5. Inventory of pages needing extraction work

From the development application, 5,135 documents listed and 71,685 pages with a recorded method.

| Class | Documents | Pages |
| --- | --- | --- |
| Wholly OCR: judgments | 143 | 973 |
| Wholly OCR: tribunal orders | 173 | 1,264 |
| Wholly OCR: rules (the two Entitlement Rules files) | 2 | 166 stored, 210 in the files |
| Wholly OCR: notification | 1 | 1 |
| Pages with no text at all, inside native-text documents | | 111 |
| Native-text pages with under 50 characters | | 185 |

- OCR pages in all: 2,404. Ten are marked low confidence, all in judgments.
- **Pages missing from the stored text:** the 2023 document has 187 pages and the application holds text for 158; the 2008 Rules have 23 pages and the application holds 8. Forty-four pages of the two governing instruments are not searchable at all.
- Four Army Rules amendment notifications (1982, 1985, 1987, 1993) have 3 to 6 pages each with no text; these are bilingual Gazette issues and the empty pages are likely the Hindi half, which I have not confirmed page by page.
- 103 native-text judgments and orders have at least 30% of pages with under 50 characters; these are probably scanned pages inside a born-digital file and are not counted as OCR by the application.
- No document mixes OCR and native pages in the application's own records.

Estimated work at the measured rate: about 2,650 pages (OCR pages, the 44 missing pages, the 111 untexted pages and an allowance for the 103 part-scanned files) at 12,000 tokens is roughly 32 million tokens and about 220 reader batches. In priority order: both Entitlement Rules files (210 pages), the Gazette notifications of the Army Rules and amendments, then tribunal orders and judgments worst first.

## 6. Method applied: both Entitlement Rules files

Following the result, I ran arm C over all 23 pages of the 2008 Rules file and the first 24 pages of the 2023 file (the Rules proper and their annexures; the Guide follows from page 25). Four readers, about 2.5 minutes each, about 590,000 tokens in all.

| Measure | Value |
| --- | --- |
| Pages transcribed | 47 (about 17,600 words, 517 numbers) |
| Pages the application holds no text for | 20 (2008 file pages 9 to 23; 2023 file pages 20 to 24) |
| Doubt marks | 104 unsure, 24 illegible, nearly all on the typewritten annexures |
| Places where the stored text and the transcription differ on a number | 52, on 18 of the 27 pages that have stored text |
| Tesseract disagreements flagged for a person | 264 |

Defects in the stored text that I confirmed by reading the image myself (AI reading, not human verification):

- **2023 Rules, page 6, the worked example.** The print has ₹41,100 (₹35,900 + MSP ₹5200). The stored text reads the rupee sign as the digit 7 and gives 741,100 and 735,900. This is the passage already restricted; the cause is now known.
- **2008 Rules, page 2.** A letter date printed 18.1.2009 is stored as 18.1.2005 (the earlier reader recorded the same).
- Paragraph numbers 1 to 11 of the 2008 Rules and several of the 2023 Rules are absent from the stored text and present in the transcription.

A cross-check that is more independent than a second pass on the same image: five typewritten annexure pages are bound into both files as separate scans, and different readers transcribed each. Over about 2,070 words the two transcriptions differ in 9 places. Seven of them fall on a doubt mark, a cut page edge or a hand-altered annexure number; the other two are a single letter each in a misspelt word ("existence" against "existance", "censensus" against "consensus"), which is the tidying tendency again.

The page-level candidates are in `ENTITLEMENT_RULES_TRANSCRIPTION_CANDIDATES_2026-12-18.jsonl` (source SHA-256, page, transcription hash, doubt marks, number differences, flags). The transcriptions themselves are in the scratch area for engineering to take into the correction store. They are AI transcriptions: nothing in them is approved text until a person has cleared the doubt marks and number flags.

Correction (18 December, later). The line that stood here called pages 25 to 187 of the 2023 file "the Guide", and the table above says the application lacks text for pages 20 to 24 only. Both were wrong. The page headings show: page 1 covering letter; pages 2 to 19 the Rules; pages 20 to 35 typewritten annexures to the Rules; page 36 the Guide title page; pages 37 to 42 its contents; pages 43 to 187 its text (printed pages 1 to 145). The Guide is therefore pages 36 to 187 (152 pages), as the first qualification record said, and pages 25 to 35 (11 pages) are annexures. The application holds text for 158 of the 187 pages; the 29 it lacks are 20 to 35, 62, 63, 67, 87, 91, 92, 97, 98, 148 to 150, 180 and 187. All 163 remaining pages have since been transcribed; see `VISION_TRANSCRIPTION_PROGRESS_2026-12-18.md`.

## 7. Files

In the scratch area `fable-qual/ocrx/`: `manifest.json` (82 pages; SHA-256 begins 278e2608), `native_scores.json` (be77d398), `scan_diffs.json` (c779273e), `tess_runs.json` (5f40fe35), `inventory.jsonl` (eb86ab4b), reader outputs in `C/` and `D/`, Tesseract outputs in `A0/` and `B/`, first non-independent readings kept in `C_first/` and `D_first/`, scripts `prep.py`, `tess.py`, `score.py`, `scan_cmp.py`.
