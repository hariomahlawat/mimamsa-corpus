# Fresh sealed long-narrative set L, frozen 23 December 2026 (hashes only)

**Purpose (owner item 6).** One registered test of whether full narratives help: N1 (input up to 4,000 characters) against the same narratives trimmed to the old 1,000-character limit, and later N2 (question sentences get their own query and places). Not shared with Opus.

**How it was written.** By a separate AI agent, using only the document-text route; no search or ask routes; no other sets or keys; scratch work deleted. AI-authored. Fable's checker re-run is self-audit, not independent legal verification. The agent could check overlap with dev scenarios only against their opening lines.

**Contents.**
- 16 problems, L01–L16, each with 3 questions. Length 1,936–3,631 characters, median 2,496.
- 162 issues; 217 keyed provisions (AA 60, REGS 58, AR 57, ER 26, AFT 16); 18 not_held entries.

| Issue position | Issues |
| --- | --- |
| First half of the narrative | 59 |
| Second half | 61 |
| Closing questions | 42 |

**Files.**

| File | sha256 |
| --- | --- |
| FRESH_PROBLEMS_L.json | 6da550b92fab1510f3df5510a9b0222be7bdce47085a5c9f3a93f7fb468184c3 |
| FRESH_PROBLEMS_L_key.json | ed0245082cdb1c5d0fbc04257259a12fc0be2da2a61696f6cc0d0c79f6f506e9 |
| FRESH_PROBLEMS_L_position.json | 5d480d15b171e0962b085e3903a5470daa1bd1ccc565e77f0a0db25d46eb532a |
| check_fresh_l.py | ab0f77a6d4e9195bdda7f9c1af54e0a28bbb3de44674ba5cedb1599f6c22e59a |

Fable re-check: checksums OK; checker PASS.

## Run registration (before any L run)

**Arms, each asked once, same binary and settings except as stated:**
- **T (trimmed):** the base build with the 1,000-character limit. Each narrative is fitted by the hp_ask2 rule: questions kept whole, facts trimmed at a sentence end.
- **N1 (full):** the same build with QuestionMax 4,000 and the full narrative.
- **N2:** registered by Opus, run only after N1's result.

**Measures.** Keyed AA/AR/AFT reach @6, @10 and @all, overall and by issue position; BURDEN v1; latency; a blind pairwise judgement of N1 against T over all checklist items.

**Pass rule for N1.**
1. No transport errors; every full narrative accepted.
2. Reach @all for second-half issues not lower than T, and total reach @all not lower than T.
3. Judged: gains at least losses; misleading not higher.
4. Median latency no more than double T's.

A narrow failure goes to the owner. L is consumed after T, N1 and N2.

## Run and mechanical result, 23 December (judgement pending)

**Servers (Opus):** CAND-3 + IL3 on bin-A3y (a-arms 9ddf0ffb), T with QuestionMax 1000 and N1 with QuestionMax 4000. Opus sent no requests and did not read the logs. C5 settings were used, not +XRb, because XRb has passed dev only.

**Scripts:** l_ask.py bd86ec1b… (frozen before any reply); l_reach.py (w_reach with the position file).

| Run | Replies | Errors | Median input | Median latency (client) | Hash |
| --- | --- | --- | --- | --- | --- |
| T (trimmed) | 16/16 | 0 | 854 characters | 1,915 ms | l_T.json 430ab4ea… |
| N1 (full) | 16/16 | 0 | 2,496 characters | 2,626 ms | l_N1.json f6ed96b8… |

In T the trimmed input keeps a median of about 38% of the facts.

**Keyed reach (103 creditable issue items; AA/AR/AFT):**

| Measure | T | N1 | Change |
| --- | --- | --- | --- |
| ALL @6 | 20 | 18 | −2 |
| ALL @10 | 30 | 24 | −6 |
| ALL @all | 35 | 26 | **−9** |
| First-half issues @all (34) | 16 | 10 | −6 |
| Second-half issues @all (43) | 12 | 7 | **−5** |
| Closing-question issues @all (26) | 7 | 9 | +2 |

- Keyed provisions lost from the first six: 3 (two on L01, one on L08). From the first ten: 4.
- Shown text: median 12 items in both; median 6,706 characters (T) against 7,894 (N1).

**Mechanical reading against the registered rule.**
- Rule 1 (every full narrative accepted, no errors): met.
- Rule 2 (second-half and total reach @all not lower than T): **not met** (−5 and −9).
- Rule 4 (median latency no more than double): met (1.37×).
- Rule 3 awaits the two blind judges.

**N1 therefore fails on L by reach, whatever the judges find.** Accepting the full narrative stops the silent cut, but the whole narrative used as one verbatim search dilutes retrieval, including for facts the trimmed version never contained. This is the same dilution found for s.25 and r.205 on dev.

## Blind judgement and verdict, 23 December

Two blind judges (AI judgement, not legal review) read the full result lists for all 162 checklist items, 8 problems each, sides randomised.

