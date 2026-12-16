MIMAMSA OFFLINE DEPLOYMENT BUNDLE (Windows x64)
===============================================

Read BUNDLE.json for this bundle's release, kind (full or update), signing class and qualification state.

IF BUNDLE.json SAYS "class": "DEVELOPMENT":
  This bundle is DEVELOPMENT-SIGNED. Use it only for development, test and demonstration installations.
  It is not an operational release:
    - production signing, deployment qualification and operational commissioning are still outstanding;
    - a production site refuses its development signature.

What you need
  - A Windows 10 or 11 x64 computer.
  - An Administrator account.
  - About 4 GiB of free memory, and the free disk space reported by the prerequisite check.
  No internet connection is needed or used.

Steps (in an elevated Command Prompt or PowerShell, from this folder)
  1. Setup.cmd -Step Verify
     Checks every file against SHA256SUMS. This step reads the whole bundle.
  2. Setup.cmd -Step Prerequisites
     Read-only report of what is installed and what is missing.
  3. Setup.cmd
     Guided installation. It asks before changing anything. A development-signed bundle also needs
     -AcceptDevelopmentBuild.
  The full guide is docs\INSTALLATION_GUIDE.md.

Maintenance
  Setup.cmd -Step Status
  Setup.cmd -Step Backup -AcceptDevelopmentBuild
  Setup.cmd -Step VerifyBackup -BackupPath <dir>
  Setup.cmd -Step Restore -BackupPath <dir> -AcceptDevelopmentBuild
  Setup.cmd -Step Rollback -ToGeneration <id> -AcceptDevelopmentBuild
  Setup.cmd -Step ApplyUpdate -AcceptDevelopmentBuild        (update bundles only)

The bundle contains no private keys, passwords, protected evaluation material or restricted content.
