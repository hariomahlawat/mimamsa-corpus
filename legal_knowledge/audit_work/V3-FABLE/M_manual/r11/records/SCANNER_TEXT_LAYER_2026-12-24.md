# Scanner text taken as exact PDF text (24 December 2026)

AI and script checks, not legal review. Nothing in the library was changed.

**Fault.** Some PDFs are pictures of pages with a text layer added by someone else's scanner. The library records that text as `pdf_text`, so the application gives no warning and allows quotation as if it were the printed text.

**How it was measured.** Every `pdf_text` page with more than 200 characters in release R16-mkr3d-exp-18g was opened. A page counts when one image covers more than 60% of it. Garbling is the share of lower-case words that occur in fewer than 3 of 1,800 documents without such pages. On ordinary pages that share has a median of 0% and is below 2.4% on 95% of them.

| | Pages |
| --- | --- |
| `pdf_text` pages in the library | 69,474 |
| Of these, pictures with a text layer | 5,481, in 299 documents |
| Already replaced by a labelled AI transcription | 180 |
| **Left with no warning** | **5,301, in 295 documents** |
| Of the 5,059 with enough words to measure: over 5% unknown words | 885 |
| over 10% | 220 |

**Where it matters**
- **Code of Criminal Procedure, 1973:** all 259 pages. 128 are over 5% and 69 over 10%.
- **AFT Procedure Rules 2008, AFT Procedure and Investigation Rules 2008, AFT Practice Rules 2009, AFT salary and financial-powers rules:** part of the high figures is Hindi print misread as English letters; the English pages have fewer errors.
- **1954 Army Rules and their amendments:** 259 notification pages in all.
- **Judgments:** 4,671 pages in 244 judgments, mostly lightly affected (2,469 under 2%), including several Supreme Court Army cases.

**In answers.** On the 60 officer problems of set Y (used and unsealed), 32 of 691 passages in 26 answers came from such pages; 14 of the 32 were over 5%.

## Recommendation
1. Show the notice "Unverified scanner text (OCR)" on all these pages and in answers that quote them, and record the method as OCR. This restricts nothing and needs no owner decision.
2. Keep quotation on, as the owner's policy says. Restrict a page only when an error is seen against its image, by recorded exception.
3. Decide by the page picture, not by file name or type, when the library is built.
4. Transcribe in this order: AFT procedure rules, the remaining Army Rules notifications, the 1973 Code, then the garbled pages of the Army judgments.

## Limits
A real digital page with a large background image would be counted wrongly. A small picture page would be missed. The unknown-word share finds broken words, not a wrong word that is spelt correctly, such as a wrong year or section number. Pages with low shares can therefore still mislead.

List: SCANNER_TEXT_LAYER_PAGES_2026-12-24.csv. Tools: tools_pkg/scanner_layer_scan.py, scanner_layer_garble.py.

## Correction, same day
Some listed pages are true digital text over a court watermark or a pasted picture, not scans. Opus found 32, in five Delhi High Court files. My own test (less than half the characters drawn invisibly) finds 31 of them, in four files; they are marked in the CSV. The figures above are therefore slightly too high.

Opus's rule adds 60 pages with 200 characters or fewer, which I had left out, and gives **5,329 pages in 295 documents**. I checked the removals, not the 60 additions. On Opus's branch (e3760a0a) these pages show the scanner-text notice and stay quotable; answers to 114 seen questions are unchanged (Opus's check).

## Second check, at the owner's request (24 December)
- **The disputed page is settled.** It is page 3 of hc-delhi-2023-w-p-c-12949-2021. It has only 186 characters, so it was never on my list. By eye it is digital court text with a pasted Navy recruitment advertisement. Opus is right to leave it out. The words in the advertisement are not in the library's text.
- **Short pages: 59, not 60.** 5,301 − 31 + 59 = 5,329, which matches Opus's total. I found them with my own script and looked at every page: all 59 are scans.
- **What is wrong with them is mostly missing text, not misread text.** 56 are Gazette pages, almost all in Hindi, where only the page heading was captured. One Delhi judgment page (hc-delhi-2004-w-p-c-8573-2003, page 8) is a full English page of which about 15 words were captured. For these the notice should say that most of the page is not in the text.
