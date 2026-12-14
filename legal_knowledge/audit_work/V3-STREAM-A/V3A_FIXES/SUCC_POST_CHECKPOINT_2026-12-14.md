# V3 successor: post-overnight checkpoint corrections (14 Dec 2026)

Producer: Claude, the local engineering agent, under the owner's "Continuous Engineering Directive, Post-Overnight
Checkpoint".

This is producer evidence for independent review. It is not an acceptance, and none of the following happened:
- no merge to main;
- no HF write;
- no AUTH-LEDGER change;
- no production activation;
- no protected evaluation.

The signed candidate `R16-mkr2e-0be2b74d-20261210-21a0f1bb` (pin 773a689f), the successor build of 67f0d147 and all
Codex evidence are preserved unchanged.

## 1. Change set since the build pin 67f0d147

| Commit | Area | Files | Build-input effect |
|---|---|---|---|
| 13028564 | S3 acceptance sweep covers the four research routes; FIXTURE restore and MKR1 operations journeys run the research-ON phase | `app/b1/tests/Mimamsa.Tests/Install/S3AcceptanceResearch.cs` (new), `S3AcceptanceJourney.cs`, `S3cRestoreJourneyTests.cs`, `Mkr1ScaleOperationsJourney.cs` | **Test code only.** No product or disclosure code changed, and no existing assertion was removed or relaxed. kbuild's `code:b1_src` inventory covers `app/b1/src` only |
| 60c6a76d | kbuild refuses the `MIMAMSA_MIML_PIN` override for real-source builds, DEVELOPMENT included | `app/kbuild/mimamsa_kbuild/miml_integration.py`, `stages.py`; kbuild tests | **kbuild product code** (`code:kbuild`): every stage input digest changes. `tools/` is untouched, so the gate implementation identity is still 258a2116… |
| 832a11b7 | CI: `c16_cp1_slice.py` imports `fixture_miml` under `python -I` (a regression from 25da1293); kbuild job installs the HF client | `app/b1/build/c16_cp1_slice.py`, `app-ci.yml` | Journey driver and CI only |
| 6b0893b9 | CI: release-building jobs install PyMuPDF for the R2-P4 gate PDF scan; HF client at the build venv version | three workflows | CI only |

Separate, review-only branch: `claude/v3-successor-inputs-digest-proposal` (d45d804f). It holds the additive corpus-
inputs digest and is **not** in the successor change set. See `SUCC_TREE_DIGEST_FORENSICS_AND_PROPOSAL.md` on that
branch.

## 2. Item 1: research route acceptance coverage

The sweep uses the existing disclosure contract only. Its expectations come from `ResearchSurface`, `Vocabulary.Map`
and `MimlTextGate.ServingDecision` in the product, and from the assertions of `V3ResearchAppIntegrationTests.cs`.
No product behaviour was changed.

- **Research OFF:** every route returns 404 with a content-free body for anonymous, User and Admin requests. The routes
  are status, evidence (control, provision-qualified, E1, E2), treatments and MIML locators. The session advertises no
  `research_layer`.
- **Research ON:**
  - Anonymous requests get 401 on every route. A User POST to every route gets 404 or 405.
  - Status reports evidence states LOADED with the fixture sha256, per-document instrument states (BOUND,
    COPY_MISMATCH, NO_BINDING), treatments HELD and MIML text NOT_ENABLED. The Admin response is byte-identical.
  - Evidence for a permitted visible copy:
    - provisions s.1–s.5, with the display state equal to `Vocabulary.Map`, `legally_validated: false` and the
      NOT_LEGALLY_REVIEWED qualifier;
    - `copy_sha256` equals the served copy;
    - a provision filter returns one provision, and a malformed filter returns 400.
  - Mismatched and unbound copies return no research and INSUFFICIENT_INFORMATION.
  - Withheld documents E1 and E2 return a 404 identical to an unknown doc_id, for both roles.
  - Treatments return exactly `{notice, reason, state}`, HELD with the product's reason, and no items.
  - MIML locators:
    - locator-only, with an exact 12-key allowlist;
    - `text_available: false`, `may_support: false`, UNVERIFIED_MANUAL;
    - the text reason equals `ServingDecision` for each role;
    - the withdrawn rendition is absent, and no ESTABLISHED appears.
  - Response-field allowlists are exact (status, evidence and treatments top level; locators) or subset-only (nested
    state objects, provisions).
  - Absence of restricted material: a canary planted in unmapped record fields, the synthetic store path and Manual
    source file names never appear in any response or in the web log.
  - Withdrawal:
    - a User withdrawal gets 403; the Admin withdrawal succeeds;
    - after it, evidence is a 404 identical to unknown and the document is absent from status for both roles;
    - after reinstatement the copy is BOUND again.
