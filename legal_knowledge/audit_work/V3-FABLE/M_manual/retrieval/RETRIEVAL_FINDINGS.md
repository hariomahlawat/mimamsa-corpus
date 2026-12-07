# Finding the right provisions and records from a commander's own words: measured comparison

> **Superseded in part (7 December 2026).** See `RETRIEVAL_FINDINGS_ROUND2.md`: a second independent question set, five stronger embedding models, a local model, a glossary and graph completion. In particular the statement below that fusion lowers recall after rewriting was specific to the small embedding model used here and is withdrawn as a general finding.


**Status:** development measurement. Thirty-six questions written by the lead author, who had read the manual. Not a protected holdout, not legally reviewed. Figures describe these questions only; do not extrapolate them.

**Why this was needed.** The twelve earlier demonstrations used provision lists I chose by hand. They showed a brief can be assembled. They did not show the system can find the provisions itself.

## 1. Set-up

| Item | Detail |
| --- | --- |
| Questions | 36, in ordinary English, over the seven priority areas. `dev_questions.json` |
| What must be found | Army Act sections and Army Rules: 410 candidates |
| Gold | Author's core list (122 elements). MQ13 to MQ36 fixed before any run |
| Second gold | An independent AI labeller, blind to mine, working from headings and memory: 73 core, 160 with related. `gold_independent.json` |
| Agreement | 69 of my 122 elements are in its core list; 105 of 122 in its core or related list |
| Index text | Army Act: held statute records. Army Rules: the manual's reproduction, read privately (no rule-level records are held) |
| Embedding model | A small general-purpose English model already on the machine (all-MiniLM-L6-v2). Not legal-tuned. The stronger local models on the machine are in a format this environment could not run |
| Tuning | None. All constants are defaults |

Scripts: `build_private_units.py`, `provision_discovery.py`. Results: `PROVISION_DISCOVERY_RESULTS.json`, `PROVISION_DISCOVERY_RESULTS_LLM_TERMS.json`.

## 2. Result A: the question exactly as the commander typed it

Recall is the share of gold provisions found in the top 5, 10 or 20.

| Method | Top 5 | Top 10 | Top 20 | First hit (MRR) |
| --- | --- | --- | --- | --- |
| Held statute records only (no Army Rules) | 0.16 | 0.22 | 0.30 | 0.31 |
| Lexical, legal text | 0.27 | 0.35 | 0.47 | 0.47 |
| **Lexical, legal text + manual notes and Part I headings** | 0.33 | 0.44 | 0.58 | 0.55 |
| Procedural-stage matching (Part I paragraphs → provisions they cite) | 0.22 | 0.26 | 0.29 | 0.42 |
| Semantic, legal text | 0.23 | 0.30 | 0.43 | 0.39 |
| Semantic, legal text + manual notes | 0.29 | 0.37 | 0.48 | 0.47 |
| Graph expansion on the lexical result (printed cross-references) | 0.20 | 0.29 | 0.54 | 0.34 |
| Hybrid: lexical + semantic (both with notes) | **0.39** | 0.49 | 0.62 | **0.59** |
| **Hybrid: lexical + semantic + stage** | 0.30 | **0.54** | **0.66** | 0.54 |
| Hybrid of four (adds semantic stage) | 0.29 | 0.43 | 0.66 | 0.51 |
| Graph expansion on the three-way hybrid | 0.22 | 0.28 | 0.43 | 0.34 |

Readings:

- **No method is good enough alone.** The best finds about half of the needed provisions in the top ten.
- **The manual's notes help.** Adding them lifts lexical top-ten recall from 0.35 to 0.44 and semantic from 0.30 to 0.37.
- **Hybrid beats its parts**, but the three-way and two-way hybrids are not separable on 36 questions (difference 0.05, interval −0.04 to 0.14).
- **Graph expansion hurts the top ten.** It pulls in heavily cross-referenced provisions (definitions, punishments). It only helps deep in the list. It must not be used to rank.
- **Stage matching alone is weak**, but it adds something to a hybrid at ten.
- **Without Army Rules records, 44 of 122 needed provisions cannot be found at all.**

## 3. Result B: the vocabulary gap is the main problem

A commander says "ran away", "locked up", "drunk", "the paper recording his service". The law says desertion, military custody, intoxication, discharge certificate. I had a second independent AI reader rewrite each question into legal terms, blind, with no provision numbers and no sight of the gold (`llm_term_expansions.json`). The same methods were then run on question plus terms.

| Method | Top 5 | Top 10 | Top 20 | First hit (MRR) |
| --- | --- | --- | --- | --- |
| Held statute records only | 0.43 | 0.52 | 0.55 | 0.71 |
| Lexical, legal text | **0.63** | 0.75 | **0.86** | **0.96** |
| **Lexical, legal text + manual notes** | 0.62 | **0.77** | **0.86** | 0.93 |
| Semantic + notes | 0.49 | 0.62 | 0.73 | 0.79 |
| Hybrid: lexical + semantic | 0.60 | 0.73 | 0.86 | 0.93 |
| Hybrid: lexical + semantic + stage | 0.48 | 0.66 | 0.88 | 0.80 |
| Stage matching | 0.41 | 0.50 | 0.53 | 0.63 |
| Graph expansion on lexical | 0.46 | 0.58 | 0.79 | 0.67 |

