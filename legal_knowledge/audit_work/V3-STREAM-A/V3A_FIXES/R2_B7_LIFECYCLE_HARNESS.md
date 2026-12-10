# R2-B7-PREP: generation-switch lifecycle harness (preparation only)

Package: R2-B7-PREP. Branch: `claude/v3-r2-b7-lifecycle-harness`. Base: replacement r2 `32703e75`.
Owner decision B7 (2026-12-10): "Approve production-equivalent lifecycle testing, including repeated generation switches
and native resource-retention investigation." The testing itself runs later, in an exclusive window controlled by Codex.
This package only **prepares and fixture-tests the harness** so that the window run is turnkey.
Finding: V3A-16 (see `ACTIVATION_LIFECYCLE.md`, section 1.2 and 5). **V3A-16 stays OPEN**; nothing here closes it.

Acceptance level of every number below: **FIXTURE (SG-5)**: a copy of the SYN fixture site (two tiny generations),
development trust, disposable `v3r2_*` databases on the private loopback test cluster. **No claim is made about corpus
scale.** No production activation. No product code changed.

## 1. What changed

| file | what |
| --- | --- |
| `app/b1/tests/Mimamsa.Tests/V3r2Lifecycle/V3r2LifecycleHarness.cs` | the harness (`RunSwitchHarness`): N switches A->B->A... through the PRODUCTION activation tool against a real Mimamsa.Web process with activation enabled, readers running, per-switch sampling, outputs, verdict. Disabled unless `MIMAMSA_V3R2_LIFECYCLE=1` (an ordinary test run passes it as a no-op). |
| `app/b1/tests/Mimamsa.Tests/V3r2Lifecycle/LifecycleHarnessCore.cs` | pure parts: option parsing, target guards, sample record (CSV/JSON), least-squares summary, verdict rule, dotnet-counters CSV parser/joiner. |
| `app/b1/tests/Mimamsa.Tests/V3r2Lifecycle/V3r2LifecycleHarnessTests.cs` | 58 tests of the harness itself (guards, refusals, maths, counters join). |
| `app/b1/bench/local/v3r2_lifecycle.ps1` | the one command: guards, free-RAM and disk checks, PostgreSQL start, credentials into the process environment only, build, run, prints the verdict. |
| `app/b1/build/v3r2_lifecycle_site.py` | corpus-scale preparation: imports two kbuild builds (FULL A, then FULL or DELTA B) into a new `v3r2_*` site (development-signed; no activation state). `--dry-run` checks everything and writes nothing. |
| `app/kbuild/tests/test_v3r2_lifecycle_site.py` | 10 tests of the preparation script's guards and dry-run plan. |

None of these paths is in the corpus-build inventory or the application-release fingerprint (`build_inputs.py` /
`app_release.py`: `app/b1/tests`, `app/b1/bench`, `app/b1/build/*` except `build_sample.py`, and `app/kbuild/tests`
are outside both).

**No product hook.** A diagnostics addition to `/api/diag/memory` (GC size per generation, JIT counts) was written and
then reverted: `app/b1/src/Mimamsa.Web/Program.cs` is a `both`-class input (app_release.py BOUNDARY), so any edit would
change the corpus-build input inventory. The same data is taken from outside the process instead (below).

## 2. What the harness samples (per switch, after a forced full blocking compacting GC in the web process)

- From outside the web process: private bytes, working set, paged and virtual size, paged and non-paged pool, handle
  count, thread count, loaded module count.
- Native memory without any extra tool: a `VirtualQueryEx` walk of the web process address space: committed private,
  private executable, committed mapped, **mapped executable** (.NET W^X double-maps JIT code and stubs, so JIT code is
  MEM_MAPPED, not private), image, reserved, private region count. `native_estimate_mb` = private bytes - GC committed.
- Through the existing loopback diagnostics endpoint (unchanged): GC heap size, GC committed, GC fragmented, managed
  heap, released-slot weak references (slots / generations / AppServices still reachable).
- Optional, from outside (`dotnet-counters collect`, installed; on by default, `-NoCounters` to disable): GC size per
  generation (gen0, gen1, gen2, LOH, POH) after the last GC, cumulative JIT-compiled methods, loaded assemblies; joined
  to each sample by time.
- Released generation's SQLite files still open in the web process (exclusive-open probe; derived text and index stores
  and the site generation directory).
