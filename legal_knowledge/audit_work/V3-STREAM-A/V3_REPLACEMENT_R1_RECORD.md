# V3 replacement r1: consolidated integration record (development branch, 2026-12-09/10)

The branch is `claude/v3-replacement-r1` and its base is `eb33cf5b`, the V3 integration record tip. It is a
development branch for independent Codex verification.
- It is **not** a merge into `main`.
- It is **not** production activation.
- It is **not** a legal-authority promotion.
- No AUTH-LEDGER entry is bound, approved or promoted.
- Acceptance oracles, holdouts and gates are unchanged, except where section 4 says otherwise. Those changes are test
  isolation and build-input coverage only.

## 1. Merges (`--no-ff`, in order; each records the source tip)

| # | Branch | Tip | Files changed relative to both parents (`git diff-tree --cc`; empty = none) |
|---|---|---|---|
| 1 | v3a-04-c2-export-gate | ef5df98a |  |
| 2 | v3a-05-c4-strict-coverage | be419748 |  |
| 3 | v3a-09-c3-reconcile | 81837328 |  |
| 4 | v3a-11-hg1-inventory | b7b22a15 | `.gitattributes` (union) |
| 5 | v3-reference-resolution | ab2bdefc |  |
| 6 | v3-build-input-inventory | 3c23d177 | `stages.py` |
| 7 | v3-activation-lifecycle | e130c112 | `stages.py` |
| 8 | v3-item7-app-integration | d96bb4be | `Api.cs`, `Program.cs` |
| 9 | v3-c4-miml-remediation | e935648f |  |
| 10 | v3-streamA-exec | 52767f1f |  |
| 11 | v3a-01-wp1-occurrence | a04b2a01 |  |
| 12 | v3a-02-g06-binding | 1ef2fd9a | `Api.cs`, `research.js`, `stages.py` (kept `import re` only; `subprocess` unused) |
| 13 | v3a-03-incomplete-source | 0c634406 | combined quoting gate, see 2: `Models.cs`, `SourceCompleteness.cs`, `GenerationStore.cs`, `Api.cs`, `Api.Graph.cs`, `Api.Workspace.cs`, `research.js`, 2 test files |
| 14 | v3a-15-tar-envelope | 2e681358 |  |
| 15 | v3-streamA-copy-links | 684ca4cb |  |
| 16 | v3-streamA-d3-successor-r2 | fbcf3fa6 | `.gitattributes` (union), `hf_branch_write.py` (BATCHES union: copylinks + d3/d3r2; 48 tests pass) |
| 17 | v3-c4-r3-reclassify | 475e9c77 |  |
| 18 | v3-c4-r3-reclassify | a52369fc | (r3) |
| 19 | v3a-11-hg1-inventory | 63095a1e | (pinned-read ledger; hash basis complete) |

Union resolutions were made with a helper that refuses if any base line changes: both sides are kept and nothing is
dropped.

## 2. V3A-02 x V3A-03 combined quoting gate (merge 13, `30e6cb80`)

Quoting is now permitted only if three conditions all hold:
- the derivative permits quoting (OCR);
- the source is not incomplete (V3A-03);
- the derivative text is bound (V3A-02: `G06_BOUND` or `NOT_C16_GOVERNED`, or there is no derivative).

The refusal reason follows a fixed precedence: `SOURCE_INCOMPLETE`, then the new `TEXT_NOT_BOUND`, then the OCR
refusal. `WholeWorkInferencePermitted` depends on completeness alone. The new `V3a02V3a03CombinedGateTests.cs`
has 8 cases.

**Assumption (conservative, reversible).** The `TEXT_NOT_BOUND` refusal code and its wording are an integration
choice, and the more restrictive gate wins. Codex keeps the disposition.

**Defect found in V3A-02 and fixed at the merge.** At `1ef2fd9a`, `research.js` had an extra `)` and failed
`node --check`. The fix only removes that character, and the file now passes `node --check`. This is recorded for V3A-02's
owner.

## 3. V3A-11 completion (merge 19)

The pinned read of the private dataset at `f8a46dfa` was integrity verification under the standing HF instruction:
5,010 files, 669,921,304 bytes, all verified. The ledger is committed. `p1_hash_basis.py --require-complete` gives
8,476 binaries with exact bytes and 0 not verified.

