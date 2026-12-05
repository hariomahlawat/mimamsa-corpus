# C16 Stage 4 site preparation (Tranche B): report

Branch `claude/c16-s4-site` from `claude/c16-stage4` (`fa69e18b`, PR #97). Draft PR #98 against `claude/c16-stage4`.
Owner authorisation of 2026-12-05: development work. **Not** production approval, full-corpus acceptance, contract
acceptance or permission to merge. No gate in `app/kbuild/config/GATE_STATUS.json` changed; no oracle, holdout,
AUTH-LEDGER, trust list or key changed; development keys and test data only; no HF access.

Level labels used: **FIXTURE** (unit and journey tests on fixture or synthetic data), **REAL-SAMPLE** (the real
290-document sample), **SYNTHETIC** (synthetic scale site), **DOCUMENT** (a document or proposal; nothing executed),
**PROPOSAL** (behind an off-by-default switch; not contract).

## 1. Results at a glance

| # | Item | Result | Level | Evidence |
| --- | --- | --- | --- | --- |
| 1 | S4-08: refuse a model release with an incompatible model-keyed pack | Implemented: `MODEL_RELEASE_PACK_MODEL_MISMATCH`, whole release refused, nothing staged or journaled; 11-case matrix fails on the pre-fix code and passes after | FIXTURE | §2; `refusal-matrix-prefix-code.txt`, `refusal-matrix-postfix.txt`; `C16S4ModelReleasePackTests.cs` |
| 1b | Release-as-shipped verification and the response boundary | Confirmed (code and tests); one new test covers model staging on a site with a local withdrawal | FIXTURE | §2.3 |
| 2 | C21 additive pooling extension | Proposal written; implemented behind `Mimamsa:Contract:Proposals:PoolingExtension=false`; off = byte-identical 2.1 behaviour and `cls` refused; on = CLS pack verifies and query pooling must match; enabled nowhere | PROPOSAL + FIXTURE tests | §3; `docs/architecture/c16/proposals/C21_POOLING_EXTENSION.md`; `C16S4PoolingExtensionTests.cs` |
| 3 | S4-07 holdout declarations | H-L, H-E5S and bge-m3 int8 `gate_rank` K=10 (EXPERIMENTAL, not for adoption) declared before any run; pinning, reporting, no holdout access; activation-mode proposal | DOCUMENT | `docs/architecture/c16/HOLDOUT_EVALUATION_PROTOCOL_S4.md` |
| 4 | CG-1 development load test | 1/10/25 users, 0 errors, 0 pool errors; p95 37.6 / 103.5 / 132.5 ms | REAL-SAMPLE (development, not acceptance) | §4; `LOAD_TEST.md`, `load-test-real-sample.json` |
| 4b | Load test on the 10k synthetic site | Not run: the site is no longer on the host | — | §4 |
| 5 | S4-05 offline install/restore runbook and kit | Runbook written; kit built and verified locally (1,406 files); journey run from the kit on the dev host (non-destructive) — see §5; no install, preflight, destructive or power-loss drill on the dev host | DOCUMENT + FIXTURE | §5; `docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md`; `kit-verify.json` |
| 6 | S4-06 calibration evidence path | Plan for full-scale and target-host evidence and the OD-C16-UNCALIBRATED-PRODUCTION decision record; no value approved | DOCUMENT | `docs/architecture/c16/CALIBRATION_EVIDENCE_PLAN.md` |
| 7 | CI | see §6 | — | §6 |

## 2. S4-08: incompatible model-keyed packs refuse the whole model release

**Change** (`Mimamsa.Core/Activation/ModelStaging.cs`, step 3a): before anything is installed, every VECTOR_PACK of a
model release must be compatible with the release's model; otherwise `ModelStaging.VerifyAndStage` returns
`MODEL_RELEASE_PACK_MODEL_MISMATCH: [<condition>] <component>: <reason>; the whole model release is refused`. The
dimension against the self-tested model is checked right after the self-test, and the generation target in step 6.
Vector files are copied only after every pack has passed, so a refusal never leaves vectors behind; the catalog is not
updated (the journal refuses `MODELS` with `NOT_STAGED`). A generation is listed once in `vectors_for` (the pre-fix code
listed it twice when two packs matched it).

**Refusal matrix** (`C16S4ModelReleasePackTests.AnIncompatibleModelKeyedPackRefusesTheWholeRelease`; each case asserts
the code, the condition, no catalog entry, no `MODEL_EVIDENCE.json`/`MODEL_VERIFIED.json`, no vectors directory, and
`NOT_STAGED` from the activation engine):

| Case | Condition | Pre-fix behaviour | Post-fix |
| --- | --- | --- | --- |
| component declares another model | `component` | refused as `MODEL_VECTOR_PACK` (wrong code) | refused, `MODEL_RELEASE_PACK_MODEL_MISMATCH` |
| pack files named for another model | `file_name` | **staged and used** | refused |
| params name another model (S3 `stage_wrong_model`) | `params` | **staged, silently unused** | refused |
| params dimension ≠ model dimension | `dimension` | refused as `MODEL_VECTOR_PACK` | refused |
| pack header dimension ≠ params | `dimension` | refused as `MODEL_VECTOR_PACK` | refused |
| params pooling `cls` | `embedding` | refused as `MODEL_VECTOR_PACK` | refused |
| params not normalised | `embedding` | refused as `MODEL_VECTOR_PACK` | refused |
| second pack, other `max_tokens` | `embedding` | **staged** (vectors for the generation twice) | refused |
| second pack, other `query_prefix` | `embedding` | **staged** | refused |
| keys built by another model, params relabelled | `keys` | **staged, silently unused** | refused |
| pack built over the generation without its locally excluded copies | `generation` | **staged, silently unused** | refused |

All 11 fail on the pre-fix code (`refusal-matrix-prefix-code.txt`: 13 of 14 tests failed, the 14th being the
unchanged not-installed case below) and pass after (`refusal-matrix-postfix.txt`). Still passing: a valid release
(two packs with identical params) on a site without and with a local withdrawal; and a compatible, self-consistent pack
for a generation not installed on this site, which still stages **unused** (a model release may carry packs for other
sites' generations). Limit, stated in the test: a pack keyed by another model whose source digest was recomputed under
the release model's label is indistinguishable from that case on the site; it is never served, because no generation's
key set matches it.

S3 acceptance journey: three expectations move to the new code (`stage_wrong_model`, `stage_wrong_dimension`,
`stage_wrong_pooling`; `S3AcceptanceJourney.cs`, three lines). `stage_wrong_vectors` stays `MODEL_VECTOR_PACK` (spot
re-embed).

### 2.3 Release as shipped, and current exclusions at the serving boundary (confirmed)

- `ModelStaging` loads generations as shipped (`includeLocallyExcluded: true`, `ModelStaging.cs` default loader) and B04
  generation staging does the same (`GenerationStaging.cs:144`, `:214`). New FIXTURE test:
  `AValidReleaseStillStagesIncludingOnASiteWithALocalWithdrawal(withdraw: true)` stages a pack built over the release as
  shipped on a site where a document is withdrawn locally, and checks the default load leaves it out.
- The web process under activation loads as shipped (`Program.cs:71`, `:431`) and enforces the CURRENT exclusion state
  at every surface through `ActivationBoundary` (final check re-reads the signed state; content-free 404/503). Existing
  tests: `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface`, `C16Cp1BoundaryTests`, and the S3 acceptance
  journey's every-surface phase. No gap found; no further test added.

## 3. C21 pooling extension (PROPOSAL; prepared for independent review only)

- Document: `docs/architecture/c16/proposals/C21_POOLING_EXTENSION.md` — the 2.1 restriction (`pooling: "mean"` only),
  the additive enumeration (`mean`, `cls`; `last_token` listed but refused until an embedder implements it), normalisation
  and prefix semantics (pooling is not in the key or the source digest), verifier rules, fail-closed table, compatibility
  (2.0/2.1 packs unchanged), the `QUERY_EMBEDDING_PARAMS_MISMATCH` extension, test vectors, and nine review decisions
  (format option A extend 2.1 vs B new 2.2, `last_token`, generation packs, model-side binding, int8 calibration, switch
  removal).
- Code: `VectorPackParams.Parse(json, poolingExtension)`, `PoolingMode`, `IPassageEmbedder.Pooling` (default `mean`),
  threaded through `VectorPackVerifier.Verify`, `ModelStaging.VerifyAndStage`, `VerifiedVectors.Load`; `Program.cs`
  reads `Mimamsa:Contract:Proposals:PoolingExtension` (default false) and refuses to start with it on under production
  trust (`PROPOSAL_SWITCH_REFUSED`).
- Tests (`C16S4PoolingExtensionTests`, 15): off — golden 2.1 params round-trip byte-identical, mean evidence identical
  with the switch off and on, `cls`/`last_token`/`max`/`MEAN`/missing refused, a CLS model release refused whole; on —
  CLS pack verifies with a CLS model, fails the spot check with a mean model, stages, serves with CLS query pooling
  (0 passage embeds), `QUERY_EMBEDDING_PARAMS_MISMATCH (pooling)` with mean query pooling, lexical-only when the switch is
  off at serving; the switch is set nowhere in settings, workflows, installer, build, bench or test drivers.
- **BGE-M3 is not a release dependency.** The first full knowledge release is lexical-only.

## 4. Development load test (REAL-SAMPLE; not acceptance)

See `LOAD_TEST.md`. Closed loop, no think time, service and generator sharing six below-normal CPUs on the loaded
shared host, default mode, memory engine, hybrid off, Npgsql pool 100.

| Users | Req/s | p50 | p95 | p99 (ms) | Errors | Pool errors | Working set max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 163.6 | 2.5 | 37.6 | 57.3 | 0 | 0 | 653 MB |
| 10 | 508.9 | 10.4 | 103.5 | 163.1 | 0 | 0 | 654 MB |
| 25 | 552.1 | 32.8 | 132.5 | 219.4 | 0 | 0 | 679 MB |

SYNTHETIC (10k): **not run** — `E:\Mimamsa-Data\syn` has only the 14-document SYN fixture; the 10k scale site is gone
and was not rebuilt (about 2 GB on a volume with about 10 GB free shared with Codex OCR).

## 5. Offline install and restore preparation (S4-05)

- Runbook: `docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md` (host requirements, offline prerequisites with sha256
  checks, media preparation with development keys and test data, phases, the journey's activate/withdraw/back up/
  restore/roll back coverage, refusal drills, evidence JSON, rollback of the test, levels). Power-loss and destructive
  drills are explicitly not run on the development host; host-only corruption and process-kill drills are listed as
  not yet in the kit.
- Kit builder `app/b1/build/c16_s4_offline_kit.py` (build, verify) and host runner
  `app/installer/windows/Invoke-MimamsaOfflineKit.ps1` (Verify, Python, Journey, Install, Preflight, Uninstall; Install
  and Preflight need `-IsolatedHost`). `c16_s3c_restore.py` gained additive `export-media`, `run --media`, `run --tests`.
- Local build (dev host): see the kit section below for location, checksums and the journey-from-kit result.

**Kit built and verified on the development host** (level: FIXTURE, development keys and test data; this is evidence
that the kit is self-contained, not an installation result):

| Item | Value |
| --- | --- |
| Location (dev host, not committed) | `E:\Mimamsa-Data\c16s4site\kit` |
| Kit commit | `be64049e6334983eb18e1414def530eabe22b3a9` |
| Files / size | 1,406 files, 355.6 MB (binaries, source snapshot with the prebuilt test assembly, G1–G4 media, SYN site) |
| `SHA256SUMS` sha256 | `8f96dab53b90165e1268e652b0b22f9278688adfc53332997804f3f0e99055ef` |
| `KIT_MANIFEST.json` sha256 | `af6c486be3f9129ad21d8cb76b85bb2445ff21961b4c72cc55ab095ba3370d06` (copy: `KIT_MANIFEST.json`) |
| Verify | `kit-verify.json`: ok, 0 missing, 0 unlisted, 0 mismatched. Negative check on an earlier build: one byte appended to `media/releases/releases.json` plus a stray file → `ok: false` from both the Python verifier and the runner |
| Journey from the kit | `kit-run-dev-host.json`: Verify PASS, Journey PASS (545 checks, 0 failing, 78.6 s), VerifyAfter PASS (the kit unchanged). Includes the S4-08 refusals (`kit-journey-dev-host-summary.json`). Disposable `c16s3c_*` objects: 0 left |
| Not run on the dev host | Install, Preflight, Uninstall phases (services, virtual accounts, ACLs, firewall, VHDX), corruption and process-kill drills, power-loss drill |
| Not in the kit | wheels (the builder never downloads; prepare on the media machine), .NET SDK, PostgreSQL and Python installers |

Found and fixed while building: `pwsh -File -Phases Verify,Journey` passed one string (only Verify ran); the first
journey run wrote Python bytecode caches into the kit (36 unlisted files, no listed file changed). The runner now splits
and validates phases, runs the journey on a copy of `source\` under `-Work`, and re-verifies the kit afterwards.

## 6. CI

All three workflows green on Linux and Windows at `70fadbca` (the code and kit head; later commits touch this report
only), push and pull_request events:

| Workflow | push | pull_request |
| --- | --- | --- |
| App contract and design checks (app-ci) | 47505600679 success | 47505604186 success |
| App Windows PoC (app-windows-poc) | 47505600543 success | 47505604288 success |
| C16 S3-C install (c16-s3c-install, Linux + Windows) | 47505600592 success | 47505604239 success |

One failure on the way, fixed at the root: at `828b1e56` the first version of
`TheSwitchIsEnabledNowhereInTheRepository` scanned every config-like file under `app/` and matched a file generated
during the CI disk-configuration step (run 47503441302). The test now scans only deployment and run configuration for
key-value forms that set the switch, skips generated folders and names any hit (green since `b7f00a5d`). No legacy
flake rerun was needed.

Disk (coordinator note, E: about 8 GB free, shared with Codex): the kit was built with fixture media only (339 MB on
disk, under the 1 GB limit, not committed); its work folders, the journey working copy and the SYN fixture build were
deleted after use. The 10k SYNTHETIC load test is **blocked on disk**: it would need a new 10k site.

## 7. Host budget and hygiene

`dotnet build/test -m:2`; every build, test, service and driver process at below-normal priority with affinity 6 of 12
CPUs (`DOTNET_PROCESSOR_COUNT=6`). PostgreSQL 127.0.0.1:55499: disposables `c16s4site_lt_real` and `c16s4site_kitbase`
(and the journey's own `c16s3c_*`), all dropped. Credentials only in environment variables, never printed or committed.
No HF access; `E:\Judgements`, Codex's worktree and `codex/*` untouched; no oracle, holdout, AUTH-LEDGER or trust change.

## 8. Open items

1. Owner/review: accept the S4-08 rule set (ACC-a) as implemented, including "a compatible pack for a generation not
   installed here stages unused".
2. Independent review of the C21 pooling proposal (nine decisions, §9 of the proposal). The switch stays off.
3. Independent evaluator: run the three declared holdout configurations; OD-S4-13 addendum only if the owner wants an
   activation-mode run.
4. SYNTHETIC load test on a rebuilt 10k site (or FULL-CORPUS on the S4-03 release) in an agreed window; activation-mode
   and disk-engine load profiles.
5. S4-05 on an actual isolated host (OD-S4-06): wheels for the kit; host-only corruption and process-kill phases;
   power-loss drill only with OD-S4-07 consent; REAL-SAMPLE media variant.
6. S4-06 calibration runs at full scale and on the target host (after S4-03 and S4-05); decision record to the owner.
