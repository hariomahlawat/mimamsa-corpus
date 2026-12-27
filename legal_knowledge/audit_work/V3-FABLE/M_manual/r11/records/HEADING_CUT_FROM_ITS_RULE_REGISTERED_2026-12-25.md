# Entitlement Rules 2008: headings cut off from their rules (25 December 2026, before any code)
**Finding.** In the text of these Rules 12 of the 14 rule headings stand as a paragraph of their own (rules 3 to 14). The passages shown in answers put such a heading at the end of the passage **before** it:
- A question that needs rule 12 (Competent Authorities) is shown rule 11, whose passage ends with the heading of rule 12. A question that needs rule 4 (Invalidment from Service) is shown rule 3 in the same way.
- One answer quotes nothing but the heading of rule 4 (28 letters).
- Rule 9 (Duty) is shown without its heading.

**Extent.** In 1,361 passages of law in stored answers of used questions, a script finds 28 that end with a numbered line and 7 that are only one. Read by kind: in the Entitlement Rules 2008 these are headings (12 passages); in the Army, Air Force and Penal Code most are footnotes of the print; a few single cases in the Army Regulations and the Tribunal Act. Other books of the library were not searched.

**What it explains.** Two of the seven misses among the eight needed rules (rules 4 and 12). For rules 8, 9, 10 and 14 the cause is still open. The likely way (from the pattern, not from the code): the words of the heading find the wrong passage.
**Not the same as** the repair of the endings of 25 December (PD-END-01), which corrected where a provision ends on the page of the provision.

## Marks for a repair, all needed
1. In these Rules every heading stands at the start of the passage with the first text of its rule; no passage ends with the heading of another rule, none consists of a heading alone. Checked for all 14 rules, by script and by reading.
2. No text is lost, doubled or changed; every passage keeps its page, and its place on the page is right.
3. General rule by the form of the text, not by book or rule number. Every other passage of the library that changes is listed; a random sample of 40 is read by the reviewer and none may be worse.
4. On the used sets (80, 18, 48) no needed provision is lost; every changed answer is listed.
5. Of the eight needed rules more than one is shown. No number is promised.
6. If the change alters the search data, it goes through the owner's rule on search data (24 December) first.

## Correction and addition (25 December 2026, still before any code)
**The reviewer's likely way was wrong.** The engineering session read the code: the search by provision finds the right rule. The rule is then tied to every passage it touches, and the answer opens the first of these, which is the passage before, because the heading stands at its end. The words of the heading mislead nothing there.
**The extent is larger than written above.** A rough count by the engineering session over the whole library, by form, gives 622 passages in 37 of 117 law books that end with a numbered heading (CrPC 1973 124, IPC 102, Navy Act 46, Evidence Act 43, Entitlement Rules 2023 39, Army Act 26). Tables of contents are counted too, so the real number is smaller. The count above concerned stored answers only.

**Two possible forms.** (a) In the app: when the first passage of a provision holds no more of it than its heading, the next one is opened. (b) New cuts in the library. Form (a) is tried first: it leaves library, word index and search data as they are, so the owner's rule on search data is not touched.

**Marks for form (a), all needed.** Marks 1, 2, 3 and 6 above were written for form (b); they stay for that form. For form (a) they read:
- **a1.** For each of the 14 rules, the passage opened for it holds the first text of that rule. The heading is seen with it, marked as coming from the passage before; page and place of both are right.
- **a2.** Library, word index and search data are byte for byte those of the build it is compared with.
- **a3.** For every provision of every law book: the passage opened before and after. Only provisions whose first passage holds nothing but the heading may change. All changes are listed by book; the reviewer reads a random sample of 40, and none may be worse.
- **a4.** On the 80, the 18 and the 48 no needed provision is lost; every changed answer is listed; the main list of the 80 is at most 2 % longer in letters.
- **a5.** Of the eight needed rules more than one is shown.
- **a6.** No answer of these sets shows a passage that holds nothing but a heading, from whichever search. Such a passage gives its place to the next one, with the heading above it; when that one may not be quoted, or stands in the answer already, the place goes to the next result. A page can still be found by its heading in the search.
- **a7.** What may not be quoted before may not be quoted after. If the next passage is withheld, nothing of it is shown and the answer does not present the passage before as the rule.

