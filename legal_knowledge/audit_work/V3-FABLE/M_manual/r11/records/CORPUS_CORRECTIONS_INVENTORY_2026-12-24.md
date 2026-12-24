# Unverified corpus corrections: inventory and route to a pilot library (24 December 2026)

Asked for by the owner on 24 December. Counts are read from the registers by script. "Verified" means checked against the page image by someone other than the producer; no human has verified anything listed here.

## 1. In short
The library behind the internal preview replaces the extracted text of **2,056 pages in 237 documents** with AI transcriptions. **None is independently verified and none is approved.** A signed release refuses them by design. The pilot library must therefore either carry verified text or do without these pages as quotable law.

## 2. Inventory

| Layer | Items | State |
| --- | --- | --- |
| AI page transcriptions (exp-18g register) | 2,056 pages, 237 documents | all EXPERIMENT, not independently verified |
| Army Rules 1954, typed copy against the Gazette | 132 recorded differences, 33 changing the meaning | 23 of the 33 seen by a second AI reader and 1 partly; 3 more pairs found by that reader; 4 rows settled with the owner; none approved as a text correction |
| Passage restrictions and page notices | 61 restricted pages (28 Army Rules, 21 in the 2023 Rules, 3 in the 2008 Rules, 9 judgments) | working; they warn, they do not correct |
| Metadata corrections | 28 fields | AI read from the held copy |
| Apparent faults noted since | r. 26(1), r. 116(4), Regulations para 516 and others | notices only; page image or Gazette not compared |
| Defects in the printed source | Navy Pension Regulations 1964, p. 109 | caution queued |
| Incomplete originals | 23 damaged files | held back; not a correction |

### The 2,056 pages by kind

| Kind | Documents | Pages | Sent for independent check | Weight for an Army pilot |
| --- | --- | --- | --- | --- |
| Entitlement Rules 2008 | 1 | 23 | 23 | first |
| Entitlement Rules 2023, with guide and forms | 1 | 186 | 50 | first: the rules, pp. 1 to 19 |
| Defence Ministry pension letters | 17 | 79 | 0 | first |
| Army Rules 1954, Gazette print | 1 | 53 | 27 | second |
| Army Rules amendments | 19 | 132 | 0 | second |
| AFT Guwahati judgments | 186 | 1,486 | 129 | later |
| High Court and Supreme Court judgments | 12 | 97 | 14 | later |

Four batches (433 pages, 2,718 listed differences, 373 marked critical) were prepared on 18 December. Only Batch 001 came back, in part: 138 observations, all marked unresolved. They are short extracts, not page checks (section 2a). Batches 002 to 004 have no findings. Of the 423 distinct pages sent, 243 are among the 2,056 above.

### 2a. What has been read a second time

One row per document: `CORPUS_CORRECTIONS_BY_DOCUMENT_2026-12-24.csv`.

- **Whole pages, second reader of the same model family:** both Entitlement Rules only. 2008: 23 pages, 22 pass, page 13 fails on an uncertain heading numeral. 2023: 186 pages, all pass. This is not independent verification. No second reading is recorded for the other 235 documents (1,847 pages).
- **One short extract a page, read blind by another company's model (Astra, 18 December):** 100 pages in this register: all 23 pages of the 2008 Rules, 50 of the 2023 Rules (pp. 1 to 19 included) and 27 of the 1954 Gazette print. Compared by script today: 95 extracts agree word for word. For the other five the extract image was looked at (by Fable): the transcription follows the print each time. **No error was found in 100 extracts.** An extract is a line or so; it says nothing about the rest of its page, and no page is cleared by it.
- **A person:** none.

## 3. A defect found while counting
In the preview, the 20 Army Rules notifications (185 pages) are served as ordinary PDF text, quotable, with the line that quotations are exact from the held copy. The words are the AI transcription. None is linked from the 40 test answers, but 26 of the 40 link to some AI-transcribed document, mostly the 2023 Rules, whose words are withheld. The builder has been told; it must be fixed before the owner uses the build.

## 4. Route to a pilot library

**Rule for the pilot.** A page is either (a) original extracted text, (b) corrected text verified against the image and approved, or (c) searchable only, labelled as unchecked, never quoted. Nothing else.

| Step | What | Pages | Who |
| --- | --- | --- | --- |
| 1 | Label or stop quoting unchecked text | all | Opus, now |
| 2 | Check tier 1 against the page image: 2008 Rules, 2023 Rules pp. 1 to 19, the 17 letters | 121 | a named person |
| 3 | Army Rules: confirm 31 passages where the typed copy changes the meaning (30 take the Gazette words; r. 204 is a heading slip). The owner has already ruled on 4 of the 35: r. 23(3), r. 54(4) (provisional), r. 80(2), r. 201 | 31 passages, one decision | the owner, or the named person |
| 4 | Approve what passed; enter it as APPROVED; build without experimental entries | | the owner approves; Opus builds |
| 5 | Gazette print and amendments | 185 | after the pilot library is built, unless a step 3 passage depends on one |
| 6 | Judgments: keep the original OCR, searchable and labelled | 1,583 | no check needed for the pilot |

This makes the human task **121 pages and one decision on 31 passages, not 2,056 pages**. Steps 5 and 6 do not hold up a pilot.

**How a page is checked.** The image and the text side by side; the checker marks each page right, or notes the words that differ. An AI reader of another model family may go first, so that the person sees the likely differences, but it does not replace the person.

**Still outside this route:** Regulations Vol. I and II are typed copies designated by the owner and cannot be compared with an official print, which is not held. A private store for their corrections does not exist yet.

## 5. Needed from the owner
1. A named person to check the 121 pages, and one confirmation of the 31 Army Rules passages.
2. Confirmation that judgments may enter the pilot as searchable, labelled and not quotable from corrected text.

## 6. Correction and later decisions (24 December, afternoon)
- **Correction.** The first version said that all 35 Army Rules passages still needed a decision. That overlooked the 46-row review of 18 December, which recommends the Gazette reading on 34 of the 35 and an amendment check on r. 54(4). The review names no reviewer and calls its entries recommendations, so 31 still need the owner's or a named person's confirmation. Display must quote the Gazette passage whole, never a spliced fragment.
- **Owner:** Astra checks the 121 pages as an AI reviewer (Batch 005). Human checking does not hold up the internal evaluation build, and the two statuses are kept apart.
