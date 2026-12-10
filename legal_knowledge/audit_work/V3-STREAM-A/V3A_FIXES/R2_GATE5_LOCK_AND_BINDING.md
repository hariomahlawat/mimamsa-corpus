# R2 gate-5: whole-transaction build lock (C1) and release binding (C4) (2026-12-10)

**Context.** Codex HOLD on `d7277a5d`, findings C1 and C4. Branch `claude/v3-r2-gate5` (from `d7277a5d`). This record
covers the build side only (`app/kbuild`). The gate tool (`tools/legal_audit/*`) was not changed by this work. No
threshold, oracle, pin, spec or existing refusal was relaxed.

Local paths use placeholders: `<REPO>` the repository, `<DATA>` the data drive folder, `<SCRATCH>` the scratch folder.

## C1. One build-root lock for the whole build transaction

**Finding (essence).** A contender could take the lock while the holder was writing the final `BUILD_RECORD.json`
(BUILT, REFUSED and CRASHED paths), because `engine.run` released the lock before `cli.run_build` wrote the record.

**What changed.**

| Where | Change |
| --- | --- |
| `app/kbuild/mimamsa_kbuild/cli.py:68-118` (`run_build`) | Takes the lock itself, after the write-free spec check and **before** anything else is written. It holds it through `engine.run` (start-of-run cleanup, stages, refusal evidence), the final evidence reads (`_miml_record`, `_observed`) and the atomic `BUILD_RECORD.json` replacement in the `finally`, then releases it (line 118), on every outcome. Acquisition is outside the record-writing `try`, so a contender refused `BUILD_ROOT_LOCKED` raises before any write: no record, no `refusals/` file, no stage or partial directory. A caller may hand in an already-held lock (`lock=`); a lock that is not held, or is for another build root, refuses `BUILD_ROOT_LOCK_INVALID` (line 91). |
| `cli.py:400-416` (`main`, `build`) | A valid spec takes the lock **before** `ensure_dev_key` and the accelerator build, so a CLI contender also writes nothing (no `dev-keys/`, no `tools/`). |
| `engine.py:52-56`, `:160-176` | `BuildContext.build_lock` (the held transaction lock) and `stages_ran`. `engine.run` uses the held lock and acquires its own lock only when called without one (direct callers). `engine.run` no longer creates the build root before locking; `acquire()` does it. |
| `engine.py:203` | `ctx.stages_ran` records the stages published in this invocation. |
| `buildlock.py:36, 72-90` | The holder record gains `run_id` (a random id per acquisition); `lock.holder` and `lock.held` are exposed. `record()` is unchanged. |
| `BUILD_RECORD.json` | `build_lock = {file, stale_lock_recovered, previous_holder?, holder: {pid, host, build_id, run_id, acquired_at}, scope: "whole_transaction"}` and `stages_ran_this_run`. |

**Attribution.**
- A record is attributable to exactly one run through `build_lock.holder.run_id`.
- A killed attempt leaves its holder record in `.kbuild.lock`. The OS drops the lock when the process dies. The next build re-acquires the lock and records the killed attempt as `previous_holder` (with its `pid` and `run_id`), with `stale_lock_recovered: true`.
- A killed attempt never writes a record, so the prior `BUILD_RECORD.json` stays byte-identical.

**No new reason codes**, apart from the defensive `BUILD_ROOT_LOCK_INVALID` (a programming error). `BUILD_ROOT_LOCKED` is unchanged.

**Tests: `app/kbuild/tests/test_r2_gate5_lock_transaction.py` (5 tests).**
- Real subprocesses with a file barrier. A child script with an `if __name__ == "__main__"` guard replaces the stages with one-file stubs; S9 decides the outcome.
- A test seam in the holder child only wraps `cli.write_atomic`. It stops inside the `BUILD_RECORD.json` replacement until the test writes `go`.

