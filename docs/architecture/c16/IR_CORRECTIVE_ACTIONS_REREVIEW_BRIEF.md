# Independent re-review brief: corrective actions for the #97 and #101 reviews (C16-IR97-01..04, C16-IR101-01..06)

**Label: DEVELOPMENT.** This brief asks for an independent technical re-review. It is not an acceptance, a legal approval, a merge authorisation, a production activation, or a change to any gate, oracle, holdout, AUTH-LEDGER entry, trust root or contract version. Every FG gate in `app/kbuild/config/GATE_STATUS.json` stays OPEN. Nothing has been merged.

## 1. What to review

| Item | Value |
| --- | --- |
| PR | https://github.com/hariomahlawat/mimamsa-corpus/pull/101 (draft) |
| Branch | `claude/c16-s4-integration` |
| Head at the time of writing | `2184e0be` (CI 26/26 green, Linux and Windows) |
| Baseline (the code the reviews examined) | `a6dba5e1` |
| Original reviews | [#97 review 6207859027](https://github.com/hariomahlawat/mimamsa-corpus/pull/97#pullrequestreview-6207859027) (static review of `fa69e18b`); [#101 review 6207859265](https://github.com/hariomahlawat/mimamsa-corpus/pull/101#pullrequestreview-6207859265) (static review of `a6dba5e1`) |
| Register | `docs/architecture/c16/CYCLE16_CORRECTIVE_ACTION_REGISTER.md` §2.1 (one row per finding) |
| Reproduction evidence | `app/b1/evidence/c16_ir/` |

**Read the diff from the baseline:**

```
git diff a6dba5e1 2184e0be
```

**Size of the change:**
- Product code: 21 files, about +1,070/−190 lines (`app/b1/src`, `app/contract/mimamsa_contract`, `app/importer/mimamsa_importer`).
- Tests: 13 files, about +1,500/−5 lines.
- The rest is evidence and documentation.

The #97 findings were fixed on this branch because it contains #97.

**Commits:**

| Commit | Findings |
| --- | --- |
| `4f815fcb` | IR101-01, IR101-02 |
| `05c7336e` | IR97-04, IR101-04 |
| `2ee7fbb9` | IR97-01 |
| `08d209df` | IR97-03 |
| `54c7d0fe` (tests only, committed first), `2bcf66fd` (fix), merged in `73c1f78d` | IR97-02, IR101-05 (written by a delegated agent on its own branch, reviewed before merge) |
| `541df947` | IR101-03, IR101-06 |
| `789c69cd`, `2184e0be` | CI fixes on Linux, test infrastructure only (see §4) |
| `92f03ad6`, `e347aa24` | Register and PROGRESS only |

## 2. How the corrections were established

**Method, applied to every finding:**
1. Write an executable test against the baseline `a6dba5e1` and confirm that it fails there.
2. Find the root cause.
3. Make the minimal correction.
4. Confirm the same test passes after the fix.
5. Re-run the affected suites.

All ten findings reproduced; none is disputed. The pre-fix outputs are committed under `app/b1/evidence/c16_ir/`:
- `*_REPRO.md` write-ups;
- `*.cs.txt`: the pre-fix C# reproductions, written against the baseline API only;
- `*_PREFIX_*RUN.txt`: captured pre-fix runs.

**Please re-run at least one reproduction per finding yourself.** Check out `a6dba5e1` in a separate worktree, copy in the regression test (or the `*.cs.txt` reproduction), and run it there. Then run the same test at the head.

**Re-run results at the head:**

| Suite | Result |
| --- | --- |
| CI | 26/26 |
| Python, Windows host | importer 302; kbuild 129; contract unchanged (only the known Windows NTFS path-hazard tests fail) |
| C#, Windows host | 282 of 285 in Debug |

The three Debug exceptions:
- The two S3-D web tests need the private database. Through `app/b1/bench/local/c16_ir_dbtests.ps1` they pass, 34/34 together with the CP-1 and S3-C restore journeys.
- `C16S3dSwapTests` rollback GC/WeakReference also fails in Debug on the baseline, and passes in Release.

## 3. Per finding: the claims to try to break

For each finding: what changed, where, the regression tests, and the claims we ask you to attack. The residual risks listed are the ones we know of; please judge whether each is acceptable and look for others.

### 3.1 IR101-01 / IR101-02: keep-alive failure propagation and bounded termination (`4f815fcb`)

**Files.** `WriterLease.cs` (`KeepAliveScope`, `EnsureHolderUnderGuard`, `HeartbeatWriteHook` test seam), `ActivationEngine.cs` (`Transition`), `PgActivation.cs` (Verify `CommandTimeout = 5`).

**Tests.** In `ActivationCoreTests`:
- `A_beat_refused_by_guard_contention_fails_the_transition_although_the_lease_is_still_fresh`
- `..._with_expired_freshness_also_changes_nothing`
- `A_beat_failing_after_BEGIN_aborts_the_transaction_instead_of_deciding`
- `A_heartbeat_write_fault_is_latched_and_never_escapes_the_beat_thread`
- `Dispose_of_a_keepalive_is_bounded_when_a_beat_stalls_in_external_lock_verification`
- `Freshness_is_rechecked_after_a_slow_external_lock_verification`

**Claims to try to break:**
1. Any refused or faulted beat in the span stops the transition from deciding:
   - before ENTER_SWITCHING it refuses;
   - between ENTER_SWITCHING and the BEGIN authorisation, the participant reopens;
   - after BEGIN the transaction is ABORTED with `KEEPALIVE_FAILED`.

   Look for a path on which DECIDED can be appended after a beat failed. Pay particular attention to a beat that fails between the last `ThrowIfFailed` and `EndKeepAlive`.
2. No exception type escapes the beat thread. All are mapped to a refusal and latched, the first failure wins, and the process cannot crash from a beat.
3. `Dispose` is bounded (`GuardTimeout + period + 10 s` by default). On timeout it latches `KEEPALIVE_STUCK`, which fails the transition.
4. A slow external lock verification cannot make a stale lease look fresh, because freshness is re-checked after `Verify` under the guard.

**Residual risks:**
- After a `KEEPALIVE_STUCK` timeout, the stalled beat thread stays alive in the background. It cannot be aborted in .NET. It holds no guard that blocks recovery, but it is still a leaked thread.
- A main thread that hangs inside PREPARE keeps its lease until the channel timeout. This was already flagged in the #101 brief.

### 3.2 IR97-04 / IR101-04: transactional intelligence-release staging (`05c7336e`)

**Files.** `ModelStaging.cs` (steps 4–7 rewritten, `TryDeleteDir`), `ActivationStores.cs` (`GenerationCatalog.WriteModelRecord`).

**Tests.** `C16IrModelStagingTests`:
- theory with the variants `same_files_bad_pack`, `other_model_fails_to_load`, `other_model_valid`;
- a byte-identical restage;
- a new id refused late;
- a concurrent staging.

**Claims to try to break:**
1. A refused restage of an installed release id leaves the whole `models/<id>` tree byte-identical, verified, and able to activate and serve.
2. Release ids are immutable. A different model under an installed id is refused (`MODEL_RELEASE_ID_CONFLICT`) before anything is written.
3. All checks run on a private copy under `scratch/model-staging/<id>.<rand>`:
   - the self-test;
   - the dimension check;
   - the spot re-embed;
   - the filtered-generation check.

   The commit is a single `Directory.Move` for a new id. For a byte-identical restage it is an atomic addition of new vectors, with the evidence merged.
4. A second concurrent stager is refused (`MODEL_STAGING_LEASE_HELD`).

**Residual risks:**
- A crash between the move of a new id and the end of the call leaves a verified installation. That is intended, but please check that the evidence written inside the private directory is complete before the move.
- An unverified leftover from an earlier crash is set aside, not deleted. Check that "set aside" can never collide with a live directory.

### 3.3 IR97-01: knowledge and model identity binding (`2ee7fbb9`)

**Files.**
- `app/b1/src/Mimamsa.Web/SlotModelBinding.cs` (new)
- `GenerationHost.cs` (slot `Models`, `Key`, `SemanticBound`; `ModelPart`; `KeyFor`)
- `Program.cs` (`LoadSlot`, `InitialBoundScorer`, middleware pin → slot key, `semanticForRequest`)
- `VerifiedVectors.cs` (`modelRelease` parameter, `InstalledModelSha`)
- `SiteInspector.cs` (`SemanticSearchEnabled`)

**Tests.** `C16IrModelBindingTests`, four tests:
- refuse M1→M2 at PREPARE;
- rebind M1→M1b with an in-flight request, then roll back;
- restart onto an unservable pair;
- a scorer built only from its own release.

**Claims to try to break:**
1. A served slot is keyed by (knowledge id, model release id). A request pinned to (K, M1) keeps M1's slot and scorer while (K, M2) is served.
2. A slot's scorer uses the vectors of exactly its model release:
   - Path A (the generation's own pack) applies only if the pack's model sha equals the bound release's model sha.
   - Path B applies only to `models/<release>`.
3. A semantic-enabled pair whose model is not the process's query embedder is never served:
   - PREPARE refuses (`MODEL_NOT_SERVABLE`), and the old pair keeps serving;
   - a restart onto such a pair does not serve (fail closed).
4. A request takes the semantic path only when `pin.SemanticSearch && slot.SemanticBound`.
5. At most two resident slots still holds with composite keys, under rollback and under repeated model-only transitions.

**Residual risks:**
- Switching the active model to a different model requires restarting the web process with that model's embedder. The restarted process does not serve until the MODELS transition completes, which is a short outage.
- This path is development-only: production refuses model releases.
- The MKR-1 release is lexical-only, so this finding does not apply to it.

### 3.4 IR97-03: B06 channel protocol versioning (`08d209df`)

**Files.**
- `ControlChannel.cs`: `Protocol = 2`, HELLO `protocol` and `capabilities`, and an `EmulateProtocol1` test seam.
- `ActivationParticipant.cs`: `_preparedTxn`; EnterSwitching requires PREPARE.
- `ActivationEngine.cs`: `ParticipantProtocolMismatchException`, which maps to `PARTICIPANT_PROTOCOL_MISMATCH`.
- `B06_ACTIVATION_JOURNAL.md`: section "Channel protocol versions and the upgrade requirement".

**Tests.** In `ControlChannelTests`: a protocol-2 tool against a protocol-1 web; a protocol-1 tool against a protocol-2 web; an in-process skipped PREPARE.

**Claims to try to break:**
1. Mixed versions are refused in both directions before any journal record is written. A protocol-1 peer can never be driven into ENTER_SWITCHING without PREPARE.
2. The documented upgrade (tool and web upgraded together, at OPEN) is the only path, and the documentation states it.

**Open.** OG-6 remains open by design. The PREPARE change is not wire-compatible across versions, which is the reviewer's own disposition. Please confirm that the documentation states the upgrade requirement correctly.

### 3.5 IR97-02 / IR101-05: signed-snapshot binding (`54c7d0fe`, `2bcf66fd`)

**Files.**
- `app/contract/mimamsa_contract/issues.py`: `ValidatedSnapshot`, `MediaChanged`.
- `bundle.py`: one read of RELEASE.json, checksummed and parsed from that same read; `_sealed`.
- `importer.py`: `_bound_to`, `_declares_delta_signed`, resume re-validation, research files read before the vault.
- `delta.py`: `full_state(snapshot=...)`.
- `c16.py`: `signed=`.
- `streaming.py`: `PathFiles(sums=)`.

**Tests.**
- `app/importer/tests/test_snapshot_binding.py` (14)
- `app/kbuild/tests/test_snapshot_binding_delta.py` (7)

Pre-fix run: 12 failed, 9 passed (`IR97_02_IR101_05_PREFIX_RUN.txt`).

**Claims to try to break:**
1. Every identity, sequence, inventory and binding decision, and the generation record, comes from the bytes that `validate_bundle` verified:
   - the SHA256SUMS bytes the signature covers;
   - the RELEASE.json bytes that were checksummed and parsed.

   It never comes from a fresh read of the media.
2. Every component file read after validation is checked against the signed sums at the moment of use. A mismatch is an `ImporterError` before any persistent effect.
3. Resume re-validates the media and must match the pending generation's recorded snapshot.
4. A DELTA consumes only the delta's snapshot and the base media's own snapshot.
5. No validation, signature, restricted-material, withdrawal or classification check was weakened. Static-media outputs are unchanged, as the parity tests show.

**Residual risks** (reported by the implementing agent):
- The no-op path is still decided from unvalidated bytes. It has no persistent effect, which is tested.
- The in-memory validator path (kbuild build stages) attaches no snapshot.
- `c16.run` checks its reads only when it is passed `signed=`. The importer always passes it.

### 3.6 IR101-03: DELTA import, retention and activation coordination (`541df947`, `789c69cd`, `2184e0be`)

**Files.**
- `app/b1/src/Mimamsa.Core/Activation/SiteOperations.cs` (new)
- `ActivationEngine.cs` (`Prune`, `Protected(..., out unknown)`, `Preflight`)
- `ActivationStores.cs` (`DeltaBase` returns `(Known, Base)`; `Directories()`)
- `app/importer/mimamsa_importer/siteops.py` (new)
- `importer.py` (reservation before D1–D3; `_delta_base_still_valid`; `_refuse_publish`; `configure_site` creates the lock file)
- `B06_ACTIVATION_JOURNAL.md` (section "Site-operation protocol")

**Tests.**
- `C16IrSiteOperationTests` (11)
- `app/kbuild/tests/test_ir101_03_site_operations.py` (5)

**Pre-fix reproductions.**
- C#: Prune removed the base of a staged delta with a malformed record, 4/4.
- Python: a delta was published over a pruned base, and over a base no longer ACTIVE, 2/2.

**The protocol:**
- `SITE_OPERATION.lock` is the shared serialisation point: an OS byte-range lock at offset 2^30.
- Before the base is read, the importer writes a durable reservation, `import-reservations/<release>.json`. While it lives, the owner holds a lock on that file.
- Prune keeps the bases of live reservations, and moves abandoned reservations to quarantine.
- Immediately before the publish rename, the importer re-checks under the site lock:
  - that the base is retained;
  - that its manifest is still `base_manifest_sha256`;
  - under policy `active`, that the base is still ACTIVE.
- The classification fails closed: if a record cannot be classified, or a live reservation cannot be read, Prune removes nothing.

**Claims to try to break:**
1. **Linearisation.** Every prune falls wholly before a delta publish (the re-check refuses the import) or wholly after it (the staged generation's delta record protects the base). Look for an interleaving in which a base is removed while a delta bound to it is published or about to be published.
2. **Activation is deliberately not taken under the site lock.** We argue that a pointer switch between the importer's re-check and its rename cannot be told apart from one just after the publish, which is permitted: the staged generation is a complete FULL state, and its base stays protected while it is staged or activating. Please attack this argument specifically.
3. **Recovery.** An abandoned reservation (dead importer) is recovered, by being moved, never deleted, only under the site lock. A live one is never recovered.
4. **Fail closed.** Releasing a reservation in the importer's `finally` happens without the site lock. A Prune that sees the file vanish mid-read fails closed: the recovery `File.Move` fails and Prune is skipped. Check that no other mid-release state leads to removal.
5. **Platform semantics.**
   - Windows byte-range locks are per handle.
   - On Linux, `siteops.py` takes open-file-description (OFD) locks, so a close of another descriptor of the same file by the importer process cannot drop its lock.
   - .NET's `FileStream.Lock` on Unix must conflict with those OFD locks across processes. The Linux CI job exercises this: the C# tests hold the lock from a child `python3` process.
   - Is the cross-language lock contract sound on both platforms? On a POSIX host without OFD, `siteops.py` falls back to classic `lockf` (documented caveat).
6. **Refusal at publish.** When the publish is refused, the unpublished generation is quarantined. Vault objects and the C16 decision index were already written, which matches the existing "a crash can only leave the site stricter" rule. Is that acceptable for a refusal, as opposed to a crash?

**Residual risks:**
- A staged delta generation can itself still be pruned while its base is kept. This is pre-existing retention semantics, unchanged.
- The lock offset and file names are a cross-language contract. A test checks that the constants match, but there is no shared definition file.

**Test-infrastructure changes to inspect.**
- `configure_site` now creates the empty lock file.
- The one committed fixture site (`app/b1/tests/Mimamsa.Tests/fixtures/c16_b01/site`) was regenerated with the importer's own tool (`c16_cases.py`). The only change is the added empty `SITE_OPERATION.lock`.
- On POSIX, the C# tests return early if `python3` is unavailable to hold a lock in a second process.

### 3.7 IR101-06: scalability wording (`541df947`)

**Files.** `recordstore.py` (new "Scale" section), comments in `bundle.py` and `importer.py`, `CYCLE16_COMPLETION_REPORT.md`, `app/b1/evidence/c16_mkr1/MKR1_REPORT.md` (a dated correction note; the measurements are unchanged).

**Claim to check.** The documentation now separates two things:
- **Streamed record payloads.**
- **In-memory indexes that grow linearly with the population:** BundleContext, the manifest file list, SHA256SUMS entries, and the importer's id maps and generation id lists.

The only quantitative statements are:
- the two measurements: 137 MB at 290 documents, 182 MB at 4,302 documents;
- an estimate of about 11 KB per document, explicitly labelled as an extrapolation.

No streaming code changed.

## 4. Changes to pre-existing tests (check that none weakens a check)

Across the 13 test files, 5 deletions in total, all in pre-existing files:

| File | Change | Why |
| --- | --- | --- |
| `C16S3bModelTests.cs` | `Site(...)` made `internal static` | Reused by the new IR tests |
| `C16S3bServingTests.cs` | Structural assertions on `Program.cs` now point at the bound path (`SlotModelBinding.Scorer` → `VerifiedVectors.Load(... modelRelease: bind)`) | The single-loader assertion is kept, one level down |
| `C16S3dSwapTests.cs` | Test rig sets `ModelPart = _ => null` | A knowledge-only swap rig with no embedder, matching `Program` without an embedder |
| `ActivationCoreTests.cs`, `ControlChannelTests.cs` | Additions only | — |
| `app/importer/tests/test_snapshot_binding.py` (new in this change) | Two tests opt out of `MIMAMSA_IMPORTER_PARITY` | The frozen S3-A parity reference contains the IR97-02 defects these tests prove fixed. Their other 12 tests, and the rest of the suite, still run under parity |

## 5. Outside the scope of this re-review

- **#97 Stages 1–3 and #101 code unrelated to these findings.** They stay under their existing reviews. MKR1-ACT-01 (the keep-alive itself) was Priority A of the #101 brief; §3.1 here covers only the failure propagation added on top of it.
- **The MKR-1 release of record.** It is preserved without a rebuild: none of the defects changes its signed bytes or its reproducibility. Please challenge this if you disagree.
- **Production key ceremonies, HF uploads, legal promotion, gate closure and merges.** None was performed, and none is requested.

## 6. Requested output

For each of the ten findings, please return one of:
- **ACCEPTED**
- **ACCEPTED WITH CONDITIONS** (state the conditions)
- **NOT RESOLVED** (with the failing scenario, ideally as an executable test)

Please also give a judgement on each listed residual risk, and list any new finding you make. The owner decides acceptance and merge after your report. Nothing in this brief or in the register marks any finding as accepted.
