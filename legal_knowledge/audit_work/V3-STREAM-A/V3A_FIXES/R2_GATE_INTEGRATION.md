# R2 gate integration: bind the MIML comparison index to the corpus, and run the gate early (2026-12-10)

**Owner instruction (2026-12-10).** Fix the integration gap behind the Stage 1 gate failure. Keep the fix focused: no
redesign, and no safeguard weakened. Codex verifies independently.

**Branch.** `claude/v3-r2-gate-integration`, cut from `claude/v3-stage1-mkr2d` (`cec3d57c`). This record covers the
build side only.

**C4's index-side work is merged.** C4's commit `c9ec86d0` (`origin/claude/v3-r2-b3-miml-index`) was merged as received,
on the coordinator's instruction. It adds `miml_public_reconcile.py`, `miml_public_eligibility.py` and their tests, plus
C4's P1 and P3/P5 work. None of C4's files were modified here.

**Not touched:**
- `tools/legal_audit/miml_release_gate.py`, owned by the P4 agent;
- the S8 gate call site (`stages.miml_disclosure_gate`, `s8_sign`);
- `miml_index_pin.py`, the C13-A4 producer and the MIML index tooling, owned by C4.

**How C4's code is used:**
- the release gate only through its library entry point (`stages.miml_disclosure_gate` → `miml_release_gate.run_gate`);
- the reconcile tool only through its CLI;
- the eligibility module only through `load_basis`.

## 1. The gap

C4 classified the 115 findings (`GATE_PRECHECK_FINDINGS_CLASSIFICATION_2026-12-10.md`). None of them is Manual residue.
Two causes account for them:
- the public comparison inventory was pinned to corpus revision `f8a46dfa`, but the release corpus is `2a9eeef4`;
  1,156 release texts have no inventory row;
- undocumented-provenance copies are excluded by rule.

Nothing in the build checked that the comparison index matched the corpus being built. The mismatch could only surface
at S8, about two hours into a build.

## 2. What changed

| File | Change |
| --- | --- |
| `app/kbuild/mimamsa_kbuild/miml_integration.py` (new) | Binding, eligibility basis, reconcile consumer, spec pin, drift check, early pre-check wrapper, coverage proof |
| `app/kbuild/mimamsa_kbuild/stages.py` | **S0**: binding (`MIML_BINDING.json`) and an S0 freshness rule. **S2**: reconcile as the stage's first step (`MIML_PUBLIC_RECONCILE.json`, `MIML_RECONCILE.json`). **S4**: pre-check as the stage's last step (`MIML_PRECHECK.json`). **S7**: coverage proof (`MIML_PRECHECK_COVERAGE.json`). **S9**: the S8 gate report's pins must equal the S0 binding; the S8 call site itself is unchanged |
| `app/kbuild/mimamsa_kbuild/cli.py` | `BUILD_RECORD.json` gains `miml`: binding, reconcile, pre-check and coverage summaries. A refused build records only the stages before the refusing one |
| `app/kbuild/tests/test_r2_gate_integration.py` (new) | Planted negatives (a)-(f) and the clean path (g). (a)-(d) run C4's **real** tool and eligibility rule on C4's own synthetic fixture. Also consumer hardening and coverage negatives |
| `app/kbuild/tests/miml_reconcile_stub.py`, `miml_eligibility_stub.py` (new) | Test stubs, in the real tool's report shape, for builds over the CP-1 fixture. The fixture mirror is not a content-addressed corpus cache, so the real tool would answer UNVERIFIED there |
| `app/kbuild/tests/conftest.py` | Session fixture that points the CP-1 fixture builds at the stubs through the DEVELOPMENT-only overrides |

No new record is shipped:
- the S2 and S4 records sit beside the stage outputs (in S4, beside `tree/`);
- the S7 record sits beside `release/`;
- S8 signs only `S7/release`.

### 2.1 Manifest binding at S0, before S1 (item 3)

