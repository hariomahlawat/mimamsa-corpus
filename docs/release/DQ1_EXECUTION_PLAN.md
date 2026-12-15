# DQ-1: deployment qualification on an isolated Windows host

DQ-1 is the outstanding deployment qualification for R1-RC3 (acceptance record condition 2, register 5.1). The guided
installation and its recovery paths have never run end to end. This plan runs them once, on a host that matters to
nobody, from the offline media only. **Never run it on a development machine.**
`tools/release/dq1/Invoke-DQ1.ps1` refuses to start unless all of these hold:
- the session is elevated;
- the host has no default route;
- `-ConfirmIsolatedHost` is given.

## Host
- Windows 10 2004 (build 19041) or later, or Windows Server 2019 or later, x64.
- 16 GB RAM or more; 40 GB or more free on the system drive. The bundle is about 4 GB; installation and generations need about 12 GB.
- No network: no default route, and no other Mimamsa or PostgreSQL installation.
- A freshly reset VM snapshot is ideal. Revert it afterwards.
- Elevated PowerShell. Windows PowerShell 5.1 is enough.

## Media (all offline)
| Item | Source |
| --- | --- |
| RC-3 bundle `Mimamsa-R1-RC3-win-x64-full`, id `50ae6e06…` | `E:\Mimamsa-Distribution\bundles` (controlled storage) |
| Initial exclusion media (`TRUST_LIST.json`, `u.json`, `u.sig`) | Issued by the register authority. The approval request is `E:\Mimamsa-Distribution\exclusion-media-request\R1-RC3`. Without the media, phases L, C, S, B, R and X are BLOCKED. |
| `Invoke-DQ1.ps1` | This repository, `tools/release/dq1/` |
| Empty removable volume | For the evidence |

## Run
```
powershell -ExecutionPolicy Bypass -File Invoke-DQ1.ps1 -Bundle D:\Mimamsa-R1-RC3-win-x64-full `
    -ExclusionMedia D:\exclusion-media -Evidence E:\dq1-evidence -ConfirmIsolatedHost -AcceptDevelopmentBuild -IncludeRestore
```
CreateAdmin asks for a user name and a hidden password. Use throwaway values.

The run takes about 1–2 hours, mostly the corpus load and the restore.

## Phases and pass criteria
| Id | Phase | Passes when |
| --- | --- | --- |
| H | Host facts | Build 19041 or later. The VC++ v14 x64 runtime, .NET and ASP.NET Core runtimes and the bundle id are recorded in `host.json`. |
| V | Bundle verification | `Bundle verified`, with the expected bundle id. |
| P | Prerequisites | `InstallPrerequisites` exits 0. Its report shows the runtimes and PostgreSQL 18. |
| I | Install | Exits 0. The services `MimamsaWeb` and `MimamsaActivation` exist. |
| A | Service identities, ACLs, firewall | The bundle's `Test-MimamsaDevInstall.ps1` passes: virtual accounts, the ACL probe matrix, the single inbound rule, and reinstall and uninstall both keeping data. Services are then restored. |
| F | Filled-volume preflight | The bundle's `Test-FilledVolumePreflight.ps1` refuses on a filled 128 MB VHDX and accepts once space is freed. |
| L | Corpus load | `LoadCorpus -ExclusionMedia` exits 0: signature, hashes and register pin checked, exclusion channel latched. |
| C | First Admin | Account created. |
| S | Service, health, restart | `/health` returns 200 before and after a service restart. The web working set is recorded. |
| B | Backup | `Backup` and `VerifyBackup` exit 0. The key is copied to `C:\MimamsaDQ1Key`, never to the evidence. |
| R | Rollback | RC-3: **EXPECTED_REFUSAL** (`GENERATION_CHANGE_UNAVAILABLE`, register 5.6). A bundle carrying 5.6 must PASS. |
| X | Restore (`-IncludeRestore`) | Uninstall, data root deleted, Install, `Restore -BackupKey` exits 0, `/health` 200. |

`QUALIFIED` means every phase passed, or ended as an expected refusal. A FAIL or BLOCKED phase means `NOT QUALIFIED`.

## Afterwards
1. Bring back the evidence folder: `DQ1_RESULT.json`, `host.json`, the transcript, per-step logs, the installer evidence, site logs and `SHA256SUMS`.
2. Record the result in `docs/release/records/R1-RC3.md` (Outstanding item 1), with the evidence folder's `SHA256SUMS` hash.
3. Destroy `C:\MimamsaDQ1Backup` and `C:\MimamsaDQ1Key`, and revert the VM.

DQ-1 qualifies deployment mechanics only. It is not legal validation, production signing or commissioning, and those remain owner gates.
