# MIMAMSA Research Edition: readiness register

**As of** 27 December 2026, `release/r1.1`. The one shared record of both sessions: changes go here, not into a second list. Signing, production activation and operational release are on HOLD.
**States:** DONE (evidence exists), PARTIAL, OPEN, BLOCKED (waits on something named), HOLD (owner).
**Needs:** what the item needs beyond ordinary development: **2nd machine**, **Owner**, **Reviewer**.

## Pilot blockers found in this review
1. **An installed site refuses what the evaluated product depends on.** With activation enabled, start-up is refused for the
   quotation register (`QUOTATION_POLICY_REFUSED`) and for every retrieval setting in the WP7 profile
   (`AGENT_EXPERIMENT_REFUSED`). Both refusals are correct today, because neither file is bound to a signed release.
   Until they are bound, a pilot would run an older product than the one evaluated: the 2,125 copies the register
   permits, the Army Rules 1954 among them, could not be quoted.
   **Update, 24 December:** the engineering is authorised (PD-BIND-01) and merged (PR 195). The trial library of 26 December carries them, with the development key; the installation package around it was assembled on 27 December (`R11-TRIAL-1`), not yet installed anywhere.
2. **The evaluation library is an experiment.** The current development library (5,168 documents) carries 196
   texts marked `EXPERIMENT_UNVERIFIED`, which production loads never accept. A pilot needs a library built from approved corrections.
   **Update, 26 December:** the program and the 30 corrected pages of the Tribunal's rules belong together, as the owner ordered. A
   production library takes approved corrections only. So until those 30 pages are approved, the build check refuses **every**
   production library made with the present program. Checked on the library of 17 December: 30 findings, one for each page.
3. **The meaning-search vectors are pinned only in site configuration**, not in the signed release
   ([proposal](R11_SIGNED_MEANING_VECTORS_PROPOSAL.md)). One contract revision could cover items 1 and 3.
   **Update, 24 December:** contract 2.2 can bind them, but the evaluated vectors fail an installed site's own check, because they
   depend on how the texts were batched. The replacement that passes was tested and the owner granted no exception. Until this is
   settled, a signed site would search by words only,
   which the review found not acceptable as the only search (item 9).
   **Update, 25 December:** the evaluated vectors can be checked exactly after all, by repeating the groups of texts they were made
   in. On the real library the site's own check then passes with no difference and the tolerance unchanged (merged, PR 211).
   Not yet shown on another processor, and a signed site still needs a key that may sign the model.
4. **Passages stop before the exception or time limit that follows.** Repaired in the application (PR 198) and in evaluation build r3.
   Provisions that the library itself divides wrongly: the older Acts (PR 215), the two-language rules (PR 216) and the endings of
   eight documents (PR 219) are repaired; others are listed and open.
   A production site has one more gate: no key may yet sign a search model, so it refuses the model, and the evaluated research
   profile does not start without it (PR 208, merged).
5. **No production site can be installed.** Setup makes development sites only, a pilot included, and these accept media signed with
   test keys. Nothing outside the media vouches for the keys they carry. [Proposal](R11_PRODUCTION_INSTALL_MODE_PROPOSAL.md).
   **Update, 25 December:** the signed installation sheet is merged (PR 207); the stated kind of site is built and accepted by the
   independent reviewer, and merged (PR 208). Setup still refuses until the owner releases the step.

6. **Setup could not install the evaluated product** (found 25 December). It copied neither the search model nor the Manual, and set none of
   the settings that the evaluated search profile requires, so a site would have refused a release that carries the profile.
   Built and covered by tests with stand-in files; no real installation has been run. The Manual is private and stays out of the bundle:
   it is handed over as a separate folder. The language model of R1 is not configured with it, because the evaluated product plans its
   searches without one. On a **production** site the search model that Setup now configures still stops the start (`RefuseUnsigned`)
   until the owner authorises a key that may sign a model (blocker 4). How the Manual reaches a pilot site is for the owner (table below).

## Register

