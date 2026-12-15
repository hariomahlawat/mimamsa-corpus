# Consolidated engineering roadmap for Opus

**From:** Fable (research). **To:** Opus (engineering). **Date:** 7 December 2026.
**Revision 3 added 7 December 2026 (end of this document): owner decisions, deliverables of the consolidation round, new measurements, local models, requirements Q7 to Q18, acceptance tests, dependencies. Where it differs from earlier text, revision 3 governs.**
**Revision 2 added 7 December 2026 (before revision 3): prototype corrections, dependencies, three tracks, new measurements, requests to Opus. Where it differs from sections 1 to 11, revision 2 governs.**

**Status:** research roadmap. It schedules nothing by itself; the owner schedules. It grants no approval for corpus writes, publication of manual text, AUTH-LEDGER promotion, production activation or merges to `main`.

This document supersedes, as the single ordered list, `J_instructions/ENGINEERING_INSTRUCTIONS_FOR_CLAUDE.md` and section 11 of `M_manual/OPUS_DIRECTIVE_MANUAL_INCORPORATION.md`. Those remain the detailed specifications; item numbers there are cited here.

## How to read it

Three tiers.

| Tier | Meaning | Rule |
| --- | --- | --- |
| **A. Implement now** | Deterministic, measured need, no approval outstanding | Build, with the stated acceptance test |
| **B. Experimental** | Promising, including advanced AI methods; evidence incomplete | Build behind a flag, on the build machine, and **run the stated experiment**. Promotion to A depends on the number, not on preference |
| **C. Needs evidence or approval first** | Blocked by a named decision, source or appointment | Design may proceed; no user-facing build until the blocker is cleared |

Nothing is excluded from the research programme. Earlier "do not build yet" items are now in tier B with the experiment that would promote them. An item with no experiment is not ready for tier B.

## The measurements this roadmap rests on

| Measurement | Result | Source |
| --- | --- | --- |
| Judgment search, plain BM25, situation queries | Relevant judgment in top 10 for 23 of 30; first at rank 1 for 14 of 30 | `A2_retrieval/` |
| Provision discovery from a commander's words, best hybrid | Top-10 recall 0.54 | `M_manual/retrieval/` |
| Same, after rewriting the question into legal terms (hosted model, blind) | Top-10 recall 0.77, first hit at rank 1 in nearly all; plain lexical best | same |
| Same, held statute records only | 0.22; no Army Rule can be found | same |
| Graph expansion over manual cross-references | Lowers top-10 recall in every configuration | same |
| Curated records by shared provision | 23% directly useful in top 8; 33 to 35% after question rerank | same |
| Provisions wrongly describable as "no recorded issue" because no record exists | 186 of 410 | `M_manual/PROVISION_EVIDENCE_STATES.json` |
| Manual knowledge candidates on one stage | 55 after independent review (38 before); 28 supported by quoted law, 27 not; all pass deterministic evidence checks | `M_manual/pilot_arrest_custody/` |
| Independent review of those candidates | 33 findings, 3 high, on candidates that had already passed every deterministic check | same |
| Held India Code Army Rules text | Is itself annotated: 85% of the manual's notes on the Rules appear in it; the two sets of notes differ in places | `M_manual/ACCESS_MARKING_EVIDENCE.md`, pilot report §4 |
| Extraction trials: three models agreeing while all missing the same passage | Observed | `C_validation/` |
| Pilot engine, one family | 22 tests pass; conclusions change correctly with date and knowledge date | `B_pilot/` |

All are development measurements on small sets written by one author. They justify order of work. They are not accuracy claims.

## 1. Corpus

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| C1 | A | **Split the Army Rules 1954 into rule-level records** from the held India Code document, with amendment footnotes, omitted rules and the printed "NOTES" blocks kept as a separate field, not as rule text. (J P1-5) | Every rule in the manual provision index has a record or a recorded reason; rules 25 and 172 to 176 show as omitted; notes never appear in the rule-text field |
| C2 | A | Evidence-state axes on every provision record (instrument, record, version, issue, issue basis) | The 186 provisions display "not verifiable, record missing", never "no issue" |
| C3 | A | Coverage tool run on the served release with the golden register and an instrument alias table (J P1-1, P1-2) | Report matches the research baseline or differences are explained |
| C4 | A | Admit the eight manual files to a **private text store** with hashes, renditions and the reproducible toolchain (M directive §1) | 8 of 8 hashes; no manual text in Git, logs or fixtures |
| C5 | C | Regulations for the Army: obtain an authenticable edition. Blocker: owner approval for acquisition; edition evidence | Without it, every regulation-based duty stays "service practice (source not held)" |
| C6 | C | Army Rules amendment chain to present. Blocker: official gazette sources; download approval | Version axis resolves for rules |
| C7 | C | Verify the 21 recalled judgments in the golden register against official sources. Blocker: download approval | |

