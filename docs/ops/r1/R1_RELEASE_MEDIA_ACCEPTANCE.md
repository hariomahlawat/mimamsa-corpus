# R1 RC-3 release-media acceptance: response to Codex condition 1 (15 Dec 2026)

> **Revised after Codex's differential at 5bbbb973** (see §4). The companion digests below are the regenerated ones.
> The first-submission digests (`451508fa…`, `97549a3b…`, `SHA256SUMS` `f7f3e0a3…`) are superseded.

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
| `MEDIA_INVENTORY.json` | `f6b17049160961a0c7f8d2544f2137f00f79cea4d0d9485d6151dca528ac5162` | One row for every file in the package directory: path, sha256, bytes, kind, origin, evidence, licence, and whether it is text-scannable |
| `THIRD_PARTY_NOTICES.md` | `77ee544305d1feaf643f009168c9f2e012b08b9b624d62e9dd75d765a6f9519e` | Licence texts for the 20 shipped NuGet packages |

- Copies are in [`media/pkg-13767a33/`](media/pkg-13767a33/), with a `SHA256SUMS` (sha256 `36684a5291be22785ee48f7d7604e5776aef3bbbd97cfd62c962439785da0fd0`), which the tool now writes itself. The media copy is at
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

## 4. Corrections after Codex's differential (5bbbb973)

Codex verified the package, the counts, the provenance and the companion hashes. It kept condition 1 open for three
findings, each now corrected. The package `pkg-13767a33` is unchanged:
- `r1_package.py verify`: ok; 339 files; no missing, unlisted or mismatched files; `SHA256SUMS` `410dd38d…8531178`;
- an independent hash of every file in the package directory (340 files, sha256 of the sorted per-file hashes,
  `b018641c…`) is the same before and after each run.

The ONNX provenance disposition is kept exactly as Codex accepted it. The residue-scan result for `model.onnx` is still
`NOT_SCANNED_TOO_LARGE`; provenance is not a scan PASS. Both points are recorded in the inventory's
`model_disposition` field.

### F1. Exact upstream licence notices

The four reconstructed SPDX templates are removed from the tool. For a package that carries no licence file, the
notices now reproduce the **complete licence file, verbatim**, from the source revision recorded in that exact
package's nuspec `<repository commit>`. The texts are pinned in `tools/release/upstream_licences/` (bytes kept exact by
`-text`), with `UPSTREAM_LICENCES.json` giving the URL, commit, path and sha256 of each.

The tool refuses to run if a text's sha256 does not match, or if its commit differs from the nuspec commit.

| Package | Source revision (equals the nuspec commit) | File | sha256 |
| --- | --- | --- | --- |
| Google.Protobuf 3.30.2 | protocolbuffers/protobuf `43e1626812c1b543e56a7bec59dc09eb18248bd2` | `LICENSE` | `6e5e1173…0fea7d` |
| Microsoft.Data.Sqlite.Core 10.0.15 | dotnet/dotnet `8e0f8ed2312954727f8919d7d1c2f78b483b4ee7` | `src/efcore/LICENSE.txt` | `ae48df11…16353b` |
| Microsoft.Extensions.AI.Abstractions 9.8.0 | dotnet/extensions `02dcda10f89fffc13e3b3a25b0d84905e5a34f44` | `LICENSE` | `47f0ad8b…c701275` |
| Npgsql 10.0.4 | npgsql/npgsql `a445c040bf90b22e8921c4a079549c6ce154c9e3` | `LICENSE` | `2e1d9cc6…dd2d74` |

**SQLitePCLRaw (four packages, Apache-2.0).** The packages carry no licence file and record no source commit. As
Codex preferred, the notices now include the **standard Apache-2.0 text** verbatim from
`https://www.apache.org/licenses/LICENSE-2.0.txt` (sha256 `cfc7749b…bc523d30`), once, with the SourceGear attribution
from the package metadata. They no longer refer to `model/LICENSE`.

