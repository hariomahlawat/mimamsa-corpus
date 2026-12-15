# RC-3 release-media F3 closure, 15 December 2026

**F3 CLOSED. RC-3 acceptance condition 1 is satisfied apart from signing. Production signing remains on HOLD.** This disposition applies to the exact unchanged RC-3 package and companion hashes below. F1 and F2 remain closed under the preceding review. Conditions 2 through 4, including isolated Windows installation and offline restore, remain outside this differential. No commissioning authorisation is given.

I verified the producer branch at `13b68d17f6235647a47434a6ce77f7b1180f6155`. The application, committed media companions and upstream licence files have no diff against `b9b4381b`. The writer exclusively creates a fresh temporary file, checks the opened file descriptor, writes and syncs it, then replaces the destination entry. It rechecks the input file set and hashes each input after publication. The case of a directory being retargeted concurrently is outside this closure. Generate companions in a reviewer-controlled output directory with an immutable input package. [Pinned F3-only request](https://github.com/hariomahlawat/mimamsa-corpus/blob/13b68d17f6235647a47434a6ce77f7b1180f6155/docs/ops/r1/CODEX_REQUEST_R1_MEDIA_F3_CLOSURE.md)

## Independent execution

- I replayed the original independent disposable fixture. The inside-package output location exited **2** and made no changes. The planted temporary-file alias case exited **0** with normal external outputs and left all input bytes and the fixture file identity unchanged.
- The pinned focused Windows suite reported **21 passed, two skipped**. Its first-candidate collision test exercised exclusive creation against a pre-existing hard link. The suite also exercised controlled publication failure and post-run detection of an in-place byte change. Both skipped cases require symbolic link creation, which the host refused with Windows error 1314. Junction and hard-link cases ran.
- On the actual frozen `pkg-13767a33`, independent before and after SHA-256 snapshots matched all **340 files**, including the package manifest. The manifest digest remains `410dd38d6db66add755608c2703076aa23b5680919cc720e3ca8178b68531178`. The media tool exited 0 with 340 inventory rows, 281 opaque files, 20 NuGet packages and no reported problems. All three regenerated companions matched the committed and staged local files byte for byte.

| Companion | Verified SHA-256 |
| --- | --- |
| `MEDIA_INVENTORY.json` | `f6b17049160961a0c7f8d2544f2137f00f79cea4d0d9485d6151dca528ac5162` |
| `THIRD_PARTY_NOTICES.md` | `77ee544305d1feaf643f009168c9f2e012b08b9b624d62e9dd75d765a6f9519e` |
| `SHA256SUMS` | `36684a5291be22785ee48f7d7604e5776aef3bbbd97cfd62c962439785da0fd0` |

The authenticated ONNX provenance disposition remains in force. The residue scanner still records `NOT_SCANNED_TOO_LARGE`; the accepted provenance treatment does not constitute a content scan PASS. Keep these exact companion hashes bound to the eventual signed media after separate authorisation. No signing, rebuild, broad regression, application change, corpus change or deployment activity occurred. [Previous independent review](https://github.com/hariomahlawat/mimamsa-corpus/blob/7f313ca8e253e58489a9c4c9bda92a4c8c542676/legal_knowledge/audit_work/V3-INDEPENDENT-ASSURANCE/R1-RC3-MEDIA-CLOSURE-REVIEW-2026-12-15.md)
