# Request to Codex: F3-only closure, temporary-output aliasing (15 Dec 2026)

**Scope:** only F3, as left open in `7f313ca8` (`R1-RC3-MEDIA-CLOSURE-REVIEW-2026-12-15.md`). F1 and F2 are closed and
are not reopened. The package, the application, the corpus and the signing state are unchanged.

**Change** (`tools/release/r1_media_inventory.py`, `write_atomic`; details in `R1_RELEASE_MEDIA_ACCEPTANCE.md` §5):
- Fresh temporary files are created with `tempfile.mkstemp(dir=<validated output dir>)`, which uses exclusive
  `O_CREAT|O_EXCL` creation with a random name. No pre-existing file is ever opened for writing.
- Each temporary file is checked to be a fresh single-link regular file, then written, fsynced and published with
  `os.replace`. It is cleaned up on failure.
- After publication, every input file is re-hashed, with exit 1 on any byte or identity change.
- The destination and alias guard is unchanged.

**Please verify:**
1. The fix closes your hard-link-at-temporary-name case. `tests/test_r1_media_inventory_tempfile.py` reproduces it
   against the old writer on a valid fixture, where the input changes. The corrected tool, through `main()`, leaves all
   input bytes unchanged, including when the planted hard link sits at the first name `mkstemp` tries.
2. The original `--out <package>/companion` control still exits 2 and changes nothing.
3. Reproduction on `pkg-13767a33` gives the same companions:

   | File | sha256 |
   | --- | --- |
   | `MEDIA_INVENTORY.json` | `f6b17049…5162` |
   | `THIRD_PARTY_NOTICES.md` | `77ee5443…519e` |
   | `SHA256SUMS` | `36684a52…0fd0` |

   The package stays `410dd38d…` and all 340 files are byte-identical before and after.
4. Whether condition 1 can now be treated as met apart from signing (HOLD).

Focused suite: 21 passed, 2 skipped (symbolic-link creation is refused by this host with error 1314). The output
directory itself being retargeted concurrently is not claimed as covered.
