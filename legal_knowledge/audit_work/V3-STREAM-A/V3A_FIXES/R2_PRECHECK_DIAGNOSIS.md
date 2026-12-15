# R2: Diagnosis of the mkr2e S4 pre-check refusal, and the fixes (2026-12-10)

**Context.** The coordinator's full gate pre-check of Stage 1 candidate `6c85fbf4` (spec `mkr2e`) ran as follows:
- S0–S3 were published.
- The S2 reconcile passed.
- S4 refused with `BUILD_MIML_PRECHECK_FAILED`: "22450 manual-disclosure finding(s) in the release tree".
  - 20 `NOT_SCANNED_UNREADABLE` were shown, including `RELEASE.json`.
  - 7 PDF timeouts.
  - No `S4.partial` remained afterwards.

**Owner instruction.** Diagnose first, changing no gate, threshold, oracle or pin. Then fix RC2, RC3 and add the build-root lock, as relayed by the coordinator.

**Branch.** `claude/v3-stage1-mkr2e`, on top of `6c85fbf4`. Not pushed.

Local paths below use placeholders: `<BUILD>` is the build drive folder and `<SCRATCH>` the scratch folder.

## 1. Findings

The 22,450 were **not** disclosure findings. They were gate mechanics.

The same S4 tree, scanned standalone by the same gate code against the same store, **PASSES**:
- 22,472 files and 22,477 units;
- 0 findings;
- 5,129 of 5,129 PDFs extracted, 67,764 pages, 0 failures;
- the 9-gram diagnostic shows 6 SHORT runs, none at SENTENCE or PASSAGE length;
- run time 714 s with 2 workers.

That PASS needed a scratch-only surrogate workaround, which is the RC2 fix below.

Breakdown of the original refusal. The gate scans files in sorted Windows path order, which is case-insensitive.

| Files, in scan order | Count | What happened |
| --- | --- | --- |
| `CHANGES.json`, `corpus-v2/` (7), `data/` (7) | 15 | read and scanned; 0 findings |
| `originals/`: the first 7 PDFs | 7 | read and queued to the PDF pool; then `PDF_TIMEOUT` (the workers never answered) |
| every remaining file | 22,450 | `NOT_SCANNED_UNREADABLE`, "file could not be read": the tree had been deleted |

The 22,450 break down as:

| Class | Count |
| --- | --- |
| `originals/*.pdf` | 5,122 |
| `registers/` | 10,144 |
| `text/` | 7,181 |
| `research/` | 2 |
| `RELEASE.json` | 1 |

`MANUAL_SHINGLE`, `MANUAL_PASSAGE_9GRAM` and `MANUAL_FILE_COPY` were all 0. The totals check out: 15 + 7 + 22,450 = 22,472 files. `RELEASE.json` was listed first only because the refusal details sort findings case-sensitively. In the scan it was the 15,288th file.

### RC1: the driver script re-executed the whole build in every PDF worker

- **Cause.** The gate's PDF pool uses multiprocessing *spawn*. A spawned child re-imports the parent's main *script* as `__mp_main__` and runs its top-level code with the same `sys.argv`.
  - The pre-check driver had no `if __name__ == "__main__":` guard, so every worker started a full build on the same out-root.
  - Each child build's `engine.run` deleted every `*.partial`, including the S4 tree being scanned. That made every later read fail.
  - Each child then rebuilt S4 and started its own gate, whose workers did the same again. The parent's queued PDF jobs never got an answer, so each one hit the 300 s timeout.
  - `python -m mimamsa_kbuild` is not affected, because multiprocessing never re-runs a `__main__` module.
- **Fix.** The coordinator has guarded the driver.
  - Hardening, this commit: an exclusive **build-root lock**, `<build_root>/.kbuild.lock`, taken before the start-of-run cleanup.
  - A concurrent or nested build now refuses with `BUILD_ROOT_LOCKED`. It deletes nothing and does not overwrite the holder's `BUILD_RECORD.json`.
  - The lock is an OS lock held on an open handle (`msvcrt.locking` on Windows, `fcntl.flock` elsewhere), so it dies with its holder.
  - A lock file left by a dead holder is re-acquired. The previous holder is recorded in `BUILD_RECORD.build_lock`, so the takeover is never silent.
  - A live holder can never be displaced, whatever its holder record claims (PID, age, host).
  - The file is never deleted.

