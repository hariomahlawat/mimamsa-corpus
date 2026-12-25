# MIMAMSA Research Edition: readiness register

**As of** 25 December 2026, early morning, `release/r1.1`. The one shared record of both sessions: changes go here, not into a second list. Signing, production activation and operational release are on HOLD.
**States:** DONE (evidence exists), PARTIAL, OPEN, BLOCKED (waits on something named), HOLD (owner).
**Needs:** what the item needs beyond ordinary development: **2nd machine**, **Owner**, **Reviewer**.

## Pilot blockers found in this review
1. **An installed site refuses what the evaluated product depends on.** With activation enabled, start-up is refused for the
   quotation register (`QUOTATION_POLICY_REFUSED`) and for every retrieval setting in the WP7 profile
   (`AGENT_EXPERIMENT_REFUSED`). Both refusals are correct today, because neither file is bound to a signed release.
   Until they are bound, a pilot would run an older product than the one evaluated: the 2,125 copies the register
   permits, the Army Rules 1954 among them, could not be quoted.
   **Update, 24 December:** the engineering is authorised (PD-BIND-01) and merged (PR 195). A package that carries them is not built.
2. **The evaluation library is an experiment.** The current development library (5,168 documents) carries 196
   texts marked `EXPERIMENT_UNVERIFIED`, which production loads never accept. A pilot needs a library built from approved corrections.
3. **The meaning-search vectors are pinned only in site configuration**, not in the signed release
   ([proposal](R11_SIGNED_MEANING_VECTORS_PROPOSAL.md)). One contract revision could cover items 1 and 3.
   **Update, 24 December:** contract 2.2 can bind them, but the evaluated vectors fail an installed site's own check, because they
   depend on how the texts were batched. The replacement that passes was tested and the owner granted no exception. Until this is
   settled, a signed site would search by words only,
   which the review found not acceptable as the only search (item 9).
   **Update, 25 December:** the evaluated vectors can be checked exactly after all, by repeating the groups of texts they were made
   in. On the real library the site's own check then passes with no difference and the tolerance unchanged (PR 211, waits for
   review). Not yet shown on another processor, and a signed site still needs a key that may sign the model.
4. **Passages stop before the exception or time limit that follows.** Repaired in the application (PR 198) and in evaluation build r3.
   Provisions that the library itself divides wrongly are still to be repaired.
   A production site has one more gate: no key may yet sign a search model, so it refuses the model, and the evaluated research
   profile does not start without it (PR 208).
5. **No production site can be installed.** Setup makes development sites only, a pilot included, and these accept media signed with
   test keys. Nothing outside the media vouches for the keys they carry. [Proposal](R11_PRODUCTION_INSTALL_MODE_PROPOSAL.md).
   **Update, 25 December:** the signed installation sheet is merged (PR 207); the stated kind of site is built and accepted by the
   independent reviewer, and waits for Codex (PR 208). Setup still refuses until the owner releases the step.

## Register

| Area | State | Evidence or gap | Needs |
| --- | --- | --- | --- |
| Build from a clean checkout | PARTIAL | Shown for the internal candidate: one script builds and starts it from a fresh clone. Four inputs are not in Git and must be supplied by hash: the library, the vectors, the Manual store and two research tables. The full package build is not yet repeated | |
| Installation, guided setup | OPEN | Never run end to end ([DQ-1 plan](DQ1_EXECUTION_PLAN.md)) | **2nd machine** |
| Production installation mode | PARTIAL | Blocker 5. PR 207 merged, PR 208 waits for Codex; the step stays closed in Setup | Codex, Owner |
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
| Corrected document details | OPEN | The 28 corrections to titles, dates and types that the owner approved on 17 December were never switched on in any build; Pension Regulations Part I is still filed as a judgment. Switched on for the first time in the next trial library | |
| Quotation register and research profile bound to a release | PARTIAL | Built and merged (PR 195); no package carries them yet | Codex |
| Search by meaning on a signed site | PARTIAL | Blocker 3: the exact check is built (PR 211) | Codex, **2nd machine**, Owner (model key) |
| Passages that stop before their limits | PARTIAL | Blocker 4 | |
| Notice on scanner text | DONE for development | 5,395 scanner pages and 1,990 AI-transcribed pages labelled, seen on screen in the reader and in answers; 104 pages with very little text say so. In evaluation build r3 | |
| Quotations shown without their last check | FIXED in the code, not in any build | After 200 answers to one user in an hour, answers still appeared but skipped the re-check before display and lost their warning labels. Present since 15 December, so also in the owner's evaluation build of 24 December and in RC-3. Now the user's oldest record makes room, and quotations without a record are withheld. Tested through the real route | RC-3 is frozen: **Owner** to decide if it is ever used; Codex |
| Copies the register could not release | OPEN | of its 2,745 entries, 49 name judgments the library does not hold and 572 are refused because an older record says completeness was not checked; those stay readable, not quotable (PD-QP-02, owner) | Codex |
| Third-party notices | DONE for RC-3 | Accepted by Codex for that exact package; to repeat for R1.1 | |
| Everyday use by an officer | OPEN | Fourteen everyday tasks on the r4 candidate, marked by the independent reviewer (AI): 26 critical provisions, 10 in the main list, 2 under further provisions, 5 only as a link, 9 absent. By the marks fixed beforehand 1 task of 14 is fully served; counting only missing provisions, 5 are complete, 4 lack one, 5 lack two or more | |
| Printing an answer | PARTIAL | An answer printed as a blank sheet; repaired in PR 209, waits for Codex. An answer or passage cannot yet be saved | Codex |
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
| Evaluation build the owner can use offline (r3) | 240 answers equal to the accepted version; checksums unchanged |
| Passages continue to their limits | PR 198, in r3; sections cut in the library itself are still to be repaired |
| Unread scanner text and AI transcriptions are labelled | in r3, seen on screen in the reader and in answers |
| Engineering to bind register, research profile and vectors to a release | PR 195; no package carries them yet |
| What search by words alone loses, on 80 used questions (item 9) | shown anywhere 51 to 27 of 150 critical provisions; main list 48 to 25; first six 42 to 20. **Not acceptable as the only search** |
| What a production library would lack | [inventory](PRODUCTION_LIBRARY_INVENTORY.md) of the 237 corrected documents, counted twice |
| Two-language and unreadable text: diagnostic over all 72,896 pages | two independent counts agree; four Tribunal instruments affected |
| Page images and transcriptions of the 121 pension pages for Astra | private data set |
| Offline comparison sheets for the 121 pages | built, with a guide: 2008 Rules, 2023 Rules pages 1 to 19, its remaining pages, 17 letters |