## 4. Integration fixes (after the merges)

### 4.1 Build-input inventory covers the V3A-05 release gate (`d79c7f3e`)

The inventory branch predates the V3A-05 gate. `stages.py` (S8) imports `tools/legal_audit/miml_release_gate.py`,
and the gate imports the other `miml_*` modules and reads `config/miml/index_pins.json`. Two groups were added:
- `code:miml_release_gate` (the four stand-alone audit tools are excluded, each with a reason);
- `config:miml_index_pins`.

This fails closed: changing the gate or its pin changes the S1 build-input digest.

### 4.2 Test isolation (`6fd479f6`)

`test_python_import_closure_of_the_build_is_covered` read `sys.modules` in the shared pytest process. When the whole
suite was collected, `test_s4_delta` and `test_s4_integration_media` had already imported two restore drivers, so the
test failed in full runs and passed when run alone. It now enumerates in a fresh `python -I -B` subprocess, with the
same scope as before.

New: `test_deferred_release_gate_imports_are_covered`. Because the gate is imported inside a function, the
module-level closure cannot see it. This test follows the gate's imports by AST and requires every one of them, and
the pin, to be included.

### 4.3 Copy-link test fixtures under the V3A-07 classifier

Four `tests/test_copy_links.py` tests passed on `684ca4cb` and failed after merge 13. Their synthetic PDFs were too
crude for the conservative F-2 classifier. In V3A-07, a revision end is `startxref <n> %%EOF`, and COMPLETE_TAIL
needs a verified final xref/trailer and a MuPDF page/content load.

The fix rebuilds the fixtures as a valid one-page PDF plus a complete incremental update, with the truncated copy
cut 10 bytes into the update. The /ByteRange test now uses a signed update that the classifier accepts but whose
declared size is one byte short, so it still exercises the link check's own /ByteRange refusal. The classifier and
`build_copy_links.py` are unchanged. 13 tests pass.

**Re-verification of the published links.** The links are `RECOVERY/v3a_2026-12-08_copy_links.jsonl`, 9 records on
HF `stream-a-mkr2`. Their 10 distinct PDFs were read from our private dataset at `f8a46dfa` and SHA-256 verified.
`build_copy_links.verify_bytes` was then re-run with the merged V3A-07 classifier and PDFium:
- 9 of 9 pass;
- every class is unchanged: truncated copies are TRUNCATED, complete copies are COMPLETE_TAIL.

The published links therefore stand under the stricter rule.

### 4.4 Fail-open defect in the MIML builder guard (C4 remediation `e935648f`), fixed fail closed

`miml_builder_guard` verifies a builder's outputs in an `atexit` callback. Python *ignores* an exception raised in an
atexit callback and keeps the exit status. So any error inside the check left the outputs in place, unverified, and
the builder exited 0. Examples of such errors:
- a missing module (since V3A-05, `miml_leak_guard` imports `miml_index_pin`);
- an invalid key (`MIML_KEY_INVALID`);
- an empty or unverified store.

The integration exposed it. The test sandbox copied only three modules, so after the V3A-05 merge the hit test got
exit 0 with the output in place. The clean-output test passed only because of this defect.

**Fix:**
- `_post_check` wraps the check. On any exception it restores the outputs from HEAD and calls `os._exit(3)`.
- The sandbox now copies every `miml_*` module.
- Two new tests: a missing dependency fails closed, and an invalid key fails closed.

**Mutation check:** both new tests fail against the unfixed guard and pass with the fix. 7 tests pass.

This is a conservative, reversible change that strengthens a refusal. No acceptance oracle changes. It is recorded
for C4's owner.

### 4.5 `test_miml_release_gate.py::CommittedPin` and the store-name check

The test refuses the configured private store's folder name anywhere in `config/miml/index_pins.json`. Here the
local store folder is named `miml`, which also occurs in the pin's format string `miml-index-pins-1`. So the test
fails whenever `MIMAMSA_MIML_STORE` points at that folder, and passes without it (4 passed).

No change was made: the pin and the test are V3A-05 acceptance material. This is listed for Codex as a test
false-positive with a real store named `miml`.

