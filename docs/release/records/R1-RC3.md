# R1-RC3 offline deployment bundle: release record

| Item | Value |
| --- | --- |
| Bundle | `Mimamsa-R1-RC3-win-x64-full` (kind `full`, format `mimamsa-offline-bundle/1`) |
| Bundle id (sha256 of `SHA256SUMS`) | `c5eaaaf5b57411bd8124419530aa5f2daba77ded58cc2e13b72b3ce12ad3c341` |
| Status | **COMPLETE**. The first assembly, `8bb8fb1d…`, lacked the prerequisites; it was superseded and removed |
| Signing class | **DEVELOPMENT**. The corpus is signed with development key `dev-7e6941db…`, which production sites refuse. The application has no Authenticode signature. Production signing is on HOLD |
| Qualification | DQ-1 is OPEN: the isolated-host service installation rehearsal is deferred. RC-3 acceptance conditions 2–4 are open |
| Storage | Controlled local storage, `<DIST>\bundles\` (outside every Git tree and outside Hugging Face). Public upload needs owner authorisation |
| Assembled | 15 Dec 2026 from `docs/release/bundles/r1-rc3.json`. 22,781 files, 4.0 GB. Nothing was rebuilt |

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
protected-evaluation path or token pattern.

## Verification performed

| Check | Result |
| --- | --- |
| Prerequisite provenance | .NET and ASP.NET Core: sha512 equals Microsoft's release metadata, and Authenticode is valid (CN=.NET). VC++: Authenticode valid (Microsoft Corporation), and the sha256 equals the hash in Microsoft's download path. PostgreSQL: Authenticode valid (EnterpriseDB Corporation). Python: sha256 equals python.org's published checksum. Every wheel: sha256 equals its PyPI digest |
| Bundled-Python corpus import | `setup/import_corpus.py` ran with the bundle's own Python 3.13.17 and wheels into a scratch site: `ok`, release `R16-mkr2g-…`, 5,138 documents, 5,138 derived texts and 30,964 candidates verified, 0 refusals, 409 s. This matches the accepted candidate site. The scratch site was then removed |
| `offline_bundle.py verify` | `ok: true`, 0 mismatches, 0 unlisted files, 0 component failures |
| `Setup.cmd -Step Verify` (the bundled PowerShell verifier) | PASS, same bundle id, in about 60 s |
| `Setup.cmd -Step Prerequisites` and `Status` | Ran read-only on the assembly host. All six bundled prerequisites are reported PRESENT |
| `Setup.cmd -Step Install` without elevation | Refused, and nothing was created |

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
