# C16 Stage 4 S4-06: calibration evidence plan (OD-C16-UNCALIBRATED-PRODUCTION)

**Status: plan for gathering evidence only.** No gate is closed, no contract value is approved, and production keeps
refusing (`UNCALIBRATED_IN_PRODUCTION`, `MODEL_TRUST_PURPOSE_NOT_AUTHORISED`). `app/kbuild/config/GATE_STATUS.json` keeps
FG-CALIBRATED-SAMPLES, FG-MODEL-TRUST-PURPOSE and FG-REAL-RESTORE-TEST `OPEN`. Owner decision of 2026-12-05:
"production approval requires calibration evidence at full scale and on the target host; prepare that evidence path only".

## 1. What exists

- `app/b1/evidence/c16_s3b/CALIBRATION_STUDY.md` and `calibration.json` (CAL): proposals from one shared host, 8 corruption
  instances per type, 6 clean runs per size, one 290-document real sample (285 indexed, 37,558 passages) plus synthetic
  inclusion populations up to 290,000 documents.
- `app/b1/bench/C16Calibration` (the harness), using the production verifiers.
- Proposed values awaiting the owner (OD-C16-UNCALIBRATED-PRODUCTION option (b)): S = 460 documents for postings and
  rebuild parity, 32 queries, spot re-embed tolerance 1e-5 for e5-small fp32 on C# ONNX Runtime 1.31.1. **No value is
  proposed for int8 models or other runtimes.**

## 2. Evidence still needed (two axes)

| Axis | Population | Host | Level label | Depends on |
| --- | --- | --- | --- | --- |
| A. Full scale | the S4-03 full knowledge release (lexical-only first) | shared build host, Budget W window (OD-S4-01) | FULL-CORPUS, non-target host | S4-03 build, S4-04 timings |
| B. Target host | the same release | the OG-1 target host, or the OD-S4-06 offline host (labelled non-target if it is not OG-1) | FULL-CORPUS, target (or non-target) host | S4-05 host, OD-S4-06 |

A REAL-SAMPLE repeat on the target host (290/350 releases) is a useful early step on axis B but does not replace the
full-scale run.

## 3. Procedure (each axis)

1. Record the environment: host id (non-identifying label), Windows edition and build, CPU model and logical CPUs, RAM,
   disk type, .NET runtime, ONNX Runtime build (B04 §6 runtime pinning), commit, release id and manifest sha256.
2. Run `C16Calibration` against the release as shipped, with `--instances 20` (or more) per corruption type and
   `--reps 20` clean runs per sample size (CAL §3 item 3 asked for more than 8), at the sample sizes S ∈ {64, 128, 256,
   460, 512, full} for documents and Q ∈ {16, 32, 64} queries.
3. For VECTOR_PACK (intelligence releases only; the first full knowledge release is lexical-only, so this part runs only
   when an intelligence release is evaluated): the re-embed difference distribution of the pinned model on the pinned
   runtime, central build versus site, at least 2,000 sampled passages; report max, p99.9, p99 and the count above each
   candidate tolerance. Int8 models are reported but no tolerance is proposed unless the distribution supports one.
4. Clean-run false rejects: count, per check and sample size, over at least 100 release ids. Any false reject on an EXACT
   check is a defect, not a calibration value.
5. Cost: wall time and peak memory per sample size and per full pass (GRAPH re-derivation cost against the sampled check,
   input to OD-S4-09).
6. Output: `app/b1/evidence/c16_s4/CALIBRATION_STUDY_FULL.md` (axis A) and
   `app/b1/evidence/c16_s4/CALIBRATION_STUDY_TARGET_HOST.md` (axis B), each with its `calibration.json`, every value
   labelled with its level and host, and the sentence "proposals only; no contract value changed".

## 4. How the evidence is presented for OD-C16-UNCALIBRATED-PRODUCTION

A decision record (B04 §2) prepared for the owner, not filled in by the development team beyond the evidence columns:

| Field | Content |
| --- | --- |
| Named checks | each sampled check (component, check id) the decision covers |
| Proposed value | S, Q or tolerance, per check |
| Evidence | report path, level (FULL-CORPUS), host label (target / non-target), commit, release id |
| Inclusion | measured vs hypergeometric at the proposed S for 1% and 0.1% rates |
| Conditional detection | per corruption type, instances detected / run |
| False rejects | count over release ids |
| Cost | wall time and memory at the proposed value |
| Residual risk | the stated limit of sampling (a single tampered unit outside the sample; covered by the signed inventory) |
| Scope | model sha, runtime build, population size range the value applies to |
| Approving authority | owner (named) |
| Decision | accept / amend / keep refusing (left blank for the owner) |

## 5. What does not happen in Stage 4

- No contract value changes; `test_every_contract_sampled_check_stays_uncalibrated_and_production_never_runs_it` keeps
  passing.
- No gate in `GATE_STATUS.json` changes; a gate moves only by owner action with an evidence reference at the required level.
- No production key ceremony or trust-list change (OD-S4-12 (a), deferred).
- Shared-host runs stay inside the agreed window and CPU cap; none overlaps Codex OCR where avoidable (SG-6).