- Readers (2 by default): HTTP 200 / 503 / other, and responses carrying an unknown generation header.
- Optional native-heap snapshot (`-DumpAt k1,k2`): a full dump with `dotnet-dump` (installed) and its SOS
  `maddress -summary` (managed-aware region table: GC heap, loader heaps, JIT code, stubs, native heap, images), saved as
  text; the dump is deleted after the summary unless `-KeepDumps`. Diffing two summaries (for example switch 40 and
  switch 200) is the native-heap diff available without installing anything.

Outputs under `<Root>\out`: `samples_<Config>_<scale>_N<n>.csv` and `.jsonl` (one row per switch, switch 0 = baseline),
`summary_<...>.json`, `counters_<...>.csv`, `maddress_<Config>_s<k>.txt`, the test log.

## 3. Summary maths and the verdict rule (stated before any window run)

- Warm-up: the first `ceil(0.2 x N)` switches are dropped (configurable 0-0.5).
- For every metric: ordinary least squares of the value against the switch number over the remaining switches
  (the last 80%): slope per switch, intercept, standard error (n-2 d.f.), an indicative 95% interval (+/-1.96 se;
  consecutive samples are correlated, so it is indicative only), first- and last-quarter means, min and max.
- Verdict, in this order:
  - **FAILED** if any hard check failed: a switch did not complete; a released slot, generation or AppServices object
    was still reachable after a full GC; a released generation's file was still open; a reader saw an unexpected status
    or an unknown generation header.
  - **ABORTED** if the run stopped early (free-RAM floor, or an exception).
  - **INSUFFICIENT** if fewer than 16 switches remain after the warm-up.
  - **GROWING** if any limited metric's slope is >= its limit (each such metric is named).
  - **BOUNDED** otherwise.
- Proposed limits (per switch, after warm-up). **Codex decides**; each is configurable (`MIMAMSA_V3R2_LIMIT_<METRIC>`)
  and recorded in the summary:

| metric | proposed limit X | reasoning |
| --- | --- | --- |
| `private_mb` | 0.05 MiB | a quarter of the +0.21 MiB/switch residual of V3A-16 (Release N=60); at most +10 MiB over 200 switches |
| `native_estimate_mb` (private - GC committed) | 0.05 MiB | same; isolates native growth from GC commit retention |
| `handles` | 0.5 / switch | a leaked generation adds its SQLite and file handles every switch |
| `threads` | 0.05 / switch | at most one extra thread per 20 switches |
| `gc_heap_size_mb` | 0.02 MiB | a retained generation's managed graph would add far more |

- The verdict is applied to a run with N >= 200. N=20 runs are dominated by warm-up (see section 4: JIT tiering and GC
  commit still rising at switch 20), so their slopes are reported but are not a basis for a plateau conclusion.

## 4. Fixture results (SYN, this host; no claim about corpus scale)

Free RAM was checked before every run (the runner refuses below 3 GiB; the harness checks again before every switch and
stops the run, verdict ABORTED, below 3072 MiB). The host's free RAM was 3.0-3.5 GiB throughout, so the floor decided
how far the N=200 runs got.

| run | switches | verdict | wall | mean switch | private MiB base -> last (max) | slope private / native est. / GC committed (MiB per switch) | handles min-max | released slots alive / files locked | readers ok / 503 / other |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Debug N=20 (counters on) | 20/20 | GROWING (threads 0.057 >= 0.05: one +1 thread step in 16 points) | 24.6 s | 0.80 s | 37.7 -> 45.9 (53.2) | -0.32 / -0.09 / -0.23 | 515-523 | 0 / 0 | 1167 / 224 / 0 |
| Release N=20 (counters on) | 20/20 | GROWING (private 2.11, native est. 1.05) | 22.1 s | 0.73 s | 38.0 -> 77.7 (77.7) | 2.11 / 1.05 / 1.06 | 513-525 | 0 / 0 | 1149 / 208 / 0 |
| Release N=200 (counters on), attempt 1 | 18/200 | ABORTED (free RAM 3066 MiB before switch 19) | 20 s | - | - | - | - | 0 / 0 | - |
| Release N=200 (no counters), attempt 2 | **176/200** | **ABORTED** (free RAM 2894 MiB before switch 177) | 183 s | 0.92 s | 35.1 -> 56.5 (58.9) | **0.046 / -0.032 / 0.077** (switches 36-176, 140 points) | 491-511 | 0 / 0 | 11266 / 4280 / 0 |
| Release N=200 (no counters), attempt 3 | 22/200 | ABORTED (free RAM 2956 MiB before switch 23) | 22 s | - | - | - | - | 0 / 0 | - |

