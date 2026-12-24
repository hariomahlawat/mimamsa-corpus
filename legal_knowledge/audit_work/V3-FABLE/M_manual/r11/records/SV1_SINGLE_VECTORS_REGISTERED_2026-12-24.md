# SV1: vectors a site can reproduce, against the evaluated ones (registered 24 December 2026)

Written before any question exists, before either arm is asked anything, and before any reading. AI judgement throughout, not legal review.

**Why now.** A signed site re-embeds a sample and compares it with the released vectors. The evaluated WP7 vectors were made in batches of 16 and the model's output depends on the batch, so they fail (0.029 against a tolerance of 0.0001) and the site would search by words only. Vectors made one text at a time pass. They change answers: 149 of 933 main passages over 114 seen questions (Opus). This is a stated operational deficiency, not a ranking experiment. The tolerance is not in question here and stays.

**What is already known, and stands.** On 19 December such vectors FAILED the registered gate of no keyed loss (15 gained, 5 lost; decision PD-V1-01). That result is not reopened. The gate is kept below unchanged.

## Arms
- **B:** WP7 as evaluated, batched vectors.
- **S:** the same program, library, profile and tables, with `meaning-r22-exp18g-single.mvs` (SHA-256 beginning 4d593b73).

Only the vector file differs. Opus supplies the program hash, release name, settings and both vector hashes before the run. Neither arm changes afterwards. The two arms must agree exactly when both are given the same vector file (10 seen questions); otherwise the run is invalid.

## Questions
80 new ones: 40 officer problems and 40 plain questions, spread over discipline, administrative action, courts of inquiry and court-martial procedure, remedies, and pension and disability. The writers see only held prints. No question names a provision or an instrument. Other agents mark the critical provisions from the question alone; a provision counts when writer and marker both name it. Every key is checked against its page. The set stays sealed from Opus and is used once. Sets W and Z stay unopened. Fingerprints are added here before either arm is asked.

## Tests

**Test 1, the standing gate.** No critical provision shown by B is missing from S. Reported as pass or fail, with every loss.

**Test 2, net effect.** All needed:

| # | Condition |
| --- | --- |
| 1 | Critical provisions shown in the main list: S not more than 2 percentage points below B, and the lower end of the 95% interval (resampled by question) above −5 points. |
| 2 | Critical provisions in the first six: S not more than 2 points below B. |
| 3 | Irrelevant share of everything shown (main list and collapsed): S at most 2 points above B (RB1-5). |
| 4 | Median characters in the main list: S at most 10% above B (RB1-3), and at most 20% above over the questions that changed. |
| 5 | Questions with a misleading passage, both readers: S no more than B. |
| 6 | Among passages shown by only one arm, the share that bears on the question is no lower for S than for B. |

If the interval in condition 1 is too wide to decide, the result is "not shown", which counts as not met. The set is not enlarged afterwards.

**Reading.** Two readers judge every question whose answer differs. They see the question and one arm's passages at a time, do not know the arm or the key, and no reader sees the same question twice. Conditions 3, 5 and 6 use both readers. Conditions 1, 2 and 4 are mechanical.

## What each result allows
- **Both tests pass:** S may replace B in the candidate, with this record.
- **Test 1 fails and Test 2 passes:** this is a FAIL of the standing gate. S is adopted only if the owner grants an explicit exception. Losses are listed for the owner by provision.
- **Test 2 fails:** S is not recommended. A signed site searches by words only until another remedy is found.

Test 2 is less strict than Test 1. It is here because replacing vectors always swaps some passages, so the owner needs the size and direction of the change. It does not replace Test 1.

