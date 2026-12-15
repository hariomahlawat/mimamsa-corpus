# C16 S4-05: isolated offline install and restore runbook (development keys, test data)

**Scope.** How to run the existing development installer, activation, withdrawal, backup, restore, rollback and refusal
drills on an **isolated offline Windows host**, from a self-contained offline test kit, and how to capture the evidence
FG-REAL-RESTORE-TEST and the host part of FG-JOURNAL-DURABILITY need. This is development work. It is not production
approval, it closes no gate, and it uses **development keys and test data only** (owner decisions 2026-12-05;
OD-S4-08 (a)). Production key ceremonies and trust changes are deferred (OD-S4-12 (a)).

**Not run on the development host, ever:** power-loss drills, destructive drills, the installer phases (services,
virtual accounts, ACLs, firewall) and the filled-volume VHDX preflight. On the shared development host only the kit
build, its checksum verification and the non-destructive journey from the kit may run.

Related: STAGE4_EXECUTION_PLAN.md S4-05 and S4-08; `app/b1/evidence/c16_s3c/S3C_REPORT.md`; the CI workflow
`.github/workflows/c16-s3c-install.yml` (the same steps on a hosted Windows Server 2025 runner);
`docs/architecture/c16/CALIBRATION_EVIDENCE_PLAN.md` (target-host calibration uses the same host).

## 1. Host requirements (owner decision OD-S4-06)

| Item | Requirement |
| --- | --- |
| Host | a dedicated spare machine or a clean volume holding **test data only**; the OG-1 target hardware if available. Record which (a non-target result is labelled non-target, OG-1) |
| Edition | Windows 11 Pro/Enterprise or Windows Server 2022/2025 (virtual service accounts, local security policy, `sc.exe`, `diskpart`, `New-NetFirewallRule`). Windows 11 Home lacks some local-policy tooling: record any difference |
| Network | no runtime internet. Disconnect or firewall the host before the run; record how (cable unplugged, adapter disabled, outbound block rule) |
| Disk | system volume plus at least 20 GB free for the kit, PostgreSQL, the journey work folder and the install roots; the measured preflight decides (no fixed allocation, D5/WD-6) |
| Accounts | a local Administrator for the install phases; the services run under virtual accounts `NT SERVICE\MimamsaWeb` and `NT SERVICE\MimamsaActivation` |
| Clock | correct to the minute (development trust-list validity dates are checked) |

## 2. Prerequisites installed from removable media (offline installers, verified by sha256 before use)

1. .NET 10 SDK (x64) — the SDK, because the journey runs the prebuilt test assembly with `dotnet test`.
2. PostgreSQL 18 (server and client tools; `pg_dump`/`pg_restore` of the **same major** as the server).
3. Python 3.12 (x64).
4. The offline test kit folder (section 3) and, inside it, `wheels/` for `app/importer/requirements.txt`.

Write the sha256 of each installer on the media manifest when the media are prepared (section 3) and check it on the host
with `Get-FileHash -Algorithm SHA256` before running the installer. A mismatch stops the run.

## 3. Media preparation (on the connected development machine)

1. Commit the branch under test. The kit records exactly one commit and refuses a dirty working tree.
2. Build the kit (below-normal priority on the shared host):
   ```
   python -I app/b1/build/c16_s4_offline_kit.py build --out <media>\mimamsa-kit --work <scratch>\kit-work --configuration Release [--wheelhouse <dir>]
   ```
   It builds the solution, publishes `Mimamsa.Web` and `Mimamsa.Activation` (win-x64, framework-dependent), snapshots the
   committed sources the drivers read (`git archive`), copies the prebuilt test assembly, exports the four
   development-signed releases G1–G4 with their development trust lists (`c16_s3c_restore.py export-media`), builds the
   SYN fixture site, and writes `KIT_MANIFEST.json` and `SHA256SUMS`. It never downloads anything.
3. Wheels: the builder does not download. Prepare `wheels/` on a connected machine with the project's pinned
   requirements, e.g. `pip download --only-binary=:all: --platform win_amd64 --python-version 3.12 -r app/importer/requirements.txt -d <wheelhouse>`,
   then rebuild the kit with `--wheelhouse <wheelhouse>` so the wheels are inside `SHA256SUMS`.
4. Verify before copying: `python -I app/b1/build/c16_s4_offline_kit.py verify --kit <media>\mimamsa-kit` → `"ok": true`.
   Record the sha256 of `SHA256SUMS` (printed as `sha256sums_sha256`) on paper or in the run sheet: it identifies the kit.
5. Copy the kit and the installers to removable media. Keys: the kit contains only the public development seed used by
   the test suites. **Never** place a production key, an operational trust list, operational data, the real corpus or
   restricted material on the media.