## 2. Search

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| S1 | A | Measure the application's search on both developer query files (judgments: `A2_retrieval/dev_queries.json`; provisions: `M_manual/retrieval/dev_questions.json`) | Numbers reported in the same form as the research baselines |
| S2 | A | Case-name, citation, court and provision fields with exact match (J P1-4) | Name queries: first relevant at rank 1 for all eight |
| S3 | A | **Provision index**: one searchable unit per section and rule, text plus heading, plus the notes field where public (India Code notes on the Rules) | Provision questions measured before and after |
| S4 | A | **Provision gate, then question rerank** for curated records | Directly-useful share in top 8 at or above the research figure |
| S5 | A | Historical-terms lexicon: abolished institutions and replaced codes point to the omitted provision and its history | The field punishment question reaches sections 75 and 76 with the omitted state |
| S6 | B | **Query understanding by a local model**: rewrite the commander's words into legal terms and candidate issues, shown for confirmation. Experiment: the 36 questions, local model against the hosted result (0.77) and against no rewriting (0.44) | Promote if the local model recovers at least half the gain; otherwise build the curated synonym table (S7) first |
| S7 | A | Curated synonym table from Part I side-headings, curated record titles and (once parsed) the manual's general index: layman's term → legal term | Used by S3; measured on the 36 questions |
| S8 | B | Model-as-selector: a model given the question and the table of contents proposes provisions. Experiment: same 36 questions; hosted result was recall 0.86 at about four provisions | Local model result reported with errors of commission counted |

## 3. Hybrid retrieval

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| H1 | B | Lexical plus dense fusion for **unrewritten** queries, using the stronger local embedding models already on the machine. Experiment: both query files, each model, fusion against lexical alone | Promote the best configuration only if it beats lexical with rewriting on top-10 recall with a paired interval above zero |
| H2 | B | Cross-encoder rerank of the top 50. Experiment: same files | Same rule |
| H3 | A | Stage-based **completion**, not ranking: after core provisions are confirmed, list "also consider for this stage" provisions, labelled | Consequential provisions missed in the research run (pay, review, limits) appear in the completion list |
| H4 | A | Authority prior in judgment ranking (J P2-2) | No loss on situation queries; Supreme Court and larger benches first among equals |

Finding to respect (revised in revision 2, R2.4): graph neighbours fused into a ranking lower primary recall; dense fusion after rewriting was neutral with stronger models. The earlier "do not fuse by default" applied to the small model then tested.

## 4. Structured legal knowledge

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| K1 | A | Tables for candidates, authority quotes, judicial quotes, verdicts and open questions as in `M_manual/MANUAL_KNOWLEDGE_MODEL.md` §2 to §4; append-only | The 55 pilot candidates load and re-verify |
| K2 | A | **Quote verifier** as a service: any stored quote must be found in the held text at the stated provision or line | Reproduces the pilot's verification file |
| K3 | A | Modality discipline as a database constraint: MUST only on statute, rule or authenticated regulation with a verified quote | A manual-only MUST is rejected |
| K4 | B | **Candidate extraction from manual stages by a local model**, steps 1 to 5 of the method, for the priority stages: hearing of charge and summary of evidence; summary powers; court of inquiry; summary court-martial; administrative discharge; limitation and jurisdiction. Experiment: compare with the research candidates on arrest and custody (omissions, wrong verdicts, failed quotes) | Promote per stage when failed-quote rate is zero after verification and omissions against the reference are listed |
| K5 | B | Independent adversarial review by a second model as a standing step. Experiment: seeded-error test (insert known errors; count caught) | Report catch rate; never report it as legal accuracy |
| K6 | C | Any candidate shown to users as usable guidance. Blocker: Legal Reviewer appointment; approval tier for the output class | |

## 5. Evidence layer

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| E1 | A | Evidence span and knowledge log tables (J P2-4); spans carry hash and role | Pilot family loads; 22 tests pass against the database |
| E2 | A | Citation mention extraction and resolution (J P2-1) | Edge-support test reproduces |
| E3 | A | Treatment candidate queue (J P2-3); status display on judgment pages (J P2-5); section page versions and warnings (J P2-6) | |
| E4 | B | Heading-based role segmenter for reported judgments (J P3-2): headnote, submissions, court's reasoning, quoted lower-court text. Experiment: the pilot's 57 spans and the custody judgment, where headnote and quoted High Court text had to be avoided by hand | Promote when no headnote or submission line is offered as the court's own in the test set |
| E5 | B | Model-proposed spans and treatments, verified by E4 and K2. Experiment: `C_validation/` protocol, more families | Report by error type; three-model agreement is not a pass |

## 6. Taxonomy and navigation

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| T1 | A | Navigation layer from the curated taxonomy, edges `is_finding: false` by constraint (J P3-1) | Tests G1 to G12 |
| T2 | A | **Stage list** as a second navigation axis: Part I Chapters III, IV, VI, VII for discipline; curated modules for inquiry, administrative action, pension and tribunal | Every curated record and every provision has at most a proposed stage, marked proposed |
| T3 | B | Stage and situation tags on curated records, model-proposed and person-confirmed. Experiment: the 296 labelled pairs | Directly-useful share in top 8 improves over S4 |

## 7. Manual of Military Law

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| M1 | A | Parse to units from the committed indices (M directive §2, P1 to P4); metadata tables (§3); provenance (§4) | M1 to M4 tests in the directive |
| M2 | A | **Locator-only** stage pages: citation, heading, state, linked law, records and judgments | M10 |
| M3 | A | Serve the **public notes on the Army Rules from the held India Code document**, labelled as notes in the official publication, not rule text. Needs only the owner's confirmation (access evidence §5.3) | No manual file is read to serve them |
| M4 | A | Full-text indexing of manual text in the private store, switched off for users; per-work, per-role publication switch | Turning the switch needs no rebuild; with it off, no wording is reachable |
| M5 | B | Local-model use of manual text for extraction (K4) and query understanding (S6), on the offline or build machine only | No manual text leaves the machine; contexts isolated per session |
| M6 | C | Manual text to Admin, then to all users. Blocker: owner's access and redistribution decisions (evidence in `M_manual/ACCESS_MARKING_EVIDENCE.md`) | |
| M7 | C | Raising edition authentication above NONE. Blocker: covers or custodian confirmation | Research does not wait on this |

