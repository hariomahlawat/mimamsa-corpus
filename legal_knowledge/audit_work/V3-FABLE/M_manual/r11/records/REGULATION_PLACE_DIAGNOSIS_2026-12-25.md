# The one place for a regulation: what is really lost, and marks for two repairs (25 December 2026)
**Question:** would a second place for a regulation bring back needed provisions such as Regulations vol. 1 no. 341? **Answer: hardly, at a high price.** Read on the 80 used questions with the program, library and vectors of r5 and its own list of candidates (same 80 answers).

## Finding
- 66 needed provisions are Army Regulations; 25 are shown, 41 are not.
- Best rank by meaning of the 41 among the regulations, over all searches of a question: first 5, second 5, third 1, **lower 30**.
- Over 306 searches the first regulation is a needed one 44 times, the second 12, the third 9. A second place would bring a passage outside the key in 294 of 306 searches (the key names only what both markers called needed). That is the flooding the owner has ruled out. **No second place is proposed, and no fresh question set is spent on it.**
- The candidate list written by the test program holds only part of the books (Part II of the Pension Regulations and the Finance Act are missing), so the true ranks are somewhat lower.

## Two faults found on the way
1. **Tax sections take places.** The Finance Act 2017 is held as a whole, though it bears on military law only through its part on tribunals. Its sections took 32 of 1,048 places by meaning, in 19 of 80 questions, nearly all of them tax sections (76, 60, 29, 81 ...). It stands in 9 passages of 8 answers, 8 of them in the main list. None is needed by the key.
2. **A guessed service.** Two of 80 questions name no service and were read as another one: a captain under arrest as Navy, a release that the unit wants to stop as Air Force. The owner's rule of 19 December: no other service named, then the Army first. In the first, the needed regulation 394 stands first by meaning and is not shown; the answer leads with Navy law.

## Marks, registered before any proposal or code
**Repair A (acts held for one part only).** The rule names the part from the Act itself, not from a question, and holds for every Act of that kind.
A1. On the 80: no section outside that part has a place by meaning. A2. No needed provision lost (50 anywhere, 47 in the main list), counted by name. A3. The whole Act can still be opened, found by its words and by its number; the sections on tribunals keep their right to a place. A4. The main list is not longer on average. A5. The reviewer reads every changed answer: in none is a fitting passage replaced by one that does not fit.
**Repair B (service by context).** B1. 48 fresh sentences without the name of a service, sealed today: 12 Navy, 12 Air Force, 24 Army or open. Of the 24, at most 1 is read as another service. B2. Of the other 24, at most 2 fewer are recognised than by r5. B3. On the 80 both questions above are read as Army and no needed provision is lost. B4. No list of words taken from a question.
A and B are built and tested apart. A failure of a mark means that the repair is not adopted; a narrow one goes to the owner.
**Sentences:** SHA-256 c570fb342b1b3af0 (first 16). Written by the reviewer by hand, who knows the two faults; one person's idea of how officers speak, and AI. They count as used after one run with r5 and one with the final code.
**Limits:** the finding comes from used questions and says nothing about how often this happens to officers. The 30 regulations ranked lower are the larger problem; neither repair touches it.

## Starting value of the sentences with r5 (run once, after the marks were pushed)
48 asked, 48 with a pack. Army or open: 22 of 24 read as Army, 2 as Navy. Navy: 11 of 12 recognised. Air Force: 7 of 12 recognised, 4 read as Army, 1 as Navy. So B1 needs at least 23 of 24 (now 22) and B2 at least 16 of 24 (now 18). The engineer gets these numbers, not the sentences.

## Proposals agreed before any code (marks unchanged)
**A:** an Act held under another Act, divided into Parts or Chapters, whose title shares no subject word with its parent's, has a place by meaning only through the smallest division naming the parent. Today this is only the Finance Act 2017, sections 156 to 189. Pointed out by the reviewer: section 181 misprints the parent's name, and the heading of the Part does not stand at the start of a line in the text. Sections 185 and 187 keep their places.
**B:** only the lead another service needs is changed (0.040 today). The engineer writes 200 other sentences first and fixes the rule for the value before any score; the 48 sentences here run once on the final code.

## Repair A, first test (commit 74b742ee, PR 225): mark A4 failed, not adopted in this form
80 used questions, each with a pack; 9 answers changed.
- **A1 met.** Sections 32 and 38, still shown (a13, i13), come in by words; no section outside sections 156 to 189 has a place by meaning. Read from the code and from the lanes of r5; the lanes of this commit were not traced.
- **A2 met.** 50 anywhere, 47 in the main list, none lost, none gained.
- **A3 met.** Sections 29, 60, 76, 156, 181, 184 and 189 open; the Act is found by its words and by a named section.
- **A4 FAILED.** Main list 4,720 to 4,786 letters on average, 669 to 675 passages.
- **A5 met.** No fitting passage was replaced. The reviewer read all changes.
- Finance Act passages 9 to 3 (in a13, i13 and a1; the last belongs to the part kept).
**What takes the freed places:** the next provision by meaning, and it mostly does not fit either: a Navy regulation on charcoal (i6), the eligibility of Tribunal members (i12), sending ammunition by goods train (a8), one section each of the Evidence Act and the Penal Code for a house plot (a15). One clear gain: Regulations no. 903 on lost stores (d2), which is not in the key.
**Next form, agreed as one more try on the same questions, marks unchanged:** the freed place stays empty. This is a second look at used questions; it has no value to be set, which limits the danger of tuning. If a mark fails again, A is closed or goes to the owner.