## 4. On the offline host: verify, then run

Run PowerShell 7 as Administrator. Set the disposable database credentials in the environment only (never on the
command line, never in files that are kept):

```
$env:MIMAMSA_TEST_DB       = 'Host=127.0.0.1;Port=5432;Username=mimamsa;Password=<test>;Database=mimamsa_kit_test;Maximum Pool Size=10'
$env:MIMAMSA_TEST_PG_ADMIN = 'Host=127.0.0.1;Port=5432;Username=postgres;Password=<test>;Database=postgres;Maximum Pool Size=4'
```

(Create the `mimamsa` login role and the `mimamsa_kit_test` database first, as the CI workflow does. These are test
credentials for this host only.)

1. **Verify the kit** (always first; nothing else runs on a mismatch):
   `.\Invoke-MimamsaOfflineKit.ps1 -Kit <kit> -Work D:\kit-work -Evidence D:\kit-evidence -Phases Verify`
2. **Python environment** from the kit wheels: `-Phases Verify,Python`.
3. **Journey** (non-destructive; disposable `c16s3c_*` databases and roles are created and dropped):
   `-Phases Verify,Journey -Python D:\kit-work\venv\Scripts\python.exe -PgBin 'C:\Program Files\PostgreSQL\18\bin'`.
   This is the S3-C real restore test plus the C16 S3 integrated acceptance journey (J1), as on CI.
4. **Install** (isolated host only): `-Phases Verify,Install -IsolatedHost`. Development installer under virtual service
   accounts, then the installer acceptance: ACL probe matrix as each identity, database probe matrix, ownership,
   firewall, reinstall keeps data, uninstall keeps data.
5. **Filled-volume preflight** (isolated host only): `-Phases Verify,Preflight -IsolatedHost` (diskpart VHDX).
6. **Uninstall** the kit installation after evidence capture: `-Phases Verify,Uninstall`.

