# V3-C4: private manual text store, metadata and provenance (roadmap C4 and M1)

**Date:** 2026-12-07. **Branch:** `claude/v3-c4-miml-store-1bf3aa`. **Status:** isolated development preparation. Proposed design, not approved.

**Not done or changed by this work:**
- No corpus write, Hugging Face read or write, external download, or acquisition.
- No manual file was opened. No manual wording is in this branch.
- AUTH-LEDGER is still at v0. No acceptance oracle, release-of-record evidence, protected holdout, active installation or protected data-root original was touched.
- Nothing was merged, and no PR was opened.

## 1. What was built

| Deliverable | Path | Notes |
| --- | --- | --- |
| Architecture note (ADR draft, **PROPOSED**) | `docs/architecture/decisions/ADR-PROPOSED-MIML-PRIVATE-TEXT-STORE.md` | Location outside Git, SHA-256 addressing, access control, search/RAG read path, backup, leakage controls, owner decisions needed |
| Metadata and provenance schema, versioned | `schema/miml/manual_metadata.schema.json` (`miml-1.0.0`) | Record kinds `manual_work`, `manual_rendition`, `manual_state_event`. Named states with conservative defaults. Raised states need a `decision_ref`. No "current" value |
| Store implementation | `tools/legal_audit/miml_store.py` | Standard library only. `init`, `admit`, `admit-derived`, `verify`, `committed-records` |
| Leak guard | `tools/legal_audit/miml_leak_guard.py` | Structural, file-hash and keyed-fingerprint checks. Reports `path:line` and fingerprint ids, never words |
| Tests | `tests/test_miml_store.py`, `tests/test_miml_leak_guard.py` | 31 tests. Synthetic stand-in text only |
| Rendition metadata from committed registers | `legal_knowledge/audit_work/V3-C4/MIML_RENDITION_RECORDS.json` | 8 records. Reproducible: a test regenerates it and compares |

## 2. Rendition metadata (8 of 8 records, from committed registers only)

`MIML_RENDITION_RECORDS.json` was compiled from three committed registers only: `MML_Originals_Manifest.csv`, `PILOT-01/mml_derived_manifest.json` and the edition register row references. No file was read to make it.

| Field | Value in all 8 records |
| --- | --- |
| `source.sha256` | Equal to the manifest row; ids `mml-rend-<first 12 hex>`, all distinct |
| `source.manifest_sha256` | `182e24da…bab1`, LF-normalised; equals PILOT-01's recorded value and the Git blob |
| `acquisition.admitted_from` / `integrity_check` | `NOT_YET_ADMITTED` / `NOT_CHECKED`. Byte identity is not re-proved by this work |
| `authority` | `UNVERIFIED_MANUAL`, `UNVERIFIED`, `amendment_chain_status NOT_CHECKED`, `legal_review NONE`, `may_support_statement_of_law: false` |
| `edition` | `edition_authentication NONE`, `edition_as_shown null`, with evidence row `mml_edition_status.csv#ES-0n` |
| `verification.authenticity_state` | `UNVERIFIED` |
| `access` | `NOT_YET_ASSESSED`, restricted register `NOT_DECIDED`, with evidence `ACCESS_MARKING_EVIDENCE.md` |
| `publication.mode` | `LOCATOR_ONLY` |
| `derived` | Derived sha256, locator format and pinned tool versions from PILOT-01 |
| Works | 4: `mml-work-part1` (1 file), `mml-work-annotated-typeset` (1), `mml-work-annotated-transcription` (4), `mml-work-vol3` (2) |

## 3. Acceptance status, stated exactly

