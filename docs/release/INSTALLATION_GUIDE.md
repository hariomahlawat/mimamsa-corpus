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

If the owner gave you an installation sheet, do its checks first, before you start Setup, and pass the sheet with `-InstallSheet`
(`docs/release/INSTALLATION_SHEET.md`; use the paper copy, not the media).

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
   restricted-material register; then records it in the activation journal. The site uses the signed exclusion channel.
   LoadCorpus therefore needs `-ExclusionMedia <folder>`: the register authority's initial exclusion media. These are a
   `TRUST_LIST.json` holding the authority's public `register` key, and the signed initial update `u.json` with `u.sig`.
   **This bundle does not carry them.** They come from the register authority (operator runbook §4).
   **If the release was evaluated with the Manual of Military Law**, Setup stops here with `MANUAL_STORE_NEEDED` unless the
   Manual was handed over. The Manual is private text and is never in a bundle. You receive it as a separate folder with
   `manual_reader.json` and the three files it names. Give the folder with `-ManualStore <folder>` in the guided run, or with
   `-Step Install` or `-Step LoadCorpus`. Setup checks the files against `manual_reader.json`, copies those four files only to
   `<DataRoot>\manual`, and lets only Administrators and the web service read them. Keep the folder you were given: **a backup
   does not contain the Manual**.
6. Runs **CreateAdmin**: asks for the first Admin user name and password. The password is entered at a hidden prompt
   and is never stored by setup or written to a log.
7. Runs **StartService** and **Status**.

Open `http://127.0.0.1:8080/` on that computer. Change the port with `-Port`. The service listens on this computer
only; serving other computers is a later qualification step.

Each step can also be run on its own, for example `Setup.cmd -Step LoadCorpus -AcceptDevelopmentBuild`. Add `-WhatIf`
to see what a step would do without doing it.