After any phase other than Verify the runner verifies the kit again (`VerifyAfter`): the kit is media and must be
unchanged by the run (the journey runs on a copy of `source\` under `-Work`).

### What the journey covers (activate, withdraw, back up, restore, roll back)

| Step | Where (in the journey) | Expected |
| --- | --- | --- |
| Install a site: layout, measured preflight, hardened database, I-3 migration on a clone | S3cRestoreJourneyTests | PASS |
| Import and stage G1–G4 with the production `stage` command | journey | staged, B04 checks recorded |
| Activate through the journal; prune (retention); roll back | journey | journal head and pins as expected |
| Withdraw (exclusions E1 by doc id, E2 by copy hash) | journey | every surface leaves the copies out (response boundary) |
| Encrypted backup to the backup root; second backup | journey | backup manifests verify |
| Destroy the site; fresh isolated install; restore following the journal head | journey | restored site serves what the destroyed site last served |
| Re-import the journal-head release from media; recover | journey | serve-and-compare equal |
| Refusal drills (below) | journey + acceptance | every one refused, target untouched |

### Refusal drills (all run before restore; each must refuse and leave the target untouched)

- restore with the wrong backup key;
- tampered backup archive; truncated backup;
- partial media (a file missing) and stale media (an older backup than the journal head);
- importer refusal matrix over G4 (tampered, unsigned, wrong trust, stale G2 against G4) — `--acceptance`;
- model release with an incompatible model-keyed vector pack (S4-08, `MODEL_RELEASE_PACK_MODEL_MISMATCH`) — in the
  acceptance journey's vector phase.

Not in the kit yet (S4-05 tasks 4 and 5, to be added as host-only phases): the corruption drills of plan B08 test 5
(truncated journal tail, corrupt text store, corrupt index, corrupt `kr_` schema, missing vault object) and **real
process kills** of the activation tool and web service during switches over N seeded runs (today these exist as
FIXTURE tests, e.g. `ActivationCrashTests`, not as host drills). They run only on the isolated host. **Power-loss
drills run only with explicit owner consent (OD-S4-07), on a dedicated host, never on the development host.** The report
states which crash classes were exercised.

## 5. Evidence capture

Everything goes under `-Evidence`. Record:

| File | Content |
| --- | --- |
| `kit-run.json` | runner summary (format below) |
| `restore-evidence.json` | journey checks (names and PASS/FAIL), release ids, acceptance level |
| `install\`, `install-acceptance\` | icacls output, service configuration, install record, probe matrices |
| `sc-qc.txt`, `firewall.txt` | `sc qc` of both services; the firewall rule |
| `filled-volume\` | preflight refusal on the filled VHDX |
| run sheet (paper or text) | host label, OG-1 target yes/no, edition and build, how the network was isolated, kit `SHA256SUMS` sha256, operator, start and end times, anything unusual |

`kit-run.json` (written by the runner; the operator fills the two `host` fields marked "operator"):

```json
{
  "record_kind": "c16_s4_offline_kit_run",
  "kit_format": "mimamsa-offline-test-kit/1",
  "kit_commit": "<40-hex>",
  "level": "FIXTURE (development keys, test data)",
  "host": {"computer_label": "<non-identifying label>", "os": "...", "build": "...", "logical_cpus": 0, "ram_gb": 0,
           "is_target_host_og1": "yes | no"},
  "started_utc": "...", "finished_utc": "...",
  "phases": {"Verify": {"status": "PASS", "seconds": 0, "detail": {"files": 0, "sha256sums_sha256": "<64-hex>"}},
             "Journey": {"status": "PASS", "seconds": 0, "detail": {"checks": 0}}},
  "result": "PASS | FAIL | INCOMPLETE"
}
```

Also measure and report (no invented targets, plan B08 test 7): time to restore, switch-window length, memory with two
generations resident. Do not record credentials, document text or any operational value.

## 6. Rolling back the test itself

1. `-Phases Verify,Uninstall` removes the services (and with them the virtual accounts), the firewall rule and the
   binaries; site data roots under the install base are **preserved by design** (B07).
2. After the evidence is copied off the host, delete the install base (`C:\MimamsaKit` by default), the work folder and
   the evidence folder on the host.
3. Confirm no disposable database or role is left: `SELECT count(*) FROM pg_database WHERE datname LIKE 'c16s3c%'` and
   the same for `pg_roles` must both be 0 (the journey drops them in `finally`; drop any leftovers by hand).
4. Drop `mimamsa_kit_test` and the `mimamsa` test role; uninstall PostgreSQL, Python and the SDK if the host returns to
   other use.
5. Destroy the removable media's test keys and test data after the drill (OD-S4-08 (a)): the development seed is public,
   but the media are wiped so that no test artefact is mistaken for a release.

## 7. Acceptance levels and what closes nothing

- A kit run on the isolated host is **FIXTURE** on that host (development keys, test data). REAL-SAMPLE needs the real
  290/350 releases as media (a later kit variant), FULL-CORPUS needs the S4-03 release.
- FG-REAL-RESTORE-TEST is closed **only by the owner**, on review of FULL-CORPUS evidence from the OG-1 target host.
- The development host result (kit built and verified, journey run from the kit) is evidence that the kit is
  self-contained, not an installation result.

## 8. FULL-CORPUS planning figures (MKR-1, measured on the development host; not target-host figures)

These figures come from the isolated full-corpus runs of 2026-12-05. Evidence is in `app/b1/evidence/c16_mkr1/`: `MKR1_REPORT.md`, `OPS_JOURNEY*.json`, `SERVING_SITE.json` and `DELTA_EQUIVALENCE.json`. Use them to size an offline site and plan maintenance windows. Re-measure on the OG-1 target host before relying on them.

| Item | Size or time |
| --- | --- |
| MKR-1 FULL release media (signed bundle) | 2.19 GB, 8,325 files |
| DELTA media adding 602 judgments | 605 MB, 1,206 files |
| Site vault (originals) | 1.58 GB |
| One knowledge generation on the site | ≈ 0.5–0.56 GB |
| Site with two generations (active + previous) | ≈ 2.64 GB, plus the PostgreSQL databases |
| Encrypted backup media | ≈ 1.59 GB (includes the vault) |
| Streaming FULL import of MKR-1 | ≈ 3.5–4 min, peak ≈ 180 MB |
| DELTA application (602 judgments) | ≈ 6.5–9 min. Slower than a FULL import, because the full state is reconstructed and re-verified |
| PostgreSQL staging of a generation | ≈ 1.5–2 min |
| Web start (load, re-hash, index) | ≈ 35–66 s, depending on engine |
| Live switch between generations | ≈ 36–57 s, of which only ≈ 4–5 s with admission stopped. The old generation serves during PREPARE |
| Peak web memory during a switch | ≈ 2.2–2.4 GB, because both generations are resident |
| Backup / verify-backup | ≈ 35 s / 6 s |
| Restore into a fresh install, end to end | ≈ 12 min: restore ≈ 1.5 min, then re-import and staging of both retained generations from release media ≈ 10 min, recover ≈ 6 s |
| Rollback to the previous generation | ≈ 48 s |

**Restore needs the release media.** The site does not keep release media itself (S4-01 remainder). Restoring requires the FULL media of every retained generation, plus the DELTA media of any generation that was applied from a DELTA. Keep them with the backup set.