| Test | Status | Evidence |
| --- | --- | --- |
| C4 "8 of 8 hashes" | **Not run on the real files.** Tool, verify command and tests are ready | The originals are reachable here only under the protected data root, which this work must not touch, or from the private HF dataset, which would be an external fetch, and no new acquisition was allowed. With synthetic files the same code path reports `N of N` and stops on any mismatch before storing anything (tests `Admission.*`) |
| C4 "no manual text in Git, logs or fixtures" | **Partly evidenced.** Structural and file-hash checks pass on all 3,236 tracked files (about 12 s). The fingerprint check is ready but needs the private store | `RepositoryGuard.test_no_derived_manual_layout_or_file_copy_is_tracked` passes. `test_no_manual_shingle_in_tracked_files` skips unless `MIMAMSA_MIML_STORE` is set |
| Directive M1 (8 of 8 rendition hashes match) | Same as C4 above | |
| Directive M4 (repository scan) | Same as row 2. Headings of 60 characters or fewer are shorter than a 12-word shingle, so they pass | `Fingerprints.test_public_statute_text_short_heading_and_clean_text_pass` |
| Directive M10 (locator mode shows no wording; text needs a recorded decision) | Store-level gate evidenced. App-level work is not built | `AccessGate.*` |
| Directive M12 (withdrawal leaves no text reachable) | Store-level gate evidenced | `AccessGate.test_layer_withdrawal_leaves_no_text_reachable` |
| Directive M2, M3 (P1 to P4 units) | **Not in scope here.** These need the derived text, i.e. the same admission run | |

Test runs:
- `python -m unittest tests.test_miml_store tests.test_miml_leak_guard`: 31 run, OK, 2 skipped (jsonschema absent from the system Python; private store absent).
- With an existing project virtual environment that has the pinned `jsonschema==4.26.0`: 31 run, OK, 1 skipped (private store). The schema test validates all 8 committed records, and rejects:
  - raised edition authentication without a decision;
  - text publication without a decision;
  - authenticated state without a decision;
  - `may_support_statement_of_law: true`;
  - a local absolute path;
  - an Admin event raising authentication;
  - a "CURRENT" value.

No package was installed.

## 4. Operator runbook (for the owner or the main session, after approval)

Run on the build machine. The store root lives outside every repository. Paths are placeholders.

```
set MIMAMSA_MIML_STORE=<private folder outside every repository, on an encrypted volume>
python tools/legal_audit/miml_store.py init
python tools/legal_audit/miml_store.py admit --originals <authorised copy of the 8 originals> --admitted-from PINNED_DATASET_COMMIT --pinned-commit <40-hex dataset commit>
python tools/legal_audit/mml_extract.py --originals <same> --out <private derived folder> --verify legal_knowledge/audit_work/PILOT-01/mml_derived_manifest.json
python tools/legal_audit/miml_store.py admit-derived --derived-dir <private derived folder>
python tools/legal_audit/miml_store.py verify          # expect "manifest_originals_admitted": "8 of 8", objects_bad 0
python tools/legal_audit/miml_leak_guard.py build --public <held statute section records>
python tools/legal_audit/miml_leak_guard.py scan --extra <app log folder>     # expect findings 0
```

Windows ACL: run `icacls` as described in ADR §3a. Then delete the ad hoc private derived folder only if the owner approves; the governance rule on deleting working copies applies.

## 5. Findings during implementation

1. **The committed manifest's hash depends on the platform.** With `core.autocrlf=true`, the Windows checkout of `MML_Originals_Manifest.csv` hashes to `c6eab2c5…`, while the Git blob, and PILOT-01, give `182e24da…`. The tools now hash committed text LF-normalised. Any other tool that pins this file's hash should do the same, or the file should get a `-text` attribute, which is the owner's choice (`config/restricted_material.json` already uses one).
2. **Existing registers quote short manual headings.** `WS-C-MML/mml_edition_status.csv`, `title_or_first_heading`, is one example. These were committed under the 60-character heading allowance. The fingerprint check uses 12-word shingles so it does not flag them. If the owner wants a stricter limit, change `-n`.
3. **Public statute overlap.** The manual reproduces the Army Act and the Army Rules. Without subtracting public text, the fingerprint check would flag legitimate statute quotations in the corpus records. `build --public` subtracts it.

## 6. Follow-ups (not done here)

- Run the admission (section 4) after owner approval. That closes C4's "8 of 8" and enables P1 to P4 (M1 parsing into units, occurrences and pointers, tests M2 and M3).
- Wire the fingerprint scan into the release checklist for any snapshot that carries the optional manual component.
- Unit, occurrence and pointer tables in the app database (directive §3), reusing `miml-1.0.0` state rules. Append-only `manual_state` enforced in the database.

## 7. Update, 2026-12-07: owner decision 4 (relayed by the coordinating session)

**The decision.** Controlled local admission of the eight originals is approved. Publication stays locator-only.

