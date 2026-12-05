# C16 Tranche B Stage 3, stream S3-C: offline installation, activation, rollback, retention, encrypted backup and restore

**DEVELOPMENT / TEST-DATA ONLY.** Every result here comes from development keys, fixture releases and test data on
CI runners, disposable `c16s3c_*` databases and roles, and temporary directories. Acceptance level is **FIXTURE** (SG-5).
Nothing here is a production activation, an operational migration or a change to trust or AUTH-LEDGER, and nothing
was written to HF. The local host ran only bounded unit and database tests; the system-level installation ran on CI only.

Branch `claude/c16-s3c-install`, cut from `claude/c16-cp1` at `4ba059fa`. Draft PR #88.
Final head and CI run ids: section 6.

## 1. What was built

The core library is `app/b1/src/Mimamsa.Core/Install/`. The commands are served by the activation tool
`Mimamsa.Activation`.

| Piece | File | What it does |
| --- | --- | --- |
| Path negatives (carried from CP-1 §7) | `PathSafety.cs` | Refuses: reserved device names (CON, NUL, COM0-9, LPT0-9, superscript digits, CONIN$, CONOUT$, CLOCK$; with or without an extension); trailing dot or space; alternate data streams; the 8.3 short-name shape, and a real 8.3 alias of an existing path (`GetLongPathName`); case collisions (NFC-folded, including file-versus-directory); symlinks, junctions and reparse points (reported, never followed); device and UNC paths; traversal; nested or equal roots. Applied to installation roots, release trees (`release-check`, and before `stage`) and backup archive entries. |
| Four-release layout (WD-6) | `InstallConfig.cs` | `application`, `knowledge`, `intelligence` and `site_data` roots, all configurable. Store roots must lie outside the application root and outside each other. Headroom, minimum free space and `keep_previous` (default 2, WD-13) are configurable. Production mode is refused. Install is idempotent and never deletes; each install run appends a record. The directories B06/B01 fix under the site root are recorded as not yet relocatable. |
| Measured disk preflight (D5) | `InstallPreflight.cs` | Per volume: measured payload bytes × (1 + headroom) + minimum free space, compared with the measured free space. It refuses on failure and keeps a record with the measured values. There is no fixed allocation. |
| Database setup with B03 2.1 hardening | `SiteDatabaseSetup.cs` | Creates roles `<p>web`, `<p>backup` and `<p>kr_loader` (NOSUPERUSER, NOCREATEROLE, NOCREATEDB, NOREPLICATION, NOBYPASSRLS, NOINHERIT; no memberships). Revokes CREATE on schema public, and TEMPORARY, CREATE and CONNECT on the database, from PUBLIC; revokes ALL on `site` and `knowledge`. Then grants explicitly, re-asserting on every run. Includes a probe matrix (§3). |
| I-3 migration gate (SG-2) | `SiteDatabaseSetup.cs` | Runs B03's copy-and-verify migration **only on an installer-marked CLONE**: forward, verify that the old schema is unchanged, ROLLBACK, verify, forward again. Destructive plans or SQL, non-clones and non-disposable database names are refused before any database work. |
| Production `stage` command | `InstallCli.cs` | Runs the release-path negatives, then `GenerationStaging.VerifyAndStageAsync` with the restricted loader's credentials (from the environment, never on argv). |
| Encrypted backup (WD-10) | `BackupCrypto.cs`, `SiteBackup.cs` | See below. |
| Restore (arch §10) | `SiteRestore.cs` | See below. |
| Windows service job | `Mimamsa.Activation/ServiceJob.cs` | Runs one bounded job **as a Windows service under its virtual account**. Used for the ACL probe matrix and for running the activation tool as its own identity. |
| Development installer | `app/installer/windows/*.ps1` | See below. |
| Filled-volume preflight | `Test-FilledVolumePreflight.ps1` (diskpart VHDX), `app/installer/linux/test-filled-volume.sh` (tmpfs) | Refused while full, accepted once space is freed, with the measured values in the record. |
| Real restore test | `app/b1/build/c16_s3c_restore.py` + `S3cRestoreJourneyTests` | §2 |
| CI | `.github/workflows/c16-s3c-install.yml` | Jobs `s3c-linux` and `s3c-windows` |

