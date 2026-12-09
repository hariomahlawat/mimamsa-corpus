# ITEM7_APP_INTEGRATION: research store (C2) and MIML locators wired into the web application (OFF by default)

- **Area:** `ITEM7_APP_INTEGRATION` (owner directive: "Continue actual application integration of the item 7 components. Passing component tests is not equivalent to user-facing functionality.")
- **Branch:** `claude/v3-item7-app-integration`, base `ceaf56f6` (`claude/v3-app-integration-prep`). Commit SHA: see the coordinator report (this file is part of that commit).
- **V3A findings addressed:** none closed. Respects **V3A-04** (open): the C2 treatment feed stays HELD and no treatment item is reachable. Touches **V3A-05** only to the extent that MIML suites now run in CI (no coverage claim). Design open item **O6** (first half) implemented. Codex keeps closure of every finding and of O6.
- **Not a production activation.** No installed site, no `mimamsa_b1*` database, no AUTH-LEDGER, no HF and no corpus was touched. Switch default is OFF.

## 1. What changed

| File | Change |
| --- | --- |
| `app/b1/src/Mimamsa.Web/ResearchSurface.cs` (new) | Master switch `Mimamsa:Research:Surface:Enabled` (only literal `true`); loads the pinned C2 evidence states + binding and the C4 locator records through the existing Core loaders; fail-closed start-up with code-only errors; private MIML store placement check (absolute; outside web root, content root, app base, site, text/index/cache/trace folders, not containing them, outside any Git tree; never opened, logged or returned); held treatment-feed constants; display vocabulary for qualifiers, mapped states, bindings. |
| `app/b1/src/Mimamsa.Web/Api.Research.cs` (new) | Four GET routes, mapped only when ON: `/api/research/status`, `/api/research/evidence/{docId}[?provision=]`, `/api/research/treatments`, `/api/research/miml/locators`. Session required (401), Admin and User identical (except the per-role MIML serving reason the access matrix prescribes), nothing mutates. |
| `Program.cs`, `AppServices.cs`, `Api.cs` | Load once before any database work (exit code 4 on refusal); `AppServices.Research` shared by every generation (start-up and in-process swap); `Api.Map(app, research)`; session `capabilities.research_layer = true` only when ON (OFF: session unchanged). |
| `ActivationRouteInventory.cs` | Status and evidence routes `Boundary`; treatments and MIML locators `ContentFree` (inventory 45 → 49; `C16Cp1BoundaryTests` updated deliberately). |
| `wwwroot/assets/js/researchlayer.js` (new), `app.js`, `app.css` | `/research-layer` page and "Research layer" workspace link, shown only when the session carries the capability. Research states with qualifier text and the "Research candidate, not legally validated" label; treatment feed shown as **Held** with its notice; manual renditions as a locator table with "Not available" text. Re-renders on a serving-policy epoch change (withdrawal/reinstatement). Text inserted as text nodes only. |
| `app/b1/tests/Mimamsa.Tests/V3ResearchAppIntegrationTests.cs` (new) | HTTP (real Kestrel process) OFF and ON tests, start-up refusal tests, unit tests (see §2). |
| `V3ResearchIntegrationTests.cs` | Scaffolding "not wired" test removed and replaced (design §9 step 4) by `V3ResearchSurfaceTests.WebHostReachesTheResearchLayerOnlyThroughTheSurfaceAndHasNoManualTextPath`. |
| `app/b1/e2e/research_fixture.cjs`, `research.layer.spec.cjs`, `research.off.journeys.spec.cjs`, `playwright.config.cjs` | Playwright journeys: optional `research` project (second SYN service, research layer ON, own database `B1_RESEARCH_DB`, synthetic inputs in the system temp folder, removed at exit) and an OFF journey in the default `syn` project. |
| `.github/workflows/app-ci.yml` | Creates `mimamsa_b1_e2e_research`; first Playwright step sets `B1_RESEARCH_DB`. |
| `.github/workflows/legal-audit-kit-ci.yml` | O6: `test_miml_*.py` (unittest discover, `MIMAMSA_MIML_STORE` unset) and `miml_leak_guard.py scan --structural-only`; path filter extended to `tests/test_miml_*.py`, `schema/miml/**`, the v3_research fixture. |
| `docs/architecture/V3_APP_INTEGRATION_RESEARCH_STORE_AND_MIML.md` | Status update, §6 CI gates, O6 row, new §10 (application integration). |

### Design decisions