Observations (fixture only):
- Every switch completed; after every switch every released slot, generation and AppServices object was collected; no
  released-generation file was open; readers saw only 200 and the expected 503 during the switch window.
- Release N=20: the rise is warm-up. JIT-compiled methods rose by about 670 per switch and mapped executable memory
  (JIT code) by 0.30 MiB per switch; GC committed rose by 1.06 MiB per switch with the GC heap flat (the GC keeping
  committed regions, not live objects).
- Release, 176 switches: after the warm-up the private-bytes slope was 0.046 MiB/switch (under the proposed 0.05),
  the native estimate fell (-0.032), mapped executable memory flattened (0.004 MiB/switch), handles and threads fell
  slightly. Private bytes stayed between 40 and 59 MiB. Had the run reached 200 switches these slopes would read
  BOUNDED under the proposed limits, but the run was ABORTED by the RAM floor and is reported as ABORTED.
- The dump path (`-DumpAt`) was **not exercised** here: a dump plus `dotnet-dump analyze` would have taken the host
  below the 3 GiB floor. It is the first command of the window (W1 below).

## 5. Window commands (Stage 2; for Codex)

Preconditions: an idle host (close other applications); free RAM >= 4 GiB for the fixture runs and >= 8 GiB for the
corpus runs (two resident corpus generations 2-4 GiB plus the 3 GiB floor); this branch checked out at `<REPO>`;
`$env:MIMAMSA_DATA = '<DATA>'`; PowerShell 7. Every run writes only under its `-Root` (a new `v3r2_*` folder) and
creates and drops its own `v3r2_web_*` / `v3r2_act_*` databases. Credentials: `-UseLocalSecrets` loads the private
cluster's passwords into the runner's environment only (or set `MIMAMSA_TEST_DB` / `MIMAMSA_TEST_PG_ADMIN` yourself).

```
# W1  smoke incl. the dump path (about 1-2 min, < 1 GiB disk)
pwsh -File <REPO>\app\b1\bench\local\v3r2_lifecycle.ps1 -Root <SCRATCH>\v3r2_win_smoke -Switches 10 -Configuration Release -DumpAt 10 -UseLocalSecrets
# W2  fixture N=200 Release, native investigation with two native snapshots (about 4 min + about 2 min of dumps)
pwsh -File <REPO>\app\b1\bench\local\v3r2_lifecycle.ps1 -Root <SCRATCH>\v3r2_win_fix_rel -Switches 200 -Configuration Release -DumpAt 40,200 -UseLocalSecrets -NoBuild
# W3  fixture N=200 Release without the EventPipe session (pure native numbers; about 4 min)
pwsh -File <REPO>\app\b1\bench\local\v3r2_lifecycle.ps1 -Root <SCRATCH>\v3r2_win_fix_rel_nc -Switches 200 -Configuration Release -NoCounters -UseLocalSecrets -NoBuild
# W4  fixture N=200 Debug (about 4 min)
pwsh -File <REPO>\app\b1\bench\local\v3r2_lifecycle.ps1 -Root <SCRATCH>\v3r2_win_fix_dbg -Switches 200 -Configuration Debug -UseLocalSecrets
# W5  corpus site: dry run, then the two imports (about 30-40 min; about 3-4.5 GiB disk; 1-2 GiB RAM)
<DATA>\venv\Scripts\python.exe -I <REPO>\app\b1\build\v3r2_lifecycle_site.py --build-a <DATA>\c16mkr1\devbase\build\B-20261205-mkr1-devbase-f8a46dfa --build-b <DATA>\c16mkr1\devdelta\build\B-20261205-mkr1-devdelta-f8a46dfa --site <BUILD>\v3r2_site_corpus --work <BUILD>\v3r2_site_work --dry-run
<DATA>\venv\Scripts\python.exe -I <REPO>\app\b1\build\v3r2_lifecycle_site.py --build-a <DATA>\c16mkr1\devbase\build\B-20261205-mkr1-devbase-f8a46dfa --build-b <DATA>\c16mkr1\devdelta\build\B-20261205-mkr1-devdelta-f8a46dfa --site <BUILD>\v3r2_site_corpus --work <BUILD>\v3r2_site_work --out <BUILD>\v3r2_site_corpus.json
# W6  corpus N=20 Release (40-60 min; 2-4 GiB RAM for the web process; disk: site copy 3-4 GiB + derived stores about 1 GiB + one dump at a time 3-5 GiB)
pwsh -File <REPO>\app\b1\bench\local\v3r2_lifecycle.ps1 -Root <BUILD>\v3r2_win_corpus_rel -Scale corpus -SiteSource <BUILD>\v3r2_site_corpus -Switches 20 -Configuration Release -DumpAt 4,20 -UseLocalSecrets -NoBuild
# W7  (optional, if the window allows) corpus N=60 Release: 2-2.5 h, same RAM and disk as W6
pwsh -File <REPO>\app\b1\bench\local\v3r2_lifecycle.ps1 -Root <BUILD>\v3r2_win_corpus_rel60 -Scale corpus -SiteSource <BUILD>\v3r2_site_corpus -Switches 60 -Configuration Release -UseLocalSecrets -NoBuild
# Afterwards: keep <Root>\out of each run as evidence; remove <BUILD>\v3r2_site_corpus and <BUILD>\v3r2_site_work.
```

