# Judgments in the main list: diagnosis and marks (25 December 2026, before any code)
## Diagnosis on build r6, the 80 used questions
- The main lists hold 668 passages: 526 of law, 142 of judgments. That is almost two judgments an answer, 785 of 4,758 letters (16 %).
- They stand at places 4 to 6. Places 7 to 10 hold law only, so further law stands behind them.
- A random sample of 60 judgment passages (fixed seed), read by the reviewer from the first 330 letters: **5 fit the question, 55 share only words or names with it.** Examples: "eyewitness" brings a parasailing accident; a "Naik Pawar" brings a major of that name; a diagram of the command structure stands in four answers of the sample.
- This is one AI reader's judgement, not blind, of openings of passages. It says nothing about the judgments themselves, nor about the law passages.
- Judgments that cite a provision can already be reached from the page of that provision.

## Change to try
Presentation only. Judgment passages leave the main list and stand below it in a closed block of their own, whose heading gives their number and says that they were found by shared words. They are neither removed nor exchanged, and the freed places stay empty. This follows the owner's rule of 23 December: applicable in the main list, uncertain collapsed.
**Exception:** when the question names a case or a citation, as the program already recognises it, the answer stays as it is. No word lists.

## Marks, all needed
1. Needed provisions of the 80: 52 anywhere, 49 in the main list, none lost.
2. The law passages are those of r6, with the same text in the same order.
3. No judgment is lost: every judgment passage of r6 stands in the closed block of the same answer, with its text, its link and its notices.
4. The main list of the 80 is at least 10 % shorter in letters, and in no answer longer.
5. Questions that name a case or a citation: 10 written by the reviewer are answered as in r6.
6. On the screen the heading is seen without a search and opens with one click and by keyboard. In print the block is either printed in full or named with its number; it does not vanish silently.

**What the marks cannot show.** The key of the 80 holds provisions only, so a judgment that an officer needs and does not open would not be counted. By the sample that concerns about one judgment passage in twelve.
**Before a build:** the change alters what an officer sees first, so it goes to the owner with the result, also when all marks are met.

## Addition before any code (25 December 2026, after a question from the engineering session)
**Cause, from the code:** a setting of 16 December keeps two places for judgments among the first passages, taking out up to two law passages. The law for each part of a question is added afterwards. No legal or technical reason was found.
**Gap in the exception:** a question that asks what courts have decided, but names no case or citation, is not recognised. In the engineer's 156 used questions there is one. **Ruling:** no word list. The block then stays closed like the others, with its heading in sight; the owner is told of it. **When no law passage stands above it, the block is open.**
**Where it is done:** on the page and in print only. The reply of the service, the numbering of passages and saved work stay as they are.
**So the marks are read as follows; none is loosened:**
- Marks 1 to 5 are checked on the drawn page, and the reply must also be the same as in r6.
- Mark 4 counts the letters above the block.
- Mark 6 also: the first line counts law and judgments apart; the passage numbers that are now missing above can be found in the block; in print the block is printed in full under its heading; an answer saved in r6 opens with all its passages.
**Not part of this trial:** giving the two places back to law. It may help more than the closed block, but it changes answers and needs its own marks.

## Result on b56f81bd (25 December 2026), mark 5 not finished
**How tested:** the 80 used questions asked of the trial version; then every stored reply, of r6 and of the trial, drawn by the trial's page in a browser and compared passage by passage (text and links).
**Deviation accepted:** the reply has one new field, `judgments_apart`, which names the passages for the block. Everything else in the reply is as in r6 in 80 of 80.

| Mark | Result |
| --- | --- |
| 1 Needed provisions | met: the main list keeps all its law passages, 52 anywhere and 49 in the main list as in r6 |
| 2 Law passages | met: same text, links and order in 80 of 80 |
| 3 No judgment lost | met: 142 passages set apart in 74 answers, each drawn once, in the block of its own answer; a government order that is no judgment stays above |
| 4 Length above the block | met: 4,758 to 3,972 letters, 16.5 % less; no answer longer |
| 5 Questions naming a case | open: ten questions of the reviewer keep one list without a block; whether they equal r6 is still to be compared |
| 6 Screen, keyboard, print | met: heading in sight, opens by click, Enter and Space; printed in full and closed again; replies saved in r6 are drawn whole; with judgments only the block is open (tried with a cut reply, no real answer of this kind is known) |

**To be told to the owner:** the block also hides judgments that fit. In the sample of 60 these were 5, in 2 of the answers. The engineer found one more in a question on firing on a crowd (Naga People's Movement, page 44). A question that asks what the courts have held, without a case, gets a closed block.
**Place:** the block stands below the main list and above the closed block of further provisions.

**Found besides, not part of this trial:** a case named inside a sentence does not bring that case. In four of the ten questions (Prithi Pal Singh Bedi, Ranjit Thakur, Som Datt Datta, S.N. Mukherjee) the judgment is held, but two others are shown. For an officer this weighs more than the place of the block; it gets its own marks.

**Mark 5, completed (25 December 2026): met.** The ten questions naming a case or a citation get the same reply from r6 and from b56f81bd, 10 of 10, and are drawn as one list. **All six marks are met.** The change goes to the owner (PD-JB-01) before any build, as fixed beforehand.
