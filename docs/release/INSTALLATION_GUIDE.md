# Mimamsa offline installation guide (bundle format `mimamsa-offline-bundle/1`)

This guide is for the person installing Mimamsa from an offline deployment bundle. The bundle contains everything the
installation needs, and the target computer needs no internet connection. The guide is copied into every bundle as
`docs/INSTALLATION_GUIDE.md`.

> **Development-signed bundles.** If `BUNDLE.json` shows `"class": "DEVELOPMENT"`, the bundle may be installed only as
> a development, test or demonstration installation. Every step that changes the computer then needs
> `-AcceptDevelopmentBuild`. The bundle's deployment qualification is shown in `BUNDLE.json` under `qualification`;
> for example, DQ-1 is the isolated-host install rehearsal.

## 1. Before you start

| Need | Detail |
| --- | --- |
| Computer | Windows 10 (build 19041 or later) or Windows 11, 64-bit |
| Account | A local Administrator, used for the installation only. The services run under the virtual accounts `NT SERVICE\MimamsaWeb` and `NT SERVICE\MimamsaActivation` |
| Memory | About 4 GiB free while Mimamsa runs; the local AI model uses part of this |
| Disk | The prerequisite check states the amount, about three times the bundle size. The default data folder is `C:\MimamsaData`; use `-DataRoot` for another volume |
| PostgreSQL | Either install it from the bundle (`prerequisites/`) or use an existing PostgreSQL 18. You choose the `postgres` administrator password during that installation, and setup asks for it once. Setup never stores it |
| Clock | Correct to the minute: trust-list validity dates are checked |

## 2. Check the media

```
Setup.cmd -Step Verify
```

This checks every file against `SHA256SUMS`, then checks each component (application package and corpus release)
against its own manifest. It prints the **bundle id**, which is the SHA-256 of `SHA256SUMS`. Compare it with the id in
the release record you were given. **If they differ, or the check fails, stop.**

## 3. Check the prerequisites (read-only)

```
Setup.cmd -Step Prerequisites
```

The check reports:
- Windows x64 and Administrator rights;
- the .NET 10 and ASP.NET Core 10 runtimes and the Visual C++ v14 x64 runtime;
- PostgreSQL 18;
- free disk space and free memory.

It also lists each bundled installer. Anything missing can be installed from the bundle:

```
Setup.cmd -Step InstallPrerequisites -AcceptDevelopmentBuild
```

The PostgreSQL installer is interactive: you choose the `postgres` password and keep the default port 5432. The
Python runtime the corpus importer uses is private to Mimamsa: it is unpacked under the installation folder, and
nothing is installed system-wide.

## 4. Guided installation

```
Setup.cmd -AcceptDevelopmentBuild
```

The guided run:
1. Verifies the bundle and reports the prerequisites.
2. Asks you to type `INSTALL`.
3. Installs any missing prerequisites.
4. Runs the **Install** step:
   - lays out the folders after a measured disk check;
   - creates the two services under virtual accounts, sets their folder permissions and adds one firewall rule;
   - creates the database and its roles. Role passwords are generated and kept in `<DataRoot>\config\secrets`,
     which is readable by Administrators and the activation service only;
   - writes a site backup key.
5. Runs **LoadCorpus**: imports the signed corpus release, checking its signature, every file hash and the pinned
   restricted-material register; then records it in the activation journal.
6. Runs **CreateAdmin**: asks for the first Admin user name and password. The password is entered at a hidden prompt
   and is never stored by setup or written to a log.
7. Runs **StartService** and **Status**.

Open `http://127.0.0.1:8080/` on that computer. Change the port with `-Port`. The service listens on this computer
only; serving other computers is a later qualification step.

Each step can also be run on its own, for example `Setup.cmd -Step LoadCorpus -AcceptDevelopmentBuild`. Add `-WhatIf`
to see what a step would do without doing it.

## 5. Backup and restore

```
Setup.cmd -Step Backup -AcceptDevelopmentBuild [-BackupPath D:\MimamsaBackups\2026-12-20]
Setup.cmd -Step VerifyBackup -BackupPath <dir>
Setup.cmd -Step Restore -BackupPath <dir> -AcceptDevelopmentBuild
```

The backup is encrypted with `<DataRoot>\config\secrets\backup.key`:
- **Keep a copy of the key apart from the backups.** A backup cannot be restored without it.
- Restore stops the service, verifies the backup and restores the site and database. Afterwards, start the service
  again with `-Step StartService`.

## 6. Updates and rollback

An **update bundle** names the installed bundle it applies to; setup refuses it on any other installation. To apply
one:
1. Take a backup.
2. Run `Setup.cmd -Step ApplyUpdate -AcceptDevelopmentBuild`.

Setup replaces only the changed components. A new corpus release is staged, preflighted and activated through the
activation journal (operator runbook §2). The web service is restarted before and after the change, under the
Release 1 rule of one generation change per restart.

To return to the previous corpus generation:

```
Setup.cmd -Step Status
Setup.cmd -Step Rollback -ToGeneration <generation id> -AcceptDevelopmentBuild
```

Rollback follows the restart, rollback, restart order of operator runbook §3. If the rollback is refused, the current
generation keeps serving.

A failed application update is undone by `-Step Restore` from the backup taken before the update.

## 7. Where things are

| Path | Contents |
| --- | --- |
| `C:\Program Files\Mimamsa\application` | Web and activation binaries, the local AI model, the private Python runtime, the importer source and the setup tools |
| `<DataRoot>\site`, `text_store`, `search_index`, `vectors` | Corpus generations and their indexes. They are written by the activation identity only |
| `<DataRoot>\config` | `install.json`, `INSTALLED_BUNDLE.json`, the restricted-material register and `secrets\` |
| `<DataRoot>\setup-log\setup-runs.jsonl` | One line per setup step. It contains no passwords and no document text |
| `<DataRoot>\logs\install-evidence` | Service configuration, ACL and firewall evidence from the installer |

## 8. Removing an installation

Run `app\installer\Uninstall-MimamsaDev.ps1 -Config <DataRoot>\config\install.json` from the bundle, as Administrator. It removes the services, the firewall rule and the web and activation binaries. It does
not delete data folders or the database: delete them yourself, after a final backup, if they are no longer needed.