## 8. Graph and GraphRAG

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| G1 | A | Four-layer graph schema (`D_graph/`), with the commentary layer for manual units (M directive §5) | No path from navigation or commentary to authority |
| G2 | A | Deterministic edges only: citation mentions, printed cross-references, provision membership | |
| G3 | B | **Graph-assisted completion**: given confirmed provisions, traverse to related provisions, units, records and judgments, for the "also consider" list. Experiment: recall of consequential gold provisions at fixed list length, against stage completion (H3) | Promote if it adds gold without lowering precision of the list |
| G4 | B | **GraphRAG answer drafting over the evidence layer**: retrieve by graph neighbourhood, draft with every sentence tied to a verified span. Experiment: the protected reasoning items, graded by a person on the rubric in `A3_reasoning/`; compare with plain retrieval drafting | Promote only if prohibited-statement failures (R3) do not rise and attribution failures (R4) fall |
| G5 | B | Model-proposed typed edges (overrules, distinguishes, follows) into a review queue, never into the graph directly | Precision on the pilot family's five treatments and on seeded errors |
| G6 | C | Any graph edge with legal effect. Blocker: Legal Reviewer | |

Finding to respect: ranking by graph expansion over the manual's cross-references made provision retrieval worse. The graph tested was small and one-typed. G3 and G4 test different uses.

## 9. Deterministic reasoning

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| R1 | A | Port the pilot engine's `answer(sub_issue, as_of, known_as_of)` and its conclusion classes to the application's data layer for the pilot family | 22 tests |
| R2 | A | **Custody timeline as the second deterministic demonstrator**: dates in, duties out (48 hours excluding Sundays and public holidays; eight-day reports; 48th day; two and three months), each duty with basis, quote and state | Fixed test dates give fixed outputs; every MUST carries a verified quote; active service suppresses the eight-day reports |
| R3 | B | Generalised rule representation once three families and three stages exist. Experiment: can the same rule forms express all six without special cases | Decide on a rule-pack runtime from that, not before |
| R4 | C | Operational-use gate. Blocker: legal approval artefacts | Fails closed |

## 10. Agentic research

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| AG1 | B | **Research assistant loop** on the build machine: plan → retrieve → read → draft candidates → run verifier → revise, with a second model as adversary. This is the method used for the custody pilot, done by hand. Experiment: reproduce the custody pilot from scratch and compare with the committed candidates | Report omissions, wrong verdicts and verifier failures; cost per stage |
| AG2 | B | Tool contracts and budgets for that loop: read-only corpus, private manual store, verifier; no write tools | Loop cannot write to the corpus or the knowledge tables except its own proposal queue |
| AG3 | B | In-app "research this question" for Admin: the loop produces a draft brief with every sentence tied to a span, clearly marked research | Graded on protected items by a person |
| AG4 | C | Any agent output shown to Users as guidance, or any agent with write access to shared state. Blocker: Legal Reviewer; owner approval | |

## 11. Document Studio

| # | Tier | Item | Acceptance |
| --- | --- | --- | --- |
| D1 | A | Form Discovery register entries for the forms located in the manual and the held Rules: delay report (Appendix III Part IV), summary trial forms, court of inquiry summons, specimen charges. Locators and field lists only | Each entry has source, locator, authority state, fidelity state |
| D2 | B | **Delay report as the first guided form**: fields from the held Appendix III text, dates checked by the custody timeline (R2), readiness report listing tested, passed, unknown, missing, not checked. Experiment: independent test oracles written from the rule text, not from the generator | No aggregate validity score; oracle disagreements listed |
| D3 | B | Review of an uploaded prepared document against a form's field list and the timeline, in the user's own session | No cross-session access; nothing persists to shared sources |
| D4 | C | Any form marked fit for operational use. Blocker: form authority, fidelity, date applicability and legal approval states; Legal Reviewer | |

## Order of work

**First block (all tier A, each unblocks measurement):** C1, C2, S1, S2, S3, K2, C4.

**Second block:** S4, S5, S7, H3, K1, K3, E1, E2, M1, M2, M3, G1, G2, R1, R2, T1, T2, D1.

**Experiments to start alongside the first block, on the build machine:** S6 and S8 (they decide the shape of search), H1, K4 on one stage, AG1.

**Then, by result:** H2, E4, E5, K5, T3, G3, G4, G5, R3, AG2, AG3, D2, D3, M5.

## Decisions that unblock tier C

| Decision | Unblocks |
| --- | --- |
| Appoint the Legal Reviewer | K6, G6, R4, AG4, D4 |
| Access and redistribution of manual text | M6 |
| Confirm serving of public India Code notes | M3 (tier A, awaiting only this) |
| Download approvals (gazette, official judgments, Regulations) | C5, C6, C7 |
| Custodian for protected evaluation material | Grading for G4, AG3 |
| Edition evidence for the manuals | M7 |

## Standing rules

1. Every proposition, candidate, treatment and curated edge is a research candidate. Show its state by name.
2. A missing record is never shown as "no issue".
3. A model never creates an edge or a requirement; it proposes into a queue.
4. Every stored quote is machine-verified against held text.
5. MUST only from statute, rule or authenticated binding regulation.
6. Manual wording stays out of Git, logs, fixtures and anything sent off the machine.
7. Protected evaluation material is not read by development agents; ask the custodian for scores.
8. Agreement between models is not correctness. Small-set figures are not accuracy rates.
9. Corrections append; nothing is overwritten. AUTH-LEDGER stays at v0.