`S0/MIML_BINDING.json` is an S0 output, so its sha256 is in S0's `STAGE.json`. S1's `previous_stage_manifest_sha256`
chains S0, and every later stage chains in turn. The binding holds:

- **`corpus_repo`, `corpus_revision` and their source.** With a pinned fetch plan they come from the plan's `canonical`
  repo@revision; for mkr2d that is `hariomahlawat/mimamsa-corpus@2a9eeef4…`. Without a plan they come from the single
  pinned HF input (fixture builds). Anything else is ambiguous and refuses.
- **`provenance_register_revisions`.** This is `miml_public_eligibility.load_basis(<repo>)["revisions"]`: the LF-normalised
  sha256 of `config/sources.yaml`, `config/restricted_material.json` and the C5 `source_copy_register.csv`. A missing,
  failing, empty or malformed result refuses with `BUILD_MIML_BINDING_UNVERIFIED`.
- **`comparison_index`.** Both private manifests are verified by `miml_index_pin.verify`, the gate's own verification.
  For each artefact the binding records `manifest_sha256`, `artifact_sha256`, `public_inventory_sha256` and the item
  count. It also records `pin_file_sha256` and `pin_source`.
  - The pin override is refused for a non-DEVELOPMENT release, as at S8.
  - A verification failure refuses with `BUILD_MIML_BINDING_UNVERIFIED`.
- **`eligibility_module`**: path, source and sha256 of the module.
- **`binding_sha256`** = sha256(canonical(core)). The core is the corpus repo@revision, the register revisions, both
  manifest shas, the pin file sha and both public-inventory shas.
- **`spec_pin`**.

**Spec pin.** A spec may pin the binding with this tool entry:

`{"name": "mimamsa_kbuild.miml_binding", "version": "1", "commit": null, "config_sha256": <binding_sha256>}`

This is the same pattern as the fetch-plan pin, so no schema change is needed. A mismatch refuses with
`BUILD_MIML_BINDING_MISMATCH`, and the details give the computed digest and fields.

**Drift.** Two checks refuse with `BUILD_MIML_BINDING_DRIFT` if the gate ran on another manifest, pin file or public
inventory than the bound one:
- the S4 pre-check;
- S9, which reads the S8 gate report.

**Resume.** Under the S0 freshness rule, a reused S0 without a binding in this format re-runs.

### 2.2 Reconciliation at the start of S2 (item 2, consumer)

**Stage chosen: the first step of S2.**

C4's tool needs `--cache`, the kbuild content-addressed HF cache (`trees/`, `index/`, `cas/`). It runs offline and
returns UNVERIFIED unless the revision's `data/text/` and `data/meta/` are fully cached. S1 fills that cache, so the
reconcile cannot run at S0. Of the two placements the coordinator offered, the end of S1 or the start of S2, the start
of S2 was chosen:
- S1 stays the pure network stage, with its resume and freshness rules unchanged;
- S2 is the first offline stage (it runs under the in-process network guard), and the reconcile comes before any S2
  conversion work. A refusal there lands long before S5 (about 20 min), S6 and S9 (about 26 min);
- the binding and spec pin still apply before anything is fetched. Only the comparison with the corpus waits for the
  cache.

**Command (pinned mode only):**

```
python -I tools/legal_audit/miml_public_reconcile.py --corpus-revision <bound revision> --repo <REPO> \
    --repo-id <bound repo> --cache <dir> --out S2/MIML_PUBLIC_RECONCILE.json
```

- `MIMAMSA_MIML_STORE` is passed in the environment.
- `<dir>` is `--hf-cache`. Fixture builds pass the fixture mirror instead, where the real tool would answer UNVERIFIED.
- No `--candidate-tsv`: C4 states only a pinned PASS clears.
- No `--extra-blobs`.
- No `--pin`: the pin resolves exactly as the gate's does, `MIMAMSA_MIML_PIN` or the committed pin.

