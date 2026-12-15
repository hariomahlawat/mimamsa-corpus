# Release 1 (Research Edition, Windows): runbook for updates, rollback, exclusions and recovery. DRAFT r3

**Status.**
- This is a draft on the development branch `claude/r1-restricted-profile`, written after the owner approved Path B
  on 2026-12-15.
- Revision r2 corrects a Fable review against the code at 22475218, and r3 corrects its differential re-review (see the end).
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
--site <site> --pg-env <PGENV> --knowledge-rows --pipe <pipe> [--pg-schema <schema>] [--key <file>]
```

- `--key` defaults to `<site>\control\channel.key`. Pass it only when `Mimamsa:Activation:KeyFile` points the web
  service elsewhere: it must be the same file the web service uses.
- `--pg-schema` defaults to `site_activation`. Pass it only if the installed site uses another schema.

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
   `prune` needs `--pipe` and the running web service to know what is pinned. If the service is unreachable or the
   site is not OPEN, it removes nothing yet still prints `OK`, so check that the `removed` list is non-empty.
3. **Activate:** `Mimamsa.Activation activate <ARGS> --to <generation>`. Record `txn_id`.
   - If it is refused with `RESTART_REQUIRED` or `PARTICIPANT_NOT_PREPARED`, restart `<WEB>` and repeat step 3 once.
   - If it is refused again, stop and investigate. Never retry in a loop. A repeated `PARTICIPANT_NOT_PREPARED` can
     be a genuine failure to load the target, not a spent budget.
4. **Restart:** `Restart-Service <WEB>`. While the service starts, clients get refused connections. Start-up took
   about 35–66 s on the development host; the target host is not measured.
5. **Verify:**
   - `Mimamsa.Activation status --site <site>` reports `state` OPEN, the new `knowledge` and `models`, and
     `in_flight` null.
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

Exclusions (E1 by doc id, E2 by copy hash) and readmissions are **not** generation changes:
- They are appended to the signed exclusion store.
- They take effect immediately for every installed generation, at the response boundary.
- They use no budget and need no restart.

**How an exclusion is produced.** The register authority prepares the signed update off-host (`u.json` and `u.sig`,
signed with a trust-list key that has purpose `register`). It is delivered on removable media, and its sha256 is
checked against the media manifest.

**Accept it:**

```
Mimamsa.Activation accept-exclusion --site <site> --update <media>\u.json --signature <media>\u.sig [--operation-id <id>]
```

**What the command does:**
- It runs under the activation journal guard, so it can never race an activation or rollback.
- **Before writing anything** it checks:
  - the input sizes;
  - the signature (purpose `register`);
  - every constraint of the v1 `exclusion_update` schema: lower-case doc ids and hashes, `authority_ref` on
    readmissions, `RM-NNN` restriction ids, no unknown fields, contract version 1.x;
  - the restricted-material register inside the update;
  - that the sequence increases by at most 1000;
  - that no pending pair lies between the accepted sequence and the new one.
- **A dry run comes next.** The store is copied to a private temporary folder and the update is appended there. A fresh
  reader must read the copy as healthy before the append and at the new sequence after it. So the command never
  appends to an unhealthy store, and never accepts an update the web service could not read.
- Only then does it append to the live store and re-read it independently.
- It prints `OK` with `exclusion_sequence`.
- Retrying the same update is idempotent and prints `retried: true`.
- `--development` is refused on any site whose trust list holds a non-development key.

**Refusal codes.** All of these leave the store unchanged:
- `EXCLUSION_NOT_SIGNED`, `EXCLUSION_SEQUENCE`, `EXCLUSION_INVALID` (the detail names the failed check);
- `EXCLUSION_INPUT_UNREADABLE`: the media files could not be read;
- `EXCLUSIONS_UNAVAILABLE`: the live store is not healthy. Halt and investigate (§5); do not retry;
- `EXCLUSION_PENDING_LOWER_PAIR`: an earlier update was interrupted. Re-run the command with that earlier update
  first;
- `EXCLUSION_STORE_LOCKED`: see the stale-lock procedure below;
- `EXCLUSION_PAIR_CONFLICT`, `EXCLUSION_OPERATION_REUSED`, `EXCLUSION_DEV_ON_PRODUCTION_SITE`;
- `LOCK_CONTENDED`: a transition is in progress; retry after it completes.

**Codes raised after the write.** `EXCLUSION_NOT_EFFECTIVE`, and `EXCLUSION_STORE_IO` or `EXCLUSION_CAS_FAILED`
during the final step, mean the store may have changed. **Investigate before serving.** Run `status` and check the
web service's exclusion health.

**Stale lock.** `exclusions\LOCK` records the pid, host and time of its writer.
1. Confirm that the process is gone (`Get-Process -Id <pid>` on that host).
2. Confirm that no Python writer is running.
3. Then delete `LOCK` and re-run the command.

Never delete a lock whose process is still alive.

**Interrupted first acceptance.** A crash during a site's very first acceptance can leave the latch written while
`ACCEPTED.json` is not. The site then reports REGRESSED. Re-running the same command completes it.

**Verify** that every surface leaves out the excluded copies: the search, reading and export responses for the
affected doc ids or copy hashes.

**Compatibility.** The command writes the Python store's layout and protocol. Its JSON is compact rather than
Python's spaced form, so the files are protocol-compatible, not byte-identical. Both readers accept either form.

## 5. Crash, power loss and recovery

**How recovery happens.**
- The activation tool recovers on every command except `status`: it rolls unfinished transactions forward or back
  from the journal.
- Recovery does not need the web service. If the web service cannot be reached, the tool logs "participant not
  reachable at OPEN" after the channel timeout (5 s by default) and still completes.
- The web service never recovers itself. It returns 503 while the site is not OPEN.

**After an unplanned stop:**
1. Leave `<WEB>` stopped. If it is running, stop it.
2. Run `Mimamsa.Activation recover <ARGS>`. It is idempotent.
3. Start `<WEB>`. It starts once, on the journal head, with a fresh budget.
4. Verify as in §2 step 5.

**If `<WEB>` was running during `recover`,** restart it afterwards: a rolled-forward OPEN in the running process uses
up its one change.

**Start-up slot.** If the start-up model generation cannot be served, its load does not use up the generation
host's cap. That exemption covers only the host cap.

## 6. Backup and restore

Follow `OFFLINE_INSTALL_RESTORE_RUNBOOK.md`: encrypted backup, `verify-backup`, and restore following the journal
head. **Restore needs the release media.**

After a restore, do §5 steps 1–4 (with `<WEB>` stopped: recover, then start) before users are admitted.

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
- **The operator exclusion command** (§4): implemented at c6180f0c; independent review and an isolated-target rehearsal are pending.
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

## Differential re-review (Fable, 2026-12-15) and corrections in r3

B1, B2, M1–M4 and M6 resolved; no BLOCKING remains.

| Item | Severity | Correction |
|---|---|---|
| N1 "recovery needs the running web service" is false | MATERIAL | §5 and §6 now run: stop the web service, recover, start, verify. The fallback restart is kept |
| N2 `--key` placeholder | MINOR | Defaults stated |
| N3 `in_flight` is null, not empty | MINOR | Corrected |
| `prune` without the web service removes nothing but prints OK | MINOR | Operators must check `removed` |
| N4 `--pg-schema` default | MINOR | Stated |
| N5 recovery runs on every command except `status` | MINOR | Corrected |
| N6 `PARTICIPANT_NOT_PREPARED` can be a genuine load failure | MINOR | Stated |

Still required before use: the OG-1 rehearsal and the open items in §8.

## 9. AI research assistant (R1, offline)

**What it is.** The Assistant workspace answers plain-English research questions from the published library:
1. It plans searches.
2. It retrieves passages with the app's own search, so eligibility, withdrawals and exclusions all apply.
3. It selects relevant and contrary passages.
4. It shows only verbatim quotations that the claim verifier has checked against the served page, at exact offsets.

When nothing can be verified, it abstains. It runs entirely on the host, with no network or cloud service.

**Model.** Qwen3-1.7B, instruction-tuned, int4 ONNX, CPU (Apache-2.0; the LICENSE is shipped beside the weights).
- Files: about 1.42 GB.
- Pinned hashes: `models\qwen3-1.7b.SHA256SUMS`. Verify them before installing.
- Resources: about 2.5–3.5 GB of extra RAM while loaded; one question takes roughly 20–60 s on a 6-core laptop CPU.
  Questions run one at a time; a second user receives "busy" (HTTP 429) after 30 s.

**Configuration** (appsettings or environment):

| Key | Value |
|---|---|
| `Mimamsa:Research:Agent:Enabled` | `true` to show the Assistant (default off) |
| `Mimamsa:Research:Agent:ModelPath` | folder holding `genai_config.json` and `model.onnx`. If absent or unloadable, the assistant still works deterministically, without query planning or passage assessment, and `/api/research/agent/status` says so |
| `Mimamsa:Research:Agent:Synthesis` | `true` shows the labelled "AI reading (unverified)". **Keep it `false` until the owner decides PD-AI-02** |

**Checks after enabling:**
1. `GET /api/research/agent/status` (signed in) reports `model: loaded: …`.
2. Ask one known question. Each passage's link must open the cited page of the served copy.
3. Withdraw a test document with `accept-exclusion` (§4), ask again, and confirm that it is no longer quoted.

**Audit.** Each question writes an audit row `research_ask` with the response id and counts. The question text is not
written to the audit log.
