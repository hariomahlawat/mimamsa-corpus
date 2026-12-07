# V3 Fable progress record

Branch `claude/mimamsa-v3-legal-reasoning-395718`. Research only. Start with `MORNING_REPORT.md`.

## Done (6 to 7 December 2026)

| Order | Work | Commit |
| --- | --- | --- |
| 1 | A1 golden source register, coverage baseline, section and version check | `59b89f41` |
| 2 | A1 correction after independent verification; source verification report; research survey | `7435b13f` |
| 3 | B pilot with deterministic demonstrator; C extraction trial scorer | `b41dc9e7` |
| 4 | Adversarial review applied to the pilot; trial results; validation methodology; ten-family plan and treatment scan; D graph and taxonomy design | `2b30bb0e` |
| 5 | A2 retrieval framework, developer queries, baseline; A3 protected evaluation design (package outside Git); E feedback framework; I recommendations; J engineering instructions; dossier; morning report | `42750bcd` |
| 6 | M Manual of Military Law: eight originals examined read-only (hashes 8 of 8); strategy; directive for Opus; demonstrations | `bd4b911f` |
| 7 | M refinements after owner review: access-marking evidence; knowledge model with evidence axes and duty basis; measured provision discovery and record selection (36 questions); arrest and custody knowledge pilot (55 candidates, deterministic checks, independent review, timeline); consolidated roadmap for Opus | `eae768dc` and the commit after it |
| 8 | R1: prototype corrections after owner acceptance. Exact rule and sub-rule boundaries excluding editorial notes; custody timeline reconciled with its assumptions and validated; modality rules in one file; engine default branch removed; sealed replay log; custody candidates sanitised (revision 3); second question set | `38838de7` |
| 9 | R2: hearing-of-charge and summary court-martial pilots (two independent extractors each, program merge, checks, blind review); seeded-error experiment; disclosure findings; scoped acquisition record; modality harmonised in the knowledge model | `ee3b21a5` |
| 10 | R3: retrieval experiments round 2 (two question sets, glossary, local model, five embedding models, hybrid, rerank, graph completion); roadmap revision 2; clean review of the 30 seeded candidates | this commit |

## Folder map

| Folder | Contents |
| --- | --- |
| `A1_coverage/` | Register (jsonl, citations.json, md), builder, coverage baseline, section check |
| `A2_retrieval/` | Framework, `dev_queries.json`, `bm25_baseline.py`, `BASELINE_BM25.json` |
| `A3_reasoning/` | Design of the protected evaluation. No items |
| `B_pilot/` | Spans, knowledge base, log, engine, tests, answers |
| `C_validation/` | Methodology, ten-family plan, trial results, adversarial review, scorers |
| `D_graph/` | Integration design, edge support test and result |
| `E_feedback/` | Offline feedback framework |
| `I_recommendations/` | Independent recommendations, research survey evidence |
| `J_instructions/` | Engineering instructions for Claude |
| `dossier/` | Research dossier, source verification report |
| `M_manual/` | Manual of Military Law: incorporation strategy, directive for Opus, structure profile, overlap with curated records and taxonomy, twelve unit-level demonstrations. Locators, counts and states only; no manual wording |
| `ROADMAP/` | The single prioritised engineering roadmap for Opus (supersedes the ordering in `J_instructions/` and the manual directive) |
| `tools/` | Read-only fetch and local materialisation helpers |

## To reproduce

```
python tools/fetch_text_readonly.py --rev f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9 --out <work> --pattern "data/text/*"
python -I B_pilot/resolve_spans.py --text-dir <work>/data/text --verify
python -I B_pilot/test_pilot.py
python -I B_pilot/run_pilot.py
python -I C_validation/treatment_scan.py --text-dir <work>/data/text
python -I A2_retrieval/bm25_baseline.py --text-dir <work>/data/text --queries A2_retrieval/dev_queries.json
```

The extraction trial outputs and the curated taxonomy files are local and not in Git; `score_trials.py` and `edge_support_test.py` need them.

## Next

Owner decisions outstanding (none blocks the research listed after them):

1. Source class for the nine acquired Supreme Court judgments, and instruction to engineering to ingest them.
2. Allow-listing of the Supreme Court hosts needed for four further judgments; the e-Gazette certificate problem; Regulations for the Army through the custodian.
3. History: leave the earlier custody statements in Git history (recommended) or approve a rewrite.
4. Legal Reviewer and protected evaluation custodian appointments (pending).
5. Manual access, redistribution and edition evidence (unchanged).

Research, in order:

1. Clean review pass and human adjudication sample for the open AI review flags (hearing of charge 30 + 30; summary court-martial 33).
2. Next stages by the same method: summary powers (sections 80 to 85); court of inquiry (rules 177 to 185); administrative discharge; limitation and jurisdiction. Widen each bundle to every held rule the stage touches.
3. Omission-detection experiment (delete candidates; ask what is missing by provision).
4. Retrieval: a third question set written by engineering or the owner; local model at 3B to 8B size; stage-conditioned completion against graph completion.
5. Family F02 (disability pension) through the ten-family method; read the acquired judgments.

## Not done

- Any legal review. Every candidate, flag and observation is a research candidate. AUTH-LEDGER is at v0.
- Adjudication of AI review flags by a person; corrections to flagged candidates (flags are attached, statements unchanged).
- Manual stages other than arrest and custody, hearing of charge and summary of evidence, and summary court-martial.
- Omission-detection experiment. Local models larger than 1.5B. Parsing of the manual's general index.
- Manual: no full read of all files, no page-image checks, edition authentication unchanged at NONE.
- Protected evaluation: not accessed. Reasoning quality on protected items is ungraded.
- Nine of ten judgment families.
- Ingestion of acquired judgments (engineering's work).
