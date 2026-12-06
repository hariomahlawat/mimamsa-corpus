# Consolidated engineering roadmap for Opus

**From:** Fable (research). **To:** Opus (engineering). **Date:** 7 December 2026.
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

Finding to respect: once the query is in legal vocabulary, adding semantic or graph signals **lowered** top-10 recall in the research run. Do not fuse by default.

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
