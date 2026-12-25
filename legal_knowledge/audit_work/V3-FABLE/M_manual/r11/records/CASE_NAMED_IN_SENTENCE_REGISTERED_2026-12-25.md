# A case named inside a question: marks (registered 25 December 2026, before any code)
**Fault.** An officer who names a held judgment inside a sentence often gets other judgments instead. The name alone brings it.

**Questions, written by the reviewer, not shown to the engineering session.**
- 24 questions, each naming a judgment from a random draw of held Supreme Court and High Court judgments (seed 20270108; cases already used and one-word doubtful names left out by hand). 21 name both parties with "v.", "vs" or "versus", 3 give one name only ("the ... case"). SHA-256 5ac75442b3a04728dd35c2de1c49fe33204dfa63cf7d238712f7485381cc5c3a.
- 10 controls: seven name a soldier, an officer or a widow who shares a name with a party, one uses "v." between ordinary words, one names a case that is probably not held, one a held case of general law. SHA-256 2c639ab096044cd78801abdfe7779b74c1a3122cd5357fbed068cbf317ad0fe2.

**Start, r6:** the named judgment is shown in 14 of 24 and is the first judgment in 12. Ten times it is missing; the first two pages of each of these ten can be quoted, so quoting does not explain it. No control brings the judgment of a namesake.

**Change allowed.** The recognition of parties that the program already has is used for the search as well. No list of cases or names, no exception for a single case.

**Marks, all needed**
1. Of the 21 questions naming both parties, the named judgment is the first judgment in at least 19.
2. None of the 14 found today is lost.
3. In at least 15 of the 24, a shown passage of the named judgment bears on what is asked, and is not only its title page or list of parties. The reviewer reads this for r6 too and reports both numbers.
4. Controls: no namesake's judgment appears in the seven questions about persons, and the question with "v." between ordinary words is answered as today.
5. The 80 used questions, the 18 naming a service and the 48 sentences: same replies as in the version without the change.
6. The answer to a question naming a held case is not longer than today by more than one passage, and no law passage is lost from its main list.
**Reported without a mark:** the three questions with one name only; what the program says about a case that is not held.
**Limits.** 24 questions, one AI reader, not legal review.

## Result, first version (PR 232, a9807c7b), 25 December 2026: not accepted, mark 2 fails
| Mark | Result |
| --- | --- |
| 1. Both parties named: judgment first, at least 19 of 21 | 19 of 21, met at the limit |
| 2. None of the 14 found by r6 lost | **one lost, failed** |
| 3. A shown passage bears on the question, at least 15 of 24 | 15 of 24, met at the limit (r6: 7) |
| 4. Namesakes and the ordinary "v." | the eight answers are the same as in r6, met |
| 5. The 80, 18 and 48 used questions | same replies, 80, 18 and 48, met |
| 6. Length and law passages | no law passage lost, none longer by more than one, met |

- **The two misses under mark 1** are cases where another held judgment has the same parties and was taken instead. In the lost one, the recorded name of the judgment begins with a service number; in the other it ends with "ETC.". For the lost one the reply does not say that another judgment has these parties. r6 showed only name lines of the lost judgment, which helped nobody; the mark counts it all the same.
- **Named by one party only:** 1 of 3 shown, as in r6.
- **Seen in reading:** in two answers the passage tells of another case discussed in the judgment (a punishment there called too severe; red ink entries of another man). An officer could take it for the outcome of the named case. In five of the 20 found, no passage bears on the question.
- The reviewer read the passages, knowing which version each came from. AI reading, not legal review.

## Second test (fixed before any new code)
**Change allowed:** recorded names are compared without service numbers, ranks and endings such as "ETC."; where several held judgments have the parties named, the reply says how many, and at least one passage of each of the first two is shown.
**Marks:** all six above on the same 24 questions and controls, and on 20 fresh ones, drawn and written by the reviewer after the code is fixed, both parties named, at least 5 of them with parties shared by several held judgments:
- a. the named judgment is among the judgments shown in at least 18 of 20, and none that r6 shows is lost;
- b. a shown passage bears on the question in at least 13 of 20;
- c. the answer is not longer than in r6 by more than one passage, and no law passage is lost.
Reported without a mark: passages telling of another case.

## Addition to the second test (25 December 2026, before the second version is fixed or seen)
Asked by the engineering session. The marks above stay as they are.
- **Also allowed:** "UOI" and "U.O.I." as whole words in a recorded name or a question are read as "Union of India", also when only the name is typed. By the engineering session's count, 489 of 5,048 held judgments with recorded parties write it only so. No other abbreviation without a new entry here.
- **Also allowed:** one fixed sentence whenever a named judgment is shown: "A judgment also describes other cases. Check on the page which case a passage is about."
- **Fresh questions:** at least 4 of the 20 name a judgment recorded with "UOI".
- **Mark d (new):** 20 names typed alone, drawn by the reviewer, 5 of them recorded with "UOI": every judgment that r6 shows is still shown, and at least 4 of the 5 are shown.

