# WP-2 successor generation: HF publication record (2026-12-08)

Generation `CG-20261207-streama-c14-95dfc4c6` (GENERATION.json sha256 `e7cb8225e0e15833f1b2504ad38654f61e0471b9219ec69e5c8266f4a118a3f7`),
producer tool commit `0fe8f519` (route B 1.1.0, successor mode; PyMuPDF 1.26.6), predecessor `CG-20261206-streama-c14-e4732b81`
left untouched.

| Item | Value |
|---|---|
| Dataset, branch | `hariomahlawat/mimamsa-corpus` (private), branch `stream-a-mkr2` |
| Parent revision | `2a9eeef413b85f845af8b34748a2db59d4754906` (live tree listing: 45,633 paths, sha256 `dd9d053a…`) |
| Commits | `823541cd4b93a1a915f4aea0c67ae7cf4e00b1aa` (2,500 files), `78d211362c7b41e16929c8e9497c3d5a82b6eaf6` (2,350 files) |
| **Pinned revision** | **`78d211362c7b41e16929c8e9497c3d5a82b6eaf6`** |
| Physical upload | 4,850 new paths, 65,072,745 bytes (physical list `4992fa78…`); receipts only in the transport archive `9fc8a8f8…` (10,028) |
| Logical generation | 14,875 files (manifest `9d430e7c…`) |
| `main` | unchanged (`f8a46dfa`) |

## Verification (governance section 2)

1. Fresh-directory re-download of all 4,850 physical files at `78d21136`: sha256 and size equal to the git-held manifests,
   0 mismatched or failed.
2. Full tree comparison: all 45,633 parent paths present with the same blob ids; exactly the 4,850 planned paths added;
   `.gitattributes` change append-only (2 LFS lines).
3. Fail-closed materialisation of the contract 2.1 layout from the archive: 14,875 logical files, each equal to the upload
   manifest; 10,028 receipts from the archive.
4. Unchanged strict validator on the reconstruction (`wp2_validate_generation.py`, inputs from the tool commit export,
   full C14 originals store): `strict_valid: true`, 0 originals missing; output **byte-identical** to the committed
   `VALIDATION_SUCCESSOR.json` (copy: `VALIDATION_SUCCESSOR_HF_78d21136.json`). Of the 113: G06 SITE_VERIFIED 113;
   35 site-verifiable; 78 refused only on G07 image accounting (closed by WP-1).

Write record: `HF_WRITE_RECORD_wp2_2026-12-07.json`. Tool fix made before the write: `06c1df0f` (transport import under
`python -I`). Next: pin the successor in the corrected MKR-2 build (`MKR2_SUCCESSOR_SPEC_NOTE.md`), revision `78d21136`.

Open item: tool commit `0fe8f519` is referenced by the generation's records and is kept reachable locally by the tag
`wp2-successor-tool-0fe8f519`. It still needs to be pushed to GitHub; that push was refused by the session's permission
check and is with the owner.
