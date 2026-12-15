# Disclosure and evaluation-integrity register (current)

**As of 15 Dec 2026.** This is the **only** active register for disclosure concerns. It holds unresolved concerns in
five categories: copyright, personal data, credentials, restricted material and protected evaluation integrity.
Historical findings and the basis for closing them are in
[`DISCLOSURE_ASSURANCE_RECORD.md`](DISCLOSURE_ASSURANCE_RECORD.md). The repository being public, and the project's use
of publicly available legal sources, are both intentional owner policy. Neither is a risk item.

## 1. Open concerns

| Id | Category | Concern | Current control | Decision or action needed |
| --- | --- | --- | --- | --- |
| R-1 | Copyright; restricted material | **Manual of Military Law wording.** The current tree has been remediated (`f848806c`; custody-pilot files moved to the private store). Two exposures remain:<br>(a) manual-derived paraphrase is still in Git **history**, up to `e9c5777f`, with earlier copies of the 14 remediated files;<br>(b) C4 round 2 left **941 occurrences** in tracked files without an exact public witness (707 + 39 + further items unresolved; 1 confirmed manual-derived; 0 restricted). The manual's edition, authenticity and permitted reuse are unverified; all eight originals are `UNVERIFIED_MANUAL` / `USER_SUPPLIED` | Publication is locator-only. Manual text is kept in the private store only. A commit-time check fails on runs of 40 or more words, and release gate 5 applies the same rule. Additive remediation only | **Owner:** (1) whether to leave history as it is (recommended) or approve a rewrite, which is destructive and owner-reserved; (2) direct a provenance review of the unresolved occurrences in tracked files, with remediation by additive commits |
| R-2 | Personal data | The owner's personal email address is the crawler `contact_email` in `config/sources.yaml`. Copies also exist in a C12 snapshot and a C13 proposal | It is the owner's own address, given deliberately as the polite-crawling contact | **Owner:** keep it, or switch to a project alias in R1.1. Editing the current `config/sources.yaml` is non-destructive but changes a file pinned to the RC-3 tags, so it belongs on `release/r1.1`. Snapshots stay unchanged |
| R-3 | Copyright (permitted reuse) | Ten Gazette and India Code instruments (Army Rules amendment S.R.O.s and Act 37 of 1992) were re-acquired from official sources. They are byte-identical to the release copies, but their permitted reuse is not yet established | Held `ON_HOLD`. They are not cited as public witnesses and not redistributed as cleared | **Owner:** confirm the reuse terms for e-Gazette and India Code, then release or keep holding them |
| R-4 | Protected evaluation integrity | The protected R1 holdout and the 50-question golden question set must stay blind | Both are held outside Git (protected custody). They are not tracked and have never been read by the development agents. Holdout procedures run from a fixture path supplied at evaluation time (`app/b1/hybrid/HOLDOUT_PROCEDURE.md`) | **Standing rule:** any future blind holdout is created and kept outside Git. A set that enters Git is a development benchmark from that commit on |

**Credentials:** no open concern. No live credential is tracked; see the record's H-5. Secret values stay outside the
repository under the standing rule.

## 2. Evaluation-set classification

**Owner decision (15 Dec 2026).** Every evaluation set that has been published in this public repository is classed as
a **development benchmark**. It may be used for regression, tuning and comparison. It is **not** a blind holdout, and
no result on it may be reported as blind or held-out performance.

| Set (tracked path, under `legal_knowledge/audit_work/` unless shown) | Former label | Classification |
| --- | --- | --- |
| C11 `holdout/` ground truth A and B, `evaluation/holdout_predictions/` | holdout | **Development benchmark** (C11 judicial-quality, dev) |
| C12 `holdout_v3/` (`GROUND_TRUTH_V3.csv`, coding sheets), `holdout_v3_eval/` | holdout v3 | **Development benchmark** (C12, dev) |
| C13 `C13-A0-EVAL/outputs/holdouts/H-HOLD-C13`, `H-OUT-C13`, `H-REL-C13`; `C13-EVAL/coding/truth/H-*-C13.csv` | C13 holdouts | **Development benchmark** (C13, dev) |
| C13 `C13-A1-OCR/ground_truth/` GT01–GT06 | OCR ground truth | **Development benchmark** (OCR, dev) |
| V3 `V3-FABLE/Q_qualification/2026-12-15/increment3/probes/PROBE_PREFIX_GROUND_TRUTH_v1/v2.jsonl` | probe ground truth | **Development benchmark** (SC-1 probe) |
| `app/contract/fixtures/c16/v2_1/*/golden.json` | test fixtures | Unchanged: contract test fixtures, never holdouts |
| `V3-C3/GOLDEN_SOURCE_REGISTER.*`, `V3-FABLE/A1_coverage/GOLDEN_SOURCE_REGISTER.*` | source register | Unchanged: a register of sources cited by the golden set (222 entries). It holds **no questions or answers** |
| `C13-A0-EVAL/outputs/leakguard/HOLDOUT_SHINGLE_FINGERPRINT.txt`, `inputs/neardup_holdout_vs_spent.csv` | leak guard | Unchanged: fingerprints and overlap counts only. No holdout content |

**Effect on earlier results.**
- Results previously reported on these sets as "holdout" results, in C11 to C13 and the C16 Stage 4 protocol, are now
  read as **development-benchmark** results.
- The original documents and their hashes are unchanged. This register supersedes their blind-holdout wording.
- RC-3 acceptance did not rely on any of these sets as blind evidence. Codex's acceptance rests on the frozen-candidate
  checks and its own independent replays.

## 3. Maintenance

- Add a row here only for an **unresolved** concern in one of the five categories.
- Close a row by moving it to the assurance record, with its basis.
- Do not add warnings about the repository being public, or about the use of official public legal sources.
