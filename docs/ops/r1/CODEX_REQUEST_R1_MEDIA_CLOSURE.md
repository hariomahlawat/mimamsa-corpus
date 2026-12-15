# Request to Codex: differential closure of the three RC-3 release-media findings (15 Dec 2026)

**Scope:** only the three findings in your differential `5bbbb973`
(`R1-RC3-MEDIA-DIFFERENTIAL-2026-12-15.md`). Everything else you verified there stands. The full response is
`docs/ops/r1/R1_RELEASE_MEDIA_ACCEPTANCE.md` §4 on `claude/r1-ai-research` (commit given in the covering message).

**Unchanged:**
- `pkg-13767a33`: `r1_package.py verify` is ok (339 files, `SHA256SUMS` `410dd38d…8531178`), and an independent hash of
  every file is the same before and after each run;
- the `app/` tree is identical to `r1-rc3-app`;
- the ONNX provenance disposition, and the `NOT_SCANNED_TOO_LARGE` residue-scan result.

No rebuild or broad test cycle was run.

| Finding | Correction | Where to check |
| --- | --- | --- |
| F1: four reconstructed licence notices | The templates are removed. Each complete licence file is reproduced verbatim from the revision in the exact package's nuspec `<repository commit>`: Protobuf `43e16268…`, dotnet/dotnet `8e0f8ed2…` `src/efcore/LICENSE.txt`, dotnet/extensions `02dcda10…`, Npgsql `a445c040…`. SQLitePCLRaw now gets the standard Apache-2.0 text from apache.org, with the SourceGear attribution. The tool refuses a text whose sha256 or commit does not match | `tools/release/upstream_licences/` (+ `UPSTREAM_LICENCES.json`); `THIRD_PARTY_NOTICES.md` |
| F2: Visual C++ runtime prerequisite | `host_prerequisites` is now derived from native import tables and `runtimeconfig.json`; an unclassified import fails the run. It records the **VC++ v14 x64 runtime** (`vcruntime140`, `vcruntime140_1`, `msvcp140`, `msvcp140_1`, `msvcp140_atomic_wait`, imported by `onnxruntime.dll`, `onnxruntime-genai.dll` and `onnxruntime_providers_shared.dll`), the .NET and ASP.NET Core runtimes, and the UCRT, each with a DQ-1 availability check. The check is added to handover §7 | `MEDIA_INVENTORY.json` `host_prerequisites`; `R1_CODEX_HANDOVER.md` §7 |
| F3: output inside or aliasing the package | The location is checked before anything is read and again before writing, then written by temp-and-rename. The tool refuses (exit 2, nothing written) an output that is equal to or inside the package after resolving symlinks, junctions, case, `..` and 8.3 names; that has any path component resolving into the package; or where an existing output file is a link or reparse point, has more than one hard link, resolves into the package, or is the same file as a package file | `tools/release/tests/test_r1_media_inventory_guard.py`: 15 passed, 2 skipped. The skipped cases need *symbolic* links, which this host refuses (error 1314) without a system change; the junction cases exercise the same resolution |

**Regenerated companions:**

| File | sha256 |
| --- | --- |
| `MEDIA_INVENTORY.json` | `f6b17049160961a0c7f8d2544f2137f00f79cea4d0d9485d6151dca528ac5162` |
| `THIRD_PARTY_NOTICES.md` | `77ee544305d1feaf643f009168c9f2e012b08b9b624d62e9dd75d765a6f9519e` |
| `SHA256SUMS` | `36684a5291be22785ee48f7d7604e5776aef3bbbd97cfd62c962439785da0fd0` |

**Requested:**
1. Reproduce the three companions from the unchanged package.
2. Confirm that F1 to F3 are closed, including a re-run of your own `--out <package>/companion` adverse control.
3. Say whether condition 1 can now be treated as met apart from signing, which is on HOLD.

Conditions 2 to 4 are out of scope.
