# C16 Stage 3, stream S3-A: evidence report

This report covers two things:

- the real-corpus adapter and the full central build pipeline (B02 Stage 3);
- streaming import (B01) and the scale measurements.

| | |
| --- | --- |
| Branch | `claude/c16-s3a-build` |
| Base | `claude/c16-cp1` (4ba059fa merged) |
| Draft PR | #91 |
| Host | development machine, shared with Codex OCR and other streams (often at 100% CPU) |
| Budget | `shared_host`: job object at 2 of 12 CPUs (16.66% hard cap), 4 GiB memory hard stop, below-normal CPU and low I/O priority, 5 GiB disk floor |

Acceptance levels are kept apart (SG-5):

- **REAL-SAMPLE**: real canonical documents fetched at pinned HF revisions. This is neither fixture nor full-corpus acceptance.
- **SYNTHETIC**: clones of the real sample. These give mechanism and timing only.

No FG gate is closed and nothing here is a full-corpus claim.

Machine-readable evidence:

- `REAL_SAMPLE_RUNS.json`: the real 290 FULL build, its reproducibility rebuild, the real 350 DELTA, and the importer before and after streaming.
- `SCALE_SYNTHETIC_4000.json` and `SCALE_SYNTHETIC_10000.json`.

## 1. Real sample, FULL (REAL-SAMPLE)

| Item | Value |
| --- | --- |
| Spec | `app/kbuild/specs/real-sample-290.spec.json` |
| Fetch plan | `real-sample-290.fetch.json`, sha256 `291c8de3…` (pinned as tool `mimamsa_kbuild.fetch_plan`) |
| Page config | `config/page_rederive.json` (`b596db98…`, pinned as tool `mimamsa_kbuild.page_rederive`) |
| HF inputs | `hariomahlawat/mimamsa-corpus@3864faf3…` (canonical); `@217020db…` (Cycle 15 v7, branch `cycle15-candidates`, receipt `ba1f4c16`) |
| Fetched | 873 files, 463,711,018 bytes, 882 requests, 0 retries, 0 restricted skipped (the plan excludes RM-001 before selection) |
| Fetch time | 644 s of fetching inside an S1 of 1,132 s |
| Converted | 290 of 290 documents (0 dropped); 3,262 candidates (503 A2, 2,759 A5); 488 A4 research rows; 11,352 pages; 423,445,719 bytes of originals |
| Cross-check | equals the committed `app/b1/sample/SAMPLE_MANIFEST.json` and the commissioning count of 38,445 passages |
| v7 | 2,383 candidate originals → `registers/candidate_sets/cycle15-v7.txt` (sha256 `917259dd…`), V7_REFERENCE, served 0 |
| v7 detail | `from_v7_record`: 2,671 anchors and 2,671 relationships (reference only). Re-derivation from `pages.jsonl.gz`: 10,739 pages, all equal to the record page hashes; 2,671 of 2,671 spans bind |
| v7 overlap | the 290-document selection shares no hashes with v7, so no copy was STAGED |
| S3 | 290 v1 derivatives verified, 0 re-derived, OCR not run |
| Accounting | `v1:hf:…@3864faf3`: input = eligible = served = 290. `v7:cycle15-v7`: input = held = 2,383, served 0. Reconciles (R1–R7); the site recomputation passes `compare_declared` |
| S9 | ACTIVE_DEGRADED (DEGRADED_LEXICAL_ONLY, site embedding NEVER); production mode refuses the development signature (`SIGNATURE_DEV_KEY_IN_PRODUCTION`); the fresh site serves 290 documents; accelerator rebuild parity is byte-identical; text-store source digest equals the site's |
| Isolated-site import | `stage-import` into an isolated site, B01 `stage_only`: staged, ACTIVE not written; 290 documents, 290 derived texts and 3,262 candidates verified; 54.7 s |
| Duration and disk | 1,645 s end to end (first run, fetch included); build tree 2.59 GB, with hard links counted once per path |
| Reproducibility | a second clean build into another out-root, on later code (streaming, 275d3e7f against 665e69b6), gave a byte-identical `SHA256SUMS` (sha256 `5b6d0262…`, 602 files) and identical signature bytes. It took 365 s from the verified cache, with no network |

## 2. Real DELTA (REAL-SAMPLE)

