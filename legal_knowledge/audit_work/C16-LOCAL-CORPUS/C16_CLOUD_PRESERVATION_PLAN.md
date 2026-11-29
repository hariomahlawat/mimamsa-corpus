# Cycle 16 cloud corpus preservation plan

Status: prepared but **not authorised for execution**. Upload is gated on independent acceptance of the corrected producer package and confirmation of external-storage eligibility.

The executed full local inventory is `CLOUD_PRESERVATION_INVENTORY_R4.jsonl` outside Git. It contains 43,333 records and 2,246,529,803 bytes with manifest SHA-256 `8fe5c8500e401c680abdf5f302abf3243497acd6c08ca2e65afbe9ce0d913b79`. It covers originals, OCR text, word coordinates, processing state/configuration/attempt/hold evidence, transfer derivatives, exchange records and assurance files. Local processing evidence is marked `LOCAL_ONLY_UNASSESSED`; it is inventory evidence, not an upload plan.

## Authorities and boundaries

- Central corpus repository: `hariomahlawat/mimamsa-corpus`.
- Immutable reconciliation revision: `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9`.
- Code, schema and assurance authority: GitHub PR #76.
- Producer implementation: `b0e1cc26268e4121294cc13c18192f993f518451` (with the final follow-up assurance commit recorded by PR #76).
- Contract 2.1: `1e3060def474d8486d853b62bd5a25d9bc04372b`.
- No upload is an admission, publication, approval or legal validation event.

## Prepared preservation unit

The authorised-material candidate is the content-addressed transfer directory `producer-contract-2.1-r4-transfer`. `TRANSFER_SHA256SUMS` covers 298 payload entries; it deliberately excludes itself and the final validation report. The final transfer-inventory digest is `c2f1740c4694ad7a263be7898de747f3c62b0af69cba24995fb541550e19f522`.

The package contains Contract 2.1 identities, OCR text derivatives, coordinates/evidence anchors, pruned taxonomy, preserved transferable relationships, typed gate receipts, per-source accounting, exact candidate-set digests, processing/input configuration digests, validation results and the consumer dry-run transcript. Original source binaries are not yet cloud-authorised by this plan merely because their identities appear in the exchange.

The separate `producer-contract-2.1-r4-local-quarantine` directory records only safe aggregate counts. The full access register, the 143 held documents, their paths, sensitive metadata and every associated derivative remain local and are not upload inputs.

## Immutable reconciliation and deduplication

Before upload, refresh the remote inventory only by revision-pinned listing/read operations. Compare each proposed payload SHA-256 with typed remote identities at the immutable revision. Treat source-binary SHA-256, normalized-text SHA-256, representation SHA-256 and LFS object OID as different identity domains. Skip an upload only when the same identity type and digest are verified; filename or folder similarity is never sufficient.

Write the result as a sanitised manifest with one row per proposed payload: logical package path, byte length, SHA-256, identity type, remote revision, and disposition `REMOTE_IDENTICAL`, `UPLOAD_REQUIRED`, or `HELD_LOCAL`. The manifest must contain no quarantined source path or sensitive metadata.

## Versioned upload layout

After both gates are satisfied, publish under a new immutable generation prefix derived from `CG-20261129-c16-r4-b0e1cc26` and the transfer-inventory digest. Use content-addressed object names and a generation manifest; never overwrite an existing generation. The current transfer directory occupies 32,413,641 bytes in 300 physical files, of which 298 are hash-covered payload entries; the checksum list and final report are verification metadata. Actual upload count and bytes must subtract only revision-pinned, type-matched remote duplicates.

No paid storage or compute is required. Upload must be bounded, restartable and idempotent by content hash.

## Post-upload recovery verification

1. Resolve the upload commit to an immutable Hugging Face revision.
2. Fetch the generation manifest and `TRANSFER_SHA256SUMS` from that revision.
3. Read back every uploaded or reused payload from the pinned revision and compare byte length and SHA-256.
4. Recompute the transfer-inventory digest and require `c2f1740c4694ad7a263be7898de747f3c62b0af69cba24995fb541550e19f522`.
5. Run the Contract 2.1 strict validator and consumer held-only dry run from a clean checkout without using `E:\Judgements` or the current development machine.
6. Require 1,822 identities/admissions, 3,457 anchors, 4,925 relationships, 500 taxonomy nodes, zero eligible admissions and zero validation issues.
7. Record the immutable remote revision, exact uploaded/reused file counts and bytes, manifest digest and read-back transcript in GitHub assurance evidence.

Any mismatch aborts preservation acceptance and leaves the generation non-admissible. Production admission and legal promotion require their own later, independently authorised gates.