Readings:

- **Rewriting the question into legal terms is worth more than every retrieval refinement combined.** Top-ten recall goes from 0.44 to 0.77; the first relevant provision is at rank one in nearly every question.
- **Once the words are right, plain lexical search is best.** Adding semantic search, stage matching or graph expansion then makes the top ten worse (lexical minus semantic: 0.14, interval 0.08 to 0.21; minus graph: 0.24, interval 0.15 to 0.34).
- Against the independent labeller's core list the lexical figure is 0.89 to 0.92 at ten.
- On the 24 new questions alone, lexical reaches 0.90 at ten; on the original 12, whose gold lists are longer and include consequential provisions, 0.59 to 0.64.

**A third data point.** The independent labeller, given only the questions and the list of headings, named 105 of my 122 gold elements in an average of 4.4 provisions per question (recall 0.86 at about 4). A capable model choosing from the table of contents is therefore the strongest "retriever" measured here.

**Cautions on B.** The rewriter and the labeller are large hosted models from the same family as the author. The offline system must use a local model, which was not tested. Agreement between models is not legal correctness. A rewriting step can also add an issue the commander did not raise; that was not measured.

## 4. What is still missed

After rewriting, the top ten still misses:

- **Omitted provisions.** Field punishment: sections 75 and 76 and rule 172 now read "Omitted", so no query can reach them. They need a historical-terms lexicon pointing to the omitted provision and its history.
- **Consequential provisions** a lawyer adds unprompted: pay consequences of absence, review of summary awards, limits on punishment, the form of proceedings.
- **Generic procedure rules** (rule 22, rule 177) when the question is about a later step.

These are what procedure-stage knowledge is for: not ranking, but completing the set once the core provisions are found.

## 5. Curated records: the common-provision problem

The earlier demonstrations attached every curated record sharing a provision with the question. For the twelve original questions that brings 8 to 50 records each. Rule 22 alone is cited by 29 records, rule 23 by 26, section 125 by 26.

An independent AI reader, blind to method, labelled 296 question-record pairs: 55 directly useful, 106 background, 135 not relevant. Provisions were taken as known, to isolate record selection. `record_relevance.py`, `RECORD_RELEVANCE_RESULTS.json`.

| Method (top 8 records) | Directly useful | Any relevance | nDCG@8 |
| --- | --- | --- | --- |
| Shared provision, unranked (earlier behaviour) | 0.23 | 0.73 | 0.55 |
| Shared provision, rare provisions weighted up | 0.29 | 0.84 | 0.70 |
| Free-text lexical over all 658 | 0.21 | 0.45 | 0.39 |
| Free-text semantic over all 658 | 0.23 | 0.42 | 0.43 |
| **Shared provision, then lexical rerank on the question** | **0.35** | 0.81 | 0.71 |
| **Shared provision, then semantic rerank on the question** | 0.33 | 0.80 | **0.73** |
| Hybrid fusion of all three | 0.32 | 0.71 | 0.68 |

Readings:

- **The provision is the right gate; it is a poor ranker.** Free-text search without the gate returns unrelated records more than half the time.
- **Reranking inside the gate by the question fixes most of it.** Weighting rare provisions also helps and needs no model.
- Even the best method gives about three directly useful records in eight. One question (field punishment) has no record on point at all. Record-level stage and situation tags, set by a person, are the remaining lever.

## 6. Recommendation, from the measurements

1. **Query understanding first.** A step that turns the commander's words into legal terms and candidate issues, shown to the user for confirmation. Measure a local model on this before anything else; if it falls well short of the hosted result, build a curated synonym table from the manual's side-headings, the curated record titles and the general index.
2. **Lexical search over provision text enriched with notes** as the primary retriever. Keep semantic search as a second list for unrewritten queries only.
3. **Provision gate, then question rerank** for curated records, manual units and judgments.
4. **Stage knowledge and cross-references for completion, not ranking**: after the core provisions are confirmed, add "also consider" provisions for the stage, labelled as such.
5. **Split the Army Rules.** A third of what commanders need is unreachable from held records today.
6. **Historical-terms lexicon** for abolished institutions.
7. **Do not adopt graph-ranked retrieval on present evidence.** Re-test when judgment-level edges exist; the graph tested here is the manual's cross-references only.

## 7. Limits

- Thirty-six questions, one author, who knew the manual. Small intervals do not exist at this size.
- Gold lists are opinions. The two labellers agree on the core of most questions and differ on how far to extend.
- One small embedding model. A stronger or legal-tuned model may change the semantic rows.
- Relevance labels for records are one AI reader's.
- The general index of the manual could not be parsed from the two-column layout and was not used.
- Judgment retrieval was not tested here; see `../../A2_retrieval/`.