**Encrypted backup.**
- Encryption uses AES-256-GCM, HKDF-SHA256 and SHA-256 from `System.Security.Cryptography` (CNG / OpenSSL), arranged in the standard STREAM construction. The construction is a u64 counter plus a final-flag nonce, with the header hash bound in as associated data.
- No cryptographic primitive is hand-written.
- The `site` part contains:
  - the `pg_dump` of the site schemas, run as the BACKUP role;
  - the vault, uploads and config (secrets excluded);
  - trust and SITE_CONFIG;
  - the append-only heads observed **before** the database dump.
- The **separate** append-only part contains the journal, activation log, ExclusionStore, latch, SITE_INIT and the reader's high-water mark. It is copied under the journal guard.
- Integrity: `SHA256SUMS`, then a verification pass after every copy to media. Knowledge is never backed up.

**Restore.**
- Every part is authenticated and extracted into scratch **before** the target is touched. Only regular files are accepted, and `MANIFEST.json` must be last and exact.
- Each append-only store is taken from the newest valid candidate: the backup, newer offline copies, or the target's own. A target store is never overwritten by an older one, and the latest exclusions win.
- Refused cases:
  - stores older than the database dump, missing, diverged, or corrupt beyond a torn tail;
  - a database version mismatch;
  - pg_restore runs in one transaction from the site's own dump, with the target's pre-existing `public` entries dropped through a use-list.
- The vault is restored write-once and verified by sha256. Config conflicts are set aside, not overwritten.
- `ACTIVE` stays absent (it is a derived pointer) until `recover` derives it from the journal head. The site is left RECOVERING.

**Development installer.**
- `Install-MimamsaDev.ps1` creates services `MimamsaWeb` and `MimamsaActivation` under **virtual service accounts** (WD-5), with unrestricted service SIDs and recovery actions.
- Store roots are **owned by the activation identity**, inheritance is disabled, and the web identity gets read and execute only. The single exception is that the web identity may write `site\activation-state`, because the exclusion reader persists its high-water mark there (I-6).
- One inbound firewall rule: TCP 443.
- Evidence written: `icacls` output, `sc qc` output, the firewall rule list and the install record.
- `Uninstall-MimamsaDev.ps1` removes the services, binaries and firewall rule, and **keeps all site data**.
- `Test-MimamsaDevInstall.ps1` runs the acceptance checks (§3).

## 2. The real restore test (CI, Linux and Windows): passes end to end

The driver builds four development-signed releases with B02: G1 = `cp1-fixture`; G2, G3, G4 = the `cp1-slice` content under distinct release ids and sequences. The journey (83 checks per platform, all passing on head `bd2313dc`) then:

1. **Install site A.** Layout with the measured preflight over the four bundles; source database seeded; I-3 migration on a clone (with rollback); db-setup with the probe matrix.
2. **Import and stage.** Each release passes `release-check`, is imported by B01 (stage-only after G1) and staged with the production `stage` command (B03 loader, B04 text store and lexical index, reference outcome rule: ACTIVE_DEGRADED). The loader has no CREATE on `kr_2_staging`.
3. **Activate, prune, roll back.** G2, G3, G4 activated through the activation CLI (`--knowledge-rows`) with the web process as the authenticated pipe participant. **Prune** removes only G1 (active plus two previous distinct). **Rollback** to G3, then a prune that removes nothing. Exclusion **E1** withdraws the admitted copy (by doc id).
4. **Back up.** Encrypted backup taken as the backup role, copied to media and verified.
5. **Continue after the backup.** Activate G4; exclusion **E2** withdraws the statute (by copy hash); a second backup to media whose append-only part is kept separately.
6. **Destroy site A.** Web stopped, databases dropped, every root deleted.
7. **Fresh site B.** New roots, new database, new roles.
8. **Negative drills, all refused with site B untouched** (no tables, identical tree): wrong key `BACKUP_WRONG_KEY`; tampered `BACKUP_AUTH_FAILED`; truncated `BACKUP_TRUNCATED`; site part missing `BACKUP_PARTIAL`; append-only missing `APPENDONLY_MISSING`; newer site part with older append-only stores `APPENDONLY_OLDER_THAN_DATABASE`.
9. **Restore** the OLDER backup's site part plus the separately kept NEWER append-only stores:
   - journal and exclusions taken from the offline copy; **the journal head is followed (G4, not the backup's G3)**;
   - restored journal and exclusions byte-identical to the destroyed site's; site data identical to the backup by ordered dumps; uploads and config restored; probe matrix holds on B; the writer-lease epoch is raised above the restored journal's epochs;
   - `ACTIVE` stays absent and the site RECOVERING (nothing serves) until recovery.
10. **Rebuild the retained set from release media**: the journal head G4 plus the previous distinct releases G3, G2 (`retained_set`, keep_previous 2), each imported stage-only and staged. **Re-import after E1/E2 stages without `KR_ROWS_REDERIVE_MISMATCH`**; the withdrawn copies are materialised and marked `locally_excluded`, absent from `servable`; the default-mode loader leaves them out (fail-closed) while the release-as-shipped load includes them.
11. **Recover**: OPEN on G4, views on `kr_4`, publication rows reconciled from the journal (one per committed transaction), latest exclusion sequence applied, exclusion reader healthy.
12. **Serve and compare**: the restored site serves **exactly** what the destroyed site last served: 33 requests (document, text, sections, citation and permalink of two legacy documents, the statute and the admitted copy, the held and C16-only copies, and five searches) with identical status codes and normalised bodies. **E1 (doc id) and E2 (copy hash) are enforced** on document, text, sections, citation, permalink and search after the restore.
13. **Rollback after restore**: to the retained G3 (works; E1/E2 still content-free 404), a rollback to G1 (not retained) is refused, **re-importing the older G1 is refused `DOWNGRADE_OR_REPLAY`** (anti-replay, deliberately not weakened), and a rollback to the retained G2 works with E1/E2 still withheld.

**Blocker S3C-B01-B03-REIMPORT-AFTER-EXCLUSION: resolved** (coordinator decision, option 2). Site-local withdrawals and tombstones are a site-runtime layer, not an import decision:
- B01 materialises the release exactly as shipped (records, derivatives, candidates, vault) and only **marks** copies withdrawn by the site's current exclusion state: generation `locally_excluded` (and `c16.locally_excluded`), removed from `servable`. Never deleted.
- Unchanged and still import-time: C16 admission decisions (held, rejected, ineligible), receipts, I-5 legacy establishment, and restricted material (register, restricted tombstones), which still never enters the vault.
- B03 re-derivation reads the materialised release (`GenerationStore.Load(..., includeLocallyExcluded: true)` in `GenerationStaging`), so the knowledge and graph rows are a pure function of the signed release; nothing in B03 reads site exclusion state.
- Serving: under activation the web loads the release as shipped and the response boundary enforces the CURRENT exclusion state on every surface; default mode (no journal, no ExclusionStore boundary) loads without locally excluded copies, so an exclusion accepted before import is never served (fail-closed). The Python `servable()`/`cite()` paths keep applying the current state at serving time.
- **I-5/I7 interface (B01 §5a) flag:** a clarification, not a 2.0 change: withdrawals and tombstones are a site-runtime layer; the release verdict (`copies[].served`) is the signed release's, and site withdrawals appear as code `C16_LOCALLY_EXCLUDED_AT_SERVING`.

**Timings (ms; CI; fixture scale; no target is set):**

| Step | Linux | Windows |
| --- | --- | --- |
| install site A | 1703 | 3349 |
| backup | 117 | 147 |
| restore command | 451 | 1168 |
| re-import and stage of 3 releases, recover | 4027 | 2779 |
| restore total | 4479 | 3947 |

## 3. Probe matrices

**Database (`SiteDatabaseSetup.ProbeAsync`).** 50 rows on site A in the journey, all ok. They combine catalogue checks with real attempts as each role inside a rolled-back transaction:

- **Every role and PUBLIC:** no CREATE on `public`, no TEMPORARY, no CREATE on the database. PUBLIC also has no CONNECT.
- **Role attributes:** every role is NOSUPERUSER, NOCREATEROLE, NOCREATEDB, NOREPLICATION, NOBYPASSRLS and NOINHERIT, with no role memberships.
- **The `site` schema:**
  - the loader has no USAGE;
  - the web role has USAGE but no CREATE;
  - the backup role has no CREATE, can SELECT and cannot DELETE;
  - the web role can SELECT and cannot DROP;
  - PUBLIC has no USAGE.
- **The `knowledge` schema:** the loader has no USAGE; the web role has no CREATE and cannot replace a view.
- **The staging schema:** the loader has no CREATE on `kr_<n>_staging`.
- **Real attempts by every role (all refused):** CREATE TABLE in public, CREATE TEMP TABLE, CREATE FUNCTION and CREATE SCHEMA.
- **Role switching:** SET ROLE to every other role is refused.

**Windows ACLs (`Test-MimamsaDevInstall.ps1`, run as each virtual account).**
- Each job reports its token name and SID, which equal `NT SERVICE\<name>` and the service SID.
- The web identity's 38 probes, write and read for each of 19 targets, all matched the expected matrix:
  - **Write allowed:** `activation-state`, `uploads`, `logs`, `scratch\web`.
  - **Write denied:** `application`, `site`, `generations`, `vault`, `journal`, `exclusions`, `activation-log`, `models`, `text_store`, `search_index`, `vectors`, `import`, `config`, `backup`, `scratch`.
  - **Read denied:** `backup` and `scratch` only.
- The activation identity writes every store and site-data root except `application` and `uploads` (the web writes Admin uploads; the activation/backup identity only reads them), and runs `install-preflight` as itself.
- Store roots are owned by `NT SERVICE\MimamsaActivation`, with inheritance disabled and no Everyone, Users or Authenticated Users entries.
- The firewall has exactly one Mimamsa inbound rule (TCP 443).
- A reinstall keeps the sentinels in site data. Uninstall removes the services, binaries and rule, and keeps the sentinels.
- Results are in the `s3c-windows` CI artifact.

## 4. Test counts
## 4. Test counts

- **CI, `Mimamsa.Tests.Install`:** 72/72 on Linux and 72/72 on Windows (PathSafety 36, BackupCrypto 11, SiteBackupRestore 10, InstallLayout 6, InstalledRetention 6, SiteDatabaseInstall 2, journey 1).
- **Restore journey:** 83 checks per platform, all passing.
- **Importer (`app/importer/tests`, run in `app-ci` importer):** all pass, including the updated `test_withdrawn_c16_copy_is_not_served` and the new `test_withdrawn_copy_not_served_even_without_a_current_state`; the committed e2e fixture site is byte-identical (the new keys appear only when a site has withdrawn copies of the release).
- **Existing suites on CI:** b1 and b1-windows (full suite, including the new tests), cp1-slice and cp1-slice-windows, contract, kbuild, design-tokens: all pass.

## 5. Shared-file edits (minimal; please integrate)

| File | Stream | Change |
| --- | --- | --- |
| `app/importer/mimamsa_importer/c16.py` | B01 (S3-A also edits the importer) | `_restricted_exclusion` / `_locally_withdrawn` split; withdrawn/tombstoned copies MARKED (`locally_excluded`), no longer dropped; I-5 uses only restricted tombstones at import; `section["locally_excluded"]` only when non-empty |
| `app/importer/mimamsa_importer/importer.py` | B01 | `locally_excluded` items moved out of `servable` into `generation["locally_excluded"]` (only when non-empty) and still materialised |
| `app/importer/tests/test_c16_importer.py` | B01 | one test updated to the decided semantics, one fail-closed test added |
| `app/b1/src/Mimamsa.Core/Generation/GenerationStore.cs` | B1 core | `Load(..., includeLocallyExcluded = false)` (additive) |
| `app/b1/src/Mimamsa.Core/Activation/GenerationStaging.cs` | CP-1/B07 | both loads use `includeLocallyExcluded: true` |
| `app/b1/src/Mimamsa.Web/Program.cs` | web (S3-D edits it too) | one line: `includeLocallyExcluded` = `Mimamsa:Activation:Enabled` |
| `app/b1/src/Mimamsa.Core/Activation/ActivationCli.cs` | B06 | additive `--knowledge-rows`; journal-head fallback when `ACTIVE` is absent |
| `app/b1/src/Mimamsa.Core/Activation/WriterLease.cs` | B06 | additive `RaiseEpochFloor` (used by restore) |
| `app/b1/src/Mimamsa.Activation/Program.cs`, `.csproj` | B06/B07 | installer commands, `service-job`, ServiceController package |

No existing workflow, oracle or contract fixture was edited. The B01 branch commits `11c8e3c7` and `da0775b6` are not from this stream.

## 6. CI

**Final head `bd2313dc`: all green.**

| Workflow | Run | Jobs |
| --- | --- | --- |
| c16-s3c-install (new) | 47482574056 | s3c-linux, s3c-windows (unit tests, restore journey, publish, installer under virtual accounts, ACL probe matrix as each account, reinstall/uninstall, filled-volume preflight) |
| app-ci | 47482574087 | contract 3.11/3.12/3.13, importer, kbuild, design-tokens, b1, cp1-slice |
| app-windows-poc | 47482574011 | windows-services, b1-windows, cp1-slice-windows |

Earlier runs and the root-cause fixes they drove:

| Run | Failure | Fix |
| --- | --- | --- |
| 46104282119 | `runner` context in job env | moved to a step |
| 46104393359 | the stale drill read the destroyed site's backup root | late backup kept on media |
| 46104845947 | pg client/server major mismatch (`transaction_timeout`) | refused up front; Linux server postgres:18 |
| 46104845947 | `CREATE SCHEMA public` already exists | pg_restore use-list |
| 46105222591 | importer read a dangling `ACTIVE` | `ACTIVE` absent until recover |
| 46106150016 | B01xB03 re-derivation after exclusions | resolved by the decision above (`72537ec5`) |
| 46107341206 | PowerShell `$r` shadowed `$R` | renamed |
| 46108103488 | acceptance expected the activation identity to write uploads | expectation fixed |
| 46110584495 | legacy permalinks differed (`first_release`: only the head was re-imported) | restore rebuilds the whole retained set |
| 47481152329 | rollback after restore `NOT_LOCK_HOLDER` (fresh lease epoch below the restored journal's) | `RaiseEpochFloor` on restore |
| (23a372a5) | the journey re-imported the older G1: `DOWNGRADE_OR_REPLAY` | journey rolls back only to retained releases; the refusal is now asserted |

## 7. Open gates

| Gate | Scope |
| --- | --- |
| OG-8 / FG-REAL-RESTORE-TEST | the restore on the owner's actual offline Windows host; power-loss drills |
| OG-1 | target hardware and edition (the CI runner is Windows Server 2025) |
| OG-2 | production keys, Authenticode certificate |
| OG-3 | operational migration, backup media custody and policy |
| Web role not in use | the web process still connects as the database owner (the app runs DDL at start-up) |
| Legacy tables in backups | during the I-3 window backups also include the legacy `public` site tables (accelerators excluded) |
| Prune and `kr_` schemas | prune removes generations, not their `kr_<n>` schemas |
| Preflight scope | the activation-time preflight measures only the site-root volume (the install preflight is per volume) |
| Relocation | site-derived directories cannot yet be relocated separately |
| Hard links | not detected by the path checks |
| Surfaces | serving after restore was compared on document, text, sections, citation, permalink and search (the CP-1 boundary set on this base); the wider S3-D surface set (#89) applies once integrated |
