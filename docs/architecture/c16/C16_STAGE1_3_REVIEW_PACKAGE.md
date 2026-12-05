# C16 Tranche B, Stages 1–3: consolidated independent review package

**Label: DEVELOPMENT. Acceptance levels used here are FIXTURE, SYNTHETIC and REAL-SAMPLE. Nothing is FULL-CORPUS.**
This package is development documentation for an independent reviewer. It is not an acceptance, a legal approval, a
production activation, or an oracle, holdout, AUTH-LEDGER, trust or contract change. No HF access was used.

**Implementation completion is NOT independent acceptance.** Every item in this package carries one of four statuses
(section 13). No item in Stages 1–3 is "Accepted by owner". The only independent reviews on record were made on
earlier heads and raised findings; none of the closures has been independently re-reviewed.

Scope: PRs #82 and #87–#96, with the Tranche B plan (#81) as background. Sources are cited as `file:line`, as a PR
number with comment id, or as a CI run id. Paths are repository-relative. `EV/` = `app/b1/evidence/`.

---

## 1. Consolidated review head and reviewed commits

**Review head:** branch `claude/c16-s3-review`, draft PR #97 against `claude/c16-cp1`. It was built from
`origin/claude/c16-s3-integration` (#93 @ `8d263a0c`) with three `--no-ff` merges, in this order:

| Step | Merged | Merge commit | Conflicts |
| --- | --- | --- | --- |
| 1 | #95 `claude/c16-b01-classification` @ `7af86eac` | `295d37cc` | none |
| 2 | #96 `claude/c16-s3-acceptance` @ `f6b2609d` | `452499e6` | none |
| 3 | #94 `claude/c16-stage4-plan` @ `fe9e6cd2` | `6ce55242` | none |

The merge head is `6ce55242`. Two commits follow it:
- `251ac604` adds this package.
- The review-gap commit (section 7.1) adds:
  - the INT-2.7b test, plus the content-free `search_hybrid` field in `/api/diag/memory`;
  - the CP-1 §7.8 deterministic test, plus the test-only `TestBeforeReject` hook;
  - the register updates (CP-1, S3-B);
  - the S3-B and S3-D report figure corrections;
  - the Windows TextStore root-cause fix: every SQLite command is now disposed (section 9, item 12).

No functional behaviour changes; the fix changes only when database file handles are released.

Checks at `6ce55242`:
- `git diff 7af86eac 6ce55242 -- app/importer/` is empty. #95's `classification_issues` and its tests are byte-identical on the review head.
- `git diff f6b2609d 6ce55242 -- app/b1 .github` contains only #95's evidence files (`EV/c16_b01_classification/*`) and one added register row. #96's code and journeys are unchanged.

No existing branch was merged into.

### 1.1 Reviewed commit per PR

GitHub state was read on 2026-12-05. All are OPEN drafts, and none is merged.

| PR | Title (short) | Base | Head branch | Reviewed head |
| --- | --- | --- | --- | --- |
| #81 | Tranche B implementation plan (background) | legal-knowledge/v2.5-staging | claude/c16-tranche-b-plan | `65bae509cd3281cd0f6f3a74b27a35098f1ca842` |
| #82 | Stage 1 interface checkpoint (contract 2.1) | legal-knowledge/v2.5-staging | claude/c16-b-interfaces | `1e3060def474d8486d853b62bd5a25d9bc04372b` (code `46ef1846`) |
| #87 | CP-1 integrated degraded vertical slice | claude/c16-b-interfaces | claude/c16-cp1 | `4ba059fa136edf478c8dd7bd12bfe0221988145c` |
| #88 | S3-C install, backup, restore (B07/B08) | claude/c16-cp1 | claude/c16-s3c-install | `55f0636a2b93a1667a4ce418f698a7ad40687e0c` |
| #89 | S3-D in-process swap, boundary on all surfaces | claude/c16-cp1 | claude/c16-s3d-runtime | `6e59eb2b9ed0e17fd32ec1d6280a8f3614baf594` |
| #90 | S3-B B04 verifiers, adoption, B10 dev path | claude/c16-cp1 | claude/c16-s3b-verify | `0626ea723677250a592e64f3d3b4d0b0337d3d29` |
| #91 | S3-A real-corpus adapter, kbuild, streaming import | claude/c16-cp1 | claude/c16-s3a-build | `548c205d7fb675a95d42a0a705ee478da107ca5f` |
| #92 | S3-E hybrid retrieval | claude/c16-cp1 | claude/c16-s3e-hybrid | `bf22a76ece9e478daa10170b5c68b97948a884be` |
| #93 | Stage 3 integration (S3-A/B/C/D/E) | claude/c16-cp1 | claude/c16-s3-integration | `8d263a0c0746e40ae7481efe9641e9e1eda6d060` |
| #94 | Stage 4 execution plan (docs only) | claude/c16-s3-integration | claude/c16-stage4-plan | `fe9e6cd2888472f6723400e1577a5f8e46acce00` |
| #95 | B01 strict classification check | claude/c16-s3-integration | claude/c16-b01-classification | `7af86eacae3f753da544c6b9067aa5525f8c05e6` |
| #96 | Stage 3 integrated acceptance journeys | claude/c16-s3-integration | claude/c16-s3-acceptance | `f6b2609df973e279608366523dc6388afc5c7891` |
| **#97** | **Consolidated review head (this package)** | claude/c16-cp1 | claude/c16-s3-review | **`6ce55242`** (code) |

The #93 merge order and its merge commits are in `EV/c16_s3_integration/INTEGRATION_REPORT.md:12-19`:
- #90 (which contains #89 @ `6e59eb2b`) → `5f3b4ccf`
- #92 → `fba4d97f`
- #88 → `35d436f7`
- #91 → `b0bd4cff`
- then fixes `996e7492`, `211ac42c` and `0251b08d`, the report `ba9d0e75`, and tests `7d2c36d1`.

CP-1 (#87) contains B03 (#83), B06 (#86), B01 (#85) and B02 (#84) on top of #82 (#87 body).

**Plan mapping.** The plan has five owner stages (`C16_TRANCHE_B_IMPLEMENTATION_PLAN.md:619-631` on `claude/c16-tranche-b-plan`):
- #82 is Stage 1.
- #87 is Stage 2 / CP-1.
- The PRs titled "Stage 3" also deliver work the plan places in Stage 4: B07/B08 in #88, and the B10 development path in #90.

---

## 2. Architecture and component interaction

### 2.1 Components

Headings are from the plan, `C16_TRANCHE_B_IMPLEMENTATION_PLAN.md:241-615`.

| Id | Component | Implementation (main entry points) |
| --- | --- | --- |
| B01 | Site importer, contract 2.0/2.1 | `app/importer/mimamsa_importer/importer.py` `import_release(..., stage_only)`; `c16.py` `run` (:521), `classification_issues` (:196); `streaming.py` |
| B02 | Central build S0–S9 | `app/kbuild/mimamsa_kbuild/cli.py` `run_build` (:65); `stages.py` `s0_spec`…`s9_verify` (:116–:1058); `delta.py`; `generations.py` |
| B03 | Knowledge rows and restricted loader | `Mimamsa.Core/Knowledge/KnowledgeRowLoader` (`kr_<n>_staging`); `IF/B03_KNOWLEDGE_ROWS.md` |
| B04 | Component verification and accelerator adoption | `Mimamsa.Core/ComponentVerification/*Verifier` (GRAPH, LEXICAL_INDEX, VECTOR_PACK, KNOWLEDGE_ROWS, TEXT_STORE) |
| B05 | Signed release assembly | `stages.py` `s7_assemble` (:978), `s8_sign` (:1038), `release.py` |
| B06 | Activation journal | `Mimamsa.Core/Activation/ActivationEngine` (`Transition` :232, `Recover` :391, `Restore` :444, `Prune` :172); `ActivationJournal`, `WriterLease`, `ControlChannel`, `ExclusionReader`, `KnowledgeActivationDatabase` |
| B07 | Offline installer | `app/installer/windows/Install-MimamsaDev.ps1`; `Mimamsa.Core/Install/InstallCli`, `InstallPreflight`, `SiteDatabaseSetup` |
| B08 | Backup and restore | `Install/SiteBackup.Create` (:193), `Verify` (:302), `BackupCrypto`, `SiteRestore.Run` (:233) |
| B09 | Full-corpus acceptance (Stage 5) | not built |
| B10 | Model release (development path only) | `Mimamsa.Core/Activation/ModelStaging` (:42); `Mimamsa.Hybrid/VerifiedVectors.Load` (:55); `DenseIndex.FromVerifiedPack` (:99) |

`IF/` = `docs/architecture/c16/interfaces/`. Line numbers come from the review head.

### 2.2 End-to-end flow

```mermaid
flowchart TD
  subgraph Central["Central build host (online, B02/B05)"]
    P[Producer exchange<br/>GENERATION.json pinned by sha256] --> S0[S0 spec + pins<br/>fetch plan via config_sha256]
    S0 --> S1[S1 fetch HF @ pinned revision<br/>netguard allow-list]
    S1 --> S2[S2 validate contract 2.0/2.1]
    S2 --> S3[S3 text / page markers]
    S3 --> S4[S4 v1 bundle]
    S4 --> S5[S5 reference import]
    S5 --> S6[S6 accelerators:<br/>TEXT_STORE, LEXICAL_INDEX, GRAPH, KNOWLEDGE_ROWS<br/>integrity register]
    S6 --> S7[S7 assemble MKR-1 manifest]
    S7 --> S8[S8 SHA256SUMS + .sig<br/>dev key; owner offline key in production]
    S8 --> S9[S9 verify: full rebuild parity<br/>+ central B04 checks, expected_activation]
  end
  S9 -->|release media| M[(Signed release<br/>FULL or DELTA)]
  subgraph Site["Offline site (B07/B01/B03/B04/B06)"]
    I[B07 offline install<br/>layout, measured preflight, hardened DB roles,<br/>virtual service accounts, ACLs] --> IM
    M --> IM[B01 streaming import, stage_only<br/>signature over SHA256SUMS, every digest,<br/>signed component inventory, admission, receipts,<br/>I-5, strict classification, DOWNGRADE_OR_REPLAY]
    IM --> V[(Vault: originals + derivatives<br/>release as shipped; withdrawn copies<br/>materialised and marked locally_excluded)]
    V --> ST[Staging: GenerationStaging<br/>B03 rows into kr_n_staging<br/>B04 verify against release as shipped]
    ST --> MK[Staging marker<br/>binds files, components, staged-row digests]
    MK --> J[B06 journal<br/>BEGIN → re-validate marker → DECIDED → DB_APPLIED → OPEN]
    J --> SW[In-process swap<br/>PREPARE → PREPARED → OPEN<br/>old generation pinned until drained]
    SW --> RB[Response boundary<br/>ActivationBoundary: current signed exclusions<br/>final check before commit, 45 routes]
    RB --> U[Users and Admin]
    J --> BK[B08 encrypted backup to media]
    BK --> RS[B08 restore on fresh install<br/>re-import whole retained set from media,<br/>raise lease epoch floor, recover to journal head]
    RS --> J
    J --> RL[Rollback to a retained release only<br/>replay guard unchanged]
    RL --> SW
  end
  subgraph Intel["Intelligence release (B10, development only)"]
    MR[Model release: ONNX, tokenizer,<br/>VECTOR_PACK over the release as shipped] --> MS[ModelStaging<br/>signature purpose model, inventory,<br/>self-test, pack spot re-embed]
    MS --> VV[VerifiedVectors.Load → FromVerifiedPack<br/>0 passage embeds; query params must equal pack]
    VV -->|scorer or lexical-only| SW
  end
```

### 2.3 Activation, swap and boundary interaction

```mermaid
sequenceDiagram
  participant CLI as Activation CLI / service (B06)
  participant DB as PostgreSQL (kr_n, views)
  participant Web as Web (GenerationHost, ActivationParticipant)
  participant B as ActivationBoundary
  participant X as ExclusionReader (signed exclusions)
  CLI->>CLI: lease (writer epoch), BEGIN
  CLI->>CLI: re-validate staging marker (full re-hash)
  alt marker or rows changed
    CLI->>CLI: ABORTED (STAGING_EVIDENCE_INVALID / PARTICIPANT_NOT_PREPARED)
  else valid
    CLI->>Web: PREPARE over named pipe
    Web->>Web: LoadSlot(target, includeLocallyExcluded: true), VerifiedScorer
    Web-->>CLI: PREPARED
    CLI->>CLI: DECIDED
    CLI->>DB: DB_APPLIED (rename schema, views)
    CLI->>Web: OPEN
    Web->>Web: switch slot, ENTER_SWITCHING → 503 activation_not_serving window
    Web->>Web: old slot released after last ReaderPin
  end
  Note over Web,B: every request is pinned to one generation (0 mixed responses)
  Web->>B: response ready
  B->>X: current EffectiveExclusions
  B-->>Web: final check before commit: withheld (404) / absent / served
```

### 2.4 Backup, restore and rollback

```mermaid
flowchart LR
  A[Site A serving G4] -->|E1 withdrawal| A
  A --> BK[Encrypted backup<br/>journal, exclusions, DB dumps, uploads, config]
  A -->|E2 withdrawal, later activations| A2[Site A after backup<br/>append-only stores copied separately]
  A2 --> D[Destroy site A]
  BK --> R[Restore onto fresh site B]
  A2 -->|late append-only stores| R
  R --> RI[Re-import retained set G4, G3, G2 from media<br/>stage-only + staged]
  RI --> EF[Raise writer-lease epoch floor<br/>above the restored journal]
  EF --> REC[Recover to journal head]
  REC --> SV[Serves exactly what A last served<br/>E1 and E2 intact; latest exclusions win]
  SV --> RB1[Rollback G4→G3→G2, in process]
  RB1 --> FW[Forward G2→G4]
  SV -.-> RF[Rollback to G1, not retained: refused<br/>re-import of older G1: DOWNGRADE_OR_REPLAY]
```

Sources:
- the S3-C journey, `EV/c16_s3c/S3C_REPORT.md:66-80`;
- the acceptance swaps and sweeps, `EV/c16_s3_acceptance/ACCEPTANCE_REPORT.md:58-66`;
- B06 swap, `IF/B06_ACTIVATION_JOURNAL.md:137-157`;
- integration decisions 2.2/2.3, `INTEGRATION_REPORT.md:36-57`.

---

## 3. Contract changes: 2.0 frozen, 2.1 additive

### 3.1 2.0 frozen semantics

- **Freeze.** Contract 2.0 was frozen at reviewed head `80527921` and merged as `5bdc8e68` (`IF/README.md:4`; `STAGE4_EXECUTION_PLAN.md:6`).
  - **Discrepancy for the reviewer:** the header lines `C16_CORPUS_INTEGRATION_CONTRACT.md:3` and `C16_KNOWLEDGE_RELEASE_ARCHITECTURE.md:3` still say "not frozen".
- **What is frozen** (`C16_CORPUS_INTEGRATION_CONTRACT.md`):
  - additive over v1, where the conservative value wins (:31-36);
  - identity layers and never-equate rules (:38-79);
  - field status, with `null` = not applicable (:81-89);
  - closed record kinds (:132);
  - prohibited assumptions P1–P17 (:134-156);
  - evidence anchors, where permissions are ANDed (:190-275);
  - relationship categories, with `legally_validated` refused at AUTH-LEDGER v0 (:279-341);
  - the taxonomy and classification rules C16-FOLDER-SUBJECT, C16-FOLDER-PROVLIST and C16-FN-PROVLIST (:343-395);
  - the canonical exchange format and deterministic ids (:399-463);
  - admission gates G01–G10 (:465-509);
  - rule codes (:511-532);
  - transport (:543-554);
  - owner decisions D1–D6 and defaults Q1–Q8 (:556-580).
- **Versioning.** A minor version may add optional fields or enum values that consumers may refuse. A breaking change needs major 3 and independent review (`C16_CORPUS_INTEGRATION_CONTRACT.md:536`).
  - 2.1 adds new record kinds and schemas only. No 2.0 schema, rule or fixture changes meaning (`IF/README.md:9-11`).
  - Where 2.1 governs 2.0 prose, it is "a tightening or a byte-level precision, never a relaxation" (`IF/README.md:36`).
  - A minor version cannot relax a rule (`EV/c16_b01_classification/B01_CLASSIFICATION_REPORT.md:118-119`).

### 3.2 Adopted additive 2.1 items

The list is from `IF/README.md:19-46`.

| # | Item | Where specified |
| --- | --- | --- |
| 1 | Typed gate-receipt artefacts (I-1, FG-RECEIPTS interface), fail-closed resolution, negatives NR01–NR18 | `IF/CONTRACT_2_1_GATE_RECEIPTS.md:9-103` |
| 2 | B01 producer/consumer interface, validation levels, error codes, I-5 legacy rules | `IF/B01_PRODUCER_CONSUMER_INTERFACE.md:5-76` |
| 3 | B02 central build spec S0–S9, stage manifest and resume, host budget, determinism | `IF/B02_CENTRAL_BUILD_SPEC.md:5-66` |
| 4 | B03 knowledge rows: 9-table allowlist, I-2 graph tables under GRAPH, ROWS_REDERIVE_COMPARE, loader without CREATE, I-3 migrations | `IF/B03_KNOWLEDGE_ROWS.md:5-105` |
| 5 | B06 activation journal, writer epoch, single-writer lock, control channel, I-6 exclusion reader, SC01–SC31 | `IF/B06_ACTIVATION_JOURNAL.md:11-135` |
| 6 | B04 component verification and the CP-1 slice | `IF/B04_COMPONENT_VERIFICATION.md:5-55` |
| 7 | Per-source accounting register, R1–R7; `compare_declared` binds path and provenance (C16-I21-03) | `IF/B01...:78-111` |
| 8 | Exact component digests; bundle-independent `text_store_source_digest` | `IF/B04...:57-91` |
| 9 | v7 candidate-set files, CS1–CS5 | `IF/B01...:113-137` |
| 10 | Lexical-only releases and the model gate (K1, K2, M1, M2; SC26–SC31) | `IF/B06...:100-135` |
| 11 | Kind-specific verifiers (flagged), seeded samples, vector params sidecar, tolerance per (model, ORT) pair, B10 development path | `IF/B04...:93-114` |
| — | B04 outcome tightenings from C16-I21-01/02: REBUILD_REQUIRED, UNCALIBRATED_IN_PRODUCTION, INVALID_INPUT, CONTRACT_INVALID | `IF/B04...:19-46` |
| — | B06 PREPARE/PREPARED in-process swap (flagged additive, S3-D) | `IF/B06...:137-157` |
| — | `C16_LOCALLY_EXCLUDED_AT_SERVING` clarification (S3-C) | `EV/c16_s3c/S3C_REPORT.md:87`; `app/importer/mimamsa_importer/c16.py:733` |

All flagged items await OG-6, the independent acceptance of 2.1 (`STAGE4_EXECUTION_PLAN.md:430`).

### 3.3 Flagged items: proposed, not yet in the contract

**`base_manifest_sha256` (DELTA base binding)**
- Schema: `KNOWLEDGE_RELEASE_MANIFEST_SCHEMA.json:71-100`. The field is nullable and required for DELTA.
- Architecture: the base must be ACTIVE and equal the active manifest's sha256 (`C16_KNOWLEDGE_RELEASE_ARCHITECTURE.md:212`).
- Working definition: the sha256 of the base `KNOWLEDGE_RELEASE.json` bytes. The code itself flags it: "the contract does not yet fix this definition" (`app/kbuild/mimamsa_kbuild/delta.py:17-18`).
- Real value: `97ed4472…` (`EV/c16_s3a/S3A_REPORT.md:55`).
- Status: open, to be fixed as a 2.1 item with golden values (`STAGE4_EXECUTION_PLAN.md:107-110,129`). S4-01 depends on it.

**Fetch-plan pinning**
- The plan `specs/<name>.fetch.json` (`mimamsa-kbuild-fetch-plan/1`) is pinned through the `config_sha256` of tool `mimamsa_kbuild.fetch_plan`, because the spec schema is closed (`app/kbuild/mimamsa_kbuild/real_corpus.py:15-17,33-34`).
- A mismatch is refused with `BUILD_PIN_MISMATCH` (`real_corpus.py:68`).
- Real plan sha: `291c8de3…` (`S3A_REPORT.md:33`).
- Status: open. A dedicated spec field is proposed (`S3A_REPORT.md:177`; `STAGE4_EXECUTION_PLAN.md:430,443`).

**Integrity register format**
- File: `registers/integrity.jsonl`, one canonical row per shipped original: `{record_kind:"integrity_entry", sha256, bytes, media_type, page_count, doc_ids[], source}` (`app/kbuild/mimamsa_kbuild/release.py:7-10`).
- Its format string is "mimamsa-kbuild-integrity-register/0 (proposed contract 2.1 addition; not yet in the contract)" (`release.py:23`).
- The architecture requires only "schema; hashes equal the vault" (`C16_KNOWLEDGE_RELEASE_ARCHITECTURE.md:90`).
- Status: open (`S3A_REPORT.md:179`).

**Composite generation**
- Q8: "A corpus generation may pin several immutable HF inputs with per-source provenance in one composite GENERATION.json" (`C16_CORPUS_INTEGRATION_CONTRACT.md:580`).
- Generation id: `CG-<yyyymmdd>-<label>-<8 hex>` (`:79`).
- Pinning: the exchange is pinned by the sha256 of its GENERATION.json bytes (`IF/B01...:38`). Accounting binds `generation_manifest_sha256` (`IF/B01...:101`).
- **No derivation rule for the 8-hex suffix or a composite digest was found.**
- Only the producer may publish a composite generation. kbuild ships the last generation of a succession, because a build-side merge would not be contract-valid (`app/kbuild/mimamsa_kbuild/generations.py:3-20`; `S3A_REPORT.md:180`).
- Status: open.

**Proposed additive 2.1 item C21-GEN-ID-SUFFIX (recorded by this review; no rule is proposed or assumed)**
- **Gap.** Contract 2.0 fixes the generation id form `CG-<yyyymmdd>-<label>-<8 hex>` (`C16_CORPUS_INTEGRATION_CONTRACT.md:79`) and the pattern `^CG-[0-9]{8}-[a-z0-9-]{1,40}-[0-9a-f]{8}$` (`C16_SHARED_DEFINITIONS_SCHEMA.json:40`). It does not say how the 8 hex characters are derived. That applies to single generations and to Q8 composite generations, which pin several HF inputs (`:580`).
- **Searched and not found:** the contract, the architecture, `interfaces/` (B01, B02, CONTRACT_2_1_GATE_RECEIPTS), the contract package `app/contract/mimamsa_contract/c16*` and its fixtures, and kbuild (`generations.py`, `stages.py`).
- **What depends on it:**
  - Today a consumer can check only the pattern. It cannot recompute the suffix from the GENERATION.json bytes or from the pinned HF inputs. So the suffix gives no integrity binding.
  - Integrity rests on the sha256 of the GENERATION.json bytes (`IF/B01...:38`) and on `generation_manifest_sha256` in accounting (`IF/B01...:101`).
  - Two composite generations with the same date and label could differ only in an unconstrained suffix.
- **What the 2.1 item must settle** (questions only; the answers are owner and producer decisions under OG-6):
  - whether the suffix is derived or only an opaque unique token;
  - if derived, from which canonical preimage: the GENERATION.json bytes, or the ordered list of pinned (repo, revision, purpose) inputs for a composite;
  - golden values beside `v2_1/digests/golden.json`;
  - whether B01 must recompute it and refuse a mismatch.
- **Until then:** B01 and kbuild treat the suffix as an opaque string, and nothing in Stages 1–3 relies on it for integrity.

**OD-C16-B01-CLS-01 (classification extensions)**
- The R6 producer (`c16_exchange_v21.py` @ `61256c56`) emits:
  - per-level subjects with non-injective ids;
  - rule `C16-PROVISION-NAVIGATION`;
  - whole-label matched text;
  - "Army Act, 1950" readings;
  - 488 readings the pinned rules do not make.
- B01 refuses this package (`B01_CLASSIFICATION_REPORT.md:205-214`; codes at :80-86).
- There are two contract-consistent resolutions (:215-226):
  - **Producer side:** emit `adapters.classify_path`. This keeps the 1,822 / 1,785 / 37 accounting (:193-195).
  - **Additive 2.1 item:** owner-confirmed rule versions (R8), a register of admitted rule ids and versions in the exchange, injective node ids, and a pinned adapter that B01 recomputes.
- Until then `PINNED_CLASSIFICATION_RULES` is the whole admitted set: (C16-FOLDER-SUBJECT, C16-FOLDER-PROVLIST, C16-FN-PROVLIST) at 1.1 (:131, :227-228).

**Vector pack pooling: only `mean` is admitted**
- Params sidecar: `{format: mimamsa-vector-pack-params/2.1, …, pooling: mean, normalised: true}` (`IF/B04...:105`).
- Code:
  - Python reference: `"pooling": "mean"` (`app/contract/mimamsa_contract/c16/verification.py:172`).
  - .NET: `public const string Pooling = "mean";` with `Parse` refusing any other value (`app/b1/src/Mimamsa.Core/ComponentVerification/VectorPackVerifier.cs:37,43`).
  - Serving compares query pooling with the pack (`app/b1/src/Mimamsa.Hybrid/VerifiedVectors.cs:34`).
- **Consequence:** a CLS-pooled model can never pass. This includes S3-E's bge-m3 candidate, which is CLS-pooled (`app/b1/hybrid/manifests/bge-m3.json:5`).
  - B10 staging refuses `pooling: cls` with `MODEL_VECTOR_PACK`.
  - Under activation, a CLS query embedder gives lexical-only `QUERY_EMBEDDING_PARAMS_MISMATCH` (`ACCEPTANCE_REPORT.md:131-132,222-224`).
- This bears on OD-S4-14 option (b) (`STAGE4_EXECUTION_PLAN.md:428`).
- Status: owner and contract decision, open (section 10).

---

## 4. Findings register

For each finding, the verdict reflects whether its closure was checked at the review head:
- the implementing commit is an ancestor of `6ce55242` (`git merge-base --is-ancestor`);
- the named test exists at the review head (`git grep`).

Only the reviews on #81, #82 and #87 are formal GitHub reviews. #88–#96 have no GitHub reviews (section 13).

| Finding | PR / source | Sev | Issue | Implementing commit(s) (ancestor of head) | Proving test(s) at review head | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| C16-I21-01 | #82, review 6094951004 (REVISE) | P1 | Calibration bypass after rebuild | `46ef1846` yes (register `1e3060de`, merged `2d2696d6`) | `test_production_rebuild_cannot_bypass_calibration` (`app/contract/tests/test_c16_interfaces.py:303`), `test_production_lexical_only_with_uncalibrated_checks_fails_closed` (:317); .NET `C16Cp1OutcomeTests.DotnetOutcomeEqualsThePythonReference` (:21) | Implemented+tested; not re-reviewed |
| C16-I21-02 | #82, 6094951004 | P1 | Outcome claimed a rebuild without evidence | `46ef1846` yes | `test_absent_cheap_key_is_missing_and_needs_a_verified_rebuild` (:326), `test_failed_or_unevidenced_rebuild_does_not_serve` (:346), `test_missing_or_malformed_contract_refuses` (:359), `test_unknown_mode_state_kind_or_rebuild_refuses` (:372). Expectation in `test_activation_outcome_rules` (:279) changed and flagged (`IF/REVIEW_CLOSURE_REGISTER.md:15`) | Implemented+tested; not re-reviewed |
| C16-I21-03 | #82, 6094951004 | P2 | Accounting comparator scope | `46ef1846` yes | `test_accounting_negatives_fail_closed[NC05,NC06,NC07]` (`test_c16_interfaces.py:449`); importer cases `nc05-different-revision`, `different-repo`, `v7-candidate-set-digest`, `generation-pin` (`app/importer/tests/test_c16_importer.py:649`) | Implemented+tested; not re-reviewed |
| C16-CP1-01 | #87, review 6094953279 | P1 | Withdrawal not on every surface; `/sections` skipped the boundary | `4ef6c7bd`, `985a0e11` yes | `C16Cp1BoundaryTests.EveryMappedRouteIsClassifiedAndTheInventoryHasNoStaleEntries` (:25), `TheFinalCheckNamesEveryServedDocumentAndHeldCopyInTheBody` (:68), `EverySurfaceIsBehindTheBoundaryAndOnlyUnknownRoutesAreRefused` (:41); slice checks `route_inventory_startup_self_check`, `boundary_withheld`, `boundary_search_filtered` (`C16Cp1SliceTests.cs:371,443,449`); acceptance sweeps over all 45 routes (`ACCEPTANCE_REPORT.md:68-90`). The two CP-1-era items, `DocumentSurfacesAreBehindTheBoundaryAndEverythingElseDerivedIsRefused` and the check `refused_under_activation`, were superseded by S3-D `f922e8f8`. The register now names their successors, checked to assert the CP1-01 property: (1) `EverySurfaceIsBehindTheBoundaryAndOnlyUnknownRoutesAreRefused` asserts `/sections` and every document surface `Boundary`, and no mapped route `Refused`; (2) the slice checks `served_behind_boundary`, `boundary_filtered_surface` and `boundary_withheld` assert content-free bodies after the withdrawal, for both exclusion kinds (`C16Cp1SliceTests.cs:366-469`) | Implemented+tested (fixture); register updated; not re-reviewed |
| C16-CP1-02 | #87, 6094953279 | P1 before real data | Stale or incomplete staging evidence | `27d9eaa9`, `64011dce` yes | Slice checks `marker_binds_release_files_components_and_db`, `corrupted_marker_not_installed`, `stale_marker_from_another_release_not_installed`, `foreign_marker_not_installed`, `missing_lexical_index_fails_staging`, `failed_restaging_leaves_no_marker`, `staging_lease_excludes_a_second_stager`, `mutation_after_staging_refused_at_decided`, `staged_rows_tampered_refused_at_decided`, `development_engine_accepts_restored_evidence` (`C16Cp1SliceTests.cs:202-322`); J1 `acc_staging_marker_bound_G1..G4` | Implemented+tested (fixture scope); production wiring B07 dev only; not re-reviewed |
| C16-CP1-03 | #87, 6094953279 | P1 before real data | Response-boundary linearisation | `4ef6c7bd`, `985a0e11` yes | `linearised_after_acceptance` (`C16Cp1SliceTests.cs:429`); `C16S3dWebTests.cs:386,389` (Range bounded drain) | Implemented+tested (fixture scope); not re-reviewed |
| C16-CP1-04 | #87, 6094953279 | P2 | Production must not activate a dev-only uncalibrated fixture | `27d9eaa9`, `64011dce` yes | `production_staging_refuses_dev_signed_release` (:237), `outcome_refused_in_production_uncalibrated_*` (:185), `production_engine_refuses_development_staged_release` (:321); `C16Cp1OutcomeTests.EveryCurrentContractIsUncalibratedSoProductionRefusesTheCp1Release` (:33) | Implemented+tested; blockers tracked in section 11; not re-reviewed |
| C16-B01-CLS-01 | owner directive; register row on #87, fix #95 | P1 | `da0775b6` (PR #85) weakened classification to presence-only | strict rule `7af86eac` yes; `11c8e3c7` kept as cherry-pick `5fc05cc4` (yes); `da0775b6` **not** in head | `app/importer/tests/test_c16_classification.py` (37 collected, 23 functions); restored assertions in `test_c16_importer.py:422,442`; `test_unresolved_graph_node_is_validated_without_unhashable_consumer_crash` (:484). Re-run at review head: **37 passed**, importer **280 passed** (section 7) | Implemented+tested; OD-C16-B01-CLS-01 OPEN |
| S3B-01 GRAPH verifier | #90 register | — | No structural recheck or sampled rebuild parity | located with `git log -S`; the S3-B register now carries a Commits column: `a6767949`, `3ef5a2ed`, `78a6127a`, `66769334` (all yes) | `C16S3bVerificationTests.cs:209,220,234,249`; `test_c16_verification.py::test_graph_structural_recheck` (:171); slice `s3b_b04_graph_structural_and_sampled_rebuild_*` | Implemented+tested |
| S3B-02 LEXICAL_INDEX verifier | #90 | — | Only hash and quick_check | as above | `C16S3bVerificationTests.cs:272,288,308,333`; `test_kbuild_s3b.py:58`; slice `s3b_b04_lexical_postings_and_query_parity_*` | Implemented+tested |
| S3B-03 Lexical index adoption | #90 | — | Rebuilt at every start | `3ef5a2ed` yes (git log) | `AVerifiedShippedIndexIsAdoptedWithoutARebuildAndATamperedOneIsRebuilt` (`C16S3bVerificationTests.cs:375`) | Implemented+tested (development only) |
| S3B-04 VECTOR_PACK verifier | #90 | — | Pack not verifiable | `a6767949`, `66769334` yes (git log) | `C16S3bVerificationTests.cs:416,432,453` | Implemented+tested |
| S3B-05 Calibration | #90 | — | No calibration evidence | `ec86aa4c` (study), `78a6127a` (test) yes | `test_every_contract_sampled_check_stays_uncalibrated_and_production_never_runs_it` (`test_c16_verification.py:52`); `ProductionNeverRunsAnUncalibratedSampledCheckAndDevelopmentRecordsTheDefault` (`C16S3bVerificationTests.cs:181`) | Refusal implemented+tested. **Calibration OPEN** (owner gate) |
| S3B-06 B10 model release | #90 | — | No model staging | `3ef5a2ed`, `66769334`, `7205c20d` yes (git log) | `C16S3bModelTests.cs:103,146` (`MODEL_TRUST_PURPOSE_NOT_AUTHORISED` at :157), :175, :203; `C16S3bRealModelTests.cs:38` (local only) | Implemented+tested (development); FG-MODEL-TRUST-PURPOSE OPEN |
| S3B-07 Central B04 at S9 | #90 | — | S9 ran full parity only | `c8a0beac`, `7205c20d` yes (git log) | `test_kbuild_s3b.py:22,38,43,58` | Implemented+tested |
| **S3B-08 owner safeguard SG** (no silent site embedding) | #90; fix named in comment 7432467733 | owner safeguard | Web hybrid embedded missing passages at start-up and in LoadSlot | `fcf0fb96` yes | `C16S3bServingTests.AVerifiedPackLoadsWithZeroPassageEmbedsAndOnlyTheQueryIsEmbedded` (:48), `AMissingPackGivesLexicalOnlyWithZeroEmbeds` (:69), `ATamperedOrMismatchedPackIsRefusedAndServedLexicalOnly` (:81), `AConfigurationThatWouldEmbedPassagesUnderActivationIsRefusedAtStartUp` (:145); invariant at `INTEGRATION_REPORT.md:102`; J1/J2 `acc_vectors_*` with 0 passage embeds | Implemented+tested; not reviewed |
| S3C-B01-B03-REIMPORT-AFTER-EXCLUSION | #88 blocker, comments 7234336246, 7432664899 | blocker | Re-import and B03 re-derivation failed after site exclusions | `72537ec5` yes (`S3C_REPORT.md:171`) | `reimport_after_exclusions_stages_without_rederive_mismatch`, `withdrawn_copies_marked_not_servable_and_materialised`, `default_mode_loader_leaves_locally_excluded_out_fail_closed` (`S3cRestoreJourneyTests.cs:455,469,473`); `test_c16_importer.py:592,607` | Implemented+tested; resolved by coordinator decision (option 2), not reviewed |
| S3-C restore: whole retained set | #88, CI 46110584495 | — | Only the head was re-imported, so legacy permalinks differed | `d476dcc0` yes | `reimport_retained_{g}_from_media`, `stage_retained_{g}_on_b`, `restored_site_serves_identically` (`S3cRestoreJourneyTests.cs:480,482,509`) | Implemented+tested |
| S3-C restore: lease epoch | #88, CI 47481152329 | — | Rollback after restore gave `NOT_LOCK_HOLDER` | `23a372a5` yes | `SiteBackupRestoreTests.Restore_onto_a_clean_install_follows_the_journal_head_and_recovers_with_the_latest_exclusions` (assert at :143); `rollback_to_retained_g3_after_restore` (`S3cRestoreJourneyTests.cs:563`) | Implemented+tested |
| S3-D review follow-up (self-identified) | #89 | — | Speller and instrument chips leaked hidden vocabulary; `/graph/path` self-path echoed a hidden id | `390084aa` yes | `C16S3dSwapTests.cs:282,310`; `C16S3dWebTests.cs:415` `speller_never_suggests_doc_id_excluded_term`, :420 `graph_path_self_of_excluded_node_not_found`; `GraphReasoningTests.cs:212` | Implemented+tested; residual noted (section 11) |
| INT-2.7a | #93 | — | Restore journey web on memory engine, refused by S3-D | `996e7492` yes | the fix is in the journey harness (`S3cRestoreJourneyTests.cs`); the journey passes in CI | Implemented+tested (harness) |
| INT-2.7b | #93 | — | S3-D `LoadSlot` dropped S3-E's `Admission`/`AdmitK` (silent fallback to `floor`) | `211ac42c` yes (changes only `Program.cs`). The test was added by this review: `/api/diag/memory` now also reports the serving generation's `search_hybrid` (`Program.cs`, loopback and diagnostics only, content-free) | `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface` runs with `Mimamsa:Hybrid:Admission=gate_rank`, `AdmitK=7` and checks `hybrid_admission_at_start_up_is_the_configured_one`, `hybrid_admission_of_g2_swapped_in_through_loadslot_equals_start_up` and `hybrid_admission_of_g1_reloaded_through_loadslot_equals_start_up`. **Fails against `211ac42c^`** (`996e7492` with the same test patch applied): `{"admission":"floor","admit_k":10} vs {"admission":"gate_rank","admit_k":7}`. Passes at the review head | Implemented+tested (since the review package) |
| INT-2.7c | #93 | — | E1/E2 after restore were checked only on the CP-1 surface set | `0251b08d` yes | `exclusion_e1_intact_after_restore`, `exclusion_e2_intact_after_restore` (`S3cRestoreJourneyTests.cs:510,511`), wider-surface checks | Implemented+tested |
| ACC-5a query-embedding params (owner request; was integration gap 6.3) | #96 | — | Pooling and prefixes not checked against the pack under activation | `0b15fd25` yes (git log -S) | `QueryEmbeddingParamsThatDifferFromThePacksAreRefusedAndServedLexicalOnly` (6 cases, `C16S3bServingTests.cs:119`), `TheDefaultQueryEmbeddingEqualsThePackParametersSoDefaultsAreUnchanged` (:133); journey `serve_wrong_*` (`S3AcceptanceJourney.cs:555-560`) | Implemented+tested. Web-level hybrid with a real `E5Embedder` is not exercised in CI (`ACCEPTANCE_REPORT.md:162-164`) |
| ACC-5b ModelStaging verified packs against the wrong passage set | #96 (found by J1) | — | Packs were "built for no generation installed" on any site with a withdrawal | `e03812a0` yes; `ModelStaging.cs:50` `includeLocallyExcluded: true` | `acc_vectors_{label}_intelligence_release_verified_and_staged` (`S3AcceptanceJourney.cs:531`) | Implemented+tested; rule confirmation is an owner item (section 10) |
| Other self-identified fix | #82 | — | `f653c4b8` `.txt -text` and SC31 model gate | yes | `test_c16_interfaces.py:567,587,599,612,629` | Implemented+tested |
| REV-TS-01 Windows TextStore "file in use" / "access denied" (CI 47490206551; recurred locally in this review) | review head | — | Undisposed `SqliteCommand`s could leave a zombie SQLite connection holding the store file open after Close (section 9, item 12) | Review-gap commit (this branch) | `SqliteHandleReleaseTests.AnUndisposedCommandKeepsTheFileOpenAfterCloseUntilFinalisedADisposedOneDoesNot` (mechanism, deterministic, Windows); `EverySqliteCommandInTheProductIsDisposed` (11 offenders before the fix, 0 after); `TextStoreTests` (28) pass | Implemented+tested; not reviewed |
| CP-1 §7.8 B06 channel-test race (self-identified, `CP1_REPORT.md:217-219`) | #87 (B06 #86) | — | The client's channel deadline could expire before the server recorded the rejection, so the immediate `LastRejectReason` assertion saw null | `7906efbe` yes (`ControlChannelServer.WaitForRejection` handshake). A test-only `TestBeforeReject` hook was added by this review | Tests `7906efbe` changed: `ControlChannelTests.Unauthenticated_peer_is_refused_and_nothing_is_journaled`, `Replayed_messages_are_refused_on_another_connection_and_on_the_same_one`, `Lower_or_foreign_lock_epoch_is_rejected`, `Connection_from_a_process_that_is_not_the_lock_holder_is_refused_on_windows`, `Participant_lost_before_BEGIN_refuses_the_transition`. **New deterministic test:** `A_rejection_recorded_after_the_client_gave_up_is_observed_by_the_handshake`. It uses handshakes, not sleeps: it holds the server inside the race window, asserts `LastRejectReason` is null and the wait has not returned, then releases the server and asserts BAD_MAC is observed. Locally `ControlChannelTests` gives 7/7. Now cited in the CP-1 register | Implemented+tested (since the review package) |

The CI run ids in the closure registers were taken as recorded. For #82 and #87 the run ids in the disposition comments were
checked with `gh run view`, and all succeeded (`#82 comment 7232102672`; `#87 comment 7232444393`).

---

## 5. Integration decisions (cross-stream) and their reasons

| # | Decision | Reason | Where implemented / proved |
| --- | --- | --- | --- |
| D-1 | **Materialise the release as shipped, mark withdrawn copies not servable, and enforce at the response boundary** (mark-not-drop) | Withdrawal is a site serving decision, not a change to the signed release. The central build signs components over the release as shipped, so dropping copies at import would break re-derivation (`KR_ROWS_REDERIVE_MISMATCH`). Marking keeps provenance and makes reinstatement possible, while the boundary enforces the current signed exclusion state on every surface | Coordinator decision S3C-B01-B03-REIMPORT-AFTER-EXCLUSION, option 2 (`S3C_REPORT.md:82-87`; #88 comment 7432664899); `INTEGRATION_REPORT.md:59-79`; tests in section 4 (`withdrawn_copies_*`, `default_mode_loader_leaves_locally_excluded_out_fail_closed`); acceptance sweeps (`ACCEPTANCE_REPORT.md:68-90`) |
| D-2 | **B04 (`GenerationStaging`) verifies against the release as shipped** | It follows from D-1: the lexical index, vector pack, rows and graph are signed over the shipped passage set. One load at S3-B's position with S3-C's `includeLocallyExcluded: true` | `INTEGRATION_REPORT.md:36-47` (merge 3); journey `reimport_after_exclusions_release_as_shipped_verified` |
| D-3 | **`ModelStaging` verifies against the release as shipped** | Same rule as D-2. Before the fix every pack on a site with a withdrawal matched no installed generation, so hybrid could never be enabled there (fail-closed, but wrong) | `ACCEPTANCE_REPORT.md:149-154`; `e03812a0`; `ModelStaging.cs:50` |
| D-4 | **`LoadSlot` and start-up load the same set** (`includeLocallyExcluded: true`) | Otherwise start-up and swapped generations would compare packs and indexes against different passage sets | `INTEGRATION_REPORT.md:49-57` |
| D-5 | **Rollback uses only retained releases; the replay guard is not weakened** | Re-importing an older release is a downgrade or replay. Rollback is a journal transition to a release still retained on the site. Restore re-imports the retained set (D-7), so rollback targets exist after restore | `S3C_REPORT.md:80,176`; checks `rollback_to_release_not_retained_refused`, `reimport_of_older_release_refused_downgrade_or_replay` (`S3cRestoreJourneyTests.cs:584,589`); acceptance stale rows (`ACCEPTANCE_REPORT.md:133-136`) |
| D-6 | **Lexical-only fallback under activation.** Passage vectors come only from verified packs. A site-embedding configuration refuses start-up (`SITE_EMBEDDING_REFUSED`). Query parameters that differ from the pack's give lexical-only (`QUERY_EMBEDDING_PARAMS_MISMATCH`) | Owner safeguard SG: no silent site embedding. A query embedded differently from the pack would silently degrade ranking, so failing closed to lexical keeps results exact and explainable | `VerifiedVectors.cs:24,42,49`; `Program.cs:131`; merge resolution `INTEGRATION_REPORT.md:23-34`; tests in section 4 (S3B-08, ACC-5a) |
| D-7 | **Restore rebuilds the whole retained set and raises the lease epoch floor** | Re-importing only the head left legacy permalinks and held-copy provenance different from the destroyed site (CI 46110584495). A fresh lease below the restored journal's epochs could not append (`NOT_LOCK_HOLDER`, CI 47481152329) | `d476dcc0`, `23a372a5`; `WriterLease.RaiseEpochFloor` (`S3C_REPORT.md:147`); tests in section 4 |
| D-8 | One `HybridOpts()` at start-up and in `LoadSlot` | Avoids a silent fallback to `floor` on swap | `211ac42c`; test `hybrid_admission_*` checks in `C16S3dWebTests.InProcessSwapAndTheBoundaryOnEverySurface`, which fail against `211ac42c^` (section 4) |
| D-9 | Restore journey web uses the disk engine | S3-D refuses activation unless the text store and search engine are disk | `996e7492` |

---

## 6. Safeguards matrix

Acceptance levels:
- **FIXTURE**: development-signed fixture releases.
- **REAL-SAMPLE**: the real 290-document build, local only.

| Safeguard | Implementation | Tests / checks | Level |
| --- | --- | --- | --- |
| Release signature and digests (SHA256SUMS + sig, every file, signed component inventory) | B01 `import_release`; contract `test_bundle.py` | Refusal rows `CHECKSUM_MISMATCH`, `SIGNATURE_INVALID`, `KR_INVENTORY`, `MISSING_FILE`, `KR_ACCOUNTING` (`ACCEPTANCE_REPORT.md:111-127`) | FIXTURE + REAL-SAMPLE |
| Contract compatibility | B01 | `INCOMPATIBLE_CONTRACT`, `SCHEMA` row (:126) | FIXTURE + REAL-SAMPLE |
| Anti-replay and downgrade | B01 site sequence; B06 | `DOWNGRADE_OR_REPLAY` rows (:133-136); `test_e4_older_release_replay_refused_using_site_sequence`, `test_n4_deleting_store_cannot_downgrade_and_import_is_refused` | FIXTURE (older-release case); REAL-SAMPLE (new id at the same sequence) |
| Strict classification (no presence-only) | `c16.py` `classification_issues`, `PINNED_CLASSIFICATION_RULES` | `test_c16_classification.py` (37) | FIXTURE + real R6 analysis (`R6_REPLAY.json`, aggregates only) |
| Admission, receipts, I-5, restricted material at import | `c16.run`, `receipts.resolve_receipts`, `legacy_issues`, `_restricted_exclusion` | importer suite (280) | FIXTURE |
| Staging marker binds files, components and staged rows; re-validated at BEGIN | `StagingMarker.Build`/`Validate`; `ActivationEngine.Transition` | CP-1 checks (section 4, CP1-02); J1 `STAGING_EVIDENCE_INVALID`, `PARTICIPANT_NOT_PREPARED` rows (`ACCEPTANCE_REPORT.md:120-121`) | FIXTURE |
| B04 component verification (GRAPH, LEXICAL_INDEX, VECTOR_PACK, KNOWLEDGE_ROWS, TEXT_STORE) | `ComponentVerification/*` | `C16S3bVerificationTests` (15); J1 `acc_stage_b03_rows_and_b04_components_G*`; J2 `real_stage_b03_rows_b04_components_outcome` | FIXTURE + REAL-SAMPLE |
| Production refuses uncalibrated sampled checks and dev-signed releases | B04 outcome rule; `ActivationEngineOptions.Production` | CP1-04 tests; `ProductionNeverRunsAnUncalibratedSampledCheck...` | FIXTURE |
| No site embedding under activation (SG) | `VerifiedVectors`, `FromVerifiedPack`, `RefuseSiteEmbedding` | S3B-08 tests; J1/J2 vector phases with 0 passage embeds | FIXTURE + REAL-SAMPLE (data; stand-in model) |
| Query-parameter equality with the pack | `VerifiedVectors.Load(QueryEmbedding)` | ACC-5a tests | FIXTURE + REAL-SAMPLE (stand-in model) |
| Model release trust | `ModelStaging`; production `MODEL_TRUST_PURPOSE_NOT_AUTHORISED` | `C16S3bModelTests`; `MODEL_SIGNATURE`, `MODEL_INVENTORY`, `MODEL_SELFTEST`, `MODEL_VECTOR_PACK` rows | FIXTURE + REAL-SAMPLE |
| Response boundary on every route, linearised before commit | `ActivationBoundary`, `ActivationRouteInventory` (45 keys), start-up self-check | `C16Cp1BoundaryTests` (bidirectional inventory); 5 full sweeps, each asserting `acc_surface_inventory_fully_covered` (`ACCEPTANCE_REPORT.md:68-90`) | FIXTURE (4 sweeps) + REAL-SAMPLE (1 sweep) |
| Request-level consistency across swaps | `GenerationSlot`, `ReaderPin` | `C16S3dSwapTests.ConcurrentReadersAcrossSwapsNeverMixGenerationsOrUseAReleasedOne`; J1 three live swaps with 0 mixed (`ACCEPTANCE_REPORT.md:200-201`) | FIXTURE |
| Journal single writer and epoch | `WriterLease`, `PgAdvisoryLock`; `RaiseEpochFloor` | B06 tests (SC01–SC31); restore epoch assert | FIXTURE (protocol level; FG-JOURNAL-DURABILITY open) |
| Restricted loader, hardened DB roles | `KnowledgeRowLoader`; `SiteDatabaseSetup` | `db_setup_hardening_probe_matrix_A` (50 rows); J2 `real_db_setup_hardened_probe_matrix` | FIXTURE + REAL-SAMPLE |
| Encrypted backup, negative drills, target untouched | `SiteBackup`, `BackupCrypto`, `SiteRestore` | 6 drills `drill_refused_*` / `drill_target_untouched_*` | FIXTURE |
| Exclusions survive backup, restore and rollback | journal + exclusion store; boundary | `exclusion_e1/e2_intact_after_restore`, `restore_latest_exclusions_win`, `rollback_cannot_resurrect_excluded_items`, sweeps `rollback-G3`, `rollback-G2`, `forward-G4` | FIXTURE |
| Installer ACLs under virtual service accounts | `Install-MimamsaDev.ps1`, `Test-MimamsaDevInstall.ps1` | `s3c-windows` installer steps | FIXTURE (CI Windows) |
| Path safety (junctions, 8.3 names) | `PathSafety` | `Mimamsa.Tests.Install` (72) on CI Windows | FIXTURE |
| Build netguard and pin checks | `netguard.py`; `BUILD_PIN_MISMATCH` | kbuild suite | FIXTURE + REAL-SAMPLE build |

---

## 7. Tests and CI

### 7.1 Consolidated review head `6ce55242`

All CI runs were green on the first attempt. The two known flakes, legacy windows-services and the Windows TextStore IOException, did not occur, and nothing was rerun.

| Workflow | Jobs | push | pull_request |
| --- | --- | --- | --- |
| App contract and design checks (app-ci) | contract 3.11/3.12/3.13, importer, kbuild, cp1-slice, design-tokens, b1 (default + disk, oracle, Playwright) | 47495929350 | 47495943824 |
| App Windows PoC (app-windows-poc) | b1-windows, cp1-slice-windows, windows-services | 47495929400 | 47495943865 |
| C16 S3-C install (c16-s3c-install) | s3c-linux, s3c-windows (incl. J1 `--acceptance`) | 47495929409 | 47495943883 |

The CI ids for the commit that adds this package are in the PR #97 description.

**Local, Windows 11 shared host, at `6ce55242`.** Build with `dotnet build -m:2`; test processes below-normal with affinity 6 of 12 CPUs.

| Suite | Result |
| --- | --- |
| `app/importer` `test_c16_classification.py` | **37 passed** |
| `app/importer` whole suite | **280 passed** |
| J1 FIXTURE journey (`c16_s3c_restore.py run --acceptance`) | **545/545 checks**, 97 s wall. Timings (ms): install 4,093, backup 483, restore command 2,228, restore total 9,018, acceptance baseline 795, restored surface sweep 875, vector phase 580 |
| J2 REAL-SAMPLE journey (`c16_s3_acceptance.py real-sample`, real 290 build `R16-real-sample-290-20261128-291c8de3`) | **122/122 checks**; importer matrix 13/13 refused, plus the baseline row that imports; `all_refused` true; 213 s wall. Timings (ms): refusal matrix 120,726, journey 91,826, install 1,817, streaming import 18,016, stage 20,699, web start 11,343, baseline 3,257, surface sweep 870, vector phase 31,034 |

**Local, after the review-gap commit** (same host budget):

| Suite | Result |
| --- | --- |
| B1 C# whole solution, default mode | **537 passed** (535 before, plus the 2 new `SqliteHandleReleaseTests`; the new `ControlChannelTests` case is counted in the 535) |
| B1 C# whole solution, disk text store and disk engine | **537 passed** |
| `ControlChannelTests` | 7/7, including `A_rejection_recorded_after_the_client_gave_up_is_observed_by_the_handshake` |
| `C16S3dWebTests` | 2/2, including the three `hybrid_admission_*` checks. The same test **fails against `211ac42c^`** |
| `SqliteHandleReleaseTests` + `TextStoreTests` | 30/30. Before the product fix, `EverySqliteCommandInTheProductIsDisposed` failed with 11 offenders |
| J1 FIXTURE journey | **545/545**, 95 s |
| J2 REAL-SAMPLE journey | **122/122**, importer refusals all refused, 215 s |

The importer, contract and kbuild suites are unaffected: no Python file changed.

The local evidence files are not committed because they contain host paths. Their figures are reproduced in this section.

### 7.2 Per-PR CI (current heads, all checks pass)

Source: `gh pr checks`.

| PR | app-ci push / PR | app-windows-poc push / PR | c16-s3c-install push / PR |
| --- | --- | --- | --- |
| #82 (`1e3060de`) | — / 46095573249 | — / 46095573247 | n/a |
| #87 (`4ba059fa`) | 46098645463 / 46098647955 | 46098645440 / 46098647971 | n/a |
| #88 (`55f0636a`) | 47483442909 / 47483445001 | 47483442944 / 47483445000 | 47483442934 / 47483445041 |
| #89 (`6e59eb2b`) | 46108680235 / 46108683143 | 46108680257 / 46108683236 | n/a |
| #90 (`0626ea72`) | 47482726166 / 47482730321 | 47482726172 / 47482730267 | n/a |
| #91 (`548c205d`) | 47484628402 / 47484631080 | 47484628371 / 47484631031 | n/a |
| #92 (`bf22a76e`) | 46109740472 / 46109774634 | 46109740457 / 46109774805 | n/a |
| #93 (`8d263a0c`) | 47488607232 / 47488609955 | 47488607256 / 47488610020 | 47488607286 / 47488610046 |
| #94 (`fe9e6cd2`) | no checks (docs only) | | |
| #95 (`7af86eac`) | 47489937367 / 47489964254 | 47489937455 / 47489964297 | 47489937547 / 47489964231 |
| #96 (`f6b2609d`) | 47494895547 / 47494898135 | 47494895534 / 47494898161 | 47494895539 / 47494898194 |

Earlier evidence runs, as recorded:
- **#82 closure runs on `46ef1846`:** 46095009460 / 46095012083 (app-ci), 46095009361 / 46095012144 (Windows).
- **#87 closure runs on `64011dce`:** 46097593181 / 46097595739, 46097593160 / 46097595658.
- **#93 final evidence head `7d2c36d1`:** 47487834593 / 47487836060, 47487834591 / 47487836560, 47487834580 / 47487836101 (`INTEGRATION_REPORT.md:155-162`).
- **#96 final code head `94eb7a41`:** 47494183421 / 47494187086, 47494183362 / 47494187084, 47494183347 / 47494187131 (`ACCEPTANCE_REPORT.md:205-212`).

### 7.3 Test counts as recorded by the PRs

| PR | Local counts claimed (source) |
| --- | --- |
| #82 | interfaces + contract 305; full contract 522 + 9 Windows host-only failures (comment 7232102672) |
| #87 | contract 523 / 8 host-only; importer 240; kbuild 40; B1 415 default and disk; Playwright 81; slice 100 checks (comment 7232444393) |
| #88 | `Mimamsa.Tests.Install` 72/72 Linux and Windows; journey 83 checks (body) |
| #89 | IndexBench parity 762/762; oracle off 10/14 (body) |
| #90 | `C16S3bServingTests` 4; B1 452 default and disk; oracle 10/14 (comment 7432467733) |
| #92 | 389/389 (body) |
| #93 | contract 536 + 9 host-only; importer 241; kbuild 78; B1 526 default and disk; Install 72; journey 129/129; Playwright 32+32; oracle off 10/14, on 12/14 (`INTEGRATION_REPORT.md:133-147`) |
| #95 | importer 280; kbuild 78; contract 536 + 9 host-only; classification 37 (against `da0775b6`: 30 fail; against `c006d300`: 31 fail) (body; `B01_CLASSIFICATION_REPORT.md:165-176`) |
| #96 | J1 545/545; J2 122/122 (13/13 importer refusals, 17/17 vector rows); B1 534; `C16S3b*` 31 (`ACCEPTANCE_REPORT.md:181-186`) |

The 9 contract failures on Windows are the `test_bundle.py` path-hazard, case-collision and symlink tests. The NTFS host cannot create those paths. They pass on Linux CI (`B01_CLASSIFICATION_REPORT.md:178-181`).

---

## 8. Performance and memory

Nothing in this section is FULL-CORPUS:
- `ACCEPTANCE_REPORT.md:3,23`: "FULL-CORPUS acceptance is NOT available and is not claimed".
- `S3A_REPORT.md:21`.
- `INTEGRATION_REPORT.md:3`.

LW is the local Windows host, which is shared with Codex OCR. CL and CW are CI Linux and CI Windows.

| Measurement | Value | Host | Level | Source |
| --- | --- | --- | --- | --- |
| Streaming import, real 290 (stage_only) | 178 MB peak, 173 s (pre-streaming 691 MB, 128 s) | LW | REAL-SAMPLE | `EV/c16_s3a/S3A_REPORT.md:74`; JSON `importer_memory_real_290` |
| Streaming import, 4,000 docs | 225 MB peak, 52.4 s (old 825 MB, 38.8 s) | LW | SYNTHETIC | `S3A_REPORT.md:75`; `SCALE_SYNTHETIC_4000.json` `stage_only_import` |
| Streaming import, 10,000 docs | 480 MB peak, 218.0 s (old 1,981 MB, 95.9 s) | LW | SYNTHETIC | `S3A_REPORT.md:76`; `SCALE_SYNTHETIC_10000.json` |
| Duration ratios old vs new | "indicative only": different host load; no PostgreSQL | — | — | `S3A_REPORT.md:81-83` |
| Build, 4,000 docs (452 MB originals) | 1,607.1 s; peak tree RSS 873,009,152 B; build tree 2,736,141,250 B | LW (2/12 CPU cap) | SYNTHETIC | `S3A_REPORT.md:100`; `SCALE_SYNTHETIC_4000.json` `build` |
| Build, 10,000 docs (1,129,111,705 B originals) | 2,077.3 s; peak tree RSS 1,441,878,016 B; build tree 6,818,865,941 B | LW | SYNTHETIC | `S3A_REPORT.md:101`; `SCALE_SYNTHETIC_10000.json` |
| Build, real 290 FULL | 1,644.6 s (fetch 644 s); Python peak 741 MB; tree 2,585,012,639 B | LW | REAL-SAMPLE | `S3A_REPORT.md:36-37,47,77` |
| Marker full re-hash, 4k (17 files, 84,381,771 B) | 0.29 s / 0.22 s; size-only 0.4 ms (Python; excludes PG re-digest) | LW | SYNTHETIC | `S3A_REPORT.md:113` |
| Marker full re-hash, 10k (17 files, 209,952,599 B) | 0.62 s / 0.52 s; size-only 0.5 ms | LW | SYNTHETIC | `S3A_REPORT.md:114` |
| J2 web start-up incl. B04 index adoption | 12,113 ms | LW | REAL-SAMPLE | `ACCEPTANCE_REPORT.md:193` |
| `DiskTextStore` Bind, 290 docs, shipped store adopted | 1,441 ms | LW | REAL-SAMPLE | `EV/c16_s3_acceptance/real-sample-local-windows.json:480` |
| Bind, CP-1 slice | 11 / 2 ms (verify, G1/G2), 27 ms (web) | LW | FIXTURE | `EV/c16_cp1/slice-evidence-local-windows.json:158,162,283` |
| J2 stage (B03 + B04, production command) | 19,716 ms | LW | REAL-SAMPLE | `ACCEPTANCE_REPORT.md:192` |
| B04 on the real sample | LEXICAL_INDEX 6.3 s (221 + 4,605 + 1,449 ms; 64 of 285 docs); GRAPH 1.6 s (1,144 + 449 ms). First run 13 s / 2.4 s | LW | REAL-SAMPLE data (S3-B gives no SG-5 label) | `b10-real-model-evidence.json` `lexical_index.timings_ms`, `graph.timings_ms` (report corrected) |
| Restore, S3-C | install 1,703 / backup 117 / restore command 451 / restore total 4,479 ms | CL | FIXTURE | `EV/c16_s3c/S3C_REPORT.md:89-97` |
| Restore, S3-C | 3,349 / 147 / 1,168 / 3,947 ms | CW | FIXTURE | same |
| Restore, integration | 4,348 / 558 / 2,532 / 9,955 ms | LW | FIXTURE | `EV/c16_s3_integration/restore-evidence-local-windows.json` `journey.timings_ms` |
| Restore, J1 (#96) | 3,863 / 439 / 1,809 / 8,009 ms | LW | FIXTURE | `ACCEPTANCE_REPORT.md:190,197` |
| Restore, J1 at review head | 4,093 / 483 / 2,228 / 9,018 ms | LW | FIXTURE | this package, 7.1 |
| Pool probe (PostgreSQL connection pool, pool 8, 10 clients), after the fix | 290 sample keep-alive: 19,257 requests in 20 s, p50/p95 9.6/19.9 ms. 10k synthetic disk/disk keep-alive: 10,556 in 60 s, 47.3/118.5 ms | not stated | REAL-SAMPLE / SYNTHETIC | `EV/c16_integration/PR80_REVIEW_DISPOSITION.md:76-78` (C16A, carried; no Stage 3 pool probe exists) |
| J1 journey | 545/545 checks, 87 s wall; baseline 738 ms; sweep 785 ms; vector phase 458 ms | LW | FIXTURE | `ACCEPTANCE_REPORT.md:183,194-196` |
| J1 live swaps | transitions 391 / 284 / 254 ms; responses 1,453 / 1,505 / 1,463; OK 536 / 504 / 505; **0 mixed** | LW | FIXTURE | `ACCEPTANCE_REPORT.md:198-201` |
| J1 CI journey step | 62 s CL, 89 s CW (at `94eb7a41`) | CL/CW | FIXTURE | `ACCEPTANCE_REPORT.md:211` |
| J2 journey | 122/122 checks; journey 88.6 s; refusal matrix 113.9 s; import 16,960 ms; install 1,875 ms | LW | REAL-SAMPLE | `ACCEPTANCE_REPORT.md:184,190-191` |
| J2 at review head | 122/122; journey 91,826 ms; refusal matrix 120,726 ms; import 18,016 ms; stage 20,699 ms; web start 11,343 ms | LW | REAL-SAMPLE | this package, 7.1 |
| J2 vector phase | 29,565 ms; staging 13,452 ms / load 366 ms for 37,558 passages, 0 passage embeds (stand-in `HashEmbedder`) | LW | REAL-SAMPLE (data; stand-in model) | `ACCEPTANCE_REPORT.md:196`; `acceptance-results.json:1747-1758` |
| `FromVerifiedPack`, 37,558 passages (real e5-small pack) | 1,390 ms (re-run after the SG fix; first run 2,486 ms) | LW | REAL-SAMPLE data | `EV/c16_s3b/b10-real-model-evidence.json` `serving.load_ms` (report corrected) |
| B10 development model staging (real e5-small) | 18.8 s (re-run; first run 40.5 s) | LW | REAL-SAMPLE data | same file, `development.seconds` |
| Swap memory, unit (`GC.GetTotalMemory`) | baseline 4.56, one resident 4.85, two 5.12, pinned 5.12, released 4.84 MB; one generation 0.29 MB, released 0.27 MB; old generation collected | LW (derived from `S3D_REPORT.md:164`) | FIXTURE | `EV/c16_s3d/swap_memory.json` (report corrected) |
| Swap memory, web (GC heap / working set) | 6.6 / 87.3 MB → 6.3 / 92.9 → 6.3 / 91.8 MB; switch window 188 of 239 responses 503, 0 mixed | LW | FIXTURE | `EV/c16_s3d/web_journey.json` `swap` (report corrected) |

**Figure corrections made by this review.** Three report figures disagreed with their JSON. Each was resolved from the raw evidence, and each correction is noted in the report itself:

| Figure | Report said | Correct value and why | Fixed in |
| --- | --- | --- | --- |
| S3-D unit swap memory | 4.39 / 4.67 / 4.93 / 4.95 / 4.68 MB | **4.56 / 4.85 / 5.12 / 5.12 / 4.84 MB**; cost 0.29, released 0.27. No committed or host file holds the report's values. `swap_memory.json` (`1d4eaa7f`) is the only committed record of the run. The host copy has since been overwritten by later runs | `EV/c16_s3d/S3D_REPORT.md` (report corrected, note added) |
| S3-D web swap memory and 503s | GC heap 6.9 / 6.0 / 6.0 MB, WS 90.7 / 94.7 / 94.1 MB; 195 of 231 503s | **GC heap 6.6 / 6.3 / 6.3 MB, WS 87.3 / 92.9 / 91.8 MB; 188 of 239 503s**. `web_journey.json` (`6e59eb2b`) matches the raw file the test wrote on the development host (`E:\Mimamsa-Data\c16s3d\evidence\web_journey.json`, 2026-11-28 10:09). The report's values match no file | same |
| S3-B development staging and serving load | 40.5 s; 2.5 s (table), while 1.4 s appears elsewhere in the same report | **18.8 s; 1,390 ms**, from the re-run after the SG fix, which is the current JSON (`0626ea72`). The table described the first run at `6261199b` (40.5 s, 2,486 ms), whose JSON the re-run overwrote. The B04 timings in the same table were also first-run values: now 6.3 s and 1.6 s, first run 13 s and 2.4 s. Both runs are real; the JSON, the current-code run, is kept as authoritative, and the report gives both | `EV/c16_s3b/S3B_REPORT.md` (table corrected, note added) |

The rows in the table above already carry the corrected values.

There are no measurements of:
- REAL-SAMPLE backup, restore or live swap (`ACCEPTANCE_REPORT.md:159-160`);
- real-corpus residency or PREPARE peak (`S3D_REPORT.md:203-204`).

---

## 9. Limitations and residual risks

1. **No FULL-CORPUS evidence.**
   - REAL-SAMPLE is one 290-document generation.
   - Swap, backup, restore and rollback at REAL-SAMPLE need a second real generation, which means a site DELTA (S4-01) or a second build (`ACCEPTANCE_REPORT.md:158-160`).
2. **Records are still held in memory** at import and build. Originals, texts and accelerators stream (`INTEGRATION_REPORT.md:176-177`; S4-02).
3. **Site DELTA import is Stage 4.** B01 does not apply deltas (`INTEGRATION_REPORT.md:174-175`).
4. **Sampled checks bound systematic corruption only.**
   - A single tampered unit outside the sample passes. The signed inventory protects against post-signing tampering.
   - Query parity is weak against single-passage corruption.
   - GRAPH sampled-only mode is not enabled (`EV/c16_s3b/REVIEW_CLOSURE_REGISTER.md:24-28`).
5. **The real embedding model is not in the journeys.** Web-level hybrid with `E5Embedder` is not exercised in CI. The query-parameter check is proven at `VerifiedVectors` level plus a source assertion (`ACCEPTANCE_REPORT.md:161-164`).
6. **Pooling.** 2.1 admits only `mean`, so CLS-pooled models cannot be used under activation (section 3.3).
7. **A pack keyed by another model inside a model release** stages and is silently unused (`NOT_USED`, lexical-only) instead of refusing the release (`S3AcceptanceJourney.cs:594`; `ACCEPTANCE_REPORT.md:225-226`).
8. **Hardening carried to S4-08** (`STAGE4_EXECUTION_PLAN.md:337-355`; `INTEGRATION_REPORT.md:187-191`):
   - the web connects as the database owner and runs DDL at start-up;
   - prune leaves `kr_<n>` schemas and released `graph_*` rows;
   - the activation preflight measures only the site-root volume;
   - hard links are not detected;
   - admin overview `quarantine` entries are unfiltered;
   - Studio re-checks only the touched set;
   - backups include legacy `public` tables;
   - Windows host-only contract tests are not marked as skips.
9. **B06 switching window.** About 65% of tight-loop reader responses during a swap are `503 activation_not_serving` (`ACCEPTANCE_REPORT.md:175`).
10. **Speller.** It ranks visible candidates by index-wide frequency (`S3D_REPORT.md:196-198`). The REAL-SAMPLE "never suggested" row was not asserted because no probe term was found (`ACCEPTANCE_REPORT.md:165-167`). On the fixture, the legal-identifier chip row is vacuous (:168-169).
11. **Virtual service accounts.** They are exercised only by the separate `s3c-windows` installer steps; the journey web runs as the runner user (:164-165). Playwright is not run in activation mode (:171).
12. **Windows TextStore flake: root cause found and fixed by this review.**
    - **History.** One "file in use" IOException was seen in `TextStoreTests.ADerivativeRestoredAfterTheBuildIsAvailableAfterReopen` at the `DiskTextStore.Build` FileStream open (run 47490206551, app-windows-poc, `claude/c16-b01-importer` @ `33df109a`; green after a rerun).
    - **Recurrence.** It recurred in a variant during this review's local disk-mode run: "Access to the path … is denied" in `TextStoreTests.ReopenedMetadataIsBoundToTheGenerationRecords(quoting, true)` at the quarantine `Directory.Move`.
    - **Root cause.** Product SQLite code created `SqliteCommand`s it never disposed (`new SqliteCommand(..).ExecuteScalar()`, and `using (var r = new SqliteCommand(..).ExecuteReader())`, which disposes only the reader). Some of them were in `TextStore.Verify`, `ReadMetadata` and `Build`, and in `IndexStore`, `ForwardCache` and `SqlitePostingTable`.
      - If a GC collects such a command before its connection closes, `SqliteConnection.Close` cannot dispose it.
      - Its statement waits for the finalizer thread, and `sqlite3_close_v2` leaves a zombie connection holding the database file open.
      - On Windows the next FileStream open or Directory.Move of the store then fails.
    - **Fix.** Every command is now disposed: the `SqliteScalar.Of` helper, explicit `using` for reader commands, a `CommandSet` for Build's prepared batch, and `using` in `IndexStore`.
    - **Tests** (`SqliteHandleReleaseTests`):
      - `AnUndisposedCommandKeepsTheFileOpenAfterCloseUntilFinalisedADisposedOneDoesNot` (Windows) demonstrates the mechanism deterministically. It holds the finalizer thread by handshake, without sleeps.
      - `EverySqliteCommandInTheProductIsDisposed` scans `app/b1/src` and fails on any undisposed command. It failed with 11 offenders before the fix and passes after it.
    - **No rerun was used.** The fix is in the review-gap commit.
13. **Legacy `app/poc` windows-services flake.** Known and unrelated. It did not occur on the review head.
14. **Hybrid stays off by default.**
    - RET-10 is unsolved.
    - RET-07 passes only at rank exactly 10 with bge-m3 int8 (#92 body; `EV/c16_s3e/HYBRID_EVAL_C16.md:85-109`).
    - The oracle is unchanged: 10/14 with hybrid off and 12/14 with hybrid on (e5-small) (`INTEGRATION_REPORT.md:108`).
15. **Stale document headers.** `C16_CORPUS_INTEGRATION_CONTRACT.md:3` and `C16_KNOWLEDGE_RELEASE_ARCHITECTURE.md:3` still say "not frozen".
16. **Plan/evidence mismatch.** The plan says S9 must reach ACTIVE_FULL (`C16_TRANCHE_B_IMPLEMENTATION_PLAN.md:153`). The real S9 reached ACTIVE_DEGRADED / lexical-only (`S3A_REPORT.md:42`).

---

## 10. Owner decisions outstanding

| Id | Decision | Status / recommendation | Source |
| --- | --- | --- | --- |
| OD-C16-UNCALIBRATED-PRODUCTION | Production use of sampled checks with the proposed sizes and tolerances (S=460, 32 queries, 1e-5 for e5-small fp32 on ORT 1.31.1) | OPEN; fails closed. Stage 4 plan recommends option (b): after a full-scale and target-host repeat | `IF/B04...:40-44`; `EV/c16_s3b/CALIBRATION_STUDY.md:122-144`; `STAGE4_EXECUTION_PLAN.md:422` |
| OD-C16-B01-CLS-01 | Producer re-projection vs an additive 2.1 rule register for classification extensions | OPEN | `B01_CLASSIFICATION_REPORT.md:203-228` |
| OD-S4-01 | Build window and CPU share | rec (b) | `STAGE4_EXECUTION_PLAN.md:414` |
| OD-S4-02 | Pinned revision and population | rec (a) | :415 |
| OD-S4-03 | Items lacking text | rec (b) + (a) | :416 |
| OD-S4-04 | Incremental marker revalidation | rec (a) | :417 |
| OD-S4-05 | Per-release `kr_<n>` (O3) | rec (a) | :418 |
| OD-S4-06 | Which offline host | rec (b), else (a) | :419 |
| OD-S4-07 | Power-loss drill | rec (a) on a dedicated host, else (b) | :420 |
| OD-S4-08 | Backup media and keys in the drill | rec (a) | :421 |
| OD-C16-UNCALIBRATED-PRODUCTION + OG-5 | (row of the Stage 4 register) | rec (b) | :422 |
| OD-S4-09 | GRAPH sampled vs full re-derivation | rec (a) keep full | :423 |
| OD-S4-10 | VECTOR_PACK in the Stage 4 knowledge release | rec (a) lexical-only | :424 |
| OD-S4-11 | HF preservation of bundles and records (OG-7) | rec (c) once signed; nothing until decided | :425 |
| OD-S4-12 | `model` key ceremony now (OG-2) | rec (a) defer | :426 |
| OD-S4-13 | Holdout under activation | rec (a) | :427 |
| OD-S4-14 | Holdout configurations | rec (b), but see the pooling decision below | :428 |
| OD-S4-15 | Concurrency levels (CG-1) | proposal 1 / 10 / 25 | :429 |
| OG-6 | Review of 2.1, including the flagged items | rec (a) before the full build is signed | :430 |
| ACC-a | **Should a pack keyed by another model inside a model release refuse the release?** | OPEN. Engineering recommendation: **yes, REFUSE_RELEASE, fail-closed, implemented in S4-08**. Today it is staged and silently unused | `ACCEPTANCE_REPORT.md:225-226`; `S3AcceptanceJourney.cs:594` |
| ACC-b | **Pooling extension in 2.1** (`pooling: cls` in pack params) | OPEN; owner and contract decision, needs OG-6 review. Without it, bge-m3 (CLS) cannot serve hybrid under activation | `ACCEPTANCE_REPORT.md:222-224` |

The Stage 4 register has **17 rows** (`STAGE4_EXECUTION_PLAN.md:412-430`):
- 15 rows numbered OD-S4-01…OD-S4-15;
- one combined OD-C16-UNCALIBRATED-PRODUCTION + OG-5 row;
- one OG-6 row.

**Engineering calls made and recorded.** They are listed for owner confirmation and are not owner decisions.

1. **Verifying against the release as shipped (B04 `GenerationStaging`)** is consistent with the earlier materialise-and-mark decision (D-1, D-2). The signed components cover the release as shipped. Withdrawal is a serving decision enforced at the response boundary, and the acceptance sweeps prove withdrawn copies are not served.
2. **The `ModelStaging` change follows the same rule** (D-3). A centrally built pack covers the release as shipped. Verifying it against the locally filtered set made every pack unusable on any site with a withdrawal. Serving still enforces current exclusions, and no check was relaxed (`ACCEPTANCE_REPORT.md:149-154,218-221`).

---

## 11. Gate register: unclosed gates

No FG, CG or OG gate is closed. `app/kbuild/config/GATE_STATUS.json` lists all 8 FG gates as OPEN with `evidence: null`, and Stage 4 closes none (`STAGE4_EXECUTION_PLAN.md:81,465,477`).

| Gate | Meaning | Current evidence (none closes the gate) |
| --- | --- | --- |
| FG-SITE-IMPORTER | Site importer end to end | J1 FIXTURE and J2 REAL-SAMPLE imports (`ACCEPTANCE_REPORT.md:58-61`); closes only in B09 |
| FG-RECEIPTS | Typed receipt resolution | fixtures only; depends on OG-6; eligible C16 population is zero in Stage 4 (`STAGE4_EXECUTION_PLAN.md:178`) |
| FG-ROW-LOADER | Restricted row loader | fixtures and cloned DB (`EV/c16_cp1/CP1_REPORT.md:188`); real-sample staging VERIFIED (J2) |
| FG-JOURNAL-DURABILITY | fsync, crash, concurrency | protocol level; live swaps with 0 mixed (J1); host level needs OG-8 / OD-S4-07 |
| FG-CALIBRATED-SAMPLES (= CG-7) | Calibrated sizes and tolerances | proposals only (`CALIBRATION_STUDY.md:122-130`) |
| FG-REAL-RESTORE-TEST | Restore on a real offline Windows host | FIXTURE restore journey on CI and local only (`S3C_REPORT.md:182`); S4-05 |
| FG-DISK-PREFLIGHT | Measured preflight on real releases | mechanism plus filled-VHDX/tmpfs tests (`c16-s3c-install` steps); site-root volume only |
| FG-MODEL-TRUST-PURPOSE | `model` key and purpose | blocked on OG-2; production refuses `MODEL_TRUST_PURPOSE_NOT_AUTHORISED` |
| CG-1 | Real full-corpus HTTP and concurrency | unclosed; B09; OD-S4-15 |
| CG-2 | Memory and disk budget | unclosed; S4-03/S4-04 provide inputs only |
| CG-3 | Store-root ownership and ACLs | fixture evidence: installer ACL probe matrix under virtual accounts (`s3c-windows`); no closure record |
| CG-4 | Generation lifecycle: pin, drain, close | fixture evidence: in-process swap, old generation released (J1, S3-D); no closure record |
| CG-5 | Retention D4/D6 | SC23 (`IF/B06...:95`); restore retained-set checks; no closure record |
| CG-6 | Crash-safe rollback | fixture rollback sweeps (J1); no closure record |
| OG-1 | Target hardware and edition | CI on Windows Server runners only |
| OG-2 | Production keys, `model` key, Authenticode, trust list | none; dev keys only |
| OG-3 | Operational migration, backup media custody | none |
| OG-4 | Final MKR-1 scope and G08 relevance direction | OD-S4-02 |
| OG-5 | Calibration acceptance | proposals (S3-B) |
| OG-6 | Independent acceptance of contract 2.1 | not done; flagged items listed in section 3 |
| OG-7 | HF preservation of release bundles and build records | OD-S4-11; nothing preserved |
| OG-8 | Offline host and power-loss consent | OD-S4-06/07 |

The gate definitions are in:
- FG: `C16_KNOWLEDGE_RELEASE_ARCHITECTURE.md:345-353`;
- CG: plan `:195-201`;
- OG: plan `:61-72`.

---

## 12. Reproduction

Every procedure uses development keys and disposable data only. Set environment variables **by name only**. Credentials come from a local secret store or the CI service definition, never from this document.

**Environment variables**

| Variable | Meaning |
| --- | --- |
| `MIMAMSA_TEST_DB` | Npgsql DSN of the application role. It owns the disposable `c16s3c_*` databases |
| `MIMAMSA_TEST_PG_ADMIN` | Role administrator DSN. Needed where the application role is not a superuser |
| `MIMAMSA_PG_BIN` | `pg_dump`/`pg_restore` directory. Must be the same major version as the server |
| `MIMAMSA_TEST_SITE`, `MIMAMSA_TEST_MAP` | SYN fixture site and map, from `build_fixture_site.py` |
| `MIMAMSA_S3C_DIR`, `MIMAMSA_C16B06_DIR` | Scratch directories |

**Python suites** (pinned dependencies)

```
python -m pip install -r app/importer/requirements.txt        # and app/contract/requirements.txt
cd app/contract && python -m pytest -q -p no:cacheprovider tests
cd app/importer && python -m pytest -q -p no:cacheprovider tests
cd app/importer && python -m pytest -q -p no:cacheprovider tests/test_c16_classification.py   # 37 (B01 strict check)
cd app/kbuild   && python -m pytest -q -p no:cacheprovider tests
python -I app/b1/evidence/c16_b01_classification/scripts/r6_replay.py ...  # R6 replay: owner's local package only, aggregates out
```

**.NET suites** (shared host: `-m:2`)

```
dotnet build -c Release -m:2 app/b1/Mimamsa.B1.slnx
python -I app/b1/build/build_fixture_site.py --out <tmp>/syn
dotnet test -c Release --no-build app/b1/Mimamsa.B1.slnx                       # default mode
dotnet test -c Release --no-build app/b1/tests/Mimamsa.Tests --filter "FullyQualifiedName~Mimamsa.Tests.Install"
dotnet test -c Release --no-build app/b1/tests/Mimamsa.Tests --filter "FullyQualifiedName~C16S3b"
```

- The disk-configuration leg, retrieval oracle, Playwright (`--workers=1`) and CP-1 slice commands are the `app-ci` steps in `.github/workflows/app-ci.yml`.
- On Windows, the CP-1 slice and B1 run under `.github/workflows/app-windows-poc.yml`.

**J1: FIXTURE integrated restore and acceptance journey** (CI job `c16-s3c-install`, both platforms)

```
python -I app/b1/build/c16_s3c_restore.py run --work <dir outside the repo> --configuration Release --acceptance --evidence <out.json>
```

- Expected result: `{"checks": 545, "ok": true}`.
- It drives `Mimamsa.Tests.Install.S3cRestoreJourneyTests` and the importer refusal matrix in `app/b1/build/c16_s3_acceptance.py`.

**J2: REAL-SAMPLE journey** (local only; needs the real 290 kbuild build and its development key; no real data in CI or git)

```
python -I app/b1/build/c16_s3_acceptance.py real-sample --build <B-...-real-sample-290 dir> --key <dev release key> --work <dir> --evidence <out.json>
```

- It needs `MIMAMSA_TEST_DB` and `MIMAMSA_PG_BIN`.
- Expected result: 122/122 checks, 13/13 importer refusals and 17/17 vector rows (`ACCEPTANCE_REPORT.md:184`).

**In CI**
- Push to the branch, or run `workflow_dispatch` on `c16-s3c-install`.
- The three workflows run on push and pull_request for `app/**` changes. The c16-s3c-install workflow also runs on its own path.
- After a run, check that no disposable objects are left behind. The c16-s3c-install workflow does this itself: it counts `c16s3c%` databases and roles, and both counts must be 0.

---

## 13. Implementation complete versus accepted

The statuses are:
- **Implemented+tested**: code at the review head, with named tests that pass in CI.
- **Independently reviewed**: a review by someone other than the implementer, identified by its review id.
- **Accepted by owner**: an explicit owner acceptance record.
- **Open**.

GitHub reviews on record:
- **#81:** 6091110910 (2026-11-27), "ACCEPT WITH IMPLEMENTATION CONDITIONS for development on fixtures/isolated sites … No production release approval".
- **#82:** 6094951004 (REVISE) on `f653c4b8`.
- **#87:** 6094953279 (conditional fixture milestone) on `2541aec3`.
- **#88–#96:** no reviews. Independent review was requested by comment on #82, #87, #88, #89, #90, #91 and #92, and none followed.

| Item | Status |
| --- | --- |
| Contract 2.1 interfaces (#82) | Implemented+tested. Independently reviewed **pre-fix**, review 6094951004 (REVISE); fixes not re-reviewed. OG-6 open |
| C16-I21-01..03 closures | Implemented+tested; **not independently re-reviewed** |
| CP-1 slice (#87) | Implemented+tested (FIXTURE). Independently reviewed **pre-fix**, review 6094953279; fixes not re-reviewed |
| C16-CP1-01..04 closures | Implemented+tested (fixture scope); **not independently re-reviewed** |
| S3-A kbuild, real fetch, DELTA, streaming import (#91) | Implemented+tested (FIXTURE, SYNTHETIC, REAL-SAMPLE); not reviewed |
| S3-B verifiers, adoption, B10 dev path, SG (#90) | Implemented+tested; not reviewed. Calibration open |
| S3-C install, backup, restore (#88) | Implemented+tested (FIXTURE, CI Linux/Windows); not reviewed. FG-REAL-RESTORE-TEST open |
| S3-D swap and boundary (#89) | Implemented+tested (FIXTURE); not reviewed |
| S3-E hybrid (#92) | Implemented+tested; not reviewed. Hybrid off by default; no enablement adopted |
| Integration (#93) | Implemented+tested; not reviewed. INT-2.7b (`211ac42c`) is now tested by this review (fails against `211ac42c^`) |
| B01 strict classification (#95) | Implemented+tested (37 + 280 re-run at the review head); not reviewed. OD-C16-B01-CLS-01 open |
| Acceptance journeys (#96) | Implemented+tested (J1 545/545 FIXTURE in CI and local at the review head; J2 122/122 REAL-SAMPLE local at the review head); not reviewed. ACC-a, ACC-b open |
| Stage 4 plan (#94) | Document only; not reviewed; 17 register rows open |
| All FG/CG/OG gates | **Open** |
| Every item | **Not accepted by owner** |

### Findings marked OPEN or UNVERIFIED

- **UNVERIFIED:** none. The two items first marked UNVERIFIED in this package are now Implemented+tested, and their tests pass locally and in CI (section 7):
  - INT-2.7b `211ac42c`: the `hybrid_admission_*` checks fail against `211ac42c^`.
  - CP-1 §7.8 `7906efbe`: the changed tests are cited, and a new deterministic handshake test was added.
- **OPEN:**
  - C21-GEN-ID-SUFFIX: derivation of the generation-id suffix, a proposed additive 2.1 item (section 3.3).
  - OD-C16-UNCALIBRATED-PRODUCTION; FG-CALIBRATED-SAMPLES (S3B-05 calibration part)
  - FG-MODEL-TRUST-PURPOSE (S3B-06)
  - OD-C16-B01-CLS-01
  - ACC-a (foreign-model pack)
  - ACC-b (pooling)
  - the ModelStaging rule confirmation (ACC-5b)
  - all gates in section 11
  - the 17 Stage 4 register rows
- **Registers updated by this review:**
  - CP-1 register: the C16-CP1-01 successors to the tests S3-D `f922e8f8` superseded, plus a new CP-1 §7.8 row.
  - S3-B register: a Commits column.
