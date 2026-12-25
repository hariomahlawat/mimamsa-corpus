# The r4 candidate, tested from a separate copy (25 December 2026, 01:20 to 01:40)
Candidate at commit c6bb44b2, not merged, not accepted. The reviewer copied the folder, changed only port, database name and folder paths, and started it with its own unmodified start script.

| Check | Result |
| --- | --- |
| Files against SHA256SUMS | 354 of 354 match. Settings file and start scripts are not in the list, so a change to them would not be noticed |
| First start | 44 s, no load issue, no error |
| A data file changed by one byte | the start is refused and names the file |
| Restart | saved document (with its text) and note still there; the 14 usability answers identical |
| Quotations | 80 used questions unchanged; a new draw of 100 right; a pack on each |
| Page navigation | links open the right page; the Hindi pages of the AFT Procedure Rules say so and name page 23 (plain text, not a link) |
| Offline | 30 samples while 14 questions ran: the program had connections only to this computer's database; the browser loaded nothing from elsewhere. The network was not cut, so this is observation, not proof |
| **Printing an answer** | **fails: one sheet with only the banner.** Control: with the one print rule that hides the results area removed, the same answer prints on four pages |
| Printing a document page | not settled: the page had not finished loading in the test |

Not tested: a second computer, a clean Windows account, the installer. The copy and its database were removed afterwards.

## Second candidate, 5df26cf5 (02:05): the differences only
- 354 of 354 listed files match; it starts without a load issue.
- **An answer now prints.** Three answers were printed. In the longest (10 passages, 8 pages) the beginning and end of every passage, overleaf part and further provision are on paper, with their warnings.
- **One fault: the printed question can be one that was never asked.** If the officer changes the question box after the answer, leaves the page and returns, the sheet carries the changed text above the old answer. Reported; the answer's own question must be printed.
- The library release and the pack reference are not on the sheet. Asked for.

## PR 209 at a49f7e26: the printed question (25 December 2026)
Printed through the running test copy, whose page script already has the corrected line. The question box was changed after asking: the sheet (4 pages) shows the question that was answered (section 39), not the text in the box. A second answer (section 142) prints its own question. **The fault is gone; agreed.** Not included, and not a condition: library release and pack on the sheet. The test copy on 5411 lacks the PDF viewer files (404), so its pages stay empty in a browser; I supplied those files from candidate 2 for the test. The build itself has them.

## PR 210 at f83e8c85: 2023 Entitlement Rules page by page (read, not run)
Agreed in substance: production opens nothing, unnamed pages and pages without a notice stay withheld, a passage running on to an unchecked page is not quoted. The 19 pages of these Rules in Astra's batch have exactly the hash of the served text; so have the 23 pages of the 2008 Rules.
**One change asked for:** the tool removes every recorded page defect of an opened page, whatever text the defect was found in. Five of the 19 pages have one (6, 8, 10, 14, 17), all found in the scanner's earlier text. A defect found later in the corrected text would be removed without a question, although the description says a recorded defect still withholds the page.
66 of the 121 pages in the batch, all letters of the Ministry, still show the scanner's text in this library, marked as unverified. Astra's result on them applies only once the transcription is in a library.

## Three commits read (25 December 2026)
- **PR 210 at 3022b1f9: agreed.** A recorded defect goes only if the accepted review names that very defect; otherwise the page stays withheld. The tool's 8 tests pass here; the application tests were not run.
- **PR 212 at d59ad603: agreed.** The list of scanner pages has no hashes any more. The checksum list covers build.json and the start files, and the start stops at a changed one (read, not run).
- **Task-page candidate at 78a1a36e: agreed as a proposal to the owner.** BNSS 521 and Tribunal Act 15 are in.
- **The 28 catalogue corrections** (list 7765429d): 28 rows, 7 documents with 4 fields each, as approved by the owner on 17 December. Six are Gazette notifications. **The seventh changes more than a label:** once Pension Regulations Part I (2008) is filed as regulations, the application divides it into provisions, and they enter the search. The evaluated library has none. An earlier trial that added the Pension Regulations Part II lost two critical provisions; so this effect needs its own comparison.

