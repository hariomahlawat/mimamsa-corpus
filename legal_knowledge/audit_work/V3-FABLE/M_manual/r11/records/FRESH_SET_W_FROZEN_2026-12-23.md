# Fresh sealed set W, frozen 23 December 2026 (hashes only)

**Purpose:** the single registered evaluation of approach A (implicit legal relationships), approach B (everyday-to-legal vocabulary) and A+B, under TWO_APPROACHES_EVAL_PLAN_2026-12-23.md. W is not shared with Opus.

**How it was written:**
- By a separate AI agent, using only the document-text route.
- No search or ask routes; no other sets, keys or holdback folders.
- The dev scenarios were avoided. The agent's scratch work was deleted.
- **Status:** AI-authored. Fable's checker re-run is self-audit, not independent legal verification.

**Contents:**
- 30 problems, W01–W30, each 550–749 characters.
- Ten subject areas, at most 4 problems each.
- Every problem has at least 2 implicit issues and at least 1 everyday-wording issue.

**Issues:** 181 in total.

| By dimension | Issues |
| --- | --- |
| PROCEDURES | 36 |
| PROVISIONS | 34 |
| COURSES | 31 |
| FACTS | 30 |
| EXCEPTIONS | 28 |
| AUTHORITIES | 22 |

| By route | Issues | Creditable (an AA/AR/AFT provision is keyed) |
| --- | --- | --- |
| Implicit | 133 | 99 |
| Everyday | 45 | 32 |
| Explicit | 3 | 3 |

**Provisions:** 221 in total.

| Source | Provisions |
| --- | --- |
| AA | 89 |
| REGS | 46 |
| AR | 44 |
| AFT | 24 |
| ER | 18 |

- **9** not_held entries.
- **Fable re-check:** checksums OK. Checker PASS, 0 errors, 0 anchors missing.

**Files:**

| File | sha256 |
| --- | --- |
| FRESH_PROBLEMS_W.json | 6313880a1717ed997007592d5aba2da5b675da625b118d26cec2758a44aa7207 |
| FRESH_PROBLEMS_W_key.json | bd139b7745fb10ecc1ba0370d926a03641872b4d407c0e602b7137d8c0b51ec0 |
| FRESH_PROBLEMS_W_routes.json | d5ccfaadde02794371949f2b476e73d5e390bdd652671e0f5f343ab21a93c89c |
| check_fresh_w.py | bacfe2b38c0f063097f846638bf157e50d2311522ebc593ed5b9a08f09de39cb |

**Scripts:**
- w_ask.py, 6ab89f9a…
- w_reach.py, 3dab8337…: DEV-REACH crediting plus per-route counts, smoke-tested on empty runs.

**Thresholds, resolved from the registered plan:**

| | Rule | Threshold |
| --- | --- | --- |
| Approach A | implicit @all gain ≥ 10% of 99 | **≥ 10** |
| Approach B | everyday @all gain ≥ 10% of 32 | **≥ 4** |

The other pass rules are as registered. REGS and ER issues cannot be credited by reach and are covered by the judged tail.

**W is consumed** after one run of CTL, A, B and A+B.
