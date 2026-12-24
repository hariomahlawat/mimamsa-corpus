# The 237 corrected documents: independent check and proposed order of admission (night of 24–25 December 2026)
By script, from the register of corrections and the library itself. Not a legal review; no person has checked any text.

## 1. The inventory is right about the register and wrong about the library
| | Documents | Pages |
| --- | --- | --- |
| Register of corrections (all EXPERIMENT, none independently verified) | 237 | 2,056 |
| **Really in the present library** | **223** | **1,990** |
| **Refused by the build** | 14 wholly, 3 in part | **66** |

All 1,990 applied pages carry the registered words. All 66 refused pages are in the 17 Defence Ministry letters (13 of their 79 pages were applied, the ones that had no text before, or nearly). Reason: the original text each correction is pinned to is not the text this build extracted. The rule "never apply to a changed original" worked and the build reported it. **This was already found on 24 December** by the engineer (and noted by the reviewer the same day); a register pinned again exists for the next library build, and is right: 66 entries changed, only in the hash of the original text, and all 66 now match the library. New here: the count by script from the library, and what the old text gets wrong.

**What the library therefore serves for the letters is the old scanner text.** Compared with the transcription, on 56 of 66 pages at least one number is missing or different (181 of 1,502 numbers), and on 18 a word such as "not", "only" or "provided" is missing. In the letter of 31 January 2001 the scanner text reads 160% where the transcription has 100%, 80% where it has 50% and 60%, and 2100 where it has 3100. The transcription is itself unchecked; the letters are not quotable and none appears in the 80 used answers.

**Consequences.** (a) Statements to the owner that the evaluation build carries corrected letters are wrong for 66 pages. (b) Astra's packages were made from the transcription and the page images, so that check is not affected. (c) Approving the letters changes the library only with the re-pinned register. (d) A build should fail when a registered correction is refused unexpectedly; today it reports and goes on.

## 2. What a production library would lose if nothing is approved
| Group | Documents | Pages | Reaches the 80 answers |
| --- | --- | --- | --- |
| Entitlement Rules 2008 | 1 | 23, of which 15 had no text | main list in 9 |
| Army Rules 1954, Gazette print | 1 | 53 | main list in 1 |
| Entitlement Rules 2023 | 1 | 186, of which 29 had no text | none |
| Army Rules amendments | 19 | 132 | none |
| Defence Ministry letters | 17 | 79, of which 13 in the library | none |
| Guwahati Tribunal | 186 | 1,486 | none |
| High Courts and Supreme Court | 12 | 97 | none |

## 3. Proposed order of admission
Only what has evidence of use, or of harm without it, goes first.
1. **Entitlement Rules 2008**, 23 pages. The only group that matters to present answers.
2. **Entitlement Rules 2023, pages 1 to 19**. The rules now in force for later cases, by their own terms; the guide and forms after them can wait.
3. **The 17 letters**, 79 pages, after the 66 entries are pinned again. The numbers are what matters: check every figure.
4. **Army Rules 1954, Gazette print**, 53 pages, together with the 31 and 14 passages Astra is examining.
5. **Army Rules amendments**, 132 pages: they prove which wording was in force when.
6. **Rest of the 2023 Rules**, 167 pages.
7. **Judgments, 198 documents**: leave out. The earlier text comes back; to be confirmed on a build that no document disappears.

Each page: Astra against the image, differences settled against the image, then a person, then approval by the owner. Nothing here approves anything.

## 4. The library without the corrections, read from its files (25 December, 00:23)
The engineer measured the older library through its running service. This check reads that library's text store directly, with its own script (tools_pkg/inventory_237_files.py).

- **The inventory is confirmed: no difference in 237 documents.** None is absent. 57 pages hold no words: 29 of the 2023 Rules, 15 of the 2008 Rules, 13 of the letters. So the point left open under 7 above is settled: no judgment or order disappears.
- **A risk the inventory does not show.** The 20 Army Rules notifications (185 pages) are marked in that library as clean PDF text and may be quoted, and none of them carries a notice. Of the first 60 pages of the Rules of 1954, all 60 are quotable without a notice on the running service.
- On 144 of the 185 pages at least one number of the transcription is not found in the stored text. **This is an upper bound, not an error count:** in 22 cases read, most were table columns in another order or numbers joined at a line end. A few were real scanner errors (a year with a letter in it, a file number with other digits).
- Condition for a production library without the corrections: the list of picture pages is made for that library, and these pages get the scanner notice or are not quoted.

Numbers of the transcription not found, upper bound as above: 2023 Rules 102 of 186 pages, letters 65 of 79, 2008 Rules 21 of 23, Guwahati 762 of 1,486, High Courts and Supreme Court 43 of 97.

## 5. The engineer's published inventory, d0943969 (25 December, 01:45)
- **Confirmed:** all 237 rows equal the version checked in section 4; totals and groups are right; the 185 scan pages are exactly the corrected pages of the 20 notifications, all quotable in that library.
- **One correction asked for:** the list of scan pages gives the hash of each page at extraction, not of the text the library serves. 13 of 185 match the stored text once trailing white space is removed, 172 match in none of eleven forms tried. A notice bound to these hashes would not take effect. Better: make the list anew for the library that is built.
- **Order of admission agreed:** 2008 Rules and three letters; 2023 Rules and the other letters; Army Rules notifications; the 198 orders and judgments stay on their earlier text for the pilot.
