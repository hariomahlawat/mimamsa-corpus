# Evaluation build r6: marks (registered 25 December 2026, before the build exists)
Expected content: release/r1.1 with PR 225 (sections outside the part an Act is held for) and PR 226 (Army unless another service is named); library, vectors and settings of r5.
Tested on the reviewer's own copy. All marks needed:
1. **Identity:** commit on release/r1.1; every file agrees with SHA256SUMS; library, vectors and register as in r5; 17,589 texts loaded.
2. **Answers:** the 80, the 18 questions naming a service and the 48 sentences as on bf3812da: same passages, text, order and notice.
3. **Pages:** corrected pages served and quotable pages the same as in r5, page by page; no page of the 17 letters quotable; code pairs 1,284 of 1,284.
4. **Use:** start script, sign-in, answer, original page, print, saved work after a restart; written answers off; no call outside the computer.
5. **Way back:** r5 starts on the same database, shows the saved work and gives its earlier answers.
A build that fails a mark is not given to the owner. Not a release, not for production.

## Result (25 December 2026): r6 accepted as evaluation build, five marks met
Build r6, commit b460ace9 (on release/r1.1; the tree equals bf3812da). Tested on the reviewer's own copy with its own database.
1. **Identity:** 359 of 359 files agree with SHA256SUMS; the data files are those of r5; settings differ only in folder names; 17,589 texts loaded.
2. **Answers:** 80 of 80, 18 of 18 and 48 of 48 as on bf3812da, with the same notice; a pack on every answer.
3. **Pages:** 2,086 corrected pages served, 53 quotable. Compared page by page with r4, as r5 was: no difference. 0 of 79 pages of the 17 letters quotable. 1,284 code pairs agree.
4. **Use:** start script, sign-in, original page, print, and saved work after a restart work; written answers off. The new notice stands at the top of the answer on the screen. The browser asked no host but this computer; one look at the program's connections showed none to the outside.
5. **Way back:** r5 started on the same database, showed the saved work and gave its earlier answers (18 of 18 asked).

**Not tried:** a double click on the start file, a new user name typed by hand, the owner's own database. No quotable corrected page has been checked by a person.
**Correction:** the first checksum command reported 359 files as not in order, because it could not read the line endings of the list. A second check in Python found all files of r5 and r6 right.
Not a release, not for production.