**The build refuses with `BUILD_PUBLIC_INVENTORY_NOT_RECONCILED`** when the result is FAIL or UNVERIFIED, or when any of
these holds:
- the tool or the cache is missing;
- the tool exits other than 0/1/2, times out (1,800 s) or writes no JSON;
- a PASS cannot be proven, that is, the consumer finds any of:
  - `record_kind` is wrong;
  - the exit code and the result disagree;
  - `corpus_revision` or `repo_id` is not the bound one;
  - `inventory_source` is not `PINNED_INDEX_MANIFESTS`;
  - `counts` lacks `missing`, `stale`, `obsolete`, `restricted_in_inventory`, `unresolved` or `ineligible`;
  - a count is not an integer or `{reason: integer}`;
  - the top-level doc-id lists (`missing`, `stale`, `obsolete{…}`, `restricted_in_inventory`, `unresolved{…}`,
    `ineligible{…}`) do not match their counts;
  - **on PASS, any non-zero count** outside the reviewed informational set (`corpus_texts`, `eligible`,
    `inventory_rows`, `inventory_corpus_text_docs`, `not_in_scope`, `restricted`, `ineligible`). This covers a count
    this consumer does not yet know;
  - non-empty `fail_codes`;
  - `provenance_register_revisions` differs from the S0 binding;
  - `index_pins.{disclosure_index, fingerprints, pin_file_sha256}` differ from the authenticated values;
  - `public_inventory_sha256` differs from the authenticated inventories.

The refusal details, and `BUILD_RECORD.json`, carry:
- the counts;
- `fail_codes` and the tool's `code`;
- up to 10 doc ids per failing list, e.g. `RECONCILE_MISSING`, `RECONCILE_OBSOLETE_WITHDRAWN`.

The report is an S2 output and is hash-chained. `MIML_RECONCILE.json` records:
- the tool's path, source, sha256 and exit code;
- C4's `tool_sha256`;
- `corpus_tree_sha256`;
- `report_sha256`;
- the counts and the cache kind.

### 2.3 Early disclosure pre-check at S4 (item 4)

**Stage chosen: the end of S4, over `S4/tree`.**

The pre-check is the last step of `s4_bundle`, after `write_release_tree`. It runs before S5 (reference import, about 20
min on the corpus), S6, S7, S8 and S9 (about 26 min).

**Why S4.** S4/tree is the earliest output that holds every release unit derived from the corpus:
- `text/`: the S3 page-marker texts plus the C16 producer-derivative texts added in S4;
- `research/`, including `a4_provision_versions.jsonl`, the source of 6 of the 115 findings;
- `data/*.jsonl` records;
- `corpus-v2/` and `registers/`;
- `originals/`, needed for `MANUAL_FILE_COPY`. They will also receive P4's PDF text-layer scanning automatically, because
  the pre-check calls the same `run_gate`.

S3 holds only `text/`: no `research/`, no C16 derivative texts, no records and no originals. Its `v7/` reference texts
are never shipped.

**Same gate, same pins, same threshold.** The pre-check calls `stages.miml_disclosure_gate(spec, tree, "S4")`, the
unchanged function S8 uses. That gives it the same `run_gate`, store, pin resolution, pin-override rule and `fail_at`.
- Only the refusal codes are renamed for the early stop: `BUILD_MIML_PRECHECK_FAILED` and
  `BUILD_MIML_PRECHECK_UNVERIFIED`.
- Test (g) asserts that the pre-check and the S8 report have the same `gate_version`, the same `fail_at_words`, and the
  same manifest shas as the S0 binding.
- The S8 gate is unchanged and still mandatory.

**Coverage proof, enforced at S7 on every build:**
1. The pre-check records `tree_digest`: the digest of the sorted [path, sha256] pairs it scanned.
2. S7 requires the published S4 stage manifest's `tree/` outputs to have exactly that digest. This proves the published
   tree is the scanned tree.
