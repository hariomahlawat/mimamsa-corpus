# Pension Regulations Part I quotable: marks (registered 25 December 2026, before the trial library exists)
**Compared:** the same program on the trial library and on the library of the evaluation build then current. The only difference may be Part I's identity record; if the library holds other changes, they are measured apart first.

**Start.** In r6 no answer of the 80 used questions or the 48 sentences shows Part I. The key of the 80 has no provision of Part I, so these questions can show harm but no gain. Hence sixteen new ones: 20 regulations of 196 drawn with fixed seed 20270106; four of them (28, 33, 123, 183) only define or delimit and give no situation; for the other sixteen one everyday question each, written by the reviewer from the regulation. Not shown to the engineering session before the run; SHA-256 of the file 7491a75afb197c8fb82a8b129888958d9e59abe845448040e701fd1535b0fa91.

**Marks, all needed**
1. **No loss:** no needed provision of the 80 is lost, neither anywhere nor from the main list.
2. **Length:** the main list of the 80 is not longer, in passages and in letters.
3. **Gain:** in at least 8 of the 16 new questions the drawn regulation is shown, at least 6 of them in the main list. For no. 171 the parallel regulation for officers from civil life in the same chapter also counts.
4. **Place:** in questions of the 80 that are not about pay, pension, disability or death, Part I enters at most two answers.
5. **Entitlement Rules:** no answer shows Appendix IV of Part I as the text of the Entitlement Rules, and where the 2008 or 2023 Entitlement Rules stand in an answer today they stay.
6. **Notice:** every passage of Part I says on the screen that the book gives orders up to 30 June 2008 and that later changes are not checked.
7. **Text:** every quoted passage of Part I in these runs is found word for word on the page it names in the original file.
8. **Nothing else becomes quotable:** the quotable pages of all other documents are the same.

**Needed before the run:** Codex's acceptance of the completeness finding.
**Limits.** Sixteen questions are few and written by the examiner of the book; amounts and rates of 2008 are probably outdated by later orders, so a shown regulation is not yet a right answer. AI reading, not legal review. Evaluation builds only.

## Result, first trial library (exp18p, r6 program), 25 December 2026: not accepted, mark 3 fails
| Mark | Result |
| --- | --- |
| 1. No needed provision of the 80 lost | met: 49 in the main list, 52 anywhere, the same with and without Part I |
| 2. Length | met: 668 passages and 465,296 letters, the same |
| 3. Drawn regulation shown in at least 8 of 16 | **failed: 0 of 16.** In 7 answers another regulation of Part I is shown; two of those (Territorial Army; short service officers) do not fit the question at all |
| 4. Questions of other fields | met: no passage of Part I |
| 5. Entitlement Rules | met: Appendix IV never shown; the Rules stay wherever they stood |
| 6. Notice | present in the data of every passage; not yet looked at on the screen |
| 7. Word for word | 17 quoted pieces: 13 the same; in 4 with wrapped tables every letter is on the page, but in another order. For 3 of the 4 a second reading of the page that keeps its layout gives the same order; page 70 is open. Not counted as met |
| 8. Nothing else quotable | met: records and register differ only in Part I; 189 pages of other documents asked on both, no difference |

- **Of the 48 sentences** two replies differ: one about a widow who married again now shows three passages of Part I in place of two judgment passages and one of the Navy's Regulations; in the other only the notes differ.
- **Side effect:** in three of the 16 answers a pension letter that may not be quoted drops out of the list of further documents.
- **Cause of the failure:** quoting is not the obstacle. The program keeps Part I out of the search by single regulation and by meaning (a fixed exception, `OnPagesOnly`). Only the word search over pages reaches it, and for everyday words that brings the wrong page.

## Second test (fixed before any new code)
- **Allowed:** the exception is lifted, so that the regulations of Part I are searched like those of Part II, by words and by meaning. The meaning data get the new texts added; those of all other provisions stay byte for byte. No rule for single regulations or questions.
- **Marks:** the same eight, unchanged, on the same questions. The engineering session is told numbers and causes, not the 16 questions.
- **Before the run:** the split of Part I into regulations is checked by the reviewer: all numbers present, none run together, tables and appendices not part of the last regulation.
- **Mark 7 stays as it is.** A first draft of this entry counted tables as met if every word is on the page; that would have loosened a mark after its result was known, and it is withdrawn. Pieces with wrapped tables are compared by eye with the page image; a piece whose words stand in a misleading order does not meet the mark. If only such pieces fail, the owner decides.

**Split checked (25 December 2026, before the second run; file SHA-256 91fda34a2946f5729aa7f4293268493b506640ba2fc79584bb7e4c045a3581de): accepted.** All numbers 1 to 196, once each and in order. By script against the original file, every regulation begins on the named page; by reading, all 196 headings and closing words are plausible, and none runs into the next heading. No. 196 ends with its own text on page 108; the appendices hang on no regulation. Not checked: the full text between beginning and end of each regulation.

**How the second run is compared (25 December 2026, before the run):** the program is release/r1.1 plus the change, so it also holds PRs 229 to 234. The marks are judged with Part I against the stored replies of the r6 program without it. The same new program on the library without Part I's quoting only explains differences; it does not excuse a failed mark. Reported without a mark: how many letters that may not be quoted drop out of the list of further documents. The engineering session found the cause: the search stops earlier when a quotable document fills a place. The repair is a separate change.

