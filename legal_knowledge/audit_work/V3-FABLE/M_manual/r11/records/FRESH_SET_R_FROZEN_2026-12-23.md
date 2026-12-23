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