---

# Revision 2: after owner acceptance (7 December 2026)

The owner accepted the consolidated direction "subject to technical corrections and existing authority gates". This revision adds the corrections Opus must carry into any port of the research prototypes, the dependencies between items, and a re-cut of the work into three tracks. Sections 1 to 11 above stand; where this revision differs, this revision governs.

**Ownership.** Opus owns MKR-2 and all corpus engineering (ingestion, splitting, records, the Hugging Face dataset). Research did not modify engineering branches, did not process the corpus and did not upload anything. Items below that touch the corpus are requests to Opus, not work done.

## R2.1 Prototype corrections (required before any port)

Each correction is implemented and tested in the research prototype. A port that reproduces the earlier behaviour is a defect.

| # | Prototype | Defect in the reviewed package | Correction | Where | Acceptance for the port |
| --- | --- | --- | --- | --- | --- |
| PC1 | Quote verifier | Rule quotes were accepted if found in a window of text around the rule. Editorial notes and a printed order were accepted as rule text (two real cases: AC-18, AC-22) | Verify only inside the exact provision, sub-rule or clause named. Editorial notes and printed orders are separate units and never satisfy a rule quote. Fail closed where a boundary cannot be located | `M_manual/knowledge_lib/rule_text.py`, `verify_candidates.py` | The 27 verifier tests; a note quote offered as rule text is rejected; rules not located (84, 172 to 176, 185, 187) refuse all quotes |
| PC2 | Rule parser | Not present | 201 of 212 rules located in the held annotated text; sub-rules addressable, including those printed without brackets; implicit first sub-rule handled | `rule_text.py` | C1 (rule-level records) must reach at least this, and expose every sub-rule: the pilots lost propositions where rules 109(1) and 115(2) were not addressable |
| PC3 | Custody timeline | Calculations did not match the documented counting assumptions; no input validation | Eight assumptions (A1 to A8) stated and followed exactly; contradictory inputs rejected with a named error (release before committal, report before committal, trial events out of order, horizon before start, naive or mixed time zones) | `M_manual/pilot_arrest_custody/custody_timeline.py` | 45 tests, including boundary and negative tests written from the statutory text |
| PC4 | Modality and authority | Knowledge model, verifier and roadmap stated the MUST rule differently (the model allowed MUST "as held" for judgments) | One file governs: `modality_rules.json` v2. MUST or MUST_NOT only on statute or rule with a verified quote containing a word of obligation; never from a judgment, commentary, advice, custom or direction; basis and verdict must agree | `M_manual/knowledge_lib/modality_rules.json` | K3 enforces the file, not a copy of its text. Standing rule 5 is amended accordingly |
| PC5 | Reasoning engine | The final branch returned a default conclusion when no rule matched | No default conclusion. The engine returns `NO_DIRECT_DECISION` with what is and is not held; unknown polarity is its own state | `B_pilot/engine.py` | 22 pilot tests and 28 integrity tests |
| PC6 | Historical replay | The knowledge log could be edited without detection; replay used current values of edited entries | Hash-chained, sealed log; replay reconstructs entries as ingested at the knowledge date; a broken chain raises `ReplayIntegrityError`; earlier unlogged edits were back-filled as explicit entries | `B_pilot/engine.py`, `seal_log.py`, `evidence/knowledge_log.chain.json` | E1 stores the chain; replay refuses a log that fails verification |
| PC7 | Disclosure | Short manual-derived statements were in Git | Mechanical split: public only where basis is public law and verdict is confirmed; check W rejects nine consecutive words of manual-only wording | `sanitise_candidates.py`; `M_manual/DISCLOSURE_FINDINGS.md` | K1 stores statement text in the private store by the same rule |

**What the corrections showed.** The stricter boundary check found five defective candidates in a set that had passed every earlier check and an AI review. One of them the AI reviewer had listed as "no issue found". Deterministic boundary checks and AI review catch different things (R2.3), and neither is legal validation.

## R2.2 Dependencies

An arrow means "cannot be accepted until".

| Item | Depends on | Why |
| --- | --- | --- |
| K2 quote verifier | C1 with sub-rule addressing (PC2) | A quote is verified against a unit; without rule records there is no unit |
| K3 modality constraint | K1, PC4 | The constraint reads the rules file |
| K1 candidate tables | C4 private store, PC7 | Private statements need the store |
| M3 India Code notes | C1 notes field; provenance and reuse check (owner decision 2) | Notes must be separable before they can be labelled |
| S3 provision index | C1 | No Army Rule is findable from held records today |
| S7 glossary, S6 query understanding | S3 | They expand queries against the provision index |
| H1, H2 | S3; S1 measured | Fusion is judged against measured lexical search |
| H3, G3 completion | S3; G2 deterministic edges; T2 stage list | Completion walks edges from confirmed provisions |
| R2 custody timeline | K1, K2, PC3 | Each duty cites a verified candidate |
| D2 delay report | R2, D1 | Dates come from the timeline |
| K4 extraction at scale | K2, PC1, K5 | Unverified or unreviewed candidates must not accumulate |
| K5 review as a standing step | Seeded-error harness (R2.3) | A reviewer's catch rate must be measured per model and prompt before it is relied on |
| E4 role segmenter | E1 | Reviewers repeatedly flagged passages recorded as holdings that are not |
| Any tier C item | Legal Reviewer appointment; the item's own blocker | Unchanged |
| C6, C7 | Acquisition record (R2.5); allow-list decisions | |

