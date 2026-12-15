# C21 proposal: additive pooling enumeration for vector-pack params

**Status: PROPOSAL, prepared for independent review only.** Nothing here is contract. The site code that implements it sits
behind an off-by-default switch and is enabled nowhere. BGE-M3 adoption is **not** a prerequisite for release completion,
and this proposal does not approve it.

Prepared: 2026-12-05, Cycle 16 Stage 4 (site stream, `claude/c16-s4-site`). Owner decisions of 2026-12-05: "prepare the
additive pooling extension for independent review"; "BGE-M3 adoption must not be a prerequisite for release completion";
"the first full knowledge release is lexical-only".

## 1. The current 2.1 restriction

A vector pack ships with a params sidecar `accelerators/vectors/<model sha>.params.json` (format
`mimamsa-vector-pack-params/2.1`), bound by the signed inventory. In 2.1 the only admitted pooling is `mean`:

- C#: `VectorPackParams.Pooling = "mean"` and `VectorPackParams.Parse` refuses any other value or `normalised != true`
  (`app/b1/src/Mimamsa.Core/ComponentVerification/VectorPackVerifier.cs`, the `Pooling` constant and the `Parse` check;
  lines 37 and 43 before this change).
- Python reference: `vector_params(...)` writes `"pooling": "mean"` (`app/contract/mimamsa_contract/c16/verification.py:172`).
- Serving: `VerifiedVectors.QueryEmbedding.Mismatches` refuses a query configuration whose pooling is not `mean`
  (`QUERY_EMBEDDING_PARAMS_MISMATCH`), so the generation is served lexical-only.
- S4-08 (this branch): a model release whose pack records any pooling other than `mean` is refused as a whole
  (`MODEL_RELEASE_PACK_MODEL_MISMATCH [embedding]`).

Consequence (S3 acceptance report §8 item 2): a CLS-pooled model such as BGE-M3 (the S3-E holdout candidate) can never
serve under activation, even from a centrally built, verified pack. In default mode (activation off) the site embedder
already supports `Mimamsa:Hybrid:Pooling=cls` (S3-E), but that path embeds passages on site and is refused under
activation (`SITE_EMBEDDING_REFUSED`).

## 2. Proposed additive enumeration

| `pooling` value | Meaning | Normalisation | Implemented site embedder | Proposed status |
| --- | --- | --- | --- | --- |
| `mean` | mean of the last hidden state over attended tokens (E5 family) | L2, `normalised: true` | `E5Embedder` (default) | unchanged (2.0, 2.1) |
| `cls` | the first token's last hidden state (BGE-M3, arctic-embed) | L2, `normalised: true` | `E5Embedder` with `Pooling = "cls"` | **admit** behind the switch |
| `last_token` | the last attended token's state (decoder-style embedders) | L2, `normalised: true` | none | **listed for review; refused** until an embedder implements it |

Rules common to every value:

- `normalised` stays `true`; unnormalised vectors stay refused (the dense scorer assumes cosine = dot product).
- **Prefix semantics are unchanged.** `passage_prefix` is prepended to the verified passage text to form the embedding
  input, and the vector key is `SHA-256("<model sha>|<max tokens>|<prefix + text>")[0..16]`. Pooling is not part of the
  key and not part of `vector_pack_source_digest`: it does not change which text a vector belongs to, only how the model
  reduces token states. `query_prefix` is applied to the user's query only. An empty prefix is written as `""` in params
  (the configuration's `none` spelling is a Windows environment-variable workaround and never appears in params).
- One configuration per model release: every pack of a model release records the same pooling, max tokens, prefixes and
  dimension (S4-08 rule, `[embedding]`).

### Format identifier: a decision for review

- **Option A (implemented behind the switch):** keep `mimamsa-vector-pack-params/2.1` and extend the `pooling` enumeration.
  A 2.1 site that does not know the extension refuses a `cls` pack (its `Parse` admits only `mean`), which is the correct
  fail-closed behaviour for an old site. No 2.1 pack changes.
- **Option B:** introduce `mimamsa-vector-pack-params/2.2` for any non-`mean` pack and keep 2.1 frozen at `mean`. Cleaner
  version signalling; needs a contract version step and Python reference changes.

## 3. Verifier rules (site)

With the switch **off** (default), nothing changes: 2.1 behaviour byte for byte (section 6).

With the switch **on**:

1. `VectorPackParams.Parse(json, poolingExtension: true)` admits `pooling ∈ {mean, cls}` and records it as `PoolingMode`;
   any other value, a missing value, a case variant (`CLS`, `MEAN`) or `normalised != true` throws (refused).
2. **Model staging** (`ModelStaging.VerifyAndStage`, B10): the S4-08 release-level checks apply unchanged, with the
   admitted set widened as in rule 1. All packs of the release must record the same pooling.
3. **Pack verification** (`VectorPackVerifier.Verify`, B04 VECTOR_PACK): the installed model's declared pooling
   (`IPassageEmbedder.Pooling`, `mean` unless the embedder says otherwise) must equal the pack's; otherwise
   `VECTOR_SPOT_REEMBED` fails ("pooling mismatch") and the release or generation pack is refused. The spot re-embed then
   compares fresh vectors component-wise as before, so a model that claims `cls` but pools differently still fails.
4. **Serving** (`VerifiedVectors.Load`): the query pooling actually in use (the embedder's `Pooling`) must equal the
   pack's `PoolingMode`; otherwise `QUERY_EMBEDDING_PARAMS_MISMATCH (pooling)` and the generation is served lexical-only.
5. **Production trust:** with activation on and production trust (no `Mimamsa:Activation:DevelopmentTrust`), the web
   service refuses to start when the switch is on (`PROPOSAL_SWITCH_REFUSED`). Model releases are refused in production
   anyway (`MODEL_TRUST_PURPOSE_NOT_AUTHORISED`).
6. **Generation-pack staging** (`GenerationStaging.VerifyVectorPack`) is not wired to the switch: a knowledge release's
   own pack stays strictly 2.1. Review decides whether to extend it.

## 4. Fail-closed behaviour for unknown values

| Input | Switch off | Switch on |
| --- | --- | --- |
| `mean` | admitted | admitted |
| `cls` | refused (params unreadable / `[embedding]`) | admitted; model and query must pool `cls` |
| `last_token` | refused | refused (no implemented embedder) |
| `max`, `CLS`, `""`, missing | refused | refused |
| `normalised: false` | refused | refused |

Refusal means: model staging refuses the whole release (nothing staged, nothing journaled); pack verification fails
(`FAILED`, lexical-only service); serving gives no scorer (lexical-only). Never a silent mismatch, never a passage embed.

## 5. `QUERY_EMBEDDING_PARAMS_MISMATCH` extension

Today `Mismatches(p)` compares the query pooling with the constant `"mean"`. The change compares it with `p.PoolingMode`.
With the switch off `PoolingMode` is always `"mean"` (Parse refuses any other), so the comparison is the same. With the
switch on, a CLS pack served with a mean-pooling query configuration, or the reverse, is refused with
`QUERY_EMBEDDING_PARAMS_MISMATCH (pooling)`. Prefix and passage-context checks are unchanged.

## 6. Compatibility

- **2.0 and 2.1 packs are unchanged.** No params file, key, digest, or MIMVEC01 byte changes. `VectorPackParams.ToJson()`
  of a mean pack serialises to exactly the 2.1 golden bytes (test
  `OffTheParamsOfAMeanPackSerialiseToTheGolden21Bytes`, against
  `app/contract/fixtures/c16/v2_1/component_verification/golden.json`).
- **Switch off is byte-identical:** for a mean pack, verification evidence with the switch off equals the evidence with
  it on (timings aside), and every pre-existing suite passes unchanged.
- **Old sites:** refuse `cls` packs (fail-closed), as above.
- **Central builders:** unchanged; a `cls` pack would be written only by a builder that implements this proposal.

## 7. Test vectors

Implemented in `app/b1/tests/Mimamsa.Tests/C16S4PoolingExtensionTests.cs` (stand-in model `HashEmbedder`, whose vectors
depend on its pooling, so a mean model cannot reproduce a CLS pack):

| Test | Switch | Expectation |
| --- | --- | --- |
| `OffTheParamsOfAMeanPackSerialiseToTheGolden21Bytes` | off | golden 2.1 params round-trip byte-identical; constructor default is the 2.1 shape |
| `OffEveryPoolingOtherThanMeanIsRefusedByParse` (`cls`, `last_token`, `max`, `MEAN`, missing) | off | `FormatException` |
| `OffAClsPackFailsVerificationAndAMeanPackGivesIdenticalEvidence` | off/on | mean evidence identical; CLS pack `VECTOR_KEYS_RECOMPUTED` FAIL with the switch off |
| `OnUnknownOrUnimplementedPoolingsAreStillRefused` (`last_token`, `max`, `CLS`, `""`, missing) | on | `FormatException` |
| `OnAClsPackVerifiesWithAClsModelAndFailsWithAMeanModel` | on | VERIFIED with a CLS model; `VECTOR_SPOT_REEMBED` FAIL ("pooling mismatch") with a mean model |
| `OnAClsModelReleaseStagesAndServesOnlyWithMatchingQueryPooling_OffItIsRefused` | off/on | off: release refused `[embedding]`; on: staged with a CLS model, refused with a mean model (`MODEL_VECTOR_PACK`); serving with CLS query pooling gives a scorer with 0 passage embeds; mean query pooling gives `QUERY_EMBEDDING_PARAMS_MISMATCH (pooling)`; switch off at serving gives lexical-only |
| `TheSwitchIsEnabledNowhereInTheRepository` | — | no config, workflow or script in the repository sets the switch to true |

Contract-level test vectors to add **if** review accepts (not done here: contract code is out of this stream's scope):
a `cls` params example in `app/contract/fixtures/c16/v2_x/component_verification/golden.json`, the Python reference
`vector_params(..., pooling=...)`, and a schema enumeration for `pooling`.

## 8. BGE-M3 is not a release dependency

- The first full knowledge release is **lexical-only** (owner decision 2026-12-05). Intelligence releases are separate.
- BGE-M3 int8 + `gate_rank` K=10 is declared to the independent holdout as **EXPERIMENTAL, not for adoption**
  (`docs/architecture/c16/HOLDOUT_EVALUATION_PROTOCOL_S4.md`). That run is in default mode and does not need this
  proposal.
- Nothing in release completion, S4-03, S4-05 or S4-09 depends on this proposal being accepted.

## 9. What review must decide

1. Accept, amend or reject the additive enumeration. If accepted: option A (extend 2.1) or option B (new 2.2 format).
2. Whether `last_token` belongs in the enumeration now (no embedder) or later.
3. Whether knowledge-release (generation) packs may also record non-mean pooling (rule 3.6).
4. Whether `IPassageEmbedder.Pooling` (declared by the embedder) is a sufficient model-side binding, or whether pooling
   must be bound to the model release manifest (it is not in the 2.1 manifest schema: `required_models` has
   `additionalProperties: false`).
5. Calibration: no spot re-embed tolerance exists for int8 models (CAL §1); a CLS int8 model would stay uncalibrated
   (`UNCALIBRATED_IN_PRODUCTION`) regardless of this proposal.
6. Whether the switch is removed (rejected) or replaced by a contract version (accepted). It must not be enabled for any
   release before that decision.