| Item | Value |
| --- | --- |
| Spec | `real-sample-350-delta.spec.json`: base `R16-real-sample-290-…-291c8de3`; adds the next 60 Supreme Court judgments by the sample's own rank (`real-sample-350.extra-doc-ids.txt`) |
| Base binding | `base_manifest_sha256` `97ed4472…` (sha256 of the base KNOWLEDGE_RELEASE.json bytes) |
| Full state | 350 documents, 4,628 candidates, 13,713 pages, 545,173,344 bytes of originals |
| Transport | ORIGINALS and TEXT_DERIVATIVES as DELTA (new objects only). RECORDS, registers and accelerators as FULL replacement. KNOWLEDGE_ROWS and RESEARCH_AIDS UNCHANGED_FROM_BASE |
| Size | 135 files (207.7 MB) shipped, against 718 files in the full state |
| S9 | base + delta equals the full state byte for byte. The reconstructed full state imports with 350 documents served and verifies as ACTIVE_DEGRADED |
| Duration | 1,119 s (S9 466 s: two scratch sites); Python peak working set 229 MB |

## 3. Streaming import (B01) and build memory

Originals, derivative texts and accelerator files are now held as verified paths (`mimamsa_importer/streaming.py`):

- They are read one file at a time.
- Every read or copy re-verifies the bytes against the hash already checked. A change fails closed with `ImporterError`, and nothing is renamed or activated (tested).
- Anchor checks read pages through a 64-entry LRU cache.

The build hard-links originals and texts into the bundle tree and hashes them by streaming.

| Run | Pre-streaming (db07a2ae) | Streaming | Label |
| --- | --- | --- | --- |
| Import, real 290 bundle (stage_only, same load) | 691 MB peak, 128 s | 178 MB peak, 173 s | REAL-SAMPLE |
| Import, 4,000 synthetic (budgeted) | 825 MB peak, 38.8 s | 225 MB peak, 52.4 s | SYNTHETIC |
| Import, 10,000 synthetic (budgeted) | 1,981 MB peak, 95.9 s | 480 MB peak, 218.0 s | SYNTHETIC |
| Build, Python peak, real 290 | 741 MB (first build) | 212 MB (repro build) | REAL-SAMPLE |

Notes on the table:

- The streaming import is slower: it reads originals once more than before. 275d3e7f removed one of the extra passes by indexing originals from the SHA256SUMS-verified manifest; the 290 import figure was measured before that change.
- The streamed import still grows from 225 MB (4k) to 480 MB (10k), because the parsed records stay in memory. The pre-streaming import grows from 825 MB to 1,981 MB, because it also holds the original and text bytes. In the bench the old importer ran second, so its timing was taken under different host load. The duration ratios are indicative only.
- No measurement here uses PostgreSQL. The host restarted at 10:19 on 2026-12-05; the 10k run started at 10:23, after the restart, and the 4k run is from 2026-11-28.
- Still in memory, and proportional to record volume rather than byte volume:
  - the parsed v1 and C16 JSONL records;
  - the contract validator's record checks;
  - `build_sample`'s A2 page map during real-layout conversion.

## 4. Scale (SYNTHETIC) and marker revalidation

How the bench (`app/kbuild/bench/scale_bench.py`) works:

- It clones real-sample documents with originals of 300 kB or less (pool of 167). Each copy gets a unique trailer.
- It runs the full kbuild S0–S9 under the budget, then a stage-only import in a child process.
- Process-tree memory is sampled every 0.2 s.
- Sites were built under `E:\Mimamsa-Data\c16s3a\bench` and deleted afterwards.

| N | Originals | Build | Build peak (tree / Python) | Import new | Import old |
| --- | --- | --- | --- | --- | --- |
| 4,000 | 452 MB | 1,607 s (S5 563 s, S1 290 s, S2 202 s) | 873 MB / 315 MB | 52.4 s, 225 MB | 38.8 s, 825 MB |
| 10,000 | 1,129 MB | 2,077 s (S9 407 s, S5 383 s, S1 305 s, S4 252 s) | 1,442 MB / 704 MB; build tree 6.8 GB | 218.0 s, 480 MB | 95.9 s, 1,981 MB |

**Marker revalidation** means the files `StagingMarker.BoundPaths` binds:

- `generation.json`, `KNOWLEDGE_RELEASE.json`, `release/RELEASE.json`;
- `records/*.jsonl`;
- every ACCELERATOR file.

Vault originals are not bound. Each figure is a full streaming SHA-256 of that set, measured in Python. The staged-rows re-digest in PostgreSQL is not included.

| N | Bound files | Bound bytes | Full re-hash, first / second | Size-only check |
| --- | --- | --- | --- | --- |
| 4,000 | 17 | 84.4 MB | 0.29 s / 0.22 s | 0.4 ms |
| 10,000 | 17 | 210.0 MB | 0.62 s / 0.52 s | 0.5 ms |

