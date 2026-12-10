# R2 P1 preparation: public comparison set refresh to corpus revision 2a9eeef4 (dry run, no rebuild)

Date: 2026-12-10. Branch `claude/v3-r2-b3-miml-index`. Owner decisions of 2026-12-10: P1 approved, and the "integration deficiency" fix. Index side, items 1, 2 and 5.

**Status: prepared and dry-run only.** No index was rebuilt, no pin was changed and the private store was not written. The rebuild waits for two things:
- the A2 documented copies from `claude/v3-r2-acq3-a2-documented`;
- the start floors. Free RAM was 4.1 GiB at measurement, below the 6 GiB floor.

## 1. Reusable mechanism (items 1, 2 and 5)

**`tools/legal_audit/miml_public_eligibility.py`** holds one deterministic rule, for corpus admission and for public-comparison eligibility alike. It reads only existing registers and returns their LF sha256 as `provenance_register_revisions`.

| Check | Register read | Result if it fails |
| --- | --- | --- |
| Admission | crawler manifest record (`data/manifest.csv`, `data/manifest_additions/*_manifest.csv`) with the same raw sha256 and `source_url` as the metadata | unresolved |
| Official host | https host in `config/sources.yaml` `allowed_hosts` | ineligible |
| Access marking | none on the record | ineligible |
| Restricted material | not on `config/restricted_material.json` by doc_id, corpus path, text sha256 or raw sha256 | restricted |
| C5 provenance | raw sha256 not a C5 copy whose class is `PROVENANCE_UNDOCUMENTED*` | ineligible |

**`tools/legal_audit/miml_public_reconcile.py`** implements the interface the coordinator asked for:
- Arguments: `--corpus-revision <40hex> --repo . --cache <kbuild cache> [--extra-blobs DIR] --out <json>`. The store comes from `MIMAMSA_MIML_STORE`.
- The inventory compared is the one recorded in both pinned manifests, read through `miml_index_pin.verify`. The two manifests must agree.
- Every corpus blob read is checked against the revision's tree (git blob id or LFS sha256).
- Output lists: missing, stale, obsolete (withdrawn, now_ineligible, superseded_version), restricted, restricted_in_inventory, ineligible and unresolved. They hold doc_ids, counts and hashes only.
- Results: PASS (0), FAIL (1) or UNVERIFIED (2).
- `--candidate-tsv` reconciles a proposed set before any rebuild. Only a pinned PASS clears.
- `eligible_texts()` gives the rows a rebuild must hold.

**Change triggers**, tested in `tests/test_miml_public_reconcile.py` (13 tests on a synthetic store, corpus and registers):

