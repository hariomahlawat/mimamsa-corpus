# Judgments with torn or unreadable text (library exp18h, in r6), 25 December 2026
Found by comparing library text with the page images. By program and AI reading; no person has checked it. The originals are sound: the defect is in the text taken from them.

| Defect | Judgments | Pages | List |
| --- | --- | --- | --- |
| **Torn:** half lines out of order | 99 | 161 | TORN_TEXT.txt (engineering session: 87 judgments, 113 pages) and TORN_TEXT_MORE.txt (reviewer: 48 further pages in 42 judgments, 12 of them new) |
| **Unreadable:** signs instead of letters | 70 | 361 | UNREADABLE_TEXT.txt; in 46 of them all pages, or all but one |

Nearly all are of the Punjab and Haryana High Court, 2023 to 2026. No judgment is on both the MORE and the UNREADABLE list.

**How it was tested**
- Torn, 36 listed pages drawn at random: 51 to 68 % of the neighbouring word pairs of the library text are found in an independent reading of the image. 36 first pages not on the list: 89 % or more, except one page of the second kind. So the first list has no false entry in the sample.
- Torn, search for more: every page of the 1,341 held judgments of that court and of 500 judgments of other High Courts was compared with the page read by position; suspicious pages were then read from the image. Four pages of two Delhi judgments were struck off: a table read cell by cell, in right order.
- Unreadable: pages with few letters in the whole library, and pages with few words in the judgments searched above, 1,032 in all, were read from the image. Listed are judgments' pages where less than half of the image's words are in the library text and the image has at least 40 words. Three images were looked at: ordinary, clean English pages.
- **Not searched for torn text:** the other judgments of other High Courts, and the Supreme Court's.

**Effect**
- In r6 the two torn and the two unreadable pages tried in the app may be quoted, without any notice.
- The unreadable judgments can hardly be found by their words. Several are about disability pension and rounding off, the field officers ask about most.

**Ruling on quoting.** These pages, and only these, are not to be quoted until repaired: a demonstrated defect, page by page, as the owner's quotation policy requires. The other pages of the same judgments stay quotable. The reason is shown, with the link to the original page.

**Marks for the restriction (next evaluation build)**
1. All 522 listed pages refuse a quotation and give the reason; the original page opens.
2. No other page changes: checked on all other pages of the listed judgments and 200 further pages drawn by the reviewer.
3. The 80 used questions: no reply changes except by the loss of a listed page.

**Marks for the repair (a later library)**
1. On 60 listed pages drawn by the reviewer, 30 of each kind, at least 95 % of the words of the image are in the new text, and at least 90 % of neighbouring word pairs agree, on every page; pages that miss this stay restricted.
2. 12 pages by eye: case number, names, dates, figures and the order at the end are right.
3. Text read from the image is marked as unverified scanner text; originals and the old text are kept.
4. The new search data are tested before use as every change of them: no needed provision lost on the 80 questions.
