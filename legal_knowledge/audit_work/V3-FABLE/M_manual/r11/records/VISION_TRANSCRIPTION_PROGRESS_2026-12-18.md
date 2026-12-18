# Vision transcription: progress record, 18 December 2026

Fable, working under the owner's instruction to transcribe the remaining Guide pages, then the Army Rules Gazette notifications, then the rest of the OCR-derived corpus. All transcriptions are AI readings of the page images. **None is human-verified**, and a second Claude reading would not count as independent verification. Transcription text is kept in the research scratch area. Only manifests (page, source SHA-256, transcription hash, counts, doubt marks and short number differences) are committed.

Method: each page is rendered at 200 dpi as two overlapping halves. A separate reader is given only those two images and no machine text, and copies the page as printed. It marks uncertain readings as `[?…?]` and unreadable ones as `[illegible]`. A Tesseract reading at 400 dpi, never shown to the readers, then flags numbers that differ. Up to this record every page was read by Claude Fable 5.2. Once the Fable allowance ran out, the session moved to Claude Opus 5.5. Each row's `transcribed_by` field says which model read the page.

Before using Opus 5.5 readers, I checked them on the eight degraded born-digital pages from the comparative experiment, which have exact reference text. The results:

| Reader | Numbers wrong or missing | Word error rate | Doubt marks |
| --- | --- | --- | --- |
| Opus 5.5 | 0 of 533 | 1.37% | 10 |
| Fable 5.2 (same pages, same prompt) | 0 of 533 | 1.39% | 41 |
| Stored application text | 233 of 533 | 26.0% | — |

The residual word error is footer and watermark placement. Opus marks fewer doubts, so the Tesseract number flags matter more for its pages. Eight pages is a small sample. It shows the change of model does not degrade accuracy on this material; it does not prove the two models are equal.

## 1. Page boundaries of the 2023 file (corrects my earlier report)

| PDF pages | Content |
| --- | --- |
| 1 | Covering letter |
| 2–19 | Entitlement Rules 2023 |
| 20–35 | Typewritten annexures to the Rules |
| 36 | Guide to Medical Officers: title page |
| 37–42 | Guide: contents |
| 43–187 | Guide text (printed pages 1–145) |

The Guide is pages 36–187 (152 pages), as the first qualification report said. My "25–187" was wrong: pages 25–35 are annexures. The application holds text for 158 of the 187 pages. The 29 pages it lacks are 20–35, 62, 63, 67, 87, 91, 92, 97, 98, 148–150, 180 and 187.

## 2. 2023 file: all 187 pages transcribed

File: `ENTITLEMENT_RULES_2023_FILE_TRANSCRIPTION_CANDIDATES_2026-12-18.jsonl` (187 rows; copy SHA-256 `68bd4f3b…`).

| Part | Pages | Words | Numbers | Doubt marks | Illegible | Pages with no stored text |
| --- | --- | --- | --- | --- | --- | --- |
| Letter and Rules | 1–19 | 8,432 | 181 | 0 | 0 | 0 |
| Annexures | 20–35 | 4,955 | 235 | 84 | 19 | 16 |
| Guide | 36–187 | 46,599 | 4,259 | 37 | 12 | 13 |

On the 158 pages that do have stored text, I counted the numbers printed on each page and checked which of them the stored text lacks (ignoring order):

- **Rules (pages 2–19):** 19 of 181 are missing, on 6 pages.
- **Guide:** 401 of 3,145 (12.7%) are missing, on 67 pages.

The missing numbers are concentrated in tables:

| Page | Missing / printed |
| --- | --- |
| 163 (aphasia-score table) | 120 / 245 |
| 147 | 46 / 261 |
| 140 | 36 / 98 |
| 141 | 25 / 149 |
| 142 | 18 / 74 |
| 179 | 13 / 89 |
| 138 | 9 / 70 |

I checked page 163 against the image myself. The vision reading matches the print, while the stored text drops decimal points ("776" for 77.6), misreads digits ("O7.8" for 97.8, "54.0" for 84.0, "2.3" for 25.3) and loses row 1's label. This is the kind of numerical table a percentage assessment depends on.

The 13 Guide pages with no stored text include three dense number grids: pages 148 and 149 (about 350 and 430 numbers) and page 150.

Pages the readers named for a person:

- 138 (the table appears printed one row out of step);
- 141, 147–150 and 163 (dense grids);
- 153 and 154 (underlined < and > signs);
- 156 and 184 (pairing of values with rows);
- 180 (shaded figure);
- 187 (burns diagram);
- 20–35 (poor typescript).

## 3. Army Rules Gazette notifications

21 notifications, 315 pages: the 1954 notification (88 pages) and 20 amendment notifications from 1961 to 2022.

- **Transcribed:** 238 pages, comprising all 88 pages of the 1954 print and 150 of the 227 amendment pages.
- **Not transcribed:** 77 pages. 71 had too little English text in the text-layer screen to be worth reading (most are Hindi pages), and 6 have no text layer at all.

