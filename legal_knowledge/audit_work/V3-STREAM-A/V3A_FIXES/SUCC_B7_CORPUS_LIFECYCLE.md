# V3 successor: B7 corpus-scale generation-switch lifecycle (N20), A = MKR1 FULL, B = MKR2E FULL

**Producer record.** This is a producer-run corpus-scale diagnostic on a shared desktop host, not independent
assurance. V3A-16 stays open.

## Setup
- **Code:** `claude/v3-successor-lifecycle-diag` 0c3f4c53. This is successor 90c8bf10 (journal correction plus
  Workstation GC) with only the test harness commits (612206fe, 7c3a90af) added.
- **Generation A:** `R16-mkr1-devbase-f8a46dfa-20261205-ab2655a3`, MKR1 FULL, corpus f8a46dfa, release sequence 1.
- **Generation B:** `R16-mkr2e-0be2b74d-20261210-21a0f1bb`, MKR2E FULL, sequence 4.
  - Taken from the successor's fresh-cache build, which is byte-identical to the signed candidate; the Stage 1 build was
    never read.
- **Site:** a disposable two-generation site built by `v3r2_lifecycle_site.py` (development-signed imports, 9.4 min,
  2.95 GiB).
  - Disposable `v3r2_*` databases.
  - No installation and no production activation.
- **Harness run:** `-Scale corpus -Switches 20 -Configuration Release`, dumps at 5 and 20.
- **Resources:** the adaptive guard of the 13 Dec directive (runtime free-RAM floor 3 GiB) replaced the 8 GiB start
  floor. Measured at start: 5.95 GiB free RAM, 22.1 GiB commit headroom.
- **Attempts:** attempt 1 was refused before doing anything because the data-folder argument was missing (preserved).
  Attempt 2 ran 13.6 min, exit 0.

## Results
- **Verdict:** BOUNDED, 20/20 switches, 0 hard failures. The live process reported `gc_server=False`.
- **Slopes over the post-warm-up switches** (per switch):

  | Measure | Slope |
  |---|---:|
  | private | −6.73 MiB |
  | native estimate | −1.88 MiB |
  | GC committed | −4.85 MiB |
  | GC heap | −1.22 MiB |
  | handles | +0.07 |
  | threads | −0.08 |

- **Memory level:** private 964 MiB before the first switch and 2,685 MiB after it, then 1,592–2,199 MiB for switches
  2–20; at switch 20 it was 1,816 MiB. GC heap at switch 20 was 528 MiB.
- **Switch time:** the first switch took 71.0 s (cold).
  - Switches 2–20 alternate between about 26–29 s (to A) and about 32–39 s (to B).
  - Mean 32.8 s, p95 38.6 s. Flat, with no growth over the 20 switches.
  - At this scale the time is dominated by loading a generation, not by journal validation.
- **Readers:** 46,150 requests. 164 were HTTP 503 (0.36%); none were other errors. Latency p50 15.9 ms, p95 38.6 ms,
  p99 70.0 ms.
- **CPU:** 1,200 s over the run. Gen2 collections went from 25 to 186.
- **Noted, not limited:**
  - `jit_methods` grows by about 82 per switch at corpus scale (about 1.4 at fixture scale).
  - Assemblies and modules stay flat, so this is consistent with new code paths being compiled for each generation's
    data. A longer corpus run would be needed to show it levels off.

## Evidence
- `<SCRATCH>/successor/b7/` and `<BUILD>/v3r2_succ_b7_life/out/`, 16 hashes in B7_SHA256SUMS.
- The process dumps contain corpus text from web-process memory. They are kept local only and are not published.

## Limits
- N20 is the agreed corpus window; it does not show behaviour over hundreds of corpus switches.
- The host was a shared desktop, not an isolated target.
- Development keys only.
- No comparison arm under Server GC at corpus scale was run.