### RC2: a P4 gate crash on lone UTF-16 surrogates

- **Cause.** With the driver guarded, the pre-check stopped with an uncaught `UnicodeEncodeError` at `_Scanner.stream`, at `text.encode("utf-8")`. It reproduces identically when the gate runs standalone outside the build.
  - 109 originals carry a NUL character inside a UTF-16 Info-dictionary string. In the sampled files that string was `/Producer`.
  - MuPDF emits the NUL as modified UTF-8 `C0 80`. PyMuPDF surrogate-escapes those two bytes to `\udcc0\udc80`.
  - All 109 are in `#meta` streams, with exactly 2 lone surrogates each. No page text or annotation stream contains any.
  - The original run never reached this point, because RC1 meant no PDF finished extraction there.
- **Fix: gate version `miml-release-gate-3`.**
  - Lone surrogates in extracted PDF segment text are replaced with U+FFFD before scanning. This is the `errors="replace"` convention that text units already use.
  - They are counted in `pdf.lone_surrogates_replaced`, and each affected unit is listed in `pdf.lone_surrogate_units`.
  - Any other exception inside the scan, the pool drain or the discrepancy step is now a fail-closed refusal: `MIML_GATE_UNVERIFIED`, or `MIML_GATE_FAILED` when findings exist. It records `internal_error = {type, phase, file}`. The exception message is never recorded.
  - Thresholds, checks, the fingerprint and index pins, and the worker limits are unchanged.

### RC3: no evidence survived a refusal or a crash

- **Cause.**
  - On a gate refusal the build kept only the first 20 findings and the first 20 PDF failures, inside the refusal details. The full report was never written.
  - The tree in `<sid>.partial` is deleted by the next run's cleanup. In the original run, RC1's child builds deleted it while the scan was still running.
  - A crash that was not a `BuildRefused` left `BUILD_RECORD.json` with no `outcome` at all.
- **Fix.**
  - Before refusing at S4 (the pre-check) or S8, the full gate report is written atomically to `<build_root>/refusals/<sid>-MIML_GATE_REPORT.json`.
    - It holds counts by check, by path class × check, and PDF failures by class × reason.
    - Finding `detail` is withheld, because it carries hash prefixes and fingerprint ids.
    - The startup cleanup never touches it.
  - The refusal details gain `MIML_GATE_REPORT` (the evidence path), `MIML_COUNTS_BY_CHECK` and `MIML_COUNTS_BY_CLASS`, placed before the unchanged 20 + 20 samples.
  - If the evidence cannot be written, the refusal still stands and says `MIML_GATE_REPORT_NOT_WRITTEN`.
  - `cli.run_build` records `outcome: "CRASHED"` and `crash: {type, stage}` on any other exception, without the message, then re-raises.

## 2. Tests added

**`tests/test_miml_release_gate_surrogates.py`** (8 tests). The fixture PDFs reproduce the corpus case: a UTF-16 `/Title` containing a NUL. Each test first asserts that extraction really yields lone surrogates, which was the input that crashed gate 2.
- The version is gate 3.
- Metadata with lone surrogates passes, with counter 2 and the unit listed.
- A clean PDF reports 0.
- A 12-word shingle split by the NUL *between* words is still caught as `MANUAL_SHINGLE`.
- A NUL *inside* a word: not caught by gate 3; under gate 4 it is caught by the deleted form (test updated; see section 3a).
- An internal exception gives UNVERIFIED with `internal_error`; with findings present it still gives FAIL; the CLI exit code is 2.

**`app/kbuild/tests/test_r2_precheck_diagnosis.py`.**
- The S4 refusal persists the full report. The counts, the detail withheld, no canary words, the details order and the `BUILD_RECORD` reference are all checked, and the evidence survives the next run.
- S8 refusal writes evidence.
- Unwritable evidence still refuses.
- Counts by class.
- A crash is recorded as `CRASHED` with type and stage, and no message.
- A held lock refuses and deletes nothing, and the holder's record is not overwritten.
- A live lock is never stolen, even with a forged dead-PID record.
- Another process's lock refuses; after that process is killed, the lock is recovered and the recovery is recorded.
- The build records the lock and releases it.