Results are in `ARMY_RULES_GAZETTE_TRANSCRIPTION_CANDIDATES_2026-12-18.jsonl` (238 rows; each row's `doc_id` names the notification).

Comparison with the text layer the application stores:

| Notification | Words read by vision but missing from the text layer | Numbers missing |
| --- | --- | --- |
| 1954 | 1.7% | 8.6% |
| Amendments | 9.6% | 9.8% |

The table does not show which reading is right. My one check on an image (2023 file, page 163) favoured the vision reading.

Doubt marks: 97 on the 1954 pages and 341 on the amendment pages. The amendment pages are often in broken type and set in two columns of Hindi and English.

## 4. Army Rules typed copy: second check against the Gazette

I re-ran the three-way comparison (typed India Code copy, Gazette, provision text from the Manual), using the vision transcription of the 1954 Gazette instead of its OCR text:

- **Rules aligned:** 145, up from 132.
- **Earlier rows:** 107 of the 109 rows reappear with the same Gazette reading. I confirmed the other two (rule 80) by reading the transcription of Gazette page 29.
- **New rows:** 23 typed-copy errors not found before.

The corrected list is `ARMY_RULES_CORRECTION_CANDIDATES_V2_2026-12-18.jsonl`, with 132 rows on 77 pages in 75 rules:

- 33 change meaning or reference (previously 26);
- 97 are typing errors that leave the sense unaffected;
- 2 are spelling variants.

All 132 rows are supported by both the Gazette transcription and the Manual text.

The new rows that change meaning:

| Rule | Typed copy page | Typed copy | Gazette |
| --- | --- | --- | --- |
| r.11 | 7 | "an" | "any" |
| r.12 | 8 | (three words omitted) | "transmission of the" |
| r.13 | 9 | "belongings" | "belongs" |
| r.13 | 9 | "to" | "in" |
| r.13 | 10 | "are" | "or" |
| r.54 | 91 | "provided" | "proved" |
| r.72 | 117 | (word omitted) | "of" |

These are errors in the source copy, not extraction errors. Under the fidelity rule they are recorded and restricted, not silently corrected. Engineering has agreed to that handling.

## 5. Remaining OCR corpus: what actually needs work

The inventory shows 316 judgments and orders with OCR pages (2,237 pages).

**Correction.** An earlier version of this section called 121 Punjab and Haryana High Court judgments "born-digital". That was wrong. Engineering checked the raw files: they have no PDF text layer, so they are image-only scans of typeset judgments. My basis had been one page whose stored text matched the image.

I then measured a sample of 25 pages from four documents. Three are P&H judgments (17 pages) and one is a Guwahati Tribunal order (8 pages). The file is `HC_SCAN_SAMPLE_TRANSCRIPTION_CANDIDATES_2026-12-18.jsonl`.

- **P&H pages:** stored text lacks 41 of 5,137 words (0.8%) and 19 of 483 numbers (3.9%). Almost every number difference is in one place: the neutral-citation stamp printed in the margin beside the QR code, which the stored text garbles on every page (for example "PHHG" for PHHC). The body text matched. The neutral citation therefore cannot be taken from the stored text of these files.
- **Guwahati order in the sample:** stored text lacks 92 of 2,041 words (4.5%) and 16 of 221 numbers (7.2%).

So the P&H scans are a low priority for body-text correction. Their margin citation needs reading from the image. The 195 documents ranked as scanned (1,566 pages, mostly Guwahati Tribunal orders) remain the priority.

I ranked these 195 by:

1. low-confidence pages first;
2. then High Court and Supreme Court documents;
3. then density of numbers and pension, disability, percentage and amount terms.

**All 195 ranked documents are transcribed:** 1,566 pages, in `SCANNED_JUDGMENT_TRANSCRIPTION_CANDIDATES_2026-12-18.jsonl`. Each page was read once, by Claude Opus 5.5, from the page image. These are AI transcriptions and have not been independently verified.

On these pages, the stored text lacks 16,076 of 298,876 words (5.4%) and 2,264 of 24,565 numbers (9.2%). This is a bag-of-words count against the vision text: it measures loss, not the exact error. The transcriptions carry 148 doubt marks.

Readers copied apparent misprints as printed and listed them in the batch notes. Examples are a year printed 2027 where 2017 is meant, a citation printed "(2008) 8 SCC 6481", and order sheets saying a matter "could be heard today" where "not" appears to be missing. Two different readers, working on different pages of one document, found that last wording on seven pages. These are candidate published-source defects. They are not corrections, and none has been verified.

The highest-risk 60 pages are in Verification Batch 002 (`verification/BATCH_002/`), with the Punjab and Haryana identity items.

The next 80 highest-risk pages, from 43 documents, are in Verification Batch 003 (`verification/BATCH_003/`). Selection used the same risk score, excluded every page already in Batches 001 and 002, and took at most 3 pages per document. Its Part B lists 523 discrepancies: 40 critical (a negation or modal word differs), 462 material and 21 routine. From this batch on, each finding carries `misleading_if_quoted`, so that a published-source defect can be kept quotable with a visible note unless the verifier marks it misleading.

**Durable copies on Hugging Face.** Engineering uploaded four sets to the private corpus dataset. Each was re-downloaded at its own commit and compared by SHA-256:

| Set | Dataset path | HF commit |
| --- | --- | --- |
| Preservation archive a | `derived/fable-vision-transcriptions/2026-12-18/` | `63a899f23be158bb79a957f0d61ce68a6dabcaca` |
| Preservation archive b | `derived/fable-vision-transcriptions/2026-12-18b/` | `1aa405645345fb235fea11ae79fa0abdc7d3ff39` |
| Verification Batch 001 | `derived/verification/batch_001/` (comparison part in `sealed/`) | `a0c75705ccf984931eaeabc9f8206c6759e9ba69` |
| Verification Batch 002 | `derived/verification/batch_002/` (comparison part in `sealed/`) | `1fe3166dbd850bbafc7c6a8cf12209ce0669445f` |
| Preservation archive c (cumulative; all 1,566 judgment pages) | `derived/fable-vision-transcriptions/2026-12-18c/` | `38af6438621588a5477082218d35e987e81cb2e9` |
| Verification Batch 003 | `derived/verification/batch_003/` (comparison part in `sealed/`) | `cb75362bee2ef6391fc345922d7ff66c65b4be82` |

- I checked the Batch 002 and Batch 003 checksum files on the dataset myself: they match the zip hashes in `verification/BATCH_002/` and `verification/BATCH_003/`.
- In archives a and b the work zip was rebuilt without four files held back for owner decision PD-HF-01, so its outer hash differs from my local zip. Each archive's `INNER_MANIFEST.csv` lists the original hash of every member.
- Archive c (local zip sha256 `d3e0afb1…`, 6,229 files, restoration test 0 mismatches) supersedes a and b as the complete copy. On the dataset it holds 6,226 members, because the held-back files are excluded.

**Gazette pages not transcribed earlier (section 3).** All 77 have now been classified from the image, in `GAZETTE_REMAINING_PAGE_CLASSIFICATION_2026-12-18.jsonl`. The `ai_description_not_source_text` field is the reader's description, not Gazette text.

- 6 are blank.
- 1 is English only: a note listing the principal rules and the amending notifications. It is now transcribed.
- 27 are Hindi or bilingual pages of the Army Rules amendments themselves. Their English text was already transcribed from the facing pages; I checked that the amended rules each page names (for example the 1993 changes to rules 16A, 22, 59A and 170, and the new Forms 1-A and 1-B) are present in the English transcription. They are deferred as duplicates.
- 43 are Hindi or bilingual pages of unrelated Ministry of Defence recruitment rules printed in the same Gazette issue. They are deferred as outside scope. Any English on them (mostly running heads) has been transcribed.

No page was found to carry Army Rules material that exists only in Hindi, so no Hindi transcription was needed. This is an AI classification and has not been independently verified.

## 6. Fresh-60 results by arm (key released by engineering after the grades were fixed)

Grades file SHA-256 `0ed1131b…`; key file SHA-256 `1e29b69e…`. Each row covers 60 packs.

- A: every must-have item present.
- C: incomplete.
- N: nothing usable.

| Arm / pack | A | C | N | Unrelated items / all items |
| --- | --- | --- | --- | --- |
| X / app | 17 | 36 | 7 | 111 / 142 |
| X2 / app | 21 | 32 | 7 | 104 / 137 |
| X2R / app | 19 | 34 | 7 | 67 / 97 |
| K / app | 8 | 45 | 7 | 69 / 88 |
| KS / app | 15 | 38 | 7 | 80 / 108 |
| X / gold | 45 | 15 | 0 | 115 / 178 |
| X2 / gold | 60 | 0 | 0 | 97 / 166 |
| X2R / gold | 58 | 2 | 0 | 51 / 118 |
| K / gold | 21 | 39 | 0 | 70 / 109 |
| KS / gold | 42 | 18 | 0 | 74 / 136 |

Retrieval is the limit. With gold-first packs, X2 scores 60 of 60; as retrieved, it scores 21. The statement arm (K) is weakest even with gold packs. The KS rows are not blind.

## 7. Limits

- **No human verification.** All readings are by AI, and the doubt marks and number flags need a person.
- **Fidelity risk.** Readers occasionally tidy misprints; the Tesseract flags catch some of these, not all.
- **Uncounted Hindi text.** Hindi text is marked, not transcribed.
- **Counts are not a correctness rate.** The "missing from stored text" counts compare word and number lists without regard to order. They measure how much differs, not which reading is right.
