# Build check: the bilingual repair never without the corrected Tribunal pages (registered 25 December 2026, before it is written)
Owner, 25 December: "Ensure that every build incorporating this repair also includes the corrected Tribunal pages. Introduce an automated build check to prevent accidental separation of these dependencies." PR 216 is merged as f63390d2.

1. A build of a program with the repair refuses a library that lacks any of the 30 corrected Tribunal pages (Procedure Rules 25, Investigation Rules 4, Amendment Rules 1), names the missing pages and writes no usable build. It compares the text of the pages, not a version name.
2. It refuses a page whose text differs from the corrected one by a single character, and a page that is there but not labelled as an AI transcription.
3. It holds for every way a build is made: internal evaluation build, production package and the library step. No switch turns it off silently; a development run that must go without says so on its face.
4. It also refuses the other separation: the corrected pages with a program that lacks the repair. An old program cannot check itself, so the build step must compare the program's commit or a stated capability.
5. Proof: with exp18h the build passes; with exp18g it is refused; with one page taken out or altered it is refused. The reviewer repeats all of it on own copies.
6. The check runs in CI, and a test fails if the check is removed.
