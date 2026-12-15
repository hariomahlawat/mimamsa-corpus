# C16 S3-B calibration study: B04 sampled checks (evidence for owner decision)

**Status: PROPOSALS ONLY.** No contract value was changed. Every component contract keeps `UNCALIBRATED` sizes and
tolerances, OD-C16-UNCALIBRATED-PRODUCTION stays open and production keeps refusing (`UNCALIBRATED_IN_PRODUCTION`).
FG-CALIBRATED-SAMPLES closes only when the owner accepts values with this (or a later) report (OD-12).

- **Data:** [`calibration.json`](calibration.json), produced by `app/b1/bench/C16Calibration` with the production
  verifiers (`Mimamsa.Core.ComponentVerification`).
- **Real sample:** generation `R13-b1-sample-20261126-4b31855f`: 290 documents (285 indexed), 37,558 passages, 34,918
  distinct embedding inputs, 7,529 graph nodes, 9,161 graph edges, a 12.8 MB index and a 54 MB vector pack.
- **Synthetic scale:** populations of 2,900, 29,000 and 290,000 documents with the sample's type mix (inclusion only); a
  100,000 × 384 random MIMVEC01 pack (fixed costs).
- **Host:** shared Windows host (12 logical CPUs, 6 used, below-normal priority, Codex OCR running). Wall times are
  upper bounds for this host under load.
- **Run size:** 8 corruption instances per type and 6 clean runs per size. The run was cut down from 20 and 20 to keep
  within the shared-host budget.

## 1. What a sampled check can and cannot do

The detection probability factorises:

**P(detect) = P(a corrupted unit is in the sample) × P(the check fails | the unit is sampled)**

### Inclusion
The real seeded sampler (`B04Sampling`) was simulated over 40–100 release ids. It tracks the hypergeometric value at
every population. Selected rows, measured / hypergeometric:

| Population (docs) | Corrupted | S=64 | S=128 | S=256 | S=512 |
| --- | --- | --- | --- | --- | --- |
| 285 (real) | 1 doc | 0.24 / 0.22 | 0.45 / 0.45 | 0.89 / 0.90 | – |
| 285 (real) | 1% (2) | 0.41 / 0.40 | 0.68 / 0.70 | 0.99 / 0.99 | – |
| 285 (real) | 5% (14) | 0.98 / 0.97 | 1.00 / 1.00 | 1.00 | – |
| 29,000 | 1% | 0.52 / 0.47 | 0.75 / 0.72 | 0.94 / 0.92 | 1.00 / 0.99 |
| 290,000 | 1% | 0.45 / 0.47 | 0.60 / 0.72 | 0.83 / 0.92 | 1.00 / 0.99 |
| 290,000 | 0.1% | 0.08 / 0.06 | 0.13 / 0.12 | 0.28 / 0.23 | 0.53 / 0.40 |

The 290,000 rows use 40 seeds, so they are noisier.

For a large population, the sample size needed is independent of N:
- detecting a **1%** corruption rate needs **S ≥ 299** for P ≥ 0.95, or **S ≥ 459** for P ≥ 0.99;
- detecting **0.1%** needs S ≥ 2,995 or S ≥ 4,603.

**Consequence.** A sample bounds the rate of *systematic* corruption only. A single tampered unit outside the sample
passes; the tests record this residual risk (`ATamperOutsideTheSampleIsTheResidualRiskTheCalibrationMeasures`). It is
acceptable only because tampering after signing is caught in full by the signed inventory (SHA-256 of every file) before
any sampled check runs. Sampled checks guard against a faulty or compromised *builder*, whose errors tend to be
systematic.

### Conditional detection
Corruptions were rewritten consistently with their digests (the manifest was re-pinned), so the inventory and manifest
checks pass.

| Component | Corruption | Postings re-derive / structural | Query parity / rebuild parity | Any check |
| --- | --- | --- | --- | --- |
| LEXICAL_INDEX | posting dropped | 8/8 | 0/8 (all docs, 32 q); 0/8 (16 docs) | **8/8** |
| LEXICAL_INDEX | positions shifted | 8/8 | 0/8; 0/8 | **8/8** |
| LEXICAL_INDEX | passage length altered | 8/8 | 7/8; 2/8 | **8/8** |
| LEXICAL_INDEX | extra posting injected | 8/8 | 0/8; 0/8 | **8/8** |
| GRAPH | edge field / temporal / dropped edge | structural 0/8 | parity 8/8 | **8/8** |
| GRAPH | `LEGAL_REVIEWED` value | structural 8/8 | parity 8/8 | **8/8** |
| GRAPH | held node label | structural 0/8 | parity 8/8 | **8/8** |

**Findings.**
- SAMPLED_POSTINGS_REDERIVE and SAMPLED_REBUILD_PARITY detect every injected corruption whose unit is sampled.
- SAMPLED_QUERY_PARITY with 32 queries almost never touches the one corrupted passage. It is a weak, secondary check (an
  end-to-end engine check), not a corruption detector.
- The structural recheck catches only structural damage, but it is FULL and costs about 0.7 s.

### False rejects
- **EXACT checks.** There were **0** false rejects in every clean run: lexical at S = 1, 4, 16, 64 and ALL; graph at
  S = 1 … 128 and ALL. EXACT checks have no tolerance, so this is expected.
