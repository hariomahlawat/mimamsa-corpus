# Trial package R11-TRIAL-1: independent check, 27 December 2026

Package for the installation test on the second computer (DQ-1). Id `0cf6ac9ffc2b382fcb968554bbb3b8ffaafab442283d4fcc0aaede14e2fa4656`; program d15e37c4 (the commit of evaluation build r9); library mkr3d-exp18h-p2, development key. Independent AI review; not a release, not for production, no legal approval.

| Check | Result |
| --- | --- |
| Every file against the checksum list | 23,083 of 23,083 right; none missing, none unlisted |
| Library | equal to the checked trial library p2: 22,311 of 22,311 files |
| Program | same core and search files as r9. Five files differ, because this one is published for Windows only: the web program file, its two lists, `web.config` and one system library |
| Recorded answers | the 20 questions asked by me on my own copy of r9: 20 of 20 replies have the recorded hash; the stored replies of the packaged program too |
| Questions in the answers file | all from used development questions; none from a sealed set (seven texts also stand in my own lists of topics to avoid) |
| Private keys, tokens, passwords, personal paths, holdout names | none. The scanner found all eight planted examples. One text in a public library's source is a key format heading, not a key |
| Private Manual, restricted documents | none of the 3 Manual files, none of the 3 restricted hashes. Compared by whole file, not by passage |
| Register that the exclusion media must name | `fc7ea07e…`, as the test plan expects |

**Limit of the search for private material (added 28 December):** it did not read inside the 4,947 files of originals and PDFs, five large installers and the two largest model files. The originals are the same files as in the checked trial library p2; that is no search of their text.

**Not checked by me:** the packaged program running in activation mode (the engineer's result: 114 of 114 replies equal; I compared 20 stored replies). Setup's Install, Backup, Restore and Rollback run only on the second computer.

**Small points, no hindrance:** the test plan inside the package still says that an R1.1 package is not built and shows the command for RC-3; use the current plan from the repository on the day. The engineer's results for Setup's Verify and Prerequisites on this computer are still to be recorded.

**Accepted for the installation test.** Any changed file means a new id and a new check.

**Test media:** the package is now fixed, so the media may be prepared unsigned. The tool needs two different keys (`register` and `trust_list`); the owner's yes of 24 December names one test key. No key is made before the owner has answered.

## Addition, 28 December 2026

The package is unchanged since the check. Setup's Verify and Prerequisites have now run on the build computer: 23,084 files verified with the same id; all prerequisites found except administrator rights, which were not used. The test script that travels equals the repository's (Windows line ends), the answers file is the one checked. The test media request is unsigned, carries only placeholders for the keys, names the expected register and ends on 20 January 2027: a later test needs new media. The updated test plan (PR 248, b9c7ad51) was read and agreed.
