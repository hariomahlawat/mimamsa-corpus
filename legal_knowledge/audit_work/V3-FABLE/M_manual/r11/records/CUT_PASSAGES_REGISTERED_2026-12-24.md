# Cut passages: size of the fault, and the pass marks for its repair (registered 24 December 2026)

Written before any repair is designed or built. The owner gave this first priority: "Ensure exceptions, provisos, deadlines and qualifying conditions are preserved wherever practicable." Script counts and AI judgement, not legal review.

## Size of the fault
Passages quoted from the Army Act, Army Rules, Regulations (two volumes) and Tribunal Act, on two sets already used.

| Main-list passages | Set Y (60 problems) | SV1, current vectors (80 questions) |
| --- | --- | --- |
| Placed in one of the five prints | 572 | 435 |
| Stop before their provision ends | 409 (72%) | 291 (67%) |
| Of these, leave out limiting words | 234 (57%) | 184 (63%) |
| Of these, missing limiting sentences total 500 characters or fewer | 147 | 92 |

| Way to repair | Main-list length, median reply | Longest tenth |
| --- | --- | --- |
| Always show the whole provision | 2.2 to 2.6 times | 3.6 to 3.7 times |
| Finish it when 600 characters or fewer remain | +7% to +11% | +19% to +21% |
| Add only the missing limiting sentences when they total 500 or fewer | +6% to +10% | +18% to +20% |

"Limiting words" are found by a word list (provided that, unless, except, shall not, within so many days, subject to and the like). It finds too much rather than too little, and cannot tell whether a limit matters to the case.

**What earlier work showed.** Naming a missing limit ("See also section 81") did not help and was not adopted. Readers said the limit was named but not stated. The words themselves must be on the page.

## Pass marks
**Step 1, by script, on used sets.** All needed:
1. Same passages in the same order as the evaluated candidate, and no word of them removed.
2. Added words are exact text of the same provision, marked where something is left out, with their page.
3. At least half of the cut passages that now leave out limiting words show them.
4. Median main-list length at most 10% above the evaluated candidate (RB1-3), and at most 20% above over the replies that changed.
5. Nothing is quoted from a page that may not be quoted.

**Step 2, blind reading of 40 development cases, two readers, with and without.** All needed:
1. Passages misleading for want of a limit: at least halved.
2. No passage newly called misleading by both readers.
3. Of the added texts, at least half bear on the facts, by both readers.

**Step 3.** The repaired candidate is tested with the current vectors, and with the replacement vectors as a separate arm. That answers the owner's question whether the seven gains can be kept without the lost limit and the extra misleading results. A fresh sealed set is used once, for the complete candidate, not for each trial.

The rule must be general. It may not be built from SV1 or set Y questions, or name particular provisions.

## Result of step 1 on the first repair (39425194, PR 198), 24 December: NOT PASSED
Asked the 80 SV1 questions, now a used set, with the current vectors. Opus built this before my pass marks reached it; the marks are unchanged. Script counts, not legal review. The repair shows a few more words after a passage, and folds later conditions under one line that the officer must open.

| Pass mark | Found | |
| --- | --- | --- |
| 1. Same passages, same order | 80 of 80 answers | met |
| 2. Added words belong to the same provision | five main prints: 0 of 564 parts from another provision. Other rules: 4 provisions show another rule's or another instrument's words | **NOT MET** |
| 3. At least half of the 184 cut passages now show their limiting words | 33 show at least one without a click (29 show all); 145 counting folded words (108 show all) | **NOT MET** |
| 4. Main list at most 10% longer | median list 5,640 to 6,488 characters, +15%, folded words not counted. Median answer +10.0% | **NOT MET** |
| 5. No quotation from a restricted page | the code refuses such pages; not separately tested | not tested |

**Critical words.** The question writers noted the exact critical words of 201 points before any repair existed. In 44, the provision was shown but those words were cut off.
- 1 is now visible, 13 are under the fold, **30 are still missing**.
- Of the 30: 17 were not picked by their wording (mostly lettered paragraphs that state a duty or a power, not an exception), 11 are in provisions where sentences were left out for length, and 2 are in the notes.
- No critical words were lost.

**Words of another provision under this provision's name**
- AFT Procedure Rules: the scan reads "15" as "45", so the thirty-day limits of Rules 17 and 18 appear under "Rule 45".
- AFT investigation rules: a definition from Rule 2 appears under Rule 10.
- AFT Practice Rules: Rule 19 appears under Rule 18, because the scan has a comma after the number.
- 2008 Entitlement Rules: conditions from a separate 1996 letter on cadets, bound in the same file, appear under Rule 14 (appeals).