3. S7 then classifies every file of `S7/release`, the tree S8 scans. Each file is either:
   - **byte-identical, at the same relative path, to a pre-checked unit.** The gate's result depends only on a unit's
     bytes and name, and archive and SQLite members expand from the same bytes, so S8's result for these files is the
     pre-check's result; or
   - **declared S8-only**, as listed in the table below.

   Any other file refuses with `BUILD_MIML_PRECHECK_COVERAGE`.

| S8-only unit | Why it cannot be pre-checked at S4 |
| --- | --- |
| `accelerators/*` | Built in S6 from the S5 reference site: text store, lexical index, knowledge and graph rows. Their text derives from the pre-checked `text/` units, but not byte for byte. C4 found that all 18 text-store findings were byte copies of flagged `text/` files |
| `KNOWLEDGE_RELEASE.json`, `SHA256SUMS` | S7 manifests (hashes, counts, descriptors) |
| `CHANGES.json`, `RELEASE.json` | DELTA only: the S7 change list and the delta v1 manifest. A FULL build ships the S4 `RELEASE.json`, which is byte-identical and pre-checked |

On the CP-1 fixture build:
- `uncovered` = 0;
- every S4/tree file is byte-identical in the release;
- the S8-only set is exactly `accelerators/*`, `KNOWLEDGE_RELEASE.json` and `SHA256SUMS`.

## 3. Tests

All test runs use `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider` with a basetemp under `<SCRATCH>`.

| Suite | Base `cec3d57c` | This branch |
| --- | --- | --- |
| `app/kbuild/tests` (full) | 395 passed, 1 skipped | **444 passed, 1 skipped**. That is the 395 base tests unchanged, all passing, plus 49 new tests in `test_r2_gate_integration.py` (40 at `c059ed5b`, plus 9 for G4 and G5) |
| `tests/test_miml_release_gate.py`, `test_miml_disclosure_check.py`, `test_miml_leak_guard.py` | 50 passed, 1 skipped | Same gate code; included in the next row |
| The three gate modules above plus C4's `tests/test_miml_public_reconcile.py` | n/a | **63 passed, 1 skipped**: 50 gate tests plus C4's 13 |

No existing test was modified or weakened. `conftest.py` only gains a session fixture that sets the stub overrides.

**Planted negatives and the clean path.** Rows marked "real" run C4's `miml_public_reconcile.py` and
`miml_public_eligibility.py` through kbuild's consumer, on C4's `tests/test_miml_public_reconcile.Fixture`: a
synthetic corpus revision, cache, registers and store, with indexes built and pinned.

