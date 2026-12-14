# V3A-16: focused diagnosis of the Windows lifecycle memory result (2026-12-14)

**Status.** Producer diagnosis for independent review. **V3A-16 stays OPEN.** The acceptance predicate is unchanged.
Signing stays on HOLD.

**What was not done.** No product code changed. No corpus N20 was re-run: free RAM was 3.3–4.4 GiB, below the
5,567 MiB launch requirement, and repeating N20 to obtain a pass is excluded. Codex's candidate `1e6b88dd`, its
fresh cache and its S0–S2 outputs (`<BUILD>/v3-independent-1e6b88dd-s0s2`) were not touched.

## 1. Inputs, and one that was not available

**Codex's adverse corpus N20.** The owner relayed the result:
- 20/20 switches;
- 0 hard lifecycle failures;
- Workstation GC;
- private slope −0.119 MiB/switch;
- `native_estimate_mb` slope +2.083 MiB/switch;
- verdict GROWING.

**Codex's raw samples, ledger and diagnostics are not on this host.** I searched:
- the build and scratch roots;
- the Codex worktrees;
- the pushed `codex/v3-independent-assurance` branch.

Its latest record (`90a003d7`) predates the run and says N20 was not started. **I therefore have not examined
Codex's samples.** Statements in this record about that run are arithmetic on the relayed figures only. They need
confirmation against its samples.

**The earlier bounded producer corpus N20** is `<BUILD>/v3r2_succ_b7_life/out` (2026-12-14, 01:22–01:35 IST, from
`claude/v3-successor-lifecycle-diag`):
- `summary_Release_corpus_N20.json`, verdict BOUNDED, 20/20 switches;
- per-switch samples and dotnet-counters output;
- **full process dumps at switches 5 and 20** (1.86 and 1.93 GiB).

When the run was made, the dumps' SOS `maddress` summaries failed (exit 1: `maddress` needs WinDbg/cdb). They are
analysed here for the first time. The dumps are opened read-only.

## 2. How the harness measures

The harness is `V3r2LifecycleHarness.cs`.
- `private_mb` is `Process.PrivateMemorySize64`, which on Windows is pagefile-backed private commit.
- `gc_committed_mb` is `GCMemoryInfo.TotalCommittedBytes`, read from the web host's diagnostic endpoint.
- `native_estimate_mb = private_mb − gc_committed_mb`.
- **Verdict rule:** GROWING if the OLS point slope of any limited metric over the post-warm-up switches is at least
  its limit. For `private_mb` and `native_estimate_mb` the limit is 0.05 MiB/switch. Neither uncertainty nor
  attribution is considered.

Because `native_estimate_mb` is a difference, its slope is the difference of the two slopes. Applied to the relayed
figures:

slope(`gc_committed`) = slope(`private`) − slope(`native_estimate`) = −0.119 − 2.083 = **−2.20 MiB/switch**

So in Codex's run, process private commit did not grow. The rise in the "native" figure is exactly the fall in what
the GC reported as committed. Whether the memory the GC stopped counting was released, retained, or replaced by
native allocations cannot be decided from these two counters. That is the owner's point, and section 3 answers it at
allocation level on the bounded run.

## 3. Allocation-level evidence (bounded run, dumps at switches 5 and 20)

The tools are under `v3a16_windows/` and read the dumps only. They are:
- `mdregions.py`: the minidump memory-info, module and thread lists;
- `attribute.py`: commit per allocation, with the GC reservation identified from SOS `eeheap` segment addresses;
- `heapwalk.py`, `heaphist.py`, `lfhcheck.py`: an NT heap walk with decoded entry headers;
- `ptrresolve.py`: pointer-to-module resolution and slab-chain analysis.

### 3.1 Where the committed private memory is

