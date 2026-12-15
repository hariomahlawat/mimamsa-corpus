# C16-RR-01 and C16-RR-04: reproduction, root cause, correction

Independent re-review of the C16 IR corrections, reviewed head `37d3e401` (branch `claude/c16-s4-integration`).
Work branch: `claude/c16-rr-model` (cut from `37d3e401`). Development path only: production still refuses every model
release before reading it (`MODEL_TRUST_PURPOSE_NOT_AUTHORISED`); the current lexical-only MKR-1 is unaffected.

## Method

1. Reproduction tests were committed alone first, against the pre-fix code plus only a test seam
   (`ModelStaging.TestHook`, an `internal static Action<string, string>?` invoked with `(point, site root)` at fixed
   points; null in production) and test-support options (`HashEmbedder` identity properties; `ModelReleaseBuilder`
   tokenizer bytes, extra model files and a params transform). The barrier tests use `ManualResetEventSlim` and the hook;
   there is no timing or sleep. Every hook acts only on its own site root, and all hook tests share one xUnit
   collection, so stagings of other test classes running in parallel are untouched.
2. Pre-fix run: `RR01_RR04_PREFIX_RUN.txt`: **14 of 17 fail**.
3. Fix, then post-fix run: `RR01_RR04_POSTFIX_RUN.txt`: **18 of 18 pass** (one test added with the fix).

Test files: `app/b1/tests/Mimamsa.Tests/C16IrRr01ModelStagingRaceTests.cs` and `C16IrRr04ModelIdentityTests.cs`.

| Test | Pre-fix | Post-fix |
| --- | --- | --- |
| RR01 same id, different model; B inspects, pauses before the lease; A publishes; B resumes | FAIL (B installed under A's id) | pass (B: `MODEL_RELEASE_ID_CONFLICT`, A byte-identical) |
| RR01 journal `Recover()` while a staging holds its lease (paused before commit) | FAIL (`IOException` on `.lease`; recovery fails on Windows) | pass (recovery ok; lease still refuses a second stager; staging completes) |
| RR01 identical restage, identical vectors, params with another `query_prefix` | FAIL (accepted) | pass (`MODEL_RELEASE_ID_CONFLICT`, nothing changed) |
| RR01 crash at final publication (new id; and different model under a published id) | pass (regression) | pass |
| RR01 crash inside identical restage at `restage:vectors-written` / `restage:evidence-written` | pass (regression) | pass |
| RR01 crash between setting aside a never-verified attempt and publication (added with fix) | n/a | pass |
| RR04 staging records the full embedder identity | FAIL | pass |
| RR04 identical ONNX, different tokenizer | FAIL (served) | pass (`MODEL_NOT_SERVABLE`) |
| RR04 wrong or undeclared tokenizer override | FAIL | pass |
| RR04 configuration mismatch: query_prefix, passage_prefix, query_max_tokens, pooling, dim, undeclared | FAIL (6) | pass (6) |
| RR04 ONNX external data part of the identity | FAIL | pass |
| RR04 staging refuses a loaded model whose tokenizer is not the release's | FAIL | pass |

## RR-01

### Root cause

- `VerifyAndStage` read the installed record, the prior evidence and decided `identicalRestage` **before** acquiring
  the staging lease. The lease made overlapping holders impossible but not stale decisions: a stager that inspected an
  absent id and acquired the lease after another stager had published it still had `existing = null`, took the
  "never-verified attempt" branch, moved the verified installation aside and installed its own model under the same id.
- The staging root (lease and private directories) was `scratch/model-staging`, but the activation journal owns
  `scratch/`: `ActivationEngine.Recover` calls `CleanupScratch(null)`, which recursively deletes every entry. On
  Windows that fails on the open lease (recovery fails); on Linux it deletes a live lease and the private directory.
- Identical restage compared only the `.mimvec` hash of existing pairs, skipped the existing pair (params never
  compared), and replaced evidence and marker as separate steps without a defined commit point.

### Correction (`app/b1/src/Mimamsa.Core/Activation/ModelStaging.cs`)

- **Namespace ownership.** `ModelStaging.StagingRoot(site)` = `<site>/model-staging/` (lease file `.lease` and the
  private directories). The journal never touches it (it owns `scratch/` only), so no change to `ActivationEngine` was
  needed. Abandoned private directories (and set-aside never-verified attempts) are deleted only by a stager holding the
  lease. `models/` enumerations are unaffected (nothing is placed under `models/`).
- **Decisions under the lease.** The lease is taken first; `InspectExisting` (installed record, prior evidence, identical
  restage) runs under it. A different model under an id installed and verified is refused with
  `MODEL_RELEASE_ID_CONFLICT`, including when it was published by a stager that ran between this stager's start and its
  lease acquisition. Immediately before the commit, still under the lease, the installed state is re-read; any change
  refuses (`MODEL_RELEASE_ID_CONFLICT`, "changed while it was being staged"). A verified installation is never moved aside
  or replaced; only a directory without a verified record is set aside (inside the staging namespace).
- **Identical restage is one transaction; the single commit point is `MODEL_VERIFIED.json`, written last, atomically.**
  (a) every generation the installed marker advertises and the release verified again must have byte-identical vectors
  **and params**, and both files must be present (else `MODEL_RELEASE_ID_CONFLICT`, nothing changed);
  (b) new generations: params (atomic write) and vectors (rename within the volume, replacing only a never-advertised
  leftover of an interrupted restage) are made durable, directory synced;
  (c) evidence written atomically: every generation any version of the marker names, with its digest (advertised
  generations keep their digest because their bytes are identical), so it is only extended;
  (d) marker written: it names only vectors whose pack, params and evidence are durable. A crash before (d) advertises
  nothing new and loses nothing advertised; the restage can simply be repeated.
  The embedding configuration of a release id may be completed by a restage (fields not recorded while it had no
  pack), never changed.
- Readers trust only the marker: `GenerationCatalog.Model` (unchanged), `VerifiedVectors` path B (checks the marker's
  `vectors_for` before using evidence; unchanged), `ModelStaging.Installed` (now skips, instead of throwing on, an
  unreadable record or evidence). All existing validations and error codes are kept.

## RR-04

### Root cause

`SlotModelBinding.RequiredModelRelease` (and `VerifiedVectors.Load` with a bound release) compared `model.onnx`'s sha
only. `E5Embedder` loads its SentencePiece model from the model directory or from an independent configured path
(`Mimamsa:Hybrid:SentencePieceModel`), and its prefixes and pooling from configuration; ONNX Runtime also resolves
external data next to the graph. The release's tokenizer is part of its signed inventory (it is a file of the
`MODEL_FILE` component, hashed in `MODEL_EVIDENCE.json` `files`), but nothing bound the process to it.

