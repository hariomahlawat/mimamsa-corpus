# V3 successor: activation switch latency (journal validation) and V3A-16 web-host GC mode

**Producer record** (static analysis, producer diagnostics, synthetic fixture evidence, producer regression).
Independent assurance remains with Codex. V3A-16 is not closed by this record.

- **Code** (`claude/v3-successor`):
  - 974b1b2a: journal correction
  - 90c8bf10: Workstation GC
- **Tests:**
  - `app/b1/tests/Mimamsa.Tests/Activation/JournalIndexDifferentialTests.cs` (31)
  - `JournalReference.cs`: frozen copy of the 773a689f reader
  - `JournalScalingBench.cs`: opt-in benchmark

## 1. Observation (fixture lifecycle, V3A-16 extended experiment, 13 Dec 2026)

Generation-switch time grew from about 0.7 s to about 37 s over 1,000 switches, with the same curve under Server and
Workstation GC:

| Switch | 50 | 200 | 400 | 600 | 800 | 1000 |
|---|---:|---:|---:|---:|---:|---:|
| S1000 (ms) | 693 | 1,460 | 3,802 | 8,430 | 18,888 | 36,664 |
| W1000 (ms) | 652 | 1,330 | 3,370 | 8,490 | 19,493 | 37,674 |

Readers received HTTP 503 (not serving) for 57.8% of requests in S1000 and 60.0% in W1000, against about 23% at N200.
The harness's switch time covers the activation tool process (`activate`/`rollback`) plus the wait until the web host
serves the target generation.

## 2. Cause (measured)

`ActivationJournal.Read()` validated each record by rescanning all earlier records. Every BEGIN also rescanned every
transaction against all records to find one in flight, which makes a read cubic in the journal length. The state
queries (`Has`, `Begin`, `InFlight`, `HeadBegin`) were linear scans as well.

A switch reads the whole journal several times:
- in the activation tool: before each of BEGIN, DECIDED and OPEN, plus recovery and inspection;
- in the web host: `SiteInspector` re-reads the journal whenever its length or time changes.