| | Switch 5 | Switch 20 | Change |
|---|---|---|---|
| Committed private (all) | 1,692.8 MiB | 1,763.4 MiB | +70.6 |
| — inside the GC reservation (base `0x2e611f20000`, 31.5 GiB span) | 1,648.1 | 1,707.4 | +59.3 |
| — of which in GC segments listed by `eeheap` | 678.1 | 558.2 | −119.9 |
| — GC reservation commit outside the listed segments | 970.0 | 1,149.2 | +179.2 |
| — outside the GC reservation (every native heap, stack, JIT/loader heap, allocator) | **44.7** | **56.0** | **+11.3** |
| `TotalCommittedBytes`, as the harness sampled it at the same switches | 1,524.7 | 1,493.6 | −31.1 |
| GC-reservation commit that `TotalCommittedBytes` does not count | ≈124 | ≈214 | ≈+90 |
| `native_estimate_mb`, as the harness sampled it | 246.4 | 322.3 | +75.9 |

Each dump was collected immediately after its sample, so the two are not simultaneous and the cross-source rows are
approximate. Thread count was 21 in both dumps. JIT code heaps grew +0.74 MiB and loader heaps +0.56 MiB.

**Finding 1 (measurement).** About 200 MiB of the roughly 250–320 MiB that `native_estimate_mb` reports at these
switches is GC-owned: committed inside the GC's own reservation but not counted in `TotalCommittedBytes`. That covers
bookkeeping and regions awaiting decommit. The rest of the process (all native allocation) is 45–56 MiB.

Across the bounded run's 21 samples, `native_estimate_mb` moves between 181 and 378 MiB from one switch to the next.
That swing is GC-timing noise in the GC-owned portion. Its slope standard error is 3.4 MiB/switch, against a limit
of 0.05. **`native_estimate_mb` is therefore not a measure of native allocation, and its per-switch slope cannot
resolve 0.05 MiB/switch.** Codex's +2.083 lies inside the bounded run's own 95% interval for that slope
(−8.5 to +4.7 MiB/switch).

### 3.2 What the real non-GC growth is (+11.3 MiB between switches 5 and 20)

All of it is in one NT heap (`0x2e610130000`, 7 segments). Busy bytes went 20.62 → 31.95 MiB, and busy blocks
1,597 → 1,867. By block size:
- +155 blocks of exactly 65,552 bytes (64 KiB plus header), +9.69 MiB;
- about 10 blocks of 264–270 KiB, about +2.6 MiB;
- the rest small.

**The 64 KiB blocks fall into two groups.**
- **LFH user blocks** (signature `0xF0E0D0C0`) did not grow: 30 → 32.
- **The other 64 KiB blocks** went 24 → 177. All 177 have the layout `{next, size = 0x10000, thread}` and sit on
  exactly **three singly-linked chains** (123, 39 and 15 long). Each chain is keyed to one of three runtime `Thread`
  objects. Pointers inside them resolve mainly to `clrjit.dll` and `System.Private.CoreLib.dll`.

That layout is CoreCLR's `JitHost` `Slab { Slab* pNext; size_t size; Thread* affinity; }` (dotnet/runtime
`release/10.0` `src/coreclr/vm/jithost.h`). The chains are the JIT host's cached free arena pages. Per `jithost.cpp`:
- `freeSlab` caches slabs under 1 MiB while the total stays below the byte cap `JitHostMaxSlabCache()`;
- `allocateSlab` reuses cached slabs first;
- `reclaim()` frees the previous list and rotates the current list into it, at most every 2,000 ms;
- `FinalizerThread::FinalizerThreadWorker` calls `JitHost::Reclaim()` each time the finalizer thread wakes.

**Finding 2 (bounded cache, not retained application allocation).** About 9.7 of the 11.3 MiB non-GC increase is the
JIT host's slab cache: freed JIT arena pages awaiting reuse or the next finalizer-driven flush. The cache is
byte-capped by design.

**Not established.**
- The cap's default value: the config header could not be read (HTTP 404), and none is assumed here.
- That the cache returns to a low level in this host process. Two dumps cannot show that.

The remaining roughly 1.6 MiB is about 10 large blocks containing corpus text (264–270 KiB). These are consistent with
SQLite page-cache or statement buffers, but this is unattributed: one sample pair cannot distinguish reuse from
retention.

