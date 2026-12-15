# Mimamsa offline distribution standard (v1, 15 Dec 2026)

Every substantive Mimamsa release ships as **one self-contained Windows x64 deployment bundle**. The target computer
needs no internet access, GitHub, Hugging Face, development tools or online dependency restoration. Bundles are
assembled only from **artefacts that have already been accepted**, which are copied byte-for-byte. Assembly never
rebuilds anything.

## 1. Bundle kinds

| Kind | Purpose | Contents |
| --- | --- | --- |
| **Full** (`full`) | Fresh installation, or a complete reinstall | Every component in §2 |
| **Update** (`update`) | Moving an existing installation from exactly one previous bundle to this one | Only the components whose identity changed, plus the setup tools, documents and manifests. Bound to the previous bundle by the `applies_to` field of `BUNDLE.json` (§3). The setup refuses to apply an update to any other installation |

Corpus updates may themselves be MKR-1 delta releases (`base.mode` DELTA in `KNOWLEDGE_RELEASE.json`), activated by
`Mimamsa.Activation`. The bundle layer never rewrites them.

## 2. Layout

```
Mimamsa-<release>-win-x64-<kind>/
  README-FIRST.txt         what the bundle is, its signing class, and how to start
  Setup.cmd                starts the guided setup (Windows PowerShell 5.1 or PowerShell 7)
  BUNDLE.json              identity, kind, components and their identities, signing class, restrictions, prerequisites
  SHA256SUMS               every other file in the bundle
  setup/                   guided setup and maintenance utilities (§4)
  app/                     the accepted application package, byte-identical, with its own SHA256SUMS. It includes the
                           local AI model (model/), the installer scripts and the operator runbook
  corpus/release/          the signed corpus release, byte-identical, with SHA256SUMS and SHA256SUMS.sig
  corpus/trust/            the PUBLIC trust list that verifies that signature (never a private key)
  prerequisites/           redistributable installers, as published by their vendors, and PREREQUISITES.json
  docs/                    installation guide, operator runbook, release notes, acceptance and media records
  licences/                THIRD_PARTY_NOTICES.md, MEDIA_INVENTORY.json and the companion SHA256SUMS
```

## 3. `BUNDLE.json` (format `mimamsa-offline-bundle/1`)

The file holds:
- the bundle identity: `bundle_id`, `kind` and `release`;
- `components[]`, one entry per component, each with:
  - `name` and `path`;
  - its **own** identity, for example the package `SHA256SUMS` hash, the corpus release id and its `SHA256SUMS` hash,
    or a prerequisite's file hash;
  - `files` and `bytes`;
- `applies_to`, for update bundles only: the `bundle_id` and component identities of the previous bundle;
- `signing`:
  - `class`: `DEVELOPMENT` or `PRODUCTION`;
  - the corpus signature's key id;
  - Authenticode status;
  - `restrictions`;
- `prerequisites[]`, each with name, version, file, sha256, vendor, licence, source URL and retrieval date;
- `excluded`: what must never be in a bundle (§6), as checked at assembly;
- `qualification`: the deployment-qualification state, for example DQ-1 open.

The **bundle identity** is the SHA-256 of the bundle's `SHA256SUMS`.

## 4. Guided setup (`Setup.cmd` → `setup/Mimamsa-Setup.ps1`)

Every step can be run on its own, and every step that changes the system can first be shown with `-WhatIf`. The
steps are:

| Step | What it does | Changes the system |
| --- | --- | --- |
| `Verify` | Checks every file against `SHA256SUMS`, then each component against its own manifest | No |
| `Prerequisites` | Reports Windows x64, Administrator rights, the .NET 10 and ASP.NET Core x64 runtimes, the Visual C++ v14 x64 runtime, PostgreSQL 18, free disk space and memory | No |
| `InstallPrerequisites` | Runs only the bundled installers that are missing, after checking their hashes again | Yes |
| `Install` | Fresh installation using the package's installer (layout, services, ACLs, firewall) | Yes |
| `LoadCorpus` | Stages and activates the bundled corpus release with `Mimamsa.Activation` | Yes |
| `CreateAdmin` | Creates the first Admin account. The password is entered at a hidden prompt and passed through an environment variable for one process only; it is never written to disk or a log | Yes |
| `Backup`, `VerifyBackup`, `Restore` | Encrypted site backup and restore (`Mimamsa.Activation backup`, `verify-backup`, `restore`) | `Backup` writes the backup; `Restore` yes |
| `Rollback` | Returns the corpus to the previous generation, following the restart, roll back, restart order of runbook §3 | Yes |
| `ApplyUpdate` | For an update bundle: confirms `applies_to` matches the installed bundle, then applies the changed components | Yes |
| `Status` | Reports the installation record, the activation status and the installed bundle identity | No |

Each run appends a record to `<data>\setup-log\setup-runs.jsonl`. These records never contain secrets or document text.

**Signing class gates.** A `DEVELOPMENT` bundle installs only as a development or test installation. Every step that
changes the system needs `-AcceptDevelopmentBuild`, and the setup states each time that the result is not an
operational installation. A `PRODUCTION` bundle needs the production trust list and an Authenticode-signed package;
neither exists yet.

## 5. Assembly (`tools/release/offline_bundle.py`)

```
python -I tools/release/offline_bundle.py assemble --spec <spec.json> --out <controlled storage>\<bundle dir>
python -I tools/release/offline_bundle.py verify   --bundle <bundle dir>
```

The spec (`docs/release/bundles/<release>.json`) names:
- each input folder;
- the identity each input **must** have;
- the bundle kind, and for an update, the base `BUNDLE.json`.

`assemble`:
1. Verifies every input against its own manifest, **before and after** copying.
2. Copies the inputs byte-for-byte into a new staging folder on the same volume.
3. Runs the exclusion scan (§6).
4. Writes `BUNDLE.json` and `SHA256SUMS`, then renames the staging folder to the final name.
5. **Refuses** if:
   - any input does not match its pinned identity;
   - any prerequisite is missing, unless `--allow-incomplete` is given, in which case the bundle is labelled
     `INCOMPLETE` and must not be issued;
   - the output folder is inside an input, or already exists.

## 6. Never in a bundle

The assembly scan refuses to continue if it finds any of the following:
- a private key, or a file whose name or content marks it as one (`*.key`, `*private*`, PEM `PRIVATE KEY` blocks);
- credentials, password files (`*.pw`) or `.env` files;
- protected evaluation material;
- the private MIML store, or any restricted-register content;
- database dumps or site data.

The corpus release has already passed the release-build disclosure gate (gate 5). The bundle scan is an additional
check, not a replacement for that gate.

## 7. Storage, signing and release control

- Complete deployment media are kept in **controlled storage**: a local folder outside every Git working tree and
  outside Hugging Face. The owner decides any copy to other media.
- **Public upload, production signing, Authenticode signing and operational commissioning each need the owner's
  authorisation.**
- Bundles are never committed to Git. Each issued bundle is identified by its `bundle_id` in a release record
  (`docs/release/records/`).

## 8. Workflow for each release

1. The release candidate is accepted. Its identities are frozen: application tag, package `SHA256SUMS`, corpus
   release id and `SHA256SUMS`, and the media companions.
2. Prerequisites are refreshed only when a component requires it. Each new installer is downloaded on a connected
   machine **with the owner's approval**, from the vendor's official source; its hash is recorded in
   `prerequisites/PREREQUISITES.json` and reused unchanged after that.
3. Write the bundle spec `docs/release/bundles/<release>.json`: kind `full`, and `update` where an earlier bundle is
   installed.
4. Run `assemble`, then `verify`, then `verify` again from a copy on the transfer medium.
5. Add the release record (`docs/release/records/<release>.md`) with the `bundle_id`, component identities and
   qualification state, through a pull request.
6. Deployment qualification (DQ-1) runs on an isolated target from the bundle **only**. Its result is added to the
   release record.
7. Signing and commissioning follow only after the owner authorises them.
