# Build check: the bilingual repair never without the corrected Tribunal pages (registered 25 December 2026, before it is written)
Owner, 25 December: "Ensure that every build incorporating this repair also includes the corrected Tribunal pages. Introduce an automated build check to prevent accidental separation of these dependencies." PR 216 is merged as f63390d2.

1. A build of a program with the repair refuses a library that lacks any of the 30 corrected Tribunal pages (Procedure Rules 25, Investigation Rules 4, Amendment Rules 1), names the missing pages and writes no usable build. It compares the text of the pages, not a version name.
2. It refuses a page whose text differs from the corrected one by a single character, and a page that is there but not labelled as an AI transcription.
3. It holds for every way a build is made: internal evaluation build, production package and the library step. No switch turns it off silently; a development run that must go without says so on its face.
4. It also refuses the other separation: the corrected pages with a program that lacks the repair. An old program cannot check itself, so the build step must compare the program's commit or a stated capability.
5. Proof: with exp18h the build passes; with exp18g it is refused; with one page taken out or altered it is refused. The reviewer repeats all of it on own copies.
6. The check runs in CI, and a test fails if the check is removed.

## Review of PR 218 at f82a5474 (25 December 2026; reviewer's own copy, since deleted)
| Mark | Result |
| --- | --- |
| 1 lacking pages refused, named, by text | met: exp18g refused with 30 findings, exp18h passes; each of the 30 pages taken out in turn, 30 of 30 refused |
| 2 one changed page; label | met: each of the 30 altered in turn, 30 of 30 refused. The AI notice is a separate check that stands before it in the same two builds (check_register, "CORRECTION_NOT_LABELLED"); read in the code, its tests pass, not tried on the real library |
| 3 every way a build is made, no switch | met by reading: evaluation build, signed library step S4, offline bundle. Only a made-up test library may lack the documents |
| 4 the other separation | met: exp18h with the repair taken out of the program is refused with 30 findings |
| 5 proof repeated by the reviewer | done, as above |
| 6 runs in CI; a test fails if the check is removed | **not met yet, two gaps:** (a) tests/test_offline_bundle.py is run by no CI job. With the bundle's call taken out five of its tests fail, but only for one who runs them by hand. (b) No test was found that fails when the call is taken out of S4 or of New-InternalBuild.ps1; the tests call the comparison directly |

Own run: 16 of 16 of the comparison and the register check; the bundle's file 31 of 35 (the other four need a git checkout, which the copy was not). Pages 23 and 24 of the Procedure Rules have the same text because the scan holds that page twice: seen on the image, right.
**Agreed to merge once mark 6 is met.** Codex: nothing found at this commit. CI was still running.

## PR 218 at d9808ac8 (25 December 2026)
Mark 6 met by reading: the bundle's tests run in CI; a test starts the real New-InternalBuild.ps1 and another the real S4, and both need the call. S4 now asks for every library, not only for one with a register. Codex found that the bundle check looked for a path that release media do not have, so that it would have found nothing: repaired, with a test on the path. The reviewer had missed this, because the tests repeated here used the same invented path. **All six marks met. Agreed to merge on green CI.**