## Second addition (25 December 2026, before the final code and before any fresh question is drawn)
- **Also allowed:** in comparing names, what follows "through", "thr.", "thru" or "th." as a whole word is left out, in recorded names and in questions, also for a name typed alone. Not after a number ("14 th Battalion"), and only if a name is left before it. By the engineering session's count, 472 recorded parties have this form after the Government's name.
- **Draw:** the fresh questions and the 20 names typed alone name judgments whose first two pages may be quoted; otherwise the test would measure the open question of quotation permissions, not the search. At least 2 of the 20 questions and 2 of the 20 names are recorded with "through" or a short form of it.
- After this, nothing more is added to this change. A further form of name waits for a later version.

## Interim result, second version (PR 232, cd4a23df), 25 December 2026: mark 2 fails again
Fresh sets, written after the code was fixed: 20 questions (SHA-256 0c53430914cee8ccb094298c777b5378e9075741468ec9bf78a326eae12d3654), 20 names typed alone (58d16c13e3ec47901e3508d1ea026b0197e712e4e3ad016438b45c59a171e9bc). Only eight quotable judgments are recorded with "UOI", so one of them stands in both sets.

| Mark | Result |
| --- | --- |
| 1 | 19 of 21, met at the limit |
| 2 | **failed: the same judgment is lost as before** |
| 3 | 15 of 24, met at the limit |
| 4, 5, 6 | met |
| a (fresh) | shown in 19 of 20, met; the comparison with r6 is still to be made |
| b (fresh) | 13 of 20, met at the limit; two more were doubtful and not counted |
| c (fresh) | open until r6 has answered the same questions |
| d (names alone) | shown in 20 of 20, all five with "UOI"; the comparison with r6 is still to be made |

**Cause of the loss:** the recorded name begins with an officer's number of the form "IC-" with digits and a letter. The reply counts two judgments with these parties and leaves this third one out, so the number is not taken off. Taking service numbers off was allowed; this is a repair of the allowed change.
**After the repair:** all sets above are asked again. No reply may change except where a recorded name has a service number; mark 2 must be met; and 8 fresh names with service numbers of several forms, drawn by the reviewer, must each be shown or counted in the reply.

**Comparison of the fresh sets with r6 (25 December 2026):** questions: shown in 19 against 13 in r6, none lost, no law passage lost, none longer by more than one passage: a and c met. Names typed alone: 20 against 17, none lost: d met. Only mark 2 of the first set is open.

## Third addition (25 December 2026, before the repaired code is seen)
Codex found a wrong match: a longer name at the start of a question, or in small letters, was taken for a held case whose name is a part of it. A wrong case shown as the named one is worse than none, so this repair is allowed. It can only take a match away. Replies changed for this reason are counted separately; mark 2 and marks a and d hold for them all the same.
- **Mark e (new):** 10 fresh questions in small letters, with ordinary words before the name: the named judgment is shown in at least 7, and none that r6 shows is lost.
- **Mark f (new):** 6 fresh names that are longer than a held name and contain it: in none does the reply say that the question names that held judgment.

## Third version (PR 232, abec7a93), 25 December 2026: one condition open
New sets, sealed before asking: 8 names with service numbers (SHA-256 4e3bf0b83c10b7235cd373b40a8d7f6881da3788b2247ecebdd9e3de0846d1a0), 10 questions in small letters (3a74c1639be17160aba06331d3df49a81e327cc40c98bc8d6f34f5c80efcebd2), 6 longer names (c246c180bf4e557c54a22ef7f155d1e59a0c3cc959cc56704c9d6226404ac808).
- **First 24 questions:** named judgment first in 21; 20 of 21 with both parties; the lost judgment is back, so **mark 2 is met**; useful passage in 16.
- **All replies compared with the second version:** 23 of 24, 20 of 20, 20 of 20 and 10 of 10 the same; the one that differs is the repaired one. The 80, 18 and 48: the same as in r6.
- **Mark e, small letters:** shown in 8 of 10; comparison with r6 still to be made. **Mark f, longer names:** no wrong claim in 6.
- **8 names with service numbers:** 7 shown. **One is neither shown nor counted, so this condition is not met.** Its record reads number, single letter "A", "EX HAV SH", name. The reply calls another judgment with the parties in the other order the named one, and does not say that a second exists.
- **Comparison with r6:** small letters: 8 of 10 shown against 7, none lost, so **mark e is met**. Names with service numbers: 7 of 8 against 2, none lost. Longer names: the same passages as in r6. No law passage lost, no answer longer by more than one passage.
- **Open:** only the one name with a service number and a title.

## Fourth addition (25 December 2026, before the head 91ca4bdf is asked anything)
- **Titles** (SH, Smti, Srimati, Shrimati, Mst, Prof) are left out like ranks.
- **Also allowed,** found by Codex: a further party after or before "and" or "&" blocks the match, because the question then names another case. It can only take a match away.
- **Mark g (new):** 6 fresh questions in which "and", "& Ors.", "and another" or the like follows or stands beside the name of a held case without naming a further party: the named judgment is shown in at least 5, and none that r6 shows is lost. 3 questions with a further party: in none does the reply say that the question names the held case.
- The 8 fresh names with numbers or titles stay as fixed before: all shown or counted.
- **No acceptance without a clean Codex review of the final head.** Its usage limit is reached; the review waits until it is available again.

