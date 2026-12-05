# C16 Stage 4 S4-07: holdout evaluation protocol (configuration declarations)

**Status: declarations for the independent evaluator, committed before the run.** Prepared 2026-12-05 by the
development team (site stream, `claude/c16-s4-site`). The development team has not read, run or stored the holdout, and
has not edited `run_retrieval_oracle.py`, the oracle fixtures, the holdout fixture or `HOLDOUT_PROCEDURE.md`'s rules.
This document adds declarations; it does not change the procedure.

Governing documents: `app/b1/hybrid/HOLDOUT_PROCEDURE.md` (steps and rules, unchanged), STAGE4_EXECUTION_PLAN.md S4-07,
owner decisions OD-S4-13 (a) and OD-S4-14 (b), and the owner decision of 2026-12-05: "preserve the independent holdout
procedure; include BGE-M3 as an experimental configuration only; its adoption is not approved".

## 1. Rules (binding, restated from the procedure)

1. Only the independent evaluator reads, runs or stores the holdout. The development team receives
   `HOLDOUT_RESULTS.json` per configuration and nothing else: no queries, no expected answers, no observations, no
   per-case rankings, no fixture excerpts. Per-case **error codes** in `failed` name case ids only; if the evaluator judges
   that even case ids leak content, the evaluator reports aggregates only.
2. The configurations below are fixed by this commit. Nothing is tuned after any result is seen. A later change to any
   pinned value makes a later holdout run not independent evidence for it.
3. The oracle (`docs/architecture/reviews/c13-assurance/retrieval_oracle.py`) is run unmodified; `run_holdout.py` checks
   its git blob against HEAD and refuses to run on a difference.
4. Results are labelled by the site they were measured on: the holdout site is a **synthetic site built from the holdout
   fixture** (FIXTURE-like synthetic data), not REAL-SAMPLE and not FULL-CORPUS.

## 2. Declared configurations

All three run in **default mode** (activation off), each against a fresh build of the holdout site and a fresh disposable
database, one configuration per service start. The provision-heading boost (`Mimamsa__Search__ProvisionHeadings`) is on
by default in every configuration. Every `Mimamsa__Hybrid__*` value not listed is left at its default; any other
non-default value must be reported by the evaluator.

### H-L: lexical + heading boost (default product configuration)

No extra variables. This is the configuration the first full knowledge release ships (lexical-only).

### H-E5S: hybrid, multilingual-e5-small (the shipped hybrid option; hybrid stays off by default)

```
Mimamsa__Hybrid__Enabled=true
Mimamsa__Hybrid__ModelDir=<models-root>/multilingual-e5-small/614241f622f53c4eeff9890bdc4f31cfecc418b3
Mimamsa__Hybrid__ModelSha256=ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665
Mimamsa__Hybrid__CacheDir=<work>/vectors-e5s
Mimamsa__Hybrid__MinSimilarity=0.8579
```

### H-BGEM3-GR10: bge-m3 int8, `gate_rank` K=10 — **EXPERIMENTAL, NOT FOR ADOPTION**

The S3-E candidate (S3E §4 item 3). Declared so that the holdout can test S3-E's oracle result independently. A pass here
is **not** an adoption decision: adoption remains a separate owner decision after S3E preconditions (b)–(d) (full-sample
gate recomputation, central vector packs with a pinned runtime, quiet-host latency and memory). Serving it under
activation would additionally need the C21 pooling extension (proposal only, not contract).

```
Mimamsa__Hybrid__Enabled=true
Mimamsa__Hybrid__ModelDir=<models-root>/bge-m3/4de13258303883538bd53b696b452bf8099f0858
Mimamsa__Hybrid__ModelSha256=a206e10e995aa2a833924bcd725ba5dd6c3425cd34bac3cf2b5677cd2a1c51d6
Mimamsa__Hybrid__OnnxFile=onnx/model_int8.onnx
Mimamsa__Hybrid__SentencePieceModel=sentencepiece.bpe.model
Mimamsa__Hybrid__Pooling=cls
Mimamsa__Hybrid__QueryPrefix=none
Mimamsa__Hybrid__PassagePrefix=none
Mimamsa__Hybrid__ModelLabel=bge-m3-int8@4de13258
Mimamsa__Hybrid__Admission=gate_rank
Mimamsa__Hybrid__AdmitK=10
Mimamsa__Hybrid__MinSimilarity=0.5197
Mimamsa__Hybrid__CacheDir=<work>/vectors-bgem3
```

`MinSimilarity=0.5197` is the gate S3-E computed with the C14 floor rule over a 500-passage stride (O4b). It is pinned
here as declared; recomputing it over the full real sample is S3E precondition (b) and, if done, gives a different
configuration that would need its own declaration before any later run.