- **One master switch** gates routes, UI capability and all reading; the existing component switches only choose what is loaded. With the master OFF no file is opened even if every component switch and path is set (unit-tested).
- **Fail closed at start-up** (design §9 step 2): any refusal (pin mismatch, unknown field, broken invariant, unreadable file, misplaced private store) exits with code 4 and a message carrying a code only.
- **Research state only for a visible, bound copy**: the same `Eligibility.Visible` decision (plus the activation boundary when on) as every document route. Not visible → generic 404 identical to an unknown id, and the instrument is absent from the status list. Unbound / other copy → binding shown, state withheld, `INSUFFICIENT_INFORMATION`.
- **No path to ESTABLISHED**: the API reports `mapped_state` from `ResearchEvidenceVocabulary.Map` (CANDIDATE / INSUFFICIENT_INFORMATION) and a constant `legally_validated: false`; the authority marker and label are on every response.
- **Treatment feed HELD by code**, not configuration: no switch opens it while V3A-04 is open; the route returns exactly `{state, reason, notice}`.
- **MIML**: locators only; the DTO has no text field; WITHDRAWN renditions are not listed; `text_available` is the app's serving decision (`MimlTextGate.ServingDecision`, always false), and `text_reason` follows the access matrix per role (LOCATOR_ONLY → `LOCATOR_ONLY`; TEXT_ADMIN → Admin `APP_TEXT_PATH_NOT_ENABLED`, User `TEXT_ADMIN_ONLY`; TEXT_ALL_USERS → `APP_TEXT_PATH_NOT_ENABLED`).
- **Two roles, one view**: no per-document tiers; Admin and User receive byte-identical research responses (tested). No research route mutates anything; loading is a release/configuration operation.

### Deliberately NOT changed

