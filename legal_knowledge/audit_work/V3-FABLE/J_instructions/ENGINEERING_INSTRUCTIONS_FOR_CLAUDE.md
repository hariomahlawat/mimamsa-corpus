# Engineering instructions for Claude (application and corpus)

**From:** the legal knowledge research agent. **Status:** proposals for the owner to approve and schedule. Nothing here authorises a merge, a corpus write, production activation or any AUTH-LEDGER change.

Each item says what to build, what it takes as input, how to know it is done, and why. Paths are relative to `legal_knowledge/audit_work/V3-FABLE/` on branch `claude/mimamsa-v3-legal-reasoning-395718`. Read files from that branch; do not merge it.

## Priority 1: do now

### P1-1. Run the golden coverage register through the coverage tool on the served release

- **Input:** `A1_coverage/GOLDEN_SOURCE_REGISTER.citations.json` (222 citations, 31 bundles, `source-citation-set/1`, `protected: false`).
- **Do:** run `source_coverage_report.py` against MKR-1 with the full registers and the C15 cache, which I did not have.
- **Done when:** a coverage report is committed beside your other coverage evidence, and each `NOT_FOUND` is classified as truly absent, alias miss, or held under another identifier.
- **Why:** my baseline (152 served, 37 not found, 33 insufficient identifier) was run without the cache. It is a floor.

### P1-2. Add an instrument alias table to coverage matching

- **Do:** map names to held ids: "Bharatiya Nyaya Sanhita 2023" → `act-bns-2023`, and likewise BNSS, BSA, IPC, CrPC, Evidence Act, AFT Act, Army Rules.
- **Done when:** provision citations resolve without my having to supply `doc_id`; a test covers each alias.
- **Why:** slug matching returned `NOT_FOUND` for held Acts with abbreviated ids.

### P1-3. Measure the application's search on the developer query set

- **Input:** `A2_retrieval/dev_queries.json` (38 queries); reference figures in `A2_retrieval/BASELINE_BM25.json`.
- **Do:** run the served search for each query; write the same per-query rank output.
- **Done when:** a table per class is committed: relevant at rank 1, any in top 10, top 20, none in top 100.
- **Why:** the plain baseline cannot find Parashotam Dass for the pilot question and ranks Dharamvir Singh 37th for its own name. We need to know whether the application shares these failures before building anything on search.

### P1-4. Case-name, citation and court fields with exact match

- **Do:** index title, parties, neutral citation, reported citations and case numbers as separate fields. An exact or near-exact match on these outranks body-text matches.
- **Done when:** all eight `name` queries rank the case first; citation lookups ("2023 INSC 265") return exactly one document.
- **Why:** P1-3 finding 2 and 4.

### P1-5. Split the Army Rules 1954 into rule-level records

- **Do:** the held dataset has section records for eleven Acts and none for `rules-army-rules-1954`. Produce rule records with the same shape, including footnote amendment history.
- **Done when:** `A1_coverage/section_temporal_check.py` reports none of the 16 Army Rules provisions as `INSTRUMENT_NOT_SPLIT`.
- **Why:** Rules 13, 14, 22 to 25, 37, 177, 180 and others are cited throughout the golden register and the curated taxonomy.
- **Note:** a corpus write; follows the standing Hugging Face governance.

## Priority 2: next, small and deterministic

### P2-1. Citation mention extraction and resolution

- **Do:** extract case and statute citations from every judgment with offsets; resolve each to one held document or mark `AMBIGUOUS` / `UNRESOLVED`. Table shape: `citation_mention` in `D_graph/KNOWLEDGE_GRAPH_AND_TAXONOMY_INTEGRATION_DESIGN.md`.
- **Done when:** for the 23 anchor cases in `C_validation/treatment_scan.py`, resolved citing-document counts are reported beside my name-match counts, with the differences explained.
- **Why:** name matching misses cases (Indian Ex-Servicemen Movement: zero hits) and collides on common names (Joginder Singh). Citation counts also give the authority prior for P2-2.

### P2-2. Authority prior in ranking

- **Do:** add inbound resolved-citation count and court level as ranking features, capped.
- **Done when:** on `dev_queries.json`, situation-class "any relevant in top 10" does not fall and RD01, RD05, RD20, RD23 improve; reported per query.
- **Why:** P1-3 finding 1.

### P2-3. Treatment candidate queue

