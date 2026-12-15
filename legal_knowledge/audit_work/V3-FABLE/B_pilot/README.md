# Workstream B: end-to-end legal knowledge pilot

**Status:** research candidate. Not legal advice, not validated law, no AUTH-LEDGER effect. Nothing here has been reviewed by a legal adviser.

## The issue

Can a High Court entertain a writ petition under Article 226 or 227 of the Constitution against an order of the Armed Forces Tribunal?

It was chosen because the answer changed twice in eight years, so every hard problem in the brief appears in one small family:

| Date | Decision | Bench | Effect |
| --- | --- | --- | --- |
| 11 March 2015 | Union of India v. Major General Shri Kant Sharma, 2015 INSC 206 | 2 | High Courts should not entertain Article 226 petitions where the appeal under sections 30 and 31 is available |
| 9 January 2020 | Balkrishna Ram v. Union of India, 2020 INSC 26 | 2 | Doubts directions (iii) and (iv) of Shri Kant Sharma; cannot overrule it |
| 21 March 2023 | Union of India v. Parashotam Dass, 2023 INSC 265 (per corpus metadata) | 3 | Shri Kant Sharma "does not lay down the correct law"; no per se restriction under Article 226 |

L. Chandra Kumar (7 judges, 1997) and Rojer Mathew (5 judges, 2019) matter to the answer but are **not held** in the corpus. They are known only through passages quoted in Parashotam Dass.

## What was built

| File | What it is |
| --- | --- |
| `span_anchors.json`, `resolve_spans.py` | 57 evidence spans. Each resolves to document, text hash, page, line range, character offsets and a verbatim quote with its own hash. `--verify` rechecks every quote against the text |
| `evidence/knowledge.json` | 7 sources, 30 propositions, 5 treatments, 6 recorded gaps, 4 open review points, 13 pilot questions |
| `evidence/knowledge_log.jsonl` | Append-only log of what the system knew and when (ingest, correct, withdraw) |
| `engine.py` | Deterministic answerer. No model call. Named rules R0 to R12; every answer carries its rule trace and a hash |
| `run_pilot.py` → `PILOT_ANSWERS.md` | The demonstrator output |
| `test_pilot.py` | 22 tests, all passing: `python -I test_pilot.py` |

To run: fetch the five texts (`tools/fetch_text_readonly.py`), then `python -I resolve_spans.py --text-dir <folder>` and `python -I run_pilot.py`.

## What the demonstrator shows

**The answer depends on two dates.** `answer(sub_issue, as_of, known_as_of)` separates the date the law is applied to from the date of the system's knowledge.

| Question | Answer |
| --- | --- |
| Article 226, June 2016 | `RESTRICTED`, flagged: contrary larger bench known only second-hand; later treatment known |
| Article 226, June 2021 | `CONTESTED`: two coordinate benches disagree; the engine does not pick one |
| Article 226, June 2024 | `PRESERVED` |
| Article 226, June 2016, asked of the system as it stood before it ingested Parashotam Dass | `RESTRICTED` with no later-treatment flag: the old answer is reproducible |
| Article 227, June 2016 | `RESTRICTED` |
| Article 227, June 2024 | `UNSETTLED`: see the real corrections below |
| A date after the latest held decision | Answer plus `BEYOND_KNOWLEDGE_FRONTIER` |
| A date before the Tribunal existed | `NOT_APPLICABLE` |

**Who is speaking matters.** Every span has a role, and only the Court's own reasoning, conclusion or order can support a proposition treated as authority. Four real traps in these texts:

- Parashotam Dass para 11, "High Courts have been reluctant": a party's submission.
- Parashotam Dass para 13, "complete bar": counsel's description of Shri Kant Sharma.
- The Shri Kant Sharma headnote says "bar"; the judgment body at para 34(i) says the jurisdiction cannot be curtailed.
- Balkrishna Ram para 10 prints "even against the orders of the High Court" where the Tribunal is plainly meant. The reporter's headnote has it right. The text is kept; the proposition extracted from it is withdrawn.

With role enforcement switched off (`enforce_roles=False`) the June 2016 answer wrongly gains a "bar" from the headnote. That ablation is a test.

**Second-hand authority stays second-hand.** Rojer Mathew para 215 and L. Chandra Kumar para 79 are recorded as `QUOTED`, located in the judgment that quotes them, and never counted as operative. They raise a flag instead.

**Nothing is deleted.** Corrected and withdrawn propositions stay in the log with reasons. A later decision displaces an earlier one only from its own date.

## Real corrections, not staged ones

Log entries 1 to 6 are **seeded** errors on a simulated clock, there to exercise the correction path. Entries 7 to 10 are real: faults in my own work, found by independent readers and confirmed against the text.

**Entry 7.** My extraction of Shri Kant Sharma missed para 20: "there is a constitutional bar not only under Article 136(2) but also under Article 227(4)". A blind extraction trial reported it. Until then the engine answered the Article 227 question `ABSTAIN` (no authority found). That was wrong: there was authority, and I had not recorded it.

**Entries 8 to 10.** An adversarial reviewer then found more:

- S.N. Mukherjee, a Constitution Bench, says in its own voice that Article 227(4) denies the High Courts superintendence over armed forces courts and tribunals. I had not captured it.
- L. Chandra Kumar para 91 on Article 227 is quoted in Balkrishna Ram. I had said L. Chandra Kumar was known only through Parashotam Dass.
- My proposition P-PD-3 said "the High Court does not re-appreciate evidence as a second appeal". The cited passage does not state that rule. It is now reworded.
- I had marked section 14 of the Act as preserving High Court power. That was my inference, not the section's words. It is now neutral.

The Article 227 answer for 2024 is `UNSETTLED`. The held texts conflict: S.N. Mukherjee and Shri Kant Sharma para 20 state the Article 227(4) denial; Rojer Mathew para 215, known only through quotation, confines it to administrative supervision; Parashotam Dass decides only Article 226 and calls Article 227 "somewhat distinct". That is a question for a legal adviser, and the engine says so instead of choosing. Each earlier answer stays reproducible by `known_as_of`.

Three lessons:

- **Omission is the error no deterministic check catches.** Quote verification, role checks and hashes all passed while the knowledge base was incomplete.
- **A paraphrase can outrun its quote.** P-PD-3 had an exact quote, a correct role and a wrong statement.
- **A second reader is useful for finding faults, not for confirming correctness.** Its agreement elsewhere proves nothing.

The full review and what remains open: `../C_validation/ADVERSARIAL_REVIEW.md`. Open points are also in `evidence/knowledge.json` under `review_open_points`.

## Limits

- One issue, three judgments read in full, by one author. No legal adviser has checked any proposition.
- Role labels were assigned by me by reading. The extraction trials agree with them, but the trial models are from the same family as the author.
- Bench strength precedence is a rule of thumb here. Real precedent weight also turns on ratio against passing remark, which this pilot records only as a note.
- Whether a declaration that a decision "does not lay down the correct law" affects acts done before it is not modelled. The engine flags it.
- Not held: L. Chandra Kumar, Rojer Mathew. Not read: the 12 held High Court judgments that name Parashotam Dass (counted by `../C_validation/treatment_scan.py`). No Supreme Court treatment of Parashotam Dass after March 2023 was found; that is not proof there is none.
- The neutral citation of Parashotam Dass is 2023 INSC 265 in corpus metadata and 264 in some secondary sources. Open.
- Paragraph numbers differ between renditions: Balkrishna Ram quotes Shri Kant Sharma's summary as "para 36"; the Supreme Court Reports number it 34. Locators here use the held rendition's page and line.