| Id | Test | Planted negative → expected |
| --- | --- | --- |
| – | `test_real_clean_pass_is_recorded` (real) | Reconciled inventory → PASS, recorded with the report hash |
| (a) | `test_a_document_admitted_after_the_inventory_refuses` (real) | The inventory is pinned at REV1; REV2 adds a document → `missing` = 1 → `BUILD_PUBLIC_INVENTORY_NOT_RECONCILED` with doc id. After the rebuild and re-pin → PASS |
| (a) | `test_a_full_build_stops_at_s2` (stub, whole build) | Same class end to end. The build refuses at S2: S1 is published, S2 and S3 are not, and `BUILD_RECORD` carries the counts and the S0 binding |
| (b) | `test_b_source_correction_is_stale_and_refuses` (real) | New text → `stale` and `obsolete.superseded_version` → refuse |
| (c) | `test_c_withdrawal_is_obsolete_and_refuses_until_repinned` (real) | Document withdrawn → `obsolete.withdrawn` → refuse. After the re-pin → PASS |
| (d) | `test_d_provenance_class_change_refuses` (real) | The raw copy becomes `PROVENANCE_UNDOCUMENTED` in the C5 register → `obsolete.now_ineligible` → refuse. After the rebuild → PASS, with `ineligible` recorded |
| (d) | `test_d_register_change_after_s0_refuses` (real) | A register file changes between S0 and S2 → the register revisions differ → refuse. A spec pinned to the old binding refuses at S0 |
| – | `test_real_tool_without_the_revision_cached_is_unverified` (real) | Revision not cached → UNVERIFIED → refuse |
| (e) | `test_e_precheck_catches_a_planted_shingle_before_s5` | 14-word synthetic residue in a `text/` unit of the S4 tree → `BUILD_MIML_PRECHECK_FAILED` at S4. S5-S9 are instrumented and never start. No words appear in the refusal |
| (e) | `test_e_precheck_unverified_index_refuses_at_s4` | No store → `BUILD_MIML_PRECHECK_UNVERIFIED` |
| (f) | `test_f_spec_pin_mismatch_refuses_and_match_passes` | Wrong `config_sha256` → `BUILD_MIML_BINDING_MISMATCH`. The correct one → `MATCH` |
| (f) | `test_f_pin_file_change_changes_the_binding` | Changed pin file → a spec pinned to the old binding refuses |
| (f) | `test_f_drift_between_s0_and_a_gate_run_refuses` | Altered bound manifest → `BUILD_MIML_BINDING_DRIFT` at the pre-check, and in the S8-report drift check |
| (g) | `test_g_clean_build_binds_prechecks_and_proves_coverage` | Whole clean build: S0 binding chained into S1; S2 reconcile PASS, chained, with the report hash; pre-check PASS with S8's gate, threshold and pins; coverage `uncovered` = 0; `BUILD_RECORD.miml` |

**Consumer hardening:**
- `test_consumer_refuses_what_it_cannot_prove`, 15 cases, each a malformed or inconsistent stub report:
  - revision not cached;
  - an unknown non-zero count on PASS;
  - `fail_codes` present on PASS;
  - `CANDIDATE_TSV` mode;
  - wrong revision;
  - wrong repo;
  - index pins of another index;
  - null index pins;
  - another public inventory;
  - other register revisions;
  - lists inconsistent with counts;
  - missing counts;
  - exit/result mismatch;
  - crash exit;
  - wrong `record_kind`.
- `test_missing_tool_or_cache_is_unverified`.
- `test_committed_paths_are_c4s`.
- `test_committed_eligibility_basis_binds_c4s_registers`: the real `load_basis` over this repository's registers.
- `test_overrides_refused_for_non_development_release`.
- `test_s0_refuses_without_an_authenticated_index_or_basis`.
- `test_s0_without_a_binding_is_not_fresh`.
- G5:
  - `test_g5_fixture_source_classification`;
  - `test_g5_real_revision_with_an_override_refuses_even_when_development` (2 cases: the eligibility override refuses
    at S0, the reconcile override at S2);
  - `test_g5_reconcile_override_refused_when_s2_sees_an_hf_cache`;
  - `test_g5_whole_build_with_an_hf_cache_refuses_overrides_at_s0`;
  - `test_g5_fixture_build_allows_overrides_and_records_them`;
  - `test_g5_real_revision_without_overrides_records_committed`.
- G4: `test_g4_cache_coverage_counts`.
- The "real" (a)-(d) tests now run C4's tool and module with source `COMMITTED`: the overrides are unset there.

**Coverage negatives.** `test_coverage_refuses_a_unit_the_precheck_did_not_scan`, 3 cases:
- a unit added after S4;
- a modified unit;
- a published tree that differs from the scanned tree.

**Data used.** Synthetic only: the conftest synthetic store (invented words), C4's synthetic fixture and toy
inventories. No Manual text. The tests never open the private store.

## 4. Assumptions (conservative, reversible)

