# V3A fixes: ACTIVATION_LIFECYCLE

Area: ACTIVATION_LIFECYCLE. Branch: `claude/v3-activation-lifecycle`. Base: `eb33cf5b` (claude/v3-integration).
Commit: see the branch tip (this file is committed together with the change; the coordinator report names the SHA).
Findings: V3A-16 (swap-rollback weak-reference finding, owner directive 7) and V3A-13 (P3, resource-specific refusal).
Owner directive 5 (activation-enabled safeguard testing on isolated disposable infrastructure) is covered by the journeys below.

**Status of V3A-16: OPEN.** Nothing here closes it. This record gives the cause found and the evidence; closure is the
owner's / Codex's decision. Acceptance level of all evidence here: FIXTURE (SG-5): SYN fixture site copy, development
trust, disposable `v3a_life_*` databases on the local test PostgreSQL. No gate is closed on real data. No engineering pass
here is a legal-correctness claim.

## 1. V3A-16: cause and implications

### 1.1 The unit-test failure (C16S3dSwapTests.cs:193, Debug only)

Cause: **test/JIT liveness, not the product** (confidence: high).
- In Debug (and at tier-0), the JIT reports untracked locals and spill temporaries as live for the whole method.
- `rig.Host.Current!.Id` at line 183 left a stack temporary that held the released slot until the test method returned.
- So the weak reference at line 193 stayed alive.

Fix: the minimal change. Line 183 now calls a `[MethodImpl(NoInlining)]` helper `CurrentId(GenerationHost)`. The
assertion is unchanged in strength: the same `Assert.Equal` and the same weak-reference assertion at line 193.
- Base: Debug fails 1 (this test).
- After: Debug passes. `C16S3dSwapTests` passed 11/11 four times running.

### 1.2 Production-equivalent lifecycle testing: a REAL product retention, now fixed

This used the real web host process (Mimamsa.Web) with activation enabled. It ran repeated A->B->A switches through the
production `Mimamsa.Activation` tool. It sampled the following, after a forced full compacting GC
(`/api/diag/memory?gc=1`, loopback only):
- private bytes and handle count, measured from outside the process;
- GC heap;
- weak references to every released slot, its GenerationStore and its AppServices. The references are taken in a
  `NoInlining` method of GenerationHost and reported by the diagnostic endpoint.

Finding before the fix, in **both Debug and Release**:
- Every swapped-in slot was collected.
- The **start-up generation's slot stayed reachable** for the life of the process, after it had been swapped out and
  released. Retained alongside it: its AppServices, its GenerationStore and its boundary. The alive mask was `1000...0`
  over 20 switches.
- Native handles were released: the released generation's SQLite files were never locked.
- Heap dump analysis (dotnet-dump, Release process):
  - `gcroot` showed no roots.
  - `dumpstackobjects` showed the slot, its boundary, its release action, the start-up disk text store and the documents
    dictionary.
  - All of these were in the stack frame of `Program.<Main>$` MoveNext, which was blocked in `app.Run()` for the whole
    process. That frame ran unoptimised (tier-0) code, whose temporaries are reported live.