- **Vectors:** model multilingual-e5-small@614241f6, full precision, C# ONNX Runtime 1.31.1. 128 passages were drawn
  stratified by length:
  - single re-embeds against the central batch-16 vectors: **max absolute difference 0** (p99 0, median 0);
  - a repeated embed: 0;
  - 1 thread against 6 threads: 0.
  - **0 false rejects at every tolerance from 1e-6 to 1e-2.**
- **Vector detection** (detection rate at each candidate tolerance):

  | Corruption | 1e-6 | 1e-5 | 1e-4 | 1e-3 | 1e-2 |
  | --- | --- | --- | --- | --- | --- |
  | Swap with another passage's vector | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
  | One component's sign flipped | 1.00 | 1.00 | 1.00 | 0.98 | 0.91 |
  | Noise 1e-3 | 1.00 | 1.00 | 1.00 | 0.85 | 0 |
  | Noise 1e-4 | 1.00 | 1.00 | 0.90 | 0 | 0 |
  | Noise 1e-5 | 1.00 | 0.83 | 0 | 0 | 0 |

### S3-E findings: int8 models and runtimes (coordinator, PR #92)
The VECTOR_SPOT_REEMBED tolerance is **per (model, ONNX Runtime build)**:
- **int8 ONNX embedders are batch-dependent.** The same passage embedded in different batches gives cosine 0.96–0.99.
- **The C# and Python ONNX runtimes drift for int8 models.** For the same text, cosine is 0.985–0.995.

For such a model:
- the pack must be embedded one passage per call (`KBuildVerify vectors --batch 1`) or with a pinned batch composition;
- the central build and the site must pin the same ONNX Runtime; the central `summary.json` now records `onnxruntime` and
  the runtime;
- the tolerance needs its own measured calibration, which would be far looser than the values above, so detection would
  be much weaker.

Full-precision e5-small, the B10 development model, shows 0 difference here and exact agreement in S3-E. **No value is
proposed for any int8 model.** A value accepted for one (model, runtime) pair does not carry to another (B04 §6).

## 2. Cost per sample size (this host, under load)

| Check | S=1 | S=4 | S=16 | S=64 | S=128 | ALL (285–290 docs) |
| --- | --- | --- | --- | --- | --- | --- |
| LEXICAL_INDEX: postings + 32 queries (median ms) | 2,519 | 1,256 | 3,124 | 11,281 | – | 55,478 |
| GRAPH: digest + structural + sampled parity (ms) | 491 | 368 | 640 | 707 | 1,034 | 1,103 |
| GRAPH: full rebuild parity, for comparison (ms) | | | | | | 1,083 |

**Lexical.** The cost is about 0.17 s per sampled document plus about 1–2 s of fixed cost (query parity and vocabulary).

**Vector pack** (fixed costs):

| Step | Real pack (34,918 entries) | Synthetic 100,000 × 384 pack |
| --- | --- | --- |
| Trailer and index | 181 ms | 522 ms |
| Result digest | 199 ms | 522 ms |
| Key recomputation | 195 ms | – |

The spot re-embed costs **67 ms per sampled passage** (median; p95 81 ms) at 6 threads. This is a query-sized embed:
S = 460 costs about 31 s, never a corpus embedding.

## 3. Proposed values (owner and reviewer decision; NOT applied)

| Check | Proposed size | Proposed tolerance | Basis | Expected cost at proposal |
| --- | --- | --- | --- | --- |
| SAMPLED_POSTINGS_REDERIVE | **460 documents** (FULL when N ≤ 460) | EXACT | P(detect) ≥ 0.99 for a ≥ 1% systematic corruption at any N; 8/8 conditional detection | ~80 s here (~0.17 s/doc) |
| SAMPLED_QUERY_PARITY | **32 queries**, as a secondary engine check | EXACT | weak corruption detection (it relies on the postings check); 0 false rejects | ~1–2 s |
| SAMPLED_REBUILD_PARITY | **460 source documents** (FULL when N ≤ 460) | EXACT | as above; 8/8 conditional detection | ~1 s at 290 docs |
| VECTOR_SPOT_REEMBED, multilingual-e5-small@614241f6 (fp32), C# ONNX Runtime 1.31.1 only | **460 passages** | **1e-5** max absolute component difference | 0 observed difference (so 0 false rejects); detects swaps, sign flips and noise ≥ 1e-4 fully, 1e-5 noise 83% | ~31 s |
| VECTOR_SPOT_REEMBED, int8 models or other runtimes | none | none | S3-E: batch and runtime drift; calibrate separately | – |

**Also for the owner:**
1. **GRAPH.** The loader's full re-derivation still runs, and the full rebuild costs about the same as the sample at this
   scale (1.1 s). Whether production may drop it in favour of the sampled check should be decided again on a real-scale
   corpus (S3-A). Until then, the recommendation is to keep the full rebuild.
2. **Answer for OD-C16-UNCALIBRATED-PRODUCTION.** Accepting values does not by itself make an uncalibrated-sample result
   production-servable. The owner must record:
   - the named checks;
   - the approving authority;
   - the scope: model, runtime, population size.

   FG-CALIBRATED-SAMPLES then closes with this report as the calibration reference.
3. **Limits of this study:**
   - one host;
   - 8 instances per corruption type;
   - one real sample of 290 documents.

   A repeat on the real-scale corpus (S3-A) and on the target site hardware is advised before acceptance.
