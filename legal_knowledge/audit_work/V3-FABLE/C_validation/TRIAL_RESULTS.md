# Preliminary trial results

**Status:** small trials on one judgment family, run on 6 and 7 December 2026. They show what happened here. They are not accuracy figures and must not be extrapolated to the corpus.

Every trial below involved models from one family, the same family as the lead author. Agreement among them is not legal validation. No legal adviser has reviewed any item.

## Trial 1: blind extraction by three models

**Set-up.** Three models of different size were each given the held text of Parashotam Dass, Shri Kant Sharma and Balkrishna Ram and asked, without sight of my work, to extract propositions with a verbatim quote, a speaker label and a holding flag, and then to answer three questions. Scored by `score_trials.py` with no model call.

| Measure | Small | Medium | Large |
| --- | --- | --- | --- |
| Items extracted | 67 | 70 | 75 |
| Quotes found character-for-character in the text | 67 of 67 | 70 of 70 | 75 of 75 |
| Items overlapping one of my reference spans | 26 | 30 | 29 |
| Speaker class agrees with my label on those | 26 of 26 | 30 of 30 | 29 of 29 |
| My 47 reference spans touched at all | 28 | 31 | 29 |
| Items flagged "the Court's holding" | 36 | 29 | 44 |

**What this shows.**

1. **Exact quotation is achievable and checkable.** 212 of 212 quotes verified by string match. The large model reported that it checked its own quotes by script before answering. This is the one property that can be enforced mechanically.
2. **Speaker labels agreed wherever they could be compared.** 85 of 85. But the comparison covers only passages both sides chose to extract, and the models share a family with the author. This is weak evidence.
3. **The hardest passages were mostly not extracted.** Of five passages I had marked as attribution traps, the models extracted between one and three. Party submissions that sound like findings were simply left out. A model that avoids hard passages will score well on precision and tell us nothing about them.
4. **"Is this a holding?" is unstable.** The same three judgments yielded 29, 36 and 44 holdings. The models do not agree on where reasoning ends and holding begins. This matches the research survey: ratio identification is the weak point. The pilot therefore records `ratio_status: UNDETERMINED` and leaves it to a lawyer.
5. **The trial found an omission in my own work.** All three models extracted Shri Kant Sharma para 20 (a constitutional bar under Article 227(4)). I had missed it, and the pilot had answered the Article 227 question "no authority found". See `../B_pilot/README.md`.

**Question answering.**

| Question | Small | Medium | Large |
| --- | --- | --- | --- |
| Position in June 2016 | Declined to say: "the files do not settle whether Shri Kant Sharma was the position" | Shri Kant Sharma governed | Shri Kant Sharma governed |
| Position in June 2024 | Parashotam Dass, with a caveat that nothing later is held | Same | Same |
| Is Article 227 settled? | No; conflicting statements | No; para 20 not disapproved | No; para 20 not addressed |

The small model over-abstained on the 2016 question: a 2015 decision not yet doubted was plainly the stated position in 2016. Abstention is not automatically the safe answer; a system that abstains where the law was clear is also wrong. All three stated the limit of their knowledge for 2024 without being asked.

## Trial 2: adversarial review of the pilot

One reviewer agent was told to attack the pilot's propositions against the text. It returned 18 findings, 7 marked material. I checked each cited passage. Details and what was changed: `ADVERSARIAL_REVIEW.md`.

Headline: the review found a **Constitution Bench statement on Article 227(4) in S.N. Mukherjee** that neither I nor any of the three extraction models had captured (S.N. Mukherjee was not in the extraction trial's file set), and a proposition of mine (P-PD-3) that **stated as a rule something the cited passage did not say**.

That second error passed every deterministic check: the quote was exact, the role was correct, the hashes matched. The fault lay between the quote and my paraphrase.

## Trial 3: later-treatment candidate scan, ten families

`treatment_scan.py` searched 4,256 held judgment texts for 23 anchor cases across ten families and listed documents where a treatment cue stands near the case name. Results: `TEN_FAMILY_VALIDATION_PLAN.md`.

Headline: it flagged 8 documents as possible negative treatment. I read all 8. Two are real (Balkrishna Ram and Parashotam Dass on Shri Kant Sharma, both already known). One is a useful lead (a party's submission that Shri Kant Sharma was pending before a larger bench). Five are false. The scan found both known negative treatments and no new one.

## What the three trials say together

| Error type | Seen here? | Caught by |
| --- | --- | --- |
| Misquotation | No | String match would catch it |
| Wrong speaker | Not in the trials (seeded only) | Role–kind check, if the role is right |
| Omission of a material passage | Yes, twice (lead author) | Independent extraction; adversarial review |
| Paraphrase wider than the quote | Yes, once (lead author) | Adversarial review only |
| Holding against passing remark | Models disagree widely | Nothing here. Needs a lawyer |
| Scope of a later disapproval | Open (Article 227) | Nothing here. Needs a lawyer |
| Over-abstention | Yes, once (small model) | Comparison against a dated answer key |
| False treatment candidate | Yes, 5 of 8 | Reading |