**What changed for it:**
- `miml_store.py init --restrict-acl` sets an owner-only Windows ACL: inheritance removed, full control for the current account and SYSTEM only.
- `miml_store.py extract-derived` derives text from the **stored** originals with the local tools (`pdftotext -layout`, `antiword -w 0`). Working files stay in the store's own tmp folder. The result is recorded as `LOCAL_EXTRACTION_UNPINNED`, because the pinned DOC toolchain (LibreOffice) is not installed here. Its locators are not guaranteed to match the committed PILOT-01 indices.

**Store location.** a dedicated folder at the root of drive C:, as the decision suggests (exact path kept out of Git):
- C: has about 249 GB free; E: is near its 10 GiB floor.
- The folder is outside every Git tree.
- The originals add about 13 MB, and derived text a similar amount.

**Admission was not executed.** The run needs to read the originals, and the only local copy is under the protected data root. The session's permission controls denied the read: this session's brief excluded that root, and a relayed decision is not approval inside this session. No file was read, copied or written, and the store was not created.

**Command to run once permitted** (the source path is the authorised local copy):

```
set MIMAMSA_MIML_STORE=<store folder on C:>
python tools/legal_audit/miml_store.py init --restrict-acl
python tools/legal_audit/miml_store.py admit --originals <authorised local copy of the 8 originals> --admitted-from LOCAL_AUTHORISED_COPY --records-out legal_knowledge/audit_work/V3-C4/MIML_ADMITTED_RENDITION_RECORDS.json
python tools/legal_audit/miml_store.py extract-derived
python tools/legal_audit/miml_store.py verify           # expect "8 of 8", objects_bad 0
python tools/legal_audit/miml_disclosure_check.py build-index --public ...   # see Q5_Q18_DISCLOSURE.md section 2
```

**How the application reads the store.** It uses the single access-checked path in ADR §3–4: `read_text(rendition, role, purpose)`. Under `LOCATOR_ONLY`, no display or model-context read succeeds for any role. The published layer carries only rendition ids, hashes and locators.

## 8. Admission executed (2026-12-07, owner approval given directly in this session)

**Store and verification:**
- **Location:** a dedicated folder at the root of drive C:, outside every Git tree. The exact path is kept out of Git.
- **ACL:** owner-only, meaning the current account by SID plus SYSTEM, with inheritance removed. Children inherit only those two entries.
- **Hash check:** all 8 originals matched the manifest before anything was stored. `verify` reports `"manifest_originals_admitted": "8 of 8"`, `objects_ok 16`, `objects_bad 0`. **C4 "8 of 8 hashes": met.**
- **Source copy:** read only. Nothing was copied anywhere except into the store, and nothing was moved or deleted.
- **Size:** about 20 MB.

**Records.** `MIML_ADMITTED_RENDITION_RECORDS.json` holds the 8 rendition records, without wording or local paths:
- they validate against `miml-1.0.0`;
- `admitted_from LOCAL_AUTHORISED_COPY`, `integrity_check MANIFEST_MATCH`;
- `edition_authentication NONE`, `authenticity_state UNVERIFIED`, `access_marking NOT_YET_ASSESSED`, `publication LOCATOR_ONLY`;
- `may_support_statement_of_law false`.

**Derived text.** 8 renditions were extracted locally from the stored originals, recorded as `LOCAL_EXTRACTION_UNPINNED`. The typeset volume keeps its 339 page breaks, so the region tags work. These are **not** the pinned-toolchain renditions: locators may differ from PILOT-01, so M1 P1 to P4 parsing still needs the pinned toolchain or a re-mapping.

**Fix found on the real run.** The first ACL attempt used the account's display name with `/T`. That left the files with an empty ACL, locking out the owner account itself; nothing was exposed. `restrict_windows_acl` now:
1. grants by SID **before** removing inheritance;
2. resets the children so they inherit;
3. checks that the store is still readable.

**Disclosure index.** Built in the store; see `Q5_Q18_DISCLOSURE.md` §5.

**Not built:** the 12-word leak-guard fingerprints. The 40-word disclosure check is the gate the roadmap asks for. The 12-word tripwire would also flag every SENTENCE file, which belongs in the folder-owner review rather than a failing test.
