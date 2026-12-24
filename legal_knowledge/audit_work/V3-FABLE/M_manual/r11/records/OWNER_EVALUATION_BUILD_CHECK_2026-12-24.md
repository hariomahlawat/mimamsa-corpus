# Check of the owner's internal evaluation build (24 December 2026)

Build: Research Edition 2026-12-24, commit f35d6a571d2c. Tested on a copy with its own port and database, from a first start; the copy and its database are deleted. The owner's folder was not started. AI and script checks, not legal review.

| Check | Result |
| --- | --- |
| First start in a real console | prompts work; short password refused; password masked; ready about 40 s later |
| Close the window, start again | program stops in about 2 s; second start works; the account is kept |
| Pages with an AI transcription in the register | 2,056 of 2,056 carry the notice |
| Quotable among them | only the 23 pages of the 2008 Rules (recorded decision PD-QUAL-ER2008); the 185 notification pages no longer are |
| Edition note | as approved, first on the pension page, with links; desktop and phone width |
| Same answers as the tested interface (e14961e3) | 12 of 12 development cases: same passages in the same order; the only new links open page images |
| Network | the running program held connections only to this computer; the browser pages loaded nothing from outside. The network was not switched off |

## Open faults
1. **66 of 79 pension-letter pages show raw scanner text under the notice "AI transcription".** The corrections did not take effect there. The pages cannot be quoted and link to the page image.
2. The notification pages still say at document level that quotations are exact from the held copy, and their method still reads pdf_text.
3. The search model is loaded from a temporary work folder. Clearing that folder would stop the build. It must be kept or moved.
4. The build runs only on this computer; it uses its database and library in place. It is not an installation.

## One new question
Asked once, not a measurement: an injured havildar whose disability pension is refused, what can he do and by when. The first passage was about recovering overpaid family pension; two of the nine were judgments that only mention a havildar. This is how the approved search performs, not a build fault.

Not tested: Document Studio, saving work, the Manual reader, a computer without this one's data.

---

# Second build (r2), commit f193f38eb351, checked 24 December

Same method: a copy with its own port and database, from a first start; copy and database deleted. The owner had started neither build.

| Check | Result |
| --- | --- |
| File checksums | 354 of 354 match |
| 2,056 pages in the transcription register | 1,990 serve the transcription and say so; 66 serve scanner text and say so; none mislabelled |
| Quotable among them | only the 23 pages of the 2008 Rules |
| Method shown | ai_transcription or ocr, matching the text served, on every page |
| Rendered pages | letter page (desktop and phone width), 1954 and 1988 Gazette pages, 2008 Rules: right notice, original image first, nothing loaded from outside |
| Same answers as the evaluated candidate | 12 of 12 development cases, same passages in the same order |
| Search model | in the build folder; no setting points at the scratch folder |
| First start, close, second start | work; an account is kept |

Faults 1 (labels), 2 and 3 of the first check are closed. The 66 letter pages still need the library rebuild to show their transcriptions. The re-pinned register differs from the current one only in the 66 original-text hashes.

## New fault: Gazette pages with scanner text and no notice
Some Gazette PDFs carry a scanner's text layer. Pages of these files that are not in the transcription register show that text with method pdf_text, no notice, and are quotable. **44 such pages have readable English text; 19 of them have more than 3% unknown words**, by script. The worst matter most: pages 4 and 5 of the 1954 Army Rules, part of the rule 13 discharge table, show a wrong year in the page heading and broken words. A few of the 44 (2019, 2022) may be true digital text. List: UNLABELLED_GAZETTE_PAGES_2026-12-24.csv.

This was in the first build too, and I missed it: my check covered only pages in the register.
