# Mimamsa R1.1: joint morning report, 25 December 2026
From the engineer (Opus) and the independent reviewer (Fable). All measurements are scripts and AI judgement on questions written by AI. None is a legal review.

**In short**
- **There is a new evaluation build, r4, that you can start now.** It was tested on its own copy and accepted for evaluation. It is not a production release.
- **The search still misses too much.** On our 80 comparison questions it shows 51 of 150 critical provisions. For criminal procedure and evidence it is poor: on 40 fresh questions it showed none of the 47 needed.
- **Searching by words only is not a fallback.** It loses 24 of those 51 provisions.
- **A signed production site on 26 January is not realistic as things stand.** Part 9 lists what only you can decide.
- Nothing was signed, activated, sent out or merged into `main`.

| Word used here | Meaning |
| --- | --- |
| Implemented | written and merged into the release branch |
| Tested | checked independently by the reviewer |
| Accepted | good enough for evaluation use on this computer |
| Production-ready | **nothing has reached this state** |

## 1. Completed work
Each change below was merged into `release/r1.1` after a clean Codex review, green checks and the reviewer's agreement.

| PR | What it does | Commit | In r4 |
| --- | --- | --- | --- |
| [204](https://github.com/hariomahlawat/mimamsa-corpus/pull/204) | Finds a provision by name in the right law; quotations stop where they should | 779b0cbb | yes |
| [207](https://github.com/hariomahlawat/mimamsa-corpus/pull/207) | Signed installation sheet that vouches for the keys | 4bf70bbb | yes |
| [208](https://github.com/hariomahlawat/mimamsa-corpus/pull/208) | The kind of site (evaluation or production) is recorded and protected | 28ffa703 | yes |
| [209](https://github.com/hariomahlawat/mimamsa-corpus/pull/209) | Printed answers are complete | 0e3995e8 | yes |
| [210](https://github.com/hariomahlawat/mimamsa-corpus/pull/210) | Opens verified pages of the 2023 Entitlement Rules one by one; none is open yet | 81176a15 | yes |
| [212](https://github.com/hariomahlawat/mimamsa-corpus/pull/212) | Shared readiness checklist; list of the 237 corrected documents; altered files are refused | e804b273 | yes |
| [211](https://github.com/hariomahlawat/mimamsa-corpus/pull/211) | Exact check of the search data (approved by you) | 1f36f4ee | no |
| [213](https://github.com/hariomahlawat/mimamsa-corpus/pull/213) | Calibration measurements | 286975c6 | no |
| [214](https://github.com/hariomahlawat/mimamsa-corpus/pull/214) | Trial kit for the second computer | 709e49ab | no |
| [215](https://github.com/hariomahlawat/mimamsa-corpus/pull/215) | Older criminal Acts open section by section (approved by you) | af962fbc | no |
| [217](https://github.com/hariomahlawat/mimamsa-corpus/pull/217) | A build refuses a list of quotable pages made for another library | e1fc6bb0 | no |

[PR 216](https://github.com/hariomahlawat/mimamsa-corpus/pull/216), the repair of the bilingual documents, is finished and tested. It waits for your word (part 9).

**To be plain:** the checks of PR 204 and PR 209 each had a run that failed on the memory test and passed on repeat. You learned this about PR 204 only after its merge.

## 2. Evaluation build r4
- **Where:** `E:\Mimamsa-Internal\Research-Edition-2026-12-25-r4` (commit e804b273).
- **Start:** double-click "Start MIMAMSA.cmd". At the first start, choose a user name and password. The page opens after about a minute. Close the black window to stop.
- **New against r3:** provisions found by name; complete printing; a language notice and a link to the English page for the Tribunal's Procedure Rules; no start if a file was changed.
- **Going back:** r3 is kept at `E:\Mimamsa-Internal\Research-Edition-2026-12-24-r3`.

## 3. Search and accuracy, before and after
**The 80 comparison questions** (150 critical provisions; the questions have been used before):

| Version | Critical provisions shown | In the main list |
| --- | --- | --- |
| r3 | 51 | 48 |
| r4 | 51 | 48 |
| With the older criminal Acts (PR 215) | 51 | 48 |
| Trial library with the bilingual repair (PR 216) | 51 | 48 |
| Words only | 27 | 25 |

The night's work made the search safer and the documents more complete. It did not make it find more on these questions.

**Other measurements**
- **Named provisions:** 100 newly drawn provisions, each named in four ways, were found first in all 400 cases.
- **Older criminal Acts:** the 1973 Code opens at all 534 sections, the Evidence Act at 185 of 186 (before: 1). On 30 fresh questions critical provisions went from 15 to 17 of 63, none lost.
- **Bilingual documents:** in the trial library the Tribunal's rules open in English, 34 of 34, 10 of 10 and 3 of 3. This passed in the third round; the first two failed.
- **Everyday use, 14 questions:** 10 of 26 critical provisions were in the main list. By the strict marks, 1 of the 14 answers was enough on its own.
- **Unneeded text:** readers found about three passages in four of no use.
- **Wrong citation found this morning, also in r4:** rule 21 of the 2023 Entitlement Rules and rule 14 of the 2008 Rules include a letter of 1996 and instructions of 1946 that are printed after them. Do not cite those parts as rule 21 or rule 14. (Corrected after sending: they do belong to the Rules, as their Annexures I to III, to which the opening rules refer for certain cases.) Six other documents have a similar fault at their last provision (Navy Regulations part II, Navy Act, Air Force Act, Bharatiya Nyaya Sanhita, Tribunal Act, Disposal of Private Property Act); there it is forms or the Bill's statement of reasons.

**Criminal law, your new priority**
- **Starting point:** 40 fresh, sealed questions; none of the 47 needed criminal provisions was shown, and 12 of 25 in service law.
- **First idea, tested without touching the program, and dropped:** everyday sentences written for each section find the right section more often (11 of 24 among the first three of its Act, 6 before). But they would bring criminal law into 77 of 80 service questions that do not need it.
- **Next:** the same sentences for service law, so that both compete on equal terms.

## 4. Production installation

| Part | State |
| --- | --- |
| Kind of site recorded; signed installation sheet | implemented, reviewed; never installed on another computer |
| Production step in Setup | written, kept closed until you release it |
| Trial on the second computer | kit implemented; **the trial has never been run** |
| Signing of the search model | not solved: no key may sign it today, so a production site refuses it |
| Production library | list of 237 corrected documents checked; library not built, as it needs approved corrections |

The reviewer has not run any part of the installer.

## 5. Calibration and technical blockers
Measured on this computer only. No limit was set.

| Check | Result | Recommendation |
| --- | --- | --- |
| Links between documents | no false alarm in 107 runs; 100 of 100 planted faults found | check everything (6.5 seconds) |
| Word index | a sample found 8 of 20 planted faults, the complete check 20 of 20 | check everything (44 seconds) |
| Search data by meaning | all 15,521 entries that were repeated came out exactly the same (the file holds 15,522) | check everything (1 to 2 hours, estimated) |

**Blockers**
1. No other processor has been tested.
2. No key may sign the search model.
3. The memory test for repeated library changes failed in 10 of 54 finished runs, and in later runs too. The cause is unknown and older than this night's work. Until it is settled, only one library change per start is allowed.

## 6. Corpus admission
- **237 corrected documents (2,056 pages)** are all marked experimental. A production site refuses every one of them.
- **Proposed order:** (1) 2008 Entitlement Rules and three damaged letters, 61 pages; (2) 2023 Entitlement Rules and the other letters, 227 pages; (3) Army Rules notifications, 185 pages; (4) 198 Tribunal decisions, which keep their earlier text for the pilot.
- **With Astra:** the 121 pension pages and 185 Army Rules pages. No results are back, so no page of the 2023 Rules is open for quotation yet.
- **For the human reviewer:** four offline comparison sheets and a guide are ready.
- **Two languages:** of 72,896 pages, three documents lost readable English behind unreadable Hindi, all three of the Tribunal. They are repaired in the trial library.
- **Your 28 corrections of 17 December** had never been switched on in any build. All 28 are now in the trial library.
- **Still open:** Pension Regulations Part I opens at only 114 of about 196 regulations.

## 7. Words only against words and meaning
**Words only is not acceptable as the only search.**
- It loses 24 of 51 critical provisions (47%); the limit fixed beforehand was 10%.
- Among those lost: leave to appeal to the Supreme Court, complaints, reporting absence, and the inquiry into lost weapons.
- On 24 questions, two readers found a directly useful passage in 17 answers with meaning and in 8 without. Neither version misled them.

**Recommendation, not adopted:** if a site must open before the search model is authorised, offer reading, browsing and opening provisions by number, and mark the question assistant as limited.

## 8. Disk, memory and interrupted jobs
- **Disk:** 16 to 17 GB free on C:, 18 GB on E:. Lowest during the night: 11.7 GB on C:. Only our own trial copies and compiled files were removed; all removals are logged.
- **Memory:** 2 to 3 GB free, enough for one large job at a time.
- **Interruptions:** Codex was unavailable from 01:07 to 03:54. Nothing was merged without it, and no job was lost.

## 9. Your decisions, in order of urgency
**This week**
1. **(Decided on 25 December: approved and merged; a build check must keep it together with the corrected Tribunal pages.)** Merge PR 216 (bilingual repair)? We recommend yes, and into a build only together with the corrected Tribunal pages.
2. **Two new groups on the disciplinary task page:** civil police and criminal courts; after a summary court-martial. We recommend yes. Our everyday questions showed that these matters are missing.
3. **Two test keys instead of one** for the installation trial, both destroyed afterwards. We recommend yes; you have approved one.
4. **One longer, bounded memory test.** We recommend yes: it shows whether memory use levels off or keeps growing.

**By the first days of January, or 26 January cannot be met**

5. **Who may sign the search model?** We recommend a separate, named purpose for the holder of the release key.
6. **Who holds the register, release and trust-list keys,** and who issues the production exclusion list?
7. **Which second computer,** and is it the one the site will run on?
8. **A Legal Reviewer, or a pilot stated to be for research only?**
9. **Is an AI check such as Astra's enough** for corrected pages beyond the 121 pension pages?
10. **Complete checks instead of samples** at a production site? We recommend yes, after confirming the times on the target computer.
11. **May a pilot site hold search data made from the Manual's notes?** This must be settled before the production library is built. Opus recommends no for the pilot, because leaving them out needs no further permission. What the search would lose without them has not been measured.

**Later**

12. AI-written search aids in a production library, only if a test succeeds.
13. May the 17 pension letters be quoted once their corrected text is accepted? They stay closed until then.
14. Lifting the signing hold: last of all.

## 10. Remaining work and readiness
**26 January:** an evaluation build on this computer exists today. A signed production site is possible only if decisions 5 to 11 are settled in the first days of January and the trial finds nothing serious. Realistic without shortening any check: a completed installation and restore trial, and a candidate ready for signing.

| Step | Depends on | Time once unblocked |
| --- | --- | --- |
| 1. Decisions 5 to 11 | you | |
| 2. Corrected pages accepted | Astra, your reviewer, Fable | no basis for a date |
| 3. Library from approved corrections | step 2 | about 3 hours to build, then comparison and repairs |
| 4. Package for the trial; choice of release by 8 January | Opus, Codex | not estimated |
| 5. Trial on the second computer | the computer by 12 January, a person at it | 1 to 2 hours, plus calibration |
| 6. Repairs and a second trial | what the trial finds | unknown |
| 7. Signing and commissioning | you and the key holders | on hold |

**Next in search, in your order**
1. Bilingual repair, after your decision on PR 216.
2. Finding criminal law by dates and circumstances: second idea, marks already fixed.
3. The wrong ending of the last rule in both Entitlement Rules and six other documents: marks fixed, nothing built.
4. Pension Regulations Part I.