Each command prints `verdict <V>; switches <done>/<N>; ...` and the path of the summary. The runner exits non-zero for
FAILED and ABORTED. A W1 failure (dump or analyze exit code non-zero in `summary.dumps`) means the native-snapshot step
should be dropped from W2/W6 (the rest of the harness does not depend on it).

Corpus-scale estimates (from the V3A-16 record: about 2-3 min start-up and about 2 min of generation load per switch):

| run | duration | RAM (web) | disk |
| --- | --- | --- | --- |
| site preparation (W5) | 30-40 min (earlier full imports about 1100 s, plus the DELTA) | 1-2 GiB | 3-4.5 GiB site (bundles 1.9 + 0.6 GB) |
| corpus N=20 (W6) | 40-60 min | 2-4 GiB | 3-4 GiB site copy + about 1 GiB derived + 3-5 GiB per full dump while it is summarised |
| corpus N=60 (W7) | 2-2.5 h | 2-4 GiB | as W6 |
| corpus N=200 | about 6.5-7 h (200 x about 2 min + start-up) | 2-4 GiB | as W6 |
| fixture N=200 (W2-W4) | about 3-4 min each (0.9 s per switch measured) | < 0.2 GiB | < 1 GiB (about 0.3 GiB per fixture dump) |

Recommendation: run **N=200 at fixture scale** (W2-W4). The residual native growth of V3A-16 was observed at fixture
scale, its per-switch cost does not depend on generation size, and 200 fixture switches take minutes rather than
hours. At corpus scale run **N=20** (W6) for production-equivalence (memory budget with two resident full
generations, release of a full generation, switch time), plus W7 if time allows. Run corpus N=200 only if W6 or W7
shows a per-switch slope above the fixture slope. The corpus site and builds are suggestions (the MKR-1 development
pair already proven at corpus scale); any FULL/DELTA development pair of the replacement corpus can be used instead.

## 6. Tools

Installed and used: `dotnet-counters` and `dotnet-dump` (user .NET tools, version 10), Windows Performance Recorder
(`wpr.exe`) and `xperf.exe` (Windows SDK Performance Toolkit). Nothing was installed.

Would be needed for a per-allocation-stack native-heap diff (not installed; **not installed by this package**):
- **UMDH + GFlags** (`umdh.exe`, `gflags.exe`, "Debugging Tools for Windows" feature of the Windows SDK; only
  `dbghelp/dbgcore` are present). Needs an elevated shell to set `gflags /i dotnet.exe +ust` (user-mode stack trace
  database; registry under Image File Execution Options) and a restart of the web process.
- Alternatively **WPR/xperf heap tracing** (installed): needs an elevated shell (`xperf -start HeapSession -heap -Pids
  <pid> -stackwalk HeapAlloc+HeapRealloc+HeapFree` or `wpr -start Heap`) and WPA to analyse; the session shell here
  is not elevated.