### Correction

- **Release identity recorded at staging** (`MODEL_EVIDENCE.json` `embedder_identity`): `model_sha256`; `tokenizer`
  `{path, sha256}` (the file an embedder loads from the installed directory: `onnx/sentencepiece.bpe.model`, else
  `sentencepiece.bpe.model`; null when the signed files carry none); `onnx_external_data` (signed files next to
  `onnx/model.onnx` named `model.onnx*`); `embedding` `{dim (self-tested), query_max_tokens (128, the self-test probe and
  E5Embedder.EmbedQuery), pooling, query_prefix, passage_prefix, passage_max_tokens}` (the last four from the packs; null
  when the release has no pack). The self-test refuses (`MODEL_SELFTEST`) a loaded model that declares another tokenizer
  or other external data than the release's.
- **Embedder identity exposed** through `IPassageEmbedder` default members (other implementers compile unchanged):
  `TokenizerSha256`, `OnnxExternalDataSha256`, `QueryPrefix`, `PassagePrefix`, `QueryMaxTokens` (null = not declared).
  `E5Embedder` hashes the exact SentencePiece bytes it builds the tokenizer from, hashes `<onnx name>*` files next to the
  ONNX file, and loads a self-contained graph from the very bytes it hashed.
- **Binding** (`VerifiedVectors.ReleaseIdentityProblem` -> `ModelStaging.ServingIdentityProblem`, used by
  `SlotModelBinding.RequiredModelRelease` and `VerifiedVectors.Load`): `MODEL_NOT_SERVABLE` unless model, tokenizer
  bytes, external data, dimension and query truncation equal the release's, and pooling/prefixes equal the release's
  where recorded. Fail closed: a release staged without an identity (before this change), a release whose signed files
  carry no tokenizer, or an embedder that does not declare its tokenizer, external data or query configuration is never
  servable.
- **Program.cs: no change needed.** `Program.VerifiedScorer` already passes the constructed `E5Embedder` to
  `SlotModelBinding.Scorer`; the embedder now exposes its identity through the interface.

## Test runs

Required filter (`C16Ir|C16S3b|C16S3d|Activation|Hybrid`, TEMP/TMP `E:\Mimamsa-Data\ir-tmp`, `MIMAMSA_TEST_SITE` and
`MIMAMSA_TEST_MAP` set): 197 total, 194 passed, 3 failed, all expected: `C16S3dWebTests.DefaultModeWithdrawalNeverLeaksATermToTheSpeller`
and `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface` (`MIMAMSA_TEST_DB is required`), and the known Debug-only
`C16S3dSwapTests.ARollbackSwapServesThePreviousGenerationAgainAndReleasesTheNewOne`. Also run (outside the filter,
touching this code): `C16S4|S3Acceptance|C16S3e` 31/31 and `S3cRestoreJourney|Install` 84/84.

## Residual risks

- Same-volume renames are assumed (`model-staging/` and `models/` are both under the site root). A site whose `models/`
  is a junction to another volume would make the commit rename fail (refused, not corrupted).
- The staging lease is a `FileShare.None` handle: on Linux .NET maps it to an advisory lock, which only cooperating
  processes honour. Any non-stager writer of `models/<id>` is detected only by the commit-time re-check, not prevented.
- ONNX external data is recognised by naming convention (`<onnx file name>*` next to the graph). A graph whose
  external-data `location` points elsewhere is not detected (the ONNX protobuf is not parsed); any unrecognised extra file
  that does match the convention makes binding fail closed. A graph with external data is still loaded by path, so a
  swap of the graph between hashing and loading remains possible in that case only.
- Query truncation is pinned to 128 in three places that must agree: `ModelStaging.QueryMaxTokens`,
  `E5Embedder.QueryTokens`, and the literal in `DenseIndex.TopK` (out of scope; unchanged). Under activation `DenseIndex.FromVerifiedPack` also embeds
  the query with the pack's own `query_prefix`, which the binding now requires to equal the embedder's.
- Releases staged before this change carry no `embedder_identity` and are not servable until restaged (development
  only). An identical restage of such a release adds the identity.
- `E5Embedder`'s identity computation is exercised only by the gated real-model test (`C16S3bRealModelTests`, needs
  `MIMAMSA_HYBRID_MODEL`); the deterministic tests use the `HashEmbedder` stand-in.
