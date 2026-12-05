# PR #101: independent review brief (Cycle 16 Tranche B completion)

**Label: DEVELOPMENT.** This brief asks for an independent technical review. It is not an acceptance, a legal approval, a merge authorisation, a production activation, or a change to any gate, oracle, holdout, AUTH-LEDGER entry, trust root or contract. Every FG gate in `app/kbuild/config/GATE_STATUS.json` stays OPEN.

## 1. What to review

PR #101: https://github.com/hariomahlawat/mimamsa-corpus/pull/101

| Item | Value |
| --- | --- |
| Branch | `claude/c16-s4-integration`; draft against `claude/c16-stage4` |
| Head at the time of writing | `8b5e8215` |
| Review baseline | `fa69e18b`, the head of #97 (consolidated Stages 1–3) |

**Read the diff from the baseline:**

```
git diff fa69e18b 8b5e8215
```

Do not diff against `main`. Against `main` the PR shows about 3,700 files, because #97 is not merged yet. #97 is under its own independent review. Do not re-review it here, except where a #101 change alters #97 code.

Since the baseline there are 45 commits. In the product, build and contract code, 31 files change (about +3,900/−110 lines). The rest is tests, evidence and documentation.

Integration merges since the baseline:

| Merge | Source |
| --- | --- |
| `f0bf2b8a` | #98 `claude/c16-s4-site` @ `ed23f96b` |
| `68c77d8c` | #99 `claude/c16-s4-corpus` @ `72156611` |
| `16b523b4` | #100 `claude/c16-s4-core` @ `532f2bd2` |
| `b8ef30dd` | #100 `claude/c16-s4-core` @ `33b035c5` |

## 2. Priority A (required before acceptance): MKR1-ACT-01 writer keep-alive

This change affects the liveness of the activation writer fence, a safety mechanism. It is the item that most needs an independent read.

**Commits.**
- `90cf8dea`: first version, using separate scopes per call.
- `293a166e`: current version, using one span with an immediate beat.

**Files.**
- `app/b1/src/Mimamsa.Core/Activation/WriterLease.cs`: `KeepAlive`, `KeepAliveScope`.
- `app/b1/src/Mimamsa.Core/Activation/ActivationEngine.cs`: `Transition`, the span from `Lease.KeepAlive()` to `EndKeepAlive()`.
- `app/b1/tests/Mimamsa.Tests/Activation/ActivationCoreTests.cs`: three new tests (`SlowPrepareLink`, `SlowEngine`).

**Defect.**
- `Transition` beat the heartbeat once. It then waited, outside the guard, on two calls: participant PREPARE and the staging-evidence re-validation.
- At full-corpus scale those calls take longer than `StaleAfterSeconds` (30 s).
- The next fenced step then found the writer's own heartbeat stale and refused it with `NOT_LOCK_HOLDER`.
- The failure was safe: nothing was journaled and the old generation kept serving. But a live switch could not complete at full scale with default settings.

**Fix.**
- A background thread calls the existing `Heartbeat()` every `StaleAfterSeconds/3`.
- It runs from just before PREPARE until just before the DECIDED append.
- `Heartbeat()` is `Authorised(...)`. Each beat re-checks the holder, session, epoch, live-lease file, freshness and external lock under `LOCK.guard`.
- The thread stops at the first refused beat. The scope beats once as soon as it is created.

**Claims to try to break:**

1. A keep-alive can never revive a lease that is already stale or has been taken over. A beat cannot succeed after `rec.Heartbeat` has gone stale, because `EnsureHolderUnderGuard` checks freshness before writing.
2. A keep-alive never writes a lock record owned by another writer, session or epoch.
3. Takeover of a dead writer is unchanged: a dead process has no thread to beat with.
4. No heartbeat gap remains inside the span. Look at: the first beat; the period against a 30 s staleness window with a 10 s `GuardTimeout`; and a beat that waits on the guard during `BEGIN`.
5. `EndKeepAlive` runs on every exit path: exceptions from Prepare, EnterSwitching, BEGIN or EvidenceProblem, and the ABORTED path. Disposal (cancel plus `Join`) cannot deadlock against a beat that is waiting on the guard.
6. When a beat is refused with LOCK_CONTENDED because a guard section ran past `GuardTimeout`, the system fails closed: the next fenced step refuses.
7. Ending the span before DECIDED is correct. `RollForward` and the steps after it run under the guard and can no longer be starved by an earlier stale heartbeat.

**Residual risks we have identified. Please judge whether they are acceptable:**
- A writer whose main thread hangs inside PREPARE keeps its lease until the channel timeout. Liveness of the thread is not proof of progress.
- Long sections under the guard (for example `Database.Apply` in RollForward) are not covered. In run 4 at full scale no such section exceeded 30 s, but there is no structural bound.
- The keep-alive is a thread per transition, which is not usable by a non-thread-based host.

**Evidence.**
- CI 26/26 at `293a166e` on Linux and Windows, including the activation crash-point tests.
- `app/b1/evidence/c16_mkr1/OPS_JOURNEY.json`: run 4 on the final code, 376/376. Live switch 68.7 s; admission stopped about 5.2 s; 0 mixed responses.
- `A_prepare_longer_than_the_stale_interval_completes_for_the_live_writer` fails without the fix.

## 3. Priority B: contract 2.1 additions (OG-6)

