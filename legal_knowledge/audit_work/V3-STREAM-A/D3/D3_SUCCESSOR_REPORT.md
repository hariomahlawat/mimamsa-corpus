# D-3: governed successor generation in which G06 binds the served derivative (prepared 2026-12-08)

**Status: PREPARED, NOT PUBLISHED.** No HF write, no push, no merge. Nothing under `app/` was changed. The existing
generations (`e4732b81`, `95dfc4c6`), their pins and the build trees were only read. No legal authority was promoted,
and no acceptance oracle was changed. Local paths are written as `<REPO>`, `<SCRATCH>` (the D-3 scratch root on C:),
`<BUILD>` (the corrected MKR-2 build `B-20261208-mkr2c-78d21136`) and `<CACHE>` (the MKR-2 HF cache).

The report implements the owner decisions of 2026-12-08:
- D-3 option B (G06 binds the served derivative);
- D-4 option B (leave the 628 route B v1 records; add a pointer);
- D-5 option C (pin PyMuPDF, record the runtime, read pinned inputs from git blobs, `-text`);
- R2 option B, producer side.

R2 follows the coordinator's correction of the same day: the extraction runtime is recorded **only** in GENERATION.json
`pinned_inputs.tools`. Nothing was added to any receipt.

## 1. Results in brief

| Item | Result |
|---|---|
| New generation | **`CG-20261208-streama-c14-ef6a2cc9`** |
| GENERATION.json sha256 | **`d851930863f3f414e4948592972f4ee98a9cc86819e0af5ad530de90fab82953`** |
| Producer | route B **1.2.0** (`P2/build_route_b.py --d3-successor`), commit **`169d43a7`**, PyMuPDF 1.26.6 / MuPDF 1.26.11, CPython 3.13.14, zlib 1.3.1 |
| Eligible copies (G06 applies) | 1,069. G06 now binds the served text for all 1,069 (was 956) |
| **Copies whose G06 binding changes** | **113**, all the page-OCR copies (native text layer unreadable); each gets admission revision 3 under `c16-admission` 1.2 |
| Decisions | unchanged for all 2,383 copies (same population, same effective decision and eligibility) |
| Receipts | 10,141 = the predecessor's 10,028 re-issued + 113 G06 revision-2 receipts (rule 2.0) |
| Strict validation (unchanged validator) | `strict_valid: true`; 0 exchange, identity and receipt issues; 6,821 SITE_VERIFIED, 3,207 ASSERTED_BOUND |
| Schema validation of every record | 0 errors over 1 manifest, 2,383 identities, 3,748 admissions and 10,141 receipts |
| D-3 checks (`P2/d3_successor_checks.py`) | ok. Also, for all 1,069 the rule's selection equals the text the corrected build serves |
| Second build from scratch | see section 7 |
| 1.1.0 regression | the modified tool in 1.1.0 mode reproduces `95dfc4c6` byte for byte (`check: OK`) |
| 60 image-OCR refusals | all 60 are one class, a build/consumer scope effect on **ineligible** copies; **no producer defect** (section 4) |
| HF | dry-run plan only, batch `d3_2026-12-08`, parent `78d21136` (section 8) |

## 2. Which derivative each eligible copy serves (corrected build bundle, read only)

The tool is `d3_reconcile.py`, and its outputs are `SERVED_DERIVATIVES.jsonl` (1,069 rows) and
`RECONCILIATION_SUMMARY.json`. Method:
- For each eligible effective admission of `95dfc4c6` in `<BUILD>/S8/bundle/corpus-v2`, it hashes the text the
  release serves for the document (`text/<doc_id>.txt`).
- It matches that hash to the identity's declared derivatives and to the derivative the G06 receipt names.
- The document record's copy sha256 equals the admission's copy for all 1,069.

| Served derivative | G06 receipt names | v1 `text_method` | Copies |
|---|---|---|---|
| page-rederive (`c15-candidate-v7-pagelist/page-rederive-1`) | the same | `pdf_text` | 763 |
| page-rederive | the same | `ocr` (C14 OCR or producer OCR-layer pages inside the v7 text) | 193 |
| **page OCR** (`v3a-page-ocr/tesseract-eng-psm1-300dpi-1`) | **page-rederive (native layer)** | `ocr` | **113** |

- **956** G06 receipts bind the served text today; **113** do not. Those 113 are exactly the WP-2 inventory
  (`WP2/WP2_INVENTORY.jsonl`).
- The selection rule below, computed from the identity alone, picks the served text for **1,069 of 1,069**.

## 3. The G06 rule change (gate definition in the admission revision record)

**Rule text** (G06 rule 2.0, `streama-route-b-g06` version 2.0; admission rule set `c16-admission` 1.2). It is stored
verbatim in the producer configuration (`producer_config/<config_sha256>.json`, field `g06_rule.text`), which
GENERATION.json and every receipt bind by `config_sha256` (`7ce61dd6…`):

> G06 rule 2.0 (owner decision D-3, 2026-12-08): G06 binds the text derivative the document actually serves. Served
> derivative: the page-OCR derivative (v3a-page-ocr/tesseract-eng-psm1-300dpi-1) where route B declares it because the
> native text layer is unreadable (vocabulary overlap with the complete 300-dpi page OCR below 0.5); otherwise the
> page-rederive derivative (c15-candidate-v7-pagelist/page-rederive-1). G06 PASS: the served derivative's bytes hash to
> the receipt's derivative_sha256, split into exactly one [[page N]] unit per physical page with text on at least one,
> and the receipt lists each unit's sha256; for page-rederive every unit also equals the v7 page_text_sha256; for page
> OCR the bytes are the pinned page-OCR register's text with no failed page. Non-served derivatives stay declared with
> their processing history (native provenance).

**Admission revision record.** For each of the 113, the successor adds revision 3:
- it supersedes the effective revision 2 (the P2-3 relevance review);
- `decided_by` is `AUTOMATED_RULE v3-streamA-route-b`, and `rule_set` is `c16-admission` 1.2;
- decision, eligibility and the other nine gates are identical to revision 2.

