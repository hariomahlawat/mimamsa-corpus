# MIMAMSA Research Edition: readiness register

**As of** 24 December 2026, `release/r1.1`. Signing, production activation and operational release are on HOLD.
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
   settled, a signed site would search by words only.
4. **Passages stop before the exception or time limit that follows.** First priority. A repair is built (PR 198) and is being
   checked independently; it is not merged.
5. **No production site can be installed.** Setup makes development sites only, a pilot included, and these accept media signed with
   test keys. Nothing outside the media vouches for the keys they carry. [Proposal](R11_PRODUCTION_INSTALL_MODE_PROPOSAL.md) for review.

## Register

| Area | State | Evidence or gap | Needs |
| --- | --- | --- | --- |
| Build from a clean checkout | PARTIAL | Shown for the internal candidate: one script builds and starts it from a fresh clone. Four inputs are not in Git and must be supplied by hash: the library, the vectors, the Manual store and two research tables. The full package build is not yet repeated | |
| Installation, guided setup | OPEN | Never run end to end ([DQ-1 plan](DQ1_EXECUTION_PLAN.md)) | **2nd machine** |
| Production installation mode | OPEN | Blocker 5. Design proposed, not built | Codex, Owner |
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
| Quotation register and research profile bound to a release | PARTIAL | Built and merged (PR 195); no package carries them yet | Codex |
| Search by meaning on a signed site | OPEN | Blocker 3 | Owner |
| Passages that stop before their limits | OPEN | Blocker 4 | |
| Notice on scanner text | DONE for development | 5,395 scanner pages and 1,990 AI-transcribed pages labelled, seen on screen in the reader and in answers; 104 pages with very little text say so. Not yet in the owner's evaluation build | |
| Quotations shown without their last check | FIXED in the code, not in any build | After 200 answers to one user in an hour, answers still appeared but skipped the re-check before display and lost their warning labels. Present since 15 December, so also in the owner's evaluation build of 24 December and in RC-3. Now the user's oldest record makes room, and quotations without a record are withheld. Tested through the real route | RC-3 is frozen: **Owner** to decide if it is ever used; Codex |
| Copies the register could not release | OPEN | 621 of its 2,745 entries are refused by the application because the permissions recorded for the copy conflict; they stay readable, not quotable | Codex |
| Third-party notices | DONE for RC-3 | Accepted by Codex for that exact package; to repeat for R1.1 | |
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

## What only the owner can do
1. Provide that machine. **Agreed on 24 December, for 12 January 2027.**
2. Issue, or appoint the authority that issues, the initial exclusion media for a pilot site. For the installation test alone, a
   test-only key is agreed.
3. Binding the register, the profile and the vectors: **the engineering is authorised**; production signing stays on hold. Open:
   confirming that quotation by default (17 December) replaces decision B8 (10 December) for copies with no
   demonstrated defect (PD-QP-01).
4. Appoint a Legal Reviewer, or confirm that the pilot is research use only without one.
5. Say whether the pilot is a production site or a marked development site ([proposal](R11_PRODUCTION_INSTALL_MODE_PROPOSAL.md)).
6. Lift the signing hold when the rest is done.

## Critical path to pilot readiness
1. Internal candidate from a clean checkout, with recorded evaluation (31 December).
2. Contract revision binding the register, the profile and the vectors; review by Codex.
3. Governed pilot library from approved corrections, and an R1.1 package.
4. Exclusion media, then DQ-1 and the restore on the second machine.
5. Owner gates: legal review position, signing, commissioning.

Items 3 and 4 decide the date. The machine and the test media are agreed for about 12 January; the R1.1 package is the open part.
If only RC-3 is tested then, the installation test must be repeated for R1.1, and 26 January is not realistic.