Cause (confidence: high, supported by the dump and by the fix's before/after):
- The **same JIT-liveness mechanism** as the unit test, but in **product code**.
- The top-level Main runs once, so it is never re-jitted to optimised code.
- With a blocking `app.Run()`, its frame lived for the whole process and kept the start-up generation reachable.

Implications:
- One extra generation's **managed** object graph stayed resident beyond the `MaxResident = 2` budget for the whole
  process lifetime: documents dictionary, text-store objects, AppServices and graph.
- It was bounded to the start-up generation. It did not grow with further switches.
- Native handles were not leaked.
- On SYN the extra memory is small. On a full-corpus generation it would be the managed size of one loaded generation.
  That size has not been measured here; see section 5.

Fix (`app/b1/src/Mimamsa.Web/Program.cs`):
- `app.Run()` becomes `await app.RunAsync()`, so Main's frame returns. Only state-machine fields cross the await.
- The start-up locals that are hoisted into the state machine are set to null after hand-over: `initialBoundary` after
  `host.Install`, and `graph` after it is attached to `app0`. The existing nulling of `generation`, `index`, `app0` and
  the others is unchanged.

After the fix, N=20 and N=60, Debug and Release:
- every released slot, payload and services object is collected after every switch (alive mask all `0`);
- released-generation files locked: 0 at every switch;
- reader loops saw no unexpected statuses (`other = 0`, unknown generation header = 0);
- the plateau checks pass.

| run | slots alive (max) | handles min/max | private MB min/max (first->last window max) | GC heap MB |
| --- | --- | --- | --- | --- |
| Debug N=20 | 0 | 494/499 | 42.5/51.0 (51.0->47.5) | 6.8-7.1 |
| Release N=20 | 0 | 488/500 | 41.3/52.6 (51.3->52.6) | 4.9-5.3 |
| Debug N=60 | 0 | 484/503 | 42.1/52.5 (51.5->52.5) | 4.9-5.6 |
| Release N=60 | 0 | 493/508 | 41.4/78.9 (71.8->78.9) | 4.8-6.1 |

Residual observation, kept open:
- In Release N=60, private bytes rose in steps: about 66 MB at switches 20-50, then 78.9 MB at switch 60. The slope was
  +0.21 MB per switch.
- The GC heap stayed flat and the handle count stayed flat.
- The growth is therefore native or unmanaged, not managed retention. Candidates include tiered-JIT code, the native
  allocator and SQLite page caches.
- It is inside the stated tolerance (24 MB over the window), but N=60 does not prove a plateau. A longer run (N>=200) or a
  native-heap diff would settle it.

Diagnostic additions (additive, read-only):
- `GenerationHost.ReleasedSlots()`: weak references to the last 32 released slots.
- The `/api/diag/memory` endpoint now also returns `handles` and `released_slots`. It is gated as before: loopback only,
  with `Diagnostics:Enabled`.

## 2. Activation-enabled HTTP journeys (directive 5)

Infrastructure:
- disposable databases `v3a_life_web_*` and `v3a_life_act_*`, created and dropped by the test;
- a disposable SYN site copy holding G1 and G2;
- a real web process with activation enabled, disk text store and disk index;
- the production activation tool with a PostgreSQL advisory lock. The DSN is passed only in the child's environment.

Test: `V3aActivationLifecycleTests.ActivationEnabledHttpJourneys`. Results, Debug and Release (post-fix run, every check
passed):

| journey | checks | Debug | Release |
| --- | --- | --- | --- |
| safeguards_access: anonymous 401 (search, document, admin), user 403 (admin overview, audit, accounts, withdraw, reinstate), admin withdraw without CSRF 403, nothing withdrawn by refused attempts, admin 200 | 11 | pass | pass |
| serve_initial_generation | 3 | pass | pass |
| activate_prepare_and_swap_to_second_generation (in-process swap, G1 released, journal OPEN on G2) | 4 | pass | pass |
| withdraw (Admin only; 404 and absent from search afterwards) | 3 | pass | pass |
| reinstate | 2 | pass | pass |
| audit_rows | 3 | pass | pass |
| rollback | 3 | pass | pass |
| reactivate | 2 | pass | pass |
| tool_killed_during_prepare_then_recover (PRE_BEGIN) | 4 | pass | pass |
| web_killed_during_prepare_then_restart | 3 | pass | pass |
| tool_killed_during_swap_then_recover (POINTER_WRITTEN) | 4 | pass | pass |
| web_killed_during_swap_then_restart_and_recover (web and tool killed at DECIDED; not serving 503 until recover) | 3 | pass | pass |
| writer_poisoned_then_recover (stuck writer WRITER_POISONED; serving continues on G1; contender LOCK_CONTENDED exit 2; head unchanged; takeover recover; activate) | 8 | pass | pass |
| no_passage_embedding_under_activation (Hybrid cache dir and provision hybrid both refused SITE_EMBEDDING_REFUSED; no cache dir created) | 4 | pass | pass |

Note on poisoning: a stuck writer that holds the lease outside a transaction does **not** stop serving. It changes neither
the marker nor the head. Its effect is to exclude other writers (LOCK_CONTENDED) until the lease is taken over. The
journey asserts exactly that behaviour; it is the existing design and has not been changed.

## 3. V3A-13: resource-specific memory refusal

Change (`app/kbuild/mimamsa_kbuild/resources.py`, `stages.py`, `verify.py`):
- `run_child()` runs a budgeted child as before (captured output, same env and creation flags). It also returns the
  child's own **peak committed bytes**, read with `GetProcessMemoryInfo` from the child's handle before the handle closes
  (Windows only; `null` elsewhere).
- `memory_limit_refusal()` classifies a failed child as **`BUILD_MEMORY_LIMIT`** when one of these holds:
  - stderr shows out of memory ("Out of memory.", OutOfMemoryException, 0x8007000E, GC heap initialisation failed);
  - the exit status is a commit refusal (STATUS_NO_MEMORY, STATUS_COMMITMENT_LIMIT);
  - the job peak reached 95% or more of the job limit.
- The refusal names:
  - the limit hit (`job_memory_limit` or `dotnet_gc_heap_hard_limit`) and its **cap value**;
  - every cap in force (GC heap hard limit, job limit, budget);
  - the **measured** child peak and job peak;
  - the **stage** and the child;
  - the **evidence**: exit code, status, stderr marker, stderr tail, and the basis of the inference.
- Values that were not measured are `null`; nothing is guessed.
- Any other failure keeps its generic code: `BUILD_ACCEL_FAILED` for KBuildAccel, `BUILD_TOOL_FAILED` for the central B04
  verifier.
- It is still a `BuildRefused` raised inside the stage, so the **single-writer and partial-stage cleanup semantics are
  unchanged**: only `<sid>.partial` remains, and it is discarded on restart. The B04 verifier's scratch text store is still
  removed (tested).

Example: a real KBuildAccel child with the GC heap limit set below what the runtime must reserve:
`BUILD_MEMORY_LIMIT` "KBuildAccel stopped at the configured memory limit in S6: dotnet_gc_heap_hard_limit = 2.0 MiB
(... job limit not in force, budget 1024.0 MiB); measured child peak committed 2.0 MiB ...; evidence: exit 0x80008089,
stderr '0x8007000e'".

The producer's pilot hard stop was a 1 GiB job, so a 512 MiB GC limit, with exit 0xE0434352 "Out of memory.". It is
reproduced as a classification test. The expected result is `BUILD_MEMORY_LIMIT`, limit `dotnet_gc_heap_hard_limit`, cap
512 MiB, stage S6. It was not re-run at corpus scale (no full build without go-ahead).

## 4. Tests and commands

Runner (scratch, not committed):
- `<SCRATCH>/v3a/ACTIVATION_LIFECYCLE/run_suite.ps1 -Tree <tree> [-Filter ...] -Tag <t>`
- It starts the local test PostgreSQL and creates and drops `v3a_life_base_*` and `v3a_life_xfer_*`. Passwords go into
  the environment only.
- It runs `dotnet test app/b1/tests/Mimamsa.Tests -c Debug|Release --filter <f>`.

Full .NET suite:
| tree | Debug | Release |
| --- | --- | --- |
| base `eb33cf5b` | 654/655 (1 failed: C16S3dSwapTests rollback weak reference, i.e. V3A-16, pre-existing) | 655/655 |
| this branch | 657/657 | 656, 655 and 654 of 657 in three full runs. The failures differed in each run and are listed below. |

The host was shared and loaded to 83-99% CPU by other work during the Release runs. Each full Release run failed a
**different** set of timing-sensitive tests:
- Run 1: SiteDatabaseInstallTests Npgsql timeout.
- Run 2: C16RrActivationTests RR05, with a 10 s wait; and ActivationPgTests session-drop, with an Npgsql read timeout.
- Run 3: MidTransferWithdrawal; SafetyHttp lock window; C16S3dWebTests swap, which got NOT_LOCK_HOLDER because the
  writer lease went stale under load.

Every one of these passed when re-run in isolation, in Release:
- 3/3 x3 and 3/3 x2 on this branch;
- the same tests on base: 3/3 x2 and 3/3 x1.

None of these tests exercises the changed lines: Main's run/await and nulling, the diagnostics fields, or the kbuild
refusal. They are classified as load-induced flakes, not regressions. A clean full Release run on an idle host is still
owed, and should run in the exclusive window.

Targeted tests:
- `V3aActivationLifecycleTests` (2 tests): Debug 2/2, Release 2/2.
- With `MIMAMSA_V3A_SWITCHES=60`: Debug 1/1, Release 1/1.
- `C16S3dSwapTests` (Debug): 11/11 x4.
- kbuild:
  - `python -I -m pytest app/kbuild/tests/test_v3a13_memory_refusal.py` 12/12. This includes one real KBuildAccel
    hard stop and one real child peak measurement.
  - `test_v3_memory.py` passes.
  - Full kbuild suite `python -I -m pytest app/kbuild/tests`: 202/202. That run was before the last two central-B04
    tests were added; both pass in the 12/12 file run above.

Negative cases (must fail closed): anonymous 401; user 403 on all admin routes and mutations; admin mutation without CSRF
403; site embedding refused at start-up under activation; LOCK_CONTENDED while the lease is held; 503 while not serving
during an in-flight journal; non-memory child failures keep their generic refusal; memory stops are refused (never
treated as success).

## 5. Residual limits and heavy verification

- V3A-16 remains OPEN pending owner / Codex review.
- Residual items:
  - the Release native private-bytes rise (section 1.2);
  - the size of the managed retention for a full-corpus start-up generation before the fix. This is not measured. For
    reference, the research web process with the full corpus generation has about 5.4k documents and 284k passages, with
    a 0.18 GB text store and a 0.22 GB index on disk. Its in-process managed footprint was not sampled here.
- Corpus-scale lifecycle verification, which has not been run:
  - run the switch test against two full generations, for example the corrected-r3 bundle, in an exclusive window;
  - estimate: about 2-3 min start-up and about 2 min per generation load per switch, so N=20 takes 40-60 min;
  - peak RAM: two resident generations (budget about 2-4 GB);
  - disk: 2.5-3 GB for the site copy plus about 0.5 GB of derived stores per generation.
  - The corrected-r3 bundle exercise was **not** done in this task. Earlier imports took about 1100 s.
- Resources observed in this task (SYN):
  - web process private bytes 41-79 MB;
  - test host under 1 GB;
  - one heap dump of 79 MB;
  - scratch about 2.1 GB, including a 1.35 GB base tree copy and about 0.7 GB of pytest build trees;
  - full .NET suite about 2.5-3.5 min per configuration;
  - the lifecycle test about 1.5 min per configuration.
- Deliberately not changed:
  - the activation engine, the writer lease and its semantics, and GenerationHost swap logic (only the diagnostics were
    added);
  - the existing C16S3dSwapTests assertions;
  - Codex material;
  - the build-tree copies.
