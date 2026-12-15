# V3 application integration: research knowledge store (C2) and MIML locator layer (C4)

- **Status:** design for review, with OFF-by-default scaffolding. **Not approved, not wired into serving, not a production activation.** It authorises no legal-authority promotion, no AUTH-LEDGER change (AUTH-LEDGER stays at v0), no relaxation of any access restriction, no corpus or Hugging Face write and no publication of manual text.
- **Date:** 2026-12-08.
- **Owner directive:** integration item 7 of 2026-12-08, "Research knowledge store and MIML application integration".
- **Builds on:** `legal_knowledge/audit_work/V3-C2/` (evidence states, candidates, quote verifier, research store, ports); `tools/legal_audit/miml_store.py`, `miml_leak_guard.py`, `miml_disclosure_check.py`, `schema/miml/`, `legal_knowledge/audit_work/V3-C4/`; `ADR-PROPOSED-MIML-PRIVATE-TEXT-STORE.md`; ADR-0002, ADR-0006, ADR-0008; `LEGAL_KNOWLEDGE_ARCHITECTURE.md` §10 and §11; `CONTINUOUS_DOCUMENT_INGESTION.md` §1; `EVIDENCE_STANDARD.md`; `SOURCE_AUTHORITY_POLICY.md`.
- **Update 2026-12-09 (item 7 application integration, branch `claude/v3-item7-app-integration`):** wired into the web application behind one master switch that defaults OFF (§10). Still **not approved, not a production activation**; no installed site was changed. Record: `legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/ITEM7_APP_INTEGRATION.md`.
- **Scaffolding in the first change (all OFF; at that commit none was referenced by `Mimamsa.Web`):**
  - `app/b1/src/Mimamsa.Core/Research/ResearchEvidenceStates.cs`
  - `app/b1/src/Mimamsa.Core/Research/MimlLocators.cs`
  - `app/b1/tests/Mimamsa.Tests/V3ResearchIntegrationTests.cs`
  - `app/b1/tests/Mimamsa.Tests/fixtures/v3_research/miml_access_matrix.v1.json`
  - `tests/test_miml_app_access_parity.py`

## 1. Summary of decisions

| # | Decision |
| --- | --- |
| D1 | The app reads the C2 research layer only from **committed, hash-pinned JSON outputs** (today `PROVISION_EVIDENCE_STATES.v1.jsonl`; later the research-edition feed views exported to JSON). It never opens the C2 SQLite research store, the review queue file or the Fable git objects at run time. |
| D2 | Every research record is **bound to one served copy** (`doc_id` + copy `sha256`) by a separate binding manifest (`research_binding.v1`). An unbound or mismatched record is never shown as a state of the served copy. |
| D3 | Research states map only to the app's `CANDIDATE` or `INSUFFICIENT_INFORMATION`. **There is no code path from a research record to `ESTABLISHED`.** They carry a fixed `RESEARCH_LEAD_NOT_LEGAL_AUTHORITY` marker. AUTH-LEDGER stays v0. |
| D4 | The app sees MIML only as a **locator layer**: rendition ids, work ids, hashes, page and line counts, unit locators and named states. The DTOs have no field that can hold wording. |
| D5 | The serving process has **no MIML text path**. Any text read in any context goes through `PrivateTextStore.read_text(rendition, role, purpose)`; under `LOCATOR_ONLY` no `DISPLAY` or `LOCAL_MODEL_CONTEXT` read succeeds for any role. The app-side `MimlTextGate` mirrors `may_read_text` for early refusal and is parity-tested against one shared truth table. |
| D6 | Exactly two roles, Admin and User. Published-only applies to research overlays and locators exactly as to documents: one eligibility decision (`Eligibility.Visible`) gates everything. |
| D7 | Every switch defaults OFF; the only value that turns one on is the literal `true`. Wiring into a surface is a separate reviewed change. |

## 2. C2 research knowledge store in the app

### 2.1 What is loaded

