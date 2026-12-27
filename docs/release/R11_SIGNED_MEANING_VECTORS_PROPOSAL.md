# Proposal: signed provision-meaning vectors for R1.1 (not implemented)

Status: PROPOSAL for review (Codex, owner). Nothing here changes the accepted signing format, exercises production
signing authority or changes any code. Owner programme 2026-12-17, priority 4: "Prepare the signed-vector integration
proposal without changing the accepted signing format or exercising production signing authority."

## 1. What is protected today, and what is not

| Component | How a site trusts it today |
| --- | --- |
| Corpus generation (documents, texts, candidates) | Signed release record (kbuild S9), staged and verified by activation |
| Passage vector pack (dense passage search) | A `VECTOR_PACK` component of the signed release. `VectorPackVerifier` runs five checks: trailer, every key recomputed from the generation, source digest equal to the site's, result digest, and a spot re-embed with the installed, verified model. On failure the site serves lexical-only (`DEGRADED_LEXICAL_ONLY`) |
| Embedding model and tokenizer | Release identity (`model_sha256`, tokenizer path and sha256); the loaded embedder must match (`ModelStaging.LoadedIdentityProblem`) |
| **Provision-meaning vectors** (`meaning-r16.mvs`, search by meaning in the assistant) | **Only a SHA-256 in site configuration** (`Meaning:VectorsSha256`). `ProvisionMeaning.Load` refuses a missing file, a hash mismatch or a file lacking any text of the generation, and the assistant then searches by words only |

The gap: the provision-meaning pin lives in configuration, not in a signed record. Anyone who can edit the site
configuration can swap the vectors and their hash together. The checks catch accidental damage, but they do not
authenticate the vectors to the release.

## 2. Proposal

Bind the provision-meaning vectors to the signed corpus release by the same mechanism as the passage vector pack.

1. **Build machine (kbuild, after S9 inputs are fixed).** `--build-meaning` writes the vector file exactly as now. A
   params file records the model sha256, tokenizer sha256, max tokens, passage prefix and the text recipe version
   (`ProvisionMeaning.TextsFor`: provision headings plus Manual-note chunks). Two digests are computed, as
   `VectorPackVerifier` does for passages:
   - `source_digest`: the sorted keys `SHA256("<model>|<max tokens>|<text>")[..16]` of every provision-meaning text of the
     generation;
   - `result_digest`: the vector file's bytes.
2. **Signed release record.** One more component entry, `PROVISION_MEANING_PACK`, holds `{path, params path,
   source_digest, result_digest, model_sha256, tokenizer_sha256}`. The files go into the signed file inventory like any
   other release file. **The signature envelope, key handling, canonicalisation and verification algorithm stay as they
   are.** Only the contents of the signed record grow.

   **Prerequisite: a contract revision and a compatible verifier.** The component list is closed:
   `app/contract/schemas/c16/KNOWLEDGE_RELEASE_MANIFEST_SCHEMA.json` defines `$defs.component_kind` as an enum (ORIGINALS
   … VECTOR_PACK, MODEL_FILE, RULE_PACK) without `PROVISION_MEANING_PACK`, and `COMPONENT_VERIFICATION_SCHEMA.json`
   restricts the verification kinds in the same way. A verifier enforcing the present contract therefore **rejects** a
   release carrying the new component; it does not ignore it. Before implementation:
   - a contract revision that adds `PROVISION_MEANING_PACK` to both enums, with its verification kind and failure
     policy (proposed: `SERVE_LEXICAL_ONLY`, as for `VECTOR_PACK`);
   - verifiers (site staging and the installer) updated to accept the revised contract, and a test that a release with
     the component is refused by the old verifier and accepted by the new one;
   - both reviewed by Codex before any signed release uses them.
   The signature envelope, key handling, canonicalisation and signing algorithm remain unchanged.
