# MKR-2 corrected build: full build and reproducibility rebuild (2026-12-08)

Status: **corrected build for comprehensive corpus acceptance review**, T0_RESEARCH_ONLY. Development signing key only.
Nothing was published, promoted or activated outside scratch sites. It is not self-certified: it is for independent
verification by Codex (`../../../CODEX_REVIEW_PACKAGE_2026-12-08.md`). It follows the engineering baseline
(`../full/MKR2_BASELINE_RECORD.md`) and closes its F-1B and F-1C deficiencies, apart from the one `/Matte` copy.

## Inputs

| Item | Value |
|---|---|
| Spec | `app/kbuild/specs/mkr2c-78d21136.spec.json` (build `B-20261208-mkr2c-78d21136`) |
| Fetch plan | `app/kbuild/specs/mkr2c-78d21136.fetch.json`, sha256 `a291a55bb701b4bb8d34d9efb93322749f9f04229656f15f9de60f57f58339db` |
| Selection | unchanged: `mkr2-2a9eeef4.doc-ids.txt`, 5,471 documents |
| Canonical pin | unchanged: `2a9eeef4` (owner pin 1.1) |
| Producer generations | `CG-20261206-streama-c14-e4732b81` at `2a9eeef4` (retained for governance), then `CG-20261207-streama-c14-95dfc4c6` at `78d21136` (ships; GENERATION.json `e7cb8225…`) |
| Receipts | each generation through its own transport archive: `701fa388…` at `2a9eeef4` and `9fc8a8f8…` at `78d21136` |
| Code since the baseline | `1fdafc04` fix A (already in the baseline); `1b919228` WP-1 PDF image accounting; `13daae7e` F-2 truncation flag; `84298ba1` plan tool `FILE@REVISION`; `2e0d8815` and `1cf71059` S1 listing robustness (below) |
| Budget | 4 GiB job object, 2 workers, below-normal CPU and I/O priority |

The plan tool reproduces the baseline plan `fb21ed98…` byte for byte from the baseline's arguments. The corrected
plan differs from it only in its name and the added successor transport entry.

## Attempts

| Run | Code | Outcome | Cause |
|---|---|---|---|
| `RUN_mkr2c-full.json` | `84298ba1` | REFUSED at S1 after 245 s, `BUILD_FETCH_FAILED` "listing failed at the pinned revision: HTTPStatusError" | see r2 |
| `RUN_mkr2c-full-r2.json` | `2e0d8815` (added bounded retries to `list_prefix`) | REFUSED at the same point | not transient |
| `RUN_mkr2c-full-r3.json` | `1cf71059` | **BUILT**, S9 passed | |

Root cause: the successor ships its receipts only through the transport archive, so
`registers/receipts/` does not exist at `78d21136`. The build installs an httpx2 client into huggingface_hub, and
under that client a 404 arrives as a raw `HTTPStatusError`, not `RemoteEntryNotFoundError`, so S1 took an
absent folder for a network failure. The predecessor has 8,137 loose receipts, so the baseline never met the case.
`1cf71059` treats a 404 as an empty listing only when HF's `X-Error-Code` is `EntryNotFound`. A 404 with
`RevisionNotFound` or `RepoNotFound`, or with no code, is still refused. All three were checked live. Both refusals
failed closed; the refused attempts' build trees are kept.

## Result

| | Corrected build (r3) | Rebuild | Baseline, for comparison |
|---|---|---|---|
| Code commit | `1cf71059` | `1cf71059` | `2c0fffed` |
| HF cache | shared (baseline cache plus the successor) | **fresh, empty** (independent re-download) | shared pilot cache |
| Outcome | BUILT, S9 passed, stage chain valid | BUILT, S9 passed | BUILT |
| Wall time | 5,689 s | 7,058 s | 5,156 s |
| Job peak | 2.605 GiB (S9), 65% of budget | 2.539 GiB (S9), 63% | 2.309 GiB |
| Final stage manifest | `65bcd1c917ccb23c7a7887d94dd7122d5fca4196bcae216e543b2bd98ee1fb19` | **identical** | `8ef43da0…` |
| Stage manifests S0-S9 | | **all 10 identical** | |
| Signed bundle | 22,419 files, SHA256SUMS `9649484faa6439389ab6881d9715a1f46fb68890f31ddf983c7405a14a13e3cf` | **0 differing paths** | 22,307 files, `3b43a5cb…` |
| Reference import, S9 verify records | | **identical** | |

**Reproducibility: established.** The rebuild started from an empty HF cache and re-downloaded every input at the
pinned revisions. Every stage manifest, every signed bundle file, the reference import record and the S9 verification
record are byte-identical (`REBUILD_COMPARISON_mkr2c.json`).

Release id `R16-mkr2c-78d21136-20261208-a291a55b`. Declared service level DEGRADED_LEXICAL_ONLY. Acceptance level as
recorded by the tool: REAL-SAMPLE (SG-5), closing no FG gate.

### Reference import (S5) and site importer (S9)

