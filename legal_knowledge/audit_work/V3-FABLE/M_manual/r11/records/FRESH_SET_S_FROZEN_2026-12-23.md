# Fresh sealed procedures set S, frozen 23 December 2026 (hashes only)

**Purpose:** the single sealed check for the implementing-rule lane (IL3), which passed on dev. Not shared with Opus.

**How it was written:**
- By a separate AI agent, using only the document-text route.
- No search or ask routes, no other sets, keys or holdback folders.
- The 40 dev scenarios were avoided.
- The agent's scratch copies were deleted after hand-over.
- **Status:** AI-authored. Fable's re-run of the checker is self-audit, not independent legal verification.

**Contents:**
- 24 problems, S01–S24, each at most 950 characters.
  - 12 turn on Army Rules procedure under an Army Act power.
  - 6 turn on exceptions and limits.
  - 6 turn on courses of action and the competent authority.
- 143 issues:

| Dimension | Issues |
| --- | --- |
| EXCEPTIONS | 27 |
| COURSES | 26 |
| PROCEDURES | 26 |
| FACTS | 25 |
| AUTHORITIES | 24 |
| PROVISIONS | 15 |

- 188 keyed provisions:

| Source | Provisions |
| --- | --- |
| AA | 99 |
| AR | 75 |
| AFT | 8 |
| ER | 6 |

- 5 not_held entries.
- Fable re-check: checksums OK. Checker PASS, 188/188 anchors, 0 errors.

**Files:**

| File | sha256 |
| --- | --- |
| FRESH_PROBLEMS_S.json | 1f319b77433af652491b5924871eace4e790dd1cb68826573cc5584faa6d4e50 |
| FRESH_PROBLEMS_S_key.json | 65b0a140b30f2f06d3fbb87612c61f5ab2a65b20d2c4eaee67d01183e28fe853 |
| check_fresh_s.py | 9c2aa1a7919cf0eb00bf8d45cac3e9c341d3eddcdf109c06a4d819f6ce1bb731 |

## Run registration: IL3 (before any S run)

**Arms:** one run each on the same binary, served by Opus one at a time. Logs go unread to holdback9/logs.
- Frozen IL3: CAND-2 + LaneAppend=1 + IL table v1 796defbf, with no remedy table.
- CAND-2 control: lane off.

**Scripts:**
- s_ask.py (eba4d5bc…)
- s_reach.py (41ac7ff5…): the r_reach crediting applied to the S key. 138 of 143 issues are creditable.

**Pass rule:**
1. **No displacement.** The control is an identical prefix on every item, with zero keyed losses at @6 and @10. Transport errors invalidate the run.
2. **Target.** PROCEDURES+PROVISIONS at @all must rise by at least 2. S has 40 creditable issues in those dimensions.
3. **Judged tail.** Blind and pairwise, as for R. Gains must be at least losses, and misleading must not be higher.

Results are reported as aggregates only.

## Result (23 December): IL3 on sealed set S is a **NARROW FAIL** at gate 3. S is consumed.

**Runs.** Each was asked once on bin-A3l, with 0 errors. Logs are unread.

| Run | File | sha |
| --- | --- | --- |
| IL3 | s_IL3.json | 700de6db… |
| Control | s_CTL.json | 2f442075… |

**Results against the pass rule:**

| Gate | Requirement | Result |
| --- | --- | --- |
| 1. No displacement | Control is an identical prefix, zero keyed losses | **Pass.** Identical prefix on 24/24; 0 keyed losses at @6 and @10. |
| 2. Target | PROCEDURES+PROVISIONS @all up by 2 or more | **Pass.** +5 |
| 3. Judged tail | Gains at least losses, and misleading no higher | **Fail.** Gains and losses pass at +5/−0, but misleading is IL3 1 against control 0. |

- **Gate 2 detail:** PROCEDURES 12→17, PROVISIONS 7→7, EXCEPTIONS 9→12. Keyed @all 35→42. Lane items appear on 18 of 24 problems.
- **Gate 3 detail:** the judging was blind, pairwise and AI-performed, across 18 problems and 106 items. Identifiable items rose 50→55.

**The flag.** One item: appended AR r.197A on a problem keyed to the s.70 bar. The rule is verbatim and correct (Fable self-audit). It is still a fail under the registered rule.

**Status:** referred to the owner as PD-IL3-01. Nothing has been relaxed or re-judged.