At these sizes the full re-hash is well under a second, so it is not a bottleneck. Its cost grows linearly with the accelerator bytes, mainly `text.sqlite` and `search.sqlite`. At about 1.5–2 GB/s it would reach several seconds only with multi-GB stores, and the slow part at scale is more likely the database re-digest.

The marker rules were not changed. If the cost does become material, these options keep the binding at full strength, in order:

1. **Hash the bound files in parallel**, with bounded workers, largest first. Only wall time changes; every byte is still hashed.
2. **Chunked per-file digests in the marker** (for example 4 MiB SHA-256 chunks under a Merkle root per file). Verification stays complete, can resume after interruption, and can overlap with the database re-digest.
3. **Incremental re-validation** (only with an owner decision):
   - re-hash in full at staging and in recovery;
   - before DECIDED, re-hash only files whose NTFS file ID, size or USN change record differs from the marker;
   - this depends on the protected ACL already used for the marker being applied to the bound files too.

   It weakens the guarantee to "unchanged according to the file system", so it is not recommended without that decision.

## 5. Tests and CI

| Suite | Result |
| --- | --- |
| kbuild | 74 passed (40 existing, 34 new in `test_s3a.py`) |
| importer | 240 passed |
| contract | all pass on Linux CI |

New tests in `test_s3a.py` cover:

- fetch pinning and verification;
- restricted refusal;
- the v7 conversion;
- re-derivation;
- a real-layout end-to-end build on a fake hub, with offline resume and byte-identical rebuild;
- generation succession;
- DELTA kind rules, apply, determinism and refusals;
- streaming tamper detection.

Locally on Windows, 8 contract `test_bundle.py` cases fail on the host itself (symlink privilege, NTFS path hazards, case collision). They are unchanged by this branch: the contract has no diff against `claude/c16-cp1`.

CI on head 275d3e7f is green on all jobs: runs 46108766257 (Linux) and 46108766290 (Windows).

## 6. Shared files touched

- **`app/importer/mimamsa_importer/importer.py`**: streaming import.
  - Stream-related imports.
  - `import_release` now wraps `_import_release` and maps `BlobChanged` to `ImporterError`. The signature is unchanged.
  - `originals` is a `BlobIndex` built from the manifest.
  - `texts` is a `PathFiles`.
  - Derivative records keep `text_path` and pages come from the LRU.
  - Vault writes use `originals.copy_to`.
  - `_materialize` copies derived texts and `VerifiedFile`s by streaming.
- **`app/importer/mimamsa_importer/c16.py`**:
  - accelerators become `VerifiedFile`;
  - texts become a `BlobIndex` from the listed manifest entries;
  - vault originals are read through `read_verified`;
  - a new `_digest` helper.

  `classification_issues` was not touched. B01's da0775b6 and 11c8e3c7 (not this stream's) change only that function, and merge with this branch without conflict (`git merge-tree`).
- **`app/kbuild/tests/test_kbuild.py`**: one test updated, because DELTA is now supported.
- **Not touched**: contract and schemas, `components.py` outcome logic, `GenerationStaging`, the API boundary, the .NET code, AUTH-LEDGER, oracles.

**For S3-C** (PR #88, mark-not-drop with `locally_excluded`; the coordinator integrates the two): the vault loop still iterates `copy_pages`. Originals come from `originals` (a read-only Mapping sha256 → bytes, read on demand), so code that used `originals[h]` keeps working. A copy that is kept but not served only needs its `copy_pages` entry kept.

## 7. Open items and flags

1. **2.1 needs, all additive and none changed here**:
   - a spec field for the fetch plan (it is pinned today through the tool `config_sha256`);
   - the definition of `base_manifest_sha256`: it is taken here as the sha256 of the base KNOWLEDGE_RELEASE.json bytes;
   - integrity-register format (Stage 2 flag, unchanged);
   - a composite generation (Q8) is the producer's to publish. The build ships only the last generation of a succession.
2. **Delta import at the site**: B01 does not apply deltas yet (Stage 4, B05/B06). S9 proves the delta by reconstructing the full state.
3. **Records still in memory** at import and build (see §3). They should be streamed by record before full corpus (B09).
4. **Host contention**: under the 16.66% cap a budgeted build pauses for long periods while Codex runs. This is by design (SG-6), but full-corpus runs need a scheduled window.
5. **v7**: no v7 copy is admitted or served. Its re-derived `[[page N]]` derivatives are S3 outputs only, never shipped.
6. **HF**: no writes. Only pinned revisions were fetched.
