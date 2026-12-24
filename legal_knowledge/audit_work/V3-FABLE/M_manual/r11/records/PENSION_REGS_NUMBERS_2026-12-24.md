# Pension Regulations for the Army, Part II (2008): regulations joined under earlier numbers (24 December 2026)

**Fault.** The splitter does not read a number that stands alone on its line as a heading. My own count, by a separate script from the page text: **67 of the 105 regulations** are stored inside an earlier one (Opus: also 67). For all 67 the application now names the page I found. The quoted words match the stored page text; the regulation number shown with them can be wrong. It affects the owner's present build.

Pages as numbered in the application (the printed page number is ten lower on the pages I read):

| Page | Number shown | Right number |
| --- | --- | --- |
| 15 | 9 | 10 |
| 16 | 11 | 12 |
| 19 | 19 | 20 |
| 64 | 53 | **66** |
| 80 | 86 | 89 |

**Correction.** Opus reported 55 for page 64, and I passed it to the owner without checking. Regulation 55 starts on page 54. Page 64 is regulation 66, on adjudicating disability claims (whether attributable to service). Pages 16, 64 and 80 are read on the page text; 15 and 19 agree with my count of headings only.

## The stopgap (db73cfcb), checked on the 80 questions against 2f3b656b
| Check | Result |
| --- | --- |
| Same passages, all with a pack | 80 of 80 |
| Wrong numbers under passages | 0 left by my check (there were 2). The line now says the text may go on and links to the page |
| New folds | 6 answers, 5 places, all read on the page, all right: Rule 9 "Duty" (2008 Entitlement Rules, in 2 answers), Army Rule 68, Regulation 465A, Navy regulation 372, section 153AA IPC |
| Folds lost or changed | none |
| Parts exact; restricted pages | 417 of 417; none |
| Critical word groups in the fold | 34 of 44 (31 before) |
| Pages of single regulations | a joined regulation gives its page; the earlier one warns. Checked for all 105 |

Cost: one correct number is no longer shown (section 22 in the held copy of the Tribunal Act; it is printed in the passage itself). Four folds, not three, are correct ones lost or refused so far if paragraph 726 in Opus's set is counted.

**It is a stopgap.** Search by meaning still treats these 67 as parts of other regulations, and pensions are among the weakest subjects in the sealed test. Repairing the split changes the search data, which the owner has told us to keep. So it is a separate candidate with its own evaluation, not part of the next build.

## Last comparison before the build: c6b34409 (fold, safety fix and number fix together)
Codex found that a heading with a bare number ("16", then "Hearing") could be run over. My checks could not see that; a wider one (fold_barecheck.py) finds five of five planted faults and nothing in the 354 folds of db73cfcb or the 353 of this version.

| Check on the 80 questions | Result |
| --- | --- |
| Same passages; pack | 80 of 80; 80 of 80 |
| Names changed; new folds | none; none |
| Folds changed | 4 shorter, 1 gone. All five held correct text |
| Exact parts; restricted pages | 407 of 407; none |
| Critical word groups in the fold | 34 of 44 |

**What the shorter folds leave out:** Army Rule 186 (3 answers) stops after the first line of its table of prices, so sub-rule (2) is no longer in the fold. Rule 5 of the Tribunal's Investigation Rules stops before sub-rule (5). Both are marked as stopping early and link to the whole. Navy regulation 136 has lost its fold and keeps the old line. This is the cautious side of the error and is accepted.

**Accepted for the new evaluation build**, subject to Codex, the full tests and my check of the build itself.

## Numbers skipped in all documents
Opus sorted 408: 126 real provisions in 9 documents, 4 repealed sections, 278 not provisions. I read 25 of the 278 on their pages (14 blank numbers, 5 contents lines, 6 table rows): all 25 are sorted rightly. The 126 are not checked by me beyond the 67 in the Pension Regulations.
By Opus's account, not checked by me: the held copy of the CrPC 1973 has only 147 units, from a poor scan, and the Tribunal's Procedure Rules 2008 have 18 units with 27 numbers skipped. These need better text, not only a better split.