Its `reasons` carry the rule change, which derivative is served (with its overlap value), and which native derivative
is retained (with the superseded receipt). Example:
- "D-3 admission revision (owner decision 2026-12-08): rule set c16-admission 1.2 changes the G06 gate definition to G06
  rule 2.0, which binds the derivative the document actually serves"
- "served derivative: page OCR 461ec6fa512101ac (…), 2 pages; the native text layer is unreadable (vocabulary overlap
  0.07 < 0.5)"
- "native page-rederive derivative 3f6519e89a9f8ad6 retained with its processing history; G06 rule 1.0 verified it
  (receipt 80ff7432…, superseded by the rule 2.0 receipt 52e6e79c…)"

**Receipts.** The new G06 receipt is revision 2 of the copy's G06 chain:
- its `supersedes_receipt_sha256` is the rule 1.0 receipt, and `rule` is `streama-route-b-g06` 2.0;
- `derivative_sha256` is the page-OCR text, and the payload holds that text's per-page unit hashes;
- the receipt kind stays DERIVATIVE_VERIFICATION, so Contract 2.1 is unchanged.

The rule 1.0 receipt, which names the native derivative, stays in the generation, and revision 2 still references it.

**Native derivative provenance preserved.** For all 280 identities that declare both derivatives (113 eligible, 167
held or rejected):
- the native page-rederive derivative stays in `text_derivatives`, and its bytes stay under `derivatives/`;
- its `EXTRACT_TEXT` step begins "G06 rule 2.0: retained, not served. native text layer unreadable (vocabulary overlap
  0.02 with the page OCR, threshold 0.5); kept with its provenance; G06 rule 1.0 verified it (revision 1 receipt)."
- the page-OCR `OCR` step begins "G06 rule 2.0: served derivative."

**Scope choice (open question Q1).** The new revision is issued only where the binding changes (113). For the other
956, the rule 1.0 receipt already binds the derivative that rule 2.0 selects, and `d3_successor_checks` verifies this
for every eligible copy. This avoids re-issuing 956 unchanged decisions, in the spirit of D-4.

## 4. Image-OCR reconciliation (the 60 `C16_IMAGE_OCR_DERIVATIVE_MISSING` copies)

Sources:
- the site verdicts `<BUILD>/S5/site/generations/R16-mkr2c-78d21136-20261208-a291a55b/c16/verdicts.json`;
- the bundle exchange;
- the S1 `INVENTORY.json`;
- the cached HF tree listing at `78d21136`, with blob ids recomputed from the local byte-identical stage of `95dfc4c6`;
- the committed `P2/IMAGE_OCR_REGISTER.jsonl`.

Full table: `IMAGE_OCR_RECONCILIATION.jsonl` (60 rows: doc_id, sha256, cause, disposition, and the evidence columns).

**Why each is refused.** All 60 have an ineligible effective admission:

| Effective decision | G07 result | Copies |
|---|---|---|
| HELD_RELEVANCE_UNRESOLVED | PASS | 35 |
| REJECTED_NON_RELEVANT | PASS / NOT_RUN | 14 / 1 |
| HELD_OCR_REQUIRED | PASS / NOT_RUN | 4 / 5 |
| HELD_IDENTITY_UNRESOLVED | NOT_RUN | 1 |

- Every one is refused as `C16_SUBJECT_NOT_SERVABLE`, and none is served, because no eligible admission exists.
- `C16_IMAGE_OCR_DERIVATIVE_MISSING` is an additional byte code. It has no effect on service.

**For every one of the 60:**
- **Derivative in the producer generation.** Every DONE image-OCR derivative is in `image_ocr/` of `95dfc4c6` at
  `78d21136`: 2,237 of 2,237 files, sha256 and git blob id verified. It is also in the D-3 successor.
- **Identity names it correctly.** Every DONE occurrence's `ocr_derivative_sha256` equals the pinned image-OCR register
  row for that copy, sequence and image hash.
- **Receipt.** There is none: an ineligible effective admission carries no receipts by rule, and nothing names a wrong
  derivative.
- **S1 fetch.** `release.c16_derivative_needs` collects derivatives of eligible copies only. S1 fetched only those
  image-OCR texts that an eligible copy shares (the bundle holds `fetched + missing = all` for all 60). The importer's
  `byte_issues` then runs the image-OCR check on **every** copy, eligible or not.
- **Population.** Of the 504 copies with DONE images:
  - 358 eligible: none flagged;
  - 146 ineligible: 60 flagged, and 86 not flagged only because every one of their image-OCR texts is shared with an
    eligible copy.

| Cause class | Copies | Disposition |
|---|---|---|
| `BUILD_SCOPE_INELIGIBLE_COPY_NOT_SHIPPED` (consumer/build) | **60** | **No producer defect.** Nothing to fix in the successor. Reported as importer change request IR-2 |
| producer defect | 0 | n/a |
| unexplained | 0 | n/a |

So the D-3 rule needs no image-OCR provision: no eligible copy lacks an image-OCR derivative, and no eligible copy's
served text is image OCR. Image-OCR texts enter G07 occurrences, not G06.

## 5. Route B 1.2.0 successor mode (`P2/build_route_b.py --d3-successor`)

The mode is opt-in. Without `--d3-successor` the tool behaves exactly as before; regression evidence is in section 7.

**Same as `95dfc4c6`:**
- population, inputs, decisions and gate results;
- derivatives stored by their own sha256;
- the processing history.

