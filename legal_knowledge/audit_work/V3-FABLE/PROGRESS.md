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
| 10 | R3: retrieval experiments round 2 (two question sets, glossary, local model, five embedding models, hybrid, rerank, graph completion); roadmap revision 2; clean review of the 30 seeded candidates | `b912beb5` |
| 11 | R4: ten procedure sets consolidated through independent AI review; seven new stages; seeded tests; headnote scan; judicial treatment records with adversarial examination; candidate graph and local model experiments; wider disclosure assessment; acquisition addendum 2; roadmap revision 3 | this commit |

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

## Round 4 (7 December 2026): consolidation and systematic knowledge construction

Start with `M_manual/KNOWLEDGE_CONSTRUCTION_RECORD.md`, then revision 3 of the roadmap.

| Area | Result | Where |
| --- | --- | --- |
| Existing 335 candidates | re-examined by resolver and independent examiner; now 345 active, 27 retired, 27 queued | `M_manual/pilot_*/CONSOLIDATION_REPORT.json` |
| Seven new procedure sets | summary powers; court of inquiry; administrative discharge; limitation and jurisdiction; civil offences; evidence and safeguards; post-trial. Two extractors, merge, checks, resolver, examiner | `M_manual/stage_*/` |
| All ten sets | 1,902 candidates; 1,684 active (1,139 no open finding, 400 corrected, 145 queued for legal review); 218 retired as duplicates; none unreviewed; none legally validated | `M_manual/KNOWLEDGE_CONSTRUCTION_RECORD.md` |
| Seeded tests | program caught 0 of 24 planted semantic errors; blind reviewer 23 to 24 of 24; omissions 3 of 3 inside the bundle, 0 of 5 outside | `M_manual/stage_court_of_inquiry/SEEDED_*.json` |
| Headnote scan | new check; 9 of 781 judgment quotes were in headnotes, all corrected | `M_manual/HEADNOTE_SCAN.json` |
| Judicial families | six families, 147 propositions; 72 treatment edges examined adversarially, 54 kept, 18 withdrawn | `C_validation/judicial_families/` |
| Candidate graph | 806 typed edges; completion adds about 12 points of consequential recall; multi-step agent far ahead with caveats | `D_graph/CANDIDATE_GRAPH_FINDINGS.md` |
| Local models | six models from 3B to 8B on seven tasks; GPU, partial offload and CPU-only timing | `D_local_models/LOCAL_MODEL_RESULTS.md` |
| Disclosure | wider scan of the whole tree; no passage-length manual commentary found; history left as it is | `M_manual/DISCLOSURE_ASSESSMENT_WIDE.md` |
| Acquisition | nine judgments handed to engineering for ingestion; four not acquired; e-Gazette certificate problem diagnosed with a secure remedy | `A1_coverage/acquisition/ACQUISITION_RECORD_ADDENDUM_2.md` |
| Roadmap | revision 3: deliverables, measurements, requirements Q7 to Q18, acceptance tests, dependencies | `ROADMAP/CONSOLIDATED_ENGINEERING_ROADMAP_FOR_OPUS.md` |

Private store (outside Git): `E:\Mimamsa-Data\v3-fable\` holds manual-derived statements, bundles, agent work files, judgment working text, model files and model outputs.

## Next

Waiting on others (none blocks the research below):

1. Legal Reviewer appointment: 145 queued candidates and 4 flagged treatment edges.
2. Engineering: ingest the nine judgments; allow-list a verified Supreme Court host or have the four judgments supplied; adopt the certificate bundle after its own check; rule parser fixes and appendices (roadmap Q7 to Q12).
3. Custodian: Regulations for the Army; Act 37 of 1992; 1978 Adjustment Rules; Army Headquarters letter of 28 December 1988.

Research, in order:

1. Cross-set consolidation: 79 duplicate groups and 101 conflict signals across the ten sets.
2. Read the unread typed links (about 16% of those read were wrong).
3. Next modules: absence and desertion; offences chapter by chapter; pay, deductions and forfeiture; general and district court-martial procedure.
4. Multi-step research loop driven by a local model, without primary provisions supplied, scored by a reader who did not write the questions.
5. Remaining four judgment families when their judgments are held.
6. Seeded tests on a second set, with errors written by a different model from the reviewer.

## Not done

- Any legal review. Every candidate, link, proposition and treatment edge is a research candidate. AUTH-LEDGER is at v0.
- Cross-set duplicates and conflicts (listed, not resolved).
- Full reading of typed links; full-provision comparison for about 70 lower-priority evidence candidates.
- Four of ten judgment families; four Supreme Court judgments; Gazette notifications.
- Manual: edition authentication unchanged at NONE; publication remains locator-only.
- Protected evaluation: not accessed.
- Ingestion of anything into the corpus or the application (engineering's work).
