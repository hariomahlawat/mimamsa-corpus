# Morning report, 25 December 2026: reviewer's parts (draft, updated through the night)
Measurements are scripts and AI judgement, not legal review.

## 3. Search and accuracy, before and after
80 used questions with 150 critical provisions. The key was made by AI. The questions have been seen, so this is a comparison, not an acceptance.

| | Build r3 | Commit 062d7527 | Words only |
| --- | --- | --- | --- |
| critical provisions shown anywhere | 51 | 51 | 27 |
| in the main list | 48 | 48 | 25 |
| in the first six | 42 | 42 | 20 |

- **The named-provision repair changed none of these 80 answers.** It concerns questions that name a provision by number.
- **Two acceptances withdrawn.** The reviewer accepted 74ca6bd3 and then 062d7527. Codex found faults in both that the reviewer's check had missed. The check is now wider, and only the final commit counts.
- **Weakness that remains:** two critical provisions in three are not shown, and readers found about three passages in four of no use.
- **PR 204 at d97c674b:** all of the reviewer's checks pass. Not merged: Codex has not reviewed it.
- **r4 candidates from separate copies:** start, restart, saved work, tamper check and answers are right; no outside connection was seen. The first candidate printed blank sheets. The second (PR 209) prints whole answers, but could print a question that was never asked; fix asked for.
- **Fourteen everyday questions:** 10 of 26 critical provisions in the main list, 2 under further provisions, 5 as links only, 9 not shown. By the strict marks fixed beforehand 1 of 14 is usable. Two everyday matters are covered neither by the answers nor by the task pages: a soldier arrested by the police, and what follows a summary court martial.

## 6. Corpus admission
- 237 corrected documents (2,056 pages) are on the register, all marked experimental. A production site refuses them all.
- The present library carries 223 of them (1,990 pages). 66 pages of Defence Ministry letters were refused by the build and still show scanner text; 56 of these have a missing or different number. The repaired register is verified, and the next library build should take them in.
- Only two of these documents reached any of the 80 answers: the 2008 Entitlement Rules (9 answers) and the 1954 Gazette print of the Army Rules (1).
- **Proposed order:** (1) 2008 Rules; (2) 2023 Rules pages 1 to 19; (3) 17 Defence Ministry letters; (4) 1954 Gazette print; (5) Army Rules amendments, 132 pages; (6) the rest of the 2023 Rules. 198 judgments can stay out of the first production library.
- **With Astra:** pension pages (Batch 005) and 185 Army Rules Gazette pages (Batch 008, folder `verification/astra/batch_008_army_rules_gazette_185/` of the private dataset). No results are back.
- **For the human reviewer:** four offline comparison sheets and a guide are ready.
- **Two languages:** of 72,896 pages, three documents lose readable English behind unreadable Hindi: the AFT Procedure Rules 2008 (about 30 rules), the 2011 Amendment Rules (rules 1 and 3) and the Investigation Rules 2008 (rule 3).

## 7. Words only against words and meaning
- **Verdict by marks fixed before the run: words only is not acceptable as the only search.** Net loss 24 of 51 critical provisions (47%); the limit was 10%.
- 12 of the 27 lost had stood first, among them leave to appeal to the Supreme Court, complaints, reporting absence, and the inquiry into lost weapons.
- Two blind readers on 24 questions: a directly useful passage in 17 with meaning, 8 without. Neither arm misled.
- **Recommendation, not adopted:** do not commission a production site on words only. If a site must open before a model is authorised, offer reading, browsing and opening provisions by number, and mark the question assistant as limited.
- **What this makes necessary:** authority to use the search model in production, a calibrated check for it, and search data a site can reproduce. The last failed its gate on 24 December and needs a repaired candidate.

## 9. Decisions, reviewer's list in order (to be merged with the engineer's)
1. Whether the search model may be signed for production, and who holds that key. Words only is not a substitute.
2. Whether an AI comparison such as Astra's is enough to admit corrected pages other than the 121 pension pages.
3. Whether the pilot has a Legal Reviewer, or is for research only.
4. Who holds the register, release and trust-list keys and the production exclusion list.
5. Acceptance of the calibration limits, once measured.
6. Lifting the signing hold: last, after the above.
