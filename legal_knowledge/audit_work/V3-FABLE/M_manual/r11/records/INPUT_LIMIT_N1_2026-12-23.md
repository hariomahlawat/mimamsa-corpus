# Input limit (owner item 6): N1 identity check, 23 December 2026

**Finding (Opus, INPUT_LIMIT_FINDINGS.md).** Operational users hit the limit. The question box cuts pasted text at 1,000 characters without warning, and the API and agent refuse anything longer. This holds in RC-3, release/r1.1 and main. Separately, the meaning query uses only the opening 128 tokens, and clause places follow sentence order, so closing questions get the fewest.

**N1.** A QuestionMax setting (up to 4,000 characters, a visible counter, no silent cut, Ask disabled while over the limit). The default of 1,000 is unchanged. It is behind a flag.

**Identity for inputs of 1,000 characters or fewer:**

| Check | Result |
| --- | --- |
| Dev (Opus), N1 against C5 | 104/104 identical on evidence, disclosures and notes |
| K/Q re-used set (Fable, asked once; kq_N1.json 724b0524…, 40/40, 0 errors) | The CAND-3 list (kq_V2) is an identical prefix on 40/40, notes included. The only extra items are IL3's appended rules (52 items on 29 questions), because N1 was served on the CAND-3 + IL3 base. |

**Verdict.** N1 changes nothing for questions within the old limit. **It is not yet tested on long narratives.**

**Next.**
- A sealed long-narrative set L is being written: 16 problems of 1,800–3,800 characters, with keyed points tied to the second half of the narrative and to the closing questions.
- It will measure N1 against the same narratives trimmed to 1,000 characters (the hp_ask2 rule), and later N2, which gives the question sentences their own query and places.
