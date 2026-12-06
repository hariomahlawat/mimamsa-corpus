# Ten-judgment-family validation plan, with preliminary results

**Status:** plan for review, plus one preliminary scan actually run. No accuracy claim. No AUTH-LEDGER effect.

## Why ten families before a hundred

The pilot took one family through the whole method and the method changed three times in a night. Ten families are enough to learn where it breaks, small enough for one legal adviser to read every item, and varied enough to cover the hard cases: supersession, rule change, statutory amendment, conflicting benches.

## The ten families

Chosen from the golden source register (`../A1_coverage/`) to cover different kinds of legal change.

| # | Family | Anchor cases | Kind of difficulty |
| --- | --- | --- | --- |
| F01 | High Court writ over Tribunal orders | Shri Kant Sharma; Balkrishna Ram; Parashotam Dass | Doubted, then disapproved by a larger bench. **Pilot done** |
| F02 | Disability pension and the Entitlement Rules | Dharamvir Singh; Rajbir Singh; Sukhvinder Singh; NC Isaac (2026) | Rule change (1982 to 2008); a 2026 ruling that narrows without overruling |
| F03 | Judicial review of court-martial | S.N. Mukherjee; Ranjit Thakur | Old Constitution Bench authority widely cited outside military law |
| F04 | Criminal court or court-martial | Som Datt Datta; Joginder Singh; State of Sikkim v. Jasbir Singh | Statute plus rules; CrPC replaced by BNSS |
| F05 | Limitation for trial, section 122 | V.N. Singh; Rajvir Singh | Fact-sensitive date computation |
| F06 | Summary court-martial | Vishav Priya Singh | Statutory power read down |
| F07 | Article 33 and fundamental rights | Ram Sarup; Prithi Pal Singh | Constitutional baseline; many later citations |
| F08 | Armed Forces (Special Powers) Act | Naga People's Movement; Extra Judicial Execution Victim Families | Thin corpus coverage |
| F09 | Women officers, permanent commission | Babita Puniya; Nitisha | Recent; fast-moving; implementation orders |
| F10 | Pension parity | D.S. Nakara; S.P.S. Vains; Indian Ex-Servicemen Movement | Long line explained and limited many times |

## Preliminary scan (run 7 December 2026)

`treatment_scan.py` read all 4,256 held Supreme Court and High Court judgment texts. For each anchor it counted the judgments naming it and those where a treatment cue stands within 250 characters of the name.

| Family | Anchor | Held judgments naming it (SC / HC) | Possible negative treatment |
| --- | --- | --- | --- |
| F01 | Shri Kant Sharma | 26 (5 / 21) | 3 |
| F01 | Parashotam Dass | 14 (2 / 12) | 0 |
| F01 | Balkrishna Ram | 17 (1 / 16) | 0 |
| F02 | Dharamvir Singh | 705 (10 / 695) | 0 |
| F02 | Rajbir Singh | 309 (7 / 302) | 0 |
| F02 | Sukhvinder Singh | 97 (2 / 95) | 1 |
| F03 | S.N. Mukherjee | 33 (13 / 20) | 3 |
| F03 | Ranjit Thakur | 52 (18 / 34) | 0 |
| F04 | Som Datt Datta | 13 (7 / 6) | 0 |
| F04 | Jasbir Singh | 16 (2 / 14) | 0 |
| F04 | Joginder Singh | 34 (0 / 34) | 0 |
| F05 | V.N. Singh | 6 (4 / 2) | 0 |
| F05 | Rajvir Singh | 4 (2 / 2) | 0 |
| F06 | Vishav Priya Singh | 10 (2 / 8) | 0 |
| F07 | Ram Sarup | 13 (7 / 6) | 0 |
| F07 | Prithi Pal Singh | 30 (14 / 16) | 0 |
| F08 | Naga People's Movement | 4 (4 / 0) | 0 |
| F08 | Extra Judicial Execution | 1 (1 / 0) | 0 |
| F09 | Babita Puniya | 14 (4 / 10) | 0 |
| F09 | Nitisha | 13 (6 / 7) | 0 |
| F10 | D.S. Nakara | 49 (10 / 39) | 0 |
| F10 | Indian Ex-Servicemen Movement | 0 | 0 |
| F10 | S.P.S. Vains | 5 (2 / 3) | 1 |

Full output with document identifiers: `TREATMENT_SCAN.json`.

