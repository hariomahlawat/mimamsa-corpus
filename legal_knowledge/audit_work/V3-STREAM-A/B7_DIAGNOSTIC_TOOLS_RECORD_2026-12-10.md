# B7 diagnostic tools: installation and configuration record (2026-12-10)

**Owner approval (2026-12-10):** "Approve installation of official Microsoft UMDH and GFlags diagnostic tools for the
isolated lifecycle investigation. Record versions and configuration. Do not enable system-wide instrumentation or
alter an active installation."

## Installation

- **Source:** the official Windows SDK installer already cached on the host by an earlier SDK install
  (`winsdksetup.exe`, product version 10.1.26100.9457; Authenticode **Valid**, signer CN=Microsoft Corporation;
  SHA-256 `B0BDBAD38AE74C40CCAE8CDBCF229807627FBA2BC3100BE28301C4BA884F755E`). No third-party download.
- **Feature added:** only `OptionId.WindowsDesktopDebuggers` ("Debugging Tools for Windows") to the existing Windows
  SDK 10.0.26100. Command: `winsdksetup.exe /features OptionId.WindowsDesktopDebuggers /quiet /norestart /log <SCRATCH>\sdk-debuggers-install.log`,
  elevated through the Windows UAC prompt, which was approved at the desktop (not by an agent). Installer log: exit code 0x0, no restart.
- **Installed to:** `C:\Program Files (x86)\Windows Kits\10\Debuggers\x64` (C:, which has about 125 GiB free;
  floors unaffected).

| File | Version | Signature | SHA-256 (first 16) |
|---|---|---|---|
| umdh.exe | 10.0.26100.9457 | Valid | `A38034F0FE653469` |
| gflags.exe | 10.0.26100.9457 | Valid | `4A3CDDBE1262E32B` |
| cdb.exe | 10.0.26100.9457 | Valid | `E8F7D1E2986E541C` |
| dbghelp.dll | 10.0.26100.9457 | Valid | `3CE12537291B46AF` |

## Configuration (as left)

- **No instrumentation enabled.** System-wide `GlobalFlag` (Session Manager) = 0. No Image File Execution Options key
  for `dotnet.exe`, `Mimamsa.Web.exe` or `testhost.exe`. No active installation was touched.
- `_NT_SYMBOL_PATH` not set.

## Rules for use in the B7 window (Stage 2, Codex-controlled)

1. **Never system-wide:** `gflags /r` (registry system flags) and `gflags /k` (kernel flags) are not used.
2. **Image-specific only, on a uniquely named host:** `gflags /i <image> +ust` applies to every process with that
   image name, so it is **not** set on `dotnet.exe` or `testhost.exe` (that would instrument every .NET process on the
   host). The harness runs the web process from a copy of the app host renamed to `v3r2_lifecycle_web.exe`, sets
   `+ust` on that name only, records the IFEO value before and after, and removes it with `gflags /i
   v3r2_lifecycle_web.exe -ust` when the run ends (also on abort).
3. Elevation is needed for steps 2's set and clear; each is a separate UAC prompt for the person running the window.
4. UMDH snapshots and diffs go under `<SCRATCH>\v3r2_*` (C:), and contain only allocation stacks and sizes from the
   synthetic or `v3r2_*` site process, not corpus text.
5. The B7 harness (`claude/v3-r2-b7-lifecycle-harness` `612206fe`) does not yet automate steps 2–4; adding that is a
   harness change for Codex to accept or replace, not a product change.