- **Coverage proof:** every sweep still requires `acc_surface_inventory_fully_covered`, i.e. every
  `ActivationRouteInventory` route, now including the four research routes.

### Journeys

| Journey | Pin | Result | Notes |
|---|---|---|---|
| J2 FIXTURE restore journey | 13028564 | **PASS, 1028/1028 checks, 0 failures** | Backup, restore (`restored_site_serves_identically`), rollback G3/G2, forward G4 and delta-after-withdrawal G5. 7 sweeps, all `acc_surface_inventory_fully_covered`. 257 research checks, including the final research-ON phase. DBs dropped; Stage 1 bundle re-verified 22,484/0/0 |
| MKR1 operations journey | 60c6a76d | **PASS, 565/565 checks, journey exit 0** (32.9 min) | Install preflight, base B, delta import D, swap B→D, withdrawal sweep, **D-withdrawn research-ON phase**, **backup** (4,001 site + 12 append-only entries), **restore** (restored-D sweep), **preflight rollback to B** (PASS) and swap D→B, re-activation B→D. Four sweeps cover the full inventory. Labelled HISTORICAL COMPATIBILITY (MKR1-era builds on successor code), not current-candidate assurance. Its new DB was dropped; dirty_after 0 |

Both journeys build releases under the FIXTURE-only MIML arrangement. **They are not evidence of the MIML gate on a
real release** (directive: "Do not claim real-release assurance from this fixture result").

## 3. Item 2: MIML pin override containment

**Gap closed.** Previously, `MIMAMSA_MIML_PIN` was refused only for non-DEVELOPMENT releases. An operator-run
real-source DEVELOPMENT build could therefore point S0, the S2/S8 reconcile and the S4/S8 gate at another pin.

**Correction (60c6a76d):** `pin_override_refusal(spec, sid, fixture)`.
- Non-DEVELOPMENT releases are refused with BUILD_MIML_PIN_OVERRIDE (unchanged).
- Otherwise the override is admitted only:
  - for a build classified FIXTURE by the existing `fixture_source` rule. At S4/S8 this also requires the S0 binding
    to record FIXTURE_MIRROR;
  - or when the in-process `TEST_SEAM` names the same pin path.
- Everything else is refused with BUILD_MIML_PIN_OVERRIDE_REAL_SOURCE, before any store, cache, tree or tool is read.
  The message carries no path.
- The existing module and tool override refusals fire first, so their codes are unchanged.
- The seam is set only by the test process (`conftest.py`, the `real` fixture). An environment variable cannot set it.

**Adverse tests** (`test_fixture_miml_containment.py`):
- real-source DEVELOPMENT is refused, whether classified None or False;
- real-source non-DEVELOPMENT is refused with BUILD_MIML_PIN_OVERRIDE;
- a fixture spec classified real at S8 is refused;
- only the seam naming the same pin admits a real source. A different pin or a non-pin seam is refused, and RELEASE is
  always refused;
- every consumer refuses before touching store, cache or tree. The consumers are `authenticated_index`,
  `s2_reconcile`, `miml_disclosure_gate` at S4 and S8, and a fixture spec with fixture=False;
- the explicit FIXTURE classification still admits the override.

**Substantive gate assertions preserved:**
- the 10 V3A-05 tests that build synthetic real-layout corpora now use the in-process seam instead of the environment;
- no assertion was edited;
- tests run on the working tree: containment, R2 gate integration, V3A-05, gate5 coverage stages, R2-P4 and precheck
  diagnosis, 90 passed.

**Differential:** the same test file was run against kbuild product code from 67f0d147 (`miml_integration.py` and
`stages.py` checked out over 832a11b7 in a disposable worktree).
- Result: **5 failed, 8 passed.**
- The five failures are the new adverse tests: the old code accepts the override, so the refusals are absent.
- On 60c6a76d all 13 pass.
- Evidence: `<SCRATCH>/successor/pin/differential_old_code_67f0d147.txt`.

