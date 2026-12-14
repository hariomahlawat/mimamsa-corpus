# Release 1 (Research Edition, Windows): operator runbook for updates, rollback and withdrawal. DRAFT

**Status.** This is a draft on development branch `claude/r1-restricted-profile`, written after the owner approved
Path B (2026-12-15).

**What it does not do:**
- It approves nothing for production and closes no gate.
- It does not lift the signing HOLD.
- It applies only once Codex has accepted an R1 candidate and its Path B evidence (P1–P6). P1–P6 have not yet run,
  except the P1a pilot.

The installation, backup and restore steps are those of `docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md`. This
runbook adds the Release 1 rule for changing the served generation.

## 1. The Release 1 rule

> **One generation change per web-service lifetime. After every activation, rollback or withdrawal, restart the web
> service before anything else.**

**Background.** Repeated in-process generation switching is not a qualified capability of Release 1 (V3A-16 is
open). The web service enforces the rule.

**How the web service enforces it:**
- **Default profile.** `Mimamsa:Activation:RepeatedLiveSwitching` defaults to `RESTRICTED`.
- **Opt-out refused in production.** The opt-out `UNQUALIFIED_ENABLED` is refused under the production trust list,
  so the service will not start with it.
- **One load per process.** A second in-process generation load is refused with `RESTART_REQUIRED`. The cap is
  enforced at two independent levels.
- **What clients see.** Once the one change is used, an attempt to change again leaves the service returning 503
  with `restart_required: true`. Restarting is the only remedy.

**What the rule does not affect.** Normal searching and reading never consume the budget. Only a change of the
served knowledge or model generation does.

**Do not** use restarts to hide memory growth during normal operation. Restarts belong only to the change procedure
below.

## 2. Activate a new generation (an authenticated offline update)

1. **Stage.** Stage the verified release from removable media with the production `stage` command. The signature,
   trust list and B04 checks must pass. A refusal stops the update.
2. **Preflight.** Run `Mimamsa.Activation preflight --site <site> --to <generation>`. It must print `PASS`; record
   `measured_required_bytes` and `free_bytes`. On `FAIL`, stop and free space under the retention rules (`prune`).
3. **Activate.** Run `Mimamsa.Activation activate --site <site> --to <generation>`, normally through the activation
   service job. Record the `txn_id`.
4. **Restart.** Run `Restart-Service MimamsaWeb`. This is a controlled restart: users see a short period of 503 with
   a Retry-After header.
5. **Verify.** Check that `/health` and the activation status show the new generation as the journal head. Run the
   site's serve-and-compare check (smoke questions with known answers) and record the result in the operations log.

**If step 3 is refused with `RESTART_REQUIRED`,** the web service has already used its change. Restart the web
service first, then repeat step 3. Never retry in a loop.

## 3. Roll back to the previous generation

**Planned rollback:**
1. Restart the web service, so the budget is fresh.
2. Run `Mimamsa.Activation rollback --site <site> --to <previous generation>`.
3. Restart the web service again.
4. Verify as in §2 step 5.

**Emergency rollback,** when a bad generation is being served: run **restart → rollback → restart**. The first
restart is needed whenever the bad generation was activated in the current process lifetime, because the budget is
already spent. Between the first restart and the rollback, the bad generation is still served. If the bad output must
not be served at all during that window, stop the web service instead (`Stop-Service MimamsaWeb`), roll back, then
start it.

## 4. Withdraw documents

A withdrawal is a new generation carrying exclusions (E1 by doc id, E2 by copy hash), staged and activated like any
update. **Follow §2 in full, including the restart.**

After the restart, verify that every surface leaves out the withdrawn copies. The journey's response-boundary checks
are the reference.

## 5. Crash, power loss and recovery

**Start-up behaviour.** On every start the activation tool recovers first: unfinished transactions are rolled forward
or back from the journal. A start-up slot that cannot be served does not use up the budget, so a recovery activation
remains possible after a restart.

**After an unplanned stop:**
1. Start the services.
2. Run `Mimamsa.Activation recover --site <site>`. It is idempotent.
3. Verify as in §2 step 5.

## 6. Backup and restore

Follow `OFFLINE_INSTALL_RESTORE_RUNBOOK.md`: encrypted backup, `verify-backup`, and restore following the journal
head.

After a restore, the web service starts fresh, so no in-process change has been used.

## 7. What operators must not do

- Set `RepeatedLiveSwitching=UNQUALIFIED_ENABLED` or `DevelopmentTrust=true` on a production site. An installer or
  release-profile check rejecting `DevelopmentTrust=true` is an open [CODEX] item; until it exists, this is a manual
  check at installation.
- Restart on a schedule to contain memory growth.
- Retry a refused activation without reading the refusal code.
- Delete generations by hand. Use `prune` under the retention rules.

## 8. Open items before this runbook is usable

- **Path B evidence P1–P6.** Each must be pre-registered, reviewed, run, and accepted by Codex. P1's allowances G/H
  need an owner decision.
- **Release cadence.** The owner has not stated it.
- **The `DevelopmentTrust` release-profile check** [CODEX].
- **Isolated-target rehearsal** of §2–§6 on the OG-1 host.