## Repair B dropped by its own rule (25 December 2026, no code written)
Engineer's figures on 200 own sentences, hash fixed before any score: at the lead of today (0.040) 29 of 120 open sentences are read as another service and 53 of 80 Navy and Air Force sentences recognised; at 0.100 it is 5 and 33. Limits were 2 and 60. A first run with a wrong setting is kept and disclosed; it led to the same end. The reviewer did not repeat the measurement. The 120 were written to be hard and give no rate for practice. The 48 sentences here were run once, with r5 only.
**Alternative for the owner (PD-SVC-01):** no guess; only words decide, else the Army, with a notice. Of the reviewer's 24 Navy and Air Force sentences, 5 are recognised by words alone, 18 with the guess. Marks if the owner says yes, fixed now: on the 80 used questions no needed provision lost, main list not longer, only questions with a guessed service change; every question naming a service or using its known words is answered as before; the notice stands wherever the default was used.

**Owner, 25 December 2026, on PD-SVC-01:** "Yes, assume Army". The marks above apply as fixed before the answer.

## Repair A, second form (commit 10492616): reading of A1, saved before the run
The selection stays that of r5; a passage outside the part that came in by meaning only is left out when the quotations are made, and nothing moves up. "Has a place by meaning" is read as a place in the finished answer (main list, further provisions, headings beside it), not in the program's inner list. The wording of A1 did not settle this; the reviewer's own proposal of the empty place implies it. A passage also found by its words may stay and is counted.

## Repair A, second test (10492616): all five marks met, accepted by AI review
80 used questions, each with a pack: 74 answers the same, 6 the same less one Finance Act passage (i6, i12, i13, a6, a8, p15); no other change.
- **A1 met** as read before the run. Three passages stay: a1 from the part kept; a13 (section 32) and i13 (section 38), found by words.
- **A2 met:** 50 anywhere, 47 in the main list. **A3 met:** sections open, the Act is found by words, and a question naming section 76 or 184 leads with it.
- **A4 met:** main list 669 to 663 passages, 4,720 to 4,691 letters. **A5 met:** the six passages left out are all tax or customs sections.
This was the second form tried on the same used questions; no fresh questions were asked. The source difference was read. Not in any build yet.

## Words only decide the service (PD-SVC-01, commit 2565b155, PR 226): reading of the marks, saved before the run
The engineer reports before the run that r5 guessed a second time, for each part of a long question, also where the question names the Army. So more answers than d10 and a13 will change. Reading:
- **Mark 1** (needed provisions 50 and 47; main list not longer than 4,720 letters) stays by the letter.
- **Mark 2:** a guess in a part is a guessed service. A changed answer counts against the mark if no guess explains it.
- **Mark 3:** 18 questions that name a service or use its words, written now by the reviewer (7 Navy, 7 Air Force, 4 Army), asked of r5 and of the new version. A change counts against the mark unless all it takes away is law of a service the question does not name, or what takes its place.
- **Mark 4:** the notice in every answer where the Army was assumed; checked on the 80, the 48 sentences and the 18.
By the strict letter, marks 2 and 3 as first written would fail where a part was guessed; this is told to the owner with the result.

## Words only (2565b155), interim: mark 1 failed on length, marks 2 and 4 met, mark 3 open
80 used questions, each with a pack; 15 changed.
- **Mark 1:** needed provisions 50 to 52 anywhere, 47 to 49 in the main list, none lost (gained: Regulations nos. 394 and 519). **Length failed:** 4,720 to 4,786 letters, 669 to 674 passages.
- **Mark 2 met as read before the run:** a guess explains all 15; in 14 other-service law led in some part, in i12 a part was searched without any Army regulation.
- **Mark 4 met:** notice in 25 of 80 and 38 of 48 sentences; elsewhere a known word decides.
- **Mark 3:** in the new version all 18 questions that name a service lead with that service's law. The comparison with r5 is still to be made.
- Of the 48 sentences: Army or open 24 of 24 led by Army law; Navy and Air Force without a name now mostly led by Army law, as the owner accepted.
- **Mark 3, completed:** 18 questions that name a service, r5 against 2565b155: 10 the same, 8 changed (4 Navy, 4 Air Force, none for the Army). In seven, every passage that leaves is Army law; it was there because a part of the question had been read for itself. In one only the order changes. **Met as read before the run**; by the first wording ("answered as before") it would not be met. Not everything that comes in fits: a page on the uniform for a break-in, unlawful detention of pay for an arrest.
So for 2565b155: marks 2, 3 and 4 met as read, mark 1 failed on length.

## Both repairs together (bf3812da, PR 226 with repair A merged in)
| On the 80 used questions | r5 | A alone | words only alone | both |
| --- | --- | --- | --- | --- |
| Needed provisions, anywhere / main list | 50 / 47 | 50 / 47 | 52 / 49 | 52 / 49 |
| Main list, letters on average | 4,720 | 4,691 | 4,786 | 4,758 |
| Main list, passages | 669 | 663 | 674 | 668 |
| Passages of the Finance Act | 9 | 3 | 8 | 2 |
| Passages of Navy law or the Air Force Act | 20 | 20 | 2 | 2 |

None lost in any version. 20 answers differ from r5, and in all 80 the result is exactly the sum of the two changes. The 18 questions naming a service and the 48 sentences are answered as by 2565b155. **Length is still above the mark; it stays failed and goes to the owner (PD-SVC-02).**

**Owner, 25 December 2026, on PD-SVC-02:** "Yes, accept it". bf3812da is accepted for evaluation builds; the length mark stays failed and unchanged.