| Area | State | Evidence or gap | Needs |
| --- | --- | --- | --- |
| Build from a clean checkout | PARTIAL | Shown for the internal candidate: one script builds and starts it from a fresh clone. Four inputs are not in Git and must be supplied by hash: the library, the vectors, the Manual store and two research tables. The full package build is not yet repeated | |
| Trial library for the second computer (development key) | DONE | `mkr3d-exp18h-p2`, built on 26 December with the content of r7: 5,168 documents served, 17,120 vectors carried by the package. **The first build of that day failed its check in the application:** its vectors were refused (difference 0.029, allowed 0.0001), because the package lacked the record of the groups they were embedded in. The tolerance was not changed; the builder now refuses vectors without that record, and the library was built again. The second one passes: vectors verified by the program's own check, called by the test (32 sampled groups, 458 vectors, difference 0); then asked in the full application under activation, 114 of 114 replies equal to r7's settings on r7's library. The package also carries 452 texts the library no longer serves, only to repeat a group: 432 have words of their own, and none of these is found by the search or stands in 145 replies (control: 432 of 432 served phrases found). Checked on the build computer, not on a second one | The second computer ([DQ-1 plan](DQ1_EXECUTION_PLAN.md)) |
| Installation package for the second computer (development key) | DONE for the trial | `R11-TRIAL-1` ([specification](bundles/r11-trial-1.json)): program from the commit of r9, trial library, prerequisites, licences, installation sheet; 23,084 files, id `0cf6ac9f…4656`. Verified file by file; no native library missing. The packaged program itself answered the engineer's 114 used questions as r9 does, with the vectors verified by its own check. 20 of these answers are recorded for phase Q of the trial. Accepted for the installation test by the independent reviewer (AI) on 27 December: every file, the library, and the 20 answers asked again on another copy of r9. Test media are prepared unsigned; the owner is asked about the second test key. **Not tried:** installation, backup, restore and rollback. The private Manual and the exclusion list are handed over apart | The test keys (owner); the second computer ([DQ-1 plan](DQ1_EXECUTION_PLAN.md)) |
| Relevant judgments held back | OPEN | 74 High Court judgments (46 Delhi, 27 Punjab and Haryana, 1 Jammu and Kashmir) were read and found relevant, are in the package, and cannot be found by a user: the site holds them back because the proof required for images inside their PDFs is missing (51 images within the page's own code, 23 images with a transparency layer; owner decision B2). The same 74 as in r7 | A way to give that proof; no rule is loosened |
| Installation, guided setup | OPEN | Never run end to end ([DQ-1 plan](DQ1_EXECUTION_PLAN.md)) | **2nd machine** |
| Production installation mode | PARTIAL | Blocker 5. PR 207 and PR 208 merged; the step stays closed in Setup | Owner |
| Reinstall and uninstall keep data | PARTIAL | Covered in CI journeys; the bundle's own steps are not run | **2nd machine** |
| Offline operation | PARTIAL | No runtime service is used; not shown on a host without a network | **2nd machine** |
| Dependencies and prerequisites | DONE for RC-3 | .NET, VC++, PostgreSQL and Python bundled with checked hashes; to repeat for R1.1 | |
| Performance | PARTIAL | Development machine, 104 problems one at a time: median 1.0 s, 95th percentile 1.7 s, longest 4.1 s. No target set, none measured on pilot hardware | Owner: pilot hardware |
| Memory on repeated library changes (V3A-16) | OPEN | Undiagnosed plateau failures; one change per service start | |
| Recovery after interruption | PARTIAL | Tested in CI, including the slow-activation fix; not on a real host | **2nd machine** |
| Backup | PARTIAL | Journeys pass in CI; the guided step has not been run | **2nd machine** |
| Restore on the offline host (FG-REAL-RESTORE-TEST) | OPEN | Only the fixture journey has passed | **2nd machine**, Owner |
| Update and rollback of the library | PARTIAL | Works in CI; RC-3 refuses it by design (register 5.6) | **2nd machine** |
| Corpus integrity | DONE for RC-3 | Signed inventory, 5,138 documents verified on import; to repeat for the pilot library | |
| Corrected texts in a governed library | OPEN | Blocker 2 | Owner, Codex |
| Corrected document details | OPEN | The 28 corrections to titles, dates and types that the owner approved on 17 December are in the library of r5 for the first time; Part I of the Pension Regulations is now filed as regulations there. **Open:** Part I's older identity record still refuses quotation and needs a new version in the next library; and the production library, which does not have the 28 corrections yet | |
| Quotation register and research profile bound to a release | PARTIAL | Built and merged (PR 195); no package carries them yet. Setup gives the site what they need (blocker 6) | Codex |
| Search by meaning on a signed site | PARTIAL | Blocker 3: the exact check is merged (PR 211). A build is refused when its search data does not cover its library, and the reader is told when search by meaning is off (PR 222) | **2nd machine**, Owner (model key) |
| Passages that stop before their limits | PARTIAL | Blocker 4 | |
| A regulation opens on its own page | DONE for development | Both parts of the Pension Regulations (196 and 105) and the Private Property Rules 1953 (34), with their appendices (PR 220, PR 223). The new pieces are not used in search by meaning: tried once, a needed provision was lost | |
| Links between provisions | PARTIAL | A link follows the Act or book printed after the number (PR 223); the 436 links changed by its last correction agree with the printed text by the reviewer's script; no person has checked them. Three sections still have links into the wrong Act: BNSS 397, BNSS 501, CrPC 164 | |
| Old and new criminal codes | PARTIAL | Wrong section pairs corrected against the ruled tables (PR 221); all 1,284 rows agree in r5. The pairs come from a secondary comparison table, and no person has checked them. Finding the right old or new section from the facts and dates: three attempts failed their marks and are closed | **Owner**: next step (PD-CL-03) |
| Notice on scanner text | DONE for development | In r4, 5,395 scanner pages and 1,990 AI-transcribed pages labelled, seen on screen in the reader and in answers; 104 pages with very little text say so. In r5, 2,086 AI-transcribed pages; its scanner pages are not counted again | |
| Quotations shown without their last check | FIXED in evaluation builds since r3 | After 200 answers to one user in an hour, answers still appeared but skipped the re-check before display and lost their warning labels. Present since 15 December, so still in RC-3 and in the two evaluation builds of 24 December before r3 (read from their commits). Now the user's oldest record makes room, and quotations without a record are withheld. Tested through the real route | RC-3 is frozen: **Owner** to decide if it is ever used |
| Copies the register could not release | OPEN | of its 2,745 entries, 49 name judgments the library does not hold and 572 are refused because an older record says completeness was not checked; those stay readable, not quotable (PD-QP-02, owner) | Codex |
| Third-party notices | DONE for RC-3 | Accepted by Codex for that exact package; to repeat for R1.1 | |
| Everyday use by an officer | OPEN | Fourteen everyday tasks on the r4 candidate, marked by the independent reviewer (AI): 26 critical provisions, 10 in the main list, 2 under further provisions, 5 only as a link, 9 absent. By the marks fixed beforehand 1 task of 14 is fully served; counting only missing provisions, 5 are complete, 4 lack one, 5 lack two or more | |
| Printing an answer | PARTIAL | An answer printed as a blank sheet; repaired (PR 209, merged). An answer or passage cannot yet be saved | |
| Service of a question | PARTIAL | Only words decide; otherwise the Army is assumed and the answer says so (PR 226, in r6, owner PD-SVC-01). On 80 used questions 52 needed provisions instead of 50, none lost. The mark on length failed (limit 4,720 letters: 4,786 alone, 4,758 with PR 225 as in r6) and was accepted by the owner for this change (PD-SVC-02). **Open:** the word search does not know when the Army is only assumed, so one to three Navy regulations can still stand at the end of the main list | |
| Acts held for one part only | DONE for development | Sections outside the part held no longer enter an answer by likeness of meaning (PR 225, in r6); so far only the Finance Act 2017 | |
| On-screen notices | DONE | Research aid, completeness, page defects, service, changes of criminal code | |
| Exclusion media for the installation test | PARTIAL | The owner allowed a test-only key for DQ-1 alone (24 December). Not issued until the package is fixed ([plan](DQ1_EXECUTION_PLAN.md)) | |
| Exclusion media for a pilot site | BLOCKED | None issued; the test media must not be used | **Owner** (register authority) |
| Legal review of content | OPEN | No Legal Reviewer appointed; nothing is legally validated | **Owner**, **Reviewer** |
| Production signing | HOLD | Development key only | **Owner** |
| Application signing (Authenticode) | HOLD | None | **Owner** |
| Commissioning | HOLD | Follows DQ-1, restore, signing and legal review | **Owner** |

## What the second machine must run
One freshly reset Windows 10 (build 19041 or later) or 11, x64, 16 GB of memory, 40 GB free, **no network**, elevated
PowerShell. A virtual machine on a different computer is enough. It must not be the development machine.
1. DQ-1, all phases, from the offline media only (about 1 to 2 hours).
2. FG-REAL-RESTORE-TEST: uninstall, delete the data, reinstall, restore from the backup and key, then `/health` 200.
3. The same questions asked on the development instance, to compare replies and times.

## Production checklist
**Fixed by the owner on 24 December:** the January pilot is a **production site**. 26 January is a target; quality, safety and legal
requirements come first. Signing, production activation and commissioning are on hold.

Dates are the engineer's, for work the engineer controls, from how long the last ten changes took with review and automated checks
(a few hours to a day each). They assume no serious finding in review. "No basis" means that nothing measured supports a date yet.

### Completed
| Item | Evidence |
| --- | --- |
| Evaluation build the owner can use offline (r4) | accepted by the independent reviewer on 25 December. Removed on 27 December to free space (owner); its records are kept |
| Evaluation build r5, commit 759b4d04 | built; every build check passed; 2,086 corrected pages served. Accepted by the independent reviewer on 25 December: 80 of 80 answers equal to the accepted test copy; one needed provision lost against r4, allowed by the owner. Removed on 27 December to free space (owner); its records are kept |
| Evaluation build r6, commit b460ace9 | built; every build check passed; library, vectors, settings and quotation register as in r5; 2,086 corrected pages served, 53 quotable. Accepted by the independent reviewer (AI) on 25 December: answers equal to the tested version, going back to r5 works. Removed on 27 December to free space (owner); its records are kept |
| Evaluation build r7, commit fda54f37 | built; every build check passed; library and vectors as in r6, 522 damaged judgment pages withheld from quotation (PR 233), judgments named in a question found first (PR 232), other judgments in a closed block (PR 235, owner PD-JB-01, evaluation builds only). Accepted by the independent reviewer (AI) on 26 December, all nine marks met. The way back from r8 |
| Evaluation build r8, commit cd5f16aa | built; every build check passed; library, search data, settings and quotation register as in r7; 2,086 corrected pages served, 53 quotable. New: a rule cut off from its heading opens at its own text (PR 237), words left out between a rule's opening and the quotation are quoted or marked (PR 242). Accepted by the independent reviewer (AI) on 27 December on 279 test answers: 52 needed provisions in the main list instead of 49, none lost by the key, going back to r7 works. **Mark a8 failed as worded** (four answers are one passage longer: two of the reviewer's 279, two of the engineer's used questions); accepted by the owner for `release/r1.1` and evaluation builds (PD-HD-01). **One new fault on record:** a quotation widened upwards can lose the label of a section that begins lower down in it, so the reader is not told that this section goes on (1 of 279 answers: Armed Forces Tribunal Act, sections 23 and 24); repaired in r9. Now the way back from r9 |
| Evaluation build r9, commit d15e37c4 | built; every build check passed; library, search data, settings and quotation register as in r8; 2,086 corrected pages served, 53 quotable. New: a quotation widened upwards again names every section it runs through and says when the last one goes on (PR 244). Accepted by the independent reviewer (AI) on 27 December: 278 of 279 test answers equal r8 in every content field, the one that differs is the one repaired; the engineer's 114 used questions all equal; going back to r8 gives 88 of 88 stored answers. The current evaluation build |
| Setup installs what the evaluated search needs, on a development site | PR 236; tested with Setup's own functions, not yet on another computer |
| Passages continue to their limits | PR 198, since r3; sections cut in the library itself are repaired in part (PR 215, 216, 219) |
| Unread scanner text and AI transcriptions are labelled | since r3, seen on screen in the reader and in answers |
| Engineering to bind register, research profile and vectors to a release | PR 195; no package carries them yet |
| What search by words alone loses, on 80 used questions (item 9) | shown anywhere 51 to 27 of 150 critical provisions; main list 48 to 25; first six 42 to 20. **Not acceptable as the only search** |
| What a production library would lack | [inventory](PRODUCTION_LIBRARY_INVENTORY.md) of the 237 corrected documents, counted twice |
| Two-language and unreadable text: diagnostic over all 72,896 pages | two independent counts agree; four Tribunal instruments affected |
| Page images and transcriptions of the 121 pension pages for Astra | private data set |
| Offline comparison sheets for the 121 pages | built, with a guide: 2008 Rules, 2023 Rules pages 1 to 19, its remaining pages, 17 letters |
| Offline comparison sheet for the 30 corrected pages of the Tribunal's rules | built by the reviewer, with a guide, tested in a browser; same result format. **A person has 151 pages to check before production:** 121 pension, 30 Tribunal |

### Outstanding, in order
| # | Item | Waits on | Who | Date |
| --- | --- | --- | --- | --- |
| 1 | A provision named in a question comes first (PR 204), in r4. **Done** | done | Opus, Fable | 25 December |
| 2 | Two-language instruments: readable English text in place of unreadable scanner text (PR 216), and a build check that keeps the two together (PR 218). In r5. Read twice by AI readers, not by Astra and not by a person | a person's check, for production | Opus, Fable | evaluation: 25 December; production: no basis |
| 3 | 2023 Rules quotable in evaluation builds, page by page. The mechanism is merged and opens nothing yet (PR 210) | Astra's result for each page | Astra, Opus | within a day of each result |
| 4 | Production installer, parts 1 and 2 (PR 207). **Merged** | done | Opus | 25 December |
| 5 | Installer part 3: the kind of site is stated and never falls back; no unsigned model (PR 208). **Merged** | done | Opus | 25 December |
| 6 | Limits for the sampled checks. Production refuses the **whole** library until they are accepted, search by words included. Measured here at full size; for the word index and the graph the recommendation is to check everything (67 s and 7 s; study merged, PR 213) | the second computer | Opus; owner accepts | here done; second computer after 12 January |
| 7 | Production library: the 198 corrected judgments and orders (196 of them in the present library) keep their earlier text, the approved pages in, two-language instruments and Pension Regulations Part I corrected (both in the evaluation library of r5) | Astra, the owner's nominee, Codex | Opus, Fable | the trial library, for the development installation only, holds the content of r7 to r9 and was built on 26 December (`mkr3d-exp18h-p2`); the approved one: no basis |
| 8 | Search by meaning that a site can check. **A condition for commissioning:** words alone are not enough. The evaluated vectors can be checked exactly (PR 211), so no replacement is needed; texts that differ in the production library need vectors of their own | the second computer; the model gate (owner) | Opus, Fable | check merged 25 December; use in production: no basis |
| 10 | R1.1 package, development key | 4, 5; a library from 7 | Opus, Codex | done 27 December with the trial library |
| 11 | Installation without a network, backup and restore on the second computer | 10; the computer (12 January) | Opus, owner | 12 to 15 January |
| 12 | Repeat of 11 with the approved library | 6, 7 | Opus, owner | no basis |
| 13 | Keys, exclusion media, signing, activation, commissioning | hold lifted | Owner | on hold |

### Owner decisions
| Decision | Needed for | State |
| --- | --- | --- |
| Person who checks the 121 pension pages | 7 | owner will nominate (24 December) |
| Is an independent AI check enough for the other corrected pages, or are they left out? Recommended: leave out the 198 judgments and orders, whose earlier text then serves; ask a person to check the 185 pages of Army Rules notifications, which Astra is reading (no result yet) | 7 | open |
| Purpose and key for signing the search model. Recommended: decide the purpose and the holder now, in principle; no key is made while the hold stands | 8 | open |
| Does the second computer count as the target computer for item 6? Recommended: yes, if the pilot computer is of the same class | 6 | open |
| Legal Reviewer, or research use only without one | 13 | open |
| Holders of the register, release and trust-list keys; the exclusion list of the pilot site | 13 | open |
| Quotation by default replaces decision B8 for copies without a demonstrated defect (PD-QP-01) | 7 | open |
| Next step for the old and new criminal codes (PD-CL-03): try finding them from facts and dates once more, or not. The comparison table the reviewer wanted repaired first is repaired (PR 221). A new try needs new questions | usefulness, not a gate | open |
| May the 17 pension letters be quoted? After Astra's result | 7 | open |
| How the private Manual reaches a pilot site. Recommended: as a separate folder handed over in person by the owner, never in the bundle or by network; Setup checks it against its own list of hashes | 10, 13 | open |
| Lifting the signing hold | 13 | on hold |
| Who checks the 30 corrected pages of the Tribunal's rules, so that they can be approved? Without them no production library can be built. Recommended: the person who checks the pension pages, with Astra's reading beside it. The sheet is ready | 2, 7 | open; put to the owner on 26 December |
| Does the closed block for court judgments also go into a signed release? The profile that was evaluated switches it on, so a signed release with this profile would show it; PD-JB-01 covers evaluation builds only and does not decide this | 13 | open |

### Is 26 January realistic?
A complete rehearsal on the second computer by mid January is. A commissioned production site by 26 January is **not expected**: it
needs items 6, 7, 8, 12 and 13 finished, and the length of the page checking is unknown. A date can be given once Astra's first
results and the owner's nominee show how long a page takes.
