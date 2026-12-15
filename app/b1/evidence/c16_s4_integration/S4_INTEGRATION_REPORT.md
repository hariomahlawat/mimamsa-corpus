# C16 Stage 4 integration: #98 + #99 + #100

| | |
| --- | --- |
| Branch | `claude/c16-s4-integration` |
| Base | `claude/c16-stage4` = `fa69e18b` (the consolidated Stages 1–3 review head, #97) |
| Draft PR | #101 (CI only; not for merge without explicit owner authorisation) |
| Machine-readable | `S4_INTEGRATION_RESULTS.json` |
| Component evidence | `../c16_s4_site/S4_SITE_REPORT.md` (#98), `../c16_s4_corpus/DRY_RUN_POPULATION.md` and `CLS_REPROJECTION.md` (#99), `../c16_s4_core/S4_CORE_REPORT.md` and `S4_CORE_RESULTS.json` (#100) |

Evidence levels follow SG-5: **FIXTURE** (fixtures and CI), **SYNTHETIC**, **REAL-SAMPLE** and **FULL-CORPUS**. Everything in this report is FIXTURE level, except the dry run in §5, which is a metadata-only plan check. Nothing here is a full-corpus claim, production approval, contract 2.1 acceptance or merge permission.

## 1. Reconciliation against the checkpoints

| PR | Checkpoint head | Head merged | Difference |
| --- | --- | --- | --- |
| #97 | `fa69e18b` | base `claude/c16-stage4` = `fa69e18b` | none |
| #98 | `ed23f96b` | `ed23f96b` | none |
| #99 | `72156611` | `72156611` | none |
| #100 | `f9f9a767` | `33b035c5` | three later commits, kept as valid: `532f2bd2` S4 core evidence; `4704730b` prune protection for a staged/activating delta's base, crash points inside delta application, G5 delta after withdrawal; `33b035c5` REAL-SAMPLE 290→350 delta and J1 771/771. First merged at `532f2bd2`, re-merged at `33b035c5` |

Each PR was cut from `claude/c16-stage4` (9, 3 and 3 commits ahead respectively). Merge order: #98, #99, #100, using `--no-ff`. The merge commits record each head.

## 2. Conflicts

**Textual.** None. Only one file is touched by more than one PR: `app/b1/build/c16_s3c_restore.py` (#98 and #100). Git merged it automatically.

**Semantic (resolved, `f77c56c1`).**
- #98 added the offline test kit. `export-media` copies the four development-signed releases, and `run --media` replays the S3-C journey from that media on a host without kbuild.
- #100 builds G2 and G3 as DELTAs too and has site A import them from the deltas (`import --prefer-delta`).
- The exported media held only the FULL bundles. `import_one` therefore saw no `delta` key and fell back to a FULL import without any error. The offline-kit journey would have stopped exercising delta-applied generations.
- **Fix.** `export_media` copies each DELTA bundle (`<G>/delta-bundle`) and records its base and policy. `load_media` resolves it, and refuses media that lacks DELTA bundles for G2 and G3.
- **Regression test.** `app/kbuild/tests/test_s4_integration_media.py`: media with deltas resolves them, and media without deltas is refused.
- **Follow-up after the re-merge.** #100's `4704730b` added G5, a DELTA on G4 applied after withdrawal. The media check now requires G5's delta too, and the test covers it.

## 3. Preserved properties (where each is enforced and tested)

| Property | Enforced in | Tests (FIXTURE) |
| --- | --- | --- |
| Strict classification and provenance validation | `mimamsa_contract` (`classification_issues`, `exchange_issues`); unchanged by S4 | contract suite; importer under the parity hook |
| Record-by-record streaming, bounded memory | `mimamsa_contract/recordstore.py`, `validate_bundle(record_store=…)`, streaming importer (#100) | `test_s4_streaming.py`; conftest `_streaming_differential` on every `test_bundle.py` validation; `test_s4_parity.py` |
| No weakened check: reference parity | `reference_s3a.py` kept verbatim; `MIMAMSA_IMPORTER_PARITY=1` | importer suite run a second time under the hook (app-ci) |
| Site-side FULL and DELTA, exact base binding | `mimamsa_kbuild/delta.py`, importer DELTA path (#100) | `test_s4_delta.py` (FULL vs DELTA byte comparison, refusal matrix) |
| Missing or wrong base, tamper, stale and replay refusal | importer DELTA refusals; anti-replay sequence | `test_s4_delta.py`; `c16_s4_delta.refusals` asserted row by row in the C# journey |
| Release-as-shipped verification; full cryptographic revalidation | importer and B06 activation (OD-S4-04 (a)) | importer suite; J1 journey |
| Site-local exclusions at every serving boundary | exclusion reader, `servable()`, 45-route sweep | S3-C/S3 acceptance journeys on delta-applied generations |
| Atomic activation, live generation switch | B06 journal | B06 crash and scenario tests (Windows CI) |
| Full graph re-derivation | loader (OD-S4-09 (a)) | unchanged; covered by existing loader tests |
| Backup, restore, rollback | S3-C restore journey; offline kit (#98) | `c16-s3c-install.yml` (Windows) |
| Centrally built accelerators; no corpus embedding at site | S3-B adoption; S4-08 refusal of incompatible model-keyed packs (#98) | S4 site tests |
| Legal admission and authority safeguards | unchanged | contract and web suites |

## 4. Owner directions recorded (2026-12-05)

- `docs/architecture/c16/STAGE4_EXECUTION_PLAN.md` §4.2 (C1–C6) records the Cycle 16 completion direction:
  - OD-S4-03 → (b): deterministic page-marker reconstruction from existing verified text; no OCR.
  - The 18 additions-only documents are excluded from MKR-1.
  - The disk blocker is superseded, subject to a measured preflight.
  - The build-authorisation conditions are recorded.
- `app/kbuild/specs/real-full-f8a46dfa.authorisation.json` is the superseding record. The pin, spec and fetch plan are **left byte-unchanged**, so their recorded hashes (spec `17b3baf7…fe04a`, fetch plan config `d4b30c9c…6a10`) stay valid.
- In `DRY_RUN_POPULATION.md` and `.json`, the stale "about 8 GB free" figure is marked superseded.
- The population stays 4,314. The 9 `NO_USABLE_TEXT` items have no text derivative, so reconstruction cannot recover them.

## 5. Build dry run (no network, no writes)

`python -m mimamsa_kbuild build --dry-run --spec specs/real-full-f8a46dfa.spec.json --fetch-plan specs/real-full-f8a46dfa.fetch.json`:

- `spec_issues`: none
- `spec_sha256`: `17b3baf788048d5726592bdf11dd5acb38ab056f3885adc5a785a67958bfe04a`
- canonical source at `f8a46dfa`: 4,314 documents, at most 12,945 files
- v7 reference package: 4 files (`V7_REFERENCE`, never served)
- stages S0–S9
- effective budget: 2 workers, 4 GiB, below-normal CPU, low I/O, 32 GiB tree limit

## 6. Test results

See `S4_INTEGRATION_RESULTS.json` for counts and CI run references.

**CI (#101, commit `f77c56c1`): 26 of 26 check runs green.**
- Linux: contract on 3.11, 3.12 and 3.13; importer (including the parity-hook pass); kbuild; b1; cp1-slice; design-tokens; s3c-linux.
- Windows: b1-windows, cp1-slice-windows, windows-services, s3c-windows.

**Local (Windows 11, Python 3.12 venv in session scratch):**
- importer: 288 passed
- kbuild: 110 passed (including the 32 Stage 4 tests)
- contract: 539 passed, 9 failed

**The 9 contract failures** are the Windows-filesystem hazard fixtures in `test_bundle.py`: trailing space, `?`, `|`, a case collision and 8.3 short-name aliases. NTFS cannot create these paths, so the fixture bundle is malformed and is refused with a different code. Neither `test_bundle.py` nor the hazard logic changed on this branch. The contract CI job runs on Linux, where these fixtures can be created.

## 7. What this is not

It is not merged, and it is not full-corpus, target-host, production, legal or contract 2.1 acceptance. Every FG gate stays OPEN. OG-6 (independent review of the contract 2.1 additions) and #97's independent review are pending.