**Needs independent review before any signed candidate** (directive item 5). It is a kbuild product change, so every
stage input digest changes and a new build is required to sign anything containing it.

## 4. Item 3: corpus-tree digest

- Forensics are in the review-only record on `claude/v3-successor-inputs-digest-proposal`.
- Summary of the cause: `corpus_tree_sha256` hashes a lazily merged cache listing. Stage 1's cache also listed 5,109
  non-input entries (preservation, raw, OCR); every common entry agrees, and the reconcile inputs are identical.
- The original digest and the S2/S8 freshness requirement are unchanged on the successor.
- Proposal: an additive `corpus_inputs_sha256`, added to the S2/S8 equality set and equal on all three real caches.
  It changes reconcile tool identity, so it needs review before use.

## 5. Item 4: baseline failure causes

Matching baseline failures are not treated as proof of harmlessness. Each cause was investigated.

| Suite | Local result | Cause | Classification |
|---|---|---|---|
| contract | 9 F | Hazard tests write bundles whose hazardous names must exist on disk. On Windows the fixture cannot create them: symlinks need a privilege (WinError 1314); ADS, device names, trailing dot/space, `?`, `|` and case aliases are impossible. The writer derives SHA256SUMS from disk, so the bundle fails with MANIFEST_* instead of PATH_HAZARD. **Demonstration:** with the hazardous names written into a re-signed SHA256SUMS on this Windows host, the validator reports PATH_HAZARD for all 9 names and CASE_COLLISION for a case alias (20/20 diagnostic checks, not committed; `<SCRATCH>/successor/pydiag/contract_windows_diag.txt`). CI runs these tests on ubuntu-latest | Host limitation of the test fixture. **The validator's rejection holds on Windows** |
| repo tests | 6 collection errors | The local venv lacks `bs4`, `pyarrow` and `pdfplumber` (crawler deps pinned in `requirements.txt`). `test_legal_audit_auth_ledger` hits the deliberate fail-closed `LedgerError`: no `O_NOFOLLOW` on Windows | Environment (missing deps); deliberate platform refusal |
| importer parity | 2 F | The frozen S3-A reference importer lacks the V3A-02 G06 served-text binding check, so the streaming importer reports an extra C16_SERVED_TEXT_NOT_G06_BOUND quarantine and the parity hook fails. **Also fails in GitHub CI on Linux** since 1ef2fd9a (2026-12-09) | **Real pre-existing defect** in the parity oracle's reference. Not corrected: changing the reference would alter a parity oracle. For Codex |

GitHub CI on 67f0d147 (run 49137647474 and siblings):

| Job | Cause | Origin | Action |
|---|---|---|---|
| app-ci cp1-slice; app-windows-poc cp1-slice-windows | `ModuleNotFoundError: fixture_miml` under `python -I` | **Regression from 25da1293** (this successor) | Fixed in 832a11b7 |
| app-ci kbuild | `huggingface_hub` never installed in the job; `test_list_prefix_retry.py` imports it (since 1cf71059, 2026-12-08) | Pre-existing | Fixed in 832a11b7/6b0893b9: pinned install at the build venv version |
| c16-s3c-install s3c-linux, s3c-windows | Before the successor: BUILD_MIML_BINDING_UNVERIFIED. Now: S4 BUILD_MIML_PRECHECK_UNVERIFIED, MUPDF_NOT_AVAILABLE ×12. The R2-P4 gate scans PDF units with PyMuPDF, which no job installed | Pre-existing (masked by the earlier refusal) | Fixed in 6b0893b9: PyMuPDF 1.26.6, the version every local build used |
| app-ci importer | Parity, as above | Pre-existing | Not corrected (oracle) |
| app-ci b1 | Playwright e2e UX-11 expects the chip text "Truncated at source" in `.dochead`. V3A-03 (0c634406, 2026-12-09) replaced that chip in `research.js` with the incomplete-source discovery-only notice (`SourceCompleteness.Notice`), and the e2e expectation was not updated. Failing since the 12-10 runs | Pre-existing e2e oracle drift, or a missing notice: the CI excerpt is truncated and does not show whether the new notice rendered | Not corrected: it is an acceptance expectation. For Codex: confirm the notice renders for `syn-j-reject-short`, then decide the wording |

