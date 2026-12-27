# Records of superseded library builds, preserved on Hugging Face

On 27 December 2026 the owner asked for the development computer to be cleared, with anything needed for reference
uploaded to Hugging Face. The superseded library builds were removed; their records are in the private dataset at
`derived/build-records/2026-12-27/`.

- `HF_COMMITS.csv`: the dataset commit and its parent. `HF_VERIFICATION.csv`: the check against a fresh download at that commit.
- `INNER_MANIFEST.csv`: every record in the archive with its SHA-256. `tools/build_records_hf.py --check` compares them.
- Engineering records only: not source authentication, not legal validation.
- Kept on the development computer only: memory dumps, records that point at matches with the private Manual, search vectors.

## Known loss

Codex's independent run of stages S0 to S2 (folder `v3-independent-1e6b88dd-s0s2`; report:
`legal_knowledge/audit_work/V3-INDEPENDENT-ASSURANCE/RESEARCH-EDITION-INTEGRITY-1e6b88dd.md`) was removed with the builds.
Two comparison results of stage S2 now exist as hashes only, in the preserved S2 stage record:
`MIML_PUBLIC_RECONCILE.json` (236b3ba34d6a3867..., 6,770 bytes) and `MIML_RECONCILE.json` (f9f965f526e801ec..., 2,176 bytes).
Its S0 binding, S1 inventory and S1 stage record were not saved either. `CONVERTED.json` and `VALIDATION.json` are kept
elsewhere, byte for byte. Replacing the lost files needs a repeat of S0 to S2 from the pinned inputs.
