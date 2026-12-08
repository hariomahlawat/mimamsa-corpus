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

## Remaining integration items

Items 3–7 of the directive:
- real-corpus and MIML fingerprint tests;
- integrated S5–S9 verification;
- an isolated research installation;
- safeguard verification;
- application integration preparation.
