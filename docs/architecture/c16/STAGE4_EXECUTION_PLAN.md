# C16 Tranche B Stage 4: execution plan (for review)

- **Status:** PLAN ONLY, for independent review and owner decision. No code is written or changed by this document. Nothing here is a production activation, a trust or key change, an AUTH-LEDGER or legal-approval change, an oracle change, a contract 2.0 change, or a write to Hugging Face.
- **Owner decisions recorded 2026-12-05:** see §4 (decision column) and §4.1. They authorise Stage 4 **development work only**. They are **not** production approval, full-corpus acceptance, contract (2.1) acceptance or permission to merge; no gate is closed by them.
- **Base:** `claude/c16-s3-integration` at `ba9d0e75` (draft PR #93, the integrated S3-A/B/C/D/E tree).
- **Governing plan (not reopened):** `docs/architecture/c16/C16_TRANCHE_B_IMPLEMENTATION_PLAN.md` on branch `claude/c16-tranche-b-plan` (PR #81, revision 2, "accepted with implementation conditions" by review 6091110910). It is cited below as **plan §n**. It is not present on the integration branch; read it with `git show origin/claude/c16-tranche-b-plan:docs/architecture/c16/C16_TRANCHE_B_IMPLEMENTATION_PLAN.md`.
- **Contract and interfaces (not reopened):** contract `mimamsa-corpus-contract/2.0` (frozen, `docs/architecture/c16/C16_CORPUS_INTEGRATION_CONTRACT.md`), the architecture `docs/architecture/c16/C16_KNOWLEDGE_RELEASE_ARCHITECTURE.md` (**arch §n**), and the additive 2.1 interfaces in `docs/architecture/c16/interfaces/` (**README**, **B01**, **B02**, **B03**, **B04**, **B06**, **CONTRACT_2_1_GATE_RECEIPTS**).
- **Stage 3 evidence used:**
  - `app/b1/evidence/c16_s3a/S3A_REPORT.md` (**S3A**), `REAL_SAMPLE_RUNS.json`, `SCALE_SYNTHETIC_4000.json`, `SCALE_SYNTHETIC_10000.json`;
  - `app/b1/evidence/c16_s3b/S3B_REPORT.md` (**S3B**), `CALIBRATION_STUDY.md` (**CAL**), `REVIEW_CLOSURE_REGISTER.md`;
  - `app/b1/evidence/c16_s3c/S3C_REPORT.md` (**S3C**);
  - `app/b1/evidence/c16_s3d/S3D_REPORT.md` (**S3D**);
  - `app/b1/evidence/c16_s3e/HYBRID_EVAL_C16.md` (**S3E**);
  - `app/b1/evidence/c16_cp1/CP1_REPORT.md` (**CP1**);
  - `app/b1/evidence/c16_s3_integration/INTEGRATION_REPORT.md` (**INT**).

**Design rule.** Every Stage 4 item below uses the existing architecture, contract 2.0, and the 2.1 additive interfaces. Where a gap needs a contract precision, it is proposed as an **additive 2.1 item under contract §12 change control** (plan N-6), never as a 2.0 change.

---

## 0. Scope of Stage 4, and what it does not claim

### 0.1 What the accepted plan says Stage 4 is

Plan §4.1: **Stage 4, release assembly and offline deployment**, covers B05, B06 integrated, B07, B08 and the B10 development path, with the exit criterion "install, activate, update, roll back and restore on Windows CI and, when available, the offline host (OG-8) with test data". **Stage 5** is B09, real-corpus commissioning.

### 0.2 How this plan maps the requested Stage 4 items onto that structure

| # | Requested focus | Work packages (plan §3) | Plan stage | Item in this document |
| --- | --- | --- | --- | --- |
| 1 | Site-side incremental (DELTA) application | B01, B05, B06 | Stage 4 ("incremental (delta) updates") | **S4-01** |
| 2 | Record-by-record streaming, bounded memory | B01, B02 | Stage 3 carry-over, prerequisite of B09 (S3A §7.3; INT §6.2) | **S4-02** |
| 3 | Full real-corpus construction and integration | B02 (real-corpus runs are permitted in B02, plan §5.4), B05; B09 inputs | Stage 4 build side; acceptance stays Stage 5 | **S4-03** |
| 4 | PostgreSQL staging and marker revalidation at scale | B03, B06 | Stage 4 (B06 integrated); measurement feeds B09 CG-2 | **S4-04** |
| 5 | Real offline installation and recovery on the owner's host | B07, B08 | Stage 4 exit criterion ("when available, the offline host") | **S4-05** |
| 6 | Gates for production trust, model compatibility, calibration | B04, B10; B09 calibration | Evidence preparation only | **S4-06** |
| 7 | Independent retrieval evaluation, blind holdout | none (independent evaluator; plan §5.6 oracles) | Parallel to all stages | **S4-07** |
| – | Carried-forward hardening from Stage 3 | B06, B07, B08 | Stage 4 | **S4-08** |
| – | Stage 4 integration and evidence pack | all | Stage 4 checkpoint | **S4-09** |

**Pulling B09 build work forward.** Item 3 asks for full real-corpus construction in Stage 4. The plan allows real-corpus runs in B02 (build) and B09 (acceptance) (plan §5.4). This plan therefore runs the **build** of the real MKR-1 candidate in Stage 4 (B02), and integrates it on development sites. **FULL-CORPUS acceptance claims (CG-1, CG-2, CG-7, FG-SITE-IMPORTER end to end, FG-DISK-PREFLIGHT on real releases) remain B09 claims**, labelled for the population and host measured (SG-5). Stage 4 never relabels a real-sample or synthetic result as full-corpus.

### 0.3 Acceptance levels used in this document

Each acceptance criterion carries exactly one level (plan SG-5; S3A adds REAL-SAMPLE):

| Level | Data | Can show |
| --- | --- | --- |
| **FIXTURE** | contract fixtures, CP-1 slice, SYN site, synthetic producer exchange | protocol, refusal and wiring behaviour |
| **SYNTHETIC** | clones of real-sample documents at scale (`app/kbuild/bench/scale_bench.py`), 10k synthetic sites | mechanism and timing only; never a real-corpus gate |
| **REAL-SAMPLE** | real canonical documents at pinned HF revisions, below the full eligible population (290 and 350 so far: S3A §1–§2) | real-data behaviour on a sample; neither fixture nor full-corpus acceptance |
| **FULL-CORPUS** | a real MKR-1 built from the maximum independently established eligible population at a pinned revision, on the named host | only the gates whose definition requires it, and only for that population and host |

### 0.4 Binding constraints carried into Stage 4

- **Owner working decisions WD-1 … WD-14** (plan §0.2): in particular WD-2 (provisional shared build host), WD-3 (HF canonical), WD-4 (Windows primary, Linux portable), WD-5 (virtual service accounts for dev/test), WD-6 (configurable paths and measured headroom), WD-7 (memory defaults stay until real-corpus disk-mode acceptance), WD-8 (maximum independently established eligible corpus), WD-9 (do not wait for all OCR), WD-10 (encrypted backup exercised with test data), WD-11 (development keys), WD-12 (operational keys deferred), WD-13 (active plus two previous distinct releases), WD-14 (no paid infrastructure).
- **Safeguards SG-1 … SG-6** (plan §0.4): no v1-compatibility bypass; migrations on cloned databases only; no heavy compute on site; missing vectors never trigger site embedding; acceptance levels kept apart; coordinate with Codex's corpus processing and never touch its worktree, `E:\Judgements` or its evidence root.
- **Owner safeguard "no silent site embedding"** as implemented in S3B §1a (`VerifiedVectors.Load` → `DenseIndex.FromVerifiedPack`; `SITE_EMBEDDING_REFUSED`) and preserved by INT §2.1.
- **Non-goals N-1 … N-10** (plan §1.2). Production mode keeps refusing development keys (`SIGNATURE_DEV_KEY_IN_PRODUCTION`) and uncalibrated checks (`UNCALIBRATED_IN_PRODUCTION`, B04 §2 rule 4).
- **Codex.** The Codex corpus handover happens separately after Cycle 16 closure. Stage 4 **does not repeat any OCR or corpus processing Codex has done**, never reads Codex's worktree or `E:\` corpus paths, and consumes producer output only through pinned HF revisions (plan §2.6, SG-6).
- **Oracles unchanged** (plan §5.6): `app/b1/tests/oracles/run_retrieval_oracle.py` (10/14 hybrid off, 12/14 hybrid on: INT §3–§4), contract and importer tests, `activation.py`, B1 journeys. The blind holdout is never accessed by the development team (`app/b1/hybrid/HOLDOUT_PROCEDURE.md`).

---

## 1. Starting state (evidence, not claims)

| Area | State at `ba9d0e75` | Evidence |
| --- | --- | --- |
| Central build S0–S9, real canonical layout | Built; real 290-document FULL build, reproducible byte for byte (`SHA256SUMS` sha256 `5b6d0262…`, 602 files) | S3A §1; `app/kbuild/specs/real-sample-290.spec.json` |
| Central DELTA build | Built; real 290 → 350 DELTA (135 files, 207.7 MB shipped); ORIGINALS and TEXT_DERIVATIVES as DELTA, RECORDS/registers/accelerators FULL replacement | S3A §2; `app/kbuild/mimamsa_kbuild/delta.py` docstring |
| **Site DELTA import** | **Not implemented.** B01 does not import deltas; S9 proves a delta by reconstructing the full state (`delta.apply`) and importing that | S3A §7.2; INT §6.1; `delta.py` docstring ("The site importer (B01) does not import deltas yet"); no DELTA handling in `app/importer/mimamsa_importer/*.py` (grep) |
| Streaming of originals, texts, accelerators | Built (`mimamsa_importer/streaming.py`; `BlobIndex`, `PathFiles`, `VerifiedFile`, 64-entry page LRU) | S3A §3 |
| **Record streaming** | **Not done.** Parsed v1 and C16 JSONL records, the contract validator's record checks and `build_sample`'s A2 page map stay in memory; import peak grows 225 MB (4k) → 480 MB (10k) | S3A §3; INT §6.2; e.g. whole-file parses at `app/importer/mimamsa_importer/importer.py:175` and `:304`, `app/importer/mimamsa_importer/c16.py:559`, `app/contract/mimamsa_contract/c16/rules.py:389`, `app/kbuild/mimamsa_kbuild/stages.py:780` |
| Marker revalidation (files) | Measured: 17 bound files, 210 MB at 10k synthetic, full re-hash 0.52–0.62 s | S3A §4 |
| **Marker revalidation (database re-digest)** | **Not measured.** The marker binds each staged table's row count and `rows_sha256`, re-digested before DECIDED and in recovery; no S3A measurement used PostgreSQL | S3A §3 note, §4; `app/b1/src/Mimamsa.Core/Activation/StagingMarker.cs` header; `app/b1/src/Mimamsa.Core/Knowledge/KnowledgeActivationDatabase.cs:20–36` |
| B04 verifiers, lexical adoption (dev only), vector pack verifier | Built; contracts stay UNCALIBRATED; production refuses | S3B §1; B04 §6 |
| Calibration evidence | Proposals only (S = 460, 32 queries, tolerance 1e-5 for e5-small fp32 on C# ORT 1.31.1); one host, 8 instances per corruption type, one 290-document sample | CAL §3 |
| B10 model release | Development path only; production refuses (`MODEL_TRUST_PURPOSE_NOT_AUTHORISED`) | S3B §3; B04 §6 |
| Install, preflight, encrypted backup, restore journey | Built and green on CI Linux and Windows (FIXTURE); 113/113 restore-journey checks after integration | S3C §1–§2; INT §3–§4 |
| In-process swap, boundary on every surface, facet recount | Built (FIXTURE); disk engines required under activation; at most two resident generations | S3D §1–§3 |
| Hybrid | Default off; best declared config bge-m3 int8 + `gate_rank` K=10 gives 13/14 on the (non-independent) oracle; holdout not accessed | S3E §1, §4 |
| Gate status file | Every FG gate OPEN | `app/kbuild/config/GATE_STATUS.json` |
| Golden-set coverage report | `reports/golden_coverage.md` does not exist on this branch (the `reports/` folder holds OCR and split reports only) | `ls reports/`; plan §5.6 |
| Size of the full eligible population | **Not established** in any Stage 3 report. Only the 290 and 350 real samples and the 2,383-candidate v7 set are measured | S3A §1–§2; `C16_COMPATIBILITY_MATRIX.md` line 148 |

---

## 2. Work items

Sizes follow plan §3 (S ≤ about 3 days, M about 1–2 weeks, L about 2–4 weeks); they are effort estimates, not commitments.

**Shared-host budget used below (development defaults, plan SG-6 and B02 §4):**
- **Budget A ("shared_host", build runs):** job object at 2 of 12 logical CPUs (16.66% hard cap), 4 GiB memory hard stop, below-normal CPU and low I/O priority, 5 GiB disk floor (S3A header). The B02 spec rule caps any shared-host build at half the measured CPUs and memory (B02 §4).
- **Budget B (test suites):** `dotnet build -m:2`, test processes at below-normal priority with affinity to 6 of 12 logical CPUs, Playwright `--workers=1`, disposable databases on the local test server, dropped afterwards (INT §7).
- **Budget W (scheduled build window):** a window agreed with the owner during which Codex OCR is not running, capped at the B02 shared-host maximum (half the CPUs and memory). **Decided 2026-12-05 (OD-S4-01 (b)):** on the existing shared development host, scheduled and bounded, not alongside intensive Codex processing, within the existing resource ceilings.

---

### S4-01 Site-side DELTA release application (B01, B05, B06)

**Objective.** A site imports a signed DELTA knowledge release against its ACTIVE base and stages a generation **byte-identical** to the one a FULL import of the same full state would stage, without the central reconstruction step. This replaces S9's "reconstruct then import" proof (S3A §2, §7.2) with real site-side application.

**Inputs and dependencies.**
- Arch §8.1 step 1 (a DELTA's base must be the ACTIVE release and `base_manifest_sha256` must equal the active manifest's sha256), arch §4a delta rules by kind, arch §9 incremental updates.
- Existing central DELTA (`app/kbuild/mimamsa_kbuild/delta.py`: `make_delta`, `write_delta_tree`, `apply`) and the real 290 → 350 specs (`app/kbuild/specs/real-sample-350-delta.spec.json`).
- `rules._release_manifest` delta checks (`app/contract/mimamsa_contract/c16/rules.py` around line 298: mandatory kinds SHIPPED or UNCHANGED_FROM_BASE; FULL transport cannot rely on a base).
- B06 journal and retention (DELTA is a KNOWLEDGE transaction like any other).
- **Contract precision needed (additive 2.1):** the definition of `base_manifest_sha256`, today taken as the sha256 of the base `KNOWLEDGE_RELEASE.json` bytes and flagged as not fixed by the contract (S3A §7.1; `delta.py` docstring).

**Tasks.**
1. Draft the additive 2.1 item fixing `base_manifest_sha256` (bytes covered by the base `SHA256SUMS` and signature), with golden values beside `v2_1/digests/golden.json`, for independent review (contract §12; plan N-6).
2. Importer (Python, `app/importer`): accept `base.mode = DELTA` only on journal-managed sites in `stage_only` mode (CP1 §8). Before parsing anything beyond the signature: base equals the journal head's ACTIVE release; `base_manifest_sha256` equals the active generation's manifest bytes; otherwise refuse the whole bundle (a FULL release is then needed: arch §9).
3. Per-kind application, mirroring the reference `delta.apply` (the importer calls one shared function, never a re-implementation; plan B01 risk "divergence"): ORIGINALS add-only into the existing vault (no tombstones; a base object absent from the new state refuses); TEXT_DERIVATIVES additions; RECORDS and registers FULL replacement as built today (additions and tombstones remain allowed by arch §9 but are not emitted by kbuild; no change proposed); accelerators FULL replacement; UNCHANGED_FROM_BASE components materialised from the base generation by hard link or verified copy.
4. Verify every shipped and reconstructed component against its **full-state** `result_digest` (a delta changes what travels, never what is verified: `delta.py` docstring, arch §3), then run the unchanged strict C16 validation, I-5/SG-1 checks, accounting recomputation (`accounting.compare_declared`) and receipts on the full state.
5. Staging (`GenerationStaging`) and B04 verification run on the reconstructed full generation exactly as for FULL; no new outcome rule.
6. Retention interaction: the base must stay protected while a DELTA based on it is staged (arch §8.4, D6 "target of an in-flight transaction"); add a test.
7. Replace S9's delta proof with: import the DELTA into a scratch site holding the base, and compare the staged generation with the FULL-imported reconstruction byte for byte; keep the current reconstruction comparison as a second check.

**Acceptance criteria.**
- FIXTURE: negatives refused with site state byte-identical before and after: base not ACTIVE; base active but `base_manifest_sha256` differs; base object deleted by a delta; an UNCHANGED_FROM_BASE component whose base digest differs; a FULL-transport release claiming UNCHANGED_FROM_BASE; a DELTA on a non-journal site; a DELTA arriving after a rollback (base no longer ACTIVE); crash at each importer crash point during delta application (the existing `_crashpoint` mechanism, plan §5.3).
- FIXTURE: SG-1 bypass via delta (a later DELTA drops a HELD item's sidecar; a delta relabels a v7 candidate as v1) is not served.
- REAL-SAMPLE: real 290 base active, real 350 DELTA imported at the site; staged generation byte-identical to the FULL 350 import; B04 verification and outcome identical; per-source accounting identical.
- SYNTHETIC: 10k base plus a 1k-document DELTA; peak memory and time recorded against a FULL 11k import.
- FULL-CORPUS: deferred until S4-03 produces a full release and a later pinned revision gives a real delta (Stage 5 / progressive integration).

**Resource budget.** Development and tests under Budget B. Real-sample runs under Budget A (the S3A real DELTA build took 1,119 s with a 229 MB Python peak: S3A §2). Disk per scratch site: about the build tree of the base plus the delta (2.59 GB tree for the real 290 build: S3A §1).

**Risks.** Accounting drift between central `apply` and site application (mitigation: one shared function, plus the byte comparison); a DELTA staged while a rollback changes ACTIVE (mitigation: base check repeated at DECIDED under the single-writer lock); vault add-only semantics interacting with locally excluded copies (S3C mark-not-drop: withdrawn copies stay materialised and marked, INT §2.5).

**Authorisation.** Authorised development work (plan Stage 4 content, WD-9). The `base_manifest_sha256` definition needs independent review as a 2.1 item (OG-6 class), not an owner decision. No owner decision needed.

**Size:** M.

---

### S4-02 Record-by-record streaming with bounded memory (B01, B02)

**Objective.** Import and build peak memory bounded by configuration, not by record count, so the full corpus fits Budget A's 4 GiB hard stop with headroom. Today the parsed JSONL records, the validator's record checks and the A2 page map scale with record volume (S3A §3).

**Inputs and dependencies.** S3A streaming primitives (`streaming.py`); the reference validator `rules.exchange_issues` (the importer must **call** it, not re-implement it: plan B01 risks); canonical JSONL rules (`canonical.py`); `build_sample.py` record logic (reused unchanged by `real_corpus.py`).

**Tasks.**
1. Inventory every whole-file record parse on the import and build paths (starting with the locations in §1) and classify each as streamable (a single pass) or needing an index (cross-record checks: duplicate ids, references between identities, anchors, relationships and admissions).
2. Add a streaming JSONL reader that verifies the file's sha256 while it reads (the `VerifiedFile` discipline: S3A §3) and yields one record at a time.
3. For cross-record checks, replace in-memory lists with a bounded on-disk index (SQLite in the import work folder, inside the generation `.tmp-*` so it is discarded on refusal), keyed by the ids the checks need. The result must equal the in-memory check.
4. Extend the contract validator with a streaming entry point that produces **the same issue list in the same order** as `exchange_issues(mode="strict")`, and keep the existing function as the reference; a differential test runs both on every positive and negative fixture.
5. Build side: stream S2 conversion and S4 bundle writing; spill the A2 page map to disk.
6. Expose a configured memory ceiling in the build spec budget (B02 §4 already carries `max_memory_bytes`) and in the importer, with a hard stop that refuses cleanly rather than swapping.

**Acceptance criteria.**
- FIXTURE: every positive fixture imports and every negative (N01–N54, X01–X35, NR01–NR18, NA/NC, CS) refuses with the **identical issue list** in streaming and reference modes; importer and kbuild suites unchanged and green; `test_two_builds_are_byte_identical` and the streamed-import equality test still pass (INT §2.5).
- REAL-SAMPLE: real 290 and 350 imports and builds give byte-identical outputs to the current code.
- SYNTHETIC: import and build peak memory at 4k, 10k and a larger synthetic size (for example 40k) are flat within a stated band (target: no growth proportional to N beyond index pages), measured with the S3A process-tree sampler; times reported, with the S3A caveat that host load differs between runs.
- FULL-CORPUS: the S4-03 build and import stay inside Budget A's memory stop; peak recorded.

**Resource budget.** Development under Budget B; scale bench under Budget A, sites under `E:\Mimamsa-Data\c16s4\bench` (the S3A pattern), deleted afterwards. The 10k synthetic bench needed 6.8 GB of build tree and 2,077 s (S3A §4).

**Risks.** Streaming the validator could change issue order or miss a cross-record rule (mitigation: differential test over every fixture); the on-disk index costs time (S3A already measured streaming imports as slower: 173 s against 128 s at 290; 218 s against 96 s at 10k: S3A §3); Windows file-lock flakes in temporary SQLite files (CP1 §7 item 8 pattern).

**Authorisation.** Authorised development work (S3A §7.3 and INT §6.2 name it as needed before B09). No owner decision.

**Size:** M.

---

### S4-03 Full real-corpus construction and integration (B02, B05; B09 inputs)

**Objective.** Build, sign with a development key, import and activate on development sites a real MKR-1 candidate covering the **maximum independently established eligible corpus** (WD-8, plan B09 inputs) at a pinned HF revision, inside a scheduled build window under the CPU budget, **without waiting for all OCR** (WD-9) and **without repeating any OCR or corpus processing Codex has done**.

**Inputs and dependencies.**
- S4-02 (record streaming) is a hard prerequisite for the full-size run; S4-01 is needed for the progressive (delta) part.
- The canonical HF dataset `hariomahlawat/mimamsa-corpus` at a **new pinned revision** chosen by the owner (S1 fetches pinned revisions only: plan B02; ADR-0004). The real-sample build pinned `@3864faf3…` (canonical) and `@217020db…` (Cycle 15 v7, reference only) (S3A §1).
- Fetch-plan generator `app/kbuild/specs/make_fetch_plan.py` and the fetch-plan format `mimamsa-kbuild-fetch-plan/1` (`real_corpus.py` docstring).
- The committed gate-status file `app/kbuild/config/GATE_STATUS.json` (all gates OPEN), read by S7 for `pending_future_gates`.
- Owner decisions **OD-S4-01** (build window), **OD-S4-02** (population), **OD-S4-03** (OCR/re-derivation policy), **OD-S4-11** (HF preservation of release artefacts, OG-7).

**Population rule (no redesign).**
- **v1 path:** only independently established v1-eligible copies at the pinned canonical revision (I-5, SG-1). Anything else is carried and accounted, not served.
- **C16 path:** only items with **eligible effective admissions** in a strict producer exchange preserved on HF at a pinned revision (plan §2.6). Eligible admissions need typed 2.1 receipts; a 2.0 exchange is never importable with eligible admissions (`C16_RECEIPTS_REQUIRE_2_1`, interfaces README). Since the Codex handover happens after Cycle 16 closure, **the expected C16 eligible population in Stage 4 is zero**, and the plan does not depend on it. The report states the measured population exactly (plan B09 risk: no extrapolation presented as acceptance).
- **v7:** Cycle 15 candidates stay `V7_REFERENCE`, held, served 0 (S3A §1; S3A §7.5).
- Restricted material is excluded before selection (the plan excludes RM-001; S3A §1).

**No repeated OCR.** S3 (text) never runs OCR on an item whose derivative already exists at the pinned revision; it verifies producer derivatives and, for v1-path items only, re-derives `[[page N]]` page markers from existing text with the pinned `config/page_rederive.json` (S3A §1: 290 derivatives verified, 0 re-derived, OCR not run). Items that would need OCR are **counted and carried as not served** in the per-source accounting (OD-S4-03, decided 2026-12-05: no reprocessing). The dry run also counts any item whose existing text would need page-marker re-derivation; such items are carried as not served until the owner confirms that re-derivation is not reprocessing. Stage 4 never reads Codex's worktree, `E:\Judgements` or its evidence root.

**Tasks.**
1. **Dry run first.** **Done as a metadata-only population dry run** (`python -m mimamsa_kbuild real-corpus --dry-run`, `mimamsa_kbuild/population.py`; results in `app/b1/evidence/c16_s4_corpus/DRY_RUN_POPULATION.md`, for owner review before revision pinning). The later spec-level dry run, `python -m mimamsa_kbuild build --spec <full spec> --dry-run` (B02 §1), runs on the full fetch plan once the revision is fixed: counts per source, bytes to fetch, items needing re-derivation, items that would need OCR, v7 overlap, restricted exclusions. This dry run is the first measurement of the full eligible population size (unknown today: §1). It is presented to the owner before any download (CLAUDE.md working rules: ask before a real download run; HF read access at pinned revisions is within ADR-0004 but the run itself is scheduled through OD-S4-01).
2. Prepare the full spec (`app/kbuild/specs/mkr1-full-<rev>.spec.json`): pinned revisions, tools, models, `pinned_build_time`, `shared_host: true`, budget, and lexical-only service (no VECTOR_PACK in the knowledge release: vectors ship in the intelligence release, S3B §3). **Decided 2026-12-05 (OD-S4-10 (a)):** the first knowledge release is lexical-only.
3. Run S1 (fetch) inside the window; S1 is resumable through the content-addressed cache with re-hash (B02 §2–§3), so an interrupted window resumes.
4. Run S2–S9 offline (network confined to S1: `netguard.py`). Resource use, deferrals and any overlap with Codex jobs recorded in the build record (SG-6).
5. **Reproducibility:** a second clean build from the verified cache in another out-root; `SHA256SUMS` byte-identical (S3A §1 did this at 290).
6. **Integration on development sites:** import (stage-only) into an isolated development site, stage with the production `stage` command path (S3C `InstallCli.cs`), activate through the journal in development mode, with disk engines (required under activation: S3D §1). Production mode must refuse (`SIGNATURE_DEV_KEY_IN_PRODUCTION`, `UNCALIBRATED_IN_PRODUCTION`) and the refusal is recorded.
7. **Progressive integration:** once S4-01 lands, each later pinned revision (including, after Cycle 16 closure, the Codex handover, which is a separate later activity) becomes a DELTA on the active full release, with the same accounting; no OCR is re-run for items already carried.
8. Record per-source admission accounting for every build (served and not served by source, path and decision), and the `CHANGES.json` change list.
9. Generate the read-only golden-set coverage input for B09 (which golden-cited sources are in the built population), without creating or editing any oracle (plan §5.6).

**Acceptance criteria.**
- REAL-SAMPLE (gate before the full run): the full spec, restricted to the 290 fetch plan, reproduces the S3A real-sample `SHA256SUMS` on current code.
- FULL-CORPUS (build side only, for the population and host measured): S0–S9 complete under the budget; accounting reconciles (R1–R7) and the site recomputation passes `compare_declared`; S9 reaches the expected development outcome (ACTIVE_DEGRADED / DEGRADED_LEXICAL_ONLY with `site_embedding: NEVER`, or ACTIVE_FULL in development only if vectors and a dev model are included); a second build gives byte-identical `SHA256SUMS`; the development site serves exactly the accounted servable set; zero passage embeds asserted (S3B §1a counter).
- FULL-CORPUS measurements recorded (not acceptance): fetch bytes and time, build tree size, stage timings, Python and process-tree peaks, import time and peak, staging time. These are inputs to B09 CG-2 and FG-DISK-PREFLIGHT, not closures.

**Resource budget.** Budget W (OD-S4-01) for S1, S3, S5, S6 and S9; Budget A otherwise. Measured data points only (no extrapolation claimed): real 290 FULL took 1,645 s end to end with a 2.59 GB build tree (S3A §1); 10k synthetic took 2,077 s with a 6.8 GB tree, 1,442 MB process-tree peak (S3A §4). The 5 GiB disk floor stays a hard stop. The dry run (task 1) gives the first real basis for a disk and time estimate, presented to the owner before the run.

**Risks.** Population larger than the host's disk or the window allows (mitigation: dry run first; staged batches by source are possible because each build is a complete release and later revisions arrive as deltas); host contention pauses the build for long periods under the 16.66% cap (S3A §7.4); HF availability (content-addressed cache); canonical items lacking usable text (carried as not served, OD-S4-03); a canonical item failing I-5 establishment (carried and accounted, never relabelled).

**Authorisation.** Authorised: spec preparation, dry run, development-key builds and development-site integration (plan B02 real-corpus runs; WD-2, WD-8, WD-9, WD-11). **Owner decisions of 2026-12-05:** build window on the shared development host (OD-S4-01 (b)); population of independently eligible canonical documents (OD-S4-02 (a)); no reprocessing (OD-S4-03); lexical-only (OD-S4-10 (a)); no HF upload without explicit authorisation (OD-S4-11); C16 producer exchanges enter only after the consumer re-projection of OD-C16-B01-CLS-01 and strict validation. **Pinned 2026-12-05:** `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (spec `app/kbuild/specs/real-full-f8a46dfa.spec.json`). **Still open:** the build window and the disk blocker (the pin does not authorise the run), the 18 additions-only documents, and the page-marker question. The real download run starts only after those.

**Size:** L.

---

### S4-04 PostgreSQL staging and marker revalidation at scale (B03, B06)

**Objective.** Measure, and if needed bound, the cost of loading knowledge and graph rows into `kr_<n>_staging`, of the loader's full re-derivation, and of the **database re-digest** that the staging marker requires before DECIDED and in recovery, which no Stage 3 report has measured (S3A §3–§4).

**Inputs and dependencies.** `KnowledgeRowLoader.cs`, `KnowledgeRows.cs`, `KnowledgeActivationDatabase.cs` (re-digest by ordered canonical export), `StagingMarker.cs` (bound files and staged-table evidence), `GenerationStaging.cs`; S3A marker measurement method; S4-03 for the full-corpus release; synthetic 10k sites for earlier runs.

**Tasks.**
1. Instrument (timers only, behind a test flag; no behaviour change) the four phases: COPY load, recount and `rows_sha256`, `ROWS_REDERIVE_COMPARE` (and GRAPH full re-derivation), and the marker re-validation (file re-hash plus database re-digest) at DECIDED and in recovery.
2. Measure at 290 real, 4k and 10k synthetic, and on the S4-03 full release: time, PostgreSQL size per `kr_<n>`, WAL volume, peak memory of the activation tool.
3. Measure the switching window (ENTER_SWITCHING → OPEN 503 window) on a quiet host and under Budget B load; S3D §8 item 3 recorded 195 of 231 responses as 503 under tight loops on a busy host.
4. If the re-digest is material, implement in order the options that **keep the binding at full strength** (S3A §4): (a) parallel per-table digests with bounded workers; (b) chunked per-file digests (Merkle root per file) that resume and overlap with the database re-digest. Option (c), incremental re-validation by file-system change records, **weakens the guarantee** and is **not authorised** (OD-S4-04 decided 2026-12-05: keep full cryptographic integrity verification).
5. Measure the cost of keeping per-release `kr_<n>` schemas (O3 working default, "subject to disk and restore tests": arch §12) with retention of active plus two previous distinct releases (WD-13), and implement pruning of `kr_<n>` schemas and released `graph_*` rows together with generation retention (today prune removes generations only: S3C §7; S3D §8 item 5), honouring D6 protections.
6. Keep GRAPH's full loader re-derivation (OD-S4-09 decided 2026-12-05: keep full); report its cost at full scale for information.

**Acceptance criteria.**
- FIXTURE: the eight arch §7 loader failure tests and the probe matrix unchanged and green; pruning tests: a retained or protected generation's `kr_<n>` schema and graph rows are never dropped (D6), a pruned one is dropped with `site` and the active `kr_` schema byte-identical by ordered dumps; crash during prune recovers.
- SYNTHETIC: phase timings and sizes at 4k and 10k, with re-digest time reported separately from file re-hash.
- REAL-SAMPLE: same at 290 and 350 (delta), including a DELTA's staging.
- FULL-CORPUS (measurement for the population and host measured): timings, `kr_<n>` size, two-generation disk use, recovery re-validation time. Reported as B09 CG-2 and FG-DISK-PREFLIGHT inputs, not closures.

**Resource budget.** Disposable databases on the local test server (`c16s4_*`), dropped after each run (INT §7 pattern); Budget B for tests, Budget A for scale runs. Database disk is part of the measured preflight (D5), so measurements also feed S4-05.

**Risks.** The re-digest dominates DECIDED latency, lengthening the 503 window; shared PostgreSQL contention with other suites (S3D §7 saw transient failures under shared load); per-release schemas multiplying disk use (plan B03 risk).

**Authorisation.** Measurement, options (a) and (b), and `kr_`/graph pruning under D4/D6 are authorised development work. Option (c) is not authorised (OD-S4-04 (a)); the per-release `kr_<n>` architecture is kept (OD-S4-05 (a), decided 2026-12-05).

**Size:** M.

---

### S4-05 Real offline installation and recovery acceptance on the owner's host (B07, B08; FG-REAL-RESTORE-TEST, OG-8)

**Objective.** Run the existing development installer, activation, rollback, encrypted backup, disaster restore and corruption drills on an **actual offline Windows host** provided by the owner, with test data and development keys, producing the evidence FG-REAL-RESTORE-TEST requires (plan B08) and the host-level part of FG-JOURNAL-DURABILITY (plan B06, B07).

**Inputs and dependencies.**
- Built pieces: `app/installer/windows/*.ps1` (`Install-MimamsaDev.ps1`, `Uninstall-MimamsaDev.ps1`, `Test-MimamsaDevInstall.ps1`, `Test-FilledVolumePreflight.ps1`), `Mimamsa.Core/Install/*`, `app/b1/build/c16_s3c_restore.py` and `S3cRestoreJourneyTests` (S3C §1–§2). These pass on CI (`windows-latest`, Windows Server 2025: S3C §7) and Linux (INT §4).
- **Owner gates:** OG-8 (actual offline host, consent for power-loss drills), OG-1 (target hardware and edition; the result has production meaning only on the target), OG-3 (backup media custody; Stage 4 uses test keys and test data only).
- Release media: the S3C four-release set (FIXTURE) first; then the real 290/350 releases (REAL-SAMPLE); then the S4-03 full release when it exists.

**Tasks.**
1. **Host runbook** (`app/installer/windows/OFFLINE_HOST_RUNBOOK.md`, new, in the S4-05 implementation PR): prerequisites, offline transfer of the application release, PostgreSQL, Python runtime and wheels on removable media; verification of every media file by sha256 before use; no runtime internet (security architecture §11 checklist referenced by plan B07).
2. Install with the development installer under virtual service accounts (WD-5), run the ACL and database probe matrices as each identity (S3C §3), and record `icacls`, `sc qc` and firewall output.
3. Import, stage and activate G1–G4 from media; rollback; prune; exclusions E1/E2; encrypted backup to removable media; second backup; destroy; fresh install; the six negative restore drills; restore following the journal head; rebuild the retained set from media; recover; serve-and-compare across the full S3D surface set (the 113-check journey: INT §3).
4. Corruption drills (plan B08 test 5): truncated journal tail, corrupt text store, corrupt index, corrupt `kr_` schema, missing vault object. Each leads to quarantine, rebuild or refusal, never a silent serve.
5. **Real process kills** of the activation tool and web service during switches over N seeded runs on the host (plan §5.3); N reported, not claimed exhaustive.
6. **Power-loss drill: not authorised** (OD-S4-07 (b), decided 2026-12-05): no destructive or physical power-loss test on the development host. Process kills inside isolated test sites only; the report states which crash classes were exercised (plan B06 risks).
7. Measured disk preflight on a deliberately filled volume (VHDX) and on the real release sizes from S4-03 (FG-DISK-PREFLIGHT inputs); extend the activation-time preflight to every volume holding a store root (today it measures only the site-root volume: S3C §7) — see S4-08.
8. Measure time to restore (reported, no invented target: plan B08 test 7), switch-window length, and memory with two generations resident (S3D §8 item 4).

**Acceptance criteria.**
- FIXTURE (on the offline host): the restore journey passes all checks; every negative drill refused with the target untouched; ACL and DB probe matrices as on CI.
- REAL-SAMPLE (on the offline host): install, activate, delta-update (after S4-01), roll back, back up and restore with the real 290/350 releases; serving after restore equals serving before destruction on the compared surfaces.
- FULL-CORPUS (on the offline host, if S4-03 completes and the host has the space): the same with the full release; this is the evidence FG-REAL-RESTORE-TEST needs. **The gate is closed only by the owner** on review of that evidence, and has production meaning only if the host is the OG-1 target.

**Resource budget.** The owner's offline host (not the shared build host). Disk: the measured preflight decides; no fixed allocation (D5, WD-6). On the shared host only CI-equivalent rehearsals under Budget B.

**Risks.** Host not available or not the target hardware (OG-1, OG-8); Windows 11 Home vs Server differences in local policy and service tooling (plan B07 risk; the dev host is Windows 11 Home, CI is Windows Server 2025); media transfer errors (mitigation: sha256 verification on every copy); power-loss drills can damage the host's other data (mitigation: dedicated host or volume, consent required).

**Authorisation.** Runbook, rehearsal on CI and on the shared host, and host runs with test data are authorised development work. **Owner decisions of 2026-12-05:** isolated offline install and restore tests only, with development keys and test data (OD-S4-06, OD-S4-08 (a)); no destructive or physical power-loss tests on the development host (OD-S4-07 (b)). Results on the development host are labelled non-target; production approval needs target-host evidence (decision 13). Closing FG-REAL-RESTORE-TEST is the owner's.

**Size:** M (plus host time).

---

### S4-06 Evidence for the production-trust, model-compatibility and calibration gates (B04, B10)

**Objective.** Prepare complete evidence packs for the owner to decide OD-C16-UNCALIBRATED-PRODUCTION, FG-CALIBRATED-SAMPLES (OG-5), and FG-MODEL-TRUST-PURPOSE (OG-2), and close the model-compatibility gaps found in Stage 3. **Stage 4 closes none of these gates.**

**Inputs and dependencies.** CAL (proposals and limits), B04 §2 rule 4 and §6, S3B §3, S3E int8 findings, INT §6.3 (query-model configuration not checked against the pack); S4-03 full release; S4-04 timings; S4-05 host for target-hardware repeats.

**Tasks.**
1. **Calibration repeat at full scale** with `app/b1/bench/C16Calibration` and the production verifiers: inclusion and conditional detection on seeded faults at the full population, more instances per corruption type than CAL's 8 (CAL §3 item 3: one host, 8 instances, one 290-document sample), clean-run false-reject counts, costs per sample size. Repeat on the offline host (S4-05) for the target-hardware view. Output: `app/b1/evidence/c16_s4/CALIBRATION_STUDY_FULL.md`, proposals only.
2. **GRAPH:** report full re-derivation cost against the sampled check at full scale (input to OD-S4-09).
3. **Model compatibility (fail-closed tightening, development work; owner direction 2026-12-05):** prepare the additive **pooling extension** for independent review (BGE-M3 adoption is not a prerequisite for release completion); verify vector packs against the release as shipped; enforce current exclusions at every serving boundary; refuse model releases that contain incompatible model-keyed packs. In detail: under activation, refuse at start-up when the configured query `Pooling`, prefixes or `PassageContext` differ from the verified pack's params sidecar (`accelerators/vectors/<model sha>.params.json`: B04 §6); today `Pooling` comes from configuration and `PassageContext` is neither applied nor refused under activation (INT §6.3). Add tests.
4. **Runtime pinning:** record and verify the ONNX Runtime build on central and site sides for every pack (CAL §1 "S3-E findings"); refuse a pack built with a different runtime than the site's when the model has no calibration for that pair.
5. **Production trust preparation (documents only; ceremonies and trust changes deferred by OD-S4-12, 2026-12-05):** a model-purpose key ceremony procedure and trust-list update procedure for the owner (plan B10; SECURITY_AND_DEPLOYMENT_ARCHITECTURE §8.1 offline signing), with a test plan for the production-mode test that would close FG-MODEL-TRUST-PURPOSE after OG-2. No key is generated and no trust list is changed.
6. **Decision record templates** for OD-C16-UNCALIBRATED-PRODUCTION as B04 §2 requires: named checks, approving authority, scope (model, runtime, population size).
7. Keep `GATE_STATUS.json` OPEN for every gate; a gate moves only with an evidence reference at the required level, by owner action (file description).

**Acceptance criteria.**
- FIXTURE: refusal tests for mismatched pooling, prefix, passage context and runtime under activation; default mode unchanged; `C16S3bServingTests` still assert 0 passage embeds.
- REAL-SAMPLE / FULL-CORPUS: calibration report with measured values at each population, each value labelled; no contract value changed (`test_every_contract_sampled_check_stays_uncalibrated_and_production_never_runs_it` still passes).
- Production refuses throughout (`UNCALIBRATED_IN_PRODUCTION`, `MODEL_TRUST_PURPOSE_NOT_AUTHORISED`).

**Resource budget.** Budget A on the shared host; calibration costs measured in CAL §2 (lexical about 0.17 s per sampled document; spot re-embed 67 ms per passage at 6 threads). Fault-injection runs at full scale need Budget W.

**Risks.** Calibration on a host that is not the target (mitigation: repeat on the S4-05 host); int8 models remain uncalibrated (CAL: no value proposed); owner decision latency.

**Authorisation.** Tasks 1–6 are authorised development and evidence work. **Owner decisions of 2026-12-05:** production approval requires calibration evidence at full scale and on the target host (OD-C16-UNCALIBRATED-PRODUCTION / OG-5 (b)); GRAPH keeps full re-derivation (OD-S4-09 (a)); key ceremonies and trust changes deferred (OD-S4-12 (a)). Nothing here approves production.

**Size:** M.

---

### S4-07 Independent retrieval evaluation, including the blind holdout

**Objective.** Obtain independent evidence on retrieval quality for the shipped configuration and the S3-E candidate, without the development team touching the oracle or the holdout.

**Inputs and dependencies.** `app/b1/hybrid/HOLDOUT_PROCEDURE.md` (independent evaluator only; holdout under custody); `app/b1/hybrid/run_holdout.py`; S3E §4 recommendation and its preconditions (a)–(d); the golden 50-question set (CLAUDE.md), coverage report `reports/golden_coverage.md` not yet present.

**Rules (binding).**
- The development team never reads, runs or stores the holdout, and never edits `run_retrieval_oracle.py`, the oracle fixtures or the holdout fixture (plan §5.6; HOLDOUT_PROCEDURE "Rules").
- Configurations are declared and committed **before** the holdout run; nothing is tuned after seeing results (HOLDOUT_PROCEDURE).
- S3E's oracle results are not independent evidence (S3E §1, §5); only the holdout can confirm them.

**Tasks.**
1. **Declare configurations** (committed before the run): H-L (lexical + heading boost, the default product configuration), H-E5S (hybrid e5-small, floor 0.8579), and the S3-E candidate bge-m3 int8 + `gate_rank` K=10 + D2 gate rule (S3E §4 item 3), with every non-default value listed.
2. **Mode note for the evaluator.** The documented procedure runs in default mode with `Mimamsa__Hybrid__CacheDir` (site-side embedding of the holdout fixture's passages). Under activation that configuration is refused (`SITE_EMBEDDING_REFUSED`: S3B §1a). The holdout run therefore measures retrieval quality in default mode; it does not exercise the activation path. If the owner wants the holdout run under activation with centrally built packs, a procedure addendum is needed **before** the run (OD-S4-13).
3. Meet S3E's preconditions before any adoption decision: (b) gate recomputed over the full real sample, not the 500-passage stride; (c) vectors produced centrally into a VECTOR_PACK, one text per call, ONNX Runtime pinned on both sides (at 0.93 s per passage under load, 37,558 passages took an estimated 10 h; S3E §4); (d) latency and memory re-measured on a quiet host. Precondition (a) is the holdout run itself.
4. Hand the evaluator a commit, the declarations and a disposable environment; the evaluator writes `HOLDOUT_RESULTS.json` per configuration and the commit.
5. Golden-set coverage: produce `reports/golden_coverage.md` **read-only** from the built population (S4-03 task 9): which cited sources are present; never edited to pass (plan §5.6).

**Acceptance criteria.**
- The evaluator's report names the holdout sha256, the oracle blob checked against HEAD, the commit and every configuration; the development team has no access record.
- Oracle unchanged: 10/14 hybrid off and 12/14 hybrid on at the evaluated commit (INT §4).
- Level: retrieval results are labelled with the site they were measured on (SYN holdout site is FIXTURE-like synthetic data; golden coverage is FULL-CORPUS only if computed on the S4-03 population).

**Resource budget.** The evaluator's own environment, or the shared host under Budget B with a disposable database. Central bge-m3 packs need Budget W (task 3c).

**Risks.** Leakage of holdout content into development (mitigation: custody; nothing committed by the evaluator except results); the bge-m3 RET-07 pass is a knife-edge at rank 10 with int8 drift (S3E §3 item 3); bge-m3 int8 is a third-party (Xenova) conversion (S3E §4).

**Authorisation.** Declarations, the read-only coverage report and preconditions (b)–(d) are authorised development work. The holdout run is the independent evaluator's. **Owner decisions of 2026-12-05:** the holdout procedure is preserved, no addendum (OD-S4-13 (a)); H-L, H-E5S and BGE-M3 (experimental only, adoption not approved) go to the holdout (OD-S4-14 (b)). Any later adoption of hybrid stays a separate decision (S3E keeps hybrid off by default).

**Size:** S (development side).

---

### S4-08 Carried-forward hardening (B06, B07, B08)

**Objective.** Close the Stage 3 gaps that block a credible offline deployment rehearsal, without changing defaults or gates.

| # | Gap | Source | Task | Acceptance (level) |
| --- | --- | --- | --- | --- |
| H1 | Web process connects as database owner; app runs DDL at start-up | S3C §7; INT §6.5 | Move DDL to the installer's `db-setup`; web connects as `<p>web`; start-up refuses if it holds owner rights in activation mode | FIXTURE: probe matrix proves the web role cannot CREATE or DROP; journeys green |
| H2 | Prune leaves `kr_<n>` schemas and released `graph_*` rows | S3C §7; S3D §8.5 | Done in S4-04 task 5 | FIXTURE (S4-04) |
| H3 | Activation-time preflight measures only the site-root volume | S3C §7; INT §6.6 | Per-volume measurement as `InstallPreflight` already does | FIXTURE: filled-VHDX test on a store-root volume refuses |
| H4 | Site-derived directories not separately relocatable | S3C §1, §7 | Make the B06/B01 fixed directories configurable roots (WD-6) | FIXTURE: install with separated roots; journey green |
| H5 | Hard links not detected by path checks | S3C §7; INT §6.6 | Detect link count > 1 on release trees and backup entries (`PathSafety`) | FIXTURE: hard-linked file refused |
| H6 | Admin overview `quarantine` entries not filtered | S3D §8.6 | Filter by the boundary | FIXTURE |
| H7 | Legacy `public` site tables included in backups during the I-3 window | S3C §7 | Document and test; no deletion (SG-2, OG-3) | FIXTURE |
| H8 | Windows host-only contract test failures (path hazard, symlink, case collision) | INT §4; CP1 §5 | Mark as host-capability skips with a reason, never deleted; they run on CI | FIXTURE |
| H9 | `devbundle` sorts `Path` objects for SHA256SUMS | CP1 §7.11 | Report only (not on the CP-1/C16 path); no change unless a v1 path needs it | none |

**Resource budget.** Budget B. **Authorisation.** Authorised development work; none changes a gate, default, oracle or trust. Running anything on the operational localhost database stays OG-3.

**Size:** M.

---

### S4-09 Stage 4 integration and evidence pack

**Objective.** Integrate the S4 streams the way Stage 3 was integrated (INT §1–§3), with an evidence pack for independent review.

**Tasks.** Merge order by dependency (§3); cross-stream invariant checks (SG no site embedding, mark-not-drop under streaming and delta, boundary on every surface after delta and restore, journal rollback, DOWNGRADE_OR_REPLAY, oracle unchanged); report at `app/b1/evidence/c16_s4_integration/INTEGRATION_REPORT.md` with every result labelled by level; `GATE_STATUS.json` unchanged unless the owner closes a gate.

**Acceptance criteria.** All existing suites green on CI Linux and Windows; oracle 10/14 off and 12/14 on, line-identical; restore journey and CP-1 slice green; the evidence pack lists every claim with its level and evidence path.

**Authorisation.** Authorised. No merge into any existing branch without the owner's instruction.

**Size:** S.

---

## 3. Dependency graph, sequencing and parallelism

```
                       ┌──────────────► S4-01 DELTA at site ─────────────┐
                       │                                                 ├─► S4-03 progressive deltas
Stage 3 integration ───┼──► S4-02 record streaming ──► S4-03 full build ─┤        (later revisions,
 (ba9d0e75)            │        (hard prerequisite)    (dry run first;   │         Codex handover
                       │                                OD-S4-01/02/03)  │         after C16 closure)
                       │                                       │         │
                       ├──► S4-04 synthetic/real-sample ──► S4-04 full-scale measurement
                       │                                       │
                       ├──► S4-08 hardening ──► S4-05 offline host (FIXTURE, then REAL-SAMPLE,
                       │                          then FULL-CORPUS release from S4-03)  [OG-8]
                       │                                       │
                       ├──► S4-06 tightening (model params) ─► S4-06 calibration repeat (needs S4-03,
                       │                                          S4-04; target host from S4-05)
                       │
                       └──► S4-07 declarations ─► independent holdout run (evaluator; parallel to all)

All ──► S4-09 integration and evidence pack ──► owner decisions on gates (§4)
```

**Can start immediately, in parallel:** S4-01 (fixture and real-sample parts), S4-02, S4-04 (instrumentation, synthetic and real-sample), S4-06 tasks 3–6, S4-07 tasks 1, 2 and 4, S4-08, the S4-03 spec preparation and dry run, the S4-05 runbook and CI rehearsal.

**Gated:**
- S4-03 full run: after S4-02 and the owner's answers to OD-S4-01, OD-S4-02 and OD-S4-03, and after the owner has seen the dry-run counts.
- S4-04 and S4-06 full-scale parts: after S4-03.
- S4-05 on the offline host: after OD-S4-06 (host provided); power-loss drill after OD-S4-07.
- S4-03 progressive deltas: after S4-01.
- The holdout run: after OD-S4-14 (and OD-S4-13 if an activation-mode run is wanted).

**Shared-host scheduling (SG-6).** At most one heavy job (S4-03 build, S4-04 full measurement, S4-06 full calibration, central bge-m3 pack) runs at a time, inside Budget W or under Budget A, and none overlaps Codex OCR where avoidable. Test suites run under Budget B.

---

## 4. Owner decision register

Each entry: the question, options, the plan's recommendation, and what it blocks. The **Owner decision** column records the owner's direction of **2026-12-05**, mapped exactly as given (§4.1 lists the source wording). Where it differs from the recommendation, the affected work item has been updated and the difference is marked **(differs)**. These directions authorise development work only: they are **not** production approval, full-corpus acceptance, contract acceptance or merge permission.

| ID | Question | Options | Recommendation | Owner decision (2026-12-05) | Blocks |
| --- | --- | --- | --- | --- | --- |
| **OD-S4-01** (SG-6) | When, and with what CPU share, may the full-corpus build run on the shared host? | (a) only under the current 2-of-12-CPU cap, whenever it can progress; (b) a scheduled window with Codex OCR not running, up to half the CPUs and memory (the B02 shared-host maximum); (c) a dedicated machine | **(b)**: a fixed window agreed with Codex's schedule, capped at B02's shared-host maximum; resumable S1 makes interruptions safe | **(b), decided.** The existing shared development host, in a scheduled, bounded build window; not alongside intensive Codex processing; within the existing resource ceilings (Budget A/W, B02 §4 half-CPU maximum) | S4-03 full run, S4-04/S4-06 full-scale runs |
| **OD-S4-02** (part of OG-4, WD-8) | Which pinned canonical revision and population does the Stage 4 MKR-1 candidate cover? | (a) all independently established v1-eligible copies at a new pinned canonical revision, C16 eligible population expected to be zero; (b) as (a) plus Codex items with eligible 2.1 admissions if a strict exchange is preserved on HF before the build; (c) wait for the Codex handover | **(a) now**, with Codex items arriving later as a DELTA after the handover (WD-9); the owner names the revision after seeing the dry-run counts | **(a), decided.** The first full candidate release is built from independently eligible canonical documents at a pinned revision. Dry-run population counts are presented **before** the revision is fixed (S4-03 task 1; `app/b1/evidence/c16_s4_corpus/DRY_RUN_POPULATION.md`). The remaining Codex corpus is added separately after the handover. **Revision pinned by the owner on 2026-12-05 ("Pin f8a46dfa"): `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9`**, scope: the first full candidate release from independently eligible canonical documents (4,314 by the dry run); recorded in `app/kbuild/specs/real-full-f8a46dfa.pin.json`, the spec `real-full-f8a46dfa.spec.json` and its fetch plan (`config_sha256` `d4b30c9c…6a10`). **The pin is not build authorisation:** the build waits for a scheduled bounded window and for the disk blocker (about 24–26 GB needed, about 8 GB free on E:). ~~Undecided: the 18 additions-only documents and the page-marker question~~ **Resolved 2026-12-05 (§4.2):** additions-only documents excluded from MKR-1; marker reconstruction permitted (OD-S4-03); disk blocker superseded subject to a measured preflight | S4-03 |
| **OD-S4-03** | What may the central build do for canonical v1-path items that lack a usable text derivative? | (a) nothing: carry them as not served and accounted; (b) re-derive `[[page N]]` markers from existing text only (no OCR); (c) central OCR for items no producer has processed | **(b)**, with (a) for anything still lacking text. No OCR in Stage 4, so no Codex work is repeated | **No reprocessing, decided:** do not repeat OCR or any completed corpus processing. Applied as **(a)** for items lacking usable text or needing OCR. Existing derivatives are verified and used as they are. **(differs, conservatively):** S3's pinned page-marker re-derivation is not used to recover items; any item that would need it is counted in the dry run and carried as not served until the owner confirms that marker re-derivation of existing text is not "reprocessing". **Superseded 2026-12-05 (Cycle 16 completion direction, §4.2 item C2): (b) permitted** — deterministic `[[page N]]` marker reconstruction from existing verified text only (pinned `mimamsa_kbuild.page_rederive`); no fresh OCR. The 9 `NO_USABLE_TEXT` items have no text derivative at all, so reconstruction cannot recover them and they stay excluded and accounted | S4-03 coverage |
| **OD-S4-04** | If full marker revalidation (file re-hash plus database re-digest) proves material at full scale, may it become incremental (re-hash only files whose file ID, size or USN record changed)? | (a) no: keep full re-validation, use parallel and chunked digests only; (b) yes, with protected ACLs on bound files | **(a)**. Option (b) weakens the guarantee to "unchanged according to the file system" (S3A §4) | **(a), decided.** Keep full cryptographic integrity verification. S4-04 option (c) is not authorised | S4-04 option (c) |
| **OD-S4-05** (O3) | If per-release `kr_<n>` schemas prove too costly in disk or restore time, may the design move away from them? | (a) keep O3 with pruning tied to retention; (b) revisit after B09 measurements | **(a)**; revisit only with the S4-04 numbers | **(a), decided.** Keep the existing per-release database architecture | S4-04 follow-up |
| **OD-S4-06** (OG-8, OG-1) | Which actual offline Windows host, edition and schedule are provided for the real install and restore test? | (a) a dedicated spare machine or clean volume with test data only; (b) the eventual target hardware; (c) defer | **(b) if available, otherwise (a)**; results on (a) are labelled non-target (OG-1) | **Decided (differs):** isolated offline install and restore tests only, with test data and development keys; no destructive tests on the development host. Results are labelled non-target; target-host evidence (decision 13) and FG-REAL-RESTORE-TEST stay open | S4-05, FG-REAL-RESTORE-TEST |
| **OD-S4-07** (OG-8) | Is a power-loss drill authorised on that host? | (a) yes, test data only, on that host only; (b) no, process kills only | **(a)** on a dedicated host; otherwise (b), with the report stating which crash classes were exercised | **(b), decided (differs):** no physical power-loss test on the development host. Process kills inside isolated test sites only; the report states the crash classes exercised | Host-level FG-JOURNAL-DURABILITY |
| **OD-S4-08** (OG-3, WD-10) | How are backup media and keys handled in the Stage 4 drill? | (a) test keys and test data on removable media, destroyed afterwards; (b) operational custody now | **(a)**; operational custody stays OG-3 | **(a), decided.** Development keys and test data only | S4-05 backup drills |
| **OD-C16-UNCALIBRATED-PRODUCTION** and **OG-5** (FG-CALIBRATED-SAMPLES) | May production use the sampled checks with the proposed values (S = 460 documents for postings and rebuild parity, 32 queries, tolerance 1e-5 for e5-small fp32 on C# ORT 1.31.1), and who approves? | (a) accept now on the 290-document study; (b) accept after the full-scale and target-host repeat (S4-06); (c) keep refusing | **(b)**, as CAL §3 item 3 advises; the decision must record the named checks, approving authority and scope (B04 §2) | **(b) as a precondition, decided:** production approval requires calibration evidence at full scale **and** on the target host. Nothing is approved now; production keeps refusing (`UNCALIBRATED_IN_PRODUCTION`) | Any production activation |
| **OD-S4-09** | At full scale, may GRAPH rely on the sampled rebuild-parity check instead of the loader's full re-derivation? | (a) keep full re-derivation; (b) sampled only | **(a)** unless S4-04 shows the full pass is material (CAL §3 item 1) | **(a) keep full, decided.** Full graph re-derivation stays, whatever S4-04 measures; S4-04 reports its cost only | Production GRAPH verification cost |
| **OD-S4-10** | Does the Stage 4 knowledge release ship a VECTOR_PACK? | (a) lexical-only knowledge release, vectors in a separate development intelligence release (as S3B); (b) include a VECTOR_PACK built centrally for e5-small | **(a)** for the first full build; (b) only after the central pack cost is measured inside Budget W | **(a) lexical-only, decided.** Intelligence releases are prepared separately | S4-03 spec |
| **OD-S4-11** (OG-7) | Are signed MKR-1 bundles and build records preserved on the private HF dataset? | (a) no upload; local and offline media only; (b) upload build records only; (c) upload records and signed bundles under ADR-0004, non-destructive, re-download verified | **(c)** once a bundle is signed, because it makes builds traceable; until decided, nothing is uploaded | **No upload until explicitly authorised, decided (differs from the recommendation (c)):** (a) applies now; any HF upload needs a separate explicit owner authorisation | Retention of S4-03 artefacts |
| **OD-S4-12** (OG-2, FG-MODEL-TRUST-PURPOSE) | Should the `model` signing key ceremony and trust-list update happen in Stage 4? | (a) keep deferred (WD-12), development path only; (b) hold the ceremony now | **(a)**; S4-06 prepares the procedure only | **Deferred, decided:** production key ceremonies and production trust changes are deferred | Production intelligence releases |
| **OD-S4-13** | Should the holdout also be run under activation with centrally built vector packs? | (a) no: default-mode run per the current procedure; (b) yes, with a procedure addendum committed before the run, written by the evaluator | **(a)** for this cycle; the activation path is covered by FIXTURE serving tests | **(a), decided:** the independent holdout procedure is preserved as written; no addendum | S4-07 scope |
| **OD-S4-14** | Which configurations go to the independent holdout run? | (a) H-L and H-E5S only; (b) plus the S3-E candidate bge-m3 int8 + `gate_rank` K=10 | **(b)**, declared before the run; adoption is a separate later decision after S3E preconditions (b)–(d) | **(b), decided, BGE-M3 experimental only:** BGE-M3 is included as an experimental configuration; its adoption is **not** approved and is not a prerequisite for release completion | S4-07 |
| **OD-S4-15** (CG-1) | Which concurrency levels define realistic load for the full-corpus HTTP test? | owner-supplied levels; the C16 evaluator used 10 concurrent readers | Proposal: 1, 10 and 25 concurrent readers, to be confirmed against expected user numbers | **Decided:** the initial development load-test profile is **1, 10 and 25** concurrent users | B09 CG-1 (prepared in Stage 4) |
| **OG-6** | Independent review and acceptance of contract 2.1, including the flagged additive items: B04 §6 item 11, B06 PREPARE, the S3-C `C16_LOCALLY_EXCLUDED_AT_SERVING` clarification, and the proposed `base_manifest_sha256` definition and fetch-plan field (S3A §7.1) | (a) review before the full build is signed; (b) after | **(a)** | **Decided:** contract 2.1 additions go to independent review before final acceptance. This includes the new item 12 (producer re-projection and supplementary register, `interfaces/C21_PRODUCER_REPROJECTION_SUPPLEMENT.md`) | FG-RECEIPTS on real producer data; S4-01 contract precision |
| **OD-C16-B01-CLS-01** (B01 classification report §5) | How is the R6 producer's classification incompatibility resolved? | (1) producer emits `classify_path`; (2) additive 2.1 rule versions | none in the plan | **Decided:** adopt **producer re-projection using the pinned adapter**, consumer-controlled in kbuild (`mimamsa_kbuild/reprojection.py`). The producer's richer classifications are kept separately as a non-admitted, reference-only supplementary register; strict admission validation (`classification_issues`) is not bypassed or changed (`app/b1/evidence/c16_s4_corpus/CLS_REPROJECTION.md`) | Importing real producer exchanges |

### 4.1 Owner decisions of 2026-12-05, as given, and where they apply

| # | Owner direction | Register entry | Work items updated |
| --- | --- | --- | --- |
| 1 | Build host: the existing shared development host, with a scheduled, bounded build window; avoid running alongside intensive Codex processing; keep to the existing resource ceilings | OD-S4-01 (b) | S4-03 |
| 2 | First release scope: the first full candidate release is built from independently eligible canonical documents at a pinned revision; dry-run population counts are presented before that revision is fixed; the remaining Codex corpus is added separately after handover | OD-S4-02 (a) | S4-03 task 1 |
| 2a | **Pin f8a46dfa** (owner, 2026-12-05, after the dry-run counts): revision `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` for the first full candidate release from independently eligible canonical documents. Not authorisation to start the build (scheduled bounded window and disk blocker first: about 8 GB free on E: against about 24–26 GB needed). **Updated by §4.2:** disk blocker superseded (35.1 GiB (37.7 GB) measured free on E: on 2026-12-05; owner figure about 36.4 GB); the 18 additions-only documents are excluded from MKR-1; page-marker reconstruction is permitted (OD-S4-03) | OD-S4-02 | S4-03 tasks 2–3 (spec and fetch plan `app/kbuild/specs/real-full-f8a46dfa.*`) |
| 3 | No reprocessing: do not repeat OCR or any completed corpus processing | OD-S4-03 | S4-03 |
| 4 | Verification: keep full cryptographic integrity verification and full graph re-derivation | OD-S4-04 (a), OD-S4-09 (a) | S4-04 tasks 4 and 6 |
| 5 | Database layout: keep the existing per-release database architecture | OD-S4-05 (a) | S4-04 task 5 |
| 6 | Install and restore tests: isolated offline install and restore tests only; no destructive or physical power-loss tests on the development host | OD-S4-06, OD-S4-07 (b) | S4-05 |
| 7 | Keys and data: development keys and test data only | OD-S4-08 (a) | S4-05 |
| 8 | First knowledge release: lexical-only; intelligence releases are prepared separately | OD-S4-10 (a) | S4-03 task 2 |
| 9 | Hugging Face: no new uploads without explicit authorisation | OD-S4-11 | S4-03 |
| 10 | Production trust: production key ceremonies and production trust changes are deferred | OD-S4-12 (a) | S4-06 task 5 |
| 11 | Holdout: preserve the independent holdout procedure; include BGE-M3 as an experimental configuration, without approving its adoption | OD-S4-13 (a), OD-S4-14 (b) | S4-07 |
| 12 | Load testing: the initial development load-test profile is 1, 10 and 25 concurrent users | OD-S4-15 | B09 CG-1 preparation |
| 13 | Production approval requires calibration evidence at full scale and on the target host | OD-C16-UNCALIBRATED-PRODUCTION / OG-5 (b) | S4-06 task 1 |
| 14 | Contract 2.1: additions go to independent review before final acceptance | OG-6 | S4-01 task 1; item 12 |
| – | OD-C16-B01-CLS-01: adopt producer re-projection using the pinned adapter; keep the richer producer classifications separately, without bypassing strict admission validation | OD-C16-B01-CLS-01 | S4-03 (C16 path) |
| – | Pooling: prepare the additive pooling extension for independent review; BGE-M3 adoption is not a prerequisite for release completion | – | S4-06 task 3 |
| – | Vector packs: verify them against the release as shipped; enforce current exclusions at every serving boundary; refuse model releases that contain incompatible model-keyed packs | – | S4-06 tasks 3–4 |
| – | Codex handover: a separate later activity | – | S4-03 task 7 |

### 4.2 Owner direction of 2026-12-05 (Cycle 16 completion, full-corpus commissioning)

Recorded from the owner's Cycle 16 completion brief. It confirms OD-S4-01, -02, -04 … -15, OG-5 and OG-6 as entered above and changes or adds the following.

| # | Owner direction | Register effect |
| --- | --- | --- |
| C1 | Integrate #98, #99 and #100 on a dedicated Stage 4 integration branch based on the consolidated baseline (`claude/c16-stage4` = `fa69e18b`); publish S4 evidence in the repository; green CI on Windows and Linux | Branch `claude/c16-s4-integration`; evidence `app/b1/evidence/c16_s4_integration/` |
| C2 | Permit deterministic page-marker reconstruction from existing verified text; no fresh OCR | OD-S4-03 → (b) |
| C3 | MKR-1 population: pinned revision `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9`; 4,345 canonical, **4,314 selected** (4,247 judgments, 67 other), 85,314 expected physical pages (dry-run figures, to be reconciled against byte-level verification). Exclude the 18 additions-only documents, restricted documents, items without usable text; retain printed-access-marking holds; exclude the Cycle 15 v7 candidate population from serving, the additional Cycle 14 preservation corpus and the Cycle 16 local R6 collection. Do not enlarge the fetch population | OD-S4-02 population fixed; additions-only question closed (excluded) |
| C4 | Disk: E: has about 36.4 GB free (owner figure); measured 35.1 GiB (37.7 GB) free at 2026-12-05. Estimate about 24.4–26 GB for fetch cache and two reproducibility build trees | Disk blocker superseded **subject to a measured preflight**; floors unchanged (10 GiB fetch-cache floor, 5 GiB build floor) |
| C5 | Build authorised once (1) Stage 4 integration CI is green, (2) a measured disk preflight passes, (3) the build window and resource budget are recorded, (4) intensive competing processing is suspended. Up to half the available CPU and memory; hard limits retained; sequential reproducibility builds with verified, bounded cleanup preferred; cache relocation only after measuring the destination | OD-S4-01 window conditions |
| C6 | No new Hugging Face uploads; development keys only; no production activation, merge, AUTH-LEDGER change, legal promotion or trust change | OD-S4-08, -11, -12 confirmed |

These directions authorise development execution only. They do not close production, legal, trust or acceptance gates.

**What these decisions are not.** They are not production approval, full-corpus acceptance, contract 2.1 acceptance, acceptance of any gate, or permission to merge any branch. Every FG gate in `app/kbuild/config/GATE_STATUS.json` stays OPEN.

---

## 5. Carried-forward limitations from Stage 3

| # | Limitation | Source | Addressed by |
| --- | --- | --- | --- |
| L1 | B01 does not apply deltas; S9 proves a delta by reconstructing the full state | S3A §7.2; INT §6.1 | S4-01 |
| L2 | Parsed records held in memory at import and build | S3A §3, §7.3; INT §6.2 | S4-02 |
| L3 | Streaming import is slower than the old one (more reads) | S3A §3 | S4-02 measurement |
| L4 | Full-corpus runs need a scheduled window; under the 16.66% cap builds pause while Codex runs | S3A §7.4 | OD-S4-01 |
| L5 | No S3A measurement used PostgreSQL; the database re-digest is unmeasured | S3A §3–§4 | S4-04 |
| L6 | 2.1 needs: fetch-plan spec field, `base_manifest_sha256` definition, integrity-register format, composite generation (producer's) | S3A §7.1 | S4-01 task 1; OG-6 |
| L7 | v7 is reference only, never admitted or served | S3A §7.5 | unchanged |
| L8 | Calibration is proposals only: one host, 8 instances, one 290-document sample; no value for int8 models or other runtimes | CAL §1, §3 | S4-06 |
| L9 | SAMPLED_QUERY_PARITY is weak against single-passage corruption; sampled checks bound systematic corruption only | CAL §1; S3B closure register | unchanged; documented in decision record |
| L10 | Production builds its own lexical index (no production adoption value) while OD-C16-UNCALIBRATED-PRODUCTION is open | B04 §6; S3B closure register S3B-03 | Owner decision |
| L11 | A real-corpus FULL knowledge release with a VECTOR_PACK through S6/S7 was not built; vectors ship in the intelligence release | S3B §3; closure register | OD-S4-10 |
| L12 | Query `Pooling` comes from configuration and is not checked against the pack; `PassageContext` is neither applied nor refused under activation | INT §6.3 | S4-06 task 3 |
| L13 | Install, backup and restore are FIXTURE-level on CI runners (Windows Server 2025), not on the owner's host | S3C header, §7 | S4-05 |
| L14 | Web connects as database owner | S3C §7; INT §6.5 | S4-08 H1 |
| L15 | Backups include legacy `public` site tables during the I-3 window | S3C §7 | S4-08 H7 |
| L16 | Prune keeps `kr_<n>` schemas and released `graph_*` rows | S3C §7; S3D §8.5 | S4-04 task 5 |
| L17 | Activation-time preflight measures only the site-root volume; site-derived directories not relocatable; hard links not detected | S3C §7; INT §6.6 | S4-08 H3–H5 |
| L18 | Swap memory measured at fixture scale only; real-corpus resident cost and PREPARE peak unmeasured | S3D §1, §8.4 | S4-04, S4-05 |
| L19 | Switching window 503s dominated by fsyncs on a busy host; real-host measurement outstanding | S3D §8.3 | S4-04 task 3; S4-05 |
| L20 | Studio routes re-check the touched set, not the body; admin overview quarantine entries unfiltered; Range delivery drains at most one slice plus transport queue after an acceptance | S3D §8.6–§8.7 | S4-08 H6; the rest are by design |
| L21 | The speller orders visible candidates by index-wide frequency | S3D §8.1; INT §6.6 | accepted residual |
| L22 | Hybrid off by default; oracle results for S3-E are not independent; RET-10 not reached; RET-07 passes at exactly rank 10 | S3E §1, §3, §5 | S4-07 |
| L23 | int8 embedders are batch- and runtime-dependent; bge-m3 int8 is a third-party conversion | S3E §2.3, §4; CAL §1 | S4-06 task 4; OD-S4-14 |
| L24 | Load-dependent test flakes seen locally (TextStore corrupt-reopen, PersistentIndex rebuild) | CP1 §7.8; S3D §7 | S4-09 monitoring |
| L25 | Windows host-only contract test failures (9 at integration) | INT §4 | S4-08 H8 |
| L26 | `devbundle` sorts `Path` objects for SHA256SUMS (not on the C16 path) | CP1 §7.11 | S4-08 H9 (report only) |
| L27 | Golden-set coverage report does not exist yet | plan §5.6; `reports/` listing | S4-07 task 5 |
| L28 | Every FG gate is OPEN | `app/kbuild/config/GATE_STATUS.json` | Owner, on evidence |

---

## 6. What Stage 4 will not do

- No production activation; production mode keeps refusing development keys, uncalibrated checks and intelligence releases.
- No trust-key, trust-list, AUTH-LEDGER or legal-approval change; `publication_effect` and `legal_effect` stay NONE.
- No oracle, contract fixture or holdout access or edit by the development team.
- No OCR, and no repeat of any corpus processing Codex has done; no read of Codex's worktree, `E:\Judgements` or its evidence root.
- No HF write without an explicit owner authorisation (OD-S4-11, decided 2026-12-05).
- No migration on the operational localhost database or production (SG-2, OG-3).
- No gate closed by this plan or by any Stage 4 run; gates close only by owner action at the level their definition requires.