## 3. For Codex: RC2 semantics (P4)

1. **Where.** The replacement is applied in `_Scanner._done` to every PDF segment (page text, annotation/form text, metadata), before `stream()` and before `matched()`, which feeds the PDF-versus-derived-text discrepancy check. Embedded files are bytes and are scanned as before. Text units are unchanged.
2. **Equivalence claim.** Both tokenisers use `[a-z0-9]+` on lowercased text: `miml_leak_guard.WORD_RE` for the 12-gram check and `miml_disclosure_check.WORD_RE` for the 9-gram check.
   - A lone surrogate, U+FFFD and any other non-ASCII-alphanumeric character are all word separators.
   - So replacing them changes no token and no line, and the findings equal what a tokeniser would give on the raw string if it could encode it.
   - Please check this claim.
3. **What gate 3 did not catch (now closed by gate 4, section 3a).** A surrogate (here, a NUL) *inside* a word splits that word in two, so under gate 3 a shingle that is only intact if the word is rejoined is not caught. The owner approved the union scan on 2026-12-10, and gate 4 catches this case.
4. **Internal errors.** `except Exception` around the scan loop, around `finish()` and around `discrepancy()` turns an error into a refusal; `KeyboardInterrupt` and `SystemExit` still propagate.
   - Findings already collected are reported. FAIL takes precedence over UNVERIFIED.
   - `internal_error` records only the exception type, the phase and the file being walked. The message could contain extracted text, so it is never recorded.
   - Before this change, the same exceptions crashed the build. Both outcomes fail closed. Nothing that previously refused now passes.
5. **Version.** `GATE_VERSION` was `miml-release-gate-3` on `2127a5c5` and is `miml-release-gate-4` from branch `claude/v3-r2-gate4` onwards. No spec, plan, index pin or committed expectation pins the gate version: it is recorded in the gate report and in `MIML_PRECHECK.json`, and the S4 and S8 records must match each other. No spec pin changed.

## 3a. For Codex: gate 4, the two-representation union rule (owner approval 2026-12-10)

1. **Which units are scanned twice.** Every other unit is scanned once, exactly as in gate 3.
   - A PDF stream (page text, annotation/form text or metadata, assembled as one text per stream) that contains a lone surrogate or U+FFFD.
   - A text unit that is not binary and either is not valid UTF-8 or contains U+FFFD.
     - Text units can carry the same malformation: invalid bytes, including an encoded lone surrogate (`ED A0 80`), decode to U+FFFD under `errors="replace"`.
     - A top-level PDF's raw bytes, when the binary heuristic does not classify them as binary, also qualify. That costs an extra scan and changes no finding.
2. **The two representations.**
   - *Replaced*: the gate 3 text. For PDFs, lone surrogates become U+FFFD. For text units, the `errors="replace"` decode.
   - *Deleted*: lone surrogates, invalid UTF-8 bytes and U+FFFD are all removed, and nothing else changes.
     - Whitespace and real separators stay. So `word<space><malformed>word` becomes `word word`, still two words.
     - Malformed characters are never line breaks, so line numbers are the same in both forms.
3. **The checks run on both:** the 12-word residue (`MANUAL_SHINGLE`), the structural checks, the manual file-hash check on the representation's bytes, and the 9-word index.
4. **The union.**
   - Findings are de-duplicated on `(path, line, check, detail)`. A finding found in both forms is reported once, with `representations: ["deleted", "replaced"]`. Otherwise the list names the one form that found it.
   - For the 9-gram check, the unit's run is the longer of the two forms (replaced wins a tie). A `MANUAL_PASSAGE_9GRAM` finding lists every form whose longest run reaches the threshold.
   - Nothing found in the replaced form is ever dropped, so gate 4 can only add findings to gate 3.