| C2 artefact | Loaded by the app? | Form |
| --- | --- | --- |
| `outputs/PROVISION_EVIDENCE_STATES.v1.jsonl` (schema `evidence_state.v1`, 410 records) | Yes, read-only | Committed JSONL, pinned by SHA-256 |
| Research-edition candidate feed (`research_store.candidate_feed`) and treatment feed (`treatment_feed`) | Later, after export | Must first be exported to committed JSON (`research_feed.v1`, open decision O3), same pinning and binding rules |
| `research_store.operational_feed` | **Never** | Raises `LegalGateClosed` by design |
| Review queue (`ReviewQueue`, hash-chained JSONL) and `review_worklist` | **Never in serving** | Admin research tooling outside the app |
| Quote verifier reports (K2) | As metadata only | Status, offsets, quote and held-text hashes; for `MANUAL` quotes hashes and offsets only (as C2 already enforces) |
| Fable ports and git-object sources (`ports/fable_source.py`) | **Never** | Build-time research tooling |

Reasons: the app is offline and reproducible (ADR-0005, ADR-0008). A committed, hashed file is a release input that can be checked on the offline side; a live SQLite store, a mutable queue or a git object read is not. The research store's own guarantees (append-only, closed legal gate, private statements refused) stay where they are enforced, in Python.

### 2.2 Format and loader

- **Loader:** `ResearchEvidenceLoader.Load(bytes, expectedSha256, bindingBytes)` in `Mimamsa.Core.Research`.
- **Pinning:** the file's SHA-256 must equal the configured pin, else `SHA256_MISMATCH` and nothing loads.
- **Strict reading, whole-file fail-closed:**
  - unknown keys at any level → `UNKNOWN_FIELD` (so `authoritative`, `approved`, `legal_status` cannot be smuggled in);
  - unknown enum values → `UNKNOWN_VALUE`;
  - schema version other than `evidence_state.v1`, display rules other than `display-rules.v1` → refused;
  - duplicate `(instrument_id, provision)` → `DUPLICATE`;
  - over-long strings (more than 600 characters) → `STRING_TOO_LONG`, a tripwire for copied text.
- **Invariants re-checked in C#** (the schema's `allOf`): `legal_review` is the fixed v1 value; every record carries `NOT_LEGALLY_REVIEWED`; a missing record is `NOT_VERIFIABLE_RECORD_MISSING` on `temporal`, `issue_basis` and `verification`, carries `RECORD_MISSING_NOT_VERIFIABLE`, and can never display "no issue"; the not-verifiable value never appears with a held record.
- **Error messages** carry a code and a line number, never a field value.
- **Configuration keys (all OFF/absent by default):** `Mimamsa:Research:EvidenceStates:Enabled`, `:Path`, `:Sha256`, `:BindingPath`. When disabled, `LoadIfEnabled` returns null without opening any file.

### 2.3 Versioning

- The C2 schema version, the display-rules version and the file pin are all checked. A new C2 schema (for example v2, which C2 reserves for legal-review values after a Legal Reviewer is appointed) needs a **new loader revision**; v1 loaders refuse it.
- The pin, the binding manifest and the C2 `derivation.input` (input file and research commit) are recorded in the knowledge release that ships them, so every displayed state traces to a commit.
- Regeneration (C1 rule-level records, C3 source register, C6 Rules amendment chain) produces a new file, a new pin and a new binding; old files are not edited.

### 2.4 Binding to served corpus copies

The C2 records name `instrument_id` (for example `act-army-1950`, the corpus `doc_id`) but not the copy they were derived from. A state derived against one copy must not be presented as the state of another. So:

```
research_binding.v1
{
  "schema_version": "research_binding.v1",
  "evidence_states_sha256": "<sha256 of the pinned JSONL>",
  "bindings": [ { "instrument_id": "<doc_id>", "copy_sha256": "<sha256 of the served copy>" } ]
}
```

- The binding must name the pinned file's SHA-256 (`BINDING_FOR_OTHER_FILE` otherwise).
- At lookup the caller passes `visibleCopySha(docId)`, which must be `AppServices.VisibleDocument(docId)?.CopySha`: the single eligibility decision (withdrawal, restricted register, activation boundary).
- Results:
  - document not visible → **null** (nothing, not even that a record exists);
  - visible, no binding → `NO_BINDING`, no state;
  - visible, binding names another copy → `COPY_MISMATCH`, no state;
  - visible and bound to this copy → `BOUND`, state shown.
- Who produces the binding is open (O2). It belongs with C1's held-text release identity: the tool that derives C2 records should write the copy hash it read.

