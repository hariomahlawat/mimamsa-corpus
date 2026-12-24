# Fold with the rest of a provision: pass marks (registered 24 December 2026, before the build)

**Candidate.** After a cut passage from a statute, one closed line: read the rest of this provision here. It opens the whole remainder, in order, with page numbers. No sentence is picked out, nothing is printed outright, and no time limits are named in the line.

All needed, on the 80 used questions, by script:
1. Every word visible before opening is the same as in the evaluated candidate, apart from the new line and the line it replaces.
2. No words from another provision in any fold.
3. The remainder is exact page text; nothing from a page that may not be quoted. Where it stops early, it says so.
4. At least half of the 44 cut-off critical word groups are in the fold.

Then by eye, on a wide and a phone screen: opens, closes, reads in order, scanner notice with its page.

This is a convenience and a safeguard, not a cure. The owner's aim that limits be preserved wherever practicable is only partly met by it. It replaces the existing "goes on" line, which in an earlier reading went with fewer misleading passages (13 to 7); its wording must still say that the provision goes on.

## First check (4fea37dd, current vectors), 24 December: mark 1 still open
| Mark | Result |
| --- | --- |
| 1. Nothing else visible changes | **OPEN.** Same passages and order in 80 of 80, but the labels were missing for a reason outside this change (below). To be repeated on a fresh server |
| 2. No words from another provision | met: five hits, all false alarms (amendment notes, a provision's own notes) |
| 3. Exact text; nothing restricted; says where it stops early | met: 412 of 412 parts, none restricted; 52 folds in both lists carry the early-stop mark, and the page's code prints the sentence for it |
| 4. At least half of the 44 critical word groups in the fold | met: 31 |

On screen, 1366 and 390 pixels wide, two answers: closed at first, opens, closes, reads in order, scanner notice under its page, nothing wider than the screen. The early-stop sentence itself was not seen on screen.
17 folds in the main list stand on passages that had no "goes on" line before; 27 passages keep the old line without a fold.

# A safety gap found on the way: quotations shown without their last check
Not caused by this change; in the code since 15 December.
- A user may hold 200 issued evidence packs for an hour. The next answer gets no pack, and the reason is dropped.
- The answer is still shown, as normal. The labels "Partial" and "Text quality", the "…" marks and the mid-sentence note are gone, and the check of each quotation just before display is skipped.
- Seen: 201 questions had been asked on the server before my 80. All 80 came without a pack.
- One officer will seldom ask 200 questions in an hour. A shared account may. The fault is that the check fails open and silently.
- Asked for: never show quotations when no pack was issued. Until it is fixed, evaluations must confirm a pack on every answer.

**Effect on earlier results.** Of the runs kept in my working folders, two others have missing packs: a dry run never scored, and **34 of the 40 answers in the blind reading of 2d74eeb8**. Those reading packs therefore lacked the "…" marks, in both versions alike. The passages were the same. Its mark 3 (15 of 132 added texts bear on the facts) does not depend on them and fails by a wide margin, so the decision not to adopt stands. The counts under its marks 1 and 2 are less certain than I stated.

## Mark 1 repeated on a fresh server (4fea37dd): MET. All four marks are met
80 of 80 answers carry a pack. Against the evaluated candidate, only two things differ in the replies: the fold, and the scanner-text warning (73 passages, 59 answer notes). That warning was approved and checked earlier and came in with the release branch. The labels are back to the same counts: 255 "Partial", 12 "Text quality". The folds are identical to the first run in 80 of 80. By the page's code, the fold stands where the "goes on" line stood.

**Outcome:** the fold-only version may go into the development branch after Codex and the usual tests. What it does not show: whether officers open it, or whether answers become less misleading. It is an aid, not a cure for cut passages.

**The safety gap is confirmed by this restart:** same build, same questions; only the count of earlier questions differed.

**Known gap in the fold:** Rule 9 of the 2008 Entitlement Rules gets none where two rules touch the stored passage (found by Opus). To be measured separately.

# The safety gap: fix checked (2a65b0d5, PR 202), 24 December
I read the code and asked 240 questions within four minutes as one user on a fresh server (three streams at once).

| Check | Result |
| --- | --- |
| Answers with an evidence pack | 240 of 240, the 40 past the old limit included |
| Replies the same as the correct run before it (leaving out the fold, which this branch lacks) | 240 of 240 |
| Labels | 765 "Partial", 36 "Text quality": three times the correct counts |
| Withheld by mistake | 0 |

Not seen by me: the refusal when no pack can be issued. It needs 10,000 packs. The repository's route tests cover it with lowered limits; I read them and did not run them.
The gap itself is in the owner's present build and in RC-3 (reported by Opus from the code). RC-3 was not touched.

# Correction: mark 2 was NOT fully met on 4fea37dd
Codex found that a fold can carry the wrong provision's name when the splitter puts two provisions under one number. My checker looked for another heading only after the passage, so it could not see this. A new check (fold_startcheck.py) looks from the named provision's own heading to the end of the passage.
- On my run of 4fea37dd it finds **one wrong fold of 352**: words of regulation 89 of the 2008 Pension Regulations, Part II (page 80) under "Regulation 86". I had recorded this mark as met. That was wrong.

## The corrected, joined version (2f3b656b: fold and safety fix together): all four marks met
| Mark | Result on the 80 questions |
| --- | --- |
| 1. Nothing else changes | 80 of 80 replies the same as before, leaving out the folds; 80 of 80 with a pack |
| 2. No words or name of another provision | none found, by either check, in 348 folds |
| 3. Exact text, nothing restricted | 409 of 409 parts in the main lists; none restricted |
| 4. Critical word groups in the fold | 31 of 44 |

Four folds went: the wrong one, and three correct ones (regulation 541, rule 43 of the Tribunal's Procedure Rules, section 22 of the Tribunal Act). Losing a correct fold is the safer error; the old line with its link stays.
The added check of printed texts beside the answer (change of criminal codes) was read in the code. Five of the 80 answers carry such a text and are unchanged.

## Older fault, still open: wrong numbers in the lines under a passage
Both lines, "goes on after these words" and "more on", take their number from the same splitter. My check finds **two wrong names in 366 "goes on" lines**, both in the 2008 Pension Regulations, Part II: 12(b) called 11 (page 16) and 89(f) called 86 (page 80). Opus found the same fault on pages 15, 19 and 64. It is in the owner's present build. The quoted words are right; the number is not. The check only sees a nearby higher number, so it may miss others.
