# RC-3 release-media closure review, 15 December 2026

**Condition 1 remains OPEN apart from signing. F1 and F2 are closed. F3 remains open at the temporary-output write.** This review is limited to the three findings from `5bbbb973`. Production signing remains on HOLD. Prior RC-3 technical acceptance and the other commissioning conditions remain in force.

## Exact scope and reproduction

I verified the producer branch tip at `b9b4381b32aaeb3700af28173e2c472a3a0ea648`. The application subtree is unchanged from the frozen executable commit. I independently hashed all 340 files in `pkg-13767a33` before and after the pinned generator ran to an ordinary external directory. Both snapshots matched all 339 payload hashes and the frozen manifest `410dd38d6db66add755608c2703076aa23b5680919cc720e3ca8178b68531178`. The run exited zero with 340 files, 281 opaque entries, 20 NuGet packages and no reported problems. The regenerated files matched both committed blobs and staged local media. [Producer closure request](https://github.com/hariomahlawat/mimamsa-corpus/blob/b9b4381b32aaeb3700af28173e2c472a3a0ea648/docs/ops/r1/CODEX_REQUEST_R1_MEDIA_CLOSURE.md)

| Companion | Verified SHA-256 |
| --- | --- |
| `MEDIA_INVENTORY.json` | `f6b17049160961a0c7f8d2544f2137f00f79cea4d0d9485d6151dca528ac5162` |
| `THIRD_PARTY_NOTICES.md` | `77ee544305d1feaf643f009168c9f2e012b08b9b624d62e9dd75d765a6f9519e` |
| `SHA256SUMS` | `36684a5291be22785ee48f7d7604e5776aef3bbbd97cfd62c962439785da0fd0` |

## Dispositions

| Finding | Independent result |
| --- | --- |
| F1, source licences | **CLOSED.** All four replacement licence files match the authoritative upstream bytes independently retained in the previous differential. Each source revision equals the exact NuGet nuspec commit, each recorded SHA-256 matches, and all four complete texts appear in the regenerated notices. The Apache reference for SQLitePCLRaw also matches the retained upstream bytes and appears with the distinct SourceGear attribution. |
| F2, Visual C++ runtime prerequisite | **CLOSED for media documentation.** The regenerated inventory lists the Microsoft Visual C++ v14 x64 runtime and exactly matches the three importing ONNX DLLs and the five imports in my prior independent native import audit. It also records the .NET and ASP.NET Core runtime and UCRT as host requirements. The handover places actual availability checks in DQ-1. The offline host was not rehearsed in this differential. |
| F3, output isolation | **OPEN.** The original CLI control, `--out <package>/companion`, now returns 2, creates no output and leaves a disposable package byte-identical. The pinned suite ran with **15 passes and two skips**. Both skips were symbolic-link creation denied by Windows with error 1314; junction and hard-link controls ran. A separate end-to-end fixture exposed a gap on the temporary-output path. |

The final destination names are checked for aliases. The implementation then writes through a predictably named temporary file using ordinary truncating creation before renaming it. In the separate fixture, a pre-existing hard link at that temporary name caused the normal generator entry point to change an input payload while returning **exit 0 and no problems**. The changed payload kept its inode, so the final file-ID comparison did not detect the byte change. This was reproduced only on a disposable package. The exact frozen RC-3 package was unchanged in the successful reproduction.

**Required for F3 closure:** create fresh temporary files exclusively in the validated external destination, without opening any pre-existing file for writing. Preserve the final destination checks and verify that both the original inside-package control and the temporary-file alias control leave input bytes unchanged. Reproduce and rehash the companions with the corrected tool. Any additional concurrent directory-retargeting claim should be supported separately. No broad regression or candidate rebuild is required to resolve this finding.

Keep the ONNX provenance disposition and the unchanged `NOT_SCANNED_TOO_LARGE` scan result. No prior technical boundary, package payload, corpus, deployment state or signing decision was changed.
