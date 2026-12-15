# V3-C2: brief for independent review

Branch `claude/v3-c2-evidence-state-128f01`. Not for merge; no PR is opened. Reviewers should read this file first, then `README.md`, `V3_C2_REPORT.md` and `RESEARCH_EDITION_ACCEPTANCE.md`.

## 1. Scope

Two commits on the branch, both under `legal_knowledge/audit_work/V3-C2/` plus one repo-level test wrapper.

**Commit 1 (017a13b3): evidence state, quote verifier, candidate interfaces**

- C2: evidence-state schema and builder. The 186 provisions with no held record come out "Not verifiable: record missing", never "no issue".
- K2: deterministic quote verifier (exact, or whitespace-normalised, at the stated location).
- K1/E1: candidate interfaces and a propose-only review queue.

**Commit 2: research store, ports, acceptance draft (owner direction 7 Dec 2026)**

- Q13 candidate store, Q15 judicial treatment table and Q16 human review queue, in one SQLite research store (`evstate/research_store.py`).
- R3.6 ports of the research tools at Fable commit 9eb55bd5: `check_manifests`, `verify_candidates` (with `rule_text`), `verify_treatments`, `headnote_scan`, and the 27-case `test_verifier`.
- `RESEARCH_EDITION_ACCEPTANCE.md`: a draft for the owner.

**Out of scope, deliberately:**

- the research reasoning engine and the custody timeline (not ported, as directed);
- any user interface;
- any Hugging Face write;
- any read of protected evaluation material;
- any change to AUTH-LEDGER, which stays at v0.

## 2. Files

| Path (under `legal_knowledge/audit_work/V3-C2/`) | What it is |
| --- | --- |
| `schema/evidence_state.v1.schema.json`, `schema/candidates.v1.schema.json` | C2 and K1 schemas |
| `evstate/evidence_state.py`, `quote_verifier.py`, `candidates.py`, `reproduce_pilot.py` | C2, K2, K1/E1, pilot reproduction |
| `evstate/research_store.py` | Q13/Q15/Q16 store: append-only tables, closed legal gate, feed views |
| `evstate/ports/fable_source.py` | Reads research material from git objects at the pinned commit; copies nothing |
| `evstate/ports/check_manifests.py`, `verify_candidates.py`, `rule_text.py`, `verify_treatments.py`, `headnote_scan.py` | Ports; logic unchanged, made importable |
| `fixtures/fable_e9c5777f/`, `fixtures/fable_9eb55bd5/` | Committed inputs with `PROVENANCE.json`. The 9eb55bd5 fixtures are the rules file and the 2.1 schema only; manifests are read from the pinned commit |
| `outputs/PROVISION_EVIDENCE_STATES.v1.jsonl`, `.summary.json` | C2 output |
| `tests/test_evidence_state.py`, `test_quote_verifier.py`, `test_candidates.py` | Commit 1 tests |
| `tests/test_research_store.py`, `test_ports_parity.py`, `test_verifier_port.py` | Commit 2 tests |
| `README.md`, `V3_C2_REPORT.md`, `RESEARCH_EDITION_ACCEPTANCE.md`, `REVIEW.md` | Documents |
| repo `tests/test_legal_audit_v3_c2.py` | CI wrapper loading all six test modules |

## 3. What the store enforces, and how it is tested

| Requirement | Mechanism | Test (`tests/test_research_store.py`) |
| --- | --- | --- |
| Queued, retired or unconsolidated candidates never feed a user output | `candidate_feed` view admits only `AI_REVIEWED_NO_OPEN_FINDING` and `AI_REVIEWED_CORRECTED` public-law statements, latest revision only | Q13CandidateStore: none of the 363 queued or retired ids appears. On the real run the feed holds 1,065 items: 1,539 candidates are in feed states, and 474 of them are private manual-derived, with no statement in the store |
| No operational output | `operational_feed` always raises `LegalGateClosed` | Q13CandidateStore |
| Private manual statements stay out | `.private.json` refused; CHECK rejects a private candidate with a statement; forbidden store locations refused | Q13Refusals |
| Records are never overwritten | no-UPDATE and no-DELETE triggers on every table; a same-revision reload with different bytes is refused | Q13Refusals |
| Withdrawn edges kept but never shown | `treatment_feed` (held from commissioning since V3A-04; see `../V3-STREAM-A/V3A_FIXES/C2_TREATMENT_EXPORT.md`) excludes `withdrawn_after_examination`; `treatment_audit` keeps all 72 (54 kept, 18 withdrawn) | Q15TreatmentTable |
| No edge shown as overruled or disapproved | `OVERRULES` / `DISAPPROVES` edges are excluded from `treatment_feed` entirely (49 of the 54 kept edges were shown before V3A-04; none are exported now) and go to the review queue; `legal_approval_id` CHECK IS NULL with a no-update trigger; `legal_approval_for` returns None | Q15TreatmentTable |
| Review queue shows both AI views where they disagree | `review_worklist` returns 145 queued candidates and 9 edges needing review, with `view_1` / `view_2` | Q16ReviewQueue |
| Decisions only via a Legal Reviewer, who is not appointed | `LEGAL_REVIEWER_DESIGNATIONS = ()`; `record_decision` raises; an insert trigger on `review_decision` raises | Q16ReviewQueue: the path fails closed even with a raw SQL insert |

## 4. How parity is shown

