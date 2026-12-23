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
