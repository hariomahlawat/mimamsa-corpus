# Request to Codex: independent differential review of the R1 offline distribution (15 Dec 2026)

**Status of the reviews so far.** Neither is independent acceptance:
- Claude's focused review;
- a fresh Claude reviewer that saw the diff only.

Their findings and fixes are listed in `docs/release/records/R1-RC3.md` § Review. Codex's review at `bbe8da16` raised
three P1 findings, answered on PR #105:
- two are fixed in `64d7489a`;
- one is kept for RC-3 with reasons and tracked as R1.1 item 5.5.

This request asks for Codex's review of the final diff.

## Pinned inputs

| Item | Value |
| --- | --- |
| PR | #105, `claude/r1-offline-distribution` → `release/r1` |
| Diff | `origin/release/r1` (`a5196e84`) ... `9fa71236` (code and shipped docs; later commits change only this request and `docs/release/records/R1-RC3.md`) |
| Bundle spec | `docs/release/bundles/r1-rc3.json` |
| Bundle | `Mimamsa-R1-RC3-win-x64-full`, id `90181063ae5c8f15fc142dd025a823728206b154f4889062d0db7fd9c35f545f` (sha256 of its `SHA256SUMS`), 22,781 files, kept in controlled local storage (not uploaded) |
| Note | That bundle carries the setup at `9fa71236`. Later setup fixes from this review are reassembled into a final bundle once the review is clear, and only `setup/` changes. Each assembly re-verifies every accepted component identity. |

## Out of scope (accepted RC-3 components; please do not reopen)

| Component | Identity | Accepted at |
| --- | --- | --- |
| Application package `pkg-13767a33` | `SHA256SUMS` `410dd38d…8531178` | `d484e3f4` |
| Signed corpus release | `SHA256SUMS` `8272975e…c2c9da`, `.sig` `461db7d2…` | `d484e3f4` |
| Media companions | `SHA256SUMS` `36684a52…0fd0` | `ccbe356c` |

In the bundle these components keep the same identities. The bundle tool checks them against the pins before and after
copying, and `BUNDLE.json` records them.

## Please verify

1. **Assembly** (`tools/release/offline_bundle.py`):
   - it only copies pinned inputs;
   - identity checks run before and after copying;
   - the staging folder is removed on refusal, including read-only inputs;
   - `BUNDLE.json` and `SHA256SUMS` are complete;
   - `verify` detects tampering and unlisted files.
2. **Exclusion scan:**
   - it streams every file regardless of size;
   - it scans zip and wheel members and refuses unreadable archives;
   - the patterns are tightened, with negative tests on the false positives found in accepted inputs;
   - no secret or protected material is in the bundle.
3. **Update bundles:**
   - binding to the base bundle id;
   - `extra_files` are part of the unchanged test;
   - setup refuses an update on any other installation;
   - pending-update resume, refusal of a second update while one is pending, and revert of a failed application
     update.
4. **Setup orchestration** (`setup/Mimamsa-Setup.ps1`) against the wrapped commands (`InstallCli`, `ActivationCli`,
   `SiteRestore`, the importer, `Install-MimamsaDev.ps1`) and runbook §2, §3 and §6:
   - Install and LoadCorpus ordering, resumability and installation binding;
   - Restore onto a clean reinstall: `-BackupKey`, then re-import, stage and `recover` to OPEN;
   - Rollback and activation: wait for the web, one restart-and-repeat;
   - secrets: SCRAM verifier, quoted DSNs, the service registry key ACL.
5. **Whether condition 1 (release media) extends to this bundle apart from signing (HOLD)**, so that the RC-3 GitHub
   pre-release may carry the bundle identity.

## Not claimed

- DQ-1: none of the mutating setup steps has run on a host; installation on the development machine is not allowed.
- The web service still uses the owner database role (R1.1 item 5.5).
- Production signing, public upload and commissioning are on HOLD.

## Tests

- `tests/test_offline_bundle.py`: 21 passed.
- `Mimamsa-Setup.ps1` parses under PowerShell 7 and 5.1.
- `Replace-Dir` and the SCRAM verifier were checked in isolation; the verifier against an independent Python
  implementation.