### 3.3 Hypotheses the owner named

| Hypothesis | Bounded-run evidence |
|---|---|
| GC decommit / GC-owned commit not counted by `TotalCommittedBytes` | **Supported.** About 124 → 214 MiB of GC-reservation commit outside `TotalCommittedBytes`; it dominates `native_estimate_mb` and its swings. |
| Native allocation retention | **Not shown.** Non-GC commit is 45 → 56 MiB, and its growth is mostly the JIT slab cache (section 3.2). |
| Allocator reservations | Not material on Windows here: thread count is flat at 21, and reservations are not counted in private commit. |
| JIT growth | JIT code +0.74 MiB and loader heaps +0.56 MiB over 15 switches. The JIT host slab cache is section 3.2. |
| Thread-related allocations | Flat: 21 threads in both dumps; the sampled thread count was 20–25. |
| Database connection pooling | Npgsql activation uses `Pooling = false`. SQLite is unpooled except `SqlitePostingTable` (`Pooling = true`, read-only). Released-generation files were 0 open and 0 locked at every switch. No pooled-connection growth is visible in the heap. |
| Measurement artefact | **Supported** for `native_estimate_mb` (Finding 1). |

## 4. Instrument added for the next authorised run (diagnosis only)

On the harness branch `claude/v3-successor-lifecycle-diag` (local commit `e6b84347`), every sample now also records:
- `vm_gc_reservation_span_mb` and `vm_gc_reservation_commit_mb`: the largest private reservation, which is the GC
  region range;
- `vm_private_commit_outside_gc_mb`: private commit outside that range, a direct measure of non-GC commit.

The identification of the GC reservation was checked against both dumps: the same base `0x2e611f20000` as `eeheap`,
with outside-commit of 44.7 and 56.0 MiB, equal to section 3.1. No limit, verdict input or existing field changed.
The fixture smoke check is in section 6.

## 5. Proposed disposition (for independent review; not applied)

1. **Do not read GROWING on `native_estimate_mb` as a native leak.** On the bounded run, at allocation level, it is
   mostly GC-owned commit, and its slope noise (SE 3.4 MiB/switch) is about 70 times the 0.05 limit.
2. **Keep `private_mb` as a limited metric unchanged.** It is a process-level total, and Codex's run reports −0.119.
3. **Keep the GROWING result on record as adverse**, and confirm or refute this diagnosis on Codex's own samples. That
   needs the relay of its `samples_*.jsonl`, `summary_*.json`, counters CSV and execution ledger, plus any dumps.
4. **For review (not adopted here):** whether the native criterion should use `vm_private_commit_outside_gc_mb` (an
   attributed measure) with an uncertainty-aware test, such as an upper 95% bound on the slope, or a longer run. The
   limit itself stays as reviewers decide. Changing the criterion is not the producer's decision.
5. **The decisive next run** is one corpus N20 under the existing launch conditions, with the new fields and dumps at,
   for example, switches 5, 12 and 20. It runs only when resources permit and is not repeated to obtain a pass.

## 6. Fixture smoke check of the new fields: not run (resource guard)

A 20-switch fixture-scale smoke run of the new fields was attempted twice. It is not a corpus N20.
- **First attempt:** refused, because the runner requires a `v3r2_*` root.
- **Second attempt:** the harness's own free-RAM guard stopped it (`STOPPED: free RAM 2.96 GiB < 3 GiB`) before any
  switch ran. The guard was not overridden.

The new fields are therefore verified only against the two corpus dumps (section 4), not yet on a live run.

## 7. What remains

- Codex's raw samples and ledger, relayed by the owner. Section 2 is arithmetic on the relayed figures only.
- One corpus N20 with the new fields and three dumps (section 5, item 5), when resources permit.
- The `JitHostMaxSlabCache` default and the slab-cache trajectory over a run (section 3.2).
- Attribution of the remaining roughly 1.6 MiB of large blocks containing corpus text (section 3.2).
- Independent review of the proposed disposition (section 5). V3A-16 stays OPEN; signing stays on HOLD.