**What changes:**
1. **G06 rule 2.0** and the 113 revisions (section 3).
2. **Native provenance tags** in the processing history (section 3).
3. **Extraction runtime (R2, D-5).** GENERATION.json `pinned_inputs.tools` gains exactly
   `{"name": "PyMuPDF", "version": "1.26.6", "commit": null, "config_sha256": null}` and
   `{"name": "MuPDF", "version": "1.26.11", "commit": null, "config_sha256": null}`. The values come from the running
   module (`pymupdf.VersionBind` and `VersionFitz`).
   - The importer reads these entries (`pdf_images.extraction_runtime_state`). Both present with the verified pair
     gives VERIFIED; any other combination gives UNVERIFIED; neither gives UNRECORDED.
   - The tool refuses to run unless PyMuPDF is 1.26.6. `P2/requirements-producer.txt` pins `pymupdf==1.26.6`; the
     repository-wide `requirements.txt` keeps 2.1 for the crawler.
   - The full runtime (Python, zlib, PyMuPDF, MuPDF) is also in `D3_SUCCESSOR_REPORT.json`.
   - No receipt carries any new field: GATE_RECEIPT_ARTEFACT_SCHEMA is closed. A schema probe confirms that a
     top-level `extraction_library` in GENERATION.json would also fail validation (`additionalProperties violated`).
4. **D-4 predecessor pointer.** The manifest schema is closed at every level, so the machine-readable record lives in
   the producer configuration:
   - GENERATION.json binds the configuration (`tools[0].config_sha256`), and so does every receipt;
   - it is published content-addressed at `producer_config/7ce61dd6….json`;
   - its `succession` field holds `predecessor_generation` (`95dfc4c6`: manifest sha256, HF repo, revision `78d21136`,
     path) and `original_generation` (`e4732b81`: `0591ee5b…`, `2a9eeef4`);
   - it also holds `supersedes: [95dfc4c6, e4732b81]` and `route_b_v1_records` (628, cite `e4732b81`, left unchanged
     per D-4 option B);
   - both predecessors are also pinned in `pinned_inputs.hf` ("predecessor generation …" and "original generation …").
5. **Pinned inputs from git blobs (D-5).**
   - Every repository input is read with `git show <commit>:<path>` at `--input-commit`, which must equal the producer
     commit. The inputs are:
     - the restricted register and the page-rederive configuration;
     - the P1 binary register;
     - the relevance, decorative, image-OCR and page-OCR registers and summaries.
   - A file passed explicitly is refused unless its bytes equal the blob.
   - The committed `IMAGE_OCR_SUMMARY.json` pins the CRLF rendering of the LF register (WP-2 R-1). 1.2.0 hashes the LF
     blob, checks the summary binding through the deterministic CRLF rendering, and records this in the configuration
     (`image_ocr_register_binding`). The committed files are untouched.
6. **New generation id.** `CG-20261208-streama-c14-<8 hex>`. The hash covers the inputs, both predecessor manifests and
   the tool version.

**`.gitattributes` (D-5).** Commit `43b6c75a` adds `-text` for the seven pinned registers (P1 `BINARY_REGISTER.jsonl`;
P2 `RELEVANCE_DECISIONS.jsonl`, `DECORATIVE_IMAGES.json`, `IMAGE_OCR_REGISTER.jsonl`, `IMAGE_OCR_SUMMARY.json`,
`PAGE_OCR_REGISTER.jsonl`, `PAGE_OCR_SUMMARY.json`).
- The commit changes only `.gitattributes`.
- The blob ids of all seven paths are identical before and after: `2c3920c0…`, `85628600…`, `eef481ce…`, `a1677281…`,
  `68026121…`, `34f0c7ba…`, `fa708d18…` (`git ls-tree` at `ba687f5b` and `43b6c75a`).
- The working tree now holds the blob bytes. The test `test_pinned_registers_are_byte_exact_in_this_checkout` checks
  this.
- `restricted_material.json` was already `-text`.

## 6. Negative and positive tests (`P2/test_route_b_d3.py`, 26 tests)

**Negative cases, each refused or caught:**

| Case | Result |
|---|---|
| G06 receipt naming a derivative that is not the served text | `D3_G06_NOT_SERVED` |
| served derivative bytes not hashing to the receipt | `D3_SERVED_BYTES_MISMATCH` |
| served derivative absent | `D3_SERVED_BYTES_MISSING` |
| receipt units not those of the served bytes | `D3_SERVED_UNITS_MISMATCH` |
| missing native-provenance record (no step, or no retained-why note) | `D3_NATIVE_PROVENANCE_MISSING` |
| native bytes absent | `D3_NATIVE_BYTES_MISSING` |
| changed binding without a 1.2 revision record | `D3_REVISION_RECORD_MISSING` |
| G07 receipt in a generation that does not record the extraction runtime, including PyMuPDF without MuPDF | `D3_G07_RUNTIME_UNRECORDED` and `D3_EXTRACTION_RUNTIME_MISSING` |
| extraction runtime recorded, but not the pinned versions | `D3_EXTRACTION_RUNTIME_UNPINNED` |
| generation without the predecessor pointer (no succession record, or predecessor not pinned) | `D3_PREDECESSOR_POINTER_MISSING` |
| unresolvable receipt config | `D3_RECEIPT_CONFIG_UNRESOLVED` |
| rule selection disagreeing with the served bundle text | `D3_RULE_DISAGREES_WITH_BUNDLE` |
| pinned input read from a CRLF working tree | `pinned_input` refuses ("differs from its git blob"); the blob reader returns the LF bytes |
| image-OCR summary CRLF binding outside D-3 mode | refused |

The brief asked for a test of "a G07 receipt without extraction_library". Per the coordinator's correction, the runtime
lives only in GENERATION.json, so the test is "G07 receipts in a generation without the recorded runtime".

**Positive cases:**
- a consistent successor;
- a native-served copy (no revision needed);
- a bundle agreement;
- the G06 revision-2 receipt is schema- and payload-valid, with no extra field;
- the runtime entries match the running module;
- successor ids differ from both predecessors, and 1.1.0 ids are unchanged;
- the selection rule agrees between the producer and the checker;
- the checkout is byte-exact;
- the requirements pin PyMuPDF;
- `D3_STAGE=<stage>` also checks the real generation (1,069 eligible, 113 changed): passed.

**Suite run:** `P2/test_route_b_d3.py`, `P2/test_hf_wp2_batch.py`, `P2/test_hf_receipts_transport.py`,
`P2/test_cover_metadata.py` and `WP2/test_wp2.py` give **88 passed**, with the real-stage test enabled.

## 7. Validation and reproduction evidence