The CI fixes are verified only when CI runs on the pushed branch. Results go in section 7.

## 6. Item 5: dependency and evidence applicability before any new signing build

- **Test-only (13028564):** no corpus rebuild is needed. The bundle and every build input are unchanged.
- **Journey driver and CI (832a11b7, 6b0893b9):** not build inputs.
- **kbuild pin containment (60c6a76d):** changes `code:kbuild`, so all stage input digests change.
  - A signed candidate containing it needs a fresh build.
  - Per the directive, that build follows **independent review** of the containment.
  - The corpus bytes are expected to be unchanged, because no corpus-producing code changed. That expectation must be
    shown by a differential of the new bundle against the signed candidate, not assumed.
- **Inputs-digest proposal:** not in the successor. If adopted, it changes reconcile tool identity and needs the same
  review and a fresh build. It should be reviewed together with the containment so that one build covers both.
- **N1000/N20:** not repeated. No serving, retrieval or lifecycle code changed since the B7 N20 run at 67f0d147.
- **The 67f0d147 build:** its corpus bytes are byte-identical to the signed candidate. That proves corpus identity
  only, not complete code or build-provenance verification of the successor application. Code, provenance and
  application-level verification remain for Codex (see `SUCC_EVIDENCE_APPLICABILITY.md`).
- **C4:** the 199 leak-guard findings keep their open dispositions. The successor adds none (section 7 screen).

## 7. Results appended after completion

- **MKR1 operations journey at 60c6a76d:** PASS, 565/565 (see §2). Evidence hashes are in
  `<SCRATCH>/successor/mkr1ops/MKR1OPS_60c6a76d_SHA256SUMS.txt`.
  - Swap transitions: B→D 65.7 s, D→B 58.3 s, B→D again 44.8 s.
  - No mixed responses. Most responses during each transition were 503 not-serving (73,448 of 81,691 for B→D).
  - Switch peak working set 2,378 MB.
  - These are V3A-16 lifecycle observations. They are consistent with the BOUNDED status and are not a closure.
- **Screen of the working tree at 3099f697 plus the handover:**
  - Authenticated leak guard: FAIL, 199 findings in 87 files, the same pre-existing C4 set. **None is in the 17 files
    changed since 67f0d147.**
  - Diff screen: 0 hits.
- **Full local kbuild suite at 7678d989:** 533 passed, 1 skipped (it was 529/1 at 67f0d147).
- **CI at 7678d989:**
  - The cp1 import error and the HF import error are gone.
  - Every release build then refused at S4 with RESOURCE_GUARD_UNAVAILABLE ×12: the R2-P4 PDF worker pool also needs
    `psutil`.
  - Fixed in **4aeb4532**, which installs `psutil==7.2.2` (the requirements.txt pin and the build venv version).
- **CI at 4aeb4532** (runs 49187434315, 49187434292, 49187434321):

| Workflow / job | Result | Note |
|---|---|---|
| c16-s3c-install s3c-linux, s3c-windows | **success** | Failed on every listed run since 2026-12-10. Now passes the full S3-C restore and acceptance journeys, FIXTURE-labelled, including the research sweep |
| app-ci cp1-slice; app-windows-poc cp1-slice-windows | **success** | |
| app-ci kbuild | **success** | |
| contract 3.11/3.12/3.13, design-tokens, windows-services | success | |
| app-ci importer | failure | Parity, 2 failed, 477 passed: the pre-existing oracle reference defect (§5) |
| app-windows-poc b1-windows | failure | Playwright UX-11 only (1 failed, 32 passed): the pre-existing expectation drift (§5) |
| app-ci b1 | failure | **Adverse V3A-16 evidence.** .NET 889/890: `V3aActivationLifecycleTests.RepeatedSwitchesInTheRealWebHostReleaseEverySlotAndPlateau` failed with "private_mb_external did not plateau" (first window max 318.2 MB, last window max 356.7 MB, tolerance 24, slope 3.412 MB per switch). The same test passed (890/890) at 67f0d147 (run 49137647474) and at 7678d989 (run 49186286017). `app/b1/src` is identical across all three. The plateau assertion is therefore **non-deterministic on hosted runners**: the same code both passes and fails it. Not re-run to obtain a pass, and not relaxed. V3A-16 stays open |
