# R1 restricted deployment profile: technical enforcement (development branch, 2026-12-14)

**Status.**
- Development branch `claude/r1-restricted-profile`, based on candidate `1e6b88dd`. The candidate, its authenticated
  cache and the S0–S2 outputs are untouched.
- Not merged and not signed. Signing stays on HOLD.
- V3A-16 stays **open** for repeated live switching. This change restricts the capability; it does not correct
  V3A-16.

**Owner direction (2026-12-14).**
- Develop a Windows-first R1 profile of single-generation operation, authenticated offline updates and a controlled
  restart during scheduled updates.
- The restriction must be enforced technically, not merely documented.
- Restarts must not be used to conceal memory retention during normal operation.

## 1. What is enforced

| Rule | Mechanism |
|---|---|
| One in-process generation change (activation **or** rollback) per web-process lifetime | `ActivationParticipant.MaxLiveSwitches = 1`, set by the web host from `RepeatedLiveSwitchingPolicy`. The count is of changes after the first load. It is never reset, and a failed load cannot reset it. |
| A further activation or rollback is refused **before anything is journaled** | PREPARE answers `RESTART_REQUIRED`; the tool then refuses the transition, and the journal bytes are unchanged. ENTER_SWITCHING also refuses (defence in depth). |
| A head moved by another writer is not loaded into the restricted process | On reconnect, `LoadHead` and `Open` refuse **before** loading anything, so no second generation becomes resident. The process stops serving (503 `restart_required: true`) until restarted. This fails closed and never mixes generations. |
| After a restart the service starts on the journal head | This is the existing B06 rule: it serves only when no transaction is in flight and the loaded generation equals the head. A restart is not counted as a change. |
| The unrestricted mode is a separate, unqualified capability | `Mimamsa:Activation:RepeatedLiveSwitching=UNQUALIFIED_ENABLED` is accepted **only with `Mimamsa:Activation:DevelopmentTrust=true`**, and is logged as an `UNQUALIFIED CAPABILITY`. Under the production trust list, the host refuses to start with it. Any other value also stops the host. |
| Visibility | The start-up log records the live-switch limit. The 503 body carries `restart_required: true` only when that is the reason. |

**Not a periodic restart.**
- The restart follows an Admin activation or rollback. No timer exists, and normal operation never restarts.
- R1 evidence P3 records memory, handles, threads and released slots **before** each restart, so per-switch retention
  stays visible.
- Normal-use stability is qualified separately, by the no-switch soak (P1). That uses a new harness soak mode, with the
  web host on the default **restricted** profile.

## 2. Code (product diff against `1e6b88dd`: 3 files)

- `app/b1/src/Mimamsa.Core/Activation/RepeatedLiveSwitchingPolicy.cs`: new.
- `app/b1/src/Mimamsa.Core/Activation/ActivationParticipant.cs`: the limit, the count, and the refusal points.
- `app/b1/src/Mimamsa.Web/Program.cs`: policy wiring, the warning log and the 503 body.

**Unchanged, deliberately.**
- The protocol object's own default is unlimited (`null`). The C16/B06 conformance tests that drive one participant
  through many transitions therefore keep testing the mechanism.
- The **policy** belongs to the only production construction, the web host. That host now defaults to 1.

**Test-only changes.**
- `R1RestrictedProfileTests` (new) covers:
  - the policy table;
  - a refused second activation and rollback, with the journal unchanged;
  - a restart allowing one more change;
  - a reconnect to a moved head, refused before loading;
  - a failed load not resetting the count;
  - the unqualified mode's existing behaviour.
- Six existing web-host tests and journeys that switch repeatedly in one process now set `UNQUALIFIED_ENABLED`
  explicitly. They test that capability. R1 journeys (P2, P4) must instead run restricted, with restarts.
- The V3r2 lifecycle harness is merged in from `claude/v3-successor-lifecycle-diag` (`c9f163a9`; test-only), with:
  - the switch mode opted in to `UNQUALIFIED_ENABLED`;
  - a new **soak mode** (`MIMAMSA_V3R2_SOAK_INTERVAL_S`), with no switches and the web host on RESTRICTED, refused
    together with the leak injector;
  - a unit test of these guards.

## 3. Verification

Head `8d22c218` (commits 65f0fa9b WIP, 62ff5b47 harness merge, 8d22c218 test fix + soak mode).

- **First targeted run (Debug):** 2 of the 7 R1 tests failed with `RECOVERY_REQUIRED`. Cause: the tests' second
  activation writer acquired the lock and transitioned without recovering, which the engine refuses for any new
  writer (the marker is set to RECOVERING on acquisition). The operational tool recovers first; the tests now do the
  same. No product code changed. Recorded, not hidden: the first run is the adverse one.
