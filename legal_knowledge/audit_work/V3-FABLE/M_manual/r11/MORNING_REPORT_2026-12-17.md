# Morning report, 17 December 2026 (independent evaluation)

State as of the early hours of 17 December. The overnight round on the new library is graded and is in the first section below; the sections after it were written before that round.

## Overnight round on the new library (graded blind, then unblinded)

Library R16-mkr3c-89fe0f3d-20261216-df58eee5 as reported by engineering (5,145 documents; Regulations for the Army 1,087 paragraphs); not verified by me. Packet of 73 development questions, five lettered answers each, letters redrawn per question; 175 new question-passage pairs coded before the answers were opened. These grades cannot be set beside the table further down: the library and the code both changed.

| Block | Result on ranked passages |
| --- | --- |
| Ordinary questions (250 answers) | Good 148, Mixed 18, Poor 84. Eleven questions are Poor in every answer. Two of them (absence without leave; striking a superior) show nothing relevant now and had the right section on the earlier library. |
| Current-law questions (12) | At best 8 of 12 after a re-check with the screen labels, which engineering had left out of the packet (7 before). No answer passes on delivery to a magistrate, the Regulations on courts of inquiry, the Manual-against-rule question, or the Agniveer question. Engineering's own check found all 12 held on the earlier library; mine does not agree on four. |
| Entitlement-rule editions (30 answers) | Mixed 12, Poor 18. No answer shows any text of the 2008 or 2023 rules. |
| Change of codes (25 answers) | Poor 25. No answer shows any text of the three 2023 codes. |

Notices, judged apart from the passages:
- **Change of codes.** The fixed part (commencement notification quoted, repeal, savings, the one excepted sub-section) is right wherever shown. The added "closest headings" are often wrong: plain theft is pointed to the aggravated theft sections on two questions and to the right ones on a third; handing a soldier to a magistrate is pointed to a heading on persons of unsound mind; one heading is unreadable scan text.
- **Editions.** Both held editions with dates, 1982 marked not held, none marked as governing. Meets what was required of a notice. The question on the Guide to Medical Officers gets no notice and no page of the 2023 guide.
- **Weak match.** Shown on 44 of 84 Poor ordinary answers and 6 of 148 Good ones. Never shown on six questions that are Poor in every answer. The threshold was set on my earlier grades, so this is not independent proof.

Would mislead a commander: the wrong headings above; an Army desertion question answered with five Navy regulation passages of six; a police arrest section on a question about arresting an officer. (An earlier remark about the 2015 Supreme Court decision on High Court jurisdiction is withdrawn: on screen it carries a label naming the 2023 decision.)

Unblinded after my grades were final; I recomputed every figure from my own grades and the key, and they match engineering's.

| Setting (50 ordinary questions) | Good / Mixed / Poor | Current-law passes (of 12) | Questions with a relevant judgment (of 73) | Wrong-service passages |
| --- | --- | --- | --- | --- |
| Manual search on, search order picks, 2 judgment places | 36 / 2 / 12 | 7 | 42 | 32 |
| Manual search on, model picks, 2 judgment places | 33 / 2 / 15 | 8 | 42 | 32 |
| Manual search on, model picks, no judgment places | 33 / 1 / 16 | 7 | 29 | 30 |
| Manual search off, model picks, 2 judgment places | 23 / 7 / 20 | 6 | 40 | 56 |
| Manual search off, model picks, no judgment places | 23 / 6 / 21 | 6 | 28 | 57 |

- Searching the Manual helps: 11 ordinary questions better, 2 worse, and wrong-service passages nearly halve.
- The on-device model's choice of passages does not beat plain search order: 4 questions worse, none better. The one current-law question it gains (abstract of evidence) is the only point in its favour. Four to none is a small sample.
- Reserving two places for judgments costs nothing on the ordinary questions and shows a relevant judgment on 42 questions against 29.
- No setting reaches 12 of 12. This round had no run of the old baseline, so there is no before-and-after figure on the new library.
- Process note: engineering opened the key after my re-check file existed but before the checksum question was settled. The file was the same (the two checksums differ only by line endings, which I confirmed), and no grade changed.