| Judged measure | T (trimmed) | N1 (full) |
| --- | --- | --- |
| Items identifiable from the whole list | 34 | 37 |
| Items identifiable from the first six | 27 | 30 |
| First-half items (59) | 14 | 13 |
| Second-half items (61) | 13 | 15 |
| Closing-question items (42) | 7 | 9 |
| Items with a misleading passage | 1 | 1 |
| Irrelevant passages | 128/186 (69%) | 131/194 (68%) |

Item changes: 9 gained, 6 lost.

**The two measures disagree.** On the same 103 creditable items, keyed-provision reach falls from 35 to 26, while the judges find 28 identifiable with T and 30 with N1. Reach counts whether the keyed provision is shown; the judges count whether the point can be made out from any text shown. The full narrative displaces several keyed provisions but brings other passages from which judges could identify the point. Neither measure is discarded.

**Verdict against the registered rule.**

| Rule | Result |
| --- | --- |
| 1. Every full narrative accepted, no errors | Met |
| 2. Second-half and total reach @all not lower than T | **Not met** (−5, −9) |
| 3. Judged gains at least losses; misleading not higher | Met (+9/−6; 1 against 1) |
| 4. Median latency no more than double | Met (1.37×) |

**N1 FAILS on set L** under the registered rule. The gate is not relaxed. The failure is not a narrow one on reach, and the judged result is roughly neutral, so the honest reading is: **accepting full narratives removes the silent cut but does not by itself improve the research result, and it displaces some keyed provisions.**

**What this means for the product (for the owner).**
- The silent cut in the question box is a defect in its own right: an officer cannot tell that text was dropped. A visible counter and an explicit refusal are worth having whatever the limit.
- Raising the limit should not be adopted as an improvement on this evidence.
- The retrieval side needs N2 or similar: closing questions given their own searches, and the narrative kept as context, not as one long verbatim query.

**L is not yet consumed:** the registration allowed T, N1 and N2. N2 may be run once on L against these same T and N1 results. No other use.

## N2 run registration (before any N2 reply on L), 23 December

**N2 (Opus):** CAND-3 + IL3 as for T and N1, question limit 4,000, and for inputs over 1,000 characters the question sentences get their own searches. bin-A4a, a-arms 94d7a04c. Dev identity against C7: 104/104 (no dev input exceeds 1,000 characters).

**Run:** l_ask.py mode F (unchanged, bd86ec1b…), once, output l_N2.json.

**Pass rule: the same four rules as N1, against the same T result.** Reach @all for second-half issues and in total not lower than T; judged gains at least losses and misleading not higher (blind pairwise N2 against T, fresh judges); no errors; median latency no more than double T's. Latency caution recorded in advance: T was timed under a lighter machine load, so if rule 4 alone decides the verdict, latency is re-timed against a control under equal load before any verdict. N1's results are reported alongside. L is consumed by this run.

## N2 result and verdict, 23 December

**Run.** l_N2.json fd68473e…, 16/16, 0 errors, median input 2,496 characters, median client latency 5,115 ms (the machine was under other load; T was 1,915 ms under lighter load).

**Keyed reach (103 creditable items):**

| Measure | T (trimmed) | N1 (full) | N2 (full, question searches) |
| --- | --- | --- | --- |
| ALL @6 | 20 | 18 | 16 |
| ALL @10 | 30 | 24 | 31 |
| ALL @all | 35 | 26 | 32 |
| First-half issues @all | 16 | 10 | 11 |
| Second-half issues @all | 12 | 7 | 11 |
| Closing-question issues @all | 7 | 9 | 10 |

**Blind judgement, N2 against T** (two fresh judges, all 162 items; AI judgement, not legal review):

| Judged measure | T | N2 |
| --- | --- | --- |
| Items identifiable from the whole list | 33 | 38 |
| From the first six | 26 | 23 |
| First-half / second-half / question items | 14 / 13 / 6 | 14 / 13 / 11 |
| Items with a misleading passage | 1 | **3** |
| Irrelevant passages | 127/186 | 125/192 |

Item changes: 13 gained, 8 lost. These judges found T at 33 where the earlier pair found 34; that one-item difference is judge variation.

**Verdict against the registered rule.**

| Rule | Result |
| --- | --- |
| 1. Accepted, no errors | Met |
| 2. Second-half and total reach @all not lower than T | **Not met** (−1, −3) |
| 3. Judged gains at least losses; misleading not higher | **Not met**: gains 13 against losses 8, but misleading 3 against 1 |
| 4. Median latency no more than double | Not met as timed (2.67×), under unequal load; not relied on |

**N2 FAILS on set L and is not adopted. Set L is consumed.**

**What was learned.** Searching the closing questions separately is the useful part: question items rise from 6 or 7 to 10 or 11 on both measures. The cost is displacement of first-half provisions, fewer points within the first six, and two more misleading flags. A design that keeps the trimmed search untouched and only appends question searches is the natural next step; its additions would fall under RB1 and it would need a new sealed long-narrative set.