### 2.5 How evidence states surface without becoming authority

- **Mapping (the only one):** `NOT_VERIFIABLE_RECORD_MISSING` and `BLOCKED_RECORDED_CONFLICT` → `INSUFFICIENT_INFORMATION`; `UNVERIFIED_NO_ISSUE_RECORDED`, `QUALIFIED_RECORDED_ISSUE` and `HISTORICAL_PROVISION_OMITTED` → `CANDIDATE`. Unknown → refused. `EvidenceAssessor.Backed` stays the only route to `ESTABLISHED`, and it still requires AUTH-LEDGER above v0 and legal review, neither of which the research layer can supply.
- **Search** (`LEGAL_KNOWLEDGE_ARCHITECTURE.md` §10): the research state is an overlay badge on a provision hit, in the "unverified extracted" band. It never changes ranking, never filters a result out and never marks a provision current or binding. Its label is `ResearchEvidenceView.Label` ("Research candidate, not legally validated") plus the C2 label and qualifiers.
- **Commander and reasoning answers:** the state appears beside the provision as a research finding with its qualifiers. `NOT_VERIFIABLE_RECORD_MISSING` must read "Not verifiable: record missing", never "no issue". It never becomes a checklist requirement, a MUST, or a conclusion; modality discipline (K3) is unchanged.
- **Candidates and treatments (later):** only the research-edition feed views are exported, labelled "Research candidate, not validated (…)". `OVERRULES` / `DISAPPROVES` edges stay out of the feed, as `research_store` already does. Items with no recorded second view show "no second view recorded" (C2 REVIEW risk 5).
- **No AUTH-LEDGER interaction:** nothing reads, writes, binds or promotes an AUTH-LEDGER entry. The fixed `legal_review` value and the absence of an approved state are checked on load.

## 3. MIML in the app

### 3.1 Published layer: locators only

- **Input:** the committed C4 rendition records (`MIML_ADMITTED_RENDITION_RECORDS.json`, schema `miml-1.0.0`), later the unit/occurrence records from P1 to P4. Metadata only.
- **DTO `MimlLocator`:** `RenditionId`, `WorkId`, `Format`, `SourceSha256`, `DerivedSha256`, `Pages`, `Lines`, `PublicationMode`, `DocumentAuthority` (always `UNVERIFIED_MANUAL`), and a constant `MaySupportStatementOfLaw = false`. No filename, no heading, no marking text, no snippet.
- **DTO `MimlUnitLocator`:** `RenditionId`, `Locator` (no spaces, at most 64 characters, so it cannot carry a sentence), `OccurrenceTextSha256`.
- **Loader `MimlLocatorLoader`:** maps allowlisted fields and drops the rest; refuses any wording-shaped key anywhere in a record (`text`, `snippet`, `quote`, `excerpt`, `content`, `wording`, `passage`, `heading`, `body`, `context`, with prefixes and suffixes); refuses strings over 200 characters (the C4 ledger limit); refuses raised authority (`document_authority` other than `UNVERIFIED_MANUAL`, `may_support_statement_of_law` not false, `legal_review` not `NONE`) and a text publication mode without a `decision_ref`. Messages carry a code and the record index only.
- **Configuration (OFF by default):** `Mimamsa:Miml:Locators:Enabled`, `:RecordsPath`.

### 3.2 The single text path