Provision view and Manual browser (read through the data the pages load, on a newer build than the packet):
- Works: amendment history with the amending instrument and its date for Army Rules 22; omitted status for Army Act sections 75 and 127 and Army Rules 25; repealed-code status with the savings caution for the Penal Code; draft-amendment caution on Regulations paragraph 364; Manual pages link to the current provision and to the Regulations paragraphs they cite. Manual search finds the right section first for the two ordinary questions where the ranked passages now show nothing.
- The Regulations paragraph on courts of inquiry is in the library, so the failure on that question is a search miss, not a corpus gap.
- Defects: "Rule 5" of the 2008 entitlement rules opens an address list from the covering letter; the last section of the 2023 procedure code swallows the schedules; the page for the one penal section with an excepted sub-section does not say so; the Manual page for rule 22 does not show the 1993 substitution that the provision page records; a printed-blank Regulations paragraph returns "not found". Ten items sent to engineering.

Not done: the written-answer run failed at question 28 (engineering's report), so no answer has yet been graded for legal correctness.

## Fix round after the overnight grading (one setting, not blind)

Engineering changed six things on my findings and sent 49 new question-and-passage pairs from the changed setting. I coded each on its text. This is not a comparison: I knew the pairs followed fixes, and engineering wrote its plain-English phrase table after seeing the failing questions, so gains here are in-sample.

- Codes: right provision 16, supporting 18, wrong service 4, irrelevant 11. Grade file sha256 starts 2647ec1fb00a.
- The right Army Act section now appears for the two questions that regressed (absence without leave, striking a superior) and for nine others that were Poor in every setting. Verdicts per question are for engineering to compute with my rule; I have not recomputed them.
- Current-law questions: the handing-over question now has a passing passage (the 2023 procedure code section, labelled with commencement). The court-of-inquiry question still does not: a Regulations paragraph on courts of inquiry is shown, but not the one on composition.
- New defect: on four pairs the right section is shown but the text stops at the first paragraph break, so the reader sees a heading and no answer. Sent to engineering to confirm what the screen shows.
- Code-change notice: no wrong section heading in any of 17 questions. Three pairs named, all the basic theft pair, correct.
- Guide to Medical Officers question: improved, not met. The notice now names the 2023 guide as held; no guide page is shown and earlier guides are not accounted for.
- Wrong-service passages remain on three general questions.

### Unseen plain-English questions: 7 of 24

A fair test of the phrase table needs questions engineering has not seen. I wrote 24 plain-English questions on Army Act offences and trial procedure, each with the section I expect, separate from every acceptance file (sha256 starts c0d259b9edc3). Engineering froze the table (commit f544fa6d) and I ran them myself; engineering has only the counts and the failed numbers.

| Questions | Good | Mixed | Poor |
| --- | --- | --- | --- |
| 50 seen by engineering (its own count, on my codes) | 47 | 1 | 2 |
| 24 unseen | 7 | 0 | 17 |

- On all 17 Poor questions the expected Army Act section is not among the six passages shown. On three the matching Air Force Act section is shown instead.
- The not-on-point warning appears on 12 of the 17 Poor, is missed on 5, and appears wrongly on 1 of the 7 Good.
- Navy or Air Force passages appear on 12 of the 24.
- Conclusion: the phrase table fits the questions it was written against, not plain-English questions in general. The 47 of 50 is not a measure of the product. Recommended to engineering: build the mapping from every offence and procedure heading in the Act, using the Manual's index and notes for everyday words, then retest on a second unseen set.
- Limits: 24 questions written by one person; I counted one answer from the Army Rules as right although I had expected an Act section.

A further 43 changed passages (longer quotes) were coded: right provision 2, supporting 18, wrong service 8, irrelevant 15. Quotes now run to the end of the section. The theft question for August 2024 gains a passing passage (the 2023 section, labelled with commencement).

### After the unseen result (owner direction, 17 December)

The unseen result is accepted. Engineering has stopped phrase-list work and is measuring word, meaning-based and combined search over all provisions; the phrase list survives only as a comparison arm.

Prepared and frozen by me, wording undisclosed unless stated:

| Set | Size | Purpose | State | sha256 starts |
| --- | --- | --- | --- | --- |
| P | 24 | plain English, Army Act | run once (7 of 24); kept closed for one frozen build | c0d259b9edc3 |
| Q | 26 | plain English, different provisions, four Army Rules | unrun | 8c15bca2c393 |
| V | 22 | service identification: Navy, Air Force, none stated, Coast Guard, attached personnel | unrun | 17c38eacb63e |
| SYN1 | 26 | written answers; development questions, disclosed to engineering | awaiting run | 0fb6539d915e |

The written-answer rubric and my key of required points and traps were frozen before any answer was seen (sha256 starts f390ab97bc23). Each answer is graded on claims, citation support, required points, misleading statements, abstention and usefulness, with an overall verdict of Acceptable, Usable with caution or Unacceptable.

Caution sent to engineering: its 200 new questions were written from the Act and Rules, and questions written while reading a provision tend to reuse its words. I asked for results split by whether a question shares a content word with the expected heading.

Not done: the test of whether the Manual's own search finds the right section from everyday words. The development app was down while engineering's embedding run used the machine.

### Meaning search build: closed check (17 December, engineering commit 1690f804)

Engineering replaced the phrase table as the main route with search by meaning over every provision, using the Manual's notes for matching only. I reran the same 24 unseen questions unchanged and ran a new closed set of 22 service questions. Not blind: one build, known to me.

| Set | Before (f544fa6d) | Now (1690f804) |
|---|---|---|
| P, 24 plain-English Army Act questions: Good / Mixed / Poor | 7 / 0 / 17 | 14 / 1 / 9 |
| P: another service's passage shown | 12 of 24 | 0 of 24 |
| V, 22 service questions: pass | not run | 15 of 22 |

- The gain is real and did not depend on question wording seen by engineering. Engineering's own held-back figures (64 of 110; 27 of 45) agree with mine (58% and 68%).
- Two questions went backwards (one Good to Poor, one Good to Mixed).
- The "may not answer" warning now appears on none of the 9 misses in set P (it was on 12 of 17). A miss looks as confident as a hit.
- Service set: Navy or Air Force recognised on 13 of 14; Army kept on all 4 attachment or context questions. All 3 questions that state no service show Army law only without saying so. The Coast Guard question is answered from the Navy Act with no notice that the governing Act is not held; that reply would mislead.
- Set P is now released to engineering as development material. Sets Q (26) and V (22) stay closed. Formal acceptance sets remain unrun.
- Written answers are still not assessed; the 26 questions and the rubric are with engineering for the next run.

### Written answers: first assessment (17 December, 26 development questions, two settings)

Engineering ran the 26 questions with written answers on, in the evaluation harness only, on commit 1690f804 in two lettered settings. I graded against the rubric frozen beforehand. I could guess which setting was which from the passages, so this was not blind.

| | Setting A | Setting B |
|---|---|---|
| Answers written (of 26) | 7 | 6 |
| Acceptable | 0 | 1 |
| Usable with caution | 2 | 3 |
| Unacceptable | 5 | 2 |

- The written answers are not usable as they stand. Each is one sentence.
- One answer gives a sentence limit of seven years where the section it cites says one year or three months. One gives a confident yes on a subject the library does not hold. One answers a question on pardon from the section on confirmation and adds a condition that is not in the cited text.
- The sentence check passed all of these.
- Better passages did not give better answers: the setting with the better passages has more wrong statements. The fault is in the writing step and its check, not in retrieval.
- On about half of the questions with no answer, the right provision was the first or second passage, so the model declined where the text answered. Declining was right on the two questions the library cannot answer.
- The one acceptable answer is a near-verbatim quotation of the governing clause.

### Can the Manual bridge everyday language to the Act? (17 December, measured on the 24 released questions)

| Test | Result |
|---|---|
| Manual word search with the question as asked: expected section in first three | 5 of 24 (anywhere in results 9; no results 6) |
| Question content words found in the section's own text | median 1 of 5 |
| Sections where the Manual's notes add a missing question word | 3 of 24 |
| Missed sections reachable in one step through the Manual's cross-references from provisions the build did show | 6 of 10 |

- The Manual's notes are written in the Act's own vocabulary. They do not supply everyday words, so a word list drawn from them would not work; their use is for matching by meaning, which engineering has adopted.
- The held Manual has no alphabetical subject index, only the arrangement of sections and rules.
- The Manual's provision references are the systematic asset. Following them one step from the first results reaches most of the sections that meaning search misses, from a pool of about 17 provisions a question. I have suggested engineering add these to the candidates or list them as related provisions, and measure it on development questions.
- This is a ceiling measured on questions now released; it is not an acceptance result.
- Engineering then tested this on its development questions (its figures, not checked by me). As an added score the references gain and lose about equally and were not adopted. As a list of three under the answer they recover 6 of 39 and 4 of 32 misses, while simply listing the next three provisions by rank recovers 13 of 39 and 11 of 32. So the references did not prove to be the better bridge in practice; the ceiling did not convert. Engineering is building the plain next-three list. Its parser found 6 to 7 references a question against my 17, so the reference test may be incomplete.

### Second closed check (17 December, engineering commit 15d32246, merged to the release branch)

Three closed sets on one frozen build; not blind. Retrieval is the meaning search of the earlier check; notices and a short "also close" list are new.

| Set | Result |
|---|---|
| Q, 26 unseen plain-English questions: expected provision in first three / later / only in the new list / not shown | 17 / 1 / 1 / 7 |
| V, 22 service questions (seen once before): pass | 19 (was 15) |
| W, 14 new service questions: pass | 11 |

- A second unseen set confirms the gain: 65% in the first three on Q, 58% on the earlier set, against 29% before meaning search. About one question in three is still missed, and three of the four Army Rules questions are among the misses.
- The "also close" list held the expected provision on 1 of the 8 questions it was meant to rescue.
- The near-tie notice appears on 4 of 17 hits and 3 of 9 others. It does not tell a miss from a hit; I have advised dropping it. There is still no working warning for a miss.
- Questions that name no service now carry a line saying Army law is shown (4 of 4 new questions). Other forces' Acts are named as not held (4 of 4), though Army or Navy sections are still listed beneath.
- The Navy is not recognised from trade words alone; this failed on both sets. Two further questions had the right service but the provision in fourth place.

## Verified findings

1. **RC-3 states something untrue about its own library (defect R1-D020, confirmed independently).** The RC-3 library holds all three commencement notifications for the 2023 codes; the RC-3 source at 13767a33 has a fixed sentence saying none is identified (`StatuteRelations.cs` line 98) and a second statement to the same effect (`EvidenceAssessor.cs` line 128). Engineering reported one sentence; the second is put to it.
2. **The app never abstains.** In the baseline and in the leading configuration, the abstention flag is false on all 62 development questions, including the 18 graded Poor in the leading configuration. "Not held" is flagged once.
3. **The on-device model's choice of passages shows no benefit.** In the leading configuration the model chose on 22 questions (10 Good, 45 per cent); search order was used on 39 (30 Good, 77 per cent). Not a controlled comparison; a control run is requested.
4. **The Regulations for the Army copy fits the Manual's citations.** The Manual cites 68 distinct Regulations paragraphs by number. None is among the 279 printed blank or the 40 missing from the copy. For 67 the cited paragraph is on the subject the Manual gives; one (paragraph 348, cited from the note to section 34) is doubtful and paragraph 364 is draft wording.
5. **The leak check overlap is Regulations text.** The 46-word run shared by the Regulations and the Manual sits at paragraph 396, which the Manual paragraph cites three times.
6. **Six instruments verified on the corpus repository** at 89fe0f3d by re-download and checksum.

## Measurable improvements (development questions; passages shown, not written answers)

| Measure, 50 ordinary questions | Baseline | Leading configuration |
| --- | --- | --- |
| Good / Mixed / Poor | 17 / 7 / 26 | 36 / 1 / 13 |
| Right provision shown | 23 | 36 |
| Right provision shown first | 2 | 23 |
| Questions with a relevant judgment | 25 | 30 |
| Wrong-service passages | 69 | 30 |
| Current-law questions passed (of 12) | 4 | 7 |

Fixes for the five failing current-law questions are written and unit-tested by engineering but not run. The rerun is blocked: the library build was refused by the Manual leak check and needs the owner's approval to rebuild the private indexes.

## Not done, and why

- **Written answers have never been graded.** Every run so far has synthesis off. Answer correctness, citation accuracy in prose and procedural usefulness of a written answer are untested. A synthesis run is requested from engineering; it may need the open owner decision on synthesis.
- **Expanded corpus through the app:** not possible until the build is unblocked. Evaluated from the source side instead (items 4 to 6).
- **Provision view and Manual browsing:** no development instance was running; only the RC-3 instance was up.
- **Acceptance sets:** four private files (25 general, six staleness, five edition, four code-change), all unrun.

## Unresolved legal issues (for a competent reader, not settled here)

- Which edition of the entitlement rules governs a case: 1982 (not held), 2008 or 2023. All held editions carry status unknown; the links are proposals.
- The Pension Regulations for the Army 2008 save the 1961 edition for a stated class of personnel. The 1961 edition is not held.
- Paragraph 364 of the Regulations is draft-amendment wording in the copy.
- Relations among the pension letters: 27 candidate amending references found by machine, none verified (`records/PENSION_LETTER_RELATION_CANDIDATES.md`).
- Whether the RC-3 acceptance of 15 December is affected by R1-D020 is with Codex.

## Remaining corpus gaps, ranked by how many held documents name them

Counts are exact-phrase searches on the RC-3 library (5,138 documents).

| Instrument | Held documents naming it | Position |
| --- | --- | --- |
| Entitlement rules, 1982 edition | 282 | Not obtained; no official copy found |
| Regulations for the Medical Services of the Armed Forces | 246 | Not held; not yet searched for |
| Pension Regulations for the Army, 1961 edition | 210 | Not held; not on the department's site |
| Guide to Medical Officers, editions before 2023 | part of 365 naming the Guide | Only 2023 held |
| Army Orders and Army Instructions | 75 and 22 | Internal; outside public acquisition |
| Leave rules | 27 | Not held |

Also waiting: 24 pension and disability files approved for ingestion, pending the owner's answer in the engineering session.

## Recommendations

- Written answers (owner decision PD-AI-02): do not turn them on in the application with the present model and check. If pursued, have the assistant quote the one governing clause and name the passage, so that nothing is combined across passages. A check of figures against the cited passages is not enough: the wrong seven-year figure does appear in another cited passage (the general scale of punishments), so such a check would have passed it. Setting A was meaning search and B words only, as I had guessed.

1. Approve or refuse the private index rebuild, and decide whether the owner-supplied Regulations may count as a comparison source for the leak check. Everything else waits on this.
2. Have engineering add a plain signal when none of the shown passages is on the point; at present poor results look the same as good ones.
3. Run one control with the model's passage selection switched off before freezing the design.
4. Authorise one written-answer run on the development questions so the answer layer can be graded at all.
5. Search for the Regulations for the Medical Services; if any reader has a printed 1982 entitlement rules or 1961 pension regulations, an Admin upload is the practical route.
6. Four further pension letters would close most cross-references in the approved set: 29 September 2009, 14 August 2001, 11 and 12 November 2008.