- The research originals are read with `git show 9eb55bd5:<path>` and written to a temporary directory on C:.
- They are run with `python -I`, and their output is compared byte for byte with the port's on the same inputs.
- Inputs: the ten real schema-2.1 manifests (check_manifests), deliberately broken manifests, and synthetic rules text, candidates, treatment families and judgment texts. The synthetic inputs exercise every refusal path and contain no manual wording.
- On the real held corpus, parity and the 27 `test_verifier` cases run only when `MIMAMSA_HELD_CORPUS` and `MIMAMSA_PRIVATE_UNITS` are set. **They have not run on this branch** (see risk 1).

## 5. Test commands and results (7 December 2026, this machine)

The commands need Python 3.11+ with `jsonschema` (4.26.0 here); without it the schema tests skip.

```
python -m unittest tests.test_legal_audit_v3_c2
```
Result: `Ran 129 tests`, `OK (skipped=30)`. The 30 skips are:

- the 27 verifier cases and the run of the research original, which need the held corpus and private units;
- real-text parity for verify_candidates;
- pilot reproduction on the held corpus.

```
python -m unittest discover -s tests -p "test_legal_audit_*.py"
```
Result: `Ran 907 tests`, `FAILED (failures=43, errors=25, skipped=45)`. **None of the 68 failures or errors are in a V3-C2 module.**

- They fall in 25 other modules, including `test_reconcile_judgments` (28), `c13_eval_frame` (5), `c13_eval_v11` (3) and `wsd_artifacts` (3).
- The visible causes are of this checkout, not this branch:
  - committed-hash mismatches consistent with `core.autocrlf=true` rewriting line endings;
  - a corpus file read as UTF-8 that holds a cp1252 byte (`0x96`);
  - index errors on absent local data.
- Relative to its base 5bdc8e68, this branch changes only files under `V3-C2/` and `tests/test_legal_audit_v3_c2.py`.
- **Not verified:** that the same 68 occur at 5bdc8e68 on this machine. That was not run, to spare E: (11 GiB free). A reviewer should run the suite on a clean `autocrlf=false` checkout of both commits.

To run the skipped cases where the corpus is held (never commit these paths):
```
MIMAMSA_HELD_CORPUS=<held corpus data folder> MIMAMSA_PRIVATE_UNITS=<private manual units> python -m unittest tests.test_legal_audit_v3_c2
```

## 6. Risks and known gaps

1. **Real-text checks not run here.**
   - Parity on the real held text and the 27 verifier cases are skipped on this branch: the held corpus sits in a location this work may not touch.
   - Until someone runs them where the corpus is held, D2, D3 and D8 of the acceptance draft are unmet.
2. **Git-object parity depends on history.**
   - The parity tests read commit 9eb55bd5 from git and skip if it is absent, as in a CI shallow clone.
   - CI must fetch that commit, or the skip must be treated as a failure there.
3. **Modality rules v3 not fully in K1 admission.**
   - `candidates.py` `admit()` / `run_checks` enforce the MUST-basis rule and the authority-quote requirement.
   - They do not yet enforce `modality_rules.json` v3's allowed modalities per basis or its obligation-word and prohibition-word tests. The ported `verify_candidates` does enforce them.
   - Until K1 calls the same rules, the two may disagree (PC4).
4. **Research schema defect.**
   - In `knowledge_candidate_manifest.v2_1.schema.json`, `modality_basis.enum` is an object, not an array.
   - The research checker tests membership against its keys, and the port keeps that behaviour for parity. A strict JSON Schema validator would reject the schema. V3A-08: the store now also validates against the corrected `schema/knowledge_candidate_manifest.v2_1.c2.schema.json` (generated by `evstate/manifest_schema.py`) with Draft 2020-12 and the runtime modality rules.
   - Fixing it belongs in the research schema's next version, not in a silent port change.
5. **Second views missing.**
   - Of the 154 work-list items (145 candidates, 9 edges), 54 carry no recorded disagreement: no extractor split, examiner flag or retyping.
   - Their `views_disagree` list is empty and only `reason` explains the queueing. Nothing is invented.
   - A user interface should state "no second view recorded" for these.
6. **The research-edition feed is not operational.** It is labelled "Research candidate, not legally validated". The acceptance draft is a draft, and meeting it would not authorise operational use.
7. **Conservative authenticity defaults.** C2 `source_authenticity` defaults lean conservative ("unverified"), so more provisions show qualifiers than may finally be needed.
8. **Temporary files on C: during parity tests.** They are cleaned up by `tempfile`. No E: scratch is used.

## 7. Dependencies

- **C1:** held-text release identity for C2 provision records.
- **C4:** the private store, needed to run D2 and D9 on real data.
- **A Legal Reviewer designation** (Document Studio 3.3, open decision). Until one exists, the Q16 record path and the legal gate stay closed by design.
- **The evaluation custodian:** scores on protected material (acceptance E2).
- **R3.7 and later Fable stages:** the store loads schema 2.1 only; a schema change needs a new loader revision.

## 8. Restrictions observed

- No merge and no PR.
- No production activation and no legal-authority promotion; AUTH-LEDGER stays at v0.
- No protected evaluation material was read, and no Hugging Face writes were made.
- No external acquisition.
- No change to acceptance oracles, and no deletion of originals.
- Manual wording is absent from Git, logs and fixtures.
- Committed files contain no local absolute paths or user names.
