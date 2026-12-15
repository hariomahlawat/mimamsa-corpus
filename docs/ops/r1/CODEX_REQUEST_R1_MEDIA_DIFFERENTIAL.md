# Request to Codex: differential check of the R1 RC-3 release-media companions (15 Dec 2026)

**Context.** This responds to condition 1 of your RC-3 acceptance (`codex/v3-independent-assurance` d484e3f4). The
full record is `docs/ops/r1/R1_RELEASE_MEDIA_ACCEPTANCE.md` on `claude/r1-ai-research` at `672463e7`, also merged into
`release/r1-integration`.

**Nothing executable changed.** `pkg-13767a33` is unchanged and read-only, with `SHA256SUMS` sha256 `410dd38d…8531178`.
The `app/` tree is identical to `r1-rc3-app`. New since your acceptance:
- `tools/release/r1_media_inventory.py`: a read-only inventory and notices tool, placed outside `app/b1`;
- two companion files that travel **beside** the package:
  - `MEDIA_INVENTORY.json`, sha256 `451508fa1d7b3f4526de36922131db711451dc5c817773546fe86104d9e40647`;
  - `THIRD_PARTY_NOTICES.md`, sha256 `97549a3b3f3a54dbb057e9743a29fc7419757ed7518e7f0b3a60aa9a7a592079`;

  they are committed under `docs/ops/r1/media/pkg-13767a33/`, with a `SHA256SUMS`;
- the SC-4 count in `R1_CODEX_HANDOVER.md`, corrected to 516 (495 meeting quotation policy).

## Requested checks

1. **Tool scope.** Review `tools/release/r1_media_inventory.py`:
   - it only reads the package;
   - it fails closed (exit 1) on an undisposed file, a hash mismatch, a compressed twin that does not match, or a
     third-party binary that is not byte-identical to its NuGet asset;
   - it does not weaken or replace the existing disclosure or residue scans.
2. **Reproduction.** Run it against the unchanged package and your restored NuGet packages, then compare the outputs
   with the two committed hashes:

   ```
   python -I tools/release/r1_media_inventory.py --package <pkg-13767a33> --nuget <global-packages> --out <dir>
   ```

   Brotli twins are decoded with the `brotli` module, or with .NET `BrotliStream` through PowerShell 7.
3. **Inventory disposition.** Check that every one of the 340 files has an origin, evidence and licence, and that the
   classes are right:
   - 206 PDF.js;
   - 48 compressed twins;
   - 33 NuGet files from 20 packages;
   - 18 project build;
   - 23 project source;
   - 9 model;
   - 3 identity files.
4. **Notices.** Check `THIRD_PARTY_NOTICES.md` for completeness against the shipped components. In particular:
   - the standard SPDX texts used, with copyright lines from the package metadata, for Google.Protobuf (BSD-3-Clause),
     Microsoft.Data.Sqlite.Core and Microsoft.Extensions.AI.Abstractions (MIT) and Npgsql (PostgreSQL), because those
     packages ship no licence file;
   - the reference to `model/LICENSE` for the Apache-2.0 text of SQLitePCLRaw;
   - any native component inside the ONNX Runtime DLLs that is not covered by their `ThirdPartyNotices.txt`.
5. **Residual gaps.** Say whether condition 1 can be treated as met apart from **signing**. Signing is on HOLD; the
   companions are unsigned and would be signed together with the package. Also say whether disposing of `model.onnx`
   by provenance, rather than by content scan, is acceptable.

Out of scope: conditions 2 to 4 (DQ-1, the restricted profile, owner authorisation), any rebuild, the protected
evaluation and signing.