## Result, second trial, 25 December 2026: not accepted, marks 1, 4 and 5 fail
The run differed from the plan above to its advantage: with Part I ran r6 plus only this change (5df72458, exp18p, 569 new texts, the 18,247 old ones kept byte for byte by the engineering session's comparison); without it the stored r6 replies.

| Mark | Result |
| --- | --- |
| 1. No needed provision of the 80 lost | **failed: one lost.** Paragraph 341 of the Army Regulations, in a question about a private job after retirement; Regulation 31 of Part I, on the same subject, took its place |
| 2. Length | met: 668 passages as before, 461,215 letters (465,296) |
| 3. Drawn regulation shown | met at the limit: 8 of 16, all 8 in the main list (first trial: 0) |
| 4. At most two answers of other fields | **failed: 7** (a8, a9, a11, a13, d14, s2, s10). In six of them the regulation has nothing to do with the question |
| 5. Entitlement Rules stay | **failed:** in three answers a passage of the 2008 Rules is pushed out of the main list, two of them pension questions of the 16. Appendix IV is never shown |
| 6. Notice | in the data of every passage; not looked at on the screen |
| 7. Word for word | 22 of 147 pieces differ from the page text in their order; not yet compared by eye, so not met |
| 8. Nothing else quotable | as in the first trial, the register and library are the same |

- **Gain:** the right regulation now comes up in half of the new pension questions, for example on an illness found after retirement, on a pensioner in prison and on a widow who married again. The key of the 80 holds no provision of Part I, so gains there are not counted.
- **Harm:** the regulations of Part I compete for places with all other law on ordinary words such as "refused", "offence" or "leave". 30 of the 80 replies differ from r6.
- **Letters:** in 5 of the 144 replies a letter or the 2023 Rules drop out of "official documents also matched".
- Passages were assigned to regulations by script, from their place on the page; the fit in the seven answers was judged by one AI reader.

## Third test (fixed before any new code); the last one for this change
- **Allowed:** a rule about places, not about words of single questions: Parts I and II of the Pension Regulations count as one book and share the places Part II can take today, or a rule of the same kind. The Entitlement Rules do not give up a place to them. No list of phrases, no rule for a single regulation.
- **Marks:** the same eight, unchanged. The engineering session first measures with questions of its own.
- **If a mark fails again,** Part I stays as in r6 (found by the page search, read on the original page), and the owner is told what it would gain and cost.

## Third test withdrawn; another form instead (25 December 2026, before any new code is seen)
The engineering session built the sharing rule and measured it with 48 questions of its own: Part I entered none of 20 answers outside pension, but the drawn regulation came up in only 4 of 18, so mark 3 would very probably fail. It proposes to give Part I no place in the answer at all. The third test is therefore not run, and quoting Part I in answers is not accepted.

**New form, allowed:** under an answer, a short list "Pension Regulations, Part I: nearest regulations" with at most three links (number, heading, page) and the notice of 30 June 2008. Nothing is quoted. The library stays that of r6: Part I does not become quotable, so it cannot take a place by the page search either. This is a new change with marks of its own; the eight marks above are not carried over or eased.

**Marks, all needed**
- A. **Nothing else changes:** all passages, further provisions, notices and the list of further documents are the same as in r6 in the 80, the 48 and the 32 questions below.
- B. **Hit:** the drawn regulation is among the links in at least 16 of 32 questions: the 16 used in the trials above and 16 fresh ones; and in at least 7 of the fresh ones.
- C. **Place:** the list appears under at most 2 of the questions of the 80 on discipline, arrest and trial, service and complaints (areas d, s and a).
- D. **Form:** never more than three links and one notice; every link opens the page on which the regulation begins (all checked by script, ten on the screen).
- E. **Reading:** the list says that the links are the nearest by search, not that they apply.
Reported without a mark: under how many answers the list stands without the right regulation.

**Fresh questions:** 20 further regulations drawn with seed 20270127; three only list or define (5, 26, 129) and one repeats another (120); for the other sixteen one everyday question each, written before the new form was seen. SHA-256 e1f849507fc0eba35da3f7b3ff1e0608b25d894627dc3dfb7deeb868f7e9ca3a. Sealed from the engineering session.
**If a mark fails,** Part I stays as in r6 and the owner is told gain and cost.

## Result, links only (r6 plus 4cafe80d), 25 December 2026: not accepted, mark B fails
| Mark | Result |
| --- | --- |
| A. Nothing else changes | met: 160 of 160 replies the same as in r6 apart from the list |
| B. Right regulation among the links | **failed: 11 of 32** (16 needed); 5 of the 16 used questions, 6 of the 16 fresh ones (7 needed) |
| C. Answers of areas d, s and a | met at the limit: 2 |
| D. Form | at most three links; every page the start page of the accepted split; the ten on the screen not done, as B had failed |
| E. Wording | met: "Whether they apply has not been checked. Read the page itself." |

- The list stands under 29 of the 32 questions and is without the drawn regulation in 18 of these.
- **A fault of the reviewer's:** one of the first sixteen questions is about a sepoy's widow, but the drawn regulation (114) is the one for officers' families; the parallel one for other ranks (121) is the right answer. It is among the links here. Counted so, the result is 12 of 32, and mark B still fails.
- The engineering session had 23 of 38 on its own questions, on which it had also chosen the settings. On questions it had not seen the figure is about half of that.
- **Decision under the standing terms:** Part I stays as in r6. No further version of this change. What is missing is not permission to quote but finding the right one of many similar regulations; that is the same problem as with the Army Regulations that rank too low, and belongs in one piece of work on that.
- **Kept for later:** the checked text comparison, the accepted split into 196 regulations, and the vectors. The 32 questions are used for measuring only and stay with the reviewer.
