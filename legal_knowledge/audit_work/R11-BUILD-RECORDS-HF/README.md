# Records of superseded library builds, preserved on Hugging Face

On 27 December 2026 the owner asked for the development computer to be cleared, with anything needed for reference
uploaded to Hugging Face. The superseded library builds were removed; their records are in the private dataset at
`derived/build-records/2026-12-27/`.

- `HF_COMMITS.csv`: the dataset commit and its parent. `HF_VERIFICATION.csv`: the check against a fresh download at that commit.
- `INNER_MANIFEST.csv`: every record in the archive with its SHA-256. `tools/build_records_hf.py --check` compares them.
- Engineering records only: not source authentication, not legal validation.
- Kept on the development computer only: memory dumps, records that point at matches with the private Manual, search vectors.
