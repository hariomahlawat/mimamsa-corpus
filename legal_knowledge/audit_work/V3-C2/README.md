# V3-C2: evidence states, quote verifier and candidate interfaces

**Status:** isolated preparation for the V3 roadmap (Fable, `CONSOLIDATED_ENGINEERING_ROADMAP_FOR_OPUS.md` at `e9c5777f`), items **C2**, **K2** and the interface parts of **K1** and **E1**. Research tooling only. Nothing here is legal validation, a release input, an acceptance oracle or an AUTH-LEDGER record. AUTH-LEDGER stays at v0. Not wired into the application, the active installation or any release.

Report: [`V3_C2_REPORT.md`](V3_C2_REPORT.md).

## Layout

| Path | What it is |
| --- | --- |
| `schema/evidence_state.v1.schema.json` | C2 record: one named value per axis, derived display state, invariants |
| `schema/candidates.v1.schema.json` | K1/E1 candidate types, evidence span, actor, review-queue entry (language-neutral mirror of the Python) |
| `evstate/evidence_state.py` | C2 axes, fail-closed constructor, display derivation, adapter and build for the research CSV |
| `evstate/quote_verifier.py` | K2 verifier: held-text store interface, filesystem store (read-only), verifier, report, CLI |
| `evstate/candidates.py` | K1/E1 candidate types, admission (modality discipline), deterministic checks, append-only review queue |
| `evstate/reproduce_pilot.py` | K1/K2 acceptance run against real held text (needs the corpus; not run here) |
| `config/unsplit_anchors.pilot.json` | Where rules 27, 33 and 36 start in the unsplit Army Rules document (public headings) |
| `fixtures/fable_e9c5777f/` | Byte-identical copies of three committed Fable outputs, hash-pinned in `PROVENANCE.json` |
| `outputs/PROVISION_EVIDENCE_STATES.v1.jsonl` | C2 records for the 410 indexed provisions; `.summary.json` beside it |
| `tests/` | 72 tests (run by `tests/test_legal_audit_v3_c2.py` under the legal-audit CI) |

## Commands

```
python -I -m evstate.evidence_state            # rebuild outputs/ from the research CSV
python -I -m evstate.evidence_state --check    # fail if committed outputs differ from a rebuild
python -m unittest discover -s tests -t .      # from this folder
python -I -m evstate.quote_verifier --corpus <held corpus data folder> --candidates <candidate file> [--out <report>]
python -I -m evstate.reproduce_pilot --corpus <held corpus data folder> [--out <report outside the repo>]
```

The last two read held text and are read-only on it. Exit code 2 means at least one quote failed or the reproduction differed.

## C2: evidence-state axes

Each provision gets one value on every axis. The axis answers one question; values are named, never blank.

| Axis | Values | Question |
| --- | --- | --- |
| `instrument` | `INSTRUMENT_HELD_SPLIT`, `INSTRUMENT_HELD_UNSPLIT`, `INSTRUMENT_NOT_HELD` | Do we hold the instrument, and at provision level? |
| `record` | `RECORD_HELD`, `RECORD_MISSING`, `PROVISION_OMITTED_OR_REPEALED` | Is there a held provision-level record? |
| `temporal` | `VERSION_HISTORY_ON_RECORD`, `VERSION_UNRESOLVED`, **`NOT_VERIFIABLE_RECORD_MISSING`** | Can we say what it said on a given date? |
| `source_authenticity` | `document_authority`, `carrier_provenance`, `copy_fidelity`, `amendment_chain_status` (SOURCE_AUTHORITY_POLICY v1 vocabularies) plus `basis` | What is the held copy, and how far has it been checked? |
| `verification` | `RECORD_TEXT_NOT_CHECKED_AGAINST_ISSUED`, `RECORD_TEXT_CHECKED_AGAINST_ISSUED`, **`NOT_VERIFIABLE_RECORD_MISSING`** | Has the held text been compared with the issued instrument (not just hashed)? |
| `issue` | `P1_CONFLICT_RECORDED`, `ISSUE_RECORDED`, `NONE_RECORDED` | Has a defect been recorded? |
| `issue_basis` | `COMPARED_WITH_HELD_RECORD`, **`NOT_VERIFIABLE_RECORD_MISSING`** | Could a defect have been found? |
| `review` | `NOT_REVIEWED`, `RESEARCH_AUDIT_RECORDED`, `MODEL_REVIEW_ONLY` | Research review only |
| `legal_review` | fixed `NOT_AVAILABLE_NO_LEGAL_REVIEWER_APPOINTED` | Not recordable in v1; a v2 schema is needed after a Legal Reviewer is appointed |
| `manual`, `part_one` | as in the research model | What the manual offers (locator-level facts only) |
| `judgments` | `MENTIONS_FOUND`, `SEARCHED_NONE_FOUND`, `NOT_SEARCHED`, with count and search basis | Was judicial evidence looked for? A lower bound |

