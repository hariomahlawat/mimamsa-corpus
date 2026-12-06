# Morning report: V3 Fable, night of 6 to 7 December 2026

**Branch:** `claude/mimamsa-v3-legal-reasoning-395718`, pushed. **Everything here is a research candidate.** AUTH-LEDGER is untouched at v0. No corpus write, no merge, no change to any other branch.

## The three things to know

1. **The pilot works, and its most valuable output is the record of its own errors.** One legal issue was taken end to end with a deterministic demonstrator. Independent readers then found two passages I had missed and one proposition I had worded too widely. Every automated check had passed all three.
2. **Search is the weak link.** A plain lexical ranker over the held corpus cannot find the controlling Supreme Court decision for the pilot question in its top 100. The application's own search needs measuring on the same queries before anything is built on it.
3. **The critical path is a legal adviser, not architecture.** Every open question tonight is one only a qualified person can settle. None is appointed.

## Deliverables

All under `legal_knowledge/audit_work/V3-FABLE/`.

| # | Deliverable | Where | State |
| --- | --- | --- | --- |
| 1 | Golden Corpus Coverage Register | `A1_coverage/` | Complete; pushed early for Claude |
| 2 | Retrieval Evaluation Framework | `A2_retrieval/` | Complete, with 38 developer queries and a measured baseline |
| 3 | Protected Legal Reasoning Evaluation Package | Outside Git (see below); design in `A3_reasoning/` | 12 seed items; keys unreviewed |
| 4 | End-to-End Legal Knowledge Engineering Pilot | `B_pilot/` | Complete; 22 tests pass |
| 5 | AI-Assisted Legal Validation Methodology | `C_validation/AI_ASSISTED_LEGAL_VALIDATION_METHODOLOGY.md` | Complete |
| 6 | Ten-Judgment-Family Validation Plan and preliminary results | `C_validation/TEN_FAMILY_VALIDATION_PLAN.md`, `TRIAL_RESULTS.md`, `ADVERSARIAL_REVIEW.md` | Plan complete; one family done; one scan run over all ten |
| 7 | Knowledge Graph and Taxonomy Integration Design | `D_graph/` | Complete; edge test inconclusive |
| 8 | Offline User Feedback Framework | `E_feedback/` | Complete (design) |
| 9 | Independent Architectural Recommendations | `I_recommendations/` | Complete |
| 10 | Engineering instructions for Claude | `J_instructions/` | Complete |
| — | Research dossier | `dossier/RESEARCH_DOSSIER.md` | Complete |
| — | Progress record | `PROGRESS.md` | Complete |

## Completed work

- **Golden register:** 222 sources (74 instruments, 64 provisions, 84 judgments) in Claude's `source-citation-set/1` format, 31 bundles.
- **Pilot issue:** can a High Court entertain a writ petition against an Armed Forces Tribunal order? Seven sources, 30 propositions, 57 evidence spans, 5 treatments, an append-only knowledge log, and an answer engine with no model call.
- **Three blind extraction trials**, one adversarial review, one treatment scan across 4,256 judgments, one retrieval baseline, one taxonomy analysis.

## Verified evidence

Things checked mechanically or by my reading the held text.

| Finding | How verified |
| --- | --- |
| All 57 pilot quotes occur at the stated place in the hashed text | `resolve_spans.py --verify`: 0 mismatches |
| All 212 quotes from the three extraction trials are exact | String match |
| The engine reproduces earlier answers from the log | 22 tests, including answers as they stood before each correction |
| Shri Kant Sharma para 20 and S.N. Mukherjee both state the Article 227(4) denial in the Court's voice | Read in the held text |
| Parashotam Dass para 11 ("reluctant") and para 13 ("complete bar") are submissions | Read; under the submissions heading |
| The held dataset has no rule-level records for the Army Rules 1954 | Downloaded section folders: eleven Acts, no Rules |
| The held Army Act record prints an amendment date as "6-9-192" | Read in the section record |
| The successor to CrPC section 475 is BNSS section 521 | Held section record |
| The curated taxonomy has 7,536 edges, 8 instruments, no node for the Tribunal Act or Air Force Act | Counted from the local files |

## Preliminary findings

Small samples. **None is an accuracy rate and none should be extrapolated.**

