# DQ-1: deployment qualification on an isolated Windows host

**The package for the trial of January 2027 is `R11-TRIAL-1`.** The copy of this plan inside the package is older and still shows the
RC-3 command: on the day, use this one.

DQ-1 is also the outstanding deployment qualification for R1-RC3 (acceptance record condition 2, register 5.1). The guided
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
| Package `R11-TRIAL-1`, 23,084 files, id `0cf6ac9ffc2b382fcb968554bbb3b8ffaafab442283d4fcc0aaede14e2fa4656` ([specification](bundles/r11-trial-1.json)) | `<EVIDENCE>\r11-trial-1\bundle` on the build computer. Any changed file means a new id and a new check |
| `answers-r11-trial-1.json`, 20 answers for phases Q and Y, sha256 `1ea2deb716a761cff26467d0a833e8a727f15aef72fcccc9d2a55d6ac53b7ec9` | `<EVIDENCE>\r11-trial-1\travels`. Not in the repository |
| The private Manual's folder, for `-ManualStore` | Handed over apart, on the owner's media. Never in the package, the evidence or the repository |
| The installation sheet, typed from the owner's paper copy | Made when the test media exist: it names the package and the trust list ([page](INSTALLATION_SHEET.md)) |
| Initial exclusion media (`TRUST_LIST.json`, `u.json`, `u.sig`) | **For this test only**, signed with a development key (owner, 24 December 2026; see "Test media"). Without the media, phases L, C, S, B, R and X are BLOCKED. |
| `Invoke-DQ1.ps1`, sha256 `6817a1ddfc175fef59ff5ee442642c2701bb8102726145cd853d6ac04204de45` with Windows line ends (as stored in Git: `8c00fd24…9901`) | `<EVIDENCE>\r11-trial-1\travels`, a copy of `tools/release/dq1/` |
| Empty removable volume | For the evidence |

## Before the day (planned for about 12 January 2027)
| What must exist | State | By |
| --- | --- | --- |
| The computer: freshly reset, no network, meeting "Host" above | The owner has said yes | 12 January |
| The package | `R11-TRIAL-1` is assembled and accepted for the installation test by the independent reviewer (AI), 27 December. Its library is a trial library with corrected texts that no person has checked: development installation only | Done |
| Test media | Prepared **unsigned** against this package, valid until 20 January. No key is made and nothing is signed: the tool needs two test keys and the owner's yes names one; the owner is asked. Then close to the test, so that they do not lie about | Shortly before the test |
| An empty removable drive for the media, another for the evidence | To be provided with the computer | 12 January |

**Checked here, before the day.** `tools/release/bundle_dependencies.py <package>` reads every program in the package, installs nothing and
names any native library that neither the package nor Windows has. RC-3, 25 December: 75 programs and libraries, 34 of them inside Python's archive and the packages, none missing. `R11-TRIAL-1`,
27 December: 85 programs and libraries, none missing. It does not look inside the PostgreSQL installer, nor at libraries loaded by name at run time. A name counts as carried wherever it lies in the package, even
where the asking program would not look, and 32 and 64 bit are not told apart. Only the trial shows those.

**Which package.** `R11-TRIAL-1`, because its program is what a pilot would run. RC-3 (`50ae6e06…`) stays the reserve: it tests the
installer, backup and restore, but the installation test must then be repeated for R1.1 before a pilot. A pilot's own package, with a
library of approved corrections, needs this trial again.

**Without the media** only H, V, P, I, A and F can run. L, C, S, B, R and X need them.

## Test media
The owner allowed a test-only key for the installation test alone. This is not a production key, a release or production signing.
1. The package's pinned register must have the SHA-256 in the request. The register in `R11-TRIAL-1` is the same as
   RC-3's (`fc7ea07e...`); checked by the tool against the package's library on 27 December. The bytes to sign are `u.json` `741e3895...`.
2. Run `exclusion_media.py prepare --holder DEVELOPMENT --issued-at 2026-12-16T00:00:00Z --valid-until <a date soon after the test>`
   with `--release <package>`. The tool refuses another register. Only the trust list differs from the RC-3 request.
3. Make two new random keys outside the repository: one signs the update, the other is the `trust_list` key. Sign, and complete with both public keys. The folder then holds `TEST_ONLY.txt`.
4. Check the media independently before use. After the test, destroy both keys and the media.

**What protects other sites from these media.** The code refuses them in production mode (`tests/test_exclusion_media.py`), but no
production site can be installed yet: Setup makes development sites only, and those accept them. Relabelling the key's holder and name
also gets past the refusal. So today the protection is step 4 and the `TEST_ONLY.txt` label, which the site does not read. See the
[proposal](R11_PRODUCTION_INSTALL_MODE_PROPOSAL.md).