Critical path for the commander use case: **C1 → S3 → (S7, S6) → K2 → K1/K3 → R2 → H3**. Nothing on it needs a model in the serving path.

## R2.3 Three tracks

The tiers above remain. This table re-cuts the same items by the kind of work, as the owner asked.

### Track 1: immediate deterministic engineering (no model in the loop, no approval outstanding)

| Order | Items | Note |
| --- | --- | --- |
| 1 | C1 with PC2, C2, C4 | Rule-level and sub-rule records are the first dependency of everything else |
| 2 | S1, S2, S3, S5, S7 | Measure, then index provisions; glossary is a table, not a model |
| 3 | K1, K2 (PC1), K3 (PC4), PC7 | Verifier and modality rules as services |
| 4 | E1 (PC6), E2, R1 (PC5), R2 (PC3) | Evidence log with chain; engine without default branch; timeline |
| 5 | M1, M2, G1, G2, T1, T2, H3, D1 | Locator-only manual pages; deterministic edges; stage completion list |
| also | Seeded-error harness: `knowledge_lib/score_seeded_review.py` and a seeding step | Deterministic scoring of a non-deterministic reviewer |

### Track 2: experimental AI work (behind a flag, measured, never in the default path)

| Items | Current evidence | Promotion test |
| --- | --- | --- |
| S6 local-model query understanding | Run at 1.5B on CPU: no reliable gain alone (primary recall at 10: 0.38 and 0.47 against 0.38 and 0.41); stage label right for 33 of 60; copies prompt examples | Unchanged: recover at least half the hosted gain. **Failed at 1.5B.** Re-run at 3B to 8B and as a selector over the table of contents (S8) before any build |
| H1 hybrid, H2 rerank | Run with five embedding models. Un-rewritten questions: bge-m3 fused with the notes index 0.61 and 0.65 against 0.38 and 0.41 lexical. After hosted rewriting: no reliable change. Reranker held on the machine: harmful after rewriting (0.85 to 0.62; 0.86 to 0.69) | Paired interval above zero against lexical with the glossary, on both question sets and on a set engineering writes |
| G3 graph-assisted completion | Run. One-hop ceiling from correct seeds: 55% of consequential provisions. Appended completion: 0.60 to 0.64 consequential recall at 20 with primary recall unchanged; fused completion costs primary recall (0.86 to 0.72) | Consequential recall at fixed list length beats the stage list (H3) |
| K4 extraction by two independent extractors, K5 adversarial review | Two stages run. Extractors agree on modality in 94 to 97% of paired statements and on verdict in 70 to 82%; each misses 17 to 29% of what the other finds. Planted errors: checker 13 of 30, one reviewer 27 to 29, two reviewers 30. Omissions: found inside the bundle (5 of 5), invisible outside it (0 of 4) | Catch rate on planted errors reported per model and prompt; unseeded flags adjudicated by a person on a sample |
| E4, E5, G4, G5, AG1 to AG3, T3, D2, D3, R3 | As in sections 5 to 11 | As stated there |

### Track 3: legally gated (design may proceed; nothing user-facing)

| Items | Gate |
| --- | --- |
| K6, G6, R4, AG4, D4 | Legal Reviewer appointment and approval artefacts (pending; owner decision 5) |
| M6 manual text to users; M7 edition authentication | Owner access and redistribution decisions; edition evidence. Manual publication remains locator-only |
| M3 India Code notes display | Owner decision 2 allows separate indexing and display **after** provenance and permitted-reuse verification; engineering to verify and record |
| Grading of G4, AG3 on protected items | Protected evaluation custodian (pending). Research has not accessed protected evaluations |
| C5 Regulations for the Army | Custodian supply with access marking |
| Any AUTH-LEDGER promotion | AUTH-LEDGER stays at v0 |

## R2.4 New measurements (development sets; not accuracy claims)

| Measurement | Result | Source |
| --- | --- | --- |
| Provision discovery, independent second set (60 questions), plain lexical | Primary recall at 10: 0.41 (first set 0.38) | `M_manual/retrieval/RETRIEVAL_FINDINGS_ROUND2.md` |
| Same, with hosted-model legal terms | 0.87 (first set 0.83): the earlier result replicates | same |
| Same, fixed glossary of 84 entries, no model | 0.55 (0.54): reliable gain on both sets | same |
| Same, 1.5B local model terms | 0.47 (0.38): no reliable gain; fails the S6 promotion test at this size | same |
| Same, fully offline stack (glossary, local terms, notes index, bge-m3) | 0.73 (0.66) | same |
| Dense fusion after rewriting | No reliable change in primary recall with any of five models; the earlier "fusion lowers recall" was specific to a small model | same |
| General cross-encoder rerank after rewriting | Lowers primary recall at 10 by about 0.2 on both sets | same |
| Consequential provisions (what the question does not mention) | Best: 64% in the top 20; everything needed in the top 20 for 16 of 60 questions | same |
| Graph completion ceiling | 55% of consequential provisions lie within one printed hop of the correct primary provisions | same |
| Two independent extractors, two stages | Same modality in 94 to 97% of paired statements; same verdict in 70 to 82%; each misses 17 to 29% of the other's statements | `M_manual/pilot_hearing_of_charge/`, `pilot_summary_court_martial/` |
| Planted errors (30 in 112 candidates) | Deterministic checker 13 (all structural, no semantic); single reviewer 27 and 29; two reviewers 30 | `pilot_hearing_of_charge/SEEDED_ERROR_EXPERIMENT.md` |
| Deleted provisions (omission test) | Found 5 of 5 inside the reviewer's bundle; 0 of 4 outside it | same |
| Stricter boundary check on the custody set | 5 defective candidates among 55 that had passed earlier checks and AI review | `pilot_arrest_custody/PILOT_ARREST_CUSTODY.md` section 9 |
| Open AI review flags awaiting a person | Hearing of charge: 49 of 112 candidates; summary court-martial: 33 of 168 | pilot reports |
| Verbatim manual wording in the research folder | No extended passage; short statements moved to the private store | `M_manual/DISCLOSURE_FINDINGS.md` |