| Test | Proves |
| --- | --- |
| `test_contender_in_the_final_record_window_is_refused_and_leaves_no_evidence[BUILT/REFUSED/CRASHED]` | (a) While the holder is inside the final write window, a `run_build` contender process **and** a `python -m mimamsa_kbuild build` contender are refused `BUILD_ROOT_LOCKED` (exit 2). The out-root snapshot (every file hash and every directory) is identical before and after both contenders: no `dev-keys/`, no `tools/`. (c) The prior `BUILD_RECORD.json` is byte-identical during the window. After release, the holder's record is intact, with its outcome, its own pid and a new `run_id`. REFUSED: its `refusals/` evidence was written under the lock and is present. CRASHED: `crash = {RuntimeError, S9}`. The lock is free afterwards. |
| `test_killed_holder_is_recovered_and_attributed` | (b) A holder is killed (process kill) inside S5. While it lived, a contender was refused and changed nothing. (c) After the kill the prior record is byte-identical and its `run_id` differs from the killed attempt's; `S5.partial` and the killed holder record remain. The next build reports `stale_lock_recovered: true` and `previous_holder.pid`/`run_id` equal to the killed process and attempt, has a new `run_id`, and has cleaned `S5.partial`. A clean finish leaves no stale holder. |
| `test_engine_uses_the_held_transaction_lock` | In process: a probe at the `BUILD_RECORD.json` write cannot acquire the lock, so the lock is still held at record time; the engine did not take a second one. |

## C4. Release binding: fresh reconcile in the signing run, one reviewed gate implementation

**Finding (essence).** Require fresh pinned reconciliation for the signing run, and evidence tying the S4 and S8 gate
executions to the same implementation. Preserve the override refusal and the `decided_without_text` cross-list
controls.

### C4(1) Fresh pinned reconciliation in the signing run

