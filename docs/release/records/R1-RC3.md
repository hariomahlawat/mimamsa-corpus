# R1-RC3 offline deployment bundle: release record

| Item | Value |
| --- | --- |
| Bundle | `Mimamsa-R1-RC3-win-x64-full` (kind `full`, format `mimamsa-offline-bundle/1`) |
| Bundle id (sha256 of `SHA256SUMS`) | `8bb8fb1d5fabcfc4b9402f1494f0d5851766fbdf50f133fba8db16941161ed41` |
| Status | **INCOMPLETE (do not issue)**: the six prerequisite installers have not been obtained (see below) |
| Signing class | **DEVELOPMENT**. The corpus is signed with development key `dev-7e6941db…`, which production sites refuse. The application has no Authenticode signature. Production signing is on HOLD |
| Qualification | DQ-1 is OPEN: the isolated-host service installation rehearsal is deferred. RC-3 acceptance conditions 2–4 are open |
| Storage | Controlled local storage, `<DIST>\bundles\` (outside every Git tree and outside Hugging Face). Public upload needs owner authorisation |
| Assembled | 15 Dec 2026 from `docs/release/bundles/r1-rc3.json`, in 374 s. 22,765 files, about 3.6 GB. Nothing was rebuilt |

## Components (each verified against its pinned identity before and after copying)

| Component | Bundle path | Identity | Source |
| --- | --- | --- | --- |
| application | `app/` | package `SHA256SUMS` `410dd38d…8531178` (339 files) | `pkg-13767a33`, tag `r1-rc3-app` → `13767a33`, unchanged |
| corpus | `corpus/release/` | `SHA256SUMS` `8272975e…c2c9da` (22,048 entries) plus `SHA256SUMS.sig` `461db7d2…` | Signed S8 bundle of generation `R16-mkr2g-0be2b74d-20261215-21b41146` (tag `r1-rc3-corpus` → `31f96492`), unchanged |
| corpus-trust | `corpus/trust/trust_list.json` | `abcb0a1c…` | Development **public** trust list (one public key; no private key) |
| importer | `importer/` | `44338b41…` (commit `13767a33` plus path object ids) | `git archive` of `app/importer/mimamsa_importer`, `app/contract` and `config/restricted_material.json` at `r1-rc3-app`. The register's sha256 `fc7ea07e…` equals the pin in the corpus `RELEASE.json` |
| licences | `licences/` | companion `SHA256SUMS` `36684a52…` | `MEDIA_INVENTORY.json` `f6b17049…` and `THIRD_PARTY_NOTICES.md` `77ee5443…`, as accepted by Codex at `ccbe356c` |
| docs, setup, bundle-root | `docs/`, `setup/`, `Setup.cmd`, `README-FIRST.txt` | per file in `SHA256SUMS` | This branch (`tools/release/offline_bundle/`, `docs/release/`), the RC-3 acceptance and media records, and the C16 offline install and restore runbook |
| prerequisites | `prerequisites/` | `PREREQUISITES.json` | **All six MISSING** |

The exclusion scan (OFFLINE_DISTRIBUTION_STANDARD.md §6) found no private key, credential, password file, `.env`,
protected-evaluation path or token pattern.

## Verification performed

| Check | Result |
| --- | --- |
| `offline_bundle.py verify` | `ok: true`, 0 mismatches, 0 unlisted files, 0 component failures |
| `Setup.cmd -Step Verify` (the bundled PowerShell verifier) | PASS, same bundle id, in about 60 s |
| `Setup.cmd -Step Prerequisites` and `Status` | Ran read-only on the assembly host |
| `Setup.cmd -Step Install` without elevation | Refused, and nothing was created |

**Not run on this machine** (owner instruction: no system changes; deployment qualification is deferred):
- InstallPrerequisites, Install, LoadCorpus, CreateAdmin, StartService;
- Backup, Restore, Rollback, ApplyUpdate.

These run for the first time under DQ-1 on an isolated host. The installer, `db-setup`, `stage`, `init`, activation,
backup and restore commands they call are covered by the S3-C and V3A journeys in CI, but the bundle's own orchestration
of them has not been executed.

## Outstanding before this bundle can be COMPLETE

1. **Six prerequisite installers.** Obtain them with owner approval, from the vendors' official sources:
   - the .NET 10 runtime and the ASP.NET Core 10 runtime, win-x64;
   - the VC++ v14 x64 redistributable;
   - PostgreSQL 18 for Windows x64;
   - Python 3.13 embeddable amd64;
   - the importer wheels for cp313 win_amd64: `cryptography`, `cffi`, `pycparser`, `rpds-py`, `pypdfium2`, plus
     `jsonschema`, `jsonschema-specifications`, `referencing`, `attrs` and `typing_extensions`, from the local
     wheelhouse.

   Record each one's sha256 in `<DIST>\prerequisites\PREREQUISITES.json`, add their licences to the
   third-party notices, then re-assemble and re-verify. The application and corpus components are unchanged by this.
2. DQ-1: run the guided installation on an isolated host from the bundle only, and record the result here.
3. Owner gates: production signing, Authenticode, operational commissioning and any public upload.