All are development measurements on small sets. They set the order of work. They are not accuracy claims and are not to be generalised.

## R2.5 Requests to Opus arising from this round

| # | Request | Evidence |
| --- | --- | --- |
| Q1 | Ingest the nine Supreme Court judgments acquired from the allow-listed open-data source, once the owner confirms the source class. Research holds original bytes, hashes and the request log; nothing was uploaded | `A1_coverage/acquisition/` |
| Q2 | **Held Army Rules text, rule 23(3): the caution to the accused reads "You are obliged to say anything unless you wish to do so", without "not".** A held Supreme Court judgment (2015 INSC 491) reproduces the sub-rule with "not obliged". Check the source PDF; record as an extraction or source defect; do not silently correct | held text line 1785; pilot candidate on rule 23(3) |
| Q3 | Two identifiers hold byte-identical text of 1987 INSC 285 (`sc-1987-ranjit-thakur…`, `sc-1988-ranjit-thakur…`); likewise 1982 INSC 65 appears under 1982 and 1983 identifiers. De-duplicate with aliases | pilots |
| Q4 | Rule records must expose every sub-rule, including rules 109(1) and 115(2), and rule 25 as omitted (S.R.O. 17(E), 1993) | pilot omissions |
| Q5 | Re-run the disclosure scan with a wider public comparison set (appendices, other Acts, held judgments) and review the top folders by provenance | `M_manual/DISCLOSURE_FINDINGS.md` section 4 |
| Q6 | Golden register: two judgments are held under garbled titles (Barsay; Ratan Singh). Add aliases | acquisition record |

## R2.6 Standing rules, amended

5. MUST or MUST_NOT only from statute or rule with a verified quote containing a word of obligation or prohibition, as `modality_rules.json` states. An authenticated binding regulation would qualify; none is held.
10. A quote is verified against the exact unit it names. Editorial notes and printed orders are never rule text.
11. A reviewer's silence is not a finding. A reviewer's catch rate is measured with planted errors before its output is relied on, and is never reported as legal accuracy.
12. Passing deterministic checks is not legal validation.
13. Results on the development question sets are not generalised. Each set is reported separately, with intervals.


# Revision 3: research consolidation and systematic knowledge construction (7 December 2026)

Follows the owner directive of that name. Where it differs from earlier sections, revision 3 governs. It schedules nothing and grants no approval. Research did not touch engineering branches, the corpus, Hugging Face or shared application state.

## R3.1 Owner decisions now recorded

| Decision | Effect on engineering |
| --- | --- |
| Nine acquired Supreme Court judgments approved for governed ingestion | Opus ingests them as **third-party open-data reproductions of court records**, not court-hosted originals. Keep source, rendition, attribution, original bytes and hashes. The reporter's headnote is not judgment text. Hand-over details: `A1_coverage/acquisition/ACQUISITION_RECORD_ADDENDUM_2.md` |
| Scoped acquisition of four more judgments from verified official Supreme Court hosts | Not done. No Supreme Court host is on the allow-list and the search is behind a CAPTCHA. Needs: a verified host added by engineering, and a direct document address per judgment. Otherwise a person supplies them |
| e-Gazette TLS problem to be investigated securely | Diagnosed: the server omits two intermediate certificates. Remedy: a bundle of standard roots plus the two intermediates; verification stays on. After the fix the site's robots file returned HTTP 503, so nothing was fetched. Details and fingerprints in the same addendum |
| Git history preserved | No rewrite. Wider disclosure scan found no passage-length reproduction of manual commentary: `M_manual/DISCLOSURE_ASSESSMENT_WIDE.md`. 32 files in other work streams need a provenance look by their owners |
| Regulations for the Army | Remains a custodian acquisition requirement. About 60 paragraphs are now listed as needed |
| Legal Reviewer and evaluation custodian | Pending. 145 candidates wait in the human queue |

## R3.2 What research delivers in this round

| Deliverable | Where | State |
| --- | --- | --- |
| Knowledge schema, version 2.1 | `M_manual/knowledge_lib/schema/knowledge_candidate_manifest.v2_1.schema.json` | adds review states, typed links, revision fields |
| Sanitised candidate manifests, ten procedure sets | `M_manual/pilot_*/candidates.json`, `M_manual/stage_*/candidates.json` | 1,902 candidates; 1,684 active; all pass the acceptance checker |
| Evidence locators | inside each manifest (`authority`, `judicial`: unit or document, line, quote hash or quote for public law) | every locator verified by program against held text |
| Review states | `state` on every candidate | none is legally validated |
| Per-set gap records | `M_manual/stage_*/STAGE_RECORD.json` | missing sources, open questions, held-back counts |
| Judicial treatment records, six families | `C_validation/judicial_families/` | 147 propositions; 54 treatment edges kept after adversarial examination, 18 withdrawn |
| Candidate-derived provision graph | `D_graph/CANDIDATE_GRAPH_EDGES.json` | 806 typed edges; research layer |
| Experimental results | `M_manual/KNOWLEDGE_CONSTRUCTION_RECORD.md`; `D_graph/CANDIDATE_GRAPH_FINDINGS.md`; `D_local_models/LOCAL_MODEL_RESULTS.md`; `C_validation/judicial_families/JUDICIAL_FAMILIES_REPORT.md` | development measurements |
| Acceptance tests | section R3.6 | runnable with the standard library |

