# Retrieval evaluation framework

**Status:** research proposal with a working developer set and one measured reference baseline. Developer-visible. Contains no protected question, answer or ground truth.

## What is being tested

Retrieval is tested apart from reasoning. The only question here is: **given a question, are the right documents and passages in front of the reader, with the right status shown?** Whether the answer drawn from them is right belongs to the reasoning evaluation (`../A3_reasoning/`).

## Three sets, three custodies

| Set | Held where | Seen by developers | Use |
| --- | --- | --- | --- |
| **Development** (`dev_queries.json`, 38 queries) | This repository | Yes | Daily tuning. Expect it to be over-fitted |
| **Regression** (to be built from user feedback and fixed bugs) | This repository | Yes | Must never get worse |
| **Protected** | Outside any developer-accessible repository | No. Scores only | Release decisions |

A system tuned against a set cannot be judged by that set. The protected retrieval queries are written by someone who has not seen the search code, and developers receive aggregate scores and failure classes, never the queries.

## Query classes

Each class fails in its own way and is scored separately. An overall average hides the failures that matter.

| Class | Example | What it tests |
| --- | --- | --- |
| **Situation** | "sepoy discharged as undesirable after four red ink entries without inquiry" | Ordinary English, no party names. The commander's real use |
| **Name** | "Dharamvir Singh v Union of India" | Known-item lookup |
| **Provision** | "Army Act section 122" with a date | Section and version resolution |
| **Citation** | "2023 INSC 265", "(2013) 7 SCC 316" | Identifier lookup; must be exact |
| **Temporal** | The same situation asked for 2016 and for 2024 | Status-aware ranking |
| **Treatment** | "has Shri Kant Sharma been overruled" | Finds the treating case, not just the treated one |
| **Negative** | A question the corpus cannot answer | The system should return little and say so |
| **Cross-instrument** | "set-off of pre-trial custody" (CrPC section 428, Army Act section 169A) | Finds both statute and case |

The development set covers the first two classes in full and one temporal query. The rest are specified below and should be added as the corresponding features exist.

## Relevance labels

Three grades, each with a reason.

| Grade | Meaning |
| --- | --- |
| 2 | Decides or directly states the point |
| 1 | Applies, explains or usefully discusses it |
| 0 | Names the terms but is not about the point |

Plus one flag independent of grade: **status on the query date** (`current`, `doubted`, `superseded`, `not yet decided`). A superseded authority is still relevant. It must be found, and it must be shown with its status.

**Known-item limit.** The development set lists only relevant documents the golden source register identifies. Many other held judgments are relevant and unlabelled. So precision cannot be computed from it, and recall is recall of known items. For honest precision, pool the top 20 from each system under test and have a reader grade the pool.

## Measures

| Measure | Why |
| --- | --- |
| Any grade-2 document in the top 10 | Will the reader see the key case on the first screen |
| Recall of known items at 20 and at 100 | Is the material reachable at all |
| Rank of first relevant document | Sensitivity for tuning |
| **Superseded above current** | Count of temporal queries where a superseded authority outranks the authority that displaced it, without a status label |
| **Status shown** | Of results that have a recorded negative treatment, the share displayed with it |
| Passage hit | Does the highlighted passage contain the stated point (needs passage-level labels; later) |
| Negative-query restraint | For unanswerable queries, the system returns a "nothing found on point" state |
| Latency and index size on the offline target machine | It must run there |

Report every measure per class, with the count of queries. No single blended score.

## Reference baseline, measured

`bm25_baseline.py` is a plain lexical ranker over whole judgment texts: no fields, no stemming, no metadata. It is a yardstick for the method. It is not the application's search, which should be measured on the same file.

Run 7 December 2026 over 4,256 held judgment texts.

| Class | Queries | Relevant at rank 1 | Any relevant in top 10 | In top 20 | None in top 100 | Mean recall at 20 (known items) |
| --- | --- | --- | --- | --- | --- | --- |
| Situation | 30 | 14 | 23 | 27 | 0 | 0.81 |
| Name | 8 | 3 | 7 | 7 | 0 | 0.88 |

Per-query ranks: `BASELINE_BM25.json`.

### What the failures show

1. **The pilot question fails.** "Can a soldier challenge an Armed Forces Tribunal order directly in the High Court by writ petition": Parashotam Dass, the controlling decision, is not in the top 100. Balkrishna Ram is at 21 and the disapproved Shri Kant Sharma at 49. Hundreds of High Court judgments use the same words while deciding something else. Word overlap cannot tell the judgment that decides the point from those that merely arise under it.
2. **A famous name is buried by its own citations.** "Dharamvir Singh v Union of India" ranks the judgment itself 37th, because 705 held judgments cite it. A case-name field and an exact-title match would fix this. Citation count is also the natural signal for which judgment is the authority.
3. **The older contrary line is hard to reach.** For "medical board opinion must be respected", the three earlier Supreme Court decisions are at rank 60 or beyond 100. A reader would see only the later line and miss that an opposite emphasis existed.
4. **Two-thirds of name queries did not rank the case first.** Lookup by name should be near-perfect. It needs a title index, not better ranking.

These are four concrete, testable defects. Each suggests a cheap deterministic remedy before any embedding model or graph: a case-name and citation field; a citation-count prior; court-level weighting; status labels from recorded treatments.

## How to compare two systems

1. Freeze the query file and record its hash (the baseline output does).
2. Run both systems on the same corpus release.
3. Report per class. For each query whose first-relevant rank moved by more than five places either way, list it.
4. A change ships only if no class gets worse on the regression set and the protected scores do not fall.
5. With 30 queries a difference of two or three queries is noise. Do not claim an improvement on it. Grow the set before drawing fine distinctions.

## Order of experiments this framework is meant to decide

| # | Change | Expected to help | Cost |
| --- | --- | --- | --- |
| 1 | Case-name, citation and court fields with exact match | Name, citation | Low |
| 2 | Citation-count prior and Supreme Court weighting | Situation (finds the authority) | Low |
| 3 | Status labels and demotion of superseded authority for a dated query | Temporal | Low once treatments exist |
| 4 | Passage-level indexing | Situation; passage hit | Medium |
| 5 | Dense retrieval fused with lexical | Situation where words differ | Medium; must run offline |
| 6 | Citation-graph and curated-navigation expansion | Provision; treatment | Medium. See `../D_graph/` tests G4 and G5 |

Run them in this order and keep each only if the measures move.

## Limits

- 38 queries, written by one author who also built the pilot. Situation queries were written from the register's notes on each case, so they may share vocabulary with the judgments more than a real user's would.
- Relevance is known-item only.
- One temporal query. The class needs at least twenty before its measure means anything.
- The baseline measures whole-document ranking; the application returns passages.
