# Release 1 (Research Edition, Windows): runbook for updates, rollback, exclusions and recovery. DRAFT r2

**Status.**
- This is a draft on the development branch `claude/r1-restricted-profile`, written after the owner approved Path B
  on 2026-12-15.
- Revision r2 corrects a Fable review against the code at 22475218 (see the end).
- It approves nothing for production, closes no gate and does not lift the signing HOLD.
- It applies only after Codex accepts an R1 candidate and its Path B evidence (P1–P6). Apart from the P1a pilot,
  none of P1–P6 has run.
- Installation, backup and restore follow `docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md`.

**Placeholders used below.**

| Placeholder | Meaning |
|---|---|
| `<site>` | The site root. |
| `<WEB>` | The web service name. Program.cs sets `MimamsaB1` for the host; the development installer's default is `MimamsaWeb`; it is configurable, so use the installed name. |
| `<pipe>` | The activation pipe. Default `mimamsa-activation`; configured by `Mimamsa:Activation:Pipe`. |
| `<PGENV>` | The name of the environment variable holding the site-owner database connection string. Set it in the operator's environment only, never on a command line. |

**Full activation-tool arguments** (written `<ARGS>` below):

```
--site <site> --pg-env <PGENV> --knowledge-rows --pipe <pipe> --key <site>\<channel key>
```

**Important.**
- If `--pipe` is omitted, `activate` and `rollback` are refused with `PARTICIPANT_UNAVAILABLE`.
- If `--pg-env` and `--knowledge-rows` are omitted, the tool works against the wrong (file) database.
- **Never pass `--development`** on a production site.

## 1. The Release 1 rule

> **The web service may make one generation change (an activation or a rollback) after its start-up load.
> Before the next change, restart the web service.**

**Why.** Repeated in-process switching is not a qualified Release 1 capability; V3A-16 is open.

**How the code enforces it:**
- `Mimamsa:Activation:RepeatedLiveSwitching` defaults to `RESTRICTED`.
- `UNQUALIFIED_ENABLED` is refused at start-up unless development trust is configured.
- The one-change budget is held by two counters, in the participant and in the generation host. Both are fed by one
  policy value in one process. They are verified in tests, not at corpus scale.

**What counts against the budget.**
- **Every attempt counts**, including a failed or abandoned PREPARE.
- After the budget is used, the next change is refused, with nothing journaled. The refusal shows as:
  - `RESTART_REQUIRED`; or
  - after a failed or abandoned attempt, `PARTICIPANT_NOT_PREPARED` with reason `PREPARE_FAILED`.
- In both cases **the current generation keeps serving**, and the remedy is a restart.
- **Searching, reading and document exclusions never use the budget.**

**503 responses.** The web service returns 503 with `restart_required: true` only when the site's head has moved to
a generation this process may not load. Example: a change was journaled by another writer, or recovery rolled
forward. A restart resolves it.

**Restarts are for the change procedure only.** Do not use them to hide memory growth in normal operation.

## 2. Activate a new generation (authenticated offline update)

1. **Stage** the verified release from removable media with the production `stage` command (no `--development`).
   A refusal stops the update.
2. **Preflight:** `Mimamsa.Activation preflight <ARGS> --to <generation>`. It must print `PASS`. Record
   `measured_required_bytes` and `free_bytes`. On `FAIL`, run `prune <ARGS>` under the retention rules, or stop.
3. **Activate:** `Mimamsa.Activation activate <ARGS> --to <generation>`. Record `txn_id`.
   - If it is refused with `RESTART_REQUIRED` or `PARTICIPANT_NOT_PREPARED`, restart `<WEB>` and repeat step 3 once.
   - If it is refused again, stop and investigate. Never retry in a loop.
4. **Restart:** `Restart-Service <WEB>`. While the service starts, clients get refused connections. Start-up took
   about 35–66 s on the development host; the target host is not measured.
5. **Verify:**
   - `Mimamsa.Activation status --site <site>` reports `state` OPEN, the new `knowledge` and `models`, and
     `in_flight` empty.
   - An `/api` request returns the new generation in its `X-Mimamsa-Generation` header.
   - The site's serve-and-compare smoke questions answer as expected. Record the result.
   - `/health` is static and is **not** a check.

## 3. Roll back to the previous generation