These matter most: a time limit shown under the wrong rule is worse than one left out.

## Scanner-text warning, checked on screen (39425194)
Shown in the reader above the page, and on the answer passage with a link to the page image. Absent on the digital page I opened. All 69 answer passages in the set that come from listed pages carry it. The wording for pages where most of the text is missing is not there yet.

## Correction to step 1, same day: five provisions, not four
The table says none of 564 parts in the five main prints came from elsewhere. **That is wrong.** One did: words from the Tribunal Act's Statement of Objects and Reasons appear as a condition of section 43, the last section. My script let the last section run to the end of the file, so it could not see this.

A new checker (cut_passages_wrong_provision.py) looks in every statute for another provision's heading, an annexed letter or a statement of objects between the passage and the added words. On these 80 answers it lists 12 provisions. All five known faults are among them; the other seven are numbered notes or footnotes, by eye. It cannot see a heading the scan has lost.

## Step 1, second run (a54693f5), 24 December: NOT PASSED, one clear failure left
Same 80 questions, current vectors, same counting; the script was changed only to read the new fields. Later conditions are now printed with the passage; the fold holds the whole remainder.

| Pass mark | First run | Second run | |
| --- | --- | --- | --- |
| 1. Same passages, same order | 80 of 80 | 80 of 80 | met |
| 2. Words from another provision | 5 provisions | none found; one stray chapter heading in a fold | met |
| 3. Cut passages now showing their limiting words, of 184 | 33 at least one, 29 all | 111 at least one (60%), 45 all (24%) | see below |
| 4. Main list at most 10% longer | +15% | +13.1% on the median list, +13.6% on the median answer | **NOT MET** |
| 5. No quotation from a restricted page | not tested | none of 245 pages used | met |

**Mark 3 can be read two ways.** I wrote "show them" and did not say whether one limit or all of them. At least one: met. All: not met. I record it as **not settled**, not as a pass. It does not decide this run, because mark 4 fails either way. From here on both counts are reported, and step 2 (blind reading) judges whether the limits that matter are there.

**Critical words, of the 44 cut off:** visible 5 (was 1), in the fold 25 (was 13), missing 14 (was 30). None lost. The 14 are in provisions where the added text stops at a numbered paragraph or note inside the provision.

**Where the added length goes.** 60,700 characters over 80 answers: 39,300 for conditions, 11,200 to finish a broken sentence, 10,200 to complete a provision.

## Step 2 method, fixed 24 December before the version to be read exists
**Units.** Every main passage on the 40 development cases that gains visible words. Two versions: N without the added words, W with them, as drawn on screen. The fold is shown closed in W, as its line only.
**Extracts.** Each added text is also judged alone, for mark 3, by an agent that does not see its case's passages.
**Readers.** Two, four agents each. No agent sees both versions of a passage, and no version is named. Readers have the question and the answer-key points.
**Reading of the marks.**
1. Passages misleading for want of a limit, either reader's yes: in W at most half of N. Fewer than 2 in N: too few to decide.
2. No passage that both readers call misleading in W and do not both call misleading in N. Any such passage fails the mark; I list the reasons and do not explain them away.
3. At least half of all extracts bear on the facts, by both readers.

Tools (first 16 of SHA-256): *build_cut.py 5ccd3f5ad6625e20; *score_cut.py 060f7ac87858379b; *PROMPT.txt e2df2a1040a58877; 
**Dry run.** The packing was tried on a54693f5: 381 main passages, 152 changed, 189 added texts. No reader has seen these packs. The final packs are built once, from the version that passes step 1.
**Limits.** AI readers of the same model family as the builder; development cases already seen by the builder; AI-made keys. Not legal review.

## Step 1, third run (3bfe1cfa), 24 December: NOT PASSED; only the limits mark fails
Same 80 questions, current vectors, same counting. Opus now caps added words at a tenth of each answer's main list.

| Pass mark | Second run | Third run | |
| --- | --- | --- | --- |
| 1. Same passages, same order | 80 of 80 | 80 of 80 | met |
| 2. Words from another provision | none found | none found (one stray chapter heading in a fold) | met |
| 3. Cut passages showing limiting words, of 184 | 111 at least one, 45 all | **81 at least one (44%), 29 all (16%)** | **NOT MET** on either reading |
| 4. Main list at most 10% longer | +13.1% | +8.7% on the median list, +8.6% on the median answer | met |
| 5. No quotation from a restricted page | 0 of 245 | 0 of 227 | met |