## Result on 123d9fb6 (25 December 2026): all marks a1 to a7 met
Tested on a program the reviewer built from the commit, with library exp18h, the search data of r6 and the register with 522 withheld pages.

| Mark | Result |
| --- | --- |
| a1 | met: rules 3 to 8 and 11 to 14 now open at their own text with the heading above; rules 1, 2, 9 and 10 did so already (by the engineer's list) |
| a2 | met as far as checked: only program code changes; same library and the same search data file (hash checked at start). The word index is built from that library by unchanged code; it was not hashed |
| a3 | met: 42 of 6,005 provisions change, none of an Act. The reviewer read the opening of all 42 instead of a sample: each begins with the provision's own text |
| a4 | met: no needed provision lost. The 80: 12 answers change, 0.2 % shorter; the 18: none; the 48: two |
| a5 | met: three of the eight needed Entitlement Rules shown instead of one (4 and 12 are new) |
| a6 | met: a heading alone in one answer before, in none after |
| a7 | met: no page newly shown from a withheld one. 40 excerpts from withheld pages of the Army Rules stood in the answers before and stand there unchanged, as pointers to the page and not as quotations |

**Gain:** needed provisions 49 to 52 in the main list, 52 to 55 anywhere (Army Rule 95, Entitlement Rules 4 and 12). The questions are used ones.
**To know:**
- The rough 622 passages of the first count were nearly all something else; 42 provisions are concerned.
- When the page with the heading is withheld, the rule opens without its printed heading (Army Rule 30). The label with the rule's number stays.
- In questions that name a judgment, Army Rule 9 (oath) now often stands where Rules 7 or 8 stood. None of these fits; that is the old weakness of the word search.

**Looked at in passing, no substitute for the test of r7:** this version also holds the named case and the closed block. 84 questions naming a judgment: 81 replies say that a held judgment is named, none of them has a block; three name none and have one. On the 80 the block stands under 74 answers, 16.5 % less above it. No page of the 522 is shown.
**Decision:** accepted for the release branch after r7, as a change of its own with full checks and a clean Codex review. Not part of r7.

## PR 237 moved to a5fcf96d after three findings of Codex: NOT accepted yet (26 December 2026)
Read by the reviewer, not run. The acceptance of 123d9fb6 stands for that version only.
**Correction to mark a6.** The reviewer called it met. The second half was not: the place of a dropped heading was not filled in the evaluated setting, and the reviewer did not see it because the answer only became one passage shorter. Codex found it.

**What is right in a5fcf96d:** (a) a line with a verb of a rule is kept; none of the 42 headings of mark a3 contains such a verb; (c) heading and rule go together with the option for openings.
**What is not:**
1. **The test for a sentence looks at the wrong text.** `IsSentence(quote)` runs after the quotation has been extended by the text under the heading. That text nearly always has a verb of a rule, so the case "heading and rule, but the rule is already shown above" is no longer dropped, and the rule can appear twice. The test must look at the heading alone, before the extension. A test for this case is needed; the suite did not notice.
2. **The replacement can land in the wrong list and be of the wrong kind.** It comes from all that was selected. Where the heading stood among the added or further provisions, the replacement is counted as a main passage; where a law passage falls out, a judgment can take its place.
3. **Same passage, two objects.** "Not already shown" compares the objects; document and passage number should be compared, as elsewhere in this file.

**Mark a6 made precise before the new run (one for one, no longer list):** the place goes to the next *law* passage of the general search that is not in the answer already, and only when the heading stood in one of the main places filled by the general search or the search by parts of the question. A heading among the added or further provisions leaves no replacement. Without such a passage the place stays empty.
**New mark a8:** on the 80, the 18 and the 48 each replacement is listed with question, dropped heading and new passage; no rule stands twice in an answer; the main list is never longer than before the repair in number of passages. Marks a4, a6 and a7 are run again on the final version by the reviewer.

## Inputs of the trial library checked (26 December 2026)
The cut register (2a5e7862) equals the evaluated one (8ccc3681) except for 49 authorisations left out; restrictions (765), notices (589), order and all other fields are the same. The cut search data (3c484e6b) hold 17,120 vectors; each is in r7's file with the same key and the same bytes; 1,127 of r7's 18,247 are left out. The 17,589 texts of the log are provisions; some share a text, so fewer vectors are needed. Not checked by the reviewer: that the 49 are exactly the judgments not held, and that no needed vector is lacking (the program refuses such a file at the start).

## 7cd10b65 (26 December 2026): the three points are repaired in the code; the runs are still to come
Read by the reviewer, not run. The heading is judged before the rule's words are added; only a heading in a main place is replaced, only by a passage of an Act, rules or regulations, one for one; passages are compared by document and passage number. The engineer reports that each new test fails when its repair is taken out.
**Acceptance waits for marks a4, a6, a7 and a8**, run by the reviewer on the reviewer's own copy once the trial library no longer needs the memory. To be looked at in a8: whether a replacement comes from another service's law on a question about the Army.

## fd1bfb5b (26 December 2026): one point open in the code; the last sentence of a8 is not met as worded
Read by the reviewer, not run. Codex was right that a rule shown in part must not swallow the rest of it; reading the earlier passage on is a good answer.
**Open point.** The earlier passage is looked up as "begins before the end, and ends after the heading". With two quoted passages of the same rule on the page this can find the wrong one: the later piece is read on, the first stays cut, and the words between them are lost, which is the very fault to be repaired. A passage that ends beyond the rule would even be shortened. Asked for: read on only when exactly one quoted passage touches the rule's text on this page, never set an earlier end; otherwise show the later one as before. A repetition is better than a loss.

**First results of the engineer on 7cd10b65 (304 answers, not the reviewer's run):** one replacement in the 156 used questions (Army Rules 1954, rule 7, on a question about guarding a bridge). It is Army law and one for one, as registered, and **it does not help the reader.** Nothing from Navy or Air Force law.
**a8, "the main list is never longer than before the repair in number of passages": not met as worded in two of the used questions** (one passage more each). Cause: a rule found by its heading is now shown at all; that was already so in 123d9fb6, within the limit of a4 (+0.04 % letters against 2 %). The reviewer read them: in one the new passage is the wanted rule (Entitlement Rules 2008, rule 13, death cases, on a widow's claim); in the other two rules came in that do not fit the question, for one that did not fit either. The reviewer wrote this sentence after 123d9fb6 had been accepted, thinking of the replacements only, and did not look whether it already failed. **It is not reworded now.** If it is still not met in the final run, the owner decides with the numbers.

**Correction (26 December 2026), after the engineer's own correction, checked by the reviewer in the stored answers.** The one changed answer is not a replacement. The passage (Army Rules 1954, rule 7, item 3, page 4) is a complete sentence that stood in the answer before the heading repair; 123d9fb6 dropped it as if it were a heading, and 7cd10b65 keeps it again. So there are **no replacements** in the 156 used questions on 7cd10b65, and nothing can be said yet about how useful replacements are. It also means that 123d9fb6 had dropped one real sentence of a rule: the reviewer had listed this answer as changed under a4 and had not seen that a rule was lost, because it was not one of the needed ones.

## 2b047c1f (26 December 2026): right as code; the reviewer's runs are still to come
Read, not run. An earlier passage is read on only when exactly one quoted passage touches the rule, and it is never shortened; a replacement that shows nothing new passes its place on. No open point.
The engineer's results on dcb9b612 (not the reviewer's): 0 replacements in 156 used questions; the five judgment answers that differed are identical in r7's own program, so they come from PR 232; Sown1 and PQ3 have one main passage more than r7 (a8).
**For the final run, added before it:** every passage that is in r7's answer and not in the new one is listed and read, needed or not. The loss in So1 was missed because only needed provisions were followed.

## Before the final run: every lost passage of the evaluated version read (26 December 2026)
Tried on the stored answers of 123d9fb6 against r7 (80 + 18 + 48), with tools_pkg/heading_fincmp.py. In 12 of the 80 answers a passage goes and another comes. The usual pattern: the old passage held the end of the rule before and closed with the cut heading; now the rule of that heading is shown. That is the purpose of the repair, and the text that goes was there by accident.
**In one answer this accident was useful.** On a claim for disability pension made long after discharge, "Further provisions" showed rule 7 of the Entitlement Rules 2008 (who has to prove the claim). The program had meant rule 8, whose heading closes that passage. Now rule 8 is shown and rule 7 is nowhere in the answer.
- By the registered key this is not a lost needed provision: the question was taken out of the count in December, before this change, because the 2008 Rules may not apply to a discharge before 2008 and the earlier rules are not held.
- In substance rule 7 is the nearest text held on the question asked. **Mark a4 says "met" by the key; the reviewer reports this loss beside it.** The search does not find rule 7 by itself; that is the real fault, and it is older than this change.
In the other 11 answers the reviewer found nothing lost that the question needs; three needed provisions are gained.
**Fixed before the final run:** the loss is reported to the owner with the numbers of a8, if the final version shows it too. No code is changed for it.

## FINAL RUN of 2b047c1f by the reviewer (26 December 2026, 08:47 to 08:50)
Own build of 2b047c1f, r7's library, profile, search data and register (8ccc3681); 17,589 texts loaded; every one of the 279 answers has a pack. Compared with r7's stored answers with tools_pkg/heading_fincmp.py. A script and an AI reading, not a legal review; all questions are used ones.

| Set | Answers | Changed | Main list, letters | Main passages | Bare headings |
| --- | --- | --- | --- | --- | --- |
| used questions | 80 | 12 | -0.20 % | 668 to 668 | 1 to 0 |
| naming a service | 18 | 0 | 0 | 129 to 129 | 0 |
| service left open | 48 | 2 | +0.16 % | 317 to 318 | 0 |
| cases, 12 small sets | 125 | 46 | -1.08 % to +1.31 % by set | one answer +1 | 2 to 0 |
| withheld pages | 8 | 1 | +1.23 % | 48 to 48 | 1 to 0 |

- **a4 met.** Needed provisions in the main list 49 to 52, anywhere 52 to 55; none lost by the key; gained: Army Rules 95, Entitlement Rules 2008 rules 4 and 12.
- **a6 met** in what was seen: no bare heading in any answer. No replacement could be observed, so that part rests on the program's tests alone.
- **a7 met.** Restricted pages in the new answers: one, the same pointer (not a quotation) as in r7.
- **a8 NOT met as worded.** One main passage more in two answers of this run (no. 43 of the 48: Army Rules 142, which goes on the question's subject, questions put to a witness; one question naming a case: Army Rules 9, the oath, which does not fit) and in two of the engineer's (Sown1, PQ3). No rule stands twice that did not already do so in r7.

**Every lost passage read.** As in the earlier trial, a passage that closed with a cut heading gives way to the rule of that heading. In the 80 one useful text goes: Entitlement Rules 2008, rule 7 (who has to prove the claim), from Further provisions of the claim made long after discharge. In the questions naming a case nearly all changes are Army Rules 7 or 8 giving way to rule 9 (oath on attestation). None of the three fits those questions; the repair makes this neither better nor worse. In two of them a passage under Further provisions goes and nothing comes.

**A new finding, an older fault made visible once.** In one control answer rule 34 of the Army Rules is now shown as heading, then sub-rule (2), with (3) and (4) after it. **Sub-rule (1), with the 96 hours, is missing and nothing says so.** Cause: `OpeningOf` marks "no gap" whenever the opening reaches the end of the page before; it does not look whether the quotation begins at the top of its own page. r7 has the same fault in another answer (rule 199, pages 210 and 211). It is not caused by PR 237, but the repair moves the quotation past sub-rule (1) here. The question was about a written warning, so rule 34 did not matter for it; for a trial it would.
Asked for, as a change of its own after PR 237: "no gap" across a page only when nothing but a page number stands between the top of the page and the quotation; otherwise show the text between if short enough, else mark the gap. Marks for it: (g1) no answer in these 279 shows an opening on the page before with text left out and no mark; (g2) no other answer changes.

**Reviewer's judgement:** the repair is worth taking. The owner decides on a8 and on the loss of rule 7 (PD-HD-01). PR 237 stays unmerged until then.

## Trial library mkr3d-exp18h-p1: documents held back, checked by the reviewer (26 December 2026)
Read from the finished bundle and the build's own verdicts; the import was still running.
- 5,242 documents in the bundle, 5,168 served, the same number as in r7. The 74 others are High Court judgments; the same 74 are held back in r7's library. The 49 whose authorisations were cut from the register are all among them, and none is served. This closes the point left open above.
- **The reason is not that their relevance is undecided.** The first decision said so, but a later one, in force for all 74, admits them as relevant. They are held back by the image check: the proof that text and page images belong together cannot be given for pictures drawn directly in the page (51 judgments) or with a soft mask (23, owner's decision B2 of 10 December 2026).
- So 74 judgments found relevant are in the package and no user can find them. That is a safe state and no fault of this build. Whether the proof can be given for them in another way is a question for later; the rule is not to be loosened for it.
- Not checked: search data in the running program (after the import).

## Skipped text between a rule's opening and the quotation: d99ae614 (26 December 2026)
Code read by the reviewer, no open point. The engineer's 304 answers of d99ae614 against 2b047c1f, compared and read by the reviewer from the stored files; not a run of the reviewer's own.
- 14 passages in 13 answers change. Each had words left out without a mark. No passage comes or goes. Main list +0.15 % letters (engineer's figure).
- In 5 the missing words are now shown (Army Rules 34(1) and, twice, 52(1); Navy Pension Regulations 44, with the conditions of the allowance; Regulations for the Army 379). Each belongs to the rule whose heading stands above it. In 9 the gap is now marked, where the words are long or hold a numbered line.
- **g2 met on these answers.** **g1:** every change goes the right way; that no unmarked gap is left is to be shown with tools_pkg/heading_gap.py on the reviewer's own answers of the next build, which hold the two known cases (rule 34 and rule 199).
**Accepted as code**, as a change of its own after PR 237, with full checks and a clean Codex review.

## Trial library, second build (mkr3d-exp18h-p2): checked, 26 December, 11:28

Read from the stored results and replies; no program of mine was started. Tool: tools_pkg/trial_library_check.py.

| Point | Found | Whose finding |
| --- | --- | --- |
| Search data | VERIFIED, all five checks pass; 32 sampled groups, 458 vectors, difference 0, tolerance 1e-4; the diagnostic switch is off in the run's own settings | Opus's run, results read by me |
| Search by meaning on | log line: 17,589 texts from the release's vectors (17,120 different texts) | Opus's run, log read by me |
| Replies | 114 of 114 equal to r7's settings on r7's library; only response id, times and the pack's name and hash differ; every reply has a pack | my own comparison |
| Documents served | 5,168, as in r7 | import record read by me |
| Older texts carried for the groups | 0 of 432 phrases found by the search, control 432 of 432; none stands in any of 145 replies outside the repeated question | search: Opus's run; replies: my own reading by script |
| Groups file | the one in the site is byte for byte the one I looked at earlier | my own comparison |

**Result: passed as a trial library with a development key, on the build computer.** Limits:

- The check of the search data was called by a test, which then activates a linked copy of the library. It is the program's own check with its development
  values (size 32), recorded as STUDY_OVERRIDE because the test names them. It is not a start through the installer.
- Production still refuses the whole library until the limits for sampled checks are accepted (readiness register, item 6).
- 20 of the 452 older texts have no words of their own; nothing is shown for them.
- The 114 questions are used development questions: they show equality with r7, not quality.
- The second computer has not been tried.

PR 240 (head e36a3139) read, not run: right as code; the DONE line says that only the build computer was used.

## Owner's decision, 27 December

PD-HD-01: accepted for the next evaluation build. a8 stays recorded as not met and no limit is changed. Still to be shown on that build: all marks a1 to a8 again,
g1 on the reviewer's own answers (Army Rules 34, rule 199), and every lost passage read.

## Evaluation build r8 (commit cd5f16aa), tested on a copy, 27 December, 11:38

Contains PR 237 and PR 242 (skipped text, 8eb0f899). SHA256SUMS d20924ec...; all 359 files verified. Against r7 only four program files, one list of web files
and build.json differ. 279 questions asked, every answer with a pack, search by meaning on (17,589 texts). AI review by scripts and reading, not legal review.

| Mark | Result on r8 |
| --- | --- |
| a4 | met: needed provisions in the main list 49 to 52, anywhere 52 to 55, none lost by the key; main list of the 80 +0.12 % letters (limit 2 %); the 18 unchanged; the 48 +1.11 % |
| a6 | met: no bare heading (3 in r7) |
| a7 | met: the one pointer to a withheld page is the one of r7; 901 checked pages as quotable or not as in r7, the 522 withheld ones among them |
| a8 | not met as worded, as accepted by the owner: one passage more in two answers (no. 43 of the 48, h_num 04) |
| g1 | met: Army Rules 34 and rule 199 now come whole; no opening with skipped text and no mark is left (tools_pkg/heading_gap.py) |
| g2 | met: 11 answers differ from the tested headings repair, all by text joined (7 passages) or a mark added (5) |
| Lost passages | every passage that is gone against r7 was already gone in the tested repair and read there; none is gone beyond that |
| Quoted twice | pairs with 12 words in common 38 in r7, 36 in r8; none new (tools_pkg/repeated_words.py) |
| Way back | r7 started on the database r8 had used: 88 of 88 answers equal to r7's stored ones |

a1, a2, a3 and a5 rest on the earlier checks of the same code; they were not repeated one by one.

**One new small fault (open).** In one answer (a10) the quotation from the Armed Forces Tribunal Act was extended upwards. Its words still run into section 24, but the
label "Section 24" and the offer to open the rest of that section are gone, so the reader is not told that section 24 goes on. Cause: Api.Agent.cs, UnitsTouched (and
UnitsOfSpan) look only at the place where the quotation starts; the extension moves that place. Found in 1 of 12 extended passages (7 in these 279, 5 in the
engineer's 304). The words shown are right. Asked for: labels from the place where the passage was found, or from all of its span.

The engineer named d093 and d070: each loses a note on how to write an accused's rank at arraignment. Read: it answers neither question. In d070 rule 89 now comes with its text.

**Result: r8 accepted as the current evaluation build**, with a8 and the fault above on record. r7 is the way back. Not a production build; nothing signed.

## r9 tested, 27 December 2026 (commit d15e37c4)

Tested on a copy with its own port and database, started with its own launcher. SHA256SUMS `a0262d8334ef7ea3…`, 359 files right. Against r8 only the label repair (PR 244) differs in the program; settings, library, register and vectors are the same.

| Mark | Result |
| --- | --- |
| l1, a10 names sections 23 and 24 and offers the rest of 24 | met: both labels, the pointer and the rest of section 24 are back; label and pointer as in r7 |
| l2, no change where the quotation was not extended | met: 278 of 279 answers equal to r8 in every field except the reply number, times and pack; a10 is the only one that differs, in three fields |
| l3, test | met earlier |

- All 279 answers came with a pack; 17,589 texts in the search by meaning. 901 pages: quotable or not exactly as in r8.
- The marks a4 to a8, g1 and g2 stand as for r8, since the answers are the same; a8 stays failed, accepted by the owner.
- Way back: r8 started on the database r9 had used gives 88 of 88 stored answers.

**r9 is accepted as an evaluation build** (independent AI review, not legal review; not for production). Tool: `tools_pkg/build_answers_compare.py`.