- `dotnet-gcdump` (not installed) is not needed: the GC heap is flat and the managed side is covered by the weak
  references and `maddress`.

## 7. Tests run

| command | result |
| --- | --- |
| `dotnet test app/b1/tests/Mimamsa.Tests -c Debug --no-build --filter "FullyQualifiedName~Mimamsa.Tests.V3r2Lifecycle"` | 59/59 passed (58 harness tests + the disabled harness as a no-op); the same 59/59 with `-c Release` |
| `python -B -m pytest -p no:cacheprovider tests/test_v3r2_lifecycle_site.py` (in `app/kbuild`) | 10/10 passed |
| `python -B -m pytest -p no:cacheprovider tests/test_app_release.py tests/test_build_inputs.py -x` | 48 passed, 1 failed: `test_msbuild_evaluated_items_of_application_projects_are_covered` fails because this worktree has been **built** (MSBuild lists the restore output `obj/Mimamsa.Activation.csproj.nuget.g.props` in `MSBuildAllProjects`); it is a property of any built tree, not of this change (no file under `app/b1/src` changed). |
| fixture harness runs | section 4 |

After the runs: no `v3r2_*` database is left on the cluster; the site copies and derived stores were deleted by the
harness; outputs stayed in the session scratch folder (not committed). `mimamsa_b1*` databases were not touched (only
listed by name from the catalogue to confirm no `v3r2_*` leftovers).

## 8. Guards (the refusal tests)

- Database names the harness creates, uses or drops: `^v3r2_[a-z0-9_]{1,50}$`; anything containing `mimamsa_b1` is
  refused (`TARGET_PROTECTED`), anything else not matching is refused (`TARGET_NOT_DISPOSABLE`).
- Connection strings: loopback host only; the named database must be `postgres` or `v3r2_*`; never echoed.
- Root: absolute, last segment `v3r2_*`, not naming `mimamsa_b1`, outside the repository.
- Site source: the SYN fixture site (`MIMAMSA_TEST_SITE`) or a `v3r2_*` folder; must hold `generations/`; must carry
  **no activation-installation state** (`journal`, `activation-state`, `control`, `db`, `trust`, `exclusions`,
  `activation-log`: `TARGET_IS_INSTALLATION`, the SYN site not exempt); never overlapping the root; only read (copied).
- Generation pair: explicit or exactly two generations in the source; safe identifiers; must exist; must differ.
- Arguments: N in [10, 2000] (default 200); scale fixture|corpus; warm-up [0, 0.5]; free-RAM floor >= 1024 MiB
  (default 3072); at most 4 dumps, at switches within the run; tools must exist.
- Every guard runs before anything is created or connected to; the runner repeats the root guards.

## 9. Assumptions (fail closed)

- A1. The package instruction to run fixture N=20 and N=200 overrides the common rule "no lifecycle N>=20", which is
  read as a corpus-scale restriction; both runs used the SYN fixture only.
- A2. The runner's `-UseLocalSecrets` reads the private cluster's password files into its own process environment
  (never printed, never on a command line), as the committed MKR-1 local runners do. I did not view them.
- A3. The local PostgreSQL cluster was not running at the start; the runner started it and it was left running
  (stopping it could break other sessions that start using it).
- A4. The 3 GiB stop rule was applied as 3072 MiB of available physical memory, before the run and before every switch.
  Aborted runs were not retried more than twice.
- A5. Proposed verdict limits are proposals; the verdict applies to N >= 200 runs (section 3).
- A6. No product code changed (section 1). dotnet-counters is attached by default; it adds a constant EventPipe session
  to the web process, so W3 repeats W2 without it.

## 10. Open items

- V3A-16 remains OPEN. The window runs (W1-W7) and Codex's decision on the limits remain.
- The fixture N=200 run did not complete on this host (RAM floor at 176/200); W2-W4 must run on an idle host.
- The dump path is untested end to end (W1 is the smoke).
- Corpus-scale site preparation was dry-run only: against the MKR-1 pair it planned A =
  `R16-mkr1-devbase-f8a46dfa-20261205-ab2655a3` (FULL), B = `R16-mkr1-devdelta-f8a46dfa-20261205-d4b30c9c` (DELTA on A),
  estimated disk need 6.0 GiB (2.5 x the two bundles); nothing written. The real imports are W5.
