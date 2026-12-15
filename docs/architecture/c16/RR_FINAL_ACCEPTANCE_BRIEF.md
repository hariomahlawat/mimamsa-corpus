# Cycle 16 — final acceptance brief (lexical development baseline)

Prepared 2026-12-06 for the owner and the independent reviewer, after the round-3 review ([#101 review 6209434212](https://github.com/hariomahlawat/mimamsa-corpus/pull/101#pullrequestreview-6209434212)). Branch `claude/c16-s4-integration`, corrected code head `fe544c04` (this brief, the register and the evidence follow in the documentation commit). The full record is the register, `docs/architecture/c16/CYCLE16_CORRECTIVE_ACTION_REGISTER.md` §2.3.

## 1. What is being asked

The owner's **lexical development acceptance** of the Cycle 16 baseline: MKR-1 (lexical search over the full development corpus), its importer, its activation and recovery, and the graph. That is all. The request does not cover semantic intelligence, operational commissioning or legal approval (§4).

## 2. Round-3 findings: what was done

Every finding has a reproduction that fails on the reviewed code, a targeted fix and a regression test. All reproductions were committed or run before their fixes.

| Finding | Scope | Correction | Test |
| --- | --- | --- | --- |
| R3-01 failure latch outside the guard | lexical activation | A keep-alive gate: each beat holds it from before the guard until its outcome is latched; BEGIN is committed under it. No BEGIN after a keep-alive failure | `R3_01_…` (barrier, no sleep); the 50 ms sleep in `IR101_01a_…` is removed |
| R3-02 recovery bypassed the site lock | lexical activation | Recovery's KNOWLEDGE pointer repair takes the site-operation lock; contended, it refuses and writes nothing | `R3_02_…` |
| R3-03 PREPARE not bound to its channel | lexical activation | Preparation bound to the connection's session and to a PREPARE generation; teardown clears only its own session's preparation; an overtaken PREPARE is refused | `R3_03_…` ×3, real pipes |
| R3-04 manifest read-to-use; external-data graphs | development intelligence only | The manifest is read once and must hash to its signed entry. External-data graphs are refused at staging and at serving | `R3_04_…` ×3 |
| R3-05 single-importer lock: new sites, non-OFD POSIX | importer | Site root created and importer lock taken first; platforms without per-descriptor locks refused (`SITE_LOCK_UNSUPPORTED`) | `test_r3_05_importer_lock.py` ×3 |
| R3-06 first-beat diagnostic | operator semantics | Every refusal of a poisoned writer is `WRITER_POISONED` (exit 4); one exit-code mapping; B06 states the limits | `R3_06_…` (process level) |
| MKR1-GRAPH-01 condition | graph | Post-commit refresh failure: rows persisted, publish throws, retry refreshes. The host does not admit the target until success (start-up: 503; swap: slot refused) | `AFailedStatisticsRefresh…` |

The MKR-1 release of record was **not rebuilt**: no finding needed it.

## 3. Evidence at the corrected head

| Check | Result | Head |
| --- | --- | --- |
| Full-corpus operations journey (MKR-1 devbase → devdelta DELTA; switch, backup, restore, rollback, retention) | **376 / 376**, exit 0 | `fe544c04` |
| C# suite (Release, private PostgreSQL 18) | **646 / 646** | `bdb7a773` (later commits: parity harness and docs only) |
| Importer / importer parity / kbuild | **302 / 302**, **302 / 302**, **138 / 138** | `fe544c04` |
| R3 reproductions on the baseline | fail as expected (R3-01, 02, 03 ×2, 04 ×3, 05 ×3, 06) | seams `1151a829` / unmodified files |

Redacted test logs are in `app/b1/evidence/c16_ir/R3_*`. CI results for the pushed head are on PR #101 (they cannot be recorded in the commit they test).

## 4. Four separate decisions

| Decision | State after this round | What it would need |
| --- | --- | --- |
| **Lexical development acceptance** (this request) | Ready for the owner's decision once the reviewer confirms R3-01, R3-02, R3-03, R3-05 and R3-06 | Independent re-review of round 3; the reviewer's own runs (the 21 snapshot mutation cases, focused baseline/fixed reproductions) |
| **Semantic intelligence acceptance** | **Not requested. Semantic serving stays disabled.** | R3-04 confirmed; IR97-01 (c) web two-model / in-flight / rollback / restart evidence with truthful fallback; an external-data graph design (parse, constrain, bind loaded bytes) if such a model is ever needed; FG-MODEL-TRUST-PURPOSE and FG-CALIBRATED-SAMPLES. These do not block lexical acceptance |
| **Operational commissioning** | Not requested | Target host, restricted roles (graph table ownership or analysis by the owner), production trust and keys, OG-6 coordinated upgrade, supervised process termination in the runbook. Every FG/OG gate stays OPEN |
| **Legal approval** | Not requested; none implied | Competent legal review under `EVIDENCE_STANDARD.md` and `SOURCE_AUTHORITY_POLICY.md`; AUTH-LEDGER unchanged |

## 5. Conditions that remain on an accepted lexical baseline

- Lock platforms: Windows and Linux with OFD locks only (others are refused).
- Keep-alive: no promise of zero late heartbeats during an arbitrary I/O stall; a command is not globally time-bounded; process termination is the recovery unit (B06 §2).
- Model staging (development only): no arbitrary signed-media swap resistance beyond the manifest snapshot and per-file hashes; no power-loss durability claim; `MODEL_VERIFIED.json` is the serving boundary.
- Graph: the publisher must own the graph tables; statistics sampling is not a query-time guarantee.
- Independent re-runs outstanding (reviewer action): IR97-02 (d) / IR101-05 mutation cases.

## 6. Not done, by instruction

No merge, no gate closure, no Hugging Face upload, no corpus rebuild or consolidation, no change to acceptance oracles, no access to the protected holdout, no AUTH-LEDGER change, no production trust or key change, no Version 3.0 work (to follow acceptance of this baseline).