| Check | Tool | Result | File |
|---|---|---|---|
| Strict contract validation and site simulation (unchanged) | `WP2/wp2_validate_generation.py` | `strict_valid: true`; 0 issues; 6,821 SITE_VERIFIED, 3,207 ASSERTED_BOUND; S1 needs 2,808, finds 2,808. The 113: G06 SITE_VERIFIED 113 (through the page-OCR text), 113 SITE_VERIFIABLE | `VALIDATION_D3_SUCCESSOR.json` |
| Every record against the c16 schemas | `d3_schema_check.py` | 0 errors (1 + 2,383 + 3,748 + 10,141 records) | `SCHEMA_CHECK.json` |
| D-3 properties, with the served-text cross-check against `<BUILD>` | `P2/d3_successor_checks.py --bundle` | ok: 1,069 eligible, 1,069 G06 bind the served text, 1,069 agree with the bundle, 113 binding changes, 280 retained derivatives, 407 G07 receipts with the runtime recorded | `D3_CHECKS.json` |
| Only intended differences from `95dfc4c6` | `d3_compare_generations.py` | `only_intended_differences: true` (see the list below) | `COMPARISON_PREDECESSOR_SUCCESSOR.json` |
| Default and 1.1.0 behaviour unchanged | route B at `169d43a7` in 1.1.0 mode with the WP-2 inputs, reported commit `0fe8f519`, `--check` against the `95dfc4c6` stage | `check: OK`, 0 differences | (run log in `<SCRATCH>`) |
| Second build from scratch | the same command into an empty directory (fresh git archive, fresh stage) | see below | |

The comparison with `95dfc4c6` found:
- all 2,383 identities equal except generation, commit and tags;
- all 3,635 predecessor admissions equal except ids and receipt references, plus 113 rule-2.0 revisions;
- 0 decisions changed;
- 10,028 receipts equal except generation, config, producer and the G05/G10 hashes, plus 113 new G06 rule-2.0 receipts;
- derivatives, image-OCR and page-OCR texts identical.

**Second build from scratch: byte-identical.** Build 2 ran the same command into an empty work directory, with a
fresh `git archive` of `169d43a7` and a fresh stage.
- `sha256sum -c D3_SUCCESSOR_SHA256SUMS` passes for all 14,989 files in both build 1 and build 2. The 14,990th file
  is the stage's own `SHA256SUMS`.
- GENERATION.json sha256 is `d8519308…` in both builds.
- The stage `SHA256SUMS`, `D3_SUCCESSOR_REGISTER.jsonl` (sha256 `21674f8d…`) and `D3_SUCCESSOR_REPORT.json` are
  identical between the builds.

The producer writes the stage `SHA256SUMS` with the platform line ending (CRLF on Windows). The git-held
`D3_SUCCESSOR_SHA256SUMS` is the same content with LF endings (sha256 `d59ee560…`), as for WP-2's
`SUCCESSOR_SHA256SUMS`, so `sha256sum -c` reads it directly. `hf_branch_write.py` parses either form, and the plan
records the hash of the LF file.

**Command recipe.** Run from `<REPO>`, one line each, with `<PY126>` a Python with PyMuPDF 1.26.6:

```
<PY126> -I legal_knowledge/audit_work/V3-STREAM-A/WP2/reproduce_route_b.py --repo <REPO> --commit 169d43a7028e91b0c919828df9ed9097f771b0b6 --workdir <SCRATCH>/build -- --index <INDEX f8a46dfa> --cas <C14 CAS> --v7-records <CACHE>/cas/f4/f4f1e4c3… --v7-pages <CACHE>/cas/92/929c58b4… --out <SCRATCH>/build/stage --register-out <SCRATCH>/build/D3_SUCCESSOR_REGISTER.jsonl --image-ocr-dir <IMAGE_OCR_DIR> --page-ocr-dir <PAGE_OCR_DIR> --successor-of <CACHE>/cas/e7/e7cb8225… --predecessor-hf-revision 78d211362c7b41e16929c8e9497c3d5a82b6eaf6 --original-generation <CACHE>/cas/05/0591ee5b… --original-hf-revision 2a9eeef413b85f845af8b34748a2db59d4754906 --d3-successor --input-repo <REPO> --input-commit 169d43a7028e91b0c919828df9ed9097f771b0b6
cd <SCRATCH>/build/stage && sha256sum -c <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/D3_SUCCESSOR_SHA256SUMS --quiet
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/d3_successor_checks.py --repo <export> --stage <stage> --bundle <BUILD>/S8/bundle --out D3_CHECKS.json
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/D3/d3_compare_generations.py --predecessor <95dfc4c6 stage> --successor <stage> --out COMPARISON_PREDECESSOR_SUCCESSOR.json
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/D3/d3_schema_check.py --repo <export> --stage <stage> --out SCHEMA_CHECK.json
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/WP2/wp2_validate_generation.py --repo <export> --stage <stage> --cas <C14 CAS> --decorative-images <export P2>/DECORATIVE_IMAGES.json --image-ocr <CRLF rendering of P2/IMAGE_OCR_REGISTER.jsonl> --image-ocr-summary <export P2>/IMAGE_OCR_SUMMARY.json --population legal_knowledge/audit_work/V3-STREAM-A/WP2/WP2_INVENTORY.jsonl --ledger 0 --out VALIDATION_D3_SUCCESSOR.json
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/D3/d3_reconcile.py --build <BUILD> --tree <CACHE>/trees/…/78d21136….json --stage <95dfc4c6 stage> --d3-stage <stage> --image-ocr-register legal_knowledge/audit_work/V3-STREAM-A/P2/IMAGE_OCR_REGISTER.jsonl --out-dir legal_knowledge/audit_work/V3-STREAM-A/D3
```

## 8. Dry-run HF upload plan (nothing sent)

Batch **`d3_2026-12-08`** was added to `P2/hf_branch_write.py`:
- generation-only, with receipts via the transport archive;
- parent `78d21136` (the verified head of `wp2_2026-12-07`, checked by `select_batch`);
- git-held files in `D3/`.