These are already listed for review in `CYCLE16_CORRECTIVE_ACTION_REGISTER.md` §2. Each needs a yes/no on whether it is additive and backward-compatible for 2.0 consumers:

- B04 §6 item 11: the vector-pack verification checks. Files: `ModelStaging.cs`, `VectorPackVerifier.cs`, `VerifiedVectors.cs`.
- B06 PREPARE step: see `interfaces/B06_ACTIVATION_JOURNAL.md`.
- `C16_LOCALLY_EXCLUDED_AT_SERVING` refusal and exclusion semantics.
- `base_manifest_sha256`, the fetch-plan field, and site-side DELTA application. Files:
  - `app/contract/mimamsa_contract/bundle.py`
  - `app/importer/mimamsa_importer/delta.py`
  - `importer.py`
  - `app/kbuild/mimamsa_kbuild/delta.py`
- Streaming record store (`app/contract/mimamsa_contract/recordstore.py`): output must equal the in-memory path byte for byte (`test_s4_streaming.py`, `parity.py`).
- C21 pooling extension (`proposals/C21_POOLING_EXTENSION.md`): this is off by default. It is a proposal only, so please review it as a proposal.

**Specific questions:**
- Can a DELTA ever be applied to a base other than the one named by `base_manifest_sha256`? Consider the active and retained `delta_base` policies.
- Can prune remove the base of a staged or activating delta? Commit `4704730b` claims it cannot.

## 4. Priority C: integration and test-kit changes

- **S4-INT-01** (`f77c56c1`, `737f551f`). In `app/b1/build/c16_s3c_restore.py`, the offline kit now carries the G2, G3 and G5 deltas and refuses media that lack them. Test: `app/kbuild/tests/test_s4_integration_media.py`.
  - Question: could any path still fall back silently to a FULL import?
- **MKR1-J-01** (`b793ac6c`). The acceptance journey's graph control node changed, and a new Withheld subject was added. Please confirm this is a test correction and does not weaken a check.
- **MKR1-CFG-01** (`a7368f60`). `.gitattributes` now marks hash-pinned plans `-text`. Are there other hash-pinned inputs outside these patterns?
- **Log reads in tests.** These now go through `LogSnapshot()` under a lock (`C16Cp1SliceTests.cs`). This only removes a test race.
- **Full-scale operations journey** (`Install/Mkr1ScaleOperationsJourney.cs`). It is opt-in and filtered by name. User data in it is owned by Admin, so that preserved notes do not depend on a served document. Please confirm this choice still tests what the journey claims to test.

## 5. Evidence available (FULL-CORPUS development level)

All files are under `app/b1/evidence/c16_mkr1/`. The full narrative is in `MKR1_REPORT.md`.

| Topic | Files |
| --- | --- |
| Build and reproducibility | `RUN_build1.json`, `RUN_build2.json`, `REPRODUCIBILITY.json` |
| Document accounting | `OUTCOME_REGISTER.{json,md}`, `UNOPENABLE_ORIGINALS.json` |
| Commissioning and serving | `COMMISSION_JOURNEY.json` (124/124), `SERVING_SITE.json` |
| Load | `load-test-full-corpus-{memory,disk}.json` |
| DELTA and refusals | `DELTA_EQUIVALENCE.json`, `REFUSAL_MATRIX.json` |
| Operations | `OPS_JOURNEY_run3_aa17f9c9.json`, `OPS_JOURNEY.json` (run 4) |

The completion summary is in `docs/architecture/c16/CYCLE16_COMPLETION_REPORT.md` and `CYCLE16_COMPLETION.json`.

**Known limitations, already recorded.** Please do not re-raise these unless you disagree with the assessment:
- MKR1-OBS-01: the S9 label is a constant. It is deferred so the reproduced release stays byte-identical.
- The 12 truncated originals are excluded (MKR1-SRC-01). Re-acquiring them needs owner approval.
- The 5 Hindi Act editions are not lexically indexed.
- Build memory headroom is thin: a peak of 3.47 GB against a 4 GiB stop.
- Applying a DELTA at the site takes about 2.4× the time of a FULL import.

## 6. How to reproduce

The full-corpus runs require the private corpus and a local PostgreSQL 18 instance. A reviewer without them can still review the code and run the unit, crash-point and fixture suites:

```
dotnet test app/b1/tests/Mimamsa.Tests --filter "FullyQualifiedName~Activation"
python -m pytest app/kbuild/tests app/contract/tests app/importer/tests
```

The Linux CI run on the PR head runs everything except the opt-in full-scale journeys. The contract tests' NTFS path-hazard fixtures fail on Windows by design, and the CI runs them on Linux.

## 7. Boundaries for the reviewer

- Do not access the blind holdout, change the retrieval oracle, or alter any AUTH-LEDGER, gate, trust or signing material.
- Do not upload to Hugging Face, and do not transfer corpus or restricted material.
- Raise findings only. Do not push to the branch. Fixes are made by the development side and re-verified there.

## 8. How to report findings

Send one row per finding, using the corrective-action register's columns: ID, severity (P1/P2/P3/SRC as defined in the register), component and `file:line`, observed defect, failure scenario (concrete inputs or state leading to a wrong result), and suggested fix (optional).

Findings will be appended to `CYCLE16_CORRECTIVE_ACTION_REGISTER.md` §2. Each one will be corrected with a regression test, and the affected evidence revalidated. Independent acceptance is recorded separately and is never inferred from implementation closure.