| Change | Reconcile result until the indexes are rebuilt and re-pinned |
| --- | --- |
| Corpus addition at a newer revision (today's case) | missing, FAIL |
| Source correction (new text sha) | stale and superseded_version, FAIL |
| Withdrawal | obsolete withdrawn, FAIL |
| C5 class becomes undocumented | obsolete now_ineligible, FAIL |
| Restricted entry naming only the raw file | restricted_in_inventory, FAIL |
| Restricted text | `MIML_RESTRICTED_IN_PUBLIC_SET`, FAIL |
| No metadata or no admission record | unresolved, FAIL |
| Blob not held or tampered, no store, pin mismatch | UNVERIFIED |

A rebuild from `eligible_texts` PASSes in each case.

Existing tests still pass: leak guard 18 (1 skipped), disclosure check 28, release gate 5.

## 2. What the reconcile finds on the current B3 pins

The current pins are `aed37d25…` and `940eb092…`, with inventory `e2307873…`. Against corpus revision 2a9eeef4 the result is **FAIL**:
- **450 missing.** These are eligible texts admitted after the f8a46dfa inventory: the A1 mechanism.
- **10 now ineligible but still in the inventory:**
  - 7 corpus texts whose raw file is byte-identical to a C5 copy registered `PROVENANCE_UNDOCUMENTED_COPY`: the Army Act 1950, Army Rules 1954, AFT Act 2007 (English and Hindi), BNSS, BSA and the Tribunals Reforms Act 2026;
  - 3 HC judgments that carry an access marking.
  - The B3 filter applied the C5 class rule only to rows labelled with a C5 class, so these texts entered through `held_filtered/text`.
- 0 stale, 0 withdrawn, 0 restricted in the inventory, 0 unresolved.

The C5 rows concerned describe reviewer-downloaded copies, `acquisition_provenance NOT_DOCUMENTED`. The same bytes carry India Code crawler records. The C5 recovery r2 proposes PROVENANCE_DOCUMENTED, but that is not effective. Under the owner's limit (no AUTH-LEDGER acceleration), the rule applies the register **as it now stands**, so these 7 statutes leave the public set. A rebuild may then add findings wherever the Manual reproduces those statutes. This is an owner/Codex point, raised in the reply, and the rule has not been changed to avoid it.

## 3. Candidate set (strict rule, committed allow-list)

`tools/r2_p1_public_refresh.py` keeps the base rows outside scope, keeps base corpus-text rows that are still exact, adds the new eligible texts, and drops the obsolete rows.

| Measure | Value |
| --- | --- |
| Rows | 7,349 → 7,789 |
| Out-of-scope rows kept | 3,026 |
| Corpus-text rows kept | 4,313 |
| Corpus-text rows dropped | 10 |
| Corpus-text rows added | 450: HC 417, egazette 17, SC 12, archive.org 3, indiacode 1 (5.8 MB) |
| Candidate TSV sha256 | `93cc443d…` |
| Reconcile on the candidate | **PASS**: eligible 4,763, missing/stale/obsolete 0, restricted 1 (excluded) |
| Ineligible | host 683 (682 `aftrbghy.nic.in`, 1 `www.cdaguwahati.gov.in`), C5 undocumented 31, access marking 3 |

The candidate set is in scratch only, and its files are not committed.

**AFT Guwahati.** `aftrbghy.nic.in` is not in `config/sources.yaml`. Allow-listing it is a config decision, not mine, and it would add 682 texts.

**Additive prediction** on mkr2c, made before dropping the 10 rows. The 9 A1 AFT documents need aftrbghy.

| Variant | Texts added | Still failing (upper bound) |
| --- | --- | --- |
| Strict | 450 | A1 40, A2 32 |
| With aftrbghy | 1,132 | A2 32 |

The A2 findings wait for the documented copies. The effect of dropping the 10 rows can only be measured by the rebuild itself.

## 4. Planned rebuild (not run)

Order: the A2 documented copies land; the P3 records are in the release tree; the candidate is re-run with those copies; the candidate reconcile PASSes; then:

1. Preserve the current artefacts with the B3 preserve step: a byte copy that refuses existing targets and is sha-verified, named `*.2026-12-10-r2b3.json`. That covers the index, the fingerprints and both manifests.
2. Run `miml_leak_guard.py build` and `miml_disclosure_check.py build-index` with `--public-manifest <candidate TSV> --public-root PUBLIC_SET=… --public-root PUBLIC_ACQ=… --public-root PUBLIC_REFRESH=…`. Both are BUILT_BY_TOOL.
3. Update the pins in `config/miml/index_pins.json`.
4. Run `miml_index_pin` strict verify, then `miml_public_reconcile` on the pinned set, which must PASS. Then run the release gate on the release tree, with no threshold change.

## 5. Resource estimate

Measured with the builders' own shingle and 9-gram code over 8,481 inputs (176.8 MB), with stand-in sets of 500k entries for the Manual windows:
- 154 s for both windows;
- peak working set 217 MiB.

| Resource | Estimate | Floor |
| --- | --- | --- |
| RAM | ≤ 0.5 GiB peak per build. The builds run one after the other. | 4 GiB job cap; ≥ 6 GiB free at start, which is **not met now** (4.1 GiB free) |
| Time | About 3 min per index, 6–8 min for both. Verify, reconcile and the release gate add about 10 min. | — |
| Disk, C: | Under 0.1 GiB: preserved copies plus new artefacts at the current store size, and 6–10 MB of refreshed texts | ≥ 5 GiB (119 GiB free) |
| Disk, E: | Nothing written | ≥ 10 GiB (18 GiB free) |

Counts: `P1_DRYRUN_COUNTS_2026-12-10.json`.

## Addendum r1 (same day): owner decisions, "Approve all three"

1. **R2-ACQ3 documented copies are added.** The ten official copies are recorded in `R2_ACQ3/RESULTS_ACQ3.csv` at commit `90498239`. Each record gives the official URL, the retrieval time and the sha256, and each copy is byte-identical to the release copy. They are used for internal subtraction only; this is not a reuse determination.
   - `tools/r2_p1_public_refresh.py --documented-copies` adds them as class `R2_ACQ3_DOCUMENTED_OFFICIAL_COPY_TEXT` under `<PUBLIC_REFRESH>/documented_copy_text/`.
   - A row is added only if all of these hold: official sha = release sha = the revision's metadata sha; byte-identical; https on an allowed host; not restricted; a retrieval time is recorded. Any failure stops the run. All 10 rows pass.
   - The text used is the corpus text derived from those same bytes.
   - The corpus records stay `c5_provenance_undocumented` under the unchanged rule. The documented copy is a separate input with its own provenance, outside the reconcile's corpus-text scope (not_in_scope 3,026 → 3,036).
2. **`aftrbghy.nic.in`** will be allow-listed once an official AFT page confirms it. That confirmation has not been obtained yet, so the candidate stays strict.
3. **The 7 core statutes** stay out under the register as it stands, until the documented India Code copies from R2-ACQ4 land.

**Candidate r1**

| Measure | Value |
| --- | --- |
| Rows | 7,799 |
| TSV sha256 | `db5c43eb…` |
| Reconcile on the candidate | **PASS**: missing, stale and obsolete 0 |

**Additive prediction on mkr2c**

| Measure | Value |
| --- | --- |
| Residue fingerprints subtracted | 678 |
| 9-grams subtracted | 640 |
| Still failing (upper bound) | **A1 40, A2 0** |

The A1 40 are the 9 AFT Guwahati texts and the text-store chunk that holds them. They clear with the aftrbghy variant. The effect of dropping the 10 now-ineligible rows will be known only after the rebuild.

Counts: `P1_DRYRUN_COUNTS_r1_ACQ3_2026-12-10.json`.

The rebuild has **not** been run. It waits for three things: the aftrbghy confirmation, the R2-ACQ4 copies, and free RAM of at least 6 GiB.

## Addendum r2 (same day): R2-ACQ4 documented copies of the 7 core statutes

R2-ACQ4 landed at `29148aa3`. Under the owner's decision, all 7 copies are byte-identical India Code re-fetches with status `OBTAINED_FOR_COMPARISON_USE`. That status means comparison use only; it is not a reuse determination.

`--documented-copies` is now repeatable and reads both record formats:

| Field | ACQ3 column | ACQ4 column |
| --- | --- | --- |
| URL | `official_url` | `url` |
| Official sha256 | `official_sha256` | `refetch_sha256` |
| Recorded corpus raw sha256 | `release_sha256` | `corpus_raw_sha256` |
| Byte identity | `byte_identical_to_release` | `fidelity` BYTE_IDENTICAL and `fidelity_established` True |

Every row must also show outcome `OBTAINED_FOR_COMPARISON_USE`, and each document may appear only once. The class is `<R2_ACQn>_DOCUMENTED_OFFICIAL_COPY_TEXT`. All 17 rows pass, from ACQ3 (10) and ACQ4 (7), both read at `29148aa3`.

`refetch_md5_equals_listed` is False for all 7 ACQ4 rows. That compares the fetched file with India Code's own listing, not with the corpus. Byte identity with the corpus raw file is established by sha256, so it is not a check here.

| Measure | Candidate r2 |
| --- | --- |
| Rows | 7,806 |
| TSV sha256 | `763fc7d2…` |
| Reconcile on the candidate | **PASS**: missing, stale and obsolete 0; unresolved 0 |
| Documented-copy rows | 17 (not_in_scope 3,043) |
| Additive mkr2c prediction, still failing (upper bound) | **A1 40, A2 0** |

The A1 40 are the 9 AFT Guwahati texts and the text-store chunk that holds them. The allow-list stays strict until `aftrbghy.nic.in` is confirmed.

The 7 ACQ4 texts are byte-identical to the corpus-text rows the B3 set held. Against the B3 set, the only rows that now leave are the 3 HC judgments with an access marking.

Counts: `P1_DRYRUN_COUNTS_r2_ACQ4_2026-12-10.json`.

The rebuild has **not** been run. It waits for the aftrbghy decision and for free RAM of at least 6 GiB.

## Addendum r3 (same day): `aftrbghy.nic.in` allow-listed

The owner confirmed in this session's chat on 2026-12-10 that the official AFT Principal Bench site links `aftrbghy.nic.in` as the Regional Bench Guwahati. The owner saw this in a browser; there is no machine-retrieved copy.

Commit `ddbcc74c` adds only that host to the `aft` source's `allowed_hosts`. The `aft` source itself stays disabled.

| Check | Result |
| --- | --- |
| `check_config` | no errors |
| `tests/test_crawler_security.py` | 11 passed |
| `tests/test_crawler_foundation.py` | cannot import `bs4` in the venv used here. This is an existing environment gap; no package was installed. |

**Candidate r3**

| Measure | Value |
| --- | --- |
| Rows | 8,488 |
| Corpus-text rows added | 1,132, of which 682 are from `aftrbghy.nic.in` |
| Documented-copy rows | 17 |
| Rows dropped | 10 |
| TSV sha256 | `c90a18fe…` |
| Reconcile on the candidate | **PASS**: eligible 5,445; missing, stale, obsolete and unresolved 0 |
| Ineligible | C5 undocumented 31, access marking 3, host 1 (`www.cdaguwahati.gov.in`) |

**Additive mkr2c prediction**

| Measure | Value |
| --- | --- |
| Residue fingerprints subtracted | 1,162 |
| 9-grams subtracted | 1,140 |
| Still failing (upper bound) | **none: A1 0, A2 0** |

The rebuild has **not** been run. Free RAM measured at 5.39 GiB, below the 6 GiB start floor.

Counts: `P1_DRYRUN_COUNTS_r3_AFTGUW_2026-12-10.json`.

## Rebuild (same day): step 3 run

**Start conditions.** Free RAM was 6.28 GiB at start, against the 6 GiB floor. The coordinator relayed the go-ahead after the owner freed memory.

**1. Preservation.** `tools/r2_p1_preserve_r2b3.py` made byte copies in the store, refusing any existing target and verifying each sha256. The preserved hashes equal the previous pins.

| File | Preserved as | sha256 |
| --- | --- | --- |
| `disclosure_index.json` | `disclosure_index.2026-12-10-r2b3.json` | `1515ab03…` |
| `fingerprints.json` | `fingerprints.2026-12-10-r2b3.json` | `dc88373d…` |
| `disclosure_index.manifest.json` | `disclosure_index.manifest.2026-12-10-r2b3.json` | `aed37d25…` |
| `fingerprints.manifest.json` | `fingerprints.manifest.2026-12-10-r2b3.json` | `940eb092…` |

**2. Builds.** `miml_leak_guard.py build` and `miml_disclosure_check.py build-index` ran over candidate r3 (TSV `c90a18fe…`), with public roots PUBLIC_SET, PUBLIC_ACQ and PUBLIC_REFRESH. Both are BUILT_BY_TOOL.

| Index | Time | Entries | Manifest sha256 | Artifact sha256 |
| --- | --- | --- | --- | --- |
| 12-word residue fingerprints | 67 s | 246,555 (was 247,717) | `25bfa9c5…` | `aca231d8…` |
| 9-gram disclosure index | 60 s | 221,530 (was 222,670) | `f1042dae…` | `40603073…` |

The source inventory is unchanged at `6a4a7547…`, covering 8 renditions.

**3. Pins.** `config/miml/index_pins.json` now holds the two new pin entries. Its committed-file sha256 as verified is `0cfed4c7…`.

**4. Strict verification.** `miml_index_pin.py verify` gives exit 0: both artefacts verified, BUILT_BY_TOOL, per-rendition coverage. The public inventory has 8,488 items (`8b5702ac…`) and nothing was excluded.

**5. Pinned reconcile at 2a9eeef4.** **PASS** (exit 0), inventory source PINNED_INDEX_MANIFESTS.

| Measure | Count |
| --- | --- |
| Eligible | 5,445 |
| Missing, stale, obsolete | 0 |
| Restricted | 1, excluded |
| Ineligible | 35 |
| Unresolved | 0 |

**6. Release gate on the mkr2c tree with the new pins.** This is a check, not a release decision. The gate, its thresholds and the tree are all unchanged.

| Measure | Before (R2-B3 pins) | Now |
| --- | --- | --- |
| Findings | 115 | **5** |
| 9-gram runs | — | 6 units (SHORT 5, SENTENCE 1, PASSAGE 0), all under 40 words |

All 5 remaining findings are `MANUAL_SHINGLE` in `research/a4_provision_versions.jsonl`. That is the pre-P3 a4 output still in that tree; P3's regenerated records scan at 0. The gate result is FAIL until a build carries P3.

Full figures: `P1_REBUILD_2026-12-10.json`.

## G4 (same day): blob reads on the build cache

On the Stage 1 cache alone, 11 blobs at 2a9eeef4 are not held:

| Blobs not held | Documents |
| --- | --- |
| Text and metadata | 1 restricted document |
| Text only | 3 HC judgments with an access marking |
| Text only | 6 eligible SC judgments that have inventory rows |

**Fix.** `decide()` in `miml_public_reconcile.py` now reads only the blobs a decision needs. The same function is used by `eligible_texts`.

| Document | What is read |
| --- | --- |
| doc_id or corpus path on the restricted register | nothing |
| ineligible or unresolved by metadata, and no inventory row | metadata only; listed under `decided_without_text` |
| eligible by metadata, or with an inventory row | metadata and text; the text sha256 is needed for missing/stale and is re-checked against the register |

Any needed blob that is not held is still UNVERIFIED. No document is skipped.

Six planted-negative tests were added, giving 19 in total:
- a restricted document is decided by doc_id with no blobs held;
- a marked judgment is decided from its metadata;
- an eligible document with a row whose text is not held is UNVERIFIED;
- a document with a row that is now ineligible and whose text is not held is UNVERIFIED;
- uncached metadata is UNVERIFIED;
- a document restricted only by raw sha still needs its metadata.

On the real cache this decides 36 documents without their text. The 6 SC texts still make the build cache alone UNVERIFIED, which is correct: those documents have inventory rows, and their currency cannot be checked without the text.

**Proposal.** The build should fetch those 6 text blobs (or the full `data/text/` and `data/meta/` prefixes). A doc-id scope list should not be added: it would leave rows in the pinned inventory unverifiable. With the blobs held, the result is PASS.