## R3.3 Measurements added (development sets; not accuracy claims)

| Finding | Figure | Consequence |
| --- | --- | --- |
| Two independent extractors find the same statement | 45% to 73% of the time | one extractor is never enough; plan for two and a merge |
| Lexical duplicate detection against duplicates found by reading | about one in ten | duplicate detection needs a reading step or embeddings; do not rely on the lexical program |
| Proposals rejected by an independent examiner | 45 of 1,081 (4.2%); a further 83 defects found on candidates the first reviewer passed | keep the second reader; route disagreements to the human queue |
| Planted semantic errors caught by the program | 0 of 24 | the checker proves a quote exists, nothing more |
| Planted errors caught by a blind AI reviewer | 23 or 24 of 24, no false flags on 96 | useful, but same-vendor and planted errors are easy |
| Planted omissions found | 3 of 3 inside the bundle; 0 of 5 outside | bundle construction decides completeness |
| Judicial treatment edges that survived adversarial reading | 50 of 72 as extracted (54 kept after retyping) | every edge had passed the quote check; edges need a reader, and "not noticed" edges are mostly wrong |
| Typed links rejected where the examiner counted | 90 of about 566 (16%) | treat unread links as unverified |
| Judgment quotes found in reporters' headnotes | 9 of 781, all corrected | add the headnote scan to the checks; engineering should mark headnote spans at ingestion |
| Candidate graph completion, consequential recall | 0.351 to 0.468 (+0.117; interval 0.053 to 0.182) | modest; combines with printed cross-references (0.475) |
| Stage completion with a 3B local model choosing the stage | 0.451, against 0.461 with the author's label | the one clear use of a small model so far |
| Multi-step agent research | 0.836, with heavy caveats | direction for research; not an offline result |

## R3.4 Local models

Full results: `D_local_models/LOCAL_MODEL_RESULTS.md`. Six models were run on seven tasks (60 questions): Llama 3.2 3B, Qwen 2.5 3B, Phi-4 mini and Gemma 3 4B fully on a 4 GB GPU; Qwen 2.5 7B and Llama 3.1 8B at partial offload; two CPU-only timing samples.

| Task | Result | Decision for engineering |
| --- | --- | --- |
| Search terms | model terms alone never beat the fixed glossary (0.55 recall@10). Added to the glossary, Gemma 3 4B and Qwen 2.5 7B gave +0.10 and +0.09 (intervals exclude zero); the other four gave nothing | glossary is the default; model term expansion is optional, behind a flag, on top of the glossary |
| Stage label | 57% to 65% for 3B-class models; 72% to 75% for Gemma 3 4B and larger; 1 to 3 seconds on the GPU | optional, behind a flag; feeds stage completion |
| Structured issues | valid JSON 98% to 100%; raises recall from 0.41 to about 0.53, no better than the glossary alone | experimental only |
| Selecting provisions from the contents list | recall@8 of 0.07 to 0.45, six or more wrong picks of eight | do not build |
| Naming consequential requirements | recall@8 of 0.07 to 0.18 | do not build; use the graph and stage completion |
| Answer drafting from supplied passages | 92% to 100% of citations point to supplied passages; five of six models cited something not supplied at least once | only behind a program that verifies every citation; experimental |
| Declining when evidence is irrelevant | 0% to 72% of 60 cases; the best model still answered in 17 of 60 | a model must never be the safeguard; the no-answer rule is deterministic |
| Size against quality | Gemma 3 4B matched or beat the 7B and 8B models on most tasks at a quarter to a half of their latency on this machine | start with a 4B-class model; measure 7B to 8B only on a machine that holds them fully |
| Resources | 3B to 4B at Q4: 1.9 to 2.3 GB file, 5.7 to 8.3 GB RAM, 2.3 to 3.6 GB VRAM, 1 to 10 seconds per call on the GPU. CPU only: about 2 seconds for a stage label, 12 to 33 seconds for longer outputs | GPU with 4 GB for interactive use; CPU-only machines run the deterministic path, with a stage label at most |

The deterministic fallback (retrieval, glossary, cross-references, candidate graph, citation checks) needs no model and remains the default path on every machine. Model licences were not verified by research and must be confirmed before bundling.

## R3.5 Implementation requirements

Numbering continues the R2 requests. Evidence is in the documents named in R3.2.