### I read all eight flagged documents

| Flagged | What the passage is | Verdict |
| --- | --- | --- |
| Balkrishna Ram, on Shri Kant Sharma | "cannot overrule" a Constitution Bench; goes on to doubt | Real negative treatment. Cue type wrong: flagged as "overruled" |
| Parashotam Dass, on Shri Kant Sharma | "does not lay down the correct law" | Real |
| A 2017 Jammu and Kashmir High Court judgment | A **submission** that Shri Kant Sharma was pending before a larger bench | Lead, not a treatment |
| Parashotam Dass, on S.N. Mukherjee | S.N. Mukherjee is listed as one of the cases Shri Kant Sharma conflicts with | False: it is followed |
| Two Delhi High Court judgments, on S.N. Mukherjee | "the decision of the larger Bench in S.N. Mukherjee ... holds the field" | False: approval |
| A 2020 Delhi High Court judgment, on Sukhvinder Singh | A submission that medical board opinions have been "overruled" | False: different object |
| A 2010 Delhi High Court judgment, on S.P.S. Vains | "nor did it overrule the same", about another case | False |

**Reading of the result, limited to this scan.**

- Two of eight flagged documents carried a real negative treatment of the anchor. Both were already known. The scan found both known ones.
- Five were false and one was a submission. A cue near a name cannot tell approval from disapproval, nor the Court from counsel. Every candidate needs reading.
- No new negative treatment was found for any of the ten families. **This is not evidence that none exists.** The window is 250 characters, names vary, and the corpus does not hold every later decision.
- "Indian Ex-Servicemen Movement" matched nothing although the register lists the case as held. The printed party name differs from the popular name. Name matching will miss cases; resolution by citation is needed.
- Common names collide. "Joginder Singh" and "Jasbir Singh" match many unrelated cases; the 34 High Court hits for Joginder Singh are not 34 citations of the 1970 decision.
- Dharamvir Singh is named in 695 held High Court judgments. A change in that line, such as NC Isaac in 2026, touches a large share of the corpus. Family F02 should go next.

Gap G-6 of the pilot (no survey of High Court application) is now partly answered: 12 held High Court judgments name Parashotam Dass and 16 name Balkrishna Ram. They have not been read.

## Method for each family

Each step names who does it. The method is in `AI_ASSISTED_LEGAL_VALIDATION_METHODOLOGY.md`.

| Step | Work | Done by |
| --- | --- | --- |
| 1 | Fix the legal question and its sub-questions in one page | Legal adviser, drafted by AI |
| 2 | List anchor judgments and provisions; confirm each is held, by hash | Deterministic |
| 3 | Find citing judgments by citation and name; list treatment candidates | Deterministic |
| 4 | Two blind extractions of each anchor: quote, speaker, proposition | Two AI extractors, different prompts and, where possible, different vendors |
| 5 | Verify every quote; check role against kind; diff the two extractions | Deterministic |
| 6 | Adversarial review against the text, hunting omissions and overstatement | Independent AI reviewer |
| 7 | Read every treatment candidate; record real ones with their span | AI proposes, legal adviser confirms |
| 8 | Decide: holding or remark; scope of each disapproval; which bench prevails; dates of effect | **Legal adviser only** |
| 9 | Write dated questions with expected answers, before running the engine | Legal adviser; held outside the developer repository |
| 10 | Run the engine; compare; log every correction | Deterministic |

## What to measure, per family

- Quotes failing verification.
- Items where the two extractions differ in speaker; and how the adviser resolved each.
- Material passages found only by the reviewer, and only by the adviser. This is the omission rate that matters.
- Propositions the adviser reworded because the paraphrase outran the quote.
- Treatment candidates read, and how many were real.
- Adviser minutes per judgment. This sets the cost of going to a hundred.
- Engine answers that matched the adviser's dated answers, and each mismatch explained.

## Exit test for the ten-family pilot

Go on to a hundred only if all hold:

1. No quote failure reached the adviser.
2. The adviser found no more than one material omission per family that both the extractors and the reviewer missed. If more, the method does not yet find what matters.
3. Adviser time per judgment is known and affordable.
4. Every mismatch between engine and adviser was traced to a recorded cause.

## Blocker

Steps 1, 8 and 9 need a named legal adviser. None is appointed. Until then, steps 2 to 7 and 10 can run for all ten families, and everything produced stays a research candidate.