## After Codex became available again (25 December 2026, about 04:00)
- **Merged into release/r1.1:** PRs 208, 204 and 210, each at exactly the commit agreed here, each with a clean Codex review of that commit.
- **PR 209 at dfde8e95: agreed.** Codex was right: a long title was cut on paper. A saved answer was printed with the page files of this commit (stand-in server, one passage given the longest title found, 187 characters). Old rule: cut on one line. New rule: complete on two lines. Question as asked, six pages.
- **PR 213 at a57048f3: the figures agree with the raw result files** (graph, word index, vectors, causes, all 971 groups). Two corrections asked for: the study names commit 95238c56 as its harness, but that commit holds only the method and not the full harness; and the raw results for graph and word index are not among the evidence files. The figures on draws per type (sample sizes) were not checked.

## Memory test V3A-16: correction of my own count
I had written "15 passes, then 3 failures", reading only the last attempt of each run. Counting every attempt of the last 100 runs of the design checks: **10 failures in 54 completed runs of that job (19%)**, always this one test. The first ones are older than PR 211 and on other branches, PR 204 and PR 209 among them. So:
- PR 211 is not needed to produce the failure; it does not explain it.
- Several green checks are a second attempt after this failure. **PR 204** (now merged) had two runs: one passed at once, one only on repeat.
- The cause is still unknown. The limit of 24 MB stays. A failure must be recorded, not repeated until green.

**Same morning, later:**
- **PR 204 stays agreed.** The engineer reported that it was merged on a repeated check. The failure is always the one memory test and also occurs on branches without this change; it says nothing against or for PR 204. No revert.
- **PR 211 at 7cca4e7a: agreed.** The tool refuses a record the site would refuse, before writing either file; a test ties its limit to the program's own. Its 10 tests pass here. Merge conditions as before.
- **PR 213, the code: agreed by reading.** When every passage has been derived again, a word of the index that no document contains is named; a sample behaves as before. The two corrections to the study remain open.

## PR 214 at 144e72f4: trial on the second computer (read, not run)
**Not agreed yet.** The script reports QUALIFIED although the phase with the installation sheet was not run; its own plan says such an R1.1 package is not qualified. Also asked for: the network phase must use the application while it watches and include the database; an incomplete exclusion medium must not count as the expected refusal; the limits of the library check must be stated.

## Final r4, commit e804b273: ACCEPTED as an evaluation build (25 December 2026, 06:00)
Tested from my own copy with its own database, both removed afterwards. The owner's folder was not started by me; its files match the list.

| Check | Result |
| --- | --- |
| Files of the copy against the list | 358 of 358 |
| Altered build.json; altered start command | both stop the start |
| 80 used questions against candidate 2 | the 80 answers are identical apart from ids and times; pack on every answer |
| 100 provisions, newly drawn, 4 wordings | the named provision first in all 400 |
| Two printed answers | whole (8 and 4 pages), with the question that was answered; no title cut |
| Restart | saved work still there; sign-in works |
| Connections beyond this computer | none at one look while it was in use |

**What this does not say.** Not a production build, not a legal review. Search quality is that of r3: 51 of 150 critical provisions on the used questions. The memory test V3A-16 is unsolved; the build changes no library while it runs.

**PR 214 at 6be8da3b: agreed.** All four points are done; its 15 tests pass here. The trial itself has not been run on any computer.
- **PR 214 at fe877b9c and PR 213 at 381c3b24: agreed by reading.** 214: only the version 14 release runtime counts as covered. 213: the measuring program reports an empty comparison instead of stopping; no measured result changes. The sample-size figures for the weakest type were recalculated and agree.
- **PR 211 merged** at 7cca4e7a, the head agreed here, after the owner's approval as reported by the engineer. Not in r4.