Synthetic journals of N completed transactions (BEGIN, DECIDED and OPEN each, the harness's shape), Release build, same
host (`<SCRATCH>/successor/journal-bench/`):

| Transactions | 773a689f read (ms) | Corrected read (ms) | Corrected queries (ms) |
|---:|---:|---:|---:|
| 200 | 68–132 | 26 | <0.01 |
| 400 | 207–234 | 46 | <0.01 |
| 800 | 1,745–2,016 | 90 | <0.01 |
| 1,000 | 3,453–4,152 | 89 | <0.01 |
| 1,600 | 14,923–16,301 | 69 | <0.01 |
| 3,200 | not run (cubic: minutes) | 134 | <0.01 |

At 1,000 transactions, eight to ten reads per switch at 3.5–4.2 s each account for the observed 30–37 s.

## 3. Correction

- `Read` validates in **one pass** with an incremental per-transaction index (`JournalIndex`). The `JournalState` queries
  answer from the same index, and `Append` validates against it instead of copying all entries.
- **Unchanged:**
  - the full history is read, strictly parsed, canonical-checked and hash-chained on every read;
  - sequence, transaction-order, duplicate-BEGIN, in-flight, writer and epoch checks run in the same order, with the same
    refusal messages;
  - torn-tail detection and truncation, write-through and flush durability, writer fencing and epoch refusal, recovery
    and rollback code;
  - re-reading before every append, which is a concurrency safety property.
- Nothing is cached across reads, truncated, sampled or skipped.

**Differential correctness** (31 tests): the product reader and the frozen 773a689f reader must produce identical
entries, valid length, torn-tail flag and state answers, and the identical `JournalCorruptException` message. Coverage:
- 21 damage kinds: duplicate BEGIN, BEGIN while in flight, every out-of-order step, stale writer (epoch down), broken
  chain, sequence gap, unknown field, bad transaction id, bad step, bad writer, bad BEGIN fields, OPEN without exclusion
  sequence, wrong contract, unparseable or non-canonical middle line;
- torn tails (unterminated, unparseable last line), empty and absent journals;
- 1,500 randomised, mostly valid walks with injected faults and epoch takeovers;
- `Append` refusal and chaining;
- a 3,000-transaction scaling guard.

## 4. Lifecycle verification on the successor (fixture scale)

Branch `claude/v3-successor-lifecycle-diag`: the successor 90c8bf10 plus the test-only harness commits (612206fe,
7c3a90af cherry-picked; not part of the successor).

- **Options:** the same harness options as the GC experiment arms (Release, counters on, dumps kept).
- **GC mode:** taken from the product runtimeconfig, with no `DOTNET_*` override. The **live process reported
  `gc_server=False` in every sample.**
- **Integrity:** 0 hard failures. Binaries hashed after each arm.
- **Evidence:** `<SCRATCH>/successor/lifecycle/` (SHA256SUMS, 42 entries).

| Measure | 773a689f W1000 / S1000 | Successor N1000 |
|---|---:|---:|
| Wall time (1,000 switches) | 170.6 / 168.5 min | **23.1 min** |
| Switch time at 50 / 200 / 600 / 1000 (ms) | 652 / 1,330 / 8,490 / 37,674 (W) | **655 / 879 / 1,411 / 1,852** |
| Switch mean / p95 / max (ms) | 10,079 / 31,947 / 37,674 (W) | **1,256 / 1,799 / 2,779** |
| Readers HTTP 503 (not serving) | 60.0% (W) / 57.8% (S) | **31.1%** |
| Reader p50 / p95 / p99 (ms) | 0.33 / 26.6 / 33.7 (W) | 5.3 / 8.5 / 17.8 |
| Private MiB/switch, whole tail / 200–600 / 600–1000 | 0.006 (W) / −0.047 (S) | **0.0034 / 0.0058 / 0.0031**: BOUNDED |
| SOS committed GC heap at 200 / 600 / 1000 (MiB) | 11 / 13 / 14 (W) / 41 / 38 / 25 (S) | 13 / 13 / 14 |
| Native estimate, GC heap, handles, threads per switch | flat | 0.0003 / 0.0018 / 0.0045 / −0.0010 |
| Process CPU (s) | 5,273 (W) / 4,861 (S) | 537 |

**N200 replicates (the retained acceptance window):**
- **both BOUNDED**: private −0.0217 and −0.0229 MiB/switch, against the 0.05 limit;
- `gc_server=False`;
- switch mean 723 and 722 ms; 503 rate 16.8% and 16.7%;
- SOS committed heap 10→13 and 10→11 MiB.

At 773a689f, the four Server GC N200 runs gave 0.061, 0.140, 0.130 and 0.157 (GROWING).

**How to read these numbers:**
- **Reader latency.** At 773a689f, more than half of all reader requests were near-instant 503 answers, which pulled its
  p50 down. The p95 and p99 figures are the comparable ones.
- **503 share.** This harness switches back to back, so the 503 share is close to the fraction of time spent inside a
  switch's not-serving window. It is not a production availability figure.

**Residual (recorded, not corrected).** Switch time still grows linearly, by about 1.2 ms per switch (655 ms at 50 and
1,852 ms at 1,000).

- **Cause:** every read re-parses, canonical-checks and re-hashes the whole history, which is now linear (89 ms per read
  at 1,000 transactions).
- **Why not corrected:** removing it would need a validated-prefix cache that persists across reads. That would add
  integrity-critical state for a residue of about 1.2 s per 1,000 switches, and a production site performs one switch
  per publication.
- **Decision:** keep full verification on every read and record the residue. This can be revisited if corpus-scale or
  operational evidence shows it is material.
## 5. V3A-16: web-host GC mode

- `ServerGarbageCollection=false` (runtimeconfig `System.GC.Server: false`). Concurrent GC is unchanged.
- **Basis:** the extended experiment (`<SCRATCH>/v3a16-investigation/GC_EXT_RECORD_2026-12-13.md`).
  - Server GC exceeded the unchanged N200 limit (0.05 MiB/switch) in all four N200 runs and plateaued only later.
  - Workstation GC was bounded at N200 and N1000, with a third to half of the committed heap.
  - Cost was within the pre-stated bounds: reader p99 +20%, switch p95 −1%, GC pause +15%, CPU +8%.
- The owner directed adoption with the N200 criterion retained.
- **Not shown:** that Workstation GC is better at corpus scale. N20 corpus verification remains required, and V3A-16
  stays open for independent verification.
