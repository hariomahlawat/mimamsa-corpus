# Morning report: vision transcription overnight, 18 December 2026

Fable (research and evaluation). This report follows the headings of the 17 December directive.

Every transcription below is an AI reading of the page image. None is independently verified. An agent's recheck of its own work is self-audit, not verification. The detail is in `VISION_TRANSCRIPTION_PROGRESS_2026-12-18.md`.

## 1. Work actually completed

- **Guide boundary reconciled.** The Guide to Medical Officers is PDF pages 36 to 187 of the 2023 file. Pages 20 to 35 are annexures to the Rules. The earlier "25 to 187" was my error, and the experiment record now says so.
- **2023 Entitlement Rules file:** all 187 pages transcribed from the page images (Rules, annexures and Guide).
- **Army Rules Gazette:** 238 of 315 pages transcribed. These are all 88 pages of the 1954 notification and 150 amendment pages. The other 77 are Hindi or blank.
- **Army Rules typed copy:** errors rechecked against the Gazette transcription. The list grew from 109 to 132 rows.
- **Scanned judgments and orders:** 60 of the 195 ranked scanned documents, 517 pages.
- **Punjab and Haryana sample:** a 25-page sample that tests my earlier "born-digital" claim. The claim was wrong and is withdrawn (section 4).
- **Fresh-60 results:** graded by arm, after engineering released the key.
- **5396 build:** the 64 questions and 40 cases were re-run on Opus's new build. This found an enforcement defect (section 7).

## 2. Documents and pages examined

| Set | Pages read from images |
| --- | --- |
| 2008 Entitlement Rules file (earlier batch) | 23 |
| 2023 Entitlement Rules file | 187 |
| Army Rules Gazette (1954 and amendments) | 238 |
| Scanned judgments and orders (60 documents) | 517 |
| Punjab and Haryana sample (4 documents) | 25 |
| Reader calibration pages | 8 |
| **Total** | **998** |

Tesseract was run as a second reading on every transcribed page. Its job is to flag numbers where the two readings disagree; it does not decide which reading is right.

## 3. Comparative OCR results

**Calibration.** The eight degraded pages that have exact reference text were used to compare readers:

| Reader | Numbers wrong (of 533) | Word error rate | Doubt marks |
| --- | --- | --- | --- |
| Opus 5.5 vision | 0 | 1.37% | 10 |
| Fable 5.2 vision | 0 | 1.39% | 41 |
| Stored app text | 233 | 26.0% | — |

**What the stored text lacks** (bag-of-words count against the vision reading):

| Set | Words missing | Numbers missing |
| --- | --- | --- |
| 2023 file, Guide pages with stored text | — | 401 of 3,145 (12.7%) |
| Gazette, 1954 notification | 1.7% | 8.6% |
| Gazette, amendments | 9.6% | 9.8% |
| Scanned judgments (517 pages) | 6.9% | 11.4% (1,198 of 10,551) |
| Punjab and Haryana sample | 0.8% | 3.9% |

The worst case is the 2023 file's page 163, a table, where 120 of 245 numbers are missing from the stored text. I checked that page against the image myself: the vision reading was correct.

## 4. Material defects identified and corrected

Nothing is corrected in the master corpus. Correction is engineering's job after a person clears each candidate. What exists now:

- **2023 file:** 187 page candidates. Engineering imported 186 as PROPOSED (one was identical to the stored text), with the table pages (163, 147, 140, 141, 142) first in the review order.
- **Army Rules typed copy:** 33 rows change meaning or a reference. Examples:
  - r.54 has "provided" where the Gazette has "proved".
  - r.12 omits a phrase.
  - r.13 has "belongings" for "belongs".
  - r.23 omits "not", found earlier.

  Engineering restricted the 28 affected pages from quotation. They are treated as typed-copy errors to record and restrict, not to correct silently.
- **Punjab and Haryana scans (my error, corrected).** I had called 121 of these judgments born-digital. They are image-only scans.
  - The sample shows the body text in their stored copy is accurate.
  - The neutral-citation stamp printed beside the QR code is garbled on every page. The neutral_citation field must not be taken from the stored text of these files.

## 5. Documents and pages remaining

- **Scanned judgments and orders:** 135 of 195 ranked documents, roughly 1,050 pages.
- **Gazette:** 77 pages not transcribed (71 mainly Hindi, 6 blank), listed in scratch.
- **Lower priority:** the OCR text of the 132 Punjab and Haryana scans. Their body text measured well; only their margin citations need reading from the image.

## 6. Corrections integrated into the master corpus

