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

1. Owner: appoint a legal adviser; relocate the protected package; decide first-edition scope.
2. Claude: Priority 1 items in `J_instructions/`.
3. Research: family F02 (disability pension) through steps 2 to 7 of the ten-family method; read the 12 held High Court judgments naming Parashotam Dass; obtain NC Isaac in full from the official source, with approval for the download.
4. Verify the 21 recalled judgments in the golden register against official sources.

5. Owner decisions on the manuals: access marking, text display, restricted register, edition evidence, Regulations edition (see `M_manual/OPUS_DIRECTIVE_MANUAL_INCORPORATION.md` section 12).
6. Army Rules rule-level statute records: the first dependency for the manual layer.

7. Experiments that decide the shape of search: a local model on question rewriting and on provision selection (roadmap S6, S8).
8. Next manual stages for candidate extraction: hearing of charge and summary of evidence; summary powers; court of inquiry; summary court-martial; administrative discharge; limitation and jurisdiction.

## Not done

- Manual knowledge candidates for any stage other than arrest and custody. Seeded-error test of the AI reviewer. Local-model retrieval experiments. Parsing of the manual's general index.

- Manual: no full read of all files, no page-image checks in this pass, no legal review; note counts are lower bounds.

- Nine of ten families.
- Provision, citation, treatment, negative and cross-instrument query classes in the retrieval set.
- A deterministic role segmenter.
- Any legal review.