3. **Activation staging.** A `VerifyProvisionMeaningPack` sits beside `VerifyVectorPack` with the same check names:
   - trailer and inventory match;
   - keys recomputed from the staged generation's provision index;
   - source digest equal;
   - result digest equal;
   - spot re-embed of a seeded sample of provision texts with the installed, verified model (max-abs difference within
     the passage pack's tolerance).
   The evidence is recorded in the staging journal. VERIFIED enables search by meaning for that generation. Any failure
   leaves the assistant on words only with a content-free reason, as now.
4. **Web start-up with activation enabled.** The vectors come only from a staged, VERIFIED pack. `Meaning:VectorsFile`
   and `Meaning:VectorsSha256` remain for development and unactivated sites only, as `VectorsFile` versus `CacheDir`
   does now. `RefuseSiteEmbedding` is unchanged: a site never embeds provision text.

## 3. Failure behaviour (all already the policy; listed so tests can be written first)

| Input state | Required result |
| --- | --- |
| Pack missing | Words only; reason `PROVISION_MEANING_PACK_ABSENT` |
| File bytes differ from the signed inventory | Words only; `VECTOR_TRAILER` failed |
| Vectors of an earlier generation (texts lacking) | Words only; source digest differs |
| Model or tokenizer differs from the release identity | Words only; model identity check fails before any load |
| Spot re-embed differs beyond tolerance | Words only; `VECTOR_SPOT_REEMBED` failed |
| Pack verified | Search by meaning on; journal holds the evidence |

The unsigned package of 17 Dec already behaves this way for the configuration pin. See section 5 for the
missing/corrupt/mismatched tests run against it.

## 4. Cost and risk

- Build: one extra digest pass over about 15,000 keys (seconds); no extra embedding.
- Site: a spot re-embed of about 20 texts at staging (seconds on CPU); no change to request-time work.
- Risk: the spot sample must be seeded from the release id, as for passages, so a pack cannot be built to pass a fixed
  sample.

## 5. Evidence to collect before implementation

- The unsigned package `pkg-r11-85708257` run with the vector file missing, truncated, one byte changed, from another
  generation, and with a wrong tokenizer pin. The app must answer by words only, with a visible state and no embedding at
  start-up (see `VERIFY-pkg-r11-*` records).
- Confirmation from Codex of whether the release component list is closed (section 2.2).

## 6. Decisions required

- Owner: none to prepare. Implementation and any later production signing stay on HOLD until the owner and Codex accept
  this design.

## 7. Checking vectors that were made in groups (25 December 2026)

The meaning model is an 8-bit model that sets its number scale from everything in one call. The evaluated vectors were made sixteen
texts at a time, so embedding one of them alone gives a difference of about 0.02 and the spot check (tolerance 1e-4) refuses correct
vectors. Repeating the original group gives the stored vector to the last bit.

A release may therefore ship `accelerators/provision-meaning/batches.json` beside the vectors, in the same component and the same signed
inventory: the groups, as lists of text keys, and the few texts that stood in a group but are no longer in the library.

| | |
| --- | --- |
| What a site does with it | For every sampled text it embeds the whole recorded group again and compares every vector of its own in that group |
| What does not change | The check's name, the sampling, the tolerance, the outcome rules, the vectors, and what search returns. Without the file, one text at a time as before |
| What is refused | A text in no group or in two; a key that is neither the site's nor listed; a listed text whose key does not match; more than one foreign text for every twenty of the library's own; **a foreign text of a document the library no longer holds**; one that does not say why it left; another model; an embedder that cannot repeat a group |
| What it still cannot show | A builder who signs the release chooses the groups, and a text's neighbours can move its vector by a few hundredths. The signature covers that, as it covers the vectors |
| Measured on the real library (exp18g, 15,476 texts, 972 groups) | Sample of 20 texts: 20 groups, 319 vectors compared, largest difference 0, 165 s with other work running. The same vectors without the file: refused, 0.024 |
| Not measured | Another processor. The arithmetic of the runtime depends on the processor's instructions, so the target computer has to be tried |

`tools/meaning/embedding_batches.py` writes the file from the text listings of the libraries the vectors were built over
(`MeaningGroupsQualificationTests` lists them and runs the check). The file can hold private notes: it stays off public hosts.

**Update, 26 December 2026: the library builder carries the file.** `PRODUCT_INPUTS.json` must name it under `meaning` (`batches`,
`batches_sha256`); the builder refuses what a site would refuse, as far as the vectors show it, and the disclosure gate reads its texts
before signing. The first trial library was built without it, and the application's own check refused its vectors (0.029), as it should.

**Withdrawn documents.** The tool stops at any text the library no longer holds unless its document is named with a reason, and stops in
any case if the library no longer holds the document. If a withdrawn document's text stood in a group, that group has to be embedded again
without it; those vectors are new and must be evaluated. In the evaluated file the 46 such texts are earlier scanner readings of the 2008 and
2023 Entitlement Rules, documents the library still holds.

**A lasting method?** No. It suits the present library. For each new library the vectors are better made one text at a time and
evaluated once.

**Recommendation for production: repeat every group**, not a sample. A sample of 20 compares about 2% of the vectors, so one wrong vector
would be missed 98 times in 100; all groups take about one to two hours, once per installation. The owner decides.

The contract's sample size and tolerance for production remain **uncalibrated**, so production still refuses the release. Using this
file needs the owner's and Codex's acceptance; contract 2.2 describes the check as "re-embed a stratified seeded sample on site", which
this does.
