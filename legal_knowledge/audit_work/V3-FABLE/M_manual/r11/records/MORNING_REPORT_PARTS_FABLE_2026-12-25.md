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
- **Merged into release/r1.1 on 25 December, about 04:00:** PR 204 (named provision), PR 208 (kind of site) and PR 210 (2023 Rules page by page), each at the commit the reviewer agreed, each with a clean Codex review. PR 204's check had two runs: one passed at once, the other failed on the memory test V3A-16 and passed on repeat.
- **r4 candidates from separate copies:** start, restart, saved work, tamper check and answers are right; no outside connection was seen. The first candidate printed blank sheets. The second (PR 209) prints whole answers. It could print a question that was never asked; that is fixed, and long titles are no longer cut (dfde8e95: printed, agreed, Codex clean, merged as 0e3995e8; its memory test failed in one of three attempts).
- **r4 (e804b273) accepted by the reviewer as an evaluation build:** answers identical to the tested candidate, 400 of 400 named provisions first, whole printouts, saved work kept, altered files refused.
- **Fourteen everyday questions:** 10 of 26 critical provisions in the main list, 2 under further provisions, 5 as links only, 9 not shown. By the strict marks fixed beforehand 1 of 14 is usable. Two everyday matters are covered neither by the answers nor by the task pages: a soldier arrested by the police, and what follows a summary court martial.
- **Repaired division of the old Acts (search candidate A, PR 215; passed its tests, approved by the owner on 25 December and merged; not in r4):** the Evidence Act opens at 185 of 186 sections (before: 1), the 1973 Code at all 534. On the 80 used questions critical provisions stay at 51 of 150, none lost. On 30 fresh questions: 3 to 4 of 33 for events before 1 July 2024, 12 to 13 of 30 for others, none lost; four blind AI readers found no more irrelevant or misleading passages. **Limit:** of 18 critical sections in the two old Acts the search shows 1. They can be opened, but the search rarely chooses them; of 24 such sections in old and new criminal Acts together it shows 2. The sections are crowded out by service law, not lost in their own Act; the next change must choose within each body of law a question touches. In the 12 changed answers more than four in five passages were judged of no use, in both versions.
- **Trial library (exp18h, never a release):** adds the 30 Tribunal pages read twice and the 28 catalogue corrections approved on 17 December, which no build had ever switched on. It also holds corrected text of 17 pension letters, not quotable. **Tested in three rounds; passed in the third** (PR 216 at d978d4a8, not merged at the time of writing): the Tribunal's rules open by number in English, 34 of 34, 10 of 10 and 3 of 3; no critical provision is lost (51 of 150 before and after); both languages are kept; the evaluated search data is unchanged. The first two rounds failed: rules opened as unreadable Hindi, then one rule ran on into a second set of rules. Pension Regulations Part I stays undivided: only 114 of about 196 regulations come out separately. Not in r4.
- **Found on the way, open:** the last rule of both Entitlement Rules (2008 rule 14, 2023 rule 21) takes in the annexes printed after it, about 30,000 characters each.

## 6. Corpus admission
- 237 corrected documents (2,056 pages) are on the register, all marked experimental. A production site refuses them all.
- The present library carries 223 of them (1,990 pages). 66 pages of Defence Ministry letters were refused by the build and still show scanner text; 56 of these have a missing or different number. The repaired register is verified, and the next library build should take them in.
- Only two of these documents reached any of the 80 answers: the 2008 Entitlement Rules (9 answers) and the 1954 Gazette print of the Army Rules (1).
- **Proposed order, agreed with the engineer:** (1) 2008 Rules (23 pages) and three letters that lose much of their text (38 pages); (2) 2023 Rules (186) and the other letters (41); (3) Army Rules notifications (185); (4) 198 Tribunal orders and judgments stay on their earlier text for the pilot.
- **With Astra:** pension pages (Batch 005) and 185 Army Rules Gazette pages (Batch 008, folder `verification/astra/batch_008_army_rules_gazette_185/` of the private dataset). No results are back. The 42 pages of the 2008 and 2023 Rules in Batch 005 have exactly the text the application serves, so a result can be used at once. PR 210 (merged) opens verified 2023 pages for quotation in evaluation builds only. A recorded defect keeps a page closed until the accepted review settles that defect by name. No page is open yet.
- **For the human reviewer:** four offline comparison sheets and a guide are ready.
- **Two languages:** of 72,896 pages, three documents lose readable English behind unreadable Hindi: the AFT Procedure Rules 2008 (about 30 rules), the 2011 Amendment Rules (rules 1 and 3) and the Investigation Rules 2008 (rule 3).