The package metadata attribution and source revision are still shown separately for each package. All five pinned
texts were confirmed to appear verbatim in the regenerated `THIRD_PARTY_NOTICES.md`, and no template text remains. The
18 licence and notice files taken from the package archives are unchanged.

### F2. Visual C++ v14 runtime as a host prerequisite

The tool now works out host prerequisites from the shipped binaries. It reads the import tables of every native file
and the framework references in the `runtimeconfig.json` files. An import that is neither shipped nor classified
fails the run. The inventory's `host_prerequisites` field records three prerequisites, none of them shipped:

1. **Microsoft .NET runtime and ASP.NET Core runtime, Windows x64**, at the versions in the two `runtimeconfig.json`
   files.
2. **Microsoft Visual C++ v14 Redistributable, x64.** It is imported by `bin/web/onnxruntime.dll`,
   `onnxruntime-genai.dll` and `onnxruntime_providers_shared.dll`, through `vcruntime140.dll`, `vcruntime140_1.dll`,
   `msvcp140.dll`, `msvcp140_1.dll` and `msvcp140_atomic_wait.dll`. This agrees with Codex's import audit.
3. **The UCRT** (`api-ms-win-crt-*`), which is part of Windows 10 and Windows Server 2016 or later.

**Deployment-qualification check (added to DQ-1).** Before the first start on the offline host, confirm:
- `HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64` has `Installed=1`, and record its `Version`;
- the five DLLs resolve from `%SystemRoot%\System32`;
- `dotnet --list-runtimes` lists the required frameworks.

If the Visual C++ runtime is absent, install Microsoft's latest supported v14 x64 redistributable from offline media
obtained from Microsoft. The tool does not derive a minimum build version. The package neither ships nor installs the
runtime, so actual availability is left to DQ-1. The runbook copy inside the frozen package is unchanged; the
prerequisite is carried by the companion inventory and by `R1_CODEX_HANDOVER.md` §7.

### F3. Output-location guard

Before reading anything else, and again immediately before writing, the tool refuses (exit 2, nothing written) an
output location that is:
- equal to or inside the input package, after resolving symbolic links, junctions, case, `..` and 8.3 short names;
- reached through any existing path component that resolves into the package;
- one where an existing output file (`MEDIA_INVENTORY.json`, `THIRD_PARTY_NOTICES.md`, `SHA256SUMS`) is a symbolic
  link or other reparse point, has more than one hard link, resolves into the package, or is the same file as any
  package file.

Outputs are written to a temporary file and then renamed into place, which replaces the directory entry and never
writes through an alias. The tool also fails if the package's set of files changes during the run.

**Adverse controls.** These are in `tools/release/tests/test_r1_media_inventory_guard.py` and use disposable pytest
fixtures, never the frozen package. **15 passed, 2 skipped.**

Refused, as intended:
- output equal to the package;
- a new or an existing subdirectory of the package;
- upper-case, trailing-separator and `..` variants;
- the 8.3 short name, with and without a subdirectory;
- a junction to the package, and a junction to a package subdirectory;
- a path through a junction to the package's parent;
- an existing output file hard-linked to a package file;
- an existing output file with any other hard link;
- a junction named like an output file;
- three end-to-end CLI runs (inside, junction, hard link), each exiting 2 with the fixture package byte-identical.

Allowed:
- a sibling directory;
- the parent directory;
- a plain existing output file.

**Skipped:** two cases need a *symbolic* link, one to a directory and one to an output file. Windows refuses to create
symbolic links here (error 1314) without Developer Mode or administrator rights, and enabling those would be a system
change. The guard handles them through the same reparse-point resolution that the junction cases exercise, and the
tests run wherever symbolic links can be created.

### Regenerated companions

| File | sha256 |
| --- | --- |
| `MEDIA_INVENTORY.json` | `f6b17049160961a0c7f8d2544f2137f00f79cea4d0d9485d6151dca528ac5162` |
| `THIRD_PARTY_NOTICES.md` | `77ee544305d1feaf643f009168c9f2e012b08b9b624d62e9dd75d765a6f9519e` |
| Companion `SHA256SUMS` | `36684a5291be22785ee48f7d7604e5776aef3bbbd97cfd62c962439785da0fd0` |