The plan precondition string now names the selected batch; it is unchanged for `wp2`.

Parent tree. This dry run used a **provided** listing of `78d21136`, sha256 `d3cb278c…`, 50,483 paths, built by
`derive_parent_tree.py`:
- it joins the live `2a9eeef4` listing (45,633 paths) with the 4,850 paths of the git-held WP-2 physical list;
- that is exactly what the WP-2 write record verified;
- it was checked against the 4,849 paths of the build cache's partial `78d21136` listing.

`upload` still refuses until `plan` is re-run on a live `tree` listing.

| | Files | Bytes | sha256 |
|---|---|---|---|
| Logical generation (`HF_UPLOAD_MANIFEST_d3_2026-12-08.tsv`) | 14,989 | 56,559,973 | manifest `8c65a494…` |
| derivatives / exchange / image_ocr / page_ocr / producer_config | 2,324 / 7 / 2,237 / 279 / 1 | | |
| receipts (only in the archive) | 10,141 | 11,145,724 | list `71d3d8cf…` |
| Transport archive `registers_receipts.tar` | 1 | 18,483,200 | `ab6269ab748bd1ce6d423a3fef761ab0365425d3f2cc7b914e5300f476f2f4e8` |
| **Physical upload** (`HF_UPLOAD_PHYSICAL_d3_2026-12-08.tsv`) | **4,851** | **66,215,688** | |
| Commits (2,500 files each) | 2 | | |

- Plan problems: none.
- Every target path, and both the generation and transport folders, are absent from the parent listing.
- The archive builds twice identically.
- Files: `HF_UPLOAD_PLAN_*`, `HF_UPLOAD_MANIFEST_*`, `HF_UPLOAD_PHYSICAL_*`, `HF_TRANSPORT_*` (json, tsv) and
  `HF_UPLOAD_DRYRUN_*`, with `.gitattributes` `-text`.

**Write order for the owner, after review** (governance section 2):
1. Push commit `169d43a7` (with this branch) so that the tool commit the records name is reachable.
2. `hf_branch_write.py tree --batch d3_2026-12-08 --out <PARENT_TREE>`.
3. `plan … --parent-tree-kind live`. The manifest must still hash to `8c65a494…`.
4. `hf_receipts_transport.py build --batch d3_2026-12-08`.
5. `hf_branch_write.py upload --batch d3_2026-12-08`.
6. `hf_receipts_transport.py verify --batch d3_2026-12-08 … --threads 2`, then re-run the strict validator and
   `d3_successor_checks.py` on the reconstruction.
7. Commit the write record with the HF commit id.

## 9. Spec changes a later MKR-2 build needs (prepared, not applied; `app/` untouched)

- **`producer_generations`.** Add a third entry after `95dfc4c6`, oldest first, so that it ships and the other two are
  retained for governance:
  - `corpus_generation_id` `CG-20261208-streama-c14-ef6a2cc9`;
  - `generation_manifest_sha256` `d851930863f3f414e4948592972f4ee98a9cc86819e0af5ad530de90fab82953`;
  - `hf_revision` **`<R_D3>`** (placeholder for the commit the verified `d3_2026-12-08` write creates; do not fill
    before the write record shows `all_ok`);
  - `path` `legal_knowledge/producer_generations/CG-20261208-streama-c14-ef6a2cc9/GENERATION.json`.
- **`inputs.hf`.** Add `<R_D3>` (S0 refuses an unpinned revision).
- **`inputs.git`.** Add commit `169d43a7…` (the producer commit).
- **Fetch plan `producer_generation_transport`.** Add an entry:
  - archive `legal_knowledge/producer_generations_transport/CG-20261208-streama-c14-ef6a2cc9/registers_receipts.tar`,
    sha256 `ab6269ab…`;
  - receipt list `…/HF_TRANSPORT_RECEIPTS.tsv`, sha256 `71d3d8cf…`;
  - `receipt_count` 10141, `hf_revision` `<R_D3>`;
  - `transport_manifest` `legal_knowledge/audit_work/V3-STREAM-A/D3/HF_TRANSPORT_d3_2026-12-08.json`.
  
  Use the plan tool's per-manifest `FILE@REVISION` form (commit `84298ba1`). Then update the fetch-plan hash in
  `inputs.tools` and the release id.