| Finding | Basis | Caution |
| --- | --- | --- |
| Coverage: 152 of 222 golden citations served; 37 not found; 33 lack an identifier | Claude's tool, run without the C15 cache | A floor. Claude should rerun |
| Three models agreed with my speaker labels on 85 of 85 comparable items | Trial 1 | Same model family as me; hardest passages mostly not extracted |
| The models counted 29, 36 and 44 "holdings" in the same three judgments | Trial 1 | Shows that label is unstable |
| Adversarial review: 7 material findings, 4 confirmed as real faults of mine | Trial 2 | One reviewer, same family |
| Treatment scan: 8 documents flagged, 2 real, both already known; no new negative treatment in ten families | Trial 3; I read all 8 | Not evidence that none exists |
| Lexical baseline: a relevant document in the top 10 for 23 of 30 situation queries; controlling case absent from the top 100 for the pilot question | `A2_retrieval/` | 38 queries by one author; known-item relevance only |
| 705 held judgments name Dharamvir Singh | Name match | Includes any namesakes |
| Curated provision links named in the judgment text: 14 of 17 | `D_graph/` | Far too few to rate. Only 28 curated files matched a served judgment by my crude match |
| The September 2026 ruling is Union of India v. Col. NC Isaac, 2026 INSC 993; it narrows without overruling Dharamvir Singh | A subagent read 24 of 93 pages | Second-hand and partial |

## The Article 227 question: an example of the whole problem

The answer the pilot gave changed three times overnight.

| When | Answer | Why |
| --- | --- | --- |
| First build | No authority found | I had missed Shri Kant Sharma para 20 |
| After the extraction trial | Unsettled: one doubtful authority | Para 20 added; Parashotam Dass does not say whether it survives |
| After the adversarial review | Unsettled: a five-judge statement one way, a quoted five-judge statement the other | S.N. Mukherjee added |

Each earlier answer is still reproducible. Which reading is right is a question for a legal adviser. I have laid the texts side by side and not chosen.

## Limitations

- **No legal adviser has reviewed anything.** Every proposition, treatment, answer key and register entry is my reading or my recollection.
- **One author, one model family.** The independent readers were models of the same family as me. Their agreement is not validation.
- **One family done of ten.**
- 21 judgments in the golden register are recalled and unverified. Eight earlier recollections proved wrong and were fixed.
- L. Chandra Kumar and Rojer Mathew are not held. They are known only through quotation.
- NC Isaac is not in the corpus; pages 7 to 75 are unread.
- Schema conformance of the register was checked by field inspection and by the tool accepting it, not by a schema validator (not installed).
- The retrieval baseline is a yardstick I wrote, not the application's search.

## Protected material

- 12 seed reasoning items are at `E:\Mimamsa-Protected-Eval\fable-v3\`, outside every repository. Only the design and a hash are in Git.
- **This is separation by folder, not by access control.** The development agents run on the same machine. Please move the folder to storage they cannot read.
- I opened no existing protected holdout, key or oracle, in any branch.

## Recommendations

In order. Detail in `I_recommendations/` and `J_instructions/`.

1. **Appoint a legal adviser** and the Legal Reviewer designation. First task: the six legal questions in the dossier, starting with Article 227.
2. **Have Claude measure the application's search** on `A2_retrieval/dev_queries.json`.
3. **Cheap deterministic search fixes first:** case-name and citation fields, a citation-count prior, court weighting.
4. **Split the Army Rules 1954 into rule records.**
5. **Build the evidence tables** from the pilot's shapes and show later treatment on judgment pages, marked as research candidates.
6. **Run family F02 (disability pension) next.** It touches the largest share of the corpus.
7. **Do not build** agent orchestration, a rule runtime, GraphRAG generation or model-built graph edges yet.

## Decisions needed from you

1. Who is the legal adviser, and who grades the protected evaluation?
2. Where should protected material live?
3. Do you accept the proposed scope for a first research edition (recommendation R9)?
4. May Claude schedule the Priority 1 items in the engineering instructions?

## Blockers met and how they were handled

| Blocker | Handling |
| --- | --- |
| Local cache held metadata but no text | Read-only download at the pinned commit, IPv4 forced |
| e-Gazette site failed certificate verification | Not bypassed; gap recorded |
| India Code returned 403 for an Act PDF | Used the held section records |
| No schema validator installed | Field inspection and tool acceptance; noted |
| No legal adviser | All legal judgements left open and listed |