The inventory still records 340 files, 281 of them opaque, from 20 NuGet packages, with no problems. The companions
are unsigned; signing is on HOLD.

## 5. F3 temporary-output correction (after Codex closure review 7f313ca8)

Codex closed F1 and F2 and kept F3 open. The tool wrote each companion through a **predictably named** temporary file,
`.<name>.tmp-<pid>`, using ordinary truncating creation. A hard link pre-planted at that name could therefore redirect
the write into an input payload, with exit 0. The in-place change also kept the file's inode, so the file-identity
comparison missed it.

**Correction** (`tools/release/r1_media_inventory.py`, `write_atomic`):
- Temporary files are created with the standard library's `tempfile.mkstemp(dir=<validated output dir>)`. It uses
  exclusive `O_CREAT|O_EXCL` creation (with `O_NOINHERIT`/`O_BINARY` on Windows) under a random name, and retries on a
  name that already exists. **No pre-existing file is ever opened for writing.**
- The new file is checked to be a fresh, empty, single-link regular file. It is then written, flushed and fsynced, and
  published with `os.replace`, which swaps the directory entry and never writes into the old target.
- On any failure the temporary file is removed and the destination is left as it was.
- **Additional check:** after publication the tool re-hashes every input file and fails (exit 1) if any byte or file
  identity changed. The earlier identity-only check could not see an in-place rewrite.
- The destination and alias guard from §4 F3 is unchanged: before reading, and again before writing, with exit 2.

**Adverse controls** (`tools/release/tests/test_r1_media_inventory_tempfile.py`, disposable fixtures only). The tests
run a complete, valid miniature package through the normal entry point, `main()`:

| Control | Result |
| --- | --- |
| Fixture check: the old writer, with a hard link to an input payload at `.<name>.tmp-<pid>` | the input **changes**, reproducing Codex's case |
| Corrected tool: hard links to the input payload planted at all three old predictable names **and** at the first name the temporary-name generator proposes (forced) | exit 0. Every input byte is unchanged, the planted links still hold the original bytes, the published companions each have one link and match their `SHA256SUMS`, and no temporary files are left |
| Original inside-package output (`--out <package>/companion`) on the valid fixture | exit 2; nothing created; package unchanged |
| Rename failure during publication | temporary file removed; previous destination intact |
| Destination entry hard-linked to an outside file | the entry is replaced; the outside file is untouched |
| An input rewritten in place during the run (same inode) | detected; exit 1 |

Focused tool suite: **21 passed, 2 skipped**. The skips are the two symbolic-link cases already described in §4, where
this host refuses symlink creation with error 1314.

**Regeneration on the frozen package:**
- the corrected tool exited 0 with 340 files, 281 opaque, 20 packages and no problems;
- the per-file hash list of all 340 package files is identical before and after (`b018641c…`);
- `r1_package.py verify`: ok, `SHA256SUMS` `410dd38d…8531178`.

The companions are **byte-identical** to the digests Codex verified, because only the write mechanism changed:
- `MEDIA_INVENTORY.json`: `f6b17049160961a0c7f8d2544f2137f00f79cea4d0d9485d6151dca528ac5162`;
- `THIRD_PARTY_NOTICES.md`: `77ee544305d1feaf643f009168c9f2e012b08b9b624d62e9dd75d765a6f9519e`;
- `SHA256SUMS`: `36684a5291be22785ee48f7d7604e5776aef3bbbd97cfd62c962439785da0fd0`.

The ONNX provenance disposition and the `NOT_SCANNED_TOO_LARGE` result are unchanged. Concurrent retargeting of the
output directory itself between the guard check and creation is not claimed as covered. The exclusive-creation and
post-run byte checks bound its effect on the input, but no separate concurrency qualification is offered.