**Display** (first rule that applies): omitted → blocked by P1 conflict → qualified by recorded issue → **not verifiable, record missing** → unverified, no issue recorded against the held record. Qualifiers ride along (`RECORD_MISSING_NOT_VERIFIABLE`, `VERSION_UNRESOLVED`, `INSTRUMENT_NOT_HELD`, `AMENDMENT_CHAIN_NOT_CHECKED`, `NOT_LEGALLY_REVIEWED`, `JUDGMENT_SEARCH_LOWER_BOUND`), so a record-missing provision that also has a recorded issue still says the record is missing.

Invariants enforced in code (constructor raises) and in the schema (`allOf`): a missing record forces `NOT_VERIFIABLE_RECORD_MISSING` on `temporal`, `issue_basis` and `verification`; those values may appear only when the record is missing; "no issue recorded" is displayable only for `RECORD_HELD` compared with the held record; record missing plus no issue displays exactly `NOT_VERIFIABLE_RECORD_MISSING`. Unknown values raise; nothing falls back to a default.

The instrument-level `source_authenticity` values for the Army Act and Army Rules are deliberately conservative (`GOVERNMENT_COMPILATION`, `GOVERNMENT_HOSTED_COPY`, `HASH_ONLY`, amendment chain `NOT_CHECKED`), as the policy classes India Code; replace them from the source register (C3) and the Rules amendment chain (C6).

## K2: quote verifier

- **Match:** exact substring, else exact after one fixed normalisation (page markers removed, whitespace runs collapsed). No case folding, no punctuation or typographic folding, no fuzzy match.
- **Location:** a split provision is checked only inside its own record; an unsplit instrument only inside a bounded window from a committed anchor (never the whole document); a judgment only within ±3 lines of the stated line.
- **Result per quote:** named status (`VERIFIED_EXACT`, `VERIFIED_NORMALISED`, `NOT_FOUND_AT_LOCATION`, `FOUND_ELSEWHERE_NOT_AT_STATED_LOCATION` with the lines where it actually is, `SOURCE_NOT_HELD`, `PROVISION_RECORD_MISSING`, `LOCATION_UNRESOLVED`, `QUOTE_TOO_SHORT`, `INVALID_REQUEST`), raw character offsets and line numbers, quote and held-text SHA-256, verifier version.
- **Loud failure:** `Report.raise_if_failed()` raises `QuoteVerificationFailed` listing every failure; an empty report is also a failure; the CLI exits 2.
- **Manual sources:** verified identically, but the quote is never placed in a result, error or report (hashes and offsets only).

## K1/E1: candidate interfaces

Types: `KnowledgeCandidate` (MANUAL_KNOWLEDGE_MODEL §2), `PropositionCandidate` and `EvidenceSpan` (evidence layer, role–kind rule from the research engine), `TreatmentCandidate` (P2-3), `EdgeCandidate` (typed relations; `is_finding` and `authoritative` fixed false; confidence only `extracted` or `llm_proposed`). Unknown fields are rejected, so nothing like `authoritative`, `approved` or `legal_status` can be smuggled in.

`ReviewQueue` is the only place candidates go. Its complete list of write operations: `propose`, `recheck`, `record_review_finding`, `append_correction`, `withdraw`. States: `PROPOSED_CHECKS_NOT_RUN`, `CHECKS_FAILED`, `CHECKS_INCOMPLETE`, `CHECKS_PASSED_AWAITING_REVIEW`, `REVIEW_FINDINGS_RECORDED`, `WITHDRAWN` (a correction appends a new version whose checks set the state; earlier versions stay in the history). None means accepted, approved, published or authoritative, and every display label reads "Research candidate, not validated (…)". The queue is a hash-chained JSONL file: editing, deleting or reordering any line is detected on load; corrections append a new version; it refuses to live under `AUTH-LEDGER`, `curated_originals` or the data originals.

Modality discipline (K3, enforced at admission): MUST / MUST_NOT only on `STATUTE`, `RULE` or `BINDING_REGULATION_AUTHENTICATED` with at least one authority quote, otherwise rejected and not appended. `BINDING_REGULATION_AUTHENTICATED` is rejected unless a register of authenticated regulation editions is supplied; none exists. A MUST reaches `CHECKS_PASSED_AWAITING_REVIEW` only after its quotes pass K2. Model, person and program proposers face the same rules.

## Addendum (7 December 2026): research store, ports, research-edition draft

- `evstate/research_store.py`: the Q13 candidate store, Q15 judicial treatment table and Q16 review queue. Only the research-edition feed reads from it. The legal gate and the decision path are closed.
- V3A-04 (9 December 2026): the treatment export is held from commissioning and fails closed (`treatment_feed` raises without a `TreatmentExportGate`; `treatment_export_assessment` names every hold reason). V3A-08: `evstate/manifest_schema.py` generates the strictly valid `schema/knowledge_candidate_manifest.v2_1.c2.schema.json`; manifests must pass it and the runtime modality rules. See `../V3-STREAM-A/V3A_FIXES/C2_TREATMENT_EXPORT.md`.
- `evstate/ports/`: ports of the Fable research tools at commit 9eb55bd5, parity-tested against the originals (`tests/test_ports_parity.py`, `tests/test_verifier_port.py`).
- `RESEARCH_EDITION_ACCEPTANCE.md`: draft criteria for a research edition. It does not replace the formal legal-authority gates.
- `REVIEW.md`: brief for independent review, covering scope, test results, risks and dependencies.