5. **Public-source subtraction.**
   - Subtraction is not a scan-time step. It is built into both private artifacts at index build, per token window: the 12-word residue holds manual windows that occur in no public text, and the 9-word index holds manual grams minus public grams.
   - **The rule implemented:** a window found in either representation is a finding if and only if that window is in the subtracted artifact.
   - A public passage therefore stays subtracted in each form where its tokens equal the public text's tokens. In the deleted form a split public word is rejoined, so it matches the public text exactly and stays subtracted. In the replaced form the split pieces are not manual words at all.
   - The rule can add a finding only for a window that the manual contains and no public text contains. That is a true manual-only window, so it cannot relax anything.
   - **The stricter choice, flagged.** A looser alternative would be "a passage public in either form is exempt in both". That would need a scan-time public inventory, which the gate deliberately does not hold, and it could hide a manual-only window. It was not implemented.
6. **Counters** in the new `malformed_text` report block:
   - `units_scanned_twice`;
   - `text_units_malformed`;
   - `pdf_streams_malformed`;
   - `findings_in_both`;
   - `findings_only_in_replaced`;
   - `findings_only_in_deleted`.

   `pdf.lone_surrogates_replaced` and `pdf.lone_surrogate_units` are kept from gate 3.
7. **Synthetic adverse tests** (`tests/test_miml_release_gate_gate4.py`). Each case below is now caught, or behaves as stated:

   | Case | Result |
   | --- | --- |
   | Surrogate inside a word, splitting a 12-word shingle | caught, deleted form only |
   | `word<space><surrogate>word` | caught once, in both forms; the words are not joined |
   | Surrogate as the only separator | caught by the replaced form; the union never relaxes |
   | Invalid UTF-8, or a genuine U+FFFD, inside a word in a text unit | caught, deleted form only |
   | Invalid byte after a space | caught once, in both forms |
   | A 50-word 9-gram passage split inside a word | fails by the deleted form only |
   | Genuine separators (tab, NBSP, hyphen, em dash, double space) | caught exactly as before, scanned once |
   | A word split by a real space | not rejoined, so it passes |
   | Clean input | no `representations` field, all counters 0 |
   | 9-gram SHORT/SENTENCE/PASSAGE classes on clean input | unchanged |
   | A public passage split inside a word (PDF and text) or between words | still subtracted, so it passes |
   | A manual-only passage in the same store (control) | still fails |

8. **Scratch comparison** with the gate 3 code (`2127a5c5`) on synthetic trees without malformed characters (a clean tree, and a tree with 12-gram, 9-gram and separator findings): the reports are byte-identical apart from `gate_version` and the new `malformed_text` block.
   - In the findings tree, a top-level test PDF's raw bytes were invalid UTF-8 and were scanned twice, with no change to any finding.

## 4. Results on this commit

| Check | Result |
| --- | --- |
| kbuild suite (`app/kbuild/tests`) | 481 passed, 1 skipped, 1 failed in the full run. The failure was the new cross-process lock test: the test's own child dropped its lock object, and the venv launcher PID was asserted instead of the interpreter's PID. After a test-only fix that module passes 9/9, giving 482 passed, 1 skipped in total. |
| Gate, reconcile and P2 tests (the part A set plus `test_miml_release_gate_surrogates.py`) | 111 passed, 1 skipped (the earlier 103 plus the 8 new) |
| Spec, fetch plan, index pins, thresholds, oracles | unchanged. The S1 code inventory covers `app/kbuild` and `tools/legal_audit`, so S1 and every later stage of an existing build root re-run. |

The disclosure check (`--require-index`) runs on the commit that adds this record. Its result is in the coordinator handoff, not in this file, because this file is part of the checked tree.

## 5. Evidence (scratch, not committed)

All in `<SCRATCH>/v3r2_precheck/`:
- `precheck.log`: the original run.
- `diag_spawn_reexec.py`: the spawn re-execution demonstration.
- `diag_s4_rerun.log`: the guarded driver, showing the RC2 crash in the build.
- `standalone_unpatched.log`: the same crash standalone.
- `standalone_gate_report.json` and `surrogate_units.json`: the PASS with the workaround, paths and counts only.
- `diag_breakdown.py`.
