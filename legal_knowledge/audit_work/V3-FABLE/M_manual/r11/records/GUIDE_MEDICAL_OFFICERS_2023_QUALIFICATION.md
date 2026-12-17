# Guide to Medical Officers (Military Pensions) 2023: qualification record for quotation

Date: 17 December 2026. Status: independent qualification work. Not legal validation; no authority status is assigned here.

Purpose: the owner asked for the Guide to be qualified separately from the Entitlement Rules it is bound with, so that it can be quoted with its page if it passes completeness, extraction-accuracy and source-authority checks. The unread or unqualified parts of the Rules stay restricted.

## 1. The held file

| Item | Value |
| --- | --- |
| Corpus document | `rules-entitlement-casualty-pension-disability-2023` |
| Source | Department of Ex-Servicemen Welfare, Ministry of Defence: https://desw.gov.in/sites/default/files/Entitlement%20Rules%202023.pdf |
| Retrieved | 2026-12-16T14:24:29Z, HTTP 200, 49,925,674 bytes |
| sha256 | `68bd4f3b1b8a648ffa91c68e770a290598795ab1cae1b145070451a7fd3a13e6` (equals the hash the development app reports for its copy) |
| Pages | 187, scanned images, no text layer |

## 2. Parts of the file

| PDF pages | Part | State proposed |
| --- | --- | --- |
| 1 | Covering letter, F.No. 16(3)/2023/D(Pen/Pol)/Vol-II, dated 21.09.2023, signed by an Under Secretary | Part of the Rules portion: restricted until checked |
| 2 to 19 | Appendix I, Entitlement Rules 2023 | Restricted until checked (not examined here) |
| 20 to 35 | Annexures to the Rules; no text in the app | Restricted; low-confidence OCR, needs human reading |
| 36 to 187 | Appendix II, Guide to Medical Officers (Military Pensions) 2023, Chapters I to VII | Candidate for quotation, subject to sections 3 to 5 |

## 3. Completeness of the Guide part (pages 36 to 187)

- **Title page** at PDF 36 names Appendix II and the same letter number and date as the covering letter.
- **Contents** at PDF 37 to 42. The last entry is Guide page 145.
- **Body** from PDF 43. The last PDF page, 187, is printed 145.
- **Pagination:** Guide page N is PDF page N + 42. Printed numbers checked at nine points across the body all agree. Not every page number was read.
- **Pages with no text in the app** inside the Guide: 62, 63, 67, 87, 91, 92, 97, 98, 148 to 150, 180, 187. All were viewed; all carry content (forms, certificates, figures), none is blank.

Result: complete by its own contents list and pagination. Limitation: a missing leaf between two checked points that happened to be re-numbered would not be detected; the nine-point check makes this unlikely, not impossible.

## 4. Extraction accuracy

Not yet done. It needs the per-page text the app holds for pages 36 to 187, which the user-facing routes do not expose.

Plan, fixed before seeing that text:

- **Sample:** 20 pages by seeded draw from the 139 Guide pages that have text, plus pages 47 and 48 (already used in testing).
- **Check:** each sampled page read against its image at 130 dpi. Record words wrong, words missing, numbers wrong, and tables or lists whose order is broken.
- **Pass mark proposed:** no wrong or missing number, no dropped line, and word errors under 1 in 100 on every sampled page. A page that fails is listed; three or more failing pages fail the part.
- **The 13 text-less pages** stay pointer-only whatever the result.

Preliminary only: the text of pages 47 and 48 seen in the answer test read correctly against the images apart from one letter confusion in a capital.

## 5. Source authority (what the file itself shows, nothing inferred)

- **Publisher:** the file is served from the official site of the Department of Ex-Servicemen Welfare.
- **Instrument:** a Government of India letter addressed to the Chief of the Defence Staff and the three Service Chiefs. It states an effective date of 21 September 2023, says it is in supersession of previous orders and rules on the subject, and says it issues with the concurrence of the finance side.
- **The Guide** is Appendix II to that letter.
- **Not shown by the file:** any Gazette publication; any later amendment or withdrawal; anything on cases that arose before the effective date.
- **Not decided here:** which edition (1982, 2008 or 2023) governs a given case; the legal weight of a guide addressed to medical officers. Both stay with a legal reviewer. The corpus status for this document should remain as the established process sets it; this record supports quoting what the Guide says, with its page and edition, and nothing more.

## 6. What an answer may do if the part is cleared

- Quote a Guide page that has text, naming the edition and the Guide page number beside the PDF page.
- Say that earlier guides are not held.
- Not state that the Guide governs a particular claim.

## 7. Extraction-accuracy result (17 December 2026, night)

The plan in section 4 was carried out on the text the development app serves for this document (per-page text route, method recorded by the app as OCR, none of the pages flagged low confidence).

- **Sample:** 20 pages drawn with a fixed seed (the first eight hex digits of the file hash) from the 137 text pages other than 47 and 48, plus 47 and 48: PDF pages 37, 40, 41, 42, 47, 48, 56, 74, 85, 90, 100, 110, 123, 130, 137, 145, 154, 155, 159, 160, 166, 176.
- **Reader:** an independent AI reader compared each page's text with its 130-dpi image and applied the pass rule. I then checked one reported number error myself against a 200-dpi image and confirm it. This is AI reading, not human proofreading.
- **Result: 7 pages pass, 15 fail. The part fails the pass mark (three failing pages).** Read leniently (letter labels not counted as numbers) it is 9 pass, 13 fail.
- **Where the errors are:**
  - Contents pages (37, 40, 41, 42): wrong page and paragraph numbers on every one.
  - Tables and forms (74, 85, 137, 155, 159, 176): cell values lost or wrong; one dropped line; on 176 eight wrong values and a moved row.
  - Numbers in running text: on 137 a worked example's composite percentage is wrong in the text (confirmed by me); on 100 a letter number has a wrong first digit; on 154 the "at least" and "at most" signs are lost and one became a digit.
  - Paragraph and sub-paragraph labels (47, 90, 100, 123, 130, 154): for example a third item labelled as a second.
  - Roman numerals are regularly misread.
- **Where it is clean:** running prose. Pages 48, 110, 145, 166 have no number error and at most one trivial word difference; 56 and 160 are complete but interleave table columns.
- **Not flagged by the pipeline:** all 22 pages are served as ordinary confidence, so the confidence flag does not find these pages.

### Recommendation

1. Do not clear the Guide for quotation on the present text. An answer quoting it could carry a wrong percentage or paragraph number with nothing to warn the reader.
2. Keep it searchable for discovery, as now, with the page image one click away; the image is right where the text is wrong.
3. If quotation is wanted, the route is a second extraction at higher resolution with table handling, then the same sample re-read plus a fresh sample, and human proofreading of every table, contents and form page. Prose-only pages could be cleared page by page after a human reads them; the per-page-range state asked of engineering makes that possible.
4. The same check should be run on any OCR document before it is made quotable: the per-page confidence flag did not catch a single failing page here.

Scratch evidence (outside the repository): per-page report, sha256 aee3d29e985844ad2bf28dd99afe29bb2c1d519484d0d46c50fbd1ad942cc361.