## 3. Pinning

| Item | H-L | H-E5S | H-BGEM3-GR10 |
| --- | --- | --- | --- |
| Commit | the commit handed to the evaluator (recorded in each `HOLDOUT_RESULTS.json` report) | same | same |
| Oracle | git blob of `retrieval_oracle.py` at that commit (checked by `run_holdout.py`) | same | same |
| Holdout | sha256 of the holdout fixture (written by `run_holdout.py`) | same | same |
| Model | none | `onnx/model.onnx` sha256 `ca456c06…8665` (pinned by `Mimamsa__Hybrid__ModelSha256`; start-up refuses a mismatch); fetched with `fetch_model.py --verify-only` against `app/b1/hybrid/MODEL_MANIFEST.json` | `onnx/model_int8.onnx` sha256 `a206e10e…51d6`; every file verified against `app/b1/hybrid/manifests/bge-m3.json` (`fetch_models_c16.py`) |
| Params | defaults | floor 0.8579; passage tokens 256 (default); prefixes `query: `/`passage: ` (defaults); pooling mean (default); passage context `none` | as listed in §2 |
| Index | `Mimamsa:Search:Engine=memory` (default) built at start-up from the holdout site; the evaluator records the generation id the service logs | same | same |
| Vectors | none | site-side cache built from the holdout site's passages (default mode only); the evaluator records the cache directory's file list and sha256 | same, separate cache directory |
| Runtime | .NET SDK and ONNX Runtime versions as restored by the commit's lock files; the evaluator records `dotnet --info` | same | same |

## 4. Reporting

Per configuration the evaluator returns:

```json
{
  "configuration": "H-L | H-E5S | H-BGEM3-GR10",
  "experimental_not_for_adoption": false,
  "commit": "<40-hex>",
  "oracle_blob": "<git blob>",
  "holdout_sha256": "<64-hex>",
  "non_default_settings": {"Mimamsa__Hybrid__...": "..."},
  "model_sha256": "<64-hex or null>",
  "passed": 0, "total": 0, "aggregate": {},
  "failed_case_ids": ["..."],
  "site_level": "SYNTHETIC holdout site",
  "evaluator": "<name or role>", "run_utc": "<ISO 8601>",
  "environment": {"dotnet": "...", "os": "...", "cpu": "..."}
}
```

`experimental_not_for_adoption` is `true` for H-BGEM3-GR10. The evaluator also states that the development team had no
access to the holdout during the run. The development team adds the results to the S4 integration evidence pack
(S4-09) as received, without editing them.

## 5. Activation-mode limitation and a proposal

**Limitation.** The procedure runs in default mode: the site embeds the holdout site's passages into a local cache
(`Mimamsa__Hybrid__CacheDir`). Under activation that configuration is refused at start-up (`SITE_EMBEDDING_REFUSED`:
owner safeguard SG, S3B §1a), because an activation site never embeds passages. The holdout therefore measures retrieval
quality of the configurations, **not** the activation serving path (verified vector packs, response boundary, journal).
That path is covered by FIXTURE serving tests (`C16S3bServingTests`, the S3 acceptance journey), not by the holdout.
OD-S4-13 chose (a): default mode for this cycle.

**Proposal only (needs an evaluator-written procedure addendum before any such run; not authorised here):**

1. The evaluator builds the holdout site and, in an isolated build environment, runs the central pack builder over the
   holdout generation *as shipped* for the declared model, producing a VECTOR_PACK with its params sidecar
   (`<model sha>.params.json`), signed with a development `model` key held by the evaluator.
2. The evaluator assembles a development intelligence release (model + pack) and stages it on the holdout site with
   `ModelStaging` (development trust). Staging must pass every B04/B10 check, including the S4-08 release-level rule.
3. The service starts with `Mimamsa__Activation__Enabled=true`, development trust, no `CacheDir`; vectors come only from
   the verified pack (`VerifiedVectors.Load`), with 0 passage embeds logged.
4. The evaluator runs `run_holdout.py` unchanged and reports the activation-mode result beside the default-mode result.
   A difference between the two is itself a finding (it would indicate pack/serving drift, not retrieval quality).
5. H-BGEM3-GR10 under activation would need the C21 pooling extension switch, which is a proposal and must not be enabled
   for this without a separate owner decision.

## 6. What the development team does and does not do

- Does: commit this declaration; hand the evaluator a commit id and these declarations; provide a disposable environment
  on request; receive `HOLDOUT_RESULTS.json`.
- Does not: read, run or store the holdout; edit the oracle, its fixtures, the holdout fixture or `run_holdout.py`;
  change any declared value after results; describe holdout results as adoption evidence for BGE-M3.
