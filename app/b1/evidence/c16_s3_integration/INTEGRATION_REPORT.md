# C16 Tranche B Stage 3: integration of S3-A/B/C/D/E (development)

**Label: DEVELOPMENT, test data and real-sample only. This is not full-corpus acceptance.** Nothing here is a
production activation, an AUTH-LEDGER or legal-approval change, an oracle change, a contract 2.0 semantic change, a
trust-list or production-key change, or a write to Hugging Face. Branch `claude/c16-s3-integration`, draft PR #93
against `claude/c16-cp1`. Nothing was merged into `claude/c16-cp1` or any other existing branch.

## 1. Merge order and heads

Base: `origin/claude/c16-cp1` @ `4ba059fa`. All merges are `--no-ff` (no rebase), in this order:

| # | Stream | PR | Branch @ head | Merge commit |
| --- | --- | --- | --- | --- |
| 1 | S3-B verify (already contains S3-D runtime #89 @ `6e59eb2b`) | #90 | `claude/c16-s3b-verify` @ `0626ea72` | `5f3b4ccf` (clean) |
| 2 | S3-E hybrid | #92 | `claude/c16-s3e-hybrid` @ `bf22a76e` | `fba4d97f` |
| 3 | S3-C install, backup, restore | #88 | `claude/c16-s3c-install` @ `55f0636a` | `35d436f7` |
| 4 | S3-A real-corpus kbuild, streaming import | #91 | `claude/c16-s3a-build` @ `548c205d` | `b0bd4cff` |

Follow-up integration commits (cross-stream fixes, each explained below): `996e7492`, `211ac42c`, `0251b08d`, then the report (`ba9d0e75`) and the invariant-evidence tests (`7d2c36d1`, section 3a).

## 2. Conflicts and how they were resolved

### 2.1 `Mimamsa.Web/Program.cs`, hybrid start-up block (merge 2: S3-B x S3-E)

- **S3-B (HEAD)**: under activation `semantic = VerifiedScorer(...)` (owner safeguard SG); `DenseIndex.Build` only on the
  default-mode path; the embedder is shared with in-process swaps (`embedder = ...`).
- **S3-E**: new embedder settings (`OnnxFile`, `SentencePieceModel`, `Pooling`, `QueryPrefix`, `PassagePrefix`) and new
  `DenseIndex.Build` options (`Batch`, `PassageContext`), but an unconditional `DenseIndex.Build`.
- **Resolution**: S3-E's embedder construction is kept verbatim (it only changes how the query, and on the default path
  the passages, are embedded). The S3-B conditional is kept: `activationConf ? VerifiedScorer(...) :
  DenseIndex.Build(..., batch, passageContext)`. So S3-E's site-embedding options reach `DenseIndex.Build` only with
  activation off. **Reasoning**: SG says that under activation passage vectors come only from `VerifiedVectors.Load` ->
  `DenseIndex.FromVerifiedPack`. Taking S3-E's side would have re-introduced site embedding under activation.
  `VerifiedVectors.RefuseSiteEmbedding` (`SITE_EMBEDDING_REFUSED`) still runs before this block.

### 2.2 `Mimamsa.Core/Activation/GenerationStaging.cs` (merge 3: S3-B x S3-C)

- **S3-B (HEAD)** loads the verified generation `g` once, early, because its new B04 verifiers (LEXICAL_INDEX,
  VECTOR_PACK) compare against it, before the KNOWLEDGE_ROWS/GRAPH section.
- **S3-C** loaded `g` later, at the KNOWLEDGE_ROWS/GRAPH section, with `includeLocallyExcluded: true` ("the release as
  shipped").
- **Resolution**: one load, S3-B's position, with S3-C's `includeLocallyExcluded: true`. The duplicate load is dropped.
  **Reasoning**: the central build signs the lexical index, vector pack, rows and graph over the release as shipped.
  Local withdrawal is a serving decision (S3-C, coordinator decision S3C-B01-B03-REIMPORT-AFTER-EXCLUSION). Without this,
  a site with a withdrawn copy would fail S3-B's lexical-index or vector-pack re-derivation (the same failure S3-C fixed
  for B03 with `KR_ROWS_REDERIVE_MISMATCH`). The TEXT_STORE load (`tg`) already used `includeLocallyExcluded: true` on
  both sides.

