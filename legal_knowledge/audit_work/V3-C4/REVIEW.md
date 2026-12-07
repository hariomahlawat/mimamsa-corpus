# Review pack: V3-C4 (MIML private store, metadata, disclosure checks)

**Branch:** `claude/v3-c4-miml-store-1bf3aa`, based on `legal-knowledge/v2.5-staging` at `5bdc8e68`.
**For:** independent review and controlled integration. **No PR is open, nothing is merged, and this is not a request to merge.**
**Roadmap:** C4 and M1 (research commit `e9c5777f`); R2.5 Q5 and R3.5 Q18 (revision 3, `9eb55bd5`).

## 1. Scope

**In scope:**
- A **proposed** (unapproved) ADR for a private local text store for the eight manual files.
- A versioned metadata and provenance schema (`miml-1.0.0`).
- A content-addressed store with an access-checked read path.
- A leak guard.
- A 40-word pre-commit disclosure check.
- A provenance screen of Fable's disclosure findings.
- Rendition metadata compiled from committed registers.

**Out of scope or not done:**
- **The real admission of the eight originals.** The tooling is ready, but this session's permission controls blocked the read; see `C4_M1_REPORT.md` §7.
- **The real wide re-scan (Q5).** It needs the admission first.
- P1 to P4 unit parsing (M1 units, occurrences, pointers).
- Any application (C#) integration.
- Installing the pre-commit hook.

## 2. Files

| File | Purpose |
| --- | --- |
| `docs/architecture/decisions/ADR-PROPOSED-MIML-PRIVATE-TEXT-STORE.md` | Proposed ADR: location, addressing, access control, search/RAG path, backup, leakage controls |
| `schema/miml/manual_metadata.schema.json` | `manual_work`, `manual_rendition`, append-only `manual_state_event`. Conservative defaults; raised states need a `decision_ref`; no "current" value |
| `tools/legal_audit/miml_store.py` | Store: `init [--restrict-acl]`, `admit`, `extract-derived`, `admit-derived`, `verify`, `committed-records` |
| `tools/legal_audit/miml_leak_guard.py` | Structural, file-hash and 12-word keyed-fingerprint leak checks |
| `tools/legal_audit/miml_disclosure_check.py` | Q18/Q5: wide-public-set 9-gram index (private) and `check --staged/--rev/--paths`; fails on runs of 40 or more words |
| `scripts/hooks/miml-pre-commit` | Hook wrapper. Not installed |
| `tests/test_miml_store.py`, `tests/test_miml_leak_guard.py`, `tests/test_miml_disclosure_check.py` | 42 tests, synthetic stand-in text only |
| `legal_knowledge/audit_work/V3-C4/MIML_RENDITION_RECORDS.json` | 8 rendition records from committed registers only, all at default states |
| `legal_knowledge/audit_work/V3-C4/Q5_PROVENANCE_SCREEN.json` | 40 flagged files: source-marker counts and review-priority bucket; no wording |
| `legal_knowledge/audit_work/V3-C4/C4_M1_REPORT.md`, `Q5_Q18_DISCLOSURE.md` | Reports and runbooks |

**Not touched:** existing code, oracles, AUTH-LEDGER, release evidence and the application.

## 3. Test commands and results (2026-12-07)

```
python -m unittest tests.test_miml_store tests.test_miml_leak_guard tests.test_miml_disclosure_check
```

| Run | Result |
| --- | --- |
| System Python 3.13 (no `jsonschema`) | Ran 42, OK, skipped 2: the schema test, and the private-store fingerprint scan |
| Project virtual environment with the pinned `jsonschema==4.26.0` | Ran 42, OK, skipped 1: the private-store fingerprint scan |
| `python tools/legal_audit/miml_leak_guard.py scan --structural-only` | 3,249 tracked files, 0 findings (about 12 s) |

**What the tests cover:**
- The store root is refused inside any Git tree.
- Content addressing, no overwrite, and a tampered object is withheld.
- Admission hashes every file before storing anything, and stops on a mismatch.
- Ledger, records and CLI output carry no wording.
- The access matrix, including the locator-only default and whole-layer withdrawal.
- The tool cannot raise authentication or set a "current" state.
- The 8 committed records reproduce and validate; unsafe variants are rejected by the schema.
- Leak guard: fingerprint, structural and file-copy checks, and log folders.
- Disclosure check:
  - public-wording subtraction;
  - class thresholds (39 words passes, 40 fails);
  - the region tags;
  - a staged-blob check in a throwaway Git repository;
  - fail-closed with `--require-index`;
  - revision scan with provenance.

**Not covered by tests:**
- `extract-derived` (needs `pdftotext` or `antiword` and a real file);
- `init --restrict-acl` (changes Windows ACLs);
- the real-store fingerprint and disclosure scans.

## 4. Risks

| Risk | Mitigation or note |
| --- | --- |
| The leak and disclosure checks miss paraphrase and short quotations | Stated in every report. These are tripwires; the reviewer rules (12 words or fewer) still apply |
| With no private index, the pre-commit check skips | A warning is printed; `MIML_REQUIRE_INDEX=1` fails closed on the build machine |
| Locators from the unpinned local extraction differ from the PILOT-01 indices | Recorded as `LOCAL_EXTRACTION_UNPINNED`. P1 to P4 need the pinned toolchain (LibreOffice) or a re-mapped index |
| The fingerprint and index files contain keyed hashes of manual wording | Kept inside the private store only; refused inside Git |
| Windows ACL and encryption at rest depend on the operator | `--restrict-acl` applies the ACL. Volume encryption is an operator step (ADR §1) |
| Manifest hash differs between platforms (autocrlf) | Tools hash committed text LF-normalised. Other pinning tools should do the same |
| Q5 provenance buckets are a heuristic from marker counts | They set a review priority only; they are not findings |
| An ADR number could collide with parallel work | The ADR is deliberately unnumbered until accepted |

## 5. Dependencies and blockers

1. **Read access to the manual originals in this session**, or the owner running the runbook. This blocks C4 "8 of 8", Q5's real re-scan and M1 parsing.
2. The pinned toolchain (LibreOffice 24.2.7.2) for locators that match PILOT-01. Installing it is a system package and needs approval.
3. A held Gazette copy of the Army Rules appendices, to widen the comparison set (Fable's recommendation 3; a corpus item).
4. Owner acceptance of the ADR. The access, redistribution and restricted-register decisions keep publication at `LOCATOR_ONLY`.
5. The folder owners' review of the bucket-B files (`WS-C-MML` first) once the region-tagged re-scan exists.

## 6. Suggested review focus

- `may_read_text` and `PrivateTextStore.read_text`: the only text path.
- The schema's `if`/`then` rules on decision references.
- `miml_disclosure_check.runs()` and the thresholds against Fable's reference tool.
- That no committed file in this branch contains manual wording, local paths or personal names. The structural guard passes; reviewers should spot-check the JSON outputs.