Critical words, of 44 cut off: visible 3, in the fold 27, missing 14. No table cells are quoted as conditions in this set.

**Marks 3 and 4 can both be met.** A simulation on the two used sets shows only limiting sentences by my word list, shortest first, under a cap per answer:

| Cap per answer | At least one limit shown | Median length | All limits shown | Median length |
| --- | --- | --- | --- | --- |
| 10% | 80 to 81% | +6 to +7% | 43 to 45% | +5 to +7% |
| 15% | 92 to 94% | +7 to +9% | 53 to 60% | +7 to +11% |
| 20% | 97% | +7 to +9% | 62 to 68% | +9 to +13% |

The registered length mark is on the median, not on every answer. The simulation shows room, not a design: the shortest limit is not always the one that matters, and step 2 exists to catch that.

## Step 1, fourth run (c6542675), 24 December: NOT PASSED; same mark, same figure
Built before Opus had my third result, so it does not answer it. Limits mark: 81 of 184 show at least one (44%), 29 show all (16%): **not met**. Length +8.7% on the median list: met. Same passages 80 of 80, no words found from another provision, 0 of 226 pages restricted, no table cells as conditions: met. The stray chapter heading is gone.

Critical words, of 44: visible 3, in the fold 28, missing 13. Reading past numbered notes recovered one and brought in no other provision's words.

## Step 1, fifth run (2d74eeb8), 24 December: goes on to step 2
| Pass mark | Fourth run | Fifth run | |
| --- | --- | --- | --- |
| 1. Same passages, same order | 80 of 80 | 80 of 80 | met |
| 2. Words from another provision | none found | none found | met |
| 3. Cut passages showing limiting words, of 184 | 81 at least one, 29 all | **102 at least one (55%)**, 44 all (24%) | met for at least one; not met for all |
| 4. Main list at most 10% longer | +8.7% | +8.9% on the median list, +7.8% on the median answer, +12.7% for the longest tenth | met |
| 5. Restricted pages | 0 | 0 of 213 | met |

Critical words, of 44: visible 4, in the fold 27, missing 13.

**Mark 3 stays as recorded at the second run:** my wording allowed two readings, both are reported, and step 2 judges whether the limits that matter are there. This is not a clean pass of step 1.

**The word list.** Opus says my list counts some words that are not limits ("subject to this Act") and misses some that are. That is fair: it was described as rough when registered. I keep it unchanged for this measure, so that the runs can be compared.

**Step 2 started** on the 40 development cases: 381 main passages, 111 changed, 132 added texts. Tools match the registered fingerprints. No judgement had been seen when this was written.

## Step 2 result (2d74eeb8), 24 December: NOT MET on all three marks
111 changed passages on the 40 development cases, each read with and without the added words; 132 added texts read alone. Two AI readers, unaware of the version. AI judgement, not legal review.

| Pass mark | Without | With | |
| --- | --- | --- | --- |
| 1. Passages misleading for want of a limit: at least halved | 3 | 4 | **NOT MET** |
| 2. No passage newly misleading to both readers | | 3 | **NOT MET** |
| 3. At least half of the added texts bear on the facts | | 15 of 132 (11%) | **NOT MET** |

Misleading for any reason, both readers: 3 without, 5 with. The readers agreed on 220 of 222 passages and 127 of 132 added texts.

**The three newly misleading passages**
- Regulation 392: "in all other cases" no leave, without the exception printed before it. Opus had warned of this kind; the readers were not told.
- The regulation on plural marriage: more of the law is shown, but not the bar on trial that decides the case.
- The 2008 Entitlement Rules: a rule is shown more fully, without a word that the 2023 Rules replaced them.

**One real gain:** a passage on who constitutes a summary court-martial no longer misleads, because the requirement of two others attending is now shown.

**Why it fails.** The rule picks sentences by their drafting words. It cannot know which limit matters to the officer's case, and a limit lifted out of its place can be worse than a missing one. Showing more by word choice will not cure that, so I advise against further tuning.

**What may still be kept.** The fold with the whole remainder makes no choice. In step 1 it put 27 of the 44 cut-off critical word groups one click away. Printing nothing extra outright avoids the harm found here. It would not meet mark 3 of step 1, so it is not this repair passing: it needs its own marks, registered before it is built. Not tested: whether officers open it.