- No overlay of research states in search results, provision lists, commander or graph views (design O4 open: whether overlays may appear in User-facing search before the research-edition acceptance conditions are met).
- No producer of `research_binding.v1` (O2), no research-feed export (O3), no text path (O5), no rendition-to-document mapping for MIML (so MIML eligibility is only the record's own WITHDRAWN mode).
- Core loaders (`ResearchEvidenceStates.cs`, `MimlLocators.cs`) and the shared access matrix are unchanged.
- No activation-mode HTTP run of the research routes (classified and unit-tested only).
- The O6 rule "treat a skipped C2 parity test as failure where commit 9eb55bd5 is fetched" is not implemented.

## 2. Tests

Environment: local test cluster (port 55499), disposable databases `v3a_item7_*` and `v3item7_<random>` (created and dropped by the scripts/fixtures; none remain), SYN site `<DATA>/ir-syn/site`, `TEMP` under `<SCRATCH>`.

### Negative (must fail closed)

| Test | Proves |
| --- | --- |
| `V3ResearchLayerOffHttpTests.WithTheSwitchOffNoResearchRouteExistsForAnyoneAndTheSessionIsUnchanged` | OFF (default fixture): every research route 404 for anonymous, Admin and User (absent, not 401); session capability keys unchanged; no research log line. |
| `V3ResearchLayerOnHttpTests.AnonymousCallersGet401OnEveryResearchRoute` | ON: no session → 401 on all four routes. |
| `...UsersCannotMutateAndAWithdrawalRemovesTheResearchStateAtOnce` | POST to research routes is not served; User cannot withdraw (403); after an Admin withdrawal the research state is gone for both roles at once; reinstatement restores it. |
| `...NoManualTextOrPrivateStorePathInAnyResponseOrLog` | Synthetic private store with a 12-word canary: canary and store path absent from every body and header of 24 routes/pages for Admin, User and anonymous, and from the service log. |
| `...MimlIsLocatorsOnlyWithTheAccessMatrixServingDecisionAndNoText` | Exactly the allowlisted keys; a dropped C4 field carrying the canary is never echoed; WITHDRAWN rendition absent; TEXT_ALL_USERS (with a decision) still no text. |
| `...TheTreatmentFeedIsHeldAndCarriesNoItem` | Exactly `{notice, reason, state}`, state HELD. |
| `V3ResearchLayerStartupTests.MisplacedPrivateStoreOrPinMismatchStopsStartUpWithACodeOnly` | Store in web root / in site / in Git tree / relative, evidence pin mismatch, unreadable locator file: exit 4, code in output, no path in output, nothing created. |
| `V3ResearchSurfaceTests.OffReadsNothingEvenWhenEveryComponentSwitchAndPathIsSet` | Master OFF (null, "", false, 1, yes, on) reads nothing. |
| `V3ResearchSurfaceTests.PrivateStorePlacementIsCheckedWithoutEchoingThePath` | Containment both ways, `..` normalisation, case on Windows, prefix-not-containment, Git tree. |
| `V3ResearchSurfaceTests.WebHostReachesTheResearchLayerOnlyThroughTheSurfaceAndHasNoManualTextPath` | Only `ResearchSurface.cs` and `Api.Research.cs` use the research namespace; no `read_text` / `PrivateTextStore` / `miml_store` / `MimlTextGate.Decide(` in the web host; the surface has no file-reading call; the store key is used nowhere else and never logged. |
| Playwright `RL-OFF-01`, `RL-02` | OFF: no link, `/research-layer` is "Not found", API 404. ON without a session: login page, API 401. |

### Positive

| Test | Proves |
| --- | --- |
| `V3ResearchLayerOnHttpTests.AdminAndUserSeeTheSameResearchLayerWithItsQualifications` | Both roles: capability present; status lists the bound, copy-mismatched and unbound instruments and not the invisible one; five provisions of `syn-s-act` with `CANDIDATE`/`INSUFFICIENT_INFORMATION` per the only mapping, `NOT_LEGALLY_REVIEWED` and the fixed `legal_review` on every row; record-missing reads "Not verifiable: record missing"; single-provision filter; generic 404 for a non-visible document; byte-identical responses for Admin and User. |
| Playwright `RL-01` (reader and admin) | Link → page; notice and label; binding texts; provision table (5 rows, qualifier "Not legally reviewed" on each, not-verifiable row as INSUFFICIENT_INFORMATION, no "ESTABLISHED"); treatment feed "Held" with notice and no table; 8 locator rows all "Not available" including `APP_TEXT_PATH_NOT_ENABLED`; no canary or store path in page text. |

### Commands and results

- Full .NET Release suite, base `ceaf56f6` (archive copy under `<SCRATCH>`): `run_suite.ps1 -Tree <base copy> -DbName v3a_item7_base` → **670 passed, 0 failed, 0 skipped**.
- Full .NET Release suite, this branch: `run_suite.ps1 -Tree <REPO> -DbName v3a_item7_after` → **680 passed, 0 failed, 0 skipped** (670 base + 11 new − 1 removed scaffolding test). A first run made concurrently with a Python suite had 1 failure in the timing-sensitive `MidTransferWithdrawalTests.AnInProgressRangeTransferIsCutOffByAWithdrawal` ("the in-flight stream was reset at the fence"); it passed alone and in a clean full rerun (680/680). Delivery code is not touched by this change; treat it as load-sensitive, not as a regression.
  (`run_suite.ps1` = `dotnet test app/b1/tests/Mimamsa.Tests -c Release --filter FullyQualifiedName~Mimamsa` with `MIMAMSA_TEST_DB`, `MIMAMSA_TEST_PG_ADMIN`, `MIMAMSA_TEST_SITE`, `MIMAMSA_TEST_MAP` from the environment; databases created before and dropped after.)
- Focused: `--filter "FullyQualifiedName~V3Research|FullyQualifiedName~C16Cp1BoundaryTests|FullyQualifiedName~V3Miml"` → **28 passed, 0 failed**.
- Playwright 1.63.0 (local install, Chromium): `node <pw>/cli.js test --config app/b1/e2e/playwright.config.cjs -g "RL-"` with `B1_SYN_DB`, `B1_RESEARCH_DB` → **4 passed** (`RL-OFF-01`, `RL-01` reader, `RL-01` admin, `RL-02`). Full Playwright run (all projects, `-g .`): **36 passed, 0 failed** (the committed screenshots the journeys rewrite were restored afterwards).
- Python, no private store, plain interpreter without the venv (as CI): `python -m unittest discover -s tests -p "test_miml_*.py"` → **OK (47 run, 2 skipped**: the store-dependent fingerprint scan, and jsonschema absent). With the project venv: 47 run, 1 skipped.
- `python tools/legal_audit/miml_leak_guard.py scan --repo . --structural-only` (no store) → `findings: 0` over 4,408 tracked files.
- Strict disclosure check on the staged files (`MIMAMSA_MIML_STORE` set, `--require-index`) → `failing: 0` (15 files scanned).

### Codex adverse cases

V3A-04's reproduction targets `V3-C2/evstate/research_store.py` (export path), which this change neither uses nor alters; the app reads no treatment feed and the route cannot return one. The relevant adverse expectation ("a research reader could treat an unsupported relationship as examined support") is covered by `TheTreatmentFeedIsHeldAndCarriesNoItem` and Playwright `RL-01` (held, no item). Codex's scripts were not run.

## 3. Residual limits and open items

- Owner decisions still open: O1 (accept design), O2 (binding producer; the HTTP tests use a synthetic binding), O3 (feed export), O4 (overlays in search), O5 (MIML text), O7 (Legal Reviewer), O8, O9 (independent review of this wiring), O10.
- MIML: no mapping from a rendition to a served corpus document, so withdrawal of a corpus manual does not hide its locators; only a WITHDRAWN rendition record does.
- Activation mode with the research layer ON was not run over HTTP; the routes are classified (status/evidence `Boundary`, buffered and body-scanned).
- Design §7.2(1) byte-identical golden comparison of every route with switches OFF was not built; the evidence is the unchanged full suite plus the OFF session/route test.
- Design §7.3(3)(5): exports/backups/search-index/cache folders were not scanned with `miml_leak_guard --extra`, and no network-disabled run was made (the surface has no outbound call).
- No corpus-scale or real-data run: the real C2 file binds instruments (`act-army-1950`, `rules-army-rules-1954`) that are not in the SYN site; loading it is covered by the existing loader unit test. A real-site run needs O2's binding against the served copies; estimated minutes on a corpus site, no extra disk.

## 4. Pre-existing failures on the base

None observed: the base full suite passed 670/670 in this environment.
