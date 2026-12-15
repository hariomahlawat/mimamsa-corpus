# Codex handoff: V3 replacement r1 for independent verification (prepared 2026-12-10)

This is a development build for verification only.
- It is not a merge request into `main`.
- It is not production activation.
- It is not a legal-authority promotion.
- No AUTH-LEDGER entry is bound, approved or promoted.

Codex keeps every disposition. The producer and coordinator reports cited here are claims to verify, not findings.

## Exact pins

| Item | Pin |
|---|---|
| Git replacement branch | `claude/v3-replacement-r1` at `305d045b2d6aeaccb3ed439bb43614dc03ccfec1` (base `eb33cf5b10b182f45d416bd882dd459c75c228a4`) |
| Integration record (in that tree) | `legal_knowledge/audit_work/V3-STREAM-A/V3_REPLACEMENT_R1_RECORD.md` |
| HF research branch `stream-a-mkr2` | `0be2b74d4dfaa6157e8109f9310854e63c035770` (D-3 successor r2; parent `fc51640c9abbd1b6adc44c43015f2030ffcf4b91`, the copy-links head) |
| HF `main` | `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (unchanged by Stream A) |
| D-3 generation | `CG-20261209-streama-c14-ae63b116`; `GENERATION.json` sha256 `9fea65d72228baf17513c3edf5a345de16fdcd5ec4d9a6f8aea880a5931dc231` |
| Signed release (MKR-2) | **none yet**: the build is held for the owner's exclusive window |

## What to verify (canonical V3A ids; framework CA-01..06)

1. **The 19 merges.** Each source tip is in the record's section 1 table. Every tip is pushed under its own
   `claude/...` branch, so the merges can be replayed.
2. **Integration-only changes.** These are not on any producer branch:
   - **Merge 13 (`30e6cb80`):** the combined V3A-02/V3A-03 quoting gate. It adds the new refusal code
     `TEXT_NOT_BOUND` (owner item B8) and removes one stray `)` in `research.js` (a V3A-02 defect at `1ef2fd9a`).
   - **`d79c7f3e`:** the build-input inventory now covers the V3A-05 release gate and its pin.
   - **`6fd479f6`:** the import-closure test now runs in a fresh interpreter, and there is a new test for the gate's
     deferred imports.
   - **`263fef71`:** the copy-link test fixtures are valid under the V3A-07 classifier. The 9 published links pass
     again on their re-read bytes.
   - **`399de8b3`:** a fail-open defect in the MIML builder guard is fixed. Any error in its atexit check had exited 0
     with unverified outputs; it now fails closed. Mutation-tested.
   - **`da3c2c22`:** placeholders for local paths in three producer records.
3. **Regression comparison with base.** The test-id comparison and environment are in record section 5.
   - One new failure: `CommittedPin`. It appears only when the real store, a folder named `miml`, is configured
     (record 4.5; owner item B10).
4. **Still open, by design:**
   - V3A-16 (OPEN until production-equivalent lifecycle testing);
   - V3A-05 strict checks on the real store (exit 2 until the indexes are attested; owner item B3);
   - V3A-07's corpus-scale S2 re-measure (held for the window);
   - C4's residual 12-word fingerprint hits in referred files (record 5a).

## Not provided

- No protected holdout or evaluation material.
- No private MIML store content.
- No signed release.
- The database-backed .NET HTTP suite was run with disposable local databases only. Its results are in the record.