Setup records `-InstallRoot`, `-DataRoot` and `-Port` at Install in `%ProgramData%\Mimamsa\setup-settings.json`, and later
steps reuse them; a different value on a later step is refused. A step that uses the bundle's contents (LoadCorpus,
Restore) runs only on the installation made from this same bundle, and Install refuses an installation made from
another bundle (use that bundle's update instead). A bundle whose status is not `COMPLETE` is refused by every step that
changes the computer. If LoadCorpus is interrupted, run it again: an already imported generation is not imported again.

## 5. Backup and restore

```
Setup.cmd -Step Backup -AcceptDevelopmentBuild [-BackupPath D:\MimamsaBackups\2026-12-20]
Setup.cmd -Step VerifyBackup -BackupPath <dir>
Setup.cmd -Step Restore -BackupPath <dir> -AcceptDevelopmentBuild
```

The backup is encrypted with `<DataRoot>\config\secrets\backup.key`:
- **Keep a copy of the key apart from the backups.** A backup cannot be restored without it, and a reinstall writes a
  new key.

Restore rebuilds a damaged or lost installation. It needs a **clean** installation and refuses any other
(`TARGET_NOT_CLEAN`):
1. Remove the old installation (section 8), and delete its data folders and the `mimamsa` database.
2. Run `Setup.cmd -Step Install -AcceptDevelopmentBuild` from the same bundle, with `-ManualStore <folder>` if the site had the Manual. Do not run LoadCorpus.
3. Run `Setup.cmd -Step Restore -BackupPath <dir> -BackupKey <saved backup.key> -AcceptDevelopmentBuild [-CorpusMedia <release folder>,...]`.

Restore verifies the backup and restores the site data and database. It then re-imports and stages the corpus
generation that was serving, from this bundle (or from the release folders given with `-CorpusMedia`), and recovers the
activation journal until it is OPEN (operator runbook §6). Other retained generations become rollback targets only
when their release media are supplied. Start the service with `-Step StartService` and check `-Step Status`. A DELTA generation is re-imported after its FULL base, so the base's release folder must be supplied too (`-CorpusMedia` or `-BaseCorpusMedia`). Once the data are restored, Restore records its progress (`config\restore-pending.json`). If a later part stops, for example because release media are missing, supply what is needed and run the same command again. It resumes without restoring again, and the record is removed once the site is OPEN.

## 6. Updates and rollback

> **R1-RC3 limitation.** The RC-3 web service admits only its own identity on the activation pipe. So on a service
> installation, Setup refuses a corpus update or a rollback (`GENERATION_CHANGE_UNAVAILABLE`) before changing anything
> (R1.1 item 5.6). Application-only updates are not affected. To restore a site, use Restore, which needs no pipe.

An **update bundle** names the installed bundle it applies to; setup refuses it on any other installation. To apply
one:
1. Take a backup and keep its key.
2. Run `Setup.cmd -Step ApplyUpdate -AcceptDevelopmentBuild`. If the update's corpus is a DELTA, add `-BaseCorpusMedia <folder of the FULL release it is based on>`. Setup refuses, before importing anything, without it. ApplyUpdate installs changed system runtimes before the application, upgrading .NET, ASP.NET Core and VC++ in place; PostgreSQL is never re-run over an existing cluster. Restricted-material registers are archived by hash in `config\registers`. The web always starts with the register pinned by the active generation, and an activation or rollback puts the target's register in place.

Setup records the update as pending in `INSTALLED_BUNDLE.json` with each component it completes. If the update stops
part-way, `-Step Status` reports it, and running `-Step ApplyUpdate` again with the same bundle resumes it; a different
update is refused until it is finished. A failed application update puts the previous binaries back and restarts the
service on them. A corpus generation already activated by an interrupted run is not activated again.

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

If activation is refused with `RESTART_REQUIRED` or `PARTICIPANT_NOT_PREPARED`, setup restarts the web service and
repeats the change once (runbook §2 and §3). A damaged installation is rebuilt from the backup as in section 5.

**Database role of the web service.** Setup creates the web's tables as the database owner (`Mimamsa.Web
--ensure-schema`) each time it starts the service (`-Step StartService`) and at every application update; Install leaves the database empty, so a fresh installation remains a clean restore target. The web service itself connects as the restricted
`mimamsa_web` role, which has data access but cannot create or alter tables. It refreshes graph statistics through the
PostgreSQL 17+ `MAINTAIN` privilege on the graph tables. (The R1-RC3 application connected as the owner; improvement
register 5.5.)

## 7. Where things are

| Path | Contents |
| --- | --- |
| `C:\Program Files\Mimamsa\application` | Web and activation binaries, the local AI model, the search model (`meaning`), the private Python runtime, the importer source and the setup tools |
| `<DataRoot>\site`, `text_store`, `search_index`, `vectors` | Corpus generations and their indexes. They are written by the activation identity, except `text_store\web` and `search_index\web`, which the web service builds on the first start of a generation |
| `<DataRoot>\manual` | The Manual of Military Law, if it was handed over. Private: readable by Administrators and the web service only |
| `<DataRoot>\config` | `install.json`, `INSTALLED_BUNDLE.json`, the restricted-material register, the corpus trust list and `secrets\` |
| Service registry key `MimamsaWeb` | The web service's settings, including its database connection. Readable by SYSTEM and Administrators only |
| `<DataRoot>\setup-log\setup-runs.jsonl` | One line per setup step. It contains no passwords and no document text |
| `<DataRoot>\logs\install-evidence` | Service configuration, ACL and firewall evidence from the installer |

## 8. Removing an installation

Run `app\installer\Uninstall-MimamsaDev.ps1 -Config <DataRoot>\config\install.json` from the bundle, as Administrator. It removes the services, the firewall rule and the web and activation binaries. It does
not delete data folders or the database, **nor the private Manual in `<DataRoot>\manual`**. To remove the Manual, delete that folder as
Administrator (and `<DataRoot>\manual.incoming`, if an interrupted run left one). For the rest: delete them yourself, after a final backup, if they are no longer needed.
Delete `%ProgramData%\Mimamsa\setup-settings.json` as well before installing to another folder or port.
