# R1 RC-3 release-media acceptance: response to Codex condition 1 (15 Dec 2026)

Codex accepted RC-3 with conditions (`codex/v3-independent-assurance` d484e3f4,
`legal_knowledge/audit_work/V3-INDEPENDENT-ASSURANCE/R1-RC3-INDEPENDENT-ACCEPTANCE-2026-12-15.md`). This record answers
**condition 1 (release-media acceptance)**:
- the opaque-unit inventory;
- third-party notices for the shipped NuGet and native components;
- the model provenance kept with the media;
- the SC-4 count correction.

Conditions 2 to 4 (DQ-1, the restricted operating profile, owner authorisation) are unchanged and remain open.

**The frozen package was not changed.** `pkg-13767a33` stays exactly as accepted: 339 files, `SHA256SUMS` sha256
`410dd38d6db66add755608c2703076aa23b5680919cc720e3ca8178b68531178`, read-only. Adding files inside it would change its
identity and require differential verification (condition 1). The inventory and notices therefore travel **beside**
the package on the release media, as companion files:

| Companion file | sha256 | Content |
| --- | --- | --- |
| `MEDIA_INVENTORY.json` | `451508fa1d7b3f4526de36922131db711451dc5c817773546fe86104d9e40647` | One row for every file in the package directory: path, sha256, bytes, kind, origin, evidence, licence, and whether it is text-scannable |
| `THIRD_PARTY_NOTICES.md` | `97549a3b3f3a54dbb057e9743a29fc7419757ed7518e7f0b3a60aa9a7a592079` | Licence texts for the 20 shipped NuGet packages |

