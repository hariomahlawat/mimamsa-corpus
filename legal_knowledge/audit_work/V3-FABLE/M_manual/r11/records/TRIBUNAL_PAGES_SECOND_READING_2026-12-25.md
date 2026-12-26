# Second reading of 30 transcribed Tribunal pages (AI reading, not legal review)
The engineer's transcription of the English pages of three Tribunal instruments was compared with the page images by four fresh reader agents: Procedure Rules 2008, pages 23 to 47; Investigation Rules 2008, pages 3, 4, 5 and 7; Amendment Rules 2011, page 2.

- **Read in full:** 30 of 30 pages. **Differences in a word or number: none.** Differences that matter: none.
- Two faint marks remain unsure: page 30, rule 11(1)(iii), and page 32, heading of rule 12. The rest is running heads, press marks and printed blanks.
- Page 24 is a second scan of page 23 and must not be divided into rules twice.
- **Limit:** the readers saw the transcription beside the image and belong to one model family. A control with planted errors tests whether this method finds errors; its result follows.

## Control
A fifth reader had the same instructions for a copy of eight of these pages with 15 planted errors (amounts, days, "not", "may", "and" for "or", rule references, one silent correction of a printing error) and was not told of them. **It found all 15 and reported nothing false.**

**Conclusion:** the transcription of these 30 pages can go into the register as a candidate, read twice by AI. It is not checked by a person, and both readings come from one model family.

## A person's check is now a condition for production (26 December 2026)
Engineering session's finding: a production library takes approved corrections only, and the build check of PR 218 refuses a library without all 30 corrected pages. So **no production library can be built until these 30 pages are approved.** The earlier list for a person (121 pension pages) did not contain them.
Prepared: an offline comparison sheet for exactly these 30 pages with a guide, in the owner's folder for internal builds (Check-Sheets-Tribunal-30-pages; sheet SHA-256 584e11ffd105cb71540953cd58e476ebb9d29a3e6f3e2fd84a0aa5f36ac99783). The originals were matched to the register by hash. Tried in a browser: 30 images and 30 texts load, a difference without a note is refused, the place is kept after a reload, and the saved result is read by tools_pkg/read_human_checks.py. **No page has been checked by a person.**
Pages for a person before production: 151 (121 pension, 30 Tribunal). The other 167 pages of the 2023 Rules only if there is time.
