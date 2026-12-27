# Working material kept on Hugging Face, 27 December 2026

The owner asked on 27 December to clear space and to keep on Hugging Face what may be needed later.

- Dataset: `hariomahlawat/mimamsa-corpus` (private), commit `349e376ebdb8e8f5e107af297b7a3ca4836df9d0`, folder `derived/fable-preserved-2026-12-27/`. Additive; nothing replaced.
- 45 files: 39 public PDFs (pension letters, Entitlement Rules, gazette and High Court rules) with source address and time of download; the transcription work of 18 December (the last archive, the files found only in the two older ones, three lists); `MANIFEST.json`.
- Check: all 45 downloaded again at that commit and compared by SHA-256; 0 differences. `MANIFEST.json` here is the list used.
- The local copies were removed after the check. Verification batches 001 to 004 and two reader packages were also removed locally: every file was already on Hugging Face, byte for byte, or a member of a zip that is.
- Not uploaded, and kept locally: question sets, answer keys, control keys, evaluation answers.

Status: preserved working material, not part of the published library, not authenticated, no legal approval.

Also removed locally: two installation rehearsals of 6 December (superseded library, development-signed). Their 3,995 source documents are all in the current library or on Hugging Face; 45 result files of each are kept on the build computer.

Checked on the same day: builds r7 and r8 and the RC-3 bundle match their checksums in full.

Tools: `tools_pkg/hf_preserve_upload.py`, `tools_pkg/hf_preserve_verify.py`.