| # | Requirement | Track |
| --- | --- | --- |
| Q7 | **Rule parser.** Rules printed with a hyphen ("13-A.") and headings containing "etc." were not located. Research fixed both in its own locator (`knowledge_lib/rule_text.py`); port the two patterns. Still not located: rules 84, 170, 172 to 176, 187; rule 186 is therefore unquotable. These are parser gaps, not corpus gaps (corrects an earlier research statement that rules 13A, 15A, 16A to 16C were absent) | 1 |
| Q8 | **Army Rules appendices and forms** are absent from the held rules text. Add them as separately addressed units. This also clears the eight "passage" hits of the disclosure scan | 1 |
| Q9 | **Clause addressing.** Lettered and nested clauses (for example rule 16A(5)(f)(ii), Explanations, provisos) need stable addresses. Page-break hyphenation splits words inside quotes; normalise at extraction and keep the raw text | 1 |
| Q10 | **Apparent text defects in held law** to verify against authentic copies and record as source conflicts, not silently repair: rule 23(3) (missing "not"); rule 26(1) ("twenty for hours"); rule 33(6) ("forty-eight days"); rule 34(1) ("less that"); rule 182; rule 184(1) ("on defence"); rule 185(2) ("loss of theft"); rule 13 table; rule 16A(5)(c); rule 16B(2); Army Act section 3(xxi); AFT Act section 22(1)(b) and (c); BSA sections 131 and 138; BNS section 167 | 1 |
| Q11 | **Headnote spans.** For Supreme Court Reports renditions, mark the span before the judgment-start marker as headnote at ingestion, and exclude it from holding extraction and from proposition evidence. Reference rule: `knowledge_lib/headnote_scan.py` | 1 |
| Q12 | **Judgment identity.** Ram Sarup is not found under that name although recorded as held; Jasbir Singh is cited by courts as "State of Assam"; bench strength of the 2016 Vishav Priya Singh decision is stated wrongly by two later courts (header shows two judges). Add aliases and store bench strength from the header | 1 |
| Q13 | **Candidate store.** Load manifests under schema 2.1 into a research-layer table keyed by candidate id with state, revision and survivor. A retired or queued candidate must not feed any user-facing output. Private (manual-derived) statements stay outside Git and outside the application database until the manual's status is settled | 2 |
| Q14 | **Completion step.** After retrieval, add related provisions from printed cross-references and from candidate typed links, labelled by relationship type and candidate state, shown as "related provisions to check". Deterministic; no model needed. Optional stage step when a local model or the user supplies the stage | 2 |
| Q15 | **Judicial treatment table.** Proposition-level edges with type, evidence line, examiner decision and `needs_legal_review`. Withdrawn edges are kept for audit and never shown. No edge is displayed as "overruled" or "disapproved" without legal approval | 3 |
| Q16 | **Human review queue.** A work list fed by `HUMAN_REVIEW_QUEUE` candidates and flagged edges, showing both AI views where they disagree. Decisions are recorded only through the Legal Reviewer designation, which is not yet appointed | 3 |
| Q17 | **Temporal fields.** Many candidates turn on 1992 (Act 37), 5 July 2016 (reasons for summary court-martial) and 1 July 2024 (new codes). Section records need version intervals so a candidate can state which text it rests on | 1 |
| Q18 | **Pre-commit disclosure check** using the wide comparison set, failing on any surviving run of 40 words or more (`knowledge_lib/disclosure_audit_wide.py`) | 1 |

## R3.6 Independent acceptance tests

All run with `python -I` and the standard library. They test form and evidence location, never legal correctness.

| Test | Command (from `M_manual/knowledge_lib` unless stated) | Passes when |
| --- | --- | --- |
| Manifest conformance | `check_manifests.py` | zero violations across the ten manifests: schema fields, id pattern, state vocabulary, `legal_validation` is `NONE`, no retired survivor, no private statement in a public file |
| Evidence checker self-test | `test_verifier.py` | 27 cases pass, including quotes placed in editorial notes, wrong sub-rule, omitted rules, unlocated rules |
| Candidate evidence | `verify_candidates.py --corpus … --units … --candidates … --out …` | every active candidate passes; needs the private store for manual-derived candidates |
| Judicial treatment evidence | `C_validation/verify_treatments.py` | every proposition and edge quote is on its stated line; no quote in a headnote |
| Headnote scan | `headnote_scan.py` | zero flagged quotes |
| Seeded-error harness | `score_seeded_review.py`, `seed_omissions.py` | reports catch rates; there is no pass mark, and a rate is never reported as legal accuracy |

An engineering port is acceptable when the first five give the same results on the same inputs as the research run recorded in the documents of R3.2.

## R3.7 Dependencies

| Item | Depends on |
| --- | --- |
| Any user-facing use of a candidate, link or treatment edge | Legal Reviewer appointment; approval at the tier for the output class |
| Cross-set consolidation (79 duplicate groups, 101 conflict signals) | research, next round |
| Completing the queue of 145 | Legal Reviewer |
| Four Supreme Court judgments | allow-list change by engineering, or supply by a person |
| Gazette notifications | e-Gazette service availability; certificate bundle adopted by engineering after its own fingerprint check |
| Regulations for the Army; Army Headquarters letters; 1978 Adjustment Rules; Act 37 of 1992 | custodian or Admin upload route |
| Forms and Document Studio templates | Q8 (appendices) |
| Local model features | R3.4; always behind a flag with the deterministic path as default |
| Protected evaluation | custodian appointment; research has not accessed it |

## R3.8 Standing rules, added

14. A treatment edge between decisions is evidence that words exist on a line. Whether one decision follows, limits or departs from another is a legal reading and needs a reviewer.
15. Reporter headnotes are never evidence of a holding.
16. A candidate set is not complete because two extractors and two reviewers agree. Completeness is bounded by the source bundle; the bundle's "not located" and "missing" lists travel with the set.
17. Candidates do not accumulate unreviewed. A set is published to the research layer only when every candidate has a review state.