- **Expected effect.**
  - The same 1,068 C16 copies are served, and the `/Matte` copy stays quarantined.
  - The 113 copies' G06 becomes SITE_VERIFIED against the page-OCR text they serve.
  - `extraction_runtime_state` becomes VERIFIED for this generation.
  - S1 already fetches the page-OCR texts (`c16_derivative_needs` includes every text derivative and every G06
    receipt's derivative: 2,808 found by name in the simulation).
  - `producer_config/` is not fetched and is not needed by the site.

## 10. Importer and build change requests (specified only; not made)

- **IR-1 (D-3 served-text binding).**
  - **Problem.** The site serves a C16 copy through its v1 record text, and nothing checks that this text is the
    derivative G06 verified.
  - **Request.** For every served C16 copy, require `sha256(served text bytes) == effective G06 receipt
    derivative_sha256`. Otherwise refuse with a new code (for example `C16_SERVED_TEXT_NOT_G06_BOUND`), fail closed.
  - **Expected tests.**
    - With the corrected build (`95dfc4c6`): exactly the 113 copies of `WP2/WP2_INVENTORY.jsonl` refused.
    - With a build shipping `ef6a2cc9`: 0 refused, 1,068 served.
    - A synthetic copy whose v1 text differs by one byte from the G06 derivative is refused.
  - **Note.** This is a tightening, so it needs an importer revision. Without it the successor is correct, but the site
    does not *enforce* D-3.
- **IR-2 (image-OCR byte check scope).**
  - **Problem.** `byte_issues` reports `C16_IMAGE_OCR_DERIVATIVE_MISSING` for ineligible copies, whose derivatives S1
    does not ship by design (the 60).
  - **Request.** Either:
    - (a) apply the image-OCR (and coverage) derivative checks only to copies with an eligible effective admission
      (recommended); or
    - (b) keep the check but record it as informational for non-servable copies; or
    - (c) widen S1 to ship derivatives of every copy (larger bundle, no benefit).
  - **Expected tests.**
    - The corrected build gives 0 `C16_IMAGE_OCR_DERIVATIVE_MISSING`, the same 1,315 `C16_SUBJECT_NOT_SERVABLE`, and
      5,458 served.
    - A synthetic eligible copy with a DONE image whose derivative is absent is still refused.
- **IR-3 (runtime, already implemented by the importer session).** `pdf_images.extraction_runtime_state` reads the two
  `pinned_inputs.tools` entries.
  - **Expected:** `ef6a2cc9` gives VERIFIED; `95dfc4c6` and `e4732b81` give UNRECORDED (legacy).
  - **Test to add:** a generation recording `PyMuPDF 2.1` makes G07 UNVERIFIABLE.

## 11. Open questions

- **Q1.** Revision scope. Rule 2.0 revisions were issued only for the 113 changed bindings. Should all 1,069 eligible
  copies carry a rule 2.0 G06 receipt? That would add 956 revisions with identical bindings.
- **Q2.** Rule-set label. Should `c16-admission` 1.2 be the label, or a producer-scoped rule set id? It is a producer
  label, not checked by the contract code beyond the admission id. Contract owners to confirm.
- **Q3.** Contract minor. GENERATION.json is closed, so the D-4 pointer sits in the bound producer configuration.
  Should a later contract minor add optional `predecessor_generations` and `producer_config` fields so that consumers
  can read them without fetching `producer_config/`?
- **Q4.** Legal and technical review. The decision requires review of rule 2.0 before comprehensive acceptance. Page
  OCR stays `text_reliability: not_assessed`, `quoting_permitted: false` and SEARCH_ONLY. Nothing here asserts the
  OCR text is accurate.
- **Q5.** The 167 held or rejected copies with both derivatives get no revision, because nothing of theirs is served.
  If any is later admitted, its admitting revision must apply rule 2.0. Route B 1.2.0 does this automatically.
- **Q6.** Publication pushes. The tool commit `169d43a7` must be on GitHub before publication; `0fe8f519` (WP-2) is
  also still pending push.

## 12. Files (this folder unless stated)

| File | What |
|---|---|
| `D3_SUCCESSOR_REPORT.md` | this report |
| `D3_SUCCESSOR_REPORT.json`, `D3_SUCCESSOR_REGISTER.jsonl`, `D3_SUCCESSOR_SHA256SUMS` | producer build record, per-copy register (with served derivative and the rule-2 flag), and the 14,989-file manifest (git-held authority for the HF write) |
| `D3_CHECKS.json`, `VALIDATION_D3_SUCCESSOR.json`, `SCHEMA_CHECK.json`, `COMPARISON_PREDECESSOR_SUCCESSOR.json` | evidence (section 7) |
| `SERVED_DERIVATIVES.jsonl`, `IMAGE_OCR_RECONCILIATION.jsonl`, `RECONCILIATION_SUMMARY.json` | sections 2 and 4 |
| `HF_UPLOAD_*_d3_2026-12-08.*`, `HF_TRANSPORT_*_d3_2026-12-08.*` | dry-run plan (section 8) |
| `d3_reconcile.py`, `d3_compare_generations.py`, `d3_schema_check.py`, `derive_parent_tree.py` | tools |
| `../P2/build_route_b.py` | route B 1.2.0 (`--d3-successor`) |
| `../P2/d3_successor_checks.py`, `../P2/test_route_b_d3.py`, `../P2/requirements-producer.txt` | checks, tests, PyMuPDF pin |
| `../P2/hf_branch_write.py` | batch `d3_2026-12-08` |
| `/.gitattributes` | `-text` for the pinned registers (commit `43b6c75a`) |

## 13. Owner decisions 2026-12-09 (Q1-Q4) and the regenerated successor (R2)

*Additive section. Sections 1-12 describe the 2026-12-08 preparation `CG-20261208-streama-c14-ef6a2cc9`, which was
never written to HF and is now **withdrawn** (batch `d3_2026-12-08` refuses `upload`). Its files in this folder are
kept unchanged as the record. The regenerated generation and all its evidence are in `D3/R2/`.*

### 13.1 Decisions applied

| Q | Answer | Applied as |
|---|---|---|
| Q1 | A: revision receipts for the 113 page-OCR copies only | unchanged: 113 rule-2.0 revisions, 956 keep their rule-1.0 receipts; IR-1 checks byte equality for every served copy |
| Q2 | B: producer-scoped rule-set id | `streama-route-b-admission` **1.2** replaces `c16-admission` 1.2 in the producer (`P2/build_route_b.py`, route B **1.2.1**, commit **`b0d624a7`**), the checks (`P2/d3_successor_checks.py`), the comparison (`D3/d3_compare_generations.py`), the producer configuration (`g06_rule.admission_rule_set`) and the revision reason text. The predecessor's revisions keep `c16-admission` 1.1 |
| Q3 | B: contract 2.2 proposal only | `D3/CONTRACT_2_2_PROPOSAL.md`. No contract code, schema or fixture changed; D-3 publishes under 2.1 |
| Q4 | A: technical review now, legal review later | fences confirmed by `D3/R2/d3r2_fence_check.py` (13.4); publication target is the research branch `stream-a-mkr2` only. Admin publication is not legal validation |

### 13.2 Regenerated generation

| Item | Value |
|---|---|
| Generation | **`CG-20261209-streama-c14-ae63b116`** (new id: tool version 1.2.1 and date 20261209 enter the id) |
| GENERATION.json sha256 | **`9fea65d72228baf17513c3edf5a345de16fdcd5ec4d9a6f8aea880a5931dc231`** |
| Producer configuration | `producer_config/dc4592149e8baa0fdf37eec5c6cae59b1944e1af4ea4614928a7febb35de013e.json` |
| Predecessor / original | `95dfc4c6` at HF `78d21136` / `e4732b81` at HF `2a9eeef4`, both unchanged |
| Population and decisions | 2,383 identities, 3,748 admissions, 10,141 receipts; 1,069 eligible; identical to `ef6a2cc9` except the label |
| Admissions under the new label | 113 (rule set `streama-route-b-admission` 1.2); 3,635 keep `c16-admission` 1.1 |
| File list and digests (git-held) | `D3/R2/D3_SUCCESSOR_SHA256SUMS` (14,989 files, LF, sha256 `7847cb5e…`); `D3/R2/HF_UPLOAD_MANIFEST_d3r2_2026-12-09.tsv` (sha256 `f4971a85…`) |
| Reproduction | build 2 from an empty directory: `D3_SUCCESSOR_REPORT.json`, `D3_SUCCESSOR_REGISTER.jsonl` and the stage `SHA256SUMS` byte-identical; `sha256sum -c` passes for all 14,989 files in both builds |
| 1.1.0 regression | route B at `b0d624a7` in 1.1.0 mode reproduces `95dfc4c6` byte for byte (`check: OK`, 0 differences) |

### 13.3 Checks re-run on the regenerated generation

| Check | Result | File (`D3/R2/`) |
|---|---|---|
| Strict contract validation (unchanged validator) | `strict_valid: true`; 0 issues; 6,821 SITE_VERIFIED, 3,207 ASSERTED_BOUND; S1 needs 2,808, finds 2,808; the 113: G06 SITE_VERIFIED | `VALIDATION_D3_SUCCESSOR.json` |
| Schemas | 0 errors (1 + 2,383 + 3,748 + 10,141 records) | `SCHEMA_CHECK.json` |
| `d3_successor_checks --bundle` | ok: 1,069 eligible, 1,069 G06 bind the served text, 1,069 agree with the corrected build's bundle, **113** binding changes, 280 retained derivatives, 407 G07 receipts with the runtime recorded | `D3_CHECKS.json` |
| Compare with `95dfc4c6` | `only_intended_differences: true`: 3,635 admissions equal except ids, **113** new rule-2.0 revisions and 0 others; 0 decisions changed; 10,028 receipts equal except the allowed fields plus **113** new G06 receipts; derivatives, image-OCR and page-OCR texts identical | `COMPARISON_PREDECESSOR_SUCCESSOR.json` |
| Q4 fences | ok (13.4) | `FENCE_CHECK.json` |
| Disposable-site import, importer `dfe9fae8` (IR-1/IR-2) | see 13.5 | `IMPORT_SUCCESSOR.json`, `IMPORT_CONTROL.json` |
| Tests | `P2/test_route_b_d3.py`, `P2/test_hf_wp2_batch.py`, `P2/test_hf_receipts_transport.py`, `P2/test_cover_metadata.py`, `WP2/test_wp2.py`: **92 passed** with `D3_STAGE` set (4 new tests) | |

### 13.4 Q4 fences present in the generation

- All 280 page-OCR derivatives (the 113 served ones included): `quoting_permitted: false`, `text_reliability: not_assessed`.
- No derivative anywhere declares quoting or a reliability other than `not_assessed`.
- Research eligibility: 1,069 eligible copies `SEARCH_ONLY`, 1,314 others `NOT_ASSESSED`; `quoting_permitted` and
  `graph_evidence_permitted` false on every identity.
- Service scope: every eligible effective admission `SEARCHABLE` (search only), every other `NONE`.
- The v1 derived-text records the release serves for the 113: `quoting_permitted: false` (113 of 113).
- No legal-approval or authority field introduced.
These are fences, not assertions about OCR accuracy. Rule 2.0 decides which derivative is served; it does not say the
text is correct.

### 13.5 Disposable-site import (IR-1 byte equality)

Tool: `D3/R2/d3r2_disposable_import.py`. It copies the corrected build's unsigned S4 tree (the tree its own S5
reference import signs) to scratch, substitutes only the C16 layer (the 7 exchange files and the receipts; the C16
accounting row's source id and generation pin, with an all-zero `hf_revision` sentinel because no HF revision exists
yet), development-signs it with the build's key as S5 does, and imports it into a fresh site with the importer, contract
and kbuild code from `git archive dfe9fae8`. The build tree itself is not modified. It also checks IR-1 independently:
for every eligible effective admission, the set of v1 derived-text sha256 values the bundle serves for that copy must
equal {effective G06 `derivative_sha256`}.

