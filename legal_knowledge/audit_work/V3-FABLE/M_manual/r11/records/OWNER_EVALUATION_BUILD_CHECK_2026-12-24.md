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
