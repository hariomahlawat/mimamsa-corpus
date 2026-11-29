# Cycle 16 final preservation register

Authority: PR #76 independent Review `6101443779`. Safeguard implementation: `2a33b94f6e0518a729c20f935eeae8cc3f40b605`.

## Bounded safeguard closure

1. Every exported relationship is now bound to one exact inventory ID, source SHA-256 and relative path. Held and transferable observations sharing a taxonomy node cannot contribute held aliases or provenance to the exported node.
2. Publication requires strict validation, an explicit reference-derived file allowlist, disjoint output/input roots and identical pre/post SHA-256 snapshots of every consumed input. The prior verified package is retained.
3. B01 independently verifies every `TRANSFER_SHA256SUMS` entry, the exact nonempty admitted-copy identity set, every outcome and the active release. Its scope is explicitly metadata/held-only compatibility, not original or derivative recovery.
4. Preservation batches require an explicit `AUTHORISED_EXTERNAL_STORAGE` disposition and authority identifier for every recoverable byte object. Deduplication requires matching identity type, SHA-256 and byte length at the pinned remote revision.

Adversarial coverage includes mismatched relationship SHA/path, held and clean observations sharing a node, failed strict validation, unexpected staged payload, mutable inputs, protected-root overlap, checksum tampering, unlisted package files, missing/extra B01 copies, inactive release, held/unassessed upload entries and typed remote byte/type mismatch.

## Verified R5 package

- Physical population: 1,965 = 1,822 transferable + 143 local quarantine.
- Exchange: 1,822 identities/admissions, 3,457 anchors, 4,925 relationships, 500 taxonomy nodes and zero reviewed/promoted records.
- Candidate provision associations accounted: 669.
- Hash-covered payload entries: 298; physical package files: 300; bytes: 32,413,560.
- Transfer inventory SHA-256: `4c6d593fd50ddfdbfe0f5c009ea9dfc34be6723ce57d690c5cb9094cd99087c5`.
- Generation manifest SHA-256: `0034079d3fb81c96c95f3f804f733d75e24e27ea777cfd21682a6e3e45366b1e`.
- Strict schema, accounting, held-only dry-run and input-mutation checks: passed with zero issues.

The real B01 workflow at `da0775b6bcf8ec930e0e9d4609f394a25e078d48` verified all 298 package checksums and exact coverage of 1,822 expected copies. It activated the development release with zero served, 1,785 held and 37 rejected copies; no refusal or contract error occurred.

## Exact local preservation inventory

The external local manifest contains 45,219 records and 2,246,529,722 recoverable bytes:

| Type | Count |
| --- | ---: |
| Originals | 1,965 |
| Native extracted-text identities | 1,886 |
| OCR text | 14,252 |
| OCR coordinates | 7,126 |
| Processing/configuration/evidence files | 19,690 |
| Transfer derivatives | 286 |
| Exchange records | 7 |
| Assurance records | 7 |

Native extracted-text identities record normalized textual identity only where no separate persisted byte artifact exists. They are not misrepresented as recoverable or uploadable files. Local manifest SHA-256: `552fa603de6bff6c8d539fd234cae94ac2c19e865f25f7535d337a063b6a36c1`.

## Authority and Hugging Face gate

Review `6101443779` expressly accepts engineering compatibility but does not grant external-storage eligibility. No separate owner/data-authority allowlist was found. Therefore:

- authorised byte objects: 0;
- held/unassessed material uploaded: 0;
- typed remote-identical objects: 0;
- upload-required objects: 0;
- prepared batches: 0; and
- uploaded objects/bytes: 0/0.

The private/gated Hugging Face repository is reachable through the connected interface. The immutable revision remains `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9`; the direct revision API retry encountered the known transient `WinError 10054`. The earlier pinned index is not used for typed deduplication because it lacks byte lengths. With a zero authorised set, no deduplication or upload inference is made.

When an owner/data authority later supplies a sanitised allowlist, `c16_preservation_inventory.py` must re-read each exact local object, `reconcile_typed_remote` must require type + SHA-256 + byte equality at an immutable revision, and `c16_preservation_upload.py` will emit additive content-addressed batches. Each uploaded or reused object must then be read back from the resulting pinned revision and compared by byte length and SHA-256 before preservation acceptance.

No upload, production admission, legal promotion, publication, operational activation or paid infrastructure occurred.