## Fifth addition (25 December 2026, before the head 187e6d6c is judged)
- **Repair by the engineering session, allowed as an ending like "ETC.":** "and", "ors", "others", "anr" and "another" are left out of the typed name. Without it a question ending in "& Ors." could be answered with another man's case.
- Replies changed for this reason are counted separately. In every set, a judgment presented as the named one that is not the named one is counted as a wrong claim.
- **Fresh sets, sealed before asking:** 8 names with numbers or titles (SHA-256 f1b3d46138aa466a87212d41ff4b6b414c4f666ecf49f70f32a10c695a811c2f), 6 questions with "and" or "& Ors." (0e5c83f4be580cf3b4f0efcbb959d191209b8dd81883ddbba374cbf56bf800c5), 3 with a further party (6a8362af3f9fad827793e7bb4d46cfae4bdc14d5a2fe379b2095faefb7676385). The comparison with r6 follows when its program runs.

## Fourth version (PR 232, 187e6d6c), 25 December 2026: one condition not met
- **All earlier sets asked again:** the 80, 18 and 48 the same as in r6; the 24, 20, 20 and 10 the same as in the third version. The first 8 names with service numbers: 8 of 8 shown, the open one included. Small letters 8 of 10, longer names no wrong claim in 6, both as before.
- **Mark g:** 5 of 6 shown, met at the limit; the sixth is one of 7 judgments with these parties, and the reply says so. Further party: no claim in 3. The comparison with r6 is still to be made.
- **Fresh names with numbers or titles:** 6 of 8 shown, 1 counted ("5 held judgments have these parties"). **One is neither shown nor counted, so the condition is not met.**
- **Cause:** a name is looked up only if one of its words stands in at most 50 party names. "Mohan" and "Singh" both stand in more. This rule is older than the change and has nothing to do with service numbers. By the reviewer's count it affects 83 of 4,988 held judgments with recorded parties (1.7 %).
- **Wrong claim, counted as registered above:** one. For a man whose judgment is held, the reply first names the judgment of another man with a longer name and the parties in the other order; it says that 2 judgments have these parties and shows both. Cause: the right record carries a trade the program does not know as a rank, so both count as equally inexact.

## Sixth addition (25 December 2026, before any new code)
- **Allowed:** in a question that names both parties ("X v. Y"), a name of common words is looked up too, but it counts only if it is the whole recorded name of a party, ranks, titles, numbers and endings left out. Nothing changes for a name without "v.".
- **Allowed:** between two equally inexact matches, the one with the parties in the typed order comes first.
- **Test of the repaired version:** all sets again, no reply may change except for these two reasons; the 8 names above all shown or counted; 6 fresh names of common words, at least 5 shown or counted, none claimed for another man; and 4 fresh names of common words that are not held, no claim in any.

**Comparison of the fresh sets with r6 (25 December 2026, r6 program with the 522 damaged pages closed):** names with numbers or titles: 6 of 8 shown against 2; "and" or "& Ors.": 5 of 6 against 1; none lost, no law passage lost, none longer by more than one. **Mark g is met.** Open: the one name of common words, and the wrong claim.

## Fifth version (PR 232, e23a548c), 25 December 2026: all marks met
New sets, sealed before asking: 6 names of common words (SHA-256 87d27afdaa1635fcde0d00cb6f339309ccbf185d5d3b0de53f52057956877466), 4 such names not held (0fd170ebb0ee84ddf512ea1a23d0ca45b95c6efbad58bd077b905ac6c7b77a08).
- **Common names:** 6 of 6 shown, none claimed for another man; names not held: no claim in 4.
- **The 8 fresh names with numbers or titles:** 6 shown, 2 counted (Mohan Singh 8, Madan Lal 5), none missing. Hardeep Singh: the right judgment is now named and stands first.
- **First 24 questions:** 22 shown and first, **21 of the 21 with both parties** (mark 1 asks for 19; r6: 14 of the 24 shown); useful passage in 17. None lost, no law passage lost, none longer by more than one.
- **All other sets:** the 80, 18 and 48 the same as in r6. Against the fourth version five replies differ, all for the two allowed reasons (R.P. Yadav, R.K. Sharma, Mohan Singh, Hardeep Singh, Pradhan). For R.K. Sharma the passage shown is now the Supreme Court's own view instead of the headnote reporting the High Court's.
- **Weakness, no mark:** the number of judgments stated can be too small. For "Union of India v. Ram Kumar" it says 2; the reviewer finds three more recorded with the Government against a Ram Kumar (one with "HFL", one with "HONY CAPT", one with "THNROUGH"). And "Ram Devi" and "Devi Ram" count as the same parties, because the order of the words is not compared. Proposal for later: "at least 2".
- **The reviewer accepts this head.** Merge only after a clean Codex review of the same head; if the head changes, the difference is looked at first. AI reading, not legal review.
