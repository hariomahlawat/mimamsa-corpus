# V3-C2 report: evidence states (C2), quote verifier (K2), candidate interfaces (K1/E1)

**Date:** 7 December 2026. **Branch:** `claude/v3-c2-evidence-state-128f01`. **Inputs:** Fable roadmap and V3-FABLE outputs at `e9c5777f`; `EVIDENCE_STANDARD.md`; `SOURCE_AUTHORITY_POLICY.md` v1; `LEGAL_KNOWLEDGE_ARCHITECTURE.md`.
**Status:** research tooling on an isolated branch. Not legal validation. Not a release input or acceptance oracle. AUTH-LEDGER untouched (v0). No PR opened.

## 1. What was built

| Item | Deliverable | Acceptance (roadmap) | Result here |
| --- | --- | --- | --- |
| C2 | `schema/evidence_state.v1.schema.json`, `evstate/evidence_state.py`, `outputs/PROVISION_EVIDENCE_STATES.v1.jsonl` | The 186 provisions display "not verifiable, record missing", never "no issue" | **Met.** All 186 (record missing, no issue recorded) display `NOT_VERIFIABLE_RECORD_MISSING`; none of the 212 record-missing provisions can display "no issue"; all 212 carry the `RECORD_MISSING_NOT_VERIFIABLE` qualifier. Display matches the research file row by row for all 410. All 410 records validate against the schema |
| K2 | `evstate/quote_verifier.py` | Reproduces the pilot's verification file | **Met on structure; real-text run pending (section 3).** Verifier, statuses, locations, hashes and loud failure tested on synthetic held text, with negative cases. The comparison tool `evstate/reproduce_pilot.py` is ready |
| K1 (interfaces) | `evstate/candidates.py`, `schema/candidates.v1.schema.json` | The 55 pilot candidates load and re-verify | **Met on structure.** All 55 load into the review queue; their Q, J and modality-discipline results equal `VERIFICATION.json` for every candidate when each quote is where the candidate says. Real held text pending (section 3) |
| E1 (interfaces) | `EvidenceSpan`, `verify_span`, `PropositionCandidate`, role–kind check | Pilot family loads; 22 tests pass against the database | **Interfaces only**, as tasked. Span verification and the role–kind rule are ported and tested; the database and the 22 engine tests belong to R1, not done (the reasoning engine is not ported) |
| K3 (subset, needed by K1) | Modality discipline at admission | A manual-only MUST is rejected | **Met.** MUST / MUST_NOT on any basis other than statute, rule or authenticated regulation is rejected and never appended |

Tests: 72 (71 pass, 1 skipped: the real-text reproduction). Run by `tests/test_legal_audit_v3_c2.py` under the legal-audit CI pattern.

## 2. Design decisions worth reviewing

1. **One "not verifiable" value on every record-dependent axis.** The research script used `VERSION_UNRESOLVED` and `NOT_COMPARABLE_NO_RECORD` for a missing record. C2 uses `NOT_VERIFIABLE_RECORD_MISSING` on `temporal`, `issue_basis` and `verification` alike, so "we have no record" can never be read as "the version is merely unresolved" or as "compared, nothing found". The adapter maps the research values and rejects inconsistent rows.
2. **Qualifiers beside the single display state.** The display precedence is the research one (so the 186 come out exactly), but 26 record-missing provisions with a recorded issue display "qualified" or "blocked"; they keep the record-missing qualifier so a page can still say the record is missing.
3. **Legal review is not representable.** `legal_review` is a constant in v1 and the queue has no state that means accepted or approved. Recording legal review needs a v2 schema after a Legal Reviewer is appointed (roadmap K6/G6/R4). This is a design choice to fail closed; it can be changed only by a new schema version.
4. **Conservative source-authenticity defaults.** Army Act and Army Rules are recorded as India Code government compilation, government-hosted copy, hash only, amendment chain not checked. These say less than may be known elsewhere in the audit work; they should be filled from the source register (C3) and the Rules chain (C6), not by this tool.
5. **No fuzzy matching in K2.** Only page-marker removal and whitespace collapse. A one-character difference, a case change or a typographic substitution fails. The unsplit Army Rules are searched only within a 9,000-character window from a committed heading anchor, as the research verifier did; a rule with no anchor fails as `PROVISION_RECORD_MISSING` rather than falling back to the whole document. C1's rule-level records will replace the anchors.
6. **Manual wording never leaves the verifier.** Quotes of kind `MANUAL` are reported by hash and offset only; the manual-anchor check takes a resolver that returns locator and hash, and any other field it returns is dropped.
7. **Append-only queue as a hash chain.** Corrections append a new version; edits, deletions and reordering of the stored file are detected on load. The queue refuses to be placed under `AUTH-LEDGER`, `curated_originals` or the data originals.

## 3. Not done here, and why

| Gap | Reason | What closes it |
| --- | --- | --- |
| K2/K1 reproduction against real held text (Army Act section records, the Army Rules document, two judgments) | The held corpus is not in this worktree; the only local copy is under the data originals this session must not touch | The main session (or whoever holds the corpus) runs `python -I -m evstate.reproduce_pilot --corpus <held data folder>`, or sets `MIMAMSA_HELD_CORPUS` and runs the tests. Expected: 0 differences, 0 failures, 55 loaded; manual anchors reported NOT_RUN |
| Manual-anchor check (M) | Needs the private manual store (C4) | Supply a `ManualAnchorResolver` over the C4 store; it must return locator and hash only |
| E1 database tables and the 22 engine tests | Out of scope: the reasoning engine is not to be ported until its deficiencies are corrected and independently tested | R1, after that review |
| C2 on the served release | C3 (coverage on the served release) not yet available; C2 here is built from the committed research CSV | Re-run the adapter on C3's output; Army Rules records from C1 will move 212 provisions off `RECORD_MISSING` |

No external acquisition is needed for any of this. Blockers that will change C2 values later are already on the roadmap: C1 (rule-level records), C3 (source register), C6 (Rules amendment chain, needs gazette download approval).

## 4. Restrictions honoured

No merge of PR #101 or any PR; no PR opened. No production activation; nothing wired into `app/` or the installation. AUTH-LEDGER, `mimamsa_b1*`, the active installation, the data originals, the `v3-streamA-prep` worktree and Codex worktrees were not touched. No protected holdout or evaluation material read. No acceptance oracle modified. No Hugging Face writes, no downloads of corpus material. The research reasoning engine and custody timeline were not ported. Fixtures are byte copies of three already-committed Fable files (hash-pinned), containing no manual wording; no local absolute paths or user names are committed. A Python virtual environment for `jsonschema` (the version pinned in `requirements.txt`) was created in the session scratchpad, outside the repository; no system package was installed.

## 5. Suggested next steps

1. Run the real-text reproduction (section 3) and record the result here as an appended note.
2. When C1 lands, regenerate C2 from rule-level records and drop the pilot anchors for rules that have records.
3. Decide (owner) whether the instrument-level `source_authenticity` defaults should be replaced from the existing source register now, or wait for C3.