### 2.3 Semantic conflict, no textual conflict: S3-D `LoadSlot` (merge 3: S3-C x S3-D)

S3-C made the activation start-up load `includeLocallyExcluded: Mimamsa:Activation:Enabled` (one line in
`Program.cs`). S3-D's `LoadSlot` (in-process swap, activation only) was written on a base without that parameter, so a
generation swapped in would have been loaded **without** the withdrawn copies while the start-up generation had them. This
did not break enforcement (the boundary enforces the current state either way), but it made start-up and swap
inconsistent. It also meant the vector pack and the disk lexical index would be compared against different passage
sets. **Resolution** (in the merge commit): `LoadSlot` loads with `includeLocallyExcluded: true`, with a comment. Each
slot's `ActivationBoundary` enforces the current signed exclusion state on every surface.

### 2.4 `importer/c16.py` `materialize()` (merge 4: S3-A x S3-C)

- **S3-A**: the `files` digests use `_digest()` (a streamed `VerifiedFile`'s verified sha256; bytes otherwise), so
  accelerator files are never read back into memory.
- **S3-C**: `section["locally_excluded"]` appended **only when non-empty**.
- **Resolution**: both. `_digest` for `files`, then the S3-C field. Generations without site withdrawals stay
  byte-identical to the committed fixtures.

### 2.5 `importer/importer.py` (merge 4): no textual conflict, checked by hand

The rules the task set, and where each holds:

| Rule | Where it holds after the merge |
| --- | --- |
| A withdrawn copy keeps its `copy_pages` entry and is materialised in the vault | S3-C drops only `c16res.restricted_shas` from `copy_pages`. S3-A's vault loop runs over `copy_pages` and streams each copy from the read-only `BlobIndex` (`originals.copy_to`: re-hashing, atomic, fsync). So withdrawn copies reach the vault. |
| Records, derivatives and candidates of withdrawn copies are materialised | `_materialize` receives `verified + locally_excluded` ids (S3-C). Their derivative texts go through S3-A's `PathFiles.copy_to` (streamed, re-hashed). |
| Marked `locally_excluded`, not served in default mode | `generation["locally_excluded"]` / `c16.locally_excluded`, removed from `servable`. `GenerationStore.Load(includeLocallyExcluded: false)` (default mode) leaves them out. |
| Enforced at the response boundary in activation mode | Start-up and (after 2.3) `LoadSlot` load them; `Eligibility.Boundary` -> `ActivationBoundary.Excluded` -> the current `EffectiveExclusions`, plus the final check before commit. |
| Fixtures byte-identical (field only when non-empty) | both fields are conditional (`**({...} if locally_excluded else {})`, `if res.locally_excluded:`). Contract, importer and kbuild suites pass unchanged, including S3-A's `test_two_builds_are_byte_identical` and its streamed-import equality test. |
| Admission, receipts, I-5 and restricted material decided at import | `c16.run` is unchanged by S3-A in these paths: restricted = `_restricted_exclusion` (import refusal, never in the vault); I-5 uses only restricted tombstones; admission and receipts as before. |
| Streaming peak-memory gains kept | no S3-C code reads original or text bytes. `locally_excluded` is computed from ids. `originals` stays a lazy `BlobIndex`, texts a `PathFiles`, anchor pages go through the `PageCache` LRU. |

### 2.6 `kbuild/cli.py` and `kbuild/stages.py` (merge 4: S3-A x S3-B)

- `cli.py`: both sets of sub-commands kept (S3-B `build-vectors` and `build-model-release`, S3-A `stage-import`).
- `stages.py` `_verify_full()`: S3-A turned it into a function that **returns** the VERIFY record (FULL writes it, and
  DELTA verifies the full state it reconstructs with it). S3-B added `checks["b04_central"]` and an updated
  `not_run_here`, and wrote the file directly. **Resolution**: S3-A's return form and real-sample `acceptance_level`,
  plus S3-B's `b04_central` and `not_run_here`. A side effect: the DELTA path now also runs the central B04 checks on the
  reconstructed full state.

### 2.7 Cross-stream fixes found by tests and review (not textual conflicts)

| Commit | Streams | Finding | Fix |
| --- | --- | --- | --- |
| `996e7492` | S3-C x S3-D | S3-D made activation refuse to start unless text store **and** search engine are disk. S3-C's restore journey started its activation web with `Search:Engine=memory`, so `s3c-linux` and `s3c-windows` failed at start-up (CI run 47485654068). | The journey's web uses the disk engine, with its index under the install's `search_index` root (per web, like the text store). No assertion changed. |
| `211ac42c` | S3-D x S3-E | S3-D's `LoadSlot` built `HybridOptions` without S3-E's `Admission`/`AdmitK`, so a swapped-in generation silently fell back to `floor`. | A single `HybridOpts()` is used at start-up and in `LoadSlot`. Defaults unchanged. |
| `0251b08d` | S3-C x S3-D | S3-C compared and checked E1/E2 after restore only on the CP-1 surface set. | The restore journey now also snapshots and compares relations, PDF meta, graph resolve (per document of interest), library, statutes, graph stats and Commander domains. After the restore and after each rollback it asserts E1 (doc id) and E2 (copy hash) on them: per-document routes give 404, and no global surface names either excluded document. These are added assertions; none were removed. |

## 3. Cross-stream invariants checked

| Invariant | How it was checked | Result |
| --- | --- | --- |
| **SG**: under activation only `VerifiedVectors`; exactly one `DenseIndex.Build`, on the default-mode path | source: one `DenseIndex.Build` call in `app/b1/src` (`Program.cs`, inside `activationConf ? VerifiedScorer : Build`). `LoadSlot` (activation only) calls `VerifiedScorer` only. `RefuseSiteEmbedding` runs before the hybrid block. Tests: S3-B serving tests (`C16S3bServingTests`, `SITE_EMBEDDING_REFUSED` and verified-pack serving) pass in both modes and on both platforms | holds |
| **Mark-not-drop under streaming** | 2.5 above. Importer suite (S3-C `locally_excluded` tests, S3-A streaming tests) and kbuild suite (S3-A streamed-import byte equality) | holds |
| **Boundary covers all surfaces after the merges** | no stream added a route. S3-D's bidirectional route-inventory test (source vs `ActivationRouteInventory`) and `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface` pass on the merged tree | holds |
| **Boundary surfaces after restore** (E1/E2) | the S3-C restore journey with the wider S3-D surface set (2.7): after restore, after rollback to G3 and after rollback to G2 | holds (129/129 journey checks at the final head, against 83 before integration; 49 requests compared, against 33 before) |
| **Journal rollback** | restore journey: rollback to retained G3 and G2 works, rollback to non-retained G1 is refused. CP-1 slice rollback | holds |
| **DOWNGRADE_OR_REPLAY** | restore journey check `reimport_of_older_release_refused_downgrade_or_replay` (unchanged, not weakened) | holds |
| **Oracle** | unchanged `run_retrieval_oracle.py` (blob in `oracle_identity.txt`), SYN site built by this branch | hybrid off **10/14**, hybrid on **12/14**, default and disk modes. Case-by-case identical to S3-E's `b0-baseline` (RET-07 and RET-10 fail when hybrid is on; with hybrid off RET-06, RET-07, RET-09 and RET-10 also fail) |

## 3a. Invariant evidence (owner directive for #93)

Acceptance levels: **FIXTURE** means development-signed SYN/CP-1 fixture releases (no corpus bytes). **SYNTHETIC** means
generated scale or adversarial data. **REAL-SAMPLE** means real canonical documents at pinned HF revisions. Nothing here
is full-corpus acceptance. "CI" means the `app-ci` (Linux), `app-windows-poc` and `c16-s3c-install` jobs at the final
head (section 5). "Local" means this host (Windows 11).

| Invariant | Evidence on the integrated branch (test / check) | Where run | Level |
| --- | --- | --- | --- |
| **Release-as-shipped integrity verification** | `C16S3bVerificationTests` (15: graph, lexical index, vector pack: digest, structural recheck, sampled re-derive, parity, tamper refusal). Restore journey checks `reimport_after_exclusions_stages_without_rederive_mismatch` and **new** `reimport_after_exclusions_release_as_shipped_verified`: after E1/E2, staging verifies every shipped component, with no input FAILED and LEXICAL_INDEX VERIFIED, while the withdrawn copies are present (the 2.2 resolution). kbuild `test_s9_records_the_central_b04_checks` and the S3-B tamper tests. Importer contract, v1 bundle and signature tests | CI b1, b1-windows, s3c-linux, s3c-windows, kbuild; local | FIXTURE (kbuild also REAL-SAMPLE layout: `test_real_layout_*`) |
| **Site-local withdrawal and exclusion enforced on every serving surface** | `C16Cp1BoundaryTests.EverySurfaceIsBehindTheBoundaryAndOnlyUnknownRoutesAreRefused`, `EveryMappedRouteIsClassifiedAndTheInventoryHasNoStaleEntries`, `TheFinalCheckNamesEveryServedDocumentAndHeldCopyInTheBody`. `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface` (22 routes plus Range, doc-id and copy-hash exclusions). `C16S3dSwapTests` facet, speller and instrument tests. Importer `test_withdrawn_c16_copy_is_not_served`, `test_withdrawn_copy_not_served_even_without_a_current_state`. Restore journey `withdrawn_copies_marked_not_servable_and_materialised`, `default_mode_loader_leaves_locally_excluded_out_fail_closed`, **new** `withdrawn_copies_originals_streamed_into_vault` (mark-not-drop under S3-A streaming) | CI (all), local | FIXTURE |
| **Atomic generation switching with request-level consistency** | `C16S3dSwapTests.ConcurrentReadersAcrossSwapsNeverMixGenerationsOrUseAReleasedOne`, `AFailureWhileLoadingTheTargetLeavesTheOldGenerationServingAndNothingJournaled`, `ARollbackSwapServesThePreviousGenerationAgainAndReleasesTheNewOne`, `TheResidencyBudgetRefusesAThirdGenerationWhileTheOldOneIsInUse`, `AnAbandonedPreparedTargetDoesNotBlockTheNextTransition`. `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface` (real Kestrel, 0 mixed responses). CP-1 slice `web_old_process_swapped_in_process_to_g2`, `web_still_serves_g1_after_aborted_switch`. **New** restore journey `in_process_swap_to_g3_after_restore_serves_g3` and `in_process_swap_to_g3_*`: the running restored web swaps a re-imported release, with withdrawn copies marked, in through `LoadSlot` (the 2.3 resolution) | CI b1, b1-windows, cp1-slice(-windows), s3c-*; local | FIXTURE |
| **Anti-replay and stale-release refusal** | Restore journey `reimport_of_older_release_refused_downgrade_or_replay` (unchanged), `rollback_to_release_not_retained_refused`, `drill_refused_stale_appendonly_older_than_database`. Importer `test_e4_older_release_replay_refused_using_site_sequence`, `test_n4_deleting_store_cannot_downgrade_and_import_is_refused`. Contract `test_bundle.py` replay and sequence tests. CP-1 `DEVELOPMENT_RELEASE_IN_PRODUCTION` refusal | CI, local | FIXTURE |
| **Backup, restore and rollback never bring withdrawn material back** | Restore journey: `exclusion_e1_intact_after_restore`, `exclusion_e2_intact_after_restore`, `restore_latest_exclusions_win`, `restored_exclusions_equal_destroyed_site`, `rollback_cannot_resurrect_excluded_items` (G3, G2), and **new** `exclusion_e1_e2_wider_surface` (restored, g3-in-process, g3, g2: relations, PDF meta, graph resolve, library, statutes, graph stats, Commander). Negative drills `drill_refused_*`, `drill_target_untouched_*` | CI s3c-linux, s3c-windows; local | FIXTURE |
| **Verified adoption of centrally built accelerators** | `C16S3bVerificationTests.AVerifiedShippedIndexIsAdoptedWithoutARebuildAndATamperedOneIsRebuilt`, `ACleanIndexVerifiesWithoutARebuild`, `APrebuiltIndexWhoseDigestMatchesButWhosePostingsWereRewrittenIsCaught`. kbuild `test_an_index_posting_rewritten_with_a_matching_manifest_is_refused_centrally`, `test_a_graph_row_rewritten_after_the_build_is_refused_centrally`, and **new** assertion in `test_delta_release_has_kind_specific_transport_and_full_state_digests`: the DELTA's reconstructed full state passes central B04 (`full_state.b04_central` VERIFIED; the 2.6 resolution). CP-1 slice text-store adoption. kbuild `test_streaming_import_equals_the_in_memory_reference` (streamed accelerators byte-equal) | CI kbuild, b1, cp1-slice; local | FIXTURE; SYNTHETIC scale runs in `c16_s3a/SCALE_SYNTHETIC_*.json` |
| **No passage embedding on the site under activation** | `C16S3bServingTests.AVerifiedPackLoadsWithZeroPassageEmbedsAndOnlyTheQueryIsEmbedded`, `AMissingPackGivesLexicalOnlyWithZeroEmbeds`, `ATamperedOrMismatchedPackIsRefusedAndServedLexicalOnly`, `AConfigurationThatWouldEmbedPassagesUnderActivationIsRefusedAtStartUp` (`SITE_EMBEDDING_REFUSED`), and **new** (V3 integration, owner decision "Narrow the check") `AProvisionHybridThatWouldEmbedProvisionsUnderActivationIsRefusedAtStartUp` (`VerifiedVectors.RefuseProvisionSiteEmbedding`: `SITE_EMBEDDING_REFUSED` with activation on and `Mimamsa:Search:ProvisionHybrid:Enabled`; no refusal with activation off or provision hybrid off). Source: the one passage-index `DenseIndex.Build` call, counted with the narrowed left-boundary match `(?<![A-Za-z0-9_])DenseIndex\.Build\(` (journey key `program_one_densebuild_default_path_only`), sits on the default-mode branch, and `LoadSlot` calls only `VerifiedScorer` (2.1); the V3 S1 `ProvisionDenseIndex.Build` call occurs exactly once and is refused at start-up under activation (journey key **new** `program_one_provision_densebuild_activation_off_only`) | CI b1, b1-windows; local | FIXTURE |
| **Existing contract, authority and eligibility safeguards** | Contract suite (545 in CI: schemas, rules, bundle, signatures, restricted register, C16 exchange and verification). Importer suite (241: admission, receipts, I-5, restricted refusal, quarantine). B1 suite (526: eligibility, restricted register, delivery, identity, credit ledger). Unmodified retrieval oracle 10/14 off, 12/14 on. Playwright journeys 32/32. `test_bundle.py` and `classification_issues` are untouched | CI, local | FIXTURE |

## 4. Test counts

CI is at head `7d2c36d1`. Locally, Windows 11 on the shared host, with the budget in section 7. Local evidence is in this
folder: `restore-evidence-local-windows.json`, and `oracle/` (default and disk, off and on, with the oracle blob identity).

| Suite | Local Windows | CI Linux | CI Windows |
| --- | --- | --- | --- |
| contract (pytest) | 536 passed, 9 failed. The 9 are host-only: `test_bundle.py` path-hazard, symlink and case-collision tests that cannot create such names on this NTFS volume or lack the symlink privilege. That file is untouched by every stream | 545 passed (3.11, 3.12, 3.13) | n/a |
| importer (pytest) | 241 passed | 241 passed | n/a |
| kbuild (pytest) | 78 passed | 77 passed, 1 skipped | n/a |
| B1 C#, default mode (whole slnx) | 526 passed | 526 passed | 526 passed (`b1-windows`) |
| B1 C#, disk text store and disk engine | 526 passed | 526 passed | n/a (the CI job runs default mode) |
| of which S3-B serving / verification / model | 4 / 15 / 4 | included | included |
| of which S3-D swap / web, CP-1 boundary, hybrid | 11 / 2, 3, 24 | included | included |
| S3-C install tests (`Mimamsa.Tests.Install`) | 72 (in the slnx run) | 72 passed | 72 passed |
| S3-C real restore journey | 129/129 checks ok | 129/129 ok | 129/129 ok |
| CP-1 vertical slice (and its default-mode oracle) | ok | ok | ok |
| Playwright journeys, `--workers=1` | default 32 passed, disk 32 passed | 32 + 32 passed | 32 passed |
| Retrieval oracle, hybrid off | 10/14 default, 10/14 disk | 10/14 default and disk | 10/14 |
| Retrieval oracle, hybrid on (e5-small `614241f6`, floor 0.8579, as S3-E's B0) | 12/14 default, 12/14 disk | not run (no model in CI) | not run |
| windows-services (legacy `app/poc`) | n/a | n/a | pass (no rerun needed) |

The oracle (`app/b1/tests/oracles/run_retrieval_oracle.py`) is unmodified. It was not weakened, and S3-E claims no
improvement on it, so the expected 10/14 (off) and 12/14 (on) are the bar.

## 5. CI runs

**Final evidence head `7d2c36d1`**: all green on push and pull_request (the S3-C journey is 129/129 on Linux and
Windows; b1 is 526 in default and disk modes on Linux, 526 on Windows; the oracle is 10/14; Playwright is 32/32):

| Workflow | push run | pull_request run |
| --- | --- | --- |
| App contract and design checks (`app-ci`: contract, importer, kbuild, cp1-slice, design-tokens, b1) | 47487834593 | 47487836060 |
| App Windows PoC (`app-windows-poc`: b1-windows, cp1-slice-windows, windows-services) | 47487834591 | 47487836560 |
| C16 S3-C install (`c16-s3c-install`: s3c-linux, s3c-windows) | 47487834580 | 47487836101 |

The commit that records these ids touches only this report, so CI re-runs on it; its run ids are in the PR hand-back.
Earlier green head `0251b08d` (113/113 journey checks): 47486537629 / 47486539846, 47486537721 / 47486539802,
47486537661 / 47486539761. Earlier failing runs: 47485654068 and 47485671593 (`c16-s3c-install` at `b0bd4cff`: the
restore journey's web refused to start under S3-D's disk rule; fixed in `996e7492`). Runs at intermediate heads were
cancelled by newer pushes (concurrency groups). There were no legacy windows-services flakes; nothing was rerun.

## 6. Open gaps carried forward

From the stream reports, unchanged by integration:

1. **Delta import at the site is Stage 4** (S3-A §7.2). B01 does not apply deltas. S9 proves a delta by reconstructing
   the full state, which after 2.6 now also passes the central B04 checks.
2. **Record-by-record streaming is not done yet** (S3-A §7.3). Originals, texts and accelerators stream, but records are
   still held in memory at import and build. This is needed before the full corpus (B09).
3. **The query model comes from `Mimamsa:Hybrid:ModelDir`** (S3-B/S3-E). The query embedder is the installed model that
   the configuration names. `FromVerifiedPack` checks its sha256 and dimension against the pack. It does not check S3-E's
   `Pooling` or prefix settings against the pack's parameters. The query prefix comes from the pack, but `Pooling` comes
   from the configuration, so a non-default `Pooling` under activation would embed queries differently from the pack. S3-E's
   `PassageContext` has no effect under activation (it is not refused either). Both are worth a refusal in a later stage;
   no change is made here.
4. **Open owner gates**: OD-C16-UNCALIBRATED-PRODUCTION, FG-CALIBRATED-SAMPLES, FG-MODEL-TRUST-PURPOSE (S3-B); OG-1,
   OG-2, OG-3, OG-8/FG-REAL-RESTORE-TEST (S3-C); real-host swap and memory measurements (S3-D §8, B07/B09); S3-E keeps
   hybrid off by default (no recommendation to enable is adopted here).
5. **The web connects as the database owner** (S3-C §7): the app still runs DDL at start-up, and the restricted web role
   is not yet used.
6. Others carried as listed in the stream reports: prune does not remove `kr_<n>` schemas or released `graph_*` rows,
   Studio routes re-check the touched set only, the speller ranks visible candidates by index-wide frequency, the
   activation-time preflight checks only the site-root volume, and hard links are not detected.

## 7. Host budget

Local runs on the shared host (Codex OCR running): `dotnet build -m:2`, every test process at below-normal priority with
processor affinity limited to half the logical CPUs (6 of 12), Playwright `--workers=1`. Disposable databases
`c16s3int_*` (plus the `c16s3c_*`/`c16cp1_*`/`c16b03_*` ones the suites create and drop themselves) on 127.0.0.1:55499.
All were dropped at the end. Credentials were passed only through environment variables and never printed or committed.
`E:\Judgements`, Codex's worktree and the `codex/*` branches were not touched.
