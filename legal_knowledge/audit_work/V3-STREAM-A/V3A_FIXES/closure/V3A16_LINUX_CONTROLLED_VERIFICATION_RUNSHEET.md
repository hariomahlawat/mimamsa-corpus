# V3A-16: controlled Linux verification, run sheet (prepared 2026-12-14; NOT executed)

**Status.** V3A-16 stays **OPEN**. Two things do not resolve the adverse result:
- **Ordinary Linux CI.** The `b1` job is green at `71f3480c`, but CI runs the lifecycle test at its default N=20 on a
  shared runner. CI runners do not control host load, and they do not compare against native-heap evidence.
- **The CI pass at `4aeb4532`.** That run recorded `private_mb_external` slope 3.412 MB/switch (318.2 → 356.7 MB). The
  same application code passed elsewhere, so the result is non-deterministic. It is preserved as adverse evidence; it
  was not re-run until it passed, and the criterion was not relaxed.

This sheet prepares the controlled run that the closure register requires. Running it needs an owner-approved
**resource window** on a disposable Linux host. It must not:
- run alongside a Codex run;
- touch the active installation or the `mimamsa_b1*` databases;
- change system-wide GC, pagefile, security or service settings;
- restart processes periodically as a substitute for correction.

## Preconditions (check, do not change)

1. A disposable Linux host or VM. Record and do not alter:
   - kernel;
   - glibc version (`ldd --version`);
   - CPU count;
   - RAM;
   - swap.
2. The .NET SDK version the CI workflow installs (`.github/workflows`, `setup-dotnet`). Record `dotnet --info`.
3. A disposable PostgreSQL instance created for this run only. `MIMAMSA_TEST_DB` and `MIMAMSA_TEST_PG_ADMIN` point at
   it. It is never a `mimamsa_b1*` database.
4. The candidate pin is checked out clean (`git status` empty). Record the exact commit.
5. Record host idleness before the start: `uptime` and `vmstat 5 3`.

## Runs (each its own process; evidence directory per run)

| Run | Configuration | Switches | Purpose |
|---|---|---|---|
| L1 | Release, Workstation GC as committed | `MIMAMSA_V3A_SWITCHES=200` | The N200 criterion, unchanged at 0.05 MiB/switch |
| L2 | Release, as committed | 200, repeated three times | Non-determinism: the same criterion on each repetition |
| L3 | Release, as committed, plus process-level native observation | 200 | Native versus managed growth |
| L4 | Release, as committed | 1000, only if L1–L3 pass | The long plateau |

**Command template** (one run; nothing system-wide):

```
MIMAMSA_V3A_SWITCHES=200 MIMAMSA_V3A_EVIDENCE_DIR=<SCRATCH>/v3a16-linux/<run> \
dotnet test app/b1/tests/Mimamsa.Tests -c Release --filter "FullyQualifiedName~V3aActivationLifecycleTests.RepeatedSwitchesInTheRealWebHostReleaseEverySlotAndPlateau"
```

**L3 observation.** This uses process-level observation only: no environment change to the allocator and no tracing
of the system. Sample the test host process's `/proc/<pid>/smaps_rollup` (Rss, Pss_Anon, Private_Dirty) and `/proc/<pid>/status` (VmRSS,
RssAnon, Threads) every 10 switches, alongside the harness's own `private_mb_external`, `handles_external` and
`gc_heap_size_mb`.

An allocator-arena experiment (for example `MALLOC_ARENA_MAX`) is a separate, explicitly labelled diagnostic run. It
never replaces the as-committed result.

## Acceptance (unchanged, no relaxation)

- The harness plateau assertion passes in every run, with the unchanged tolerances: handles 24, private MB 24, GC heap
  8 MB, a 4-cycle warm-up, first versus last window.
- The N200 slope is ≤ 0.05 MiB/switch for private bytes in **every** repetition of L1/L2. A single failing repetition
  keeps V3A-16 OPEN.
- Every released slot is collected and 0 files are locked, as the harness asserts.
- Adverse results are preserved exactly as produced. Runs are not repeated until they pass, and a resumed or aborted
  run is not reported as uninterrupted.

## Evidence to hand Codex

For each run:
- the `v3a_life_switches_<config>.json` files;
- the L3 samples;
- the host record;
- the exact commit;
- the full test log.

Also include a table of every repetition, failures included, and the SHA-256 checksums of all of these files.