## 5. Regression results

Environment: Windows, the project venv, and the local PostgreSQL cluster (disposable databases).

| Suite | Tip | Result |
|---|---|---|
| .NET full Release suite (`run_suite.ps1`, disposable PG databases) | `6c77eb84` (no .NET file changed after it) | 839/839 passed |
| `app/kbuild/tests` (clean checkout) | `399de8b3` | 342 passed, 1 skipped, 0 failed |
| `app/contract` | `6c77eb84` | 539 passed; 9 failed, the same 9 failing on base `eb33cf5b` (Windows path hazards in test_bundle) |
| `app/importer` | `6c77eb84` | 453 passed |
| design tests | `6c77eb84` | 117 passed |
| Stream A audit suites (P1, P2, P2/nomenclature, WP2, coverage) | after merge 19 | 24 + 132 (1 skipped) + 47 + 7 + 9 passed |
| `P2` HF batch tests (`hf_branch_write` BATCHES union) | after merge 16 | 48 passed |
| Repository `tests/` (6 modules not run, see 6) | `399de8b3` | 1,022 passed, 68 failed, 8 errors, 43 skipped |
| Repository `tests/`, the same 6 modules not run | base `eb33cf5b` | 914 passed, 67 failed, 8 errors, 43 skipped |

**Comparison with base.** The failure sets were compared by test id:
- 0 base failures were fixed;
- 1 failure is new: `test_miml_release_gate.py::CommittedPin` (see 4.5). It occurs only when `MIMAMSA_MIML_STORE` names the local store and passes without it.

The 67 failures and 8 errors present on base are unchanged. This branch does not investigate them. By name, most are reproduction, checksum and frozen-hash tests of earlier cycles; their cause on this host was not established.

**Also re-verified:**
- `p1_hash_basis.py --check --require-complete`: 0 not verified;
- the 9 published copy links under V3A-07: 9/9 pass;
- `node --check research.js`: passes.

## 5a. Pre-push screen

- **Private patterns** over `git diff eb33cf5b..HEAD` (e-mail addresses, private store and scratch paths, user
  profile, drive paths):
  - three producer records named a local drive path; they now use `<SCRATCH>` and `<DATA>` (`da3c2c22`);
  - the remaining hits are the HF dataset id and the test address `t@example.invalid`.
- **MIML disclosure check** (`miml_disclosure_check.py check`), run on the 319 files added or modified since
  `eb33cf5b`: failing 0 (SENTENCE 7, SHORT 15 below threshold).
- **12-word fingerprint scan** (`miml_leak_guard.py scan`) of the whole tree, compared with the same scan on base
  `eb33cf5b`, both with the base scanner:
  - The strict V3A-05 scanner refuses (`MIML_MANIFEST_MISSING`) until the indexes are attested; that is owner item B3.
  - Pairs of path and fingerprint fall from 194 to 175.
  - 7 pairs are new. All 7 are in files listed in `MIML_DISCLOSURE/C4_REFERRAL_REGISTER_eb33cf5b.csv`, and all 7 are
    also present on C4's pushed remediation tip `e935648f`. They are C4's open residue in files it has partly
    corrected to locators, not something this integration introduced.
  - These are audit-work files, not part of a release tree. They remain C4's to finish.

## 6. Not run, and why

- `tests/test_aft.py`, `test_crawler_foundation.py`, `test_indiacode.py`, `test_opendata.py` and `test_pipeline.py`:
  the venv lacks `bs4`, `pdfplumber` and `pyarrow`. Installing packages needs approval, so nothing was installed.
- `tests/test_legal_audit_auth_ledger.py`: the ledger reader refuses on this platform, because Windows has no
  `O_NOFOLLOW`/`O_NONBLOCK`. This is a fail-closed design and was not altered.
- The MKR-2 heavy build, the S5-S9 rerun and the exclusive window are held for the owner. No signed-release pin
  exists yet.

## 7. Pins for verification

- Git: this branch's tip, as recorded in the closure register when pushed.
- HF `stream-a-mkr2`: `0be2b74d` (D-3). HF `main`: `f8a46dfa`, unchanged.
- Signed release: none yet. The MKR-2 build is held.
