# R1-RC3 offline deployment bundle: release record

| Item | Value |
| --- | --- |
| Bundle | `Mimamsa-R1-RC3-win-x64-full` (kind `full`, format `mimamsa-offline-bundle/1`) |
| Bundle id (sha256 of `SHA256SUMS`) | `50ae6e061080c80c6b903c3e8f7312cad57f72dccd5071fc06bd801d0de78197` |
| Status | **COMPLETE**. Assembly history: `8bb8fb1d…` lacked the prerequisites (superseded, removed); `c5eaaaf5…` carried the setup tools before review, `f87423c7…` the install guide before the web-role note, `610504dc…` the setup before the Codex re-review fixes (`9fa71236`), `90181063…` the setup at `9fa71236` before review rounds 2–12, and `6e0ed895…` the setup at `28f4f3b5` before the payload-space preflight (#114). Each was superseded and removed once its replacement was verified. All COMPLETE assemblies carry identical accepted component identities; only `setup/` and `docs/` differ |
| Signing class | **DEVELOPMENT**. The corpus is signed with development key `dev-7e6941db…`, which production sites refuse. The application has no Authenticode signature. Production signing is on HOLD |
| Qualification | DQ-1 is OPEN: the isolated-host service installation rehearsal is deferred. RC-3 acceptance conditions 2–4 are open |
| Storage | Controlled local storage, `<DIST>\bundles\` (outside every Git tree and outside Hugging Face). Public upload needs owner authorisation |
| Assembled | 15 Dec 2026 from `docs/release/bundles/r1-rc3.json` from a clean checkout of `ce8ac70c` (release/r1 after #114; Codex cleared it on #113). Compared with `6e0ed895…`, setup differs (the preflight); the root files and docs differ only in line endings (CRLF from the checkout, LF in the earlier working copy; see R1.1 register 5.7). 22,781 files, 4.0 GB. Nothing was rebuilt |

## Components (each verified against its pinned identity before and after copying)

| Component | Bundle path | Identity | Source |
| --- | --- | --- | --- |
| application | `app/` | package `SHA256SUMS` `410dd38d…8531178` (339 files) | `pkg-13767a33`, tag `r1-rc3-app` → `13767a33`, unchanged |
| corpus | `corpus/release/` | `SHA256SUMS` `8272975e…c2c9da` (22,048 entries) plus `SHA256SUMS.sig` `461db7d2…` | Signed S8 bundle of generation `R16-mkr2g-0be2b74d-20261215-21b41146` (tag `r1-rc3-corpus` → `31f96492`), unchanged |
| corpus-trust | `corpus/trust/trust_list.json` | `abcb0a1c…` | Development **public** trust list (one public key; no private key) |
| importer | `importer/` | `44338b41…` (commit `13767a33` plus path object ids) | `git archive` of `app/importer/mimamsa_importer`, `app/contract` and `config/restricted_material.json` at `r1-rc3-app`. The register's sha256 `fc7ea07e…` equals the pin in the corpus `RELEASE.json` |
| licences | `licences/` | companion `SHA256SUMS` `36684a52…` | `MEDIA_INVENTORY.json` `f6b17049…` and `THIRD_PARTY_NOTICES.md` `77ee5443…`, as accepted by Codex at `ccbe356c` |
| docs, setup, bundle-root | `docs/`, `setup/`, `Setup.cmd`, `README-FIRST.txt` | per file in `SHA256SUMS` | This branch (`tools/release/offline_bundle/`, `docs/release/`), the RC-3 acceptance and media records, and the C16 offline install and restore runbook |
| prerequisites | `prerequisites/` | `PREREQUISITES.json` (identity `220a447a…`) | .NET and ASP.NET Core 10.0.16, VC++ x64 redistributable, PostgreSQL 18.7-1, Python 3.13.17 embeddable and 10 importer wheels. Retrieved 15 Dec 2026 with owner approval, from the official sources. Licences: `docs/PREREQUISITE_NOTICES.md` |

The exclusion scan (OFFLINE_DISTRIBUTION_STANDARD.md §6) found no private key, credential, password file, `.env`,
protected-evaluation path, token pattern or literal connection-string password. It streamed every file whatever its
size and every member of the Python runtime and wheel archives.

## Review

| Review | Scope | Result |
| --- | --- | --- |
| Focused review (Claude) | Orchestration, prerequisite verification, update binding, recovery, rollback | Fixed in `bbe8da16`: re-runs no longer nest or leave stale copies; updates record pending state and resume; a failed application update reverts its binaries; LoadCorpus resumes; rollback and activation wait for the web service and follow the runbook's single restart-and-repeat |
| Independent differential review (fresh reviewer, diff only; accepted RC-3 components out of scope) | Same, plus the exclusion scan and identities | 12 findings, fixed in `64d7489a`, `fc44829e` and `07165788`: Restore follows the SiteRestore contract (clean reinstall, `-BackupKey`, re-import, stage, recover to OPEN); installation binding and COMPLETE-only; persisted settings; web Modify on `text_store\web` and `search_index\web`; service registry key restricted; SCRAM verifier, so no password in SQL or server logs; streaming and archive scan with tightened patterns; `extra_files` in update identity; read-only staging cleanup |
| Codex (PR #105, at `bbe8da16`) | Diff | 3 × P1. Restore recovery and web cache folders: fixed in `64d7489a`. Web service on the owner role: kept for RC-3. It is the configuration every accepted journey qualifies, and the frozen application creates its tables at start, so it cannot run under the restricted role. Tracked as R1.1 register item 5.5 |
| Codex re-review (PR #105, at `44934815`) | Diff | 1 × P1: a reinstall left an existing owner role on its old password. Fixed in `9fa71236`, where an existing role takes the new password, as `db-setup` does for its roles. 1 × P2: an update assembled from read-only inputs could not drop unchanged components. Fixed in `9fa71236` with a regression test. The bundle was reassembled as `90181063…`; only `setup/` changed. |
| Codex review rounds 2–12 (PR #105, `1ab4f4d2` … `0eabf59e`) | Diff | Restore head and checkpoint, journal-init marker, DELTA base media, per-release registers, exclusion-channel bootstrap, backup sequence grants, BOM-free JSON, archived trust lists, prerequisites before the application. All fixed. Two need an application change or an owner action; both are listed under Outstanding (5.6; initial exclusion media). One finding (verify path normalisation) was shown incorrect with evidence |
| Codex (PR #105, at `28f4f3b5`) | Diff | **No major issues** |

## Verification performed

| Check | Result |
| --- | --- |
| Prerequisite provenance | .NET and ASP.NET Core: sha512 equals Microsoft's release metadata, and Authenticode is valid (CN=.NET). VC++: Authenticode valid (Microsoft Corporation), and the sha256 equals the hash in Microsoft's download path. PostgreSQL: Authenticode valid (EnterpriseDB Corporation). Python: sha256 equals python.org's published checksum. Every wheel: sha256 equals its PyPI digest |
| Bundled-Python corpus import | `setup/import_corpus.py` ran with the bundle's own Python 3.13.17 and wheels into a scratch site: `ok`, release `R16-mkr2g-…`, 5,138 documents, 5,138 derived texts and 30,964 candidates verified, 0 refusals, 409 s. This matches the accepted candidate site. The scratch site was then removed |
| Bundled-Python import after review | `import_corpus.py` changed only in its new-site test (it ignores the importer's own `.tmp-*` entries); the importer, Python and wheels are unchanged, so the result above stands |
| `offline_bundle.py verify` (`50ae6e06…`) | `ok: true`, 0 mismatches, 0 unlisted files, 0 component failures |
| `Setup.cmd -Step Verify` (`50ae6e06…`, also at the final path, the bundled PowerShell verifier) | PASS, same bundle id |
| `Setup.cmd -Step Prerequisites` and `Status` (`c5eaaaf5…`) | Ran read-only on the assembly host. All six bundled prerequisites are reported PRESENT |
| `Setup.cmd -Step Install` without elevation (`c5eaaaf5…`) | Refused, and nothing was created. Not repeated for the later assemblies (the elevation check runs before any other action and is unchanged) |
| Setup parse and units | Parses under PowerShell 7 and 5.1; `Replace-Dir` and the SCRAM verifier were exercised in isolation (the verifier against an independent Python implementation) |
| `tests/test_offline_bundle.py` | 21 passed |

**Not run on this machine** (owner instruction: no system changes; deployment qualification is deferred):
- InstallPrerequisites, Install, CreateAdmin, StartService, and LoadCorpus beyond the Python import;
- Backup, Restore, Rollback, ApplyUpdate.

These run for the first time under DQ-1 on an isolated host. The installer, `db-setup`, `stage`, `init`, activation,
backup and restore commands they call are covered by the S3-C and V3A journeys in CI, but the bundle's own orchestration
of them has not been executed.

## Outstanding

1. DQ-1: run the guided installation on an isolated host from this bundle only, and record the result here.
   Not yet run anywhere: InstallPrerequisites, Install, CreateAdmin, StartService, Backup, Restore, Rollback,
   ApplyUpdate, and the `stage` and `init` part of LoadCorpus.
2. Owner gates: production signing, Authenticode, operational commissioning and any public upload.
3. R1.1 register 5.5: the web service on its restricted database role.
4. Initial exclusion media. A new site needs the register authority's signed initial exclusion update and trust list
   (`-ExclusionMedia`). This bundle does not carry them, and none has been issued for RC-3. Issuing them is a register
   authority action, so it is an owner decision.
5. R1.1 register 5.6: generation changes (corpus updates and rollback) on a service installation need the web to
   admit the maintenance identity on its activation pipe. Until then Setup refuses them.