### Outstanding, in order
| # | Item | Waits on | Who | Date |
| --- | --- | --- | --- | --- |
| 1 | A provision named in a question comes first (PR 204); then evaluation build r4 and its independent check. Accepted by Fable, checks green; a candidate of r4 is built and tested. r3 stays the evaluation build | Codex, at its usage limit since 25 December 01:07 | Opus, Fable | the day Codex answers |
| 2 | Two-language instruments: page notices in r4; English text divided and corrected in the next library | the second reading is done; the next library | Opus, Fable | notices 25 December; text 28 December |
| 3 | 2023 Rules quotable in evaluation builds, page by page. The mechanism is built and opens nothing yet (PR 210) | Astra's result for each page; Codex | Astra, Opus | within a day of each result |
| 4 | Production installer, parts 1 and 2: bundle hash and key fingerprints on a signed sheet. **Merged** (PR 207) | done | Opus | 25 December |
| 5 | Installer part 3: the kind of site is stated and never falls back; no unsigned model. Built and accepted by Fable (PR 208) | Codex | Opus | the day Codex answers |
| 6 | Limits for the sampled checks. Production refuses the **whole** library until they are accepted, search by words included. Measured here at full size; for the word index and the graph the recommendation is to check everything (67 s and 7 s) | review; the second computer | Opus, Codex; owner accepts | here done; second computer after 12 January |
| 7 | Production library: the 198 corrected judgments and orders (196 of them in the present library) keep their earlier text, the approved pages in, two-language instruments and Pension Regulations Part I corrected | Astra, the owner's nominee, Codex | Opus, Fable | a trial library by 6 January; the approved one: no basis |
| 8 | Search by meaning that a site can check. **A condition for commissioning:** words alone are not enough. The evaluated vectors can be checked exactly (PR 211), so no replacement is needed; texts that differ in the production library need vectors of their own | Codex; the second computer; the model gate (owner) | Opus, Fable | check merged the day Codex answers; use in production: no basis |
| 10 | R1.1 package, development key | 4, 5; a library from 7 | Opus, Codex | 8 January with the trial library |
| 11 | Installation without a network, backup and restore on the second computer | 10; the computer (12 January) | Opus, owner | 12 to 15 January |
| 12 | Repeat of 11 with the approved library | 6, 7 | Opus, owner | no basis |
| 13 | Keys, exclusion media, signing, activation, commissioning | hold lifted | Owner | on hold |

### Owner decisions
| Decision | Needed for | State |
| --- | --- | --- |
| Person who checks the 121 pension pages | 7 | owner will nominate |
| Is an independent AI check enough for the other corrected pages, or are they left out? Recommended: leave out the 198 judgments and orders, whose earlier text then serves; ask a person to check the 185 pages of Army Rules notifications, which Astra is reading (no result yet) | 7 | open |
| Purpose and key for signing the search model. Recommended: decide the purpose and the holder now, in principle; no key is made while the hold stands | 8 | open |
| Does the second computer count as the target computer for item 6? Recommended: yes, if the pilot computer is of the same class | 6 | open |
| Legal Reviewer, or research use only without one | 13 | open |
| Holders of the register, release and trust-list keys; the exclusion list of the pilot site | 13 | open |
| Quotation by default replaces decision B8 for copies without a demonstrated defect (PD-QP-01) | 7 | open |
| Lifting the signing hold | 13 | on hold |

### Is 26 January realistic?
A complete rehearsal on the second computer by mid January is. A commissioned production site by 26 January is **not expected**: it
needs items 6, 7, 8, 12 and 13 finished, and the length of the page checking is unknown. A date can be given once Astra's first
results and the owner's nominee show how long a page takes.
