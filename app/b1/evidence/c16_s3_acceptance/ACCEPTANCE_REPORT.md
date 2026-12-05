# C16 Stage 3: integrated end-to-end acceptance journeys (development)

**Label: DEVELOPMENT. FIXTURE and REAL-SAMPLE only. FULL-CORPUS acceptance is NOT available and is not claimed.**
Nothing here is a production activation, an AUTH-LEDGER, oracle, holdout, trust or contract change, an HF access or a
merge. Development keys only. Branch `claude/c16-s3-acceptance` from `claude/c16-s3-integration` @ `8d263a0c` (#93);
draft PR #96 against `claude/c16-s3-integration`.

Machine-readable results in this folder:

| File | What |
| --- | --- |
| `acceptance-results.json` | the matrices below as data: journeys, check counts, refusal matrix (65 rows), surface matrices (5 sweeps), swaps, staging, vectors, timings |
| `fixture-journey-local-windows.json` | full evidence of J1 (local Windows run; every check by name) |
| `real-sample-local-windows.json` | full evidence of J2 (local Windows run against the real 290 build; ids and codes only, no corpus text) |

## 0. Acceptance levels used

| Level | Meaning here |
| --- | --- |
| FIXTURE | development-signed releases built by **kbuild** (S0-S9) from the cp1 fixture mirrors (G1 = cp1-fixture, G2-G4 = cp1-slice content under distinct release ids and sequences). No corpus bytes. Runs in CI (Linux and Windows) and locally |
| SYNTHETIC | **none produced by this work.** S3-A's `c16_s3a/SCALE_SYNTHETIC_*.json` (4k, 10k) are referenced for scale only, not re-run |
| REAL-SAMPLE | the real 290-document kbuild build `R16-real-sample-290-20261128-291c8de3` in `E:\Mimamsa-Data\c16s3a\out` (S3-A, development-signed, pinned HF revisions). **Local host only; no real data in CI or git** (the committed evidence holds document ids, codes, counts and timings only) |
| FULL-CORPUS | **not available.** No full-corpus build exists; nothing here is evidence for it |

Where the vector phase runs at REAL-SAMPLE, the *data* is real (37,558 real passages) but the embedding model is the
deterministic test stand-in (`HashEmbedder`), so that row is labelled "REAL-SAMPLE (data; stand-in model)". The real
multilingual-e5-small path was evidenced by S3-B (`c16_s3b/b10-real-model-evidence.json`) and was not re-run.

## 1. The journeys

| Id | Journey | Test / driver | Level | Where |
| --- | --- | --- | --- | --- |
| **J1** | Integrated restore + acceptance journey: the S3-C real restore journey with the new acceptance phases (`--acceptance`) | `Mimamsa.Tests.Install.S3cRestoreJourneyTests.S3cRealRestore`, driven by `app/b1/build/c16_s3c_restore.py run --acceptance`; importer refusal matrix by `app/b1/build/c16_s3_acceptance.py` (`refusals()`) | FIXTURE | CI `c16-s3c-install` (`s3c-linux`, `s3c-windows`); local Windows |
| **J2** | Real-sample journey: import, stage, activate, serve with both exclusion kinds on every surface, vector phase; importer refusal matrix on the real bundle | `Mimamsa.Tests.Install.S3cRestoreJourneyTests.S3AcceptanceRealSample`, driven by `python -I app/b1/build/c16_s3_acceptance.py real-sample --build <290 build> --key <dev key> --work <dir>` | REAL-SAMPLE | local Windows only |

Reused harnesses (no new harness was built): the S3-C restore journey and its driver, kbuild `run_build` (the same B02
build the CP-1 slice uses), the B01 importer, the production `stage`/activation/backup/restore CLIs, `Cp1Web` (real
Kestrel process), S3-D's speller probes (`C16S3dWebTests.UniqueSuggestedTerm`/`NeverSuggested`) and route inventory
(`ActivationRouteInventory.Routes`), S3-B's `ModelReleaseBuilder`, `ModelStaging`, `VerifiedVectors`, `HashEmbedder`.
The supporting suites below run unchanged in CI and are cited, not duplicated:

| Supporting evidence (unchanged, CI) | Covers |
| --- | --- |
| kbuild suite incl. DELTA tests (`test_delta_release_has_kind_specific_transport_and_full_state_digests`, `test_s3a.py` DELTA rules), `app-ci` `kbuild` | central DELTA construction (step 1) |
| CP-1 slice `C16Cp1SliceTests.C16Cp1VerticalSlice`, `app-ci` `cp1-slice`, `app-windows-poc` `cp1-slice-windows` | slice journey, paused-request linearisation |
| S3-D `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface`, `C16S3dSwapTests`, `C16Cp1BoundaryTests` (bidirectional inventory) in `b1`/`b1-windows` | Range bounded drain mid-transfer, paused requests across an exclusion, swap memory release |
| S3-B `C16S3bServingTests` (now 11, incl. 7 new for the fix below), `C16S3bVerificationTests`, `C16S3bModelTests` in `b1`/`b1-windows` | SG, B04 verifiers, B10 |
| Playwright journeys (`app-ci` `b1`, default and disk legs) | UI journeys, default mode |
| Installer under virtual service accounts (`Install-MimamsaDev.ps1`, `Test-MimamsaDevInstall.ps1`, filled-volume preflight) in `s3c-windows` | step 3 on Windows: services under `NT SERVICE\*`, ACL probe matrix as each account |

## 2. Journey x step matrix

Check names are the keys in the evidence files (`acc_*` are new; the others are the S3-C journey's, unchanged).

| Step | J1 (FIXTURE, CI Linux + Windows, local) | J2 (REAL-SAMPLE, local) |
| --- | --- | --- |
| 1 Central release construction | kbuild `run_build` S0-S9 builds G1-G4 with the development key (driver `build_releases`); S9 `expected_activation` recorded | consumes S3-A's real kbuild build (not rebuilt here; S3-A proved byte-identical rebuild, `c16_s3a/REAL_SAMPLE_RUNS.json`) |
| 2 Cryptographic verification (signature, SHA256SUMS, component digests) | `release_media_path_safe_G*`, `b01_import_G*` (signature over SHA256SUMS, every file digest, signed component inventory); refusal rows in section 4 | `real_release_media_path_safe`, `real_b01_streaming_import_signature_sums_digests_verified`; refusal rows in section 4 |
| 3 Offline installation | `install_layout_with_measured_preflight`, `db_setup_hardening_probe_matrix_A` (50-row probe), `i3_migration_on_clone_with_rollback_demonstrated`, fresh site B. Virtual service accounts: `s3c-windows` installer steps (separate from the journey, see section 6) | `real_install_layout_with_measured_preflight`, `real_db_setup_hardened_probe_matrix` |
| 4 Streaming corpus import | `b01_import_G1..G4`, `withdrawn_copies_originals_streamed_into_vault`, `reimport_*_from_media` | `real_b01_streaming_import_*` (290 documents, 17.0 s) |
| 5 Release staging (B03 rows, staging marker) | **`acc_stage_b03_rows_and_b04_components_G1..G4`** (KNOWLEDGE_ROWS, LEXICAL_INDEX, TEXT_STORE, GRAPH all VERIFIED; 7 tables loaded), **`acc_staging_marker_bound_G1..G4`** (full re-hash), `stage_command_G*` | **`real_stage_b03_rows_b04_components_outcome`** (all four VERIFIED, ACTIVE_DEGRADED, text store adopted), **`real_staging_marker_bound_and_valid`** |
| 6 Verified index and vector adoption (B04, `FromVerifiedPack`, no passage embedding) | **`acc_b04_lexical_index_adopted_on_restored_site`**; **`acc_vectors_fixture_*`**: intelligence release verified and staged over the restored G4 *as shipped*, `FromVerifiedPack` with **0 passage embeds**, exactly 1 query embed | **`real_web_adopted_shipped_lexical_index_b04`**; **`acc_vectors_real_*`**: 37,558 real passages loaded from the verified pack, **0 passage embeds**, 1 query embed (stand-in model) |
| 7 Activation and live switching (B06 DECIDED, in-process swap, requests in flight, request-level consistency) | **`acc_swap_rollback-g4-to-g3_*`, `acc_swap_rollback-g3-to-g2_*`, `acc_swap_activate-g2-to-g4_*`**: each a journal transition BEGIN > DECIDED > OPEN through the activation CLI with the web as participant, 4 reader loops and one request paused across the swap; **0 mixed** responses, the paused request answered wholly from the old generation, the old generation released afterwards. Plus `activate_G2..G4`, `in_process_swap_to_g3_after_restore_*` | not covered (one real generation; see section 6) |
| 8 Document withdrawal (E1 doc id, E2 copy hash) | E1 on site A before the backup, E2 after it; **4 full surface sweeps** (section 3) | E1 (a real High Court judgment), E2 (the copy of `act-air-force-1950`); **1 full surface sweep** |
| 9 Encrypted backup and disaster restore | unchanged S3-C checks: encrypted backup to media, 6 negative drills refused with target untouched, destroy, restore onto fresh site B, journal head followed, exclusions byte-identical, `restored_site_serves_identically` | not covered |
| 10 Rollback with every exclusion preserved | rollback G4>G3, G3>G2 (in process, readers), then forward G2>G4; full surface sweep after each (`rollback-G3`, `rollback-G2`, `forward-G4`); `rollback_to_release_not_retained_refused` | not covered |
| 11 Refusal of tampered / incomplete / incompatible / stale releases | section 4 (importer 14 rows, activation 2, vectors 17) | section 4 (importer 13 rows, vectors 17) |

## 3. Surface x exclusion matrix

Every route of `ActivationRouteInventory.Routes` (45 keys: 44 mapped routes plus the SPA fallback) is requested in every
sweep, and each sweep asserts `acc_surface_inventory_fully_covered <sweep>` (exercised set equals the inventory; `missing`
empty in all five). "Withheld" means 404 and the body names neither excluded document id nor either excluded copy hash
(whole-token match). "Absent" means 200 and the body names neither. Control = a document that stays served (asserted
2xx). Sweeps: FIXTURE `restored-G4`, `rollback-G3`, `rollback-G2`, `forward-G4` (each 86 cells); REAL-SAMPLE `real`.

| Surface (owner's list) | Routes (inventory keys) | E1 doc id | E2 copy hash | Control | FIXTURE sweeps | REAL-SAMPLE |
| --- | --- | --- | --- | --- | --- | --- |
| Search: hits, snippets, chips, facets | `GET /api/search` | absent | absent | n/a | 4/4 | yes |
| Search: counts | `GET /api/search` totals and `type` facets | recounted | recounted | n/a | exact, 2 -> 0 (whole page) | 222 -> 220; page-aware bound, facets drop by exactly the total drop |
| Suggestions: spelling ("Did you mean") | `GET /api/search` | never suggested (probe `section`, held only by the two excluded copies) | same probe | n/a | 4/4 | **not asserted**: no probe term found (section 6) |
| Suggestions: legal identifier | `GET /api/search` (`section N <title>`) | n/a | no identifier/alias chip names the instrument | n/a | 4/4 (baseline did not name it: vacuous on the fixture) | yes (baseline **did** name it: real demonstration) |
| Library | `GET /api/library` | absent; count -2 | absent | n/a | 4/4 (13 -> 11) | yes (290 -> 288) |
| Statutes and sections | `GET /api/statutes`, `GET /api/documents/{docId}/sections` | withheld | withheld | served | 4/4 | yes |
| Documents, text, relations | `GET /api/documents/{docId}`, `/text`, `/relations` | withheld | withheld | served | 4/4 | yes |
| Graph | `GET /api/graph/stats` (count drops), `/resolve`, `/node`, `/path` (to the node, and self path: not found) | withheld / absent | withheld / absent | served | 4/4 (nodes 19 -> 13) | yes (7,529 -> 7,332) |
| Reasoning | `GET /api/reasoning/assess`, `/rule-gate` | not assessed (404) | withheld | n/a | 4/4 | yes |
| Commander Workspace | `GET /api/commander/domains`, `/domains/{id}` (all 6 domains) | absent | absent | n/a | 4/4 | yes |
| Document Studio (BoundaryPrivate) | all 12 Studio routes: templates, documents list/create/get/versions/save/append/delete/export (md, html), notes list/create/delete | citations in the C15 "source no longer available" form; exports and notes content-free | same, and an appended citation of the excluded copy stays unavailable | the control citation stays available | 4/4 | yes |
| Citations and permalinks | `GET /api/documents/{docId}/citation`, `GET /api/cite` | withheld | withheld | served | 4/4 | yes |
| PDF and original access, Range | `GET /api/v2/documents/{docId}/pdf-meta`, `GET .../copies/{sha}/range` | withheld before the first byte | withheld | 206, 100 bytes | 4/4 | yes |
| Administrative views (Admin only) | `GET /api/admin/overview` (count -2; a User gets 403), `/withdraw-scope`, `POST /api/admin/reinstate` (404: never overrides the signed exclusion), `/withdraw` (protective), `GET /api/admin/audit`, `/accounts`, `POST /api/admin/unlock` | withheld / absent | withheld / absent | served | 4/4 | yes |
| Content-free | `GET /health`, `/api/session`, `/api/policy`, `/api/diag/memory`, `POST /api/login`, `/api/logout`, SPA `FALLBACK` | absent | absent | n/a | 4/4 | yes |

No surface the owner listed is missing from the app. Administrative views are Admin-only: the sweep uses an Admin
session and also asserts that a User session gets 403 on `/api/admin/overview`.

## 4. Refusal matrix

Every refusal leaves the target untouched: importer rows assert no generation directory, no vault object and no `ACTIVE`
pointer on the fresh site; activation rows assert no DECIDED/OPEN and the pointer unchanged; vector rows assert nothing
staged (or no vectors for the generation) and 0 embeds. "Re-signed" variants are re-signed with the build's development
key so that the refusal is about the property under test, not the signature.

| Class | Variant | Stage | FIXTURE (J1) | REAL-SAMPLE (J2) |
| --- | --- | --- | --- | --- |
| tampered | one byte flipped in an original | B01 | `CHECKSUM_MISMATCH` | `CHECKSUM_MISMATCH` |
| tampered | original flipped, bundle re-signed | B01 | refused: "claimed original not present" (record hash) | same |
| tampered | one byte flipped in a derivative text | B01 | `CHECKSUM_MISMATCH` | `CHECKSUM_MISMATCH` |
| tampered | text flipped, re-signed | B01 | `KR_INVENTORY` (signed TEXT_DERIVATIVES inventory) | `KR_INVENTORY` |
| tampered | one byte flipped in a component (lexical index) | B01 | `CHECKSUM_MISMATCH` | `CHECKSUM_MISMATCH` |
| tampered | component flipped, re-signed | B01 | `KR_INVENTORY` | `KR_INVENTORY` |
| tampered | one byte flipped in `SHA256SUMS.sig` | B01 | `SIGNATURE_INVALID` | `SIGNATURE_INVALID` |
| tampered | SHA256SUMS rewritten, not re-signed | B01 | `SIGNATURE_INVALID` | `SIGNATURE_INVALID` |
| tampered | bound record changed after staging | B06 | `PARTICIPANT_NOT_PREPARED` before BEGIN | n/a |
| tampered | bound accelerator changed after staging | B06 | `STAGING_EVIDENCE_INVALID` (marker re-validation: BEGIN then ABORTED, never DECIDED) | n/a |
| tampered | vector pack byte flipped after signing | B10 staging | `MODEL_INVENTORY` | `MODEL_INVENTORY` |
| tampered | model release signature flipped | B10 staging | `MODEL_SIGNATURE` | `MODEL_SIGNATURE` |
| tampered | vector pack changed after staging | serving | lexical-only: "trailer does not verify" | same |
| incomplete | a listed file deleted | B01 | `MISSING_FILE` | `MISSING_FILE` |
| incomplete | a component (TEXT_STORE) removed, re-signed | B01 | `KR_ACCOUNTING` | `KR_ACCOUNTING` |
| incomplete | pack params file deleted after signing | B10 staging | `MODEL_INVENTORY` | `MODEL_INVENTORY` |
| incomplete | intelligence release without a VECTOR_PACK | B10 staging + serving | staged, no vectors for the generation (lexical-only) | same |
| incomplete | pack missing after staging | serving | lexical-only: "pack missing" | same |
| incompatible | `contract_major` 2, re-signed | B01 | `INCOMPATIBLE_CONTRACT`, `SCHEMA` | same |
| incompatible | wrong model (pack keyed by another model) | B10 staging | staged, pack **never used** (matches no generation) | same |
| incompatible | wrong vectors labelled as this model | B10 staging | `MODEL_VECTOR_PACK` (spot re-embed) | same |
| incompatible | wrong model installed at serving | serving | lexical-only: no verified pack for this model | same |
| incompatible | model self-test mismatch | B10 staging | `MODEL_SELFTEST` | same |
| incompatible | wrong dimension (16 vs 8) | B10 staging / serving | `MODEL_VECTOR_PACK` / lexical-only "model and pack mismatch" | same |
| incompatible | wrong pooling (`cls` recorded) | B10 staging | `MODEL_VECTOR_PACK` (params unreadable) | same |
| incompatible | query pooling / query prefix / passage prefix / PassageContext differ from the pack | serving | **new**: lexical-only `QUERY_EMBEDDING_PARAMS_MISMATCH (...)`, 0 embeds | same |
| stale | identical release offered again | B01 | no-op, nothing rewritten; on the journal-managed restored site refused (`acc_refused stale_replay_same_release_on_journal_site`) | no-op |
| stale | new release id at the active sequence, re-signed | B01 | `DOWNGRADE_OR_REPLAY` | `DOWNGRADE_OR_REPLAY` |
| stale | older release after a newer one | B01 | `DOWNGRADE_OR_REPLAY` (G2 after G4; and the unchanged `reimport_of_older_release_refused_downgrade_or_replay`, G1) | not run: only one real build |
| stale | rollback to a release not retained | B06 | refused (`rollback_to_release_not_retained_refused`) | n/a |

## 5. The fail-closed fix and a root-cause fix

**Query-embedding parameters (owner request).** `VerifiedVectors.Load` now takes a `QueryEmbedding` (pooling, query prefix,
passage prefix, passage context). Under activation the web derives it from the constructed `E5Embedder` and
`Mimamsa:Hybrid:PassageContext`, at start-up and in `LoadSlot` (one call site). If it differs from the pack's recorded
params (`pooling` "mean", `query_prefix`, `passage_prefix`; keys are prefix + text, i.e. passage context "none"), that
generation gets no scorer and is served lexical-only with `QUERY_EMBEDDING_PARAMS_MISMATCH (<names>)`; nothing is
embedded. Defaults equal the pack parameters, so default behaviour is unchanged. Tests:
`C16S3bServingTests.QueryEmbeddingParamsThatDifferFromThePacksAreRefusedAndServedLexicalOnly` (6 cases),
`TheDefaultQueryEmbeddingEqualsThePackParametersSoDefaultsAreUnchanged`, and the journey's `serve_wrong_*` rows.

**ModelStaging verified packs against the wrong passage set (found by J1).** `ModelStaging` loaded installed generations
*without* locally excluded copies, while a centrally built pack covers the release as shipped. On any site with a
withdrawal every pack was "built for no generation installed on this site" and the model gave no vectors (fail-closed,
but hybrid could never be enabled there). It now loads the release as shipped (`includeLocallyExcluded: true`), the same
rule integration decision 2.2 applied to `GenerationStaging`; serving still enforces the current exclusions at the
response boundary, and the sweeps prove the withdrawn copies are not served. No check was relaxed.

## 6. NOT covered (and why)

1. **FULL-CORPUS**: not available.
2. **REAL-SAMPLE steps 7, 9, 10** (live swap, backup/restore, rollback): there is one real generation; a second needs a
   site-applied DELTA (Stage 4, S3-A §7.2) or a second real build. The older-release refusal is FIXTURE only for the same reason.
3. **Real embedding model in the journeys**: the vector phase uses the deterministic `HashEmbedder`. Web-level hybrid
   (an `E5Embedder` in the running service) is not exercised in CI (no ONNX model there); the new parameter check is
   proven at the `VerifiedVectors` level plus a source assertion on `Program.cs`. S3-B's real-model run is prior evidence.
4. **Virtual service accounts inside the journey**: the journey's web runs as the CI/runner user. The installer under
   `NT SERVICE\MimamsaWeb`/`MimamsaActivation` and the ACL matrix as each account run in `s3c-windows` as separate steps.
5. **Speller probe on the real sample**: no term held only by the two excluded copies was found among the first 150
   candidate words, so the "never suggested" row is recorded as n/a there. On the fixture one probe term is shared by
   both exclusion kinds (as in S3-D).
6. **Legal-identifier chip on the fixture**: the baseline chip did not name the statute, so that fixture row is vacuous;
   it is demonstrated at REAL-SAMPLE.
7. **Range mid-transfer drain and paused requests across an exclusion**: not repeated here; S3-D's web test (CI `b1`).
8. **Playwright journeys**: unchanged (UI, default mode); not extended to activation mode.
9. Open items carried from the integration report are unchanged (web connects as database owner; admin overview
   `quarantine` entries unfiltered; Studio rechecks the touched set; the B06 switching window answers 503: here about 65%
   of tight-loop reader responses, all `activation_not_serving`).

## 7. Results and timings

**Local (Windows 11, shared host: `dotnet build -m:2`, test processes below-normal with affinity 6 of 12 CPUs).**

| Run | Result |
| --- | --- |
| J1 FIXTURE journey (driver incl. kbuild builds and refusal matrix) | **545/545 checks** (129 restore + 416 acceptance), 87 s wall |
| J2 REAL-SAMPLE (refusal matrix 113.9 s; journey 88.6 s) | **122/122 checks**; 13/13 importer refusals; 17/17 vector rows |
| B1 C# suite, default mode (`Mimamsa.B1.slnx`) | 534 passed (526 + 7 new S3-B serving + the gated real-sample journey) |
| `C16S3b*` | 31 passed |

| Phase (ms) | J1 local | J2 local |
| --- | --- | --- |
| install site A / install | 3,863 | 1,875 |
| streaming import | (inside the journey) | 16,960 |
| stage (B03 + B04, production command) | (inside the journey) | 19,716 |
| web start (incl. B04 index adoption) | | 12,113 |
| acceptance baseline | 738 | 3,089 |
| surface sweep (one) | 785 | 943 |
| vector phase | 458 | 29,565 |
| backup / restore command / restore total | 439 / 1,809 / 8,009 | not run |
| live swap transition (3 swaps) | 391, 284, 254 | not run |

Live swaps (J1, local): 1,453 / 1,505 / 1,463 reader responses, 536 / 504 / 505 OK (old generation 330 / 291 / 298,
new 206 / 213 / 207), **0 mixed**, the rest `503 activation_not_serving` during ENTER_SWITCHING > OPEN.

**CI** (`c16-s3c-install` runs the J1 journey with `--acceptance` on both platforms; the whole S3-C job, the B1 suite
and the other workflows run unchanged):

| Head | Workflow | push | pull_request | Result |
| --- | --- | --- | --- | --- |
| `f097393d` | c16-s3c-install (s3c-linux, s3c-windows) | 47492792183 | 47492808396 | green (journey step 42 s Linux, 91 s Windows) |
| `f097393d` | app-ci | 47492792101 | 47492808478 | green |
| `f097393d` | app-windows-poc | 47492792116 | 47492808476 | green |
| `94eb7a41` (final code head) | c16-s3c-install (s3c-linux, s3c-windows) | 47494183347 | 47494187131 | green (journey step 62 s Linux, 89 s Windows) |
| `94eb7a41` | app-ci (contract 3.11-3.13, importer, kbuild, cp1-slice, design-tokens, b1 default + disk, Playwright) | 47494183421 | 47494187086 | green |
| `94eb7a41` | app-windows-poc (b1-windows, cp1-slice-windows, windows-services) | 47494183362 | 47494187084 | green; no legacy windows-services flake, nothing rerun |

The commit adding this report touches only `app/b1/evidence/`, so the workflows run again on it; those run ids are in
the PR hand-back.

## 8. Decisions needed

1. **ModelStaging release-as-shipped** (section 5): a B10 behaviour change, consistent with integration decision 2.2.
   Confirm it is the intended rule.
2. **Pooling in the 2.1 pack params**: the params format admits only `pooling: "mean"`, so a CLS-pooled model (S3-E's
   bge-m3 holdout candidate) can never pass the new query-parameter check under activation. Serving it would need an
   additive params change (`pooling: cls`) in the contract. That is an owner and contract decision; nothing was changed here.
3. **A pack keyed by another model inside a model release** stages and is silently unused (no vectors, lexical-only)
   instead of refusing the release. It fails closed. Should it be `REFUSE_RELEASE`?

## 9. Host budget and hygiene

`dotnet build -m:2`; every test and driver process below-normal with affinity 6 of 12 CPUs; no Playwright run locally.
PostgreSQL 127.0.0.1:55499: base databases `c16s3acc_base` and `c16s3acc_base_xfer`. The journeys create their own
disposables under the S3-C guard prefix (`c16s3c_*`, the REAL-SAMPLE ones as `c16s3c_acc<rand>_*`) and drop them in
`finally`. All were dropped at the end. Credentials went only through environment variables, never printed or committed.
`classification_issues`, `E:\Judgements`, Codex's worktree and `codex/*` were not touched. No HF access.