## Reported, not gated
Results by area and by question type; the distance from the frozen CAND-3 anchor for the main-list length (WP7 itself stands by the owner's exception PD-Y-02); abstentions; time to answer.

## Limits
Questions, keys and reading come from one model family, which also built the application. Agreement among them is not independent confirmation. A pass approves neither the law shown nor signing; signing stays on hold.

## Addendum 1, 24 December: the set is sealed, before either arm is asked anything

- **Written:** 80 questions, 16 in each of five areas: discipline, courts of inquiry, summary of evidence, administrative action (with complaints and petitions), service and pension (with appeals). Remedies have no area of their own.
- **Key:** writers named 162 provisions and markers 171; both named 151. One is taken out below, leaving **150 critical provisions on 77 questions** (106 on officer problems, 44 on plain questions).
- **One flawed question:** its facts fall before 1 January 2008, and the rules held for that date are not the ones its key names. It has no critical provision. It stays in for conditions 3 to 6. Two other questions have no provision named by both, and are treated the same way.
- **Checks:** every writer's anchor was found on its page by script; no question names a provision or an instrument.
- **Two small departures by the agents:** a search by one writer returned lines from a law file outside its list, and one marker's search ran over such a file without a match. Neither says it used anything from them.

SHA-256 (files held outside the repository):
- PROBLEMS.json: 937d153298013ed0c8978261ba0a9306642fe2f3e8c7450d3743a8bfdc04cbf3
- KEY_FINAL.json: fc7a1cd71d22b332a2e0e615ad4884d96cb1fa98bfb04ee6055ff34d248bb9f5
- KEY_BOTH.json, before the flawed question was taken out: 5a8a169e366c31a418a9c3bb33ae15db4c618f5adf7505009a9f1ad2e7d23296

## Addendum 2, 24 December: how the tests are computed, fixed before either arm is asked anything

No test or limit changes. This settles what the wording above left open.

- **"Shown":** a script compares each passage with the numbered provisions of the six prints. A provision is shown when at least 12 of its own words (or 60% of a shorter one) appear in the passage, its printed opening or its continuation. Notes printed under an Army Rule are not the rule's own words and do not count. The looser count, with notes, is reported beside it.
- **Test 1** counts a provision shown anywhere in the answer, main list or collapsed. Moving out of the main list is caught by condition 1, not by Test 1.
- **Conditions 1 and 2:** percentages are of the 150 critical provisions. The interval uses 10,000 resamples of the 77 questions.
- **Conditions 3, 5 and 6** use the questions whose answers differ. The others are identical in both arms, and leaving them out makes condition 3 stricter. The two readers' counts are added together. For condition 5, both readers must call the same passage misleading. For condition 6, "bears on the question" means direct or supplementary.
- **Condition 4** counts the characters of the passages, openings and continuations in the main list.

**Checks on the script.** Every key provision has a place in the index. Of the writers' 211 anchors, all but one fall inside the provision they name; the exception belongs to the neighbouring rule (question d2). On set Y, already used and unsealed, the same answers compared with themselves gave no change, and a different arm gave the changes known from that evaluation. Planted readings came back with the planted totals.

**Limit.** The script tells whether a provision's words are shown, not whether the needed limb of it is. A long provision can count as shown on the wrong part.

SHA-256, first 16 characters:
- provs.py: c516585fbab5e3ee
- sv_ask.py: 7217f3c406b8bf29
- sv_mech.py: e439666a327a05f5
- sv_pack.py: ce3a740266ada8d8
- sv_read.py: 654368a4c5d4aa40
- read_PROMPT.txt: 4f50d69f685d89ed

## Addendum 3, 24 December: the arms, before the first question is asked

- **Program, both arms:** commit f193f38e, one folder. SHA-256 begins: Web 6a36fb1d, Core 0eb10781, Hybrid 3979ebc4.
- **Release:** R16-mkr3d-exp-18g-20261224-277ce6f4. Profile WP7, f03bbee6. Settings as the owner's evaluation build r2; register a122a69d.
- **B:** vectors 73cc82890fc922d0b6dafb7ffe11c2b2e7bc35178d5f7c311f065aedf5a57d9d. **S:** vectors 4d593b73af8d869592dceddf34d93b37ae5b4e377ca39fa9cead36362abd572f.
- **Same vectors, same answers (Opus's check):** 10 of 10 seen questions equal in every field except ids and timings.
- **The other remedy failed:** batched vectors built again from empty matched the evaluated ones for only 208 of the first 5,040 texts (Opus). The evaluated file cannot be reproduced, so this comparison is needed.
- **Time to answer is not reported:** the computer is short of memory with both arms running.

## Addendum 4, 24 December: a fault in the scoring script, found after asking and before any reading

All 160 answers were received without error. The first scoring reported one loss (question d1, Regulations para 393). Checking it by eye showed a script fault.

- **Fault:** the script could match one passage to several places in the print where the wording repeats. One short Army Act passage was credited with sections 40 to 58. Para 393 was never shown by either arm.
- **Correction:** each word of a passage may match one place only, in order. On 300 cut-out stretches of print the corrected script was exact 297 times. New provs.py: a601b7ad59bbe8dd. No test, limit, key or answer was changed.
- **Second method, sharing no matching code:** strings of 8 words found only in the key provision. It gives the same totals, the same 7 gains and no complete loss.

| | First script | Corrected |
| --- | --- | --- |
| Critical provisions in the main list, B / S (of 150) | 53 / 58 | 48 / 53 |
| First six, B / S | 46 / 50 | 42 / 46 |
| Anywhere, B / S | 57 / 63 | 51 / 58 |
| Lost / gained | 1 / 7 | 0 / 7 |
| Condition 1 | +3.3 points, −1.3 to +8.0 | +3.3 points, −1.3 to +8.0: met |
| Condition 2 | +2.7 points | +2.7 points: met |
| Condition 4 | 1.050; changed questions 1.000 | the same: met |

**Test 1 is recorded as NOT PASSED, although the corrected script finds no loss.** Looking for the exact critical words, not only the provision, shows one real loss. For question a10, S still shows section 30 of the Tribunal Act but stops before the ninety-day limit for appeal, which writer and marker both called critical. By the same check S gains four critical limbs. The correction would turn a fail into a pass, so the stricter reading is taken. Adoption needs the owner's explicit exception.

**Both arms miss most of what matters.** B shows 51 of the 150 critical provisions, S 58. That is a finding about the search itself, not about the vectors.

## Result, 24 December: NOT ADOPTED

AI judgement, not legal review. Two readers judged each of the 154 answers to the 77 questions that differ, without knowing the arm.

| Test | B (evaluated) | S (reproducible) | Result |
| --- | --- | --- | --- |
| **Test 1**, no critical provision lost | | one time limit cut off (a10) | **NOT PASSED** |
| 1. Critical provisions, main list (of 150) | 48 | 53 | met |
| 2. First six | 42 | 46 | met |
| 3. Irrelevant share | 76.6% | 75.7% | met |
| 4. Main-list length | 1 | 1.050 | met |
| 5. Questions with a passage both readers call misleading | 3 | 5 | **NOT MET** |
| 6. Passages only one arm shows: share that bears on the question | 14.8% | 20.3% | met |

**Test 2 is not met, because condition 5 fails.** The readers agreed on the class of 95% of 1,497 passages.

**The two extra misleading questions**
- **p1, real:** S shows the definition of duty in the 2008 Rules but stops before organised games.
- **a4, probably reader noise:** both arms show the same passage; both readers flagged it in S, one in B. Leaving it out would still give 3 against 4.

**Consequence, as registered:** S is not recommended, and a signed site searches by words only until another remedy is found. The owner can still decide otherwise; the record would then be an exception to both tests.

**What the two real harms share.** In a10 and p1 the right provision was found and then cut before the words that mattered. S puts more of the right provisions in front of the officer, by every count. The fault to repair is where a passage is cut, not which vectors are used.

## What the search misses (used set from now on, diagnosis only)

| | Critical provisions | Shown by B | Shown by S |
| --- | --- | --- | --- |
| Officer problems | 106 | 26 | 33 |
| Plain questions | 44 | 25 | 25 |
| Army Act | 24 | 9 | 10 |
| Army Rules | 45 | 11 | 13 |
| Regulations, Volume I | 54 | 21 | 23 |
| Regulations, Volume II | 12 | 5 | 6 |
| Tribunal Act | 7 | 4 | 4 |
| 2008 Entitlement Rules | 8 | 1 | 2 |

- **33 of 77 questions show no critical provision at all with B**, 30 with S.
- **Weakest areas:** summary of evidence (officer problems 3 of 19 in both arms) and pensions (3 of 21 with B, 6 with S).
- **About three passages in four are of no use** for the question, by both readers.
- Narrative problems do much worse than plain questions about the same law.

## Diagnosis with the passage repair (2d74eeb8, replacement vectors), 24 December
The owner's first point, on the 80 used questions, by script. Diagnosis only: nothing is adopted, and SV1 stays not passed. The passages are the same as in the SV1 run in 80 of 80 answers, so only the added words differ.

| Question | Answer |
| --- | --- |
| Are the seven additional critical provisions kept? | **Yes.** 58 against 51 with the current vectors; none that the current ones show is lost |
| Is the ninety-day appeal limit back? | **Only one click away.** The passage still stops before it. The fold holds it. The current vectors print it outright |
| Are the misleading additions gone? | **Not shown.** Every passage is still there. The pension one has no added words and no fold. The one on Army Rules now prints a proviso; whether that is enough has not been read |

Exact critical words, 201 checked (visible / in the fold / missing):
- current vectors, no repair: 35 / 0 / 166
- replacement, no repair: 38 / 0 / 163
- current, with repair: 39 / 32 / 130
- replacement, with repair: 41 / 40 / 120

These include the outright limits that failed the blind reading. A fold-only version would have to be counted again.

**Conclusion.** The gains can be kept and the deadline reached by a click, but not seen at once, and the pension problem remains. That does not support changing the search data now.
