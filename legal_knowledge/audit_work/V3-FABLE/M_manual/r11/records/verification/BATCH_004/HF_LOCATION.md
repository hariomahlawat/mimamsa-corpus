# Verification Batch 004: where it is stored

- **Dataset:** private HF dataset `hariomahlawat/mimamsa-corpus`.
- **Commit:** `c31e0ebe4c15ed5f28368b2042d03a7de721ee19`, whose parent is `23005aa0`. Opus Engineering uploaded it.
- **Stage 1 files** (in `derived/verification/batch_004/`):
  - `MIMAMSA_VERIFICATION_BATCH_004__A0_SOURCES_AND_TEMPLATES.zip`, 8,634,108 bytes
  - `MIMAMSA_VERIFICATION_BATCH_004__A_G_PAGE_IMAGES.zip`, 10,201,249 bytes
  - `ZIP_PARTS.json`
  - `ZIP_SHA256SUMS.txt`
- **Sealed stage 2 file** (in `derived/verification/batch_004/sealed/`): `MIMAMSA_VERIFICATION_BATCH_004__B_COMPARISON_SEALED.zip`, 321,108 bytes. Release it only after the stage 1 readings are recorded.
- **Checks:**
  - Opus re-downloaded the files at the pinned commit; all 5 sha256 values matched.
  - Fable checked that the ZIP_SHA256SUMS.txt on HF is identical to the local `ZIP_SHA256SUMS.txt` in this folder, and that the file sizes match.
