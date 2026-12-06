# Independent re-review brief, round 2: corrections for the #101 re-review (C16-RR-01..05 and the residual conditions)

**Label: DEVELOPMENT.** This brief asks for an independent technical re-review. It is not:
- an acceptance;
- a legal approval;
- a merge authorisation;
- a production activation;
- a change to any gate, oracle, holdout, AUTH-LEDGER entry, trust root or contract version.

Every FG gate in `app/kbuild/config/GATE_STATUS.json` stays OPEN. Nothing has been merged.

## 1. What to review

| Item | Value |
| --- | --- |
| PR | https://github.com/hariomahlawat/mimamsa-corpus/pull/101 (draft) |
| Branch | `claude/c16-s4-integration` |
| Head at the time of writing | `599c2b8e` (CI was still running when this brief was written; the PR shows the result) |
| Baseline (the code the re-review examined) | `37d3e401` |
| Re-review being answered | [#101 review 6208360108](https://github.com/hariomahlawat/mimamsa-corpus/pull/101#pullrequestreview-6208360108): REVISE BEFORE ACCEPTANCE (1 accepted, 6 accepted with conditions, 3 not resolved, new findings RR-01..RR-05) |
| Register | `docs/architecture/c16/CYCLE16_CORRECTIVE_ACTION_REGISTER.md`. §2.2 has every disposition with its response and one row per RR finding. §1 has two defects found by the full-scale re-run. |
| Reproduction evidence | `app/b1/evidence/c16_ir/`: `RR_REREVIEW_REPRO.md`, `RR01_RR04_REPRO.md`, and the `*_PREFIX_RUN.txt` / `*_POSTFIX_RUN.txt` files |

**Read the diff from the baseline:**

```
git diff 37d3e401 599c2b8e
```

**Size of the change:**
- Product code: 16 files, +566/−109 lines (`app/b1/src`, `app/importer/mimamsa_importer`). `ModelStaging.cs` is about half of it.
- Tests: 16 files, +1,168/−14 lines.
- The rest is evidence and documentation.

**Commits:**

| Commit | Findings |
| --- | --- |
| `a7bf7fca` (reproduction tests only, committed first), `1d3da9b4` (fix), merged in `34ac78b1` | RR-01, RR-04 (written by a delegated agent on its own branch, reviewed before merge) |
| `ecb7d995` | RR-05; IR97-03 (b); IR101-01 (a, b); IR101-02 (a–e) |
| `19f8c3bd` | RR-02, RR-03; IR97-02 (a–c) and IR101-05 (late-effect wording and test) |
| `46cbf11c` | MKR1-GRAPH-01, found by the full-scale re-run (§4) |
| `abfe0a6a` | MKR1-ACT-02, found by the full-scale re-run (§4) |
| `599c2b8e` | Register, evidence, B06 text, importer docstrings, PROGRESS |

## 2. How the corrections were established

**Method, applied to every confirmed defect:**
1. Write a test and run it against a detached worktree at the baseline `37d3e401`. Confirm it fails there.
2. Find the root cause.
3. Make the minimal correction.
4. Confirm the same test passes.
5. Re-run the affected suites, then the full-corpus operations journey.

**Concurrency tests are barrier-controlled.** They use events, step hooks (`Step("PRE_BEGIN")`, `ModelStaging.TestHook`), crash-point hooks or subprocess lock holders. None relies on timing alone. Where a short sleep appears, it only lets an already-signalled thread finish, and a slow runner cannot flip the assertion.

**Baseline results (committed, redacted):**

| File | Tests | Result on `37d3e401` |
| --- | --- | --- |
| `RR_ACTIVATION_PREFIX_RUN.txt` | RR-05, IR97-03 (b), IR101-01, IR101-02 | 8 of 8 fail |
| `RR03_PREFIX_RUN.txt` | RR-03 | 2 of 2 fail |
| `RR02_PREFIX_PYTHON_RUN.txt` | RR-02 | 5 of 6 fail. The sixth is the late-refusal behaviour test, which documents behaviour and is not a reproduction. |
| `RR01_RR04_PREFIX_RUN.txt` | RR-01, RR-04 | 14 of 17 fail. The other 3 are crash-point regressions that already passed. |

**One test seam was added to the baseline copy.** For the IR101-01 (a) reproduction, a single line `Step("PRE_BEGIN");` was inserted, because the baseline has no step between the last outside-guard check and the BEGIN guard. The same step exists in the corrected code. No other baseline source was changed.

**Please re-run at least one reproduction per finding yourself.** Check out `37d3e401` in a separate worktree, copy in the regression test, and run it there. Then run the same test at the head.

**Re-run results at the head (Windows host, `abfe0a6a`; `599c2b8e` adds only documentation and evidence):**

| Suite | Result |
| --- | --- |
| Full-corpus operations journey (`Mkr1ScaleOperations`): MKR-1 devbase (3,712) → devdelta (DELTA, 4,302 served), development-signed, not the target host | **376 of 376**, exit 0. Evidence: `RR_OPS_JOURNEY_abfe0a6a.json` |
| C# (Release, private PostgreSQL 18), every test except the journey | 635 of 635 (see the note below) |
| Python importer | 302 of 302, normal; 302 of 302 under `MIMAMSA_IMPORTER_PARITY` |
| Python kbuild | 135 of 135 |
| CI | Running at the time of writing (26 checks, Linux and Windows) |

**Note on the C# run.** One class, `MidTransferWithdrawalTests`, first failed for an environment reason: the local application role may not create databases, while CI's role is a superuser. It passed when given an existing transfer database through `MIMAMSA_TEST_DB_XFER`.

**Running the database-backed and full-scale tests locally.** The local helpers `app/b1/bench/local/c16_ir_dbtests.ps1` and `c16_mkr1_ops.ps1` carry this host's paths. The full-scale journey needs the private corpus build and a local PostgreSQL 18 instance. A reviewer without them can still run the unit, crash-point and fixture suites.

## 3. Per finding: the claims to try to break

For each finding: what changed, where, the regression tests, and the claims we ask you to attack. The residual risks are the ones we know of; please judge whether each is acceptable and look for others.

### 3.1 RR-01 (with IR97-04 / IR101-04): model staging decisions, namespace and transactional restage (`1d3da9b4`)

**Files.**
- `ModelStaging.cs`: `StagingRoot`, `InspectExisting` under the lease, the commit-time re-check, and the restage transaction.

**Tests.** `C16IrRr01ModelStagingRaceTests`:
- `RR01_a_stager_that_inspected_the_id_before_another_published_it_is_refused_and_the_published_release_is_untouched`
- `RR01_journal_recovery_while_a_model_staging_holds_its_lease_neither_fails_nor_disturbs_the_staging`
- `RR01_an_identical_restage_with_different_params_for_an_installed_generation_is_refused_and_changes_nothing`
- `RR01_a_crash_inside_an_identical_restage_never_advertises_absent_vectors_and_the_restage_can_complete`
- `RR01_a_crash_at_final_publication_publishes_nothing_and_a_later_staging_succeeds`
- `RR01_a_crash_after_setting_aside_a_never_verified_attempt_publishes_nothing_and_leaves_nothing_behind`

**Claims to try to break:**
1. **Decisions under the lease.** Every existing-id decision is taken only after the staging lease is held: the installed record, the prior evidence, and whether this is an identical restage. Immediately before the commit, still under the lease, the installed state is read again; any change refuses with `MODEL_RELEASE_ID_CONFLICT`. Look for an ordering in which a stager acts on a decision made before another stager published.
2. **A verified installation is never moved aside or replaced.** Only a directory without a verified record is set aside, inside the staging namespace.
3. **Own namespace.** The staging root is `<site>/model-staging/`, not the journal's `scratch/`. Journal recovery (`CleanupScratch(null)`) cannot touch a live lease or a private directory. Abandoned private directories are deleted only by a stager holding the lease.
4. **Identical restage is one transaction.** `MODEL_VERIFIED.json`, written last and atomically, is the single commit point.
   - Every generation already advertised must have byte-identical vectors **and params**.
   - New params and vectors are made durable first, then the evidence (only ever extended), then the marker.
   - A crash before the marker advertises nothing new and loses nothing advertised.
   - Readers trust only the marker.
5. A release id's embedding configuration may be completed by a restage (fields not recorded while it had no pack), never changed.

**Residual risks:**
- Same-volume renames are assumed. A `models/` junction to another volume makes the commit rename fail; the staging is refused, not corrupted.
- On Linux, .NET maps the `FileShare.None` lease to an advisory lock, which only cooperating processes honour. A non-stager writer of `models/<id>` is detected by the commit-time re-check, not prevented.

### 3.2 RR-04 (with IR97-01 (b)): full embedder identity binding (`1d3da9b4`)

**Files.**
- `ModelStaging.cs`: `embedder_identity` in `MODEL_EVIDENCE.json`, `ServingIdentityProblem`.
- `E5Embedder.cs`: hashes the tokenizer and external-data bytes it loads, and loads the graph from the hashed bytes.
- `VerifiedVectors.cs`: `ReleaseIdentityProblem`.
- `SlotModelBinding.cs`.
- `VectorPackVerifier.cs`.
- `IPassageEmbedder` default members: `TokenizerSha256`, `OnnxExternalDataSha256`, `QueryPrefix`, `PassagePrefix`, `QueryMaxTokens`.

**Tests.** `C16IrRr04ModelIdentityTests`:
- `RR04_staging_records_the_full_embedder_identity_in_the_release_evidence`
- `RR04_an_identical_onnx_with_a_different_tokenizer_is_not_servable`
- `RR04_a_wrong_or_undeclared_tokenizer_override_is_not_servable`
- `RR04_an_embedding_configuration_mismatch_is_not_servable_even_with_identical_model_files` (6 cases: query prefix, passage prefix, query max tokens, pooling, dimension, undeclared)
- `RR04_onnx_external_data_is_part_of_the_identity`
- `RR04_staging_refuses_a_loaded_model_whose_tokenizer_is_not_the_releases`

**Claims to try to break:**
1. A slot is served only if the process's embedder matches the release on all of the following:
   - the model;
   - the tokenizer bytes;
   - the ONNX external data;
   - the dimension;
   - the query truncation;
   - and, where recorded, pooling and prefixes.

   Otherwise it is refused with `MODEL_NOT_SERVABLE`, and the old pair keeps serving.
2. **Fail closed.** None of the following is ever servable:
   - a release staged before this change, which has no identity;
   - a release whose signed files carry no tokenizer;
   - an embedder that does not declare its identity.
3. A tokenizer override that points to bytes other than the release's (configuration `Mimamsa:Hybrid:SentencePieceModel`) is not servable.

**Residual risks:**
- **External data is recognised by naming convention** (`<onnx file name>*` next to the graph); the ONNX protobuf is not parsed. So:
  - a graph whose external-data location points elsewhere is not detected;
  - a graph with external data is still loaded by path, so a swap between hashing and loading remains possible in that case only.
- **Query truncation (128) is pinned in three places that must agree.** `DenseIndex.TopK` is out of scope and unchanged.
- **`E5Embedder`'s own identity computation is exercised only by the gated real-model test** (`C16S3bRealModelTests`, which needs `MIMAMSA_HYBRID_MODEL`). The deterministic tests use the `HashEmbedder` stand-in.
- **This is a development path only.** Production refuses every model release, and MKR-1 is lexical-only.

### 3.3 RR-05 (with IR97-03 (a, b)): preparation bound to epoch, transaction and pair; exact protocol (`ecb7d995`)

**Files.**
- `ActivationParticipant.cs`: `Preparation` record, `CheckEpoch`, `EnterSwitching`.
- `ControlChannel.cs`: HELLO check `peer != Protocol`.

**Tests.** In `C16RrActivationTests`:
- `RR05_a_stale_prepare_finishing_after_a_takeover_neither_overwrites_nor_authorises`
- `RR05_a_repeated_transaction_id_prepared_under_an_older_epoch_is_not_reused`
- `RR05_a_lost_channel_clears_the_preparation`
- `IR97_03b_a_participant_announcing_a_future_protocol_is_refused` (a raw pipe server announces protocol 3)

**Claims to try to break:**
1. **One preparation record**, holding the epoch, the transaction, the target, `to`, the (K, M) pair and the serving head at PREPARE.
2. **After the slow load**, the epoch is re-checked (`STALE_EPOCH`; nothing replaced) and so is the head (`HEAD_CHANGED_DURING_PREPARE`).
3. **ENTER_SWITCHING** requires the same epoch and transaction and an unchanged head, and it consumes the preparation. A request for another transaction is refused without consuming it.
4. **The preparation is cleared** by any of: a newer PREPARE, an epoch advance, OPEN, LoadHead, or a lost channel.
5. **The tool accepts only its own protocol version.** Nothing is negotiated.

**Open.** OG-6 stays OPEN: the upgrade must be coordinated, as documented in B06.

### 3.4 IR101-01 (a, b): pre-BEGIN check inside the guard; a writer that loses the lock (`ecb7d995`)

**Files.**
- `ActivationEngine.cs` `Transition`:
  - `Step("PRE_BEGIN")`;
  - `keep.ThrowIfFailed()` inside the BEGIN `Lease.Authorised`;
  - `InFlight(...)` for ABORTED and DECIDED append failures.

**Tests.**
- `IR101_01a_a_beat_failing_after_the_last_check_outside_the_guard_still_prevents_BEGIN` (barrier at `PRE_BEGIN`)
- `IR101_01b_a_writer_that_cannot_append_ABORTED_reports_the_transaction_in_flight`

**Claims to try to break:**
1. A beat failure latched before BEGIN always prevents BEGIN. A beat runs under the same guard, so the in-guard check sees it.
2. A writer that cannot journal ABORTED or DECIDED never reports the transaction as aborted:
   - it reports `RECOVERY_REQUIRED` ("left in flight"), or `WRITER_POISONED` if poisoned;
   - the journal holds BEGIN (or DECIDED) only;
   - the next holder's `recover()` completes the transaction.
3. **IR101-01 (c), full scale.** See §2: 376 of 376 on `abfe0a6a`. The re-run found two further defects (§4).

### 3.5 IR101-02 (a–e): bounded first beat and the poisoned writer (`ecb7d995`)

**Files.**
- `WriterLease.cs`:
  - `KeepAliveScope`: the first beat runs on the beat thread, and the constructor waits at most `joinTimeout`;
  - `Poison`, `ThrowIfPoisoned`, `Poisoned`;
  - `Authorised`, `Acquire` and `EnsureHolderUnderGuard` refuse a poisoned writer;
  - `Release` and `Dispose` touch nothing when poisoned.
- `ActivationCli.cs`: exit code 4.
- `B06_ACTIVATION_JOURNAL.md` §2: the "Writer poisoned" operator procedure.
- `Mimamsa.Activation.TestHost`: a `stuck-heartbeat` command.

**Tests.**
- `IR101_02a_the_first_heartbeat_of_a_keepalive_is_bounded`
- `IR101_02d_a_stuck_beat_poisons_the_writer_and_its_external_lock_is_not_disposed_under_it`
- `IR101_02e_a_process_whose_heartbeat_is_stuck_blocks_the_site_until_it_is_terminated_then_recovery_succeeds`. A real host process holds `LOCK.guard` with a stuck beat. The site refuses with `LOCK_CONTENDED`; the test kills the process; another writer then takes over, recovers and activates.

**Claims to try to break:**
1. After a stuck beat, the writer:
   - makes no authorised action and does not queue on the guard;
   - writes no heartbeat, so its record goes stale;
   - never disposes the external lock or lease file while the beat may be using them.
2. The process is the unit of recovery:
   - the CLI exits 4;
   - the operator procedure in B06 is sufficient;
   - no thread is ever aborted.
3. **The earlier brief's residual statement is corrected.** A stuck beat can hold `LOCK.guard` until its process ends.

**Changed semantics.** `ActivationCoreTests.Dispose_of_a_keepalive_is_bounded_when_a_beat_stalls_in_external_lock_verification` previously asserted that the writer was still the holder after the stall. It now asserts poisoned, not holder, and the lock record unchanged (§5).

**Residual risk.** In-process recovery without the process exiting is not provided. Recovery is bounded by `lock_stale_after_seconds` after the process ends.

### 3.6 RR-02 (with IR101-03): reservation ownership and one importer per site (`19f8c3bd`)

**Files.**
- `siteops.py`:
  - reservation `token`;
  - `release()` under the site lock with a 2 s bound;
  - `release_locked()` and `_drop()`;
  - `IMPORTER_OFFSET` (2^30 + 1);
  - `importer_lock`;
  - `ImportInProgress`.
- `importer.py`: `_guarded` holds the importer lock for the whole import; the publish path uses `release_locked()`.
- `SiteOperations.cs`: `ImporterOffset`.

**Tests.** `app/kbuild/tests/test_rr02_site_operations.py`:
- `test_a_released_reservation_never_unlinks_a_live_reservation_of_the_same_release`
- `test_a_release_leaves_a_reservation_record_that_is_not_its_own`
- `test_a_second_importer_is_refused_and_never_touches_a_running_imports_temporary_generation`. A subprocess holds the lock; the site tree is byte-identical after the refusal.
- `test_the_importer_lock_is_held_for_the_whole_import_and_released_after`
- `test_importer_lock_offset_matches_the_activation_tool`
- `C16IrSiteOperationTests.Lock_offsets_and_names_match_the_python_importer` (C# side)

**Claims to try to break:**
1. **Release.** A release unlinks a reservation record only under the site lock, and only if the record still carries this importer's token.
   - If the site lock is contended at release, the owner lock is dropped and the record is left abandoned, for recovery under the site lock.
   - A live record is never unlinked.
2. **One importer per site is an enforced operational constraint**, not concurrent-import support. A second importer is refused with `IMPORT_IN_PROGRESS` before it reads or writes anything; step-0 recovery included. It does not wait.
3. **Lock order.** The importer takes the importer lock, then the site lock. The activation tool takes the guard, then the site lock. The importer never takes the guard, so no cycle exists. Please check this lock order on both Windows (per-handle byte-range locks) and Linux (OFD locks in Python, `FileStream.Lock` in .NET).

**Changed semantics.** When a reservation release is contended, the record is now left abandoned instead of unlinked outside the lock. `test_ir101_03_site_operations.py::test_a_publish_is_refused_while_another_site_operation_holds_the_lock` keeps its final assertion that the reservations directory is empty. Before it, the test now checks that every remaining record is not held by another process, then recovers abandoned records under the site lock. Lines were only added (§5).

### 3.7 RR-03 (with IR97-02 (a–c), IR101-05): KNOWLEDGE pointer under the site-operation lock; monotone late effects (`19f8c3bd`)

**Files.**
- `ActivationEngine.cs` `RollForward`: the site-operation lock is taken inside the guard for the KNOWLEDGE pointer write (`POINTER_SITE_LOCKED` step). If contended beyond the bound, it refuses with `SITE_OPERATION_CONTENDED`.
- `importer.py` and `delta.py` docstrings.
- `ImportResult.noop` comment.
- B06 "Site-operation protocol".

**Tests.**
- `RR03_an_activation_pointer_switch_waits_while_an_import_publishes`
- `RR03_a_pointer_switch_contended_beyond_its_bound_stays_decided_in_flight_and_recovery_completes_it`
- `test_a_late_refusal_leaves_only_monotone_effects_and_the_same_import_succeeds_afterwards`

**Claims to try to break:**
1. ACTIVE cannot change between the importer's re-check under the site lock and its publish rename.
2. A pointer switch contended beyond its bound (10 s):
   - writes nothing;
   - leaves the transaction DECIDED in flight;
   - is completed by `recover`.
3. **The no-op is not a validation.** It is decided from unsigned identity bytes, and nothing is written. Its labelling in code and documentation is accurate.
4. **Late-refusal effects are monotone.** The only persistent effects are:
   - write-once vault objects;
   - additions to the append-only decision index;
   - the unpublished generation moved to quarantine;
   - an abandoned reservation.

   ACTIVE, published generations and existing vault bytes never change. The same import succeeds afterwards.

**Note.** The late-refusal test found that `C16_DECISION_INDEX.json` is rewritten before the publish step; the test asserts that the rewrite only adds entries. Please judge whether this is acceptable.

**Residual risks:**
- A KNOWLEDGE switch contended at the pointer write leaves a DECIDED transaction for `recover`. This needs an import that stalls inside its publish step, because the importer holds the site lock only for its re-check and rename.
- IR97-02 (d) and IR101-05: independent execution of the mutation and regression cases is a reviewer action.

## 4. Defects found by the full-scale re-run (new; not in the re-review)

The first four full-scale re-runs failed. They exposed two defects; neither was introduced in this round. Both are logged in register §1. Each has a deterministic reproduction that failed before its fix.

### 4.1 MKR1-GRAPH-01: graph statistics after a bulk publication (`46cbf11c`)

**Symptom.** In runs 1–3, `/api/graph/stats` failed (500 or null JSON) after an in-process swap or rollback, at a different point each run. Run 4 at `293a166e` had passed. The server log, now captured per web by the journey harness, shows `Npgsql ... TimeoutException` in `GraphStore.StatsUncachedAsync`: the query hit the 30 s command timeout.

**Root cause.**
1. An in-process swap publishes the new generation by bulk COPY and serves it at once, with no ANALYZE.
2. With statistics from the previous generation only, the new `generation_id` is estimated at 1 row.
3. The edge-statistics join then matches each endpoint by scanning every node of the generation, through a join filter instead of the primary key.

**Reproduced at corpus scale.** In a scratch database (autovacuum off; 19,000 nodes and 40,000 edges per generation), the query was cancelled at 120 s. After ANALYZE, the same queries took 116 ms and 40 ms.

**Correction.** `GraphStore.PublishAsync` runs ANALYZE on the three graph tables after commit, and also on the already-published path.

**Enforced operational constraint.** PostgreSQL skips ANALYZE for a non-owner with only a warning. A publisher that does not own the tables is therefore refused with `GRAPH_STATISTICS_NOT_REFRESHABLE`.
- Today the application connects as the database owner and creates the tables itself, so its ANALYZE takes effect.
- The check uses ownership, not `MAINTAIN`, because CI runs PostgreSQL 16.

**Tests.**
- `GraphStoreTests.PublicationRefreshesPlannerStatisticsForTheNewGeneration`. It failed before the fix: "planner estimates 1 rows for the new generation, it holds 18".
- `GraphStoreTests.APublisherThatCannotRefreshStatisticsIsRefused`.

**Claims to try to break:**
1. No served generation is queried before its statistics are refreshed.
2. A role that cannot refresh statistics cannot publish silently.
3. The move to the restricted web role, planned for a later release, is correctly flagged as needing either table ownership or analysis by the owner.

### 4.2 MKR1-ACT-02: the staged-evidence check on the advisory-lock session (`abfe0a6a`)

**Symptom.** Run 4 (on `46cbf11c`) passed 284 checks, through the restore. It then aborted the B→D swap on the restored site with `KEEPALIVE_FAILED: LOCK_LOST: NpgsqlOperationInProgressException`. The abort was clean (ABORTED journaled, nothing applied), but a valid switch was refused.

**Root cause.**
1. Since `293a166e` (the MKR1-ACT-01 follow-up), one keep-alive scope spans PREPARE through the evidence re-validation.
2. `EvidenceProblem` runs outside `LOCK.guard`. For KNOWLEDGE, `KnowledgeActivationDatabase.StagedEvidenceProblem` re-digests the staged rows on the **advisory-lock session**.
3. A beat's `Verify()` uses that same session, under the guard. Two statements on one connection collide.
4. At MKR-1 scale the evidence export takes seconds, so a beat lands inside it.
5. The recovery path runs `EvidenceProblem` inside the guard and was not affected.

**Correction.**
- `KnowledgeActivationDatabase` takes a required `evidenceConnection` factory.
- The read-only check opens its own session; `ActivationCli` passes a new connection on the same DSN.
- Every effect (DB_APPLIED, reconcile, restore) still runs on the lock session under the guard.
- The lock session is now used only under `LOCK.guard`. This rule is recorded in B06 §2.

**Test.** `C16LockSessionTests.Staged_evidence_revalidation_never_uses_the_advisory_lock_session`. It holds the lock session mid-statement, with an open reader, and runs the evidence check. It failed before the fix with "Connection is busy". No timing is involved.

**Claims to try to break:**
1. No code path uses the lock session outside `LOCK.guard` while a keep-alive is active.
2. Reading the evidence on a different session from the one that applies weakens nothing. The evidence check is still one REPEATABLE READ snapshot of committed rows, and a writer whose lock session was dropped still cannot apply.
3. **Lock-session use elsewhere.** Please also check `PgActivationDatabase` and any other place that receives `() => pg.Connection`.

## 5. Changes to pre-existing tests (check that none weakens a check)

Across the 16 test files there are 14 deleted lines, all in pre-existing files: `ActivationCoreTests.cs` 2, `C16IrModelStagingTests.cs` 4, `C16S3bModelTests.cs` 6, `C16Cp1SliceTests.cs` 1, `Mkr1ScaleOperationsJourney.cs` 1. The other changed pre-existing files only gain lines.

| File | Change | Why |
| --- | --- | --- |
| `Activation/ActivationCoreTests.cs` | The stalled-keep-alive test now asserts poisoned, not holder, and the lock record unchanged. It previously asserted that the writer was still the holder. | IR101-02: deliberate change of semantics (§3.5) |
| `C16IrModelStagingTests.cs` | The staging-root path comes from `ModelStaging.StagingRoot(...)` and `ModelStaging.LeaseFile`, not `scratch/model-staging` | RR-01: the staging namespace moved; the assertions are unchanged |
| `C16S3bModelTests.cs`, `C16S3bVerificationTests.cs`, `C16S3bRealModelTests.cs` | Test support: `HashEmbedder` and the wrapper expose identity properties. `ModelReleaseBuilder` takes tokenizer bytes, extra model files and a params transform. | RR-04. The defaults equal what the builder writes, so existing tests run unchanged. |
| `C16Cp1SliceTests.cs` | Passes the new `evidenceConnection` factory | MKR1-ACT-02 constructor change |
| `kbuild/tests/test_ir101_03_site_operations.py` | Additions only. Before the existing "reservations directory is empty" assertion, the test checks that the leftover record is not held and recovers it under the site lock | RR-02: deliberate change of semantics (§3.6) |
| `Install/Mkr1ScaleOperationsJourney.cs` | `StopAll` saves each web's log beside the results | Diagnostics only; no check changed |

## 6. Outside the scope of this re-review

- **IR97-01 (c)** stays **OPEN**. Web-level evidence for two models, in-flight requests, rollback and restart with lexical fallback was not produced in this round. Semantic serving stays disabled for MKR-1, which is lexical only. This evidence remains a precondition of any semantic acceptance.
- **OG-6** stays OPEN.
- **The MKR-1 release of record** is preserved without a rebuild. No defect in this round changes its signed bytes or its reproducibility. Please challenge this if you disagree.
- **#97 and #101 code unrelated to these findings** stays under its existing reviews.
- **Production key ceremonies, HF uploads, legal promotion, gate closure and merges.** None was performed, and none is requested.

## 7. Requested output

For each item, please return one of:
- **ACCEPTED**
- **ACCEPTED WITH CONDITIONS** (state the conditions)
- **NOT RESOLVED** (with the failing scenario, ideally as an executable test)

The items:
- **The five RR findings:** RR-01 to RR-05.
- **The conditions of the six accepted-with-conditions findings:** IR97-01 (b), IR97-02 (a–c), IR97-03 (a, b), IR101-01 (a–c), IR101-02 (a–e), IR101-05.
- **The three not-resolved findings:** IR97-04, IR101-03, IR101-04.
- **The two re-run defects:** MKR1-GRAPH-01 and MKR1-ACT-02.

Please also give a judgement on each listed residual risk and changed semantic, and list any new finding you make. The owner decides acceptance and merge after your report. Nothing in this brief or in the register marks any finding as accepted.