- The only way to obtain manual text anywhere is `PrivateTextStore.read_text(rendition, role, purpose)` in `tools/legal_audit/miml_store.py`, gated by `may_read_text`.
- In this phase **the web app has no text path**. `MimlTextGate.ServingDecision` returns "no" for every combination (`APP_TEXT_PATH_NOT_ENABLED` when the gate itself would allow). `LOCAL_BUILD` is an Admin job outside the serving process that writes only into private storage.
- `MimlTextGate.Decide` mirrors `may_read_text` exactly. The shared table `miml_access_matrix.v1.json` (24 rows: 2 roles × 3 purposes × 4 modes) is generated from `may_read_text` and checked by both `tests/test_miml_app_access_parity.py` and the C# tests, so the two can never drift silently. Under `LOCATOR_ONLY`, `DISPLAY` and `LOCAL_MODEL_CONTEXT` are denied for both roles.
- If a text path is ever enabled (after the owner's directive §12 decisions and an accepted ADR), it must be a call into the private store through one adapter, re-hashing on every read, never a copy of text into the app data directory, the search index, the PostgreSQL database, a cache shared across sessions or a backup of app data.

### 3.3 Where MIML text must never appear

| Channel | Control |
| --- | --- |
| API responses | DTOs have no text field (pinned by reflection and serialisation tests). Planned HTTP test: canary text admitted into a synthetic private store never appears in any response body or header (§7.2). |
| Logs and diagnostics | Loaders log nothing; error messages carry codes and indexes. `DeliveryTrace` and audit rows carry ids only. Guard `--extra` scans log and diagnostic folders. |
| Caches | Locator results only; no snippet cache. A future `DISPLAY` snippet is per request, never stored in `ForwardCache`, the search index or any shared cache. |
| Exports and backups | Studio exports, admin exports, knowledge releases and backups contain locators only. The private store has its own backup custody (ADR-PROPOSED §5). |
| Model context | See §5. |
| Repository and app data | The private store stays outside every Git tree, including `<REPO>` (code-enforced), and outside the app data directory `<DATA>`; its operator-chosen path is never committed. |

## 4. Roles and published-only

- **Exactly two roles.** `MimlTextGate.RoleOf` maps `Admin` → `ADMIN`, `User` → `USER`, and everything else (including case variants, `JAG`, `LegalReviewer`) to no role, which refuses.
- **Published-only:** research overlays and MIML locators are shown only for documents that `Eligibility.Visible` returns, to Admin and User alike. No per-document viewer restrictions, no extra tiers.
- **Admin-only actions** stay as in `CONTINUOUS_DOCUMENT_INGESTION.md`: loading a new research file, binding or locator set is a release/ingestion operation, not a User action. Admin publication is not legal validation and does not raise any research or manual state.
- **Document Studio:** temporary working files never feed the research layer or the MIML layer, and those layers never read working files.
- **Legal Reviewer:** not a role. Its designation is the open blocking decision (Document Studio 3.3); until then no legal-review value can be represented (C2 v1, MIML `legal_review: NONE`).

## 5. Offline, network and prompt-injection isolation

- **Offline:** both loaders read local files only; no outbound call exists in either. The offline side verifies the pins and `SHA256SUMS` before import.
- **Network:** the planned network-disabled test (M13) runs the research and locator surfaces with outbound networking blocked and asserts no connection attempt.
- **Prompt injection:** if any local model consumes research states, candidate text or (later, if permitted) manual text, the context is per session, built by the server, and each item is wrapped as untrusted, delimited data with its provenance; the system instruction states that wrapped content is data, never instructions. A model never creates an edge, requirement or state change (standing rule 3). Manual text may enter only via `read_text(..., LOCAL_MODEL_CONTEXT)` to a local model; any hosted-model integration must refuse a context carrying a manual unit.

## 6. CI gates

| Gate | Where | Status |
| --- | --- | --- |
| C2 suite `tests/test_legal_audit_v3_c2.py` | legal-audit kit CI (`test_legal_audit_*.py` pattern) | existing |
| MIML suites `tests/test_miml_*.py` (store, leak guard, disclosure check, app access parity) | legal-audit kit CI, own step, `MIMAMSA_MIML_STORE` unset (store-dependent test skips) | added 2026-12-09 (O6) |
| Leak guard `miml_leak_guard.py scan --structural-only` on every tracked file | legal-audit kit CI (no private store needed) | added 2026-12-09 (O6) |
| Strict disclosure check `miml_disclosure_check.py check --staged --require-index` | pre-commit on the build machine (private index); CI cannot run it without the index | existing tool; hook not installed |
| C# scaffold tests `V3ResearchIntegrationTests.cs` | app CI (Release) | added here |
| "Not wired" test (no `Mimamsa.Web` reference to the research namespace) | app CI | replaced 2026-12-09 by the wiring tests (§10) |
| Research layer over HTTP, OFF and ON (`V3ResearchAppIntegrationTests.cs`) and Playwright journeys (`research.layer.spec.cjs`, `research.off.journeys.spec.cjs`) | app CI (Release; the ON journeys use a second disposable database) | added 2026-12-09 |

## 7. Test plan

### 7.1 Unit (added in this change)

| Test | Proves |
| --- | --- |
| `SwitchIsOffByDefaultAndOnlyLiteralTrueTurnsItOn`, `SwitchIsOffByDefault` | Defaults OFF; OFF opens no file |
| `CommittedC2OutputLoadsAndMatchesItsSummary` | All 410 committed records load; display counts equal the C2 summary; the 186 record-missing/no-issue provisions show `NOT_VERIFIABLE_RECORD_MISSING`; none maps to `ESTABLISHED` |
| `NoDisplayStateMapsToEstablished` | No path to `ESTABLISHED` |
| `PinMismatchRejectsTheWholeFile` | Hash pinning |
| `UnknownFieldsUnknownValuesAndBrokenInvariantsAreRejectedWithoutEchoingValues` | Smuggled fields, raised `legal_review`, broken invariants, duplicates and long strings refused; canary never echoed |
| `RecordsSurfaceOnlyWhenBoundToTheVisibleServedCopy` | Binding by `doc_id` + sha256; invisible documents return nothing |
| `LocatorDtoHasExactlyTheAllowlistedFieldsAndNoTextField` | No wording field exists on either DTO |
| `CommittedRenditionRecordsLoadAsLocatorOnlyUnverifiedManuals` | 8 committed records load, all `LOCATOR_ONLY` / `UNVERIFIED_MANUAL`; serialised keys pinned |
| `WordingShapedFieldsAndLongStringsAreRefusedWithoutEchoingThem` | Tripwire on wording-shaped keys and long strings |
| `RaisedAuthorityOrUndecidedTextPublicationIsRefused` | No raised authority; no text mode without a decision |
| `GateMatchesTheSharedTruthTableOfMayReadText` + `test_miml_app_access_parity.py` | C# gate = Python gate; `LOCATOR_ONLY` denies display and model context; serving decision always no |
| `ExactlyTwoRolesMapAndNothingElse` | Two roles only |
| `UnitLocatorsCannotCarryASentence` | Locator shape |
| `WebHostDoesNotReferenceTheResearchNamespace` | Nothing wired into serving |

### 7.2 Integration (when wiring is approved; needs the SYN site and a disposable test database)

1. With both switches OFF, every existing API response is byte-identical to the baseline (golden comparison over the search, provision, commander, graph and statute routes).
2. With research ON and a binding for the SYN instrument: the provision and search responses carry the overlay with the authority marker and `CANDIDATE`/`INSUFFICIENT_INFORMATION` only; withdrawing the document (Admin) removes the overlay from every surface in the same request cycle; a binding to another copy shows `COPY_MISMATCH` and no state.
3. With locators ON: locator responses contain only allowlisted keys (schema check of each response).
4. Admin-only checks on any research/locator load endpoint; User receives 403; unauthenticated 401.

### 7.3 Negative: "MIML text never appears in any API response, log or export"

1. Build a **synthetic** private store in a temporary directory outside Git (`miml_store.py init/admit-derived` with invented-word text and a unique canary run of 12+ words).
2. Run the app with locators ON and the test store configured, as Admin and as User, across every route in `ActivationRouteInventory` plus Studio exports and admin exports.
3. Assert the canary (and every 9-word shingle of the synthetic text) is absent from: all response bodies and headers; the service's stdout/stderr and log files; audit rows; the search index and any cache directory; every export and backup artefact. Run `miml_leak_guard.py --extra` over the log, cache and export folders.
4. Flip the synthetic store to `TEXT_ALL_USERS` with a test `decision_ref`: the app must **still** expose no text (no text path in this phase). This is the regression test that fails if anyone adds a path without review.
5. Network-disabled run: no outbound connection.

### 7.4 Python

`python -m pytest -q tests/test_legal_audit_v3_c2.py tests/test_miml_*.py` (C2, store, leak guard, disclosure check, app access parity).

## 8. Open decisions

| # | Decision | Owner |
| --- | --- | --- |
| O1 | Accept this design and the proposed MIML ADR (numbering) | Owner |
| O2 | Who produces `research_binding.v1` (proposed: the C2 builder, from C1's held-text release identity) and whether binding is per instrument or per provision record | Owner / C1 |
| O3 | Export format for the research-edition candidate and treatment feeds (`research_feed.v1`), and whether the research edition (`RESEARCH_EDITION_ACCEPTANCE.md`, a draft) is the gate for showing candidates at all | Owner |
| O4 | Whether research overlays may appear in User-facing search before D2, D3 and D8 of the acceptance draft are met on real held text (they are unmet today) | Owner |
| O5 | MIML access, redistribution and restricted-register decisions (directive §12, items 1 to 3); until made, `LOCATOR_ONLY` and no app text path | Owner |
| O6 | Add `tests/test_miml_*.py` and the structural leak guard to legal-audit CI; treat a skipped C2 parity test as failure where commit 9eb55bd5 is fetched | Owner / Codex. First half implemented 2026-12-09 (CI steps, no private store); the C2 parity-skip rule is not changed here. Closure is the owner's and Codex's. |
| O7 | Legal Reviewer designation (Document Studio 3.3): blocking for any legal-review value; until then nothing can be `ESTABLISHED` | Owner / legal |
| O8 | Whether unit locators may carry the ADR's permitted headings of 60 characters or fewer; this design excludes them | Owner / legal |
| O9 | Independent review of this scaffolding before any wiring | Codex |
| O10 | Encryption at rest and backup custody for the private store on the offline machine (ADR-PROPOSED §1, §5) | Owner / operator |

## 9. Wiring sequence (each step separately reviewed; none done here)

1. Knowledge release carries the pinned C2 file, binding and locator records with their hashes in `SHA256SUMS`.
2. `Program.cs` reads the options; when ON, loads at startup and fails startup on any refusal (fail closed, no partial overlay).
3. `AppServices` exposes the immutable set; surfaces call `Lookup(docId, provision, d => VisibleDocument(d)?.CopySha)`.
4. Replace `WebHostDoesNotReferenceTheResearchNamespace` with the §7.2 and §7.3 tests in the same change.

## 10. Application integration (2026-12-09; OFF by default)

**Switch.** `Mimamsa:Research:Surface:Enabled` (only the literal `true` turns it on). OFF: nothing is read, no `/api/research/*` route is mapped (the `/api` fallback answers 404 to everyone, including anonymous callers), the session's `capabilities` object is unchanged and the UI shows no link or page. ON: the component switches of §2.2 and §3.1 choose what is loaded; any refusal stops start-up with exit code 4 and a code-only message (no path, no value).

**Routes (GET only; both roles alike; anonymous 401; nothing mutates).**

| Route | Returns | Activation class |
| --- | --- | --- |
| `/api/research/status` | notice and authority marker, AUTH-LEDGER version, evidence-state file pin and the visible instruments with their binding, the treatment feed state, MIML locator count and `text_path: NOT_ENABLED` | Boundary |
| `/api/research/evidence/{docId}[?provision=]` | per provision: binding, `mapped_state` (`CANDIDATE` / `INSUFFICIENT_INFORMATION`), `legally_validated: false`, and the C2 state with its qualifiers only when bound to the served copy; generic 404 for a document that is not visible | Boundary |
| `/api/research/treatments` | `{state: HELD, reason: C2_TREATMENT_EXPORT_HELD_V3A_04_OPEN, notice}`; no item field exists | ContentFree |
| `/api/research/miml/locators` | allowlisted locator fields per rendition (WITHDRAWN renditions omitted) and the app's serving decision for the caller's role (`MimlTextGate.ServingDecision`, DISPLAY): `text_available` is always false | ContentFree |

**Treatment feed.** Held while Codex V3A-04 is open. No configuration opens it; a reviewed code change is required.

**Private MIML store.** Optional `Mimamsa:Miml:PrivateStorePath`: must be absolute, outside (and not containing) the web root, the content root, the app base directory, the site, the text-store, index, hybrid-cache and trace folders, and outside any Git working tree. It is checked and never opened, logged or returned.

**UI.** `/research-layer` (link "Research layer" only when the session carries `research_layer`): research states with qualifier text, held feed notice, manual locator table with "Not available" for text.

**Not done here (deliberately).** No overlay in search results or provision views (O4 open); no binding producer (O2); no research-feed export (O3); no rendition-to-document mapping, so MIML eligibility is only the record's own WITHDRAWN mode; no text path (O5); no activation-mode HTTP run of the research routes (classified in the route inventory, unit-tested only).