1. **Stubs in CP-1 fixture builds only (G5 closed in code).** The fixture builds (the session `built` build, CLI
   determinism, delta and site tests) use stubs through `MIMAMSA_MIML_RECONCILE_TOOL` and
   `MIMAMSA_MIML_ELIGIBILITY_MODULE`. These overrides are accepted only when **both** of the following hold:
   - the release is DEVELOPMENT-signed (otherwise `BUILD_MIML_RECONCILE_OVERRIDE` or `BUILD_MIML_ELIGIBILITY_OVERRIDE`);
   - the corpus source is the CP-1 fixture mirror (otherwise **`BUILD_MIML_OVERRIDE_REAL_SOURCE`**, whatever the
     signing mode, because the real Stage 1 release is itself DEVELOPMENT-signed).

   `miml_integration.fixture_source` makes the same split S1 does. A build counts as a fixture build only if:
   - the spec pins no fetch plan (`mimamsa_kbuild.fetch_plan`);
   - no plan was loaded;
   - no `--hf-cache` is in use;
   - every pinned HF input is the CP-1 fixture repository (`owner/fixture-corpus`).

   Anything else is a real source. S0 records the result as `corpus_source` (`FIXTURE_MIRROR` or `REAL_PINNED`). S2
   re-checks independently: the reconcile override is accepted only if the binding says `FIXTURE_MIRROR` **and** S2
   itself sees no HF cache and no plan pin. The override's source and sha256 are recorded, and C4's committed files
   record as `COMMITTED`.

   **In-process test seam.** `miml_integration.TEST_SEAM` defaults to `None`, and nothing in the package sets it; a
   test asserts this. No CLI flag, environment variable or spec reaches it, so only Python code that imports the module
   can set it. `conftest.py` sets it to the stubs for the in-process test builds. This covers the existing synthetic
   real-layout builds in `test_s3a.py`: they pin the real repository name, but with fake revisions over a fake HF
   transport, so they correctly count as real sources for the environment rule. The seam is DEVELOPMENT-only, and the
   build records it as source `TEST_OVERRIDE`. CLI child-process fixture builds use the environment overrides, which
   also record `TEST_OVERRIDE`; one label keeps in-process and CLI fixture builds byte-identical, and the recorded path
   and sha256 identify the stub file.
2. **Inventory hash per artefact in the stub only.** The conftest synthetic store records different inventory hashes in
   its two artefacts, so the stub reports `public_inventory_sha256` per artefact. The consumer accepts either form only
   if it equals the authenticated value(s). The real tool reports one string, and FAILs when the two differ.
3. **No existing spec was edited.** mkr2d is owner-pinned. Pinning its binding is a later, explicit spec change: run S0,
   review `binding_sha256`, then add the tool entry. That changes the spec sha.
4. **What is pinned.** The reconcile report's bytes and the tool's hash are recorded, not pinned. Every value the report
   must agree with is pinned in the binding.
5. **The merge brings C4's P3 changes to the build inputs.** Merging `c9ec86d0` brings C4's P3 changes to
   `C13-A4-STATUTORY/records/PROVISION_VERSIONS_C13.jsonl`, an S1 build input, as the coordinator directed. A Stage 1
   build from this branch therefore includes them.

## 5. For Codex's independent verification

**What each check guarantees:**