## 7. Words only against words and meaning
- **Verdict by marks fixed before the run: words only is not acceptable as the only search.** Net loss 24 of 51 critical provisions (47%); the limit was 10%.
- 12 of the 27 lost had stood first, among them leave to appeal to the Supreme Court, complaints, reporting absence, and the inquiry into lost weapons.
- Two blind readers on 24 questions: a directly useful passage in 17 with meaning, 8 without. Neither arm misled.
- **Recommendation, not adopted:** do not commission a production site on words only. If a site must open before a model is authorised, offer reading, browsing and opening provisions by number, and mark the question assistant as limited.
- **What this makes necessary:** authority to use the search model in production, a calibrated check for it, and search data a site can reproduce. New single-text vectors failed their gate on 24 December. The evaluated vectors can now be checked by repeating the groups they were made in (PR 211): all 971 groups, 15,521 vectors, were identical by the engineer's run; the reviewer repeated 4 groups with a separate program, also identical. Not shown on another processor. Not a lasting method: later libraries should be made one text at a time and evaluated once.

## 9. Decisions, reviewer's list in order (to be merged with the engineer's)
1. Whether the search model may be signed for production, and who holds that key. Words only is not a substitute.
2. Whether an AI comparison such as Astra's is enough to admit corrected pages other than the 121 pension pages.
3. Whether the pilot has a Legal Reviewer, or is for research only.
4. Who holds the register, release and trust-list keys and the production exclusion list.
5. Acceptance of the calibration limits, once measured.
6. Two new groups on the disciplinary task page: civil police and criminal courts; after a summary court-martial. The provisions were read and fit; BNSS 521 and Tribunal Act 15 are asked for in addition. Recommendation: add them.
7. How many groups of the search data a production site must repeat: all (recommended) or a sample. (PR 211 itself is decided: approved by the owner on 25 December in the engineer's session, merged at 7cca4e7a.)
8. Memory test V3A-16: whether a longer test may run. It fails in about one run in five, before tonight's work too, and the cause is unknown. A run with many more library changes would show whether memory levels off or keeps rising. The owner has suspended such runs. Until it is settled: one library change per start.
9. Later, only if a test succeeds: AI-written search aids in a production library, never shown and never evidence.
10. Merging PR 216 (bilingual repair), asked by the engineer.
11. Lifting the signing hold: last, after the above.

**Decided on 25 December in the engineer's session:** PR 211 and PR 215.

## 10. For remaining work
- Owner's priority after the bilingual repair: finding criminal law for a situation, old and new, by dates and circumstances. Marks are registered (records/CRIMINAL_LAW_RETRIEVAL_REGISTERED_2026-12-25.md). Starting point: 2 of 24 critical provisions shown. First idea tested offline and closed: everyday sentences for each section put the right section among the first three of its Act for 11 of 24 (6 before), but would have brought criminal law into 77 of 80 service questions that do not need it. Next: the same aids for service law, so that all compete on equal terms. No program code.

## For parts 4 and 5 (reviewer's corrections)
- V3A-16: 10 failures in 54 completed jobs, counted over every attempt of the last 100 runs up to 04:00, growth 25 to 40 MB against 24. Later: PR 209's dfde8e95 failed once in two runs. The reviewer's earlier "15 passes, then 3 failures" was wrong: it had read only last attempts.
- Nothing in the installer was run by the reviewer. The installation test needs two test-only keys, both destroyed afterwards.