| | Corrected | Baseline |
|---|---|---|
| Documents served | **5,458** (4,390 legacy v1 + **1,068** C16) | 5,017 (4,390 + 627) |
| `C16_RECEIPT_UNVERIFIABLE` | **1** | 442 |
| `C16_SUBJECT_NOT_SERVABLE` | 1,315 (1,314 not eligible + 1 refused) | 1,756 (1,314 + 442) |
| `C16_IMAGE_OCR_DERIVATIVE_MISSING` | 60 | 60 |
| Unresolved | 0 | 0 |
| Site text store | 5,458 documents, 285,163 passages; source digest equals site | 5,017, 278,797 |

The one refused copy is `hc-jkl-2025-wp-c-2914-2024-jkhc020064662024-1-2025-01-03` (sha256 `cc1422f9…`), the image
soft mask with `/Matte` that WP-1 identified. All its other gates verify on the site, G06 among them, through the
successor's own-sha derivative. G07 image accounting is not reproduced, so it is QUARANTINED. This is WP-1 owner
decision R4.

Per-copy confirmation against the site's own verdicts (`S5/site/generations/<release>/c16/verdicts.json`, 2,383 rows):

- The 407 WP-1 copies (`WP1/WP1_P1B_RESULTS.json`): 406 have `G07_EMBEDDED_IMAGES_ACCOUNTED` = SITE_VERIFIED and are
  served. 1 has no G07 verdict and is not served (the `/Matte` copy above).
- The 113 WP-2 copies (`WP2/WP2_INVENTORY.jsonl`): all 113 have `G06_TEXT_DERIVATIVE_VERIFIED` = SITE_VERIFIED, and all
  113 are served.

F-2: S2 flags 22 PDF originals `PDF_TRUNCATED_AT_SOURCE`, the same 22 as `../../../F2/F2_REPORT.md`. The bundle
marks 22 documents `TRUNCATED_AT_SOURCE`.

S9 checks passed:
- accelerator rebuild parity (byte-identical on a fresh site);
- central B04 VERIFIED;
- knowledge rows;
- MKR-1 schema rules inventory;
- production mode refuses the development signature (`SIGNATURE_DEV_KEY_IN_PRODUCTION`);
- 10 result digests recomputed;
- site importer;
- source accounting recomputed (contract 2.1 register, accounting_issues clean);
- text store;
- v1 bundle in development mode;
- v7 candidate sets (2,383 hashes).

Not run here: B03 .NET restricted-role row loader, B04 at a calibrated sample size, B06 activation journal.

Contract 2.1, receipt verification and the admission gates are unchanged. The served count rose because the site can
now recompute PDF image accounting (WP-1) and find the successor's derivatives at their own sha (WP-2). No gate was
relaxed.

## Population reconciliation (5,471 selected against 5,458 served)

`reconcile_population.py` derives every count from the build's own records, and its output is
`POPULATION_RECONCILIATION.json`. It refuses (exit 1) if its served count differs from the S9 site importer's, or if
any selected document is unbundled without a recorded reason.

| State | Documents |
|---|---|
| Served | **5,458**: 4,390 by their v1 record only, 1,068 through a C16 copy (equal to the S9 site importer count) |
| Dropped at S2, `PDF_UNOPENABLE` | 12. All Delhi HC, all truncated downloads from the third-party mirror, the same 12 as MKR-1 `UNOPENABLE_ORIGINALS.json` (MKR1-SRC-01) and as the baseline. DHC7 examined the 7 of them that pilot P1 selected |
| Bundled, C16 copy quarantined | 1 (`/Matte`, above) |
| **Total** | **5,471** (0 bundled documents outside the selection) |

The 22 originals flagged `TRUNCATED_AT_SOURCE` are among the 5,458 served, carrying that flag. Together with the 12
dropped, **34 truncated originals** need recovery from a verified source, not the 22 named in the 2026-12-08
direction. The recovery register is in `../../../RECOVERY/`.

## Deficiency states

| Id | Deficiency | State after this build |
|---|---|---|
| F-1B | 407 eligible PDF copies refused for want of site-side PDF image accounting | **closed** for 406; the 1 `/Matte` copy fails closed (R4, open) |
| F-1C | 113 copies whose page-rederive derivatives were stored under the source copy sha256 | **closed**: the successor ships; G06 verifies for all 113 |
| F-2 | truncated Delhi HC originals | flagged in the build (22 `TRUNCATED_AT_SOURCE`); the 7 unopenable and the item review remain open (`DHC7`, `F2`) |
| S1-404 | an absent HF folder read as a network failure under the httpx2 client | fixed in `1cf71059` |
| C-2 | out-of-memory child reported as generic `BUILD_ACCEL_FAILED` | open, minor |

Evidence (local paths replaced):
- `RUN_mkr2c-full.json`, `RUN_mkr2c-full-r2.json`, `RUN_mkr2c-full-r3.json`;
- `RUN_mkr2c-full-rebuild.json`;
- `REBUILD_COMPARISON_mkr2c.json`;
- `POPULATION_RECONCILIATION.json`.
