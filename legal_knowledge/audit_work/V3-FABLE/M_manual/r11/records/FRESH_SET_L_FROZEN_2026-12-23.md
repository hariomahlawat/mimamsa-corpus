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