| Check | Guarantees | Does not guarantee |
| --- | --- | --- |
| S0 binding | The corpus repo@revision, the eligibility register revisions and the authenticated index digests are fixed before S1, chained into every stage manifest, and recorded in `BUILD_RECORD`. With a spec pin, any change refuses at S0 | That `load_basis` names every register that matters (C4's) |
| S2 reconcile consumer | No conversion and no later stage runs unless C4's tool, in pinned mode, reports PASS with every failing list empty, on the bound revision, the bound register revisions and the authenticated index the gate uses | That the tool's buckets are computed correctly (C4's; covered by its 13 tests and the "real" rows above) |
| Drift (S4, S9) | The pre-check and the S8 gate ran on the bound manifests, pin file and public inventories | – |
| S4 pre-check | Every unit of S4/tree (all release units except the S8-only ones) passes the identical gate before S5 starts | Accelerator content (checked at S8 only) |
| S7 coverage | Every unit S8 scans is byte-identical, at the same path, to a pre-checked unit, or is declared S8-only. The published S4 tree is the scanned tree (digest) | – |

**Residual gaps:**
- **G1. S8-only accelerators.** A finding that exists only in `accelerators/*` surfaces at S8, not at S4.
- **G2. The reconcile child process is not network-confined.** The in-process network guard does not cover it. The tool
  is offline by design (C4).
- **G3. Corpus-scale cost is unmeasured.** No corpus-scale runs were allowed. The pre-check scans S8's scope minus the
  accelerators, so expect roughly the S8 gate's time again.
- **G4. The current shared cache is incomplete, so the build would stop at S2 as UNVERIFIED.** The real reconcile is
  UNVERIFIED unless the hf-cache holds *every* blob it reads at the revision: `data/text/<doc>.txt`,
  `data/meta/<doc>.json` and the `data/` admission manifests. kbuild passes no `--extra-blobs`.

  `miml_integration.cache_coverage(cache, repo_id, revision)` is a new read-only check: no network, counts only, and
  hashes are not recomputed. It was run on 2026-12-10 against the existing mkr2 shared cache (`<BUILD>/v3mkr2/cache`)
  at `2a9eeef4`:

  | Blob group | Listed | Held | Not held |
  | --- | --- | --- | --- |
  | `data/text` | 5,481 | 5,471 | **10** |
  | `data/meta` | 5,481 | 5,480 | **1** |
  | Admission manifests | 7 | 7 | 0 |

  - None of the 11 blobs that are not held has an index entry; the fetch plan never fetched them.
  - 1 text and its meta belong to one document that is in the restricted-material register, so it is excluded by
    design.
  - The other 9 texts are judgments not in the plan.

  As things stand, a real build would refuse at S2 with UNVERIFIED (`CORPUS_BLOB_NOT_CACHED`). That is fail-closed.
  The remedy is a decision for C4 and the coordinator. Either the S1 fetch plan widens to the full `data/text/` and
  `data/meta/` prefixes, or C4's tool treats restricted, unfetched texts explicitly. This branch does not change either.
- **G5 (closed in code).** See assumption 1. A real pinned-revision build refuses either override at S0 or S2 with
  `BUILD_MIML_OVERRIDE_REAL_SOURCE`. `BUILD_RECORD.miml` records `source: COMMITTED` for C4's files.
- **G6. A resumed build does not re-run S0** when only the store or pins change. S2 then refuses a report that disagrees
  with the binding, S4 and S9 refuse drift, and S8 re-verifies.
- **G7. The real store must record one inventory in both artefacts.** Otherwise C4's tool FAILs
  (`INDEX_PUBLIC_INVENTORIES_DIFFER`) and the build refuses.

**How to reproduce:**
1. Check out `claude/v3-r2-gate-integration`.
2. Run `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider app/kbuild/tests/test_r2_gate_integration.py --basetemp <SCRATCH>/pt -v`.
   The `built` fixture needs the .NET SDK.
3. Inspect `<basetemp>/build-a0/build/B-20261127-cp1-fixture/`:
   - `S0/MIML_BINDING.json`;
   - `S2/MIML_RECONCILE.json` and `S2/MIML_PUBLIC_RECONCILE.json`;
   - `S4/MIML_PRECHECK.json`;
   - `S7/MIML_PRECHECK_COVERAGE.json`;
   - `BUILD_RECORD.json` → `miml`.
4. Run independent negatives with C4's `Fixture`: change the synthetic corpus and call `miml_integration.s2_reconcile`
   with the real tool, as the "real" tests do. Or plant any file in a copy of `S7/release` and call
   `miml_integration.coverage`.
