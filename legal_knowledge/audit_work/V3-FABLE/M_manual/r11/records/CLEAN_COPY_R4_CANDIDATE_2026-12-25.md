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