| | Control: corrected build as is (`95dfc4c6`) | **Successor `ae63b116`** |
|---|---|---|
| Import | activated | **activated**, C16 contract 2.1, generation `CG-20261209-streama-c14-ae63b116` |
| Independent IR-1 (eligible copies, served bytes = G06 bytes) | 956 of 1,069; 113 differ (the WP-2 inventory) | **1,069 of 1,069**; 0 differ |
| Importer `C16_SERVED_TEXT_NOT_G06_BOUND` | 113 | **0** |
| Eligible copies served | 955 | **1,068** |
| Eligible copy not served | 113 IR-1 + 1 `C16_RECEIPT_UNVERIFIABLE` | 1 `C16_RECEIPT_UNVERIFIABLE` (the `/Matte` copy, quarantined as before) |
| `C16_IMAGE_OCR_DERIVATIVE_MISSING` (IR-2) | 0 | 0 |
| `C16_SUBJECT_NOT_SERVABLE` (all copies) | 1,428 | 1,315 |
| v1 documents verified | 5,345 | 5,458 |
| Derivatives needed for eligible copies / missing in tree | 2,808 / 0 | 2,808 / 0 |

The first successor attempt was refused (`C16_SOURCE_ACCOUNTING`) because the tool set the accounting `hf_revision` to
null, which the accounting schema rejects; the sentinel fixes the disposable copy only. The site serves exactly the
G06-bound bytes for every eligible copy of the successor, as D-3 requires.

### 13.6 HF write: transport archive and V3A-15

