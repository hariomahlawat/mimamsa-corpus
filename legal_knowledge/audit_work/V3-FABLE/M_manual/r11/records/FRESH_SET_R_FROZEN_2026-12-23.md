# Fresh sealed reach set R, frozen 23 December 2026 (hashes only)

**Purpose:** the one-shot sealed check for reach lanes (remedy, implementing rule, sibling routes) that pass on dev under DEV-REACH v1. It runs once per frozen design and is not shared with Opus.

**Authorship:**
- Written by a separate AI agent, after the reach lanes were proposed but before any lane existed beyond RL2's dev run. The author never saw lane outputs.
- Source text was read only through the document-text route. The search and ask routes were never called.
- The author opened no earlier set, key or holdback folder, and avoided the 40 dev scenarios.
- **AI-authored.** Fable's re-run of the checker is self-audit, not independent legal verification.

**Contents:**
- 24 problems, R01–R24. Each is at most 830 characters of facts plus questions; the checker enforces 950 because the app's limit is 1000.
- 137 issues:

| Dimension | Issues |
| --- | --- |
| COURSES | 30 |
| EXCEPTIONS | 29 |
| PROCEDURES | 27 |
| AUTHORITIES | 25 |
| FACTS | 25 |
| PROVISIONS | 1 |

- 177 keyed provisions:

| Source | Provisions |
| --- | --- |
| AA | 54 |
| AR | 49 |
| REGS | 33 |
| AFT | 29 |
| ER 2008 | 12 |

- 10 problems use AFT Act provisions. There are 13 not_held entries, including the 2023 Entitlement Rules.
- **Fable re-check:** checksums OK. Checker PASS: 177 of 177 anchors found on their cited pages, 0 errors.

**Known limit:** OCR of the ER 2008 text does not show clear rule numbers, so some ER refs name the heading instead.

| File | sha256 |
| --- | --- |
| FRESH_PROBLEMS_R.json | f9fe73d5a0c26eff4ac3823ca9181839044b9a7701c000f37dc48965ea284525 |
| FRESH_PROBLEMS_R_key.json | 8076aa56ded1f33ae6b218d467b1a795dc5fa4770d44bfc2f7edbb893e6c81cb |
| check_fresh_r.py | 1a4274e2fedcf71d33ffaed403047dfb842e8a66eb100727463ad85dd9a779e1 |

## Run registration: RL2b (23 December, before any R run)

**Arms, one run each, on the same binary (bin-A3l), served by Opus one after the other. Logs go unread to holdback8/logs.**
- frozen RL2b: CAND-2 + LaneAppend=1 + remedy table 8a185f59;
- the CAND-2 control: the same binary with the lane off.

**Scripts, frozen:**
- r_ask.py (5a1742de…)
- r_reach.py (a416b4ce…): DEV-REACH v1.1 crediting applied to the R key. 111 of 137 issues carry creditable AA, AR or AFT provisions; issues keyed only to REGS or ER are uncreditable and are reported separately.

**Pass rule:**
1. **No displacement.** The control list must be an identical prefix of the RL2b list for every item, with zero keyed losses at @6 and @10. Any transport error invalidates the run.
2. **Target.** EXCEPTIONS+COURSES at @all must rise by at least 2 issues. This is a smaller set than dev; R has 49 creditable issues in those dimensions.
3. **Judged tail (reported).** A blind pairwise judgement of places 7 onwards, as on dev. RL2b judged losses must be no more than its gains, and its misleading count must not be higher than the control's.

Results will be reported as aggregates only.

## Result (23 December): frozen RL2b **PASSES** sealed set R. R is now consumed.

**Runs.** Each was asked once on bin-A3l via r_ask.py, with 0 errors. Logs are unread in holdback8/logs.

| Run | File | sha |
| --- | --- | --- |
| RL2b | r_RL2b.json | 383fd3d2… |
| Control | r_CTL.json | f1041b5f… |

**Results against the pass rule:**

| Gate | Requirement | Result |
| --- | --- | --- |
| 1. No displacement | The control list is an identical prefix, with zero keyed losses | **Pass.** Identical prefix on 24 of 24; keyed losses @6 and @10 are zero. |
| 2. Target | EXCEPTIONS+COURSES @all up by 2 or more | **Pass.** It rose 5 → 9 (+4), all of it in COURSES; EXCEPTIONS stayed at 9 → 9. |
| 3. Judged tail | Gains at least losses, and misleading no higher | **Pass.** See below. |

- **Gate 2 detail.** Also at @all: AUTHORITIES rose by 2, keyed provisions went from 18 to 22, and all items went from 35 to 41.
- **Gate 3 detail.** The judging was blind, pairwise and AI-performed, across 21 problems and 120 items. Gains: 6 (R13 ×3, R17, R08, R18). Losses: 0. Identifiable: 31 → 37. Misleading: 0 against 0.

**Caveat on specificity.** RL2b appended the same pair, AA s.164 and AFT s.15, on 21 of 24 problems. That is because nearly every reply shows some court-martial unit. The gain is real, but the lane works as a near-constant "remedies" appendix rather than a targeted one. A more specific trigger would be its own later registration.

**Status.** RL2b qualifies as a reach addition to CAND-2. Together they would make CAND-3 (CAND-2 + RL2b), for Codex acceptance consideration. Signing and release remain on HOLD.