- Copies are in [`media/pkg-13767a33/`](media/pkg-13767a33/), with a `SHA256SUMS`. The media copy is at
  `<SCRATCH>\r1-media\pkg-13767a33\`.
- Both files are produced by the committed, read-only tool `tools/release/r1_media_inventory.py`:

  ```
  python -I tools/release/r1_media_inventory.py --package <pkg-13767a33> --nuget <NuGet global-packages dir> --out <dir>
  ```

  It exits 1 if any file is left undisposed or if a third-party binary is not byte-identical to its declared package.
- **Signing:** the companions are unsigned. A *signed* release-media inventory is part of production signing, which
  is on HOLD. When signing is authorised, sign the companion `SHA256SUMS` together with the package.

## 1. Inventory result

The tool exited 0 with no problems. The package directory holds 340 files: 339 payload files plus `SHA256SUMS`.
Every file has a recorded origin, and every hash matches the package `SHA256SUMS`. 281 files are opaque, meaning they
cannot be text-scanned.

| Origin | Files | How the origin is established |
| --- | --- | --- |
| pdfjs-dist 6.5.438 (vendored): JS, WASM, fonts, bcmaps, ICC profile, licences | 206 | Each file is listed in the vendored PDF.js `SHA256SUMS`, which was checked at packaging. The component licences are shipped: `LICENSE`, `standard_fonts/LICENSE_FOXIT`, `LICENSE_LIBERATION`, `wasm/LICENSE_*` (JBIG2, OpenJPEG, QCMS, QuickJS and PDF.js wrappers) and `iccs/LICENSE` |
| Compressed twins (`.br`, `.gz`) | 48 | **All 48 decompress byte-identical to their plaintext twins.** Gzip was checked with Python; Brotli with .NET `BrotliStream` |
| Third-party .NET and native libraries (web and activation copies, including the three `.lib` files) | 33 | **Each is byte-identical** to the file at its `deps.json` asset path in the restored NuGet package (20 packages). The package content hash (sha512) is recorded, and so is the presence of the NuGet package signature, which was not re-validated here |
| Project build (`Mimamsa.*` `.dll`/`.exe`/`.pdb`, `deps.json`, `runtimeconfig.json`, `web.config`, static-asset endpoints) | 18 | `dotnet publish` of `app/b1` at `r1-rc3-app`; the identity is in `PACKAGE_MANIFEST.json` |
| Project web assets, installer scripts, configuration example, documents | 23 | Tagged source |
| Model (`onnx-community/Qwen3-1.7B-ONNX` at `3231b522…`, `cpu-int4-kld-block-128`) | 9 | `MODEL_SHA256SUMS`, plus Codex's independent upstream Git and Git-LFS object binding. Licence: Apache-2.0 (`model/LICENSE`, `model/NOTICE`) |
| Package identity files | 3 | `r1_package.py` |

**Third-party packages:**
- BouncyCastle.Cryptography 2.6.2
- Google.Protobuf 3.30.2
- Microsoft.Data.Sqlite.Core 10.0.15
- Microsoft.Extensions.AI.Abstractions 9.8.0
- Microsoft.Extensions.DependencyInjection.Abstractions 10.0.0
- Microsoft.Extensions.Hosting.WindowsServices 10.0.15
- Microsoft.Extensions.Logging.Abstractions 10.0.0
- Microsoft.ML.OnnxRuntime and .Managed 1.31.1
- Microsoft.ML.OnnxRuntimeGenAI and .Managed 0.19.0
- Microsoft.ML.Tokenizers 2.0.1
- Npgsql 10.0.4
- SQLitePCLRaw bundle_e_sqlite3, core, lib.e_sqlite3 and provider.e_sqlite3 2.1.13
- System.Diagnostics.EventLog 10.0.15
- System.Numerics.Tensors 9.0.0
- System.ServiceProcess.ServiceController 10.0.15

**Not shipped:** the Microsoft .NET 10 runtime and the ASP.NET Core runtime. The publish is framework-dependent, so
they are a host prerequisite under Microsoft's licence.

## 2. Third-party notices

**Packages that ship licence or notice files:** BouncyCastle, the Microsoft.Extensions.* packages, ONNX Runtime and
ONNX Runtime GenAI (including their `ThirdPartyNotices.txt` for the native code they bundle), Tokenizers, EventLog,
Tensors and ServiceController. Their files are reproduced verbatim.

**Packages that ship only an SPDX expression:**
- Google.Protobuf (BSD-3-Clause)
- Microsoft.Data.Sqlite.Core (MIT)
- Microsoft.Extensions.AI.Abstractions (MIT)
- Npgsql (PostgreSQL)

The standard SPDX text is included for each, with the copyright line from the package metadata. **These texts are
templates, not files copied from the package. They should be reviewed once before the media is released.**

The four SQLitePCLRaw packages are Apache-2.0. The full text is `model/LICENSE`, which is the standard Apache 2.0
text. `e_sqlite3.dll` is SQLite, which is in the public domain.

## 3. Points for Codex and the owner

1. The model weight (`model.onnx`, 1,408,943,689 bytes) is still `NOT_SCANNED_TOO_LARGE` for the textual residue scan.
   It is disposed by **provenance**, not by content scan: `MODEL_SHA256SUMS` plus Codex's upstream object binding.
   No threshold or scanner exclusion was changed.
2. Fonts, bcmaps, the ICC profile, WASM and the compiled assemblies remain outside textual scan coverage. Each is now
   disposed by origin, type and notice in `MEDIA_INVENTORY.json`.
3. Three native import libraries (`onnxruntime.lib`, `onnxruntime-genai.lib`, `onnxruntime_providers_shared.lib`) are
   shipped. They come from the ONNX Runtime packages and are not needed at run time. They are harmless, but could be
   excluded in R1.1 (this changes the package).
4. **SC-4 count corrected** in `R1_CODEX_HANDOVER.md`. The frozen register (`app/kbuild/config/completeness_register.json`
   at `r1-rc3-corpus`) has **516** `W_SIGNED_WHOLE_FILE` entries; 495 of them meet the final quotation policy. The
   earlier figure of 517 was wrong, and the build plan's 524 is the pre-isolation register v3. SC-4 is evidence about
   the file carrier, not legal authentication.
5. **Requested of Codex:** a differential check of the two companion files, and of the tool, against the unchanged
   package.
