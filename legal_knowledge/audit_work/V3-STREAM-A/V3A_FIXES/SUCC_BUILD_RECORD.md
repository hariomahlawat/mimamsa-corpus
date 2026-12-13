# V3 successor: uninterrupted fresh-cache S0–S9 development-signing build

**Producer record.** This build was not run independently.

- **Mandate:** owner directive of 13 Dec 2026 (consolidated autonomous mandate). Development key only.
- **Signed candidate:** 773a689f (`R16-mkr2e-0be2b74d-20261210-21a0f1bb`), preserved and unchanged.

## Run
- **Exact pin:** clean detached checkout of `67f0d147c1eb548f98a66e00388cbc1e48aecf3b`, tree da1f18fd. Clean before
  and after (0 entries).
- **Inputs:** spec and fetch plan identical to the Stage 1 bytes (a7b0a273…, 21a0f1bb…).
- **Gate implementation identity:** measured before launch, 258a21169dc3…; equal to the expected value.
- **New empty HF cache:** `<BUILD>/v3succ_67f0d147_cache`, every corpus file fetched again (2.34 GB). New out-root and
  new evidence folder; the reproduction cache was not reused.
- **Launcher resource guard:** the owner's adaptive rule replaced the fixed 6 GiB free requirement with: available
  ≥ 4 GiB and commit headroom ≥ 8 GiB. Measured at launch: 4.52 GiB available, 20.85 GiB commit headroom.
  - The build child ran in a 4 GiB job object at BELOW_NORMAL priority, 2 workers.
- **Timing:** 22:44:58 to 01:05:25 IST, one invocation, exit 0, no resume, no retry.
  - Per stage (minutes): S1 66.8, S2 5.8, S3 1.2, S4 15.9, S5 10.6, S6 3.8, S7 4.3, S8 17.3, S9 13.5.
- **Stage chain:** valid. Final stage manifest 2db0995f8536…

## Verification (producer)
- **Bundle:** 22,484 listed files, 0 mismatched, 0 unlisted.
- **Byte-identical to the signed candidate:** every bundle file, plus `SHA256SUMS` (9cc0e5a4…) and `SHA256SUMS.sig`
  (67b6f448…). The successor's changes do not alter the release content.
- **`mimamsa_contract.bundle.validate_bundle`:** run in development mode with the build's development trust list. ok
  = True. Only `OCR_CONFIDENCE_MISSING` notices, as before.
- **S9 VERIFY:** release `R16-mkr2e-0be2b74d-20261210-21a0f1bb`, REAL-SAMPLE level, DEGRADED_LEXICAL_ONLY declared.
- **S8 MIML signing public reconcile:** equal to the Stage 1 record except `corpus_tree_sha256`. This is the
  cache-history field already open from the resumed reproduction; a fresh cache gives a different value. It is
  reported, not dispositioned.
- **Evidence:** `<SCRATCH>/successor/build/` (30 hashes).

## Meaning and limits
- This is a successor build with the same release identity. Its application code differs (journal, web host GC), but
  the corpus bundle it produces is the same.
- Application binaries are built and verified separately by the journeys and lifecycle runs, not in this bundle.
- Independent verification, an offline isolated-target install and a reviewer-signed release remain outstanding.