**The planned write uses a tar transport archive.** Batch `d3r2_2026-12-09` is `receipts_via_transport: true`. None of
the 10,141 receipts is uploaded as a loose file. The physical upload (`HF_UPLOAD_PHYSICAL_d3r2_2026-12-09.tsv`, 4,851
files, 66,223,049 bytes, 2 commits) is the 4,848 non-receipt generation files plus, under
`legal_knowledge/producer_generations_transport/CG-20261209-streama-c14-ae63b116/`:
- `registers_receipts.tar`: POSIX ustar, uncompressed, 18,483,200 bytes, sha256
  **`114b4b08828687398a3bfeeeb86d1fb30c2bfec7ef565e2445b05f96bd0c9a48`**, 10,141 members;
- `HF_TRANSPORT_RECEIPTS.tsv` (sha256 `01d9c394…`) and `HF_TRANSPORT.json` (sha256 `89e72843…`).

So finding V3A-15 applies: a later MKR-2 build must admit this new archive pin. The V3A-15 fix (`2e681358`, branch
`claude/v3a-15-tar-envelope`) was run read-only on this archive:

```
cd <V3A-15 checkout>/app/kbuild
python -m mimamsa_kbuild.receipts_transport admit --manifest <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_d3r2_2026-12-09.json --receipt-list <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_RECEIPTS_d3r2_2026-12-09.tsv --archive <SCRATCH>/hfplan/transport/registers_receipts.tar
```

Result: **exit 0**, `admitted: true`, `envelope: CANONICAL_USTAR`, 10,141 receipts, archive sha256 `114b4b08…`.

### 13.7 Proposed HF write (performed by the coordinator; nothing was written here)

Target: dataset branch **`stream-a-mkr2`** only, parent `78d21136` (the verified WP-2 head), never `main`. Every path is
new (the plan checks absence against the parent tree); nothing is replaced or deleted; `upload` refuses if `main` has
moved or the branch head is not the recorded one, and records `main` unchanged afterwards. Run from `<REPO>` (with the
branch pushed so that `b0d624a7` is reachable), `<PY>` = the project venv Python, `<STAGE>` = the regenerated stage:

```
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_branch_write.py tree --batch d3r2_2026-12-09 --out <WORK>/parent_tree_live.json
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_branch_write.py plan --batch d3r2_2026-12-09 --repo . --stage-b <STAGE> --parent-tree <WORK>/parent_tree_live.json --parent-tree-kind live --work <WORK>
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_receipts_transport.py build --batch d3r2_2026-12-09 --stage <STAGE> --work <WORK>
git diff --stat -- legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_UPLOAD_MANIFEST_d3r2_2026-12-09.tsv legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_UPLOAD_PHYSICAL_d3r2_2026-12-09.tsv legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_d3r2_2026-12-09.json legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_RECEIPTS_d3r2_2026-12-09.tsv
cd <V3A-15 checkout>/app/kbuild && <PY> -m mimamsa_kbuild.receipts_transport admit --manifest <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_d3r2_2026-12-09.json --receipt-list <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_RECEIPTS_d3r2_2026-12-09.tsv --archive <WORK>/transport/registers_receipts.tar
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_branch_write.py upload --batch d3r2_2026-12-09 --work <WORK>
```

Pre-upload gates: the live `plan` must report no problems and the `git diff` must be empty (logical manifest still
`f4971a85…`, physical list `90aa9ed8…`, archive `114b4b08…`; only the plan's `parent_tree` block changes); `admit`
must exit 0.

**Re-check of the re-downloaded copy after upload** (at the pinned final revision recorded in
`D3/R2/HF_WRITE_RECORD_d3r2_2026-12-09.json`; fresh empty directories):

```
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_receipts_transport.py verify --batch d3r2_2026-12-09 --work <WORK> --download-root <FRESH>/dl --recon <FRESH>/recon --threads 2
cd <V3A-15 checkout>/app/kbuild && <PY> -m mimamsa_kbuild.receipts_transport admit --manifest <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_d3r2_2026-12-09.json --receipt-list <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_RECEIPTS_d3r2_2026-12-09.tsv --archive <FRESH>/dl/legal_knowledge/producer_generations_transport/CG-20261209-streama-c14-ae63b116/registers_receipts.tar
cd <FRESH>/recon && sha256sum -c <REPO>/legal_knowledge/audit_work/V3-STREAM-A/D3/R2/D3_SUCCESSOR_SHA256SUMS --quiet
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/d3_successor_checks.py --repo <export of b0d624a7> --stage <FRESH>/recon --bundle <BUILD>/S8/bundle --out <WORK>/D3_CHECKS_recon.json
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/WP2/wp2_validate_generation.py --repo <export of b0d624a7> --stage <FRESH>/recon --cas <C14 CAS> --decorative-images <export P2>/DECORATIVE_IMAGES.json --image-ocr <CRLF rendering of P2/IMAGE_OCR_REGISTER.jsonl> --image-ocr-summary <export P2>/IMAGE_OCR_SUMMARY.json --population legal_knowledge/audit_work/V3-STREAM-A/WP2/WP2_INVENTORY.jsonl --ledger 0 --out <WORK>/VALIDATION_recon.json
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/D3/R2/d3r2_fence_check.py --stage <FRESH>/recon --out <WORK>/FENCE_recon.json
```

`verify` re-downloads every physical file at the final revision and compares sha256 and size with the git-held
physical list, checks that every parent path is still present with the same blob id, materialises the receipts from
the downloaded archive and verifies all 14,989 logical files against the git-held manifest. Required: `all_ok`,
`admit` exit 0, `sha256sum -c` clean, `D3_CHECKS` ok with 113 binding changes, `strict_valid: true`, fences ok. Then
commit `HF_WRITE_RECORD_d3r2_2026-12-09.json` with the HF commit id and fill `<R_D3>` in the section 9 spec changes
(with this generation's id and GENERATION.json sha256 instead of `ef6a2cc9`/`d8519308…`).

### 13.8 Not changed

Contract 2.1 code, schemas, fixtures; the importer; `app/`; the predecessor and original generations and their pins;
the build trees (read only; the disposable import worked on a scratch copy of the S4 tree); acceptance oracles; legal
status of anything. Nothing under `V3-INDEPENDENT-ASSURANCE/` was touched. No HF write, no push.