None by me. Engineering holds the following as PROPOSED or restricted, not applied:

- 2023 file: 186 PROPOSED transcriptions.
- Earlier Entitlement Rules work: 47 PROPOSED transcriptions.
- Army Rules: 28 restricted pages (policy register 7b29f67b on the 5396 build).

## 7. Measured retrieval and answer-quality improvements

**No improvement from the transcriptions is demonstrated yet.** None has been applied to a build.

**The 5396 build** (mkr3d library, planner model off, so not directly comparable with 5393) was measured on the 64 questions and 40 cases:

- **Defect:** 14 of 104 replies come back empty. The message says the sources changed while the answer was being prepared. That is false, and retrying gives the same result every time.
- **Cause:** in 13 of those 14, the earlier evidence included one of the 28 restricted Army Rules pages; this holds for only 2 of the 90 replies that still answer. A restricted page appears to wipe the whole answer, when it should be shown with its defect label and a link to the original page. Reported to engineering.
- **Recall:** expected Act and Rules provisions found fell from 51/160 to 47/160 on the questions and from 29/176 to 24/176 on the cases.
- **Quotation:** every evidence item is now a quotation; before, about half were discovery-only.
- **Speed:** median reply time is 0.3 s, against 9.6 s with the planner.

**After engineering's fix (PR 150, 5396 restarted with the same settings), I re-ran all 104:**

- 0 empty replies (was 14), and 0 "sources changed" notices.
- The 16 items from restricted Army Rules pages are now shown as discovery text, each with page_restricted set to the reason code (WORDING_DIFFERS_FROM_GAZETTE) and the page-defect notice.
- **Act and Rules provisions found:** 52/160 on the questions (5393 had 51) and 27/176 on the cases (5393 had 29).
- **Other expected instruments found** on the cases: 27/52 (5393 had 28).
- **Median reply time:** 0.5 s on the questions and 1.4 s on the cases.

So the drop in provisions found was the defect. Retrieval on the planner-off build is level with the planner build. It is not better.

**Fresh-60 by arm:**

| Arm | Against the app's evidence pack (A/C/N) | Against the gold provisions (A/C/N) |
| --- | --- | --- |
| X2 (best) | 21/32/7 | 60/0/0 |
| X (current) | 17/36/7 | 45/15/0 |

The same 7 questions get nothing usable in every arm, so retrieval, not answer writing, is the limit.

## 8. Processing time and resource consumption

- About 90 reader agents, each about 11 pages, about 90 to 130 seconds and about 140k tokens. That is roughly 12 to 13 million tokens of reading in all.
- No paid services were used and nothing was sent outside.
- Scratch images take 518 MB. Disk free: C: 12 GiB, E: 12 GiB, both above the 8 GiB floor.
- The Fable 5.2 allowance ran out mid-run (it resets on 23 December). Later batches used Opus 5.5 readers after the calibration above. Each row records which model read it.

## 9. Estimated remaining workload

- **Scanned judgments:** about 95 batches, roughly 13 to 14 million tokens at the current rate.
- **Person review, the larger cost:**
  - every doubt mark (2023 file 121; Gazette 438; judgments 55);
  - every Tesseract number flag (2023 file 615);
  - the table pages of the Guide.

## 10. Commits, PRs and reproducible evidence

Branch `claude/v3-fable-corpus-qualification`. Commits:

- d126ff6f: comparative experiment.
- 5635bb88: 2023 file, Gazette, Army Rules V2.
- 98a3fe59: reader calibration.
- 9fdf0613: first 384 judgment pages and the Punjab and Haryana sample.
- One further commit: 517 judgment pages and this report.

Records are in this folder; each row names the source copy SHA-256, the page, the transcription file's SHA-256 and the reader model. There is no PR; signing and release stay on HOLD.

## 11. Outstanding dependencies

- The 5396 restriction defect is fixed (PR 150) and re-measured (section 7). PR 150 still needs acceptance by the usual route.
- Engineering: decide how proposed transcriptions enter a build.
- A competent person to clear the PROPOSED rows before any are applied.

## 12. Decisions genuinely requiring owner intervention

1. **Human reader.** Who reviews the doubt marks, number flags and Guide table pages before engineering applies a correction? Until someone is named, every row stays PROPOSED.
2. **Reader model.** Whether you accept Opus 5.5 readers for the rest of the transcription, as the calibration supports, or want it to wait for Fable after 23 December. Safest reversible course adopted: continue with Opus, with the model recorded on every row.
3. **Hindi Gazette pages (77).** Whether these should be transcribed at all. They are currently left out and listed.