- **R1 tests after the fix:** 13/13 pass (theory cases included).
- **Full Release suite** (`run_r1_suite.ps1`, clean worktree at 8d22c218, synthetic fixture site, disposable
  databases `v3r2_r1suite` and `_xfer` on the private loopback cluster, created and dropped by the script):
  **964/964 pass, 0 skipped**, 1.5 min test time. This includes the six web/journey tests that opt into
  `UNQUALIFIED_ENABLED` and the V3r2 harness unit tests (soak-mode guards).
- Not yet verified: behaviour at corpus scale (that is P2/P4 of the Path B evidence) and an independent review
  (§5).

## 4. Open questions for the owner and Codex

- **[OWNER]** Confirm that an activation-triggered restart is acceptable for R1 on these terms, and the expected
  release cadence.
- **[CODEX]** Review that the refusal points cover every in-process generation change, and that the fail-closed
  reconnect path is acceptable for availability.

## 5. Independent review

**Fable review of 8d22c218** (2026-12-14): 1 BLOCKING, 4 MATERIAL, 6 MINOR. Verdict: "not ready to rely on as
technical enforcement" — the profile bounded swaps, not loads. Fixed in **15c4cf9f**:

| Item | Severity | Disposition |
| --- | --- | --- |
| E1 PREPARE loads uncounted: abandoned/failed PREPAREs allow unlimited in-process loads | BLOCKING | Fixed. Every load attempt of a non-current generation (PREPARE, OPEN roll-forward, reconnect) consumes the change, success or not; only the one loaded target is reusable. Independent `GenerationHost.MaxLoadAttempts` cap (counts failures) |
| E2 baseline is the first participant load, not the start-up generation | MATERIAL | Fixed. `SeedStartupGeneration` called by Program before LoadHead (once only) |
| E3 refusal code PARTICIPANT_NOT_PREPARED | MATERIAL | Fixed. Engine maps a budget refusal to `RESTART_REQUIRED`; tests assert `Code` |
| E4 tests did not prove the claims | MATERIAL | Fixed. Abandoned PREPARE, failed load (no retry), start-up baseline, host cap, marker/pointer assertions; mislabelled test renamed. Mutation check: disabling the participant budget fails 3 tests, disabling the host cap fails 1 |
| E5 restricted default untested at host level | MATERIAL | Fixed. Web-host test on defaults (one activation, rollback refused RESTART_REQUIRED with journal/marker/head unchanged and G2 still served, restart, rollback succeeds); start-up refusal tests (opt-in under production trust; unknown value) |
| E6 dev-trust gate is a config boolean | MINOR | Open → [CODEX]: installer/release-profile check rejecting `DevelopmentTrust=true` |
| E7 public setter | MINOR | Fixed (`init`) |
| E8 503 flag narrow/non-atomic | MINOR | Accepted as is (benign; another cause correctly takes precedence) |
| E9 reconnect path not used in production | MINOR | Accepted; record wording: LoadHead is start-up only, a refused head leaves the old slot resident until restart |
| E10 model-only transition counts as a change | MINOR | Accepted as conservative; documented |
| E11 _prepared cleared before limit check | MINOR | Harmless; unchanged |

**Verification of 15c4cf9f:** R1 unit tests 17/17; full Release suite (`run_r1_suite.ps1`, clean worktree, disposable
`v3r2_r1suite` databases created and dropped) **971/971 pass, 0 skipped**, including the three new web-host tests.

**Fable differential re-review of 15c4cf9f** (2026-12-14): E1–E5 resolved — "the load bound is now enforced at two
independent levels, and I found no remaining path to a second non-current generation load in restricted mode"; seed
pair correct; no deadlock. New findings, fixed in **22475218**:

| Item | Severity | Disposition |
| --- | --- | --- |
| N1 unservable start-up slot burns the host cap at start-up → recovery activation permanently refused (lockout) | MATERIAL | Fixed. `GenerationHost.ExemptStartupLoad` exempts the start-up key's load once when no start-up slot was installed; test |
| N2 OPEN without PREPARE (OnPrepare null) reserved twice and refused the legitimate change | MINOR | Fixed. `LoadFromDisk(reserved: true)` from Open; test (mutation-checked) |
| N3 retry of the same target after an aborted transaction reports PREPARE_FAILED, not RESTART_REQUIRED | MINOR | Accepted, documented: fail-closed, code misleading only; [CODEX] may prefer host-cap → RESTART_REQUIRED mapping |
| N4 RestartRequired true after a successful uncommitted PREPARE | MINOR | Accepted, documented ("budget consumed") |
| Test gaps: 503 `restart_required` body at the web host, MODELS-target change, concurrent same-pair PREPARE | — | Open; listed for the next pass |

**Verification of 22475218:** R1 unit tests 19/19; full Release suite **973/973 pass, 0 skipped**.