## Run
```
powershell -ExecutionPolicy Bypass -File D:\Invoke-DQ1.ps1 -Bundle D:\R11-TRIAL-1 -ExclusionMedia D:\exclusion-media `
    -InstallSheet C:\sheet.txt -ManualStore D:\manual -Answers D:\answers-r11-trial-1.json `
    -Evidence E:\dq1-evidence -ConfirmIsolatedHost -AcceptDevelopmentBuild -IncludeRestore
```
The bundle id that phase V reports must be the one in the table above. For RC-3 leave out `-InstallSheet`, `-ManualStore` and `-Answers`.
The sheet for `-InstallSheet` is typed from the owner's paper copy ([page](INSTALLATION_SHEET.md)). Do the page's own checks first.
`R11-TRIAL-1` was evaluated with the Manual, so it needs `-ManualStore <folder>`: that folder is handed over apart from the bundle, and without it phase L ends with `MANUAL_STORE_NEEDED`. Do not copy it into the evidence.

`-Answers` takes the file made on the build computer with `tools/release/dq1/record_answers.py` from the answers of the
**package's own program and library**. It holds the questions, hashes and the places shown, not the words. A package with another program or library needs a new file. It travels with the package, not in the repository.
A different processor can give the search by meaning slightly different numbers. If phase Q then differs, that is a result to examine, not to excuse.

CreateAdmin asks for a user name and a hidden password. Use throwaway values.

The run takes about 1–2 hours, mostly the corpus load and the restore.

## Phases and pass criteria
| Id | Phase | Passes when |
| --- | --- | --- |
| H | Host facts | Build 19041 or later. The VC++ v14 x64 runtime, .NET and ASP.NET Core runtimes and the bundle id are recorded in `host.json`. |
| V | Bundle verification | `Bundle verified`, with the expected bundle id. |
| P | Prerequisites | `InstallPrerequisites` exits 0. Its report shows the runtimes and PostgreSQL 18. |
| K | Installation sheet | With `-InstallSheet`: Setup refuses a sheet that names another bundle and one that names another exclusion trust list, each for exactly that reason, and installs nothing. Without a sheet: NOT_RUN (RC-3 has none; an R1.1 package needs it). |
| I | Install | Exits 0. The services `MimamsaWeb` and `MimamsaActivation` exist. |
| A | Service identities, ACLs, firewall | The bundle's `Test-MimamsaDevInstall.ps1` passes: virtual accounts, the ACL probe matrix, the single inbound rule, and reinstall and uninstall both keeping data. Services are then restored. |
| F | Filled-volume preflight | The bundle's `Test-FilledVolumePreflight.ps1` refuses on a filled 128 MB VHDX and accepts once space is freed. |
| L | Corpus load | `LoadCorpus -ExclusionMedia` exits 0: signature, hashes and register pin checked, exclusion channel latched. |
| C | First Admin | Account created. |
| S | Service, health, restart | `/health` returns 200 before and after a service restart. The web working set is recorded. |
| N | No network use | The script asks for the account of phase C, signs in, and for a minute searches, opens a page and puts a question. All that time the Mimamsa processes and PostgreSQL hold no connection beyond this computer. **Not seen:** a name lookup, which a Windows service makes for the program; and a connection shorter than about a third of a second. |
| Q | Same answers | With `-Answers`: the installed product is asked the 20 recorded questions and gives the same answers as on the build computer: the whole reply, with its notices and restriction marks, apart from its id, its times and the reference of its evidence pack, which are new each time. A file with fewer than 20 different questions is refused. Program files and library must be the recorded ones. Any difference is a FAIL and is listed in `answers-Q.json` (document, page, position and hashes, never the words). Without the file: NOT_RUN, and an R1.1 package is then not qualified. |
| B | Backup | `Backup` and `VerifyBackup` exit 0. The key is copied to `C:\MimamsaDQ1Key`, never to the evidence. |
| R | Rollback | RC-3: **EXPECTED_REFUSAL** (`GENERATION_CHANGE_UNAVAILABLE`, register 5.6). A bundle carrying 5.6 must PASS. |
| X | Restore (`-IncludeRestore`) | Uninstall, data root deleted, Install, `Restore -BackupKey` exits 0, `/health` 200. |
| Y | Same answers after the restore (`-IncludeRestore`) | As Q, asked of the restored installation with the account that came back with the backup. |

`QUALIFIED` means every phase passed, or ended as an expected refusal. A phase that was not run is named in the summary; an R1.1 package
is `NOT QUALIFIED` unless phases K and Q (and Y, with the restore) passed; the script tells such a package by its Setup, which reads sheets. A FAIL or BLOCKED phase means `NOT QUALIFIED`.

## Afterwards
1. Bring back the evidence folder: `DQ1_RESULT.json`, `host.json`, the transcript, per-step logs, the installer evidence, site logs and `SHA256SUMS`.
2. Record the result in the [readiness register](RESEARCH_EDITION_READINESS.md) (for RC-3 in `docs/release/records/R1-RC3.md`, Outstanding item 1), with the evidence folder's `SHA256SUMS` hash.
3. Destroy `C:\MimamsaDQ1Backup` and `C:\MimamsaDQ1Key`, and revert the VM.

DQ-1 qualifies deployment mechanics only. It is not legal validation, production signing or commissioning, and those remain owner gates.
