# Integration verification of `claude/v3-integration` at eb33cf5b (2026-12-08)

Owner directive (second, 2026-12-08), integration items 1 and 2, run after the E: floor was restored (E: 28 GiB free).

## Setup

**Code.** A detached checkout of eb33cf5b10b182f45d416bd882dd459c75c228a4 at `<SCRATCH>/int-eb33cf5b`. Nothing in it
was edited.

**Database.** The private development cluster (127.0.0.1:55499, `<DATA>/pg/data`, PostgreSQL 18), used through the
repository's own harness `app/b1/bench/local/c16_ir_dbtests.ps1`.
- Connection base `c16mkr1_base`; credentials only in the process environment.
- Each database test creates and drops its own prefixed disposable database.
- `MidTransferWithdrawalTests` needs a second database (`<base>_xfer`), which the app role may not create. The cluster
  superuser created `c16mkr1_base_xfer`, owned by the app role, for the run and dropped it afterwards
  (`DROP … WITH (FORCE)`).
- No operational database, installation or service was touched (`mimamsa_b1*` untouched).

**Repository-layout tests.** `MIMAMSA_TEST_SITE` and `MIMAMSA_TEST_MAP` point at the synthetic fixture site
`<DATA>/ir-syn`. These are the "out-of-repo layout" dependencies of the 25 tests that had failed earlier.

## Results

| Run | Configuration | Result |
|---|---|---|
| full suite, harness as written | Debug | 653 / 655 passed; 2 failed (below) |
| `MidTransferWithdrawalTests`, with `_xfer` database | Debug | 1 / 1 passed |
| `C16S3dSwapTests.ARollbackSwap…`, ×2 | Debug | failed both times |
| the same | Release | passed |
| **full suite, both disposable databases** | **Release** | **655 / 655 passed**, 0 skipped |

**Earlier baseline:** 545 / 627 passed with no test database (57 DB-dependent and 25 layout-dependent failures). The
total differs by 28 because tests that previously threw in their class setup are now enumerated.

**Release is the configuration every CI workflow uses** (`app-ci.yml`, `app-windows-poc.yml`, `c16-s3c-install.yml`
run `dotnet test -c Release`).

## Finding (for review, not fixed)

`C16S3dSwapTests.ARollbackSwapServesThePreviousGenerationAgainAndReleasesTheNewOne` asserts, through a
`WeakReference`, that the rolled-back-from generation has been collected.
- In a Debug build the JIT extends local lifetimes, so the reference stays alive and the assertion fails
  deterministically. In Release it passes.
- This is a test-robustness issue: the assertion is build-configuration dependent. It is not evidence that the
  generation leaks in the shipped (Release) build.
- The test already takes its `WeakReference` through a `NoInlining` helper (`WeakCurrent`). The surviving strong
  reference is most likely a Debug-extended temporary in the test body: the `Transition` to G2 and the
  `rig.Host.Current!` read that follows it.
- **Suggested remedy, for the owning stream:** move the G2 steps, from the transition through the assertion, into a
  `NoInlining` helper as well. Not changed here: integration edits only what the merges require.

## Item 3: real-corpus and MIML fingerprint tests

Same checkout. Python `<DATA>/venv` (3.13, PyMuPDF 1.26.6, jsonschema). Private locations are given as placeholders: per
the C2 review, these paths are never committed.

| Suite | Held material supplied | Result |
|---|---|---|
| `tests/test_v3_c1_army_rule_records.py` | `MIMAMSA_C1_HELD_TEXT` = held Army Rules 1954 text | **34 / 34 passed**; earlier 33 passed, 1 skipped |
| `tests/test_legal_audit_v3_c2.py` | `MIMAMSA_HELD_CORPUS` = held corpus `data/`; `MIMAMSA_PRIVATE_UNITS` = private manual units | **129 / 129 passed, 0 skipped**; earlier 99 passed, 30 skipped |
| `miml_store.py verify` | `MIMAMSA_MIML_STORE` = the private store on C: | objects_ok 16, objects_bad 0, originals admitted 8 of 8 |
| `tests/test_miml_*` (C4) | the store, with fingerprints built (below) | 42 passed, **1 failed**: `test_no_manual_shingle_in_tracked_files` |

**Fingerprint build.** The store had no `fingerprints.json`, so the scan test had never actually run.
- Built with `miml_leak_guard.py build` in the private store. The key is random; the tool prints counts only, and no
  text left the store.
- **Without public subtraction:** 417,014 fingerprints; the scan of 4,402 tracked files gives 1,459 findings. Most are
  Army Act and Army Rules text, which the Manual reproduces.
- **With the documented subtraction** (`--public` held `data/sections`, `data/text`, `data/text_ocr`): 260,875
  fingerprints; **287 findings in 125 files**. The scan caps at 5 per file, and reports locations and fingerprint ids
  only.
- **Not yet subtracted:** the C4 recipe's fourth input, "acquired judgment texts". Its local location was not
  established.

**Where the 287 findings are:**
- **77 files predate V3** and have been on `main` since November 2026: WS-C-MML crosswalks and paragraph index
  (MML-indexing registers by design); C12/C13 forms registry and transcriptions; PILOT-01 and CALIBRATION findings;
  C8 gazette evidence; statutory registers.
- **48 files are V3:** 47 C1 Army Rules section records, plus `V3-C2/fixtures/fable_e9c5777f/candidates.json`.

**What this shows.** These are 12-word keyed shingle matches against Manual text after removing the held statute
text. They are not a classification.
- Likely benign causes:
  - statute wording in another version or OCR form than the held text (e.g. amended rule text the Manual prints);
  - official form text the Manual reproduces;
  - short quotations in registers built to index the Manual.
- Telling these apart from real Manual wording needs the C4 disclosure process: its region and class review, or an
  authorised reader of the private text. Integration does not have that.
- **The strict C4 disclosure check, the acceptance gate that was used, is unaffected:** 0 failing at both tips.

**Not done (stopped, not escalated into edits):** no tracked file was changed or removed. **Decision needed from the
owner or C4 reviewer:**
1. classify the 125 files: subtract further public sources, accept as quotation, or remediate;
2. then decide whether the fingerprint test becomes a gate.
`fingerprints.json` stays in the private store for that review.

**Correction (2026-12-08, later):** "the strict C4 disclosure check … 0 failing at both tips" above was the result
over each merge's **changed files**. Over the whole revision, C4's index gives 8 failing PASSAGE files: pre-V3 forms
registers. After the comparison set was completed (the 1954 Gazette facsimile with its appendix forms, and others),
the rebuilt index gives 0. The 12-word residue (941 matches, 93 files) is referred to the C4 reviewer; see
`MIML_DISCLOSURE/REFERRAL_C4_2026-12-08.md`.

## Remaining integration items

Items 4–7 of the directive:
- integrated S5–S9 verification;
- an isolated research installation;
- safeguard verification;
- application integration preparation.
