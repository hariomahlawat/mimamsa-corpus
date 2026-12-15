# MKR-2 engineering baseline: full build and reproducibility rebuild (2026-12-07/08)

Status: **engineering baseline**, T0_RESEARCH_ONLY. Development signing key only. Nothing was published, promoted or
activated outside scratch sites. The owner directed (2026-12-07) that this build be treated as an engineering baseline,
and that a corrected build for comprehensive corpus acceptance follow WP-1 and WP-2. Not self-certified: for
independent verification by Codex (see `../../CODEX_REVIEW_PACKAGE_2026-12-08.md`).

## Inputs

| Item | Value |
|---|---|
| Spec | `app/kbuild/specs/mkr2-2a9eeef4.spec.json` |
| Fetch plan | `app/kbuild/specs/mkr2-2a9eeef4.fetch.json` (sha256 `fb21ed98…`) |
| Selection | `mkr2-2a9eeef4.doc-ids.txt`: 5,471 documents (MKR-1's 4,314 + 1,157 additions) |
| HF pin | `hariomahlawat/mimamsa-corpus` revision `2a9eeef4` (owner pin 1.1) |
| Producer generation | `CG-20261206-streama-c14-e4732b81`, GENERATION.json `0591ee5b…`; receipts read through the deterministic transport archive `701fa388…` |
| Budget | 4 GiB job object, 2 workers, below-normal CPU and I/O priority |

## Result

| | Baseline | Rebuild |
|---|---|---|
| Code commit | `2c0fffed` | `dc3f1b8c` (no `app/` change between them) |
| HF cache | shared pilot cache | **fresh, empty** (independent re-download) |
| Outcome | BUILT, S9 passed | BUILT, S9 passed |
| Wall time | 5,156 s | 5,615 s |
| Job peak | 2.309 GiB (S9), 58% of budget | 2.405 GiB (S9), 60% |
| Final stage manifest | `8ef43da0a2f7235d19ae16d76d14154e2761292b36e26d3bb7e3a211d0129b66` | identical |
| Stage manifests S0-S9 | | all 10 identical |
| Signed bundle | 22,307 files, SHA256SUMS `3b43a5cb…` | 0 differing paths |
| Reference import record | | identical |

Release id `R16-mkr2-2a9eeef4-20261207-fb21ed98`. Declared service level DEGRADED_LEXICAL_ONLY. Acceptance level
recorded by the tool: REAL-SAMPLE (SG-5), closing no FG gate.

Reference import: activated; **5,017 documents served** (4,390 legacy v1 + 627 C16 copies); unresolved 0. C16 codes:
`C16_SUBJECT_NOT_SERVABLE` 1,756 (1,314 not eligible + 442 refused), `C16_RECEIPT_UNVERIFIABLE` 442,
`C16_IMAGE_OCR_DERIVATIVE_MISSING` 60.

S9 checks passed: accelerator rebuild parity, central B04 (GRAPH and LEXICAL_INDEX at the full population), knowledge
rows, MKR-1 schema rules inventory, production mode refuses the development signature, result digests recomputed, site
importer, source accounting recomputed, text store, v1 bundle (development mode), v7 candidate sets. Not run here:
B03 .NET restricted-role row loader, B04 at a calibrated sample size, B06 activation journal.

Evidence: `RUN_mkr2-full.json`, `RUN_mkr2-full-rebuild.json` (local paths replaced) and `REBUILD_COMPARISON.json`.

## Known deficiencies (to be closed by the corrected build)

| Id | Deficiency | Remedy | State |
|---|---|---|---|
| F-1B | 407 eligible PDF copies refused: the site importer cannot recompute PDF image accounting | WP-1 (`../../WP1/WP1_REPORT.md`, `1b919228`) | **closed in the corrected build** (`../corrected/MKR2_CORRECTED_BUILD_RECORD.md`): 406 of 407 served with G07 site-verified |
| F-1C | 113 eligible copies refused: route B 1.0.0 stored page-rederive derivatives under the source copy sha256 | WP-2 successor generation `CG-20261207-streama-c14-95dfc4c6` (`../../WP2/WP2_REPORT.md`), on HF at `78d21136` | **closed in the corrected build**: all 113 served with G06 site-verified |
| F-1B residual | 1 copy (image soft mask with `/Matte`) fails closed after WP-1 | owner decision R4 in WP-1 | open (quarantined in the corrected build, as designed) |
| F-2 | 7 Delhi HC originals unopenable; 22 PDF originals truncated at source in all | `13daae7e` flags them `TRUNCATED_AT_SOURCE` at S2; item review; manual official re-fetch for the two AFT writs (`../../DHC7/DHC7_REPORT.md`, `../../F2/F2_REPORT.md`) | flagged in the corrected build (22); item review and re-fetch open |
| C-2 | out-of-memory child reported as generic `BUILD_ACCEL_FAILED` | distinct code | open, minor |