- **Design.** `s8_sign` re-runs the reconciliation inside S8, in **every** signing run, after the gate and before anything is signed. It uses the same consumer as S2 (`s2_reconcile`: C4's tool in pinned mode, or the DEVELOPMENT fixture stub), the S0 binding and the same cache.
- **Implementation.** `miml_integration.signing_reconcile` (`miml_integration.py:670`), called at `stages.py:1364`:
  1. It first checks the S2 accepted record against the S0 binding (`s2_record_issues`, `:657`): `binding_sha256`, `corpus_revision` and `corpus_repo` must match, the record must be a PASS, and the S2 raw report must still hash to `report_sha256`.
  2. It then reconciles afresh.
  3. A FAIL or UNVERIFIED refuses `BUILD_PUBLIC_INVENTORY_NOT_RECONCILED` (stage S8).
  4. A PASS must equal S2's accepted PASS on `record_kind`, `binding_sha256`, corpus repo and revision, `tool`, `tool_sha256`, `corpus_tree_sha256`, `inventory_source`, `report_sha256`, `result` and `counts`.
- **New reason code** `BUILD_RECONCILE_NOT_FRESH`, raised when the S2 record is not bound to S0 or the fresh PASS differs from S2's.
- **Outputs.** `S8/MIML_SIGNING_PUBLIC_RECONCILE.json` (raw report) and `S8/MIML_SIGNING_RECONCILE.json` (record). Both are stage outputs chained in the S8 manifest, never shipped. The reconcile report is deterministic, so a resumed S8 reproduces identical outputs.
- **Why re-run at S8 rather than refuse a reused S2** (the brief's example):
  - Refusing would refuse every resume after S2 that reaches signing. The resume contract and its existing tests (`test_kbuild.py`: tampered S6, killed S7, `--from S8`, smuggled S4 file) would break.
  - The re-run gives the signing run a reconcile performed in that run against the pinned inputs whatever was reused, and it also catches a corpus or inventory change after S2.
  - `BUILD_RECORD.stages_ran_this_run` and `stages_reused` still show whether S2 itself ran. **Codex to decide** (see "Open choices" below).
- **Order.** The gate runs before the reconcile, so the existing S8 gate refusals keep their codes (`test_v3a05_miml_gate.py`).

### C4(2) Gate implementation identity at S4 and S8

- **Computing the identity.** `miml_integration.gate_implementation(gate, sid)` (`:577`) starts from the **imported** gate module object. It follows every `import` / `from … import` (module level and inside functions; AST) to modules in the gate's own directory (`tools/legal_audit`).
  - Each module's sha256 is computed from `sys.modules[name].__file__`, the imported file. A not-yet-imported module of that directory is imported first, so the path is again the imported one.
  - A gate-directory module name that resolves to another file refuses (`GATE_MODULE_SHADOWED`).
  - Identity = sha256 of canonical `[GATE_VERSION, [(module, repo-relative path, sha256)…]]`, plus the module list. On `d7277a5d`+gate-side work it covers `miml_release_gate`, `miml_surfaces`, `miml_disclosure_check`, `miml_index_pin`, `miml_leak_guard` and `miml_store`.
  - The first identity per process is remembered. If the files change afterwards (the code on disk would no longer be the code in memory), it refuses.
- **Recording (build side, gate tool unchanged).**
  - `stages.miml_disclosure_gate` (`stages.py:1297-1324`) computes the identity before and after `run_gate`, refuses on change, and adds `gate_implementation` to the report it returns. It is also added to the refusal evidence.
  - `miml.precheck` stores it in `S4/MIML_PRECHECK.json` (`miml_integration.py:551`) and refuses if it is missing or malformed.
  - S8 writes it in `S8/MIML_DISCLOSURE_GATE.json`.
- **Checks.**
  - At S8, before the gate (cheap) and on the report after it (`stages.py:1349-1357`), the S8 identity must equal the S4 pre-check's.
  - At S9 (`stages.py:1396-1399`) the S8 report's identity must equal S4's.
  - **New reason code** `BUILD_GATE_IMPL_MISMATCH`, with details `GATE_IMPL_MISSING`, `GATE_IMPL_DIGEST`, `GATE_IMPL_VERSION`, `GATE_IMPL_MODULE` (path) and `GATE_MODULE_SHADOWED`.
- **Binding.** `S8/SIGNING.json` gains `miml_release_binding` (`stages.py:1379`):
  - `binding_sha256` and `corpus_revision`;
  - `gate_version`;
  - `gate_implementation_sha256` (S8) and `s4_precheck_gate_implementation_sha256`;
  - `precheck_tree_digest` and `s8_gate_report_sha256`;
  - `s2_reconcile_report_sha256` and `signing_reconcile_report_sha256`.

  `BUILD_RECORD.miml` gains `s8_gate_implementation` and `signing_reconcile`; `precheck` now carries `gate_implementation` (`cli.py:140-158`). These sit where the other MIML digests are bound: the S0 binding, the stage-manifest chain and `BUILD_RECORD.miml`.
- **Not inside the signed `SHA256SUMS`.** The S8 gate scans the exact S7 tree that is signed, so a gate-run digest cannot sit inside the tree it scans. `SIGNING.json` is an S8 stage output, chained in the S8/S9 manifests. **Codex to decide** whether a release-manifest field is wanted (see "Open choices" below).

### C4(3) Preserved controls

- `BUILD_MIML_OVERRIDE_REAL_SOURCE` and the `decided_without_text` cross-list rule are unchanged.
- The signing-run reconcile goes through the same `s2_reconcile` → `reconcile_tool` → `_override` path, so a real-source override is also refused at S8.

**Tests: `app/kbuild/tests/test_r2_gate5_release_binding.py` (12 tests).**

| Test | Proves |
| --- | --- |
| `test_signed_build_binds_one_gate_implementation` | S4 and S8 identities are equal and include `miml_release_gate.py` and `miml_surfaces.py`. Every module digest equals the hash of the imported `__file__`, and the identity digest recomputes. `SIGNING.json` binds the binding, both gate identities, the tree digest, the gate report hash and S2 = fresh reconcile hashes. Signing files are not shipped. `BUILD_RECORD.miml` carries them. |
| `test_resumed_signing_run_reconciles_fresh_and_reproduces` | `--from S8` (S2 reused) reconciles in S8, builds, and the S8 reconcile record is byte-identical. |
| `test_stale_reconcile_refuses_signing[...]` | The corpus or inventory changed after S2. A changed PASS refuses `BUILD_RECONCILE_NOT_FRESH`; a FAIL refuses `BUILD_PUBLIC_INVENTORY_NOT_RECONCILED`, both at S8, with nothing signed and the record REFUSED. |
| `test_s2_record_not_bound_to_s0_is_not_fresh` | Binding, revision, report-hash and result mismatches; `signing_reconcile` refuses before running anything. |
| `test_s8_refuses_a_gate_implementation_other_than_s4s` | A different S8 identity refuses `BUILD_GATE_IMPL_MISMATCH` at S8 before the gate runs, with digest and module details. |
| `test_s9_refuses_a_gate_implementation_other_than_s4s` | The S9 check refuses. |
| `test_gate_impl_issues_rules` | Matched passes; missing, malformed, digest, version and module differences are reported. |
| `test_precheck_without_an_implementation_identity_refuses` | The S4 pre-check refuses a report without an identity. |
| `test_changed_gate_files_after_import_refuse` | Files changed after import refuse. |
| `test_override_real_source_still_refuses_including_at_signing` | `BUILD_MIML_OVERRIDE_REAL_SOURCE` still refuses at S2, and also at S8. |
| `test_decided_without_text_cross_list_rule_unchanged` | Listed: accepted. Not listed: refused. Count mismatch: refused. |

## Commands and results

All runs used `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q <files> --basetemp <SCRATCH>/gate5-pt/<x>`, from `app/kbuild`.

| Files | Result |
| --- | --- |
| `tests/test_r2_gate5_lock_transaction.py` | 5 passed |
| `tests/test_r2_gate5_release_binding.py` | 12 passed |
| `tests/test_r2_precheck_diagnosis.py tests/test_v3a05_miml_gate.py tests/test_r2_gate_integration.py tests/test_r2p4_miml_gate_pdf.py tests/test_kbuild.py` | 114 passed |
| `tests/test_build_inputs.py tests/test_r2_reconcile_inputs.py tests/test_r3_05_importer_lock.py tests/test_r2_gate5_lock_transaction.py` | 115 passed |

- No existing test was modified.
- The full suite was not run (the coordinator runs it).

## Open choices for Codex

1. **C4(1): re-run or refuse.** The reconcile re-runs at S8 in every signing run and must equal S2's accepted PASS. The alternative is to refuse `BUILD_RECONCILE_NOT_FRESH` whenever S2 was reused, which forces `--from S2` for every signing resume and breaks the resume tests named above.
   - Cost of the chosen design: one extra reconcile per signing run. Real-corpus duration is unmeasured.
2. **C4(1): order.** The reconcile runs after the gate, to keep the existing S8 refusal codes. Reconcile-first would fail faster when the reconcile is the cheaper step.
3. **C4(2): where the binding lives.** The gate identity is bound in `SIGNING.json`, the S4 and S8 stage outputs and `BUILD_RECORD`, not inside the signed `SHA256SUMS` or `KNOWLEDGE_RELEASE.json`. Putting a digest of a gate run into the tree that gate scans would be circular. If the site must see it, a signed sidecar would need a release-contract change.
4. **C4(2): what the identity covers.** The closure is the gate's own directory only; third-party libraries (PyMuPDF, psutil) are not hashed. The identity is not compared with an external "reviewed implementation" pin. It proves S4 and S8 ran the same code; that this code is the reviewed one rests on the S1 code inventory and the commit pin.