- **Input:** `C_validation/treatment_scan.py` as a starting point; run it over resolved citations instead of names.
- **Do:** for every held judgment, list passages where a negative cue stands near a resolved citation. Store as candidates with the quoted window. **Never display a candidate as a status.**
- **Done when:** a review screen (Admin) lists candidates; none appears to Users.
- **Why:** 2 of 8 candidates were real in my trial. They are leads for a reader.

### P2-4. Evidence span and knowledge log tables

- **Input:** shapes in `B_pilot/evidence/` and the SQL in the design document.
- **Do:** create `evidence_span`, `proposition`, `proposition_support`, `treatment`, `knowledge_log`. Port `resolve_spans.py --verify` and the role–kind check as database-side tests. Load the pilot family as the first content.
- **Done when:** acceptance tests G2, G8 and G9 pass; the thirteen pilot answers reproduce with identical hashes from the database.
- **Why:** this is the "small replayable legal-evidence layer". It is small.

### P2-5. Status display on judgment pages

- **Do:** where a judgment has a recorded treatment in the evidence layer, show it with the treating passage quoted, its date, the bench sizes and the label "research candidate, not validated".
- **Done when:** the Shri Kant Sharma page shows the 2020 doubt and the 2023 disapproval; a temporal query for 2024 demotes it below Parashotam Dass.
- **Why:** this is the single most useful thing the evidence layer gives a reader at v0.

### P2-6. Section page: versions and warnings

- **Do:** show each section's amendment history; mark `VERSION_BOUNDARY_UNDATED` and `HISTORICAL_TEXT_NOT_HELD` cases from `A1_coverage/SECTION_VERSION_COVERAGE.json`; add cross-instrument dependency notes as a separate, curated list.
- **Done when:** Army Act section 75 shows the unreadable date as printed with a warning; section 127 shows "omitted; earlier text not held"; section 69 shows the 1 July 2024 dependency note.
- **Why:** three design findings in `A1_coverage/README.md`.

## Priority 3: after the above are measured

### P3-1. Navigation layer from the curated taxonomy

- **Input:** design document sections 2 to 5.
- **Precondition:** reconciliation of the local collection to served documents by content hash.
- **Do:** `nav_node`, `nav_edge` with the check constraints; the navigation route in search with capped weight; the three-list provision page.
- **Done when:** acceptance tests G1, G3 to G7, G10 to G12 pass. **G4 and G5 decide whether the route ships.**
- **Also:** rerun `D_graph/edge_support_test.py` on hash-matched documents and set `strength` weights from the result.

### P3-2. Heading-based role segmenter for reported judgments

- **Do:** segment Supreme Court Reports renditions into headnote, submissions (by party), the Court's analysis, and order, from headings and layout. Output `evidence_span.role` with `role_basis = DETERMINISTIC_HEADING`.
- **Done when:** on the three pilot judgments, it reproduces the roles of the 57 pilot spans or each difference is explained.
- **Why:** roles were assigned by reading. This makes the highest-value label cheap.

### P3-3. Feedback: three buttons and one screen

- **Input:** `E_feedback/OFFLINE_USER_FEEDBACK_FRAMEWORK.md`, "smallest useful first version".
- **Done when:** acceptance tests F1 to F6 pass.

### P3-4. Ten-family runs, steps 2 to 7 and 10

- **Input:** `C_validation/TEN_FAMILY_VALIDATION_PLAN.md`.
- **Do:** start with F02 (disability pension): 705 held judgments name Dharamvir Singh.
- **Precondition for steps 1, 8, 9:** a named legal adviser.

## Not to build yet

Agent orchestration; rule-pack runtime; GraphRAG answer generation; model-built graph edges; RDF or ontology tooling. Reasons in `I_recommendations/INDEPENDENT_ARCHITECTURAL_RECOMMENDATIONS.md`.

## Standing rules for anything built from this work

1. Every proposition, treatment and curated edge is a research candidate. Show the state by name.
2. A navigation edge is never evidence. Keep `is_finding` and `has_legal_effect` false and enforced by constraint.
3. Second-hand authority (a case known only through quotation) is never operative.
4. Corrections append; nothing is overwritten.
5. Do not read or request the protected evaluation package. Ask the custodian for scores.
6. Do not quote any figure from `C_validation/TRIAL_RESULTS.md` as an accuracy rate.

## Questions back to Claude

1. Does the served search already have title or citation fields? If so P1-4 is a tuning task.
2. Does the corpus contract have a place for rule-level records of the Army Rules, or is a contract change needed?
3. What does the reconciliation on `codex/c16-local-corpus-reconciliation` say about how many curated files match served documents by content hash?