1. Restart `<WEB>`. This guarantees a fresh budget; it is redundant only if step 4 of §2 was done and no change has
   been attempted since.
2. `Mimamsa.Activation rollback <ARGS> --to <previous generation>`.
3. Restart `<WEB>`.
4. Verify as in §2 step 5.

**Emergency rollback** is the same sequence, restart → rollback → restart, per the owner decision. The bad generation
is served until step 2 completes.

**If bad output must not reach users at all,** block client access to the service (for example a host firewall rule
on its listening port) and keep the service running. Then do restart → rollback → restart, verify, and remove the
block.

**Do not stop the web service to roll back.** The rollback needs the running web service and is refused without it
(`PARTICIPANT_UNAVAILABLE`). The site would stay on the bad generation with the service down.

## 4. Exclude (withdraw) documents

Exclusions (E1 by doc id, E2 by copy hash) are **not** generation changes:
- They are appended to the signed exclusion store.
- They take effect immediately for every installed generation, at the response boundary.
- They use no budget and need no restart.

After an exclusion, verify that every surface leaves out the excluded copies.

**Open item:** no operator command for accepting an exclusion exists in the shipped tools. It is exercised only by
tests (`ActivationEngine.AcceptExclusion`). An operator command, its procedure and its evidence are required before
Release 1.

## 5. Crash, power loss and recovery

**How recovery happens.** The activation tool recovers on each invocation that mutates the site, rolling unfinished
transactions forward or back from the journal. The web service does not recover; it returns 503 while the site is
not OPEN.

**After an unplanned stop:**
1. Start `<WEB>`. Recovery needs the running web service as participant.
2. Run `Mimamsa.Activation recover <ARGS>`. It is idempotent.
3. Restart `<WEB>`. A rolled-forward OPEN in the running process uses up its one change.
4. Verify as in §2 step 5.

**Start-up slot.** If the start-up model generation cannot be served, its load does not use up the generation host's
cap. That exemption covers only the host cap.

## 6. Backup and restore

Follow `OFFLINE_INSTALL_RESTORE_RUNBOOK.md`: encrypted backup, `verify-backup`, and restore following the journal
head. **Restore needs the release media.**

After a restore, do §5 steps 1–4 before users are admitted.

## 7. What operators must not do

- Set `RepeatedLiveSwitching=UNQUALIFIED_ENABLED`, set `DevelopmentTrust=true`, or pass `--development` on a
  production site. A release-profile check rejecting these is an open [CODEX] item; until it exists, check this
  manually at installation.
- Restart on a schedule to contain memory growth.
- Retry a refused change without reading its code.
- Stop the web service to roll back (§3).
- Delete generations by hand; use `prune`.

## 8. Open items before this runbook is usable

- **Path B evidence P1–P6:** pre-registered, reviewed, run and accepted by Codex. P1's allowances G/H are an owner
  decision.
- **Release cadence:** an owner decision.
- **The release-profile check** [CODEX].
- **The operator exclusion command** (§4).
- **Measured restart duration** on the target host.
- **An isolated-target rehearsal** of §2–§6 on the OG-1 host.

## Review (Fable, 2026-12-15) and corrections in r2

| Item | Severity | Correction |
|---|---|---|
| B1 "stop the service instead" cannot work: rollback needs the live participant | BLOCKING | Removed. Use a client-access block, then restart → rollback → restart |
| B2 withdrawal is an exclusion, not a generation; no operator command exists | BLOCKING | §4 rewritten; withdrawal dropped from the rule; missing command listed as open |
| M1 commands lacked `--pipe`, `--pg-env` and `--knowledge-rows`; "service job" is a test wrapper | MATERIAL | Full arguments given |
| M2 503 claim wrong | MATERIAL | Corrected: a refused change leaves the current generation serving |
| M3 `/health` verifies nothing | MATERIAL | Replaced by `status`, the generation header and serve-and-compare |
| M4 `PARTICIPANT_NOT_PREPARED` also signals the spent budget; failed attempts consume it | MATERIAL | Stated |
| M5 recovery wording and order | MATERIAL | Corrected: start, recover, restart; same after restore; media needed |
| M6 release notes implied qualification | MATERIAL | Corrected |
| Minor items: wording on load, the two levels, start-up slot, restart behaviour, service name, `--development` | MINOR | Applied |
