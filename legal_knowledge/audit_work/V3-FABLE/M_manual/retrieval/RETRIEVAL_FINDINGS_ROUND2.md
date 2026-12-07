# Retrieval experiments, round 2: finding the provisions a commander's question needs

**Date:** 7 December 2026. **Status:** development measurements. Not accuracy claims.

## 0. What may and may not be concluded

The owner's instruction: do not generalise the earlier 36-question results into architectural conclusions. This round therefore:

- adds a **second, independent set** of 60 questions, written by an agent that never saw a retrieval method, with separate gold for what the question asks about (primary) and what a legal adviser must also raise (consequential);
- reports the two sets **separately**, never pooled, with 95% bootstrap intervals and paired intervals against plain lexical search;
- tunes nothing on either set.

Limits that remain: 96 questions in all; gold lists written by AI agents and not legally reviewed; one index of 410 Army Act sections and Army Rules; the Army Rules side of that index comes from private manual-derived units, because rule-level records are not yet held. A result here says how a method behaved on these questions. It supports an order of work and the next experiment. It does not support a statement about commanders' questions in general, other instruments, judgments, or production behaviour.

Where the two sets agree, a result is called *replicated*. Where they differ, both figures are given and no conclusion is drawn.

## 1. Results in brief

Primary recall at 10 (share of the primary provisions found in the first ten results); SET1 / SET2.

| Approach | SET1 | SET2 | Against plain lexical |
| --- | --- | --- | --- |
| Plain lexical search on the question as asked | 0.38 | 0.41 | baseline |
| + fixed glossary (84 colloquial-to-statutory entries, no model) | 0.54 | 0.55 | better on both, interval above zero |
| + terms from a small offline model (1.5B) | 0.38 | 0.47 | no reliable change on either |
| Best embedding model alone, question as asked (bge-m3) | 0.53 | 0.59 | better; interval above zero on SET2 only |
| Lexical over law plus manual notes, fused with bge-m3 | 0.61 | 0.65 | better on both |
| **Fully offline stack**: glossary + local-model terms + notes index + bge-m3 | **0.66** | **0.73** | better on both |
| + terms written blind by a large hosted model, lexical only | **0.83** | **0.87** | better on both |
| Same, fused with any of five embedding models | 0.80 to 0.87 | 0.83 to 0.89 | no reliable change from lexical with the same terms |
| Same, reranked by a general cross-encoder | 0.62 | 0.69 | **worse** than before reranking |

Consequential provisions (SET2 only; 184 gold elements):

| Approach | Recall at 20 | Recall at 50 | Questions with every primary and consequential provision in the top 20 (of 60) |
| --- | --- | --- | --- |
| Plain lexical | 0.22 | 0.44 | 1 |
| Fully offline stack | 0.42 | 0.72 | 4 |
| Hosted terms, lexical | 0.53 | 0.73 | 8 |
| Hosted terms, notes index fused with bge-m3 | 0.60 | 0.80 | 15 |
| Same, with graph completion appended in places 11 to 20 | 0.64 | 0.83 | 16 |
| Same, with graph neighbours fused into the ranking | 0.61 | 0.83 | 13 (and primary recall at 10 falls from 0.86 to 0.72) |

## 2. Findings

### 2.1 The vocabulary gap is the main obstacle. Replicated.

On both sets, plain search on the commander's own words finds about four in ten primary provisions in the top ten. Appending legal terms written blind by a large model raises that to more than eight in ten, with the first correct provision usually at rank one or two. The independent set reproduces the earlier figure closely (0.83 and 0.87). This is the most stable result in the programme so far.

### 2.2 A 1.5-billion-parameter local model does not close the gap

| Measure | Result |
| --- | --- |
| Lexical recall with its terms | 0.38 / 0.47, against 0.38 / 0.41 without. Paired intervals include zero on both sets |
| Share of the hosted model's gain recovered | none on SET1; about 13% on SET2 |
| Procedural stage chosen from nine labels (SET2) | 33 of 60 correct (55%) |
| Typical terms | generic: "detention", "discharge", "arrest", "dismissal" lead the list across all questions |
| Prompt sensitivity | the first prompt gave three example terms; the model copied them into eight of the first ten answers. Examples were removed. The first-prompt output is not used |
| Cost | 96 questions in 37 minutes on a laptop CPU |

The roadmap's test for promoting local query understanding (S6) was "recovers at least half the hosted gain". **At this model size it fails.** That is a result about one small model with one prompt. It does not show that offline query understanding cannot work: models of 3B to 8B, a prompt that offers the table of contents to choose from (S8), and fine-tuning on the glossary are untested.

### 2.3 A plain glossary gives a reliable gain with no model. Replicated.

Eighty-four entries, written once from general knowledge of service usage before any run on SET2, raise recall by 0.15 and 0.14 (intervals above zero on both sets) and consequential recall at 20 from 0.22 to 0.35. It fires on 26 of 36 and 44 of 60 questions. It is deterministic, inspectable, and cheap to extend from Part I side-headings, curated record titles and the manual's general index.

### 2.4 Stronger embedding models matter when the question is not rewritten

On the question as asked, the two smaller models are no better than lexical search. The larger ones are (bge-m3 0.53 / 0.59; arctic 0.51 / 0.52; e5-large 0.44 / 0.52), and fusing bge-m3 with lexical search over law plus notes reaches 0.61 / 0.65. The earlier round used a small general English model and found little; that finding was about that model.

### 2.5 After good rewriting, embeddings neither help nor hurt primary recall. Revises the earlier finding.

The earlier round reported that fusion *lowered* recall once the query was in legal vocabulary. With five stronger models that does not recur: fused results sit between 0.80 and 0.89, lexical alone at 0.83 / 0.87, and no paired difference is distinguishable. The earlier statement should be read as "the small model's fusion lowered recall", not as a property of fusion. Fusion does raise **consequential** recall at 20 (0.53 to 0.60 with the notes index and bge-m3).

### 2.6 The available cross-encoder reranker makes rewritten queries worse

Reranking the top 30 with a general multilingual passage reranker lowers primary recall at 10 from 0.85 to 0.62 (SET1) and 0.86 to 0.69 (SET2). On un-rewritten queries it changes little. The reranker is given the commander's original words and judges statutory text against them, which undoes the work of rewriting; it was also trained on web passages. A reranker fed the rewritten query, or one trained on statute, is untested. This reranker should not be used on this path.

### 2.7 Consequential provisions are the unsolved part

The provisions a question does not mention (the report that falls due, the right the accused has, the reference that must be made) are found far less often than the ones it asks about. The best configuration puts 64% of them in the top 20 and has everything a question needs in the top 20 for 16 of 60 questions.

Graph-assisted completion, measured three ways:

| Measurement | Result |
| --- | --- |
| **Upper bound.** Start from the correct primary provisions and take every one-hop neighbour (printed cross-references in both directions, and provisions cited together by one Part I paragraph) | reaches 55% of consequential provisions, in a neighbourhood averaging 16.5 provisions of which 10% are gold. Cross-references alone: 47%. Co-citation alone: 18% |
| **Fused into the ranking** | consequential recall at 20 rises slightly (0.60 to 0.61) and primary recall at 10 falls (0.86 to 0.72). Confirms the earlier result that graph neighbours must not compete with retrieved results |
| **Appended**, top ten untouched, places 11 to 20 given to neighbours of the top five | consequential recall at 20 rises from 0.60 to 0.64; primary recall unchanged; questions fully covered 15 to 16 |

So nearly half of the consequential provisions are not within one hop of the primaries on any printed link, and what the graph adds over a good hybrid is small. Printed cross-references are the wrong source for "what else must the commander do". The knowledge candidates are a better one: each candidate from the three pilots ties a duty to its condition, time limit and consequence across provisions, which is exactly the consequential relation. Testing completion along candidate links is the next experiment (it needs candidates for more stages before it can be measured fairly).

### 2.8 What an offline system could do today

With no hosted model: glossary, local-model terms, lexical search over law and notes, bge-m3, fused: 0.66 / 0.73 primary recall at 10 and 0.42 consequential recall at 20. That closes roughly 60 to 70% of the distance from plain search to hosted rewriting on primary provisions. Nearly all of it comes from the glossary, the notes index and the embedding model; the small language model contributes little.

## 3. What this changes in the roadmap

| Item | Before | Now |
| --- | --- | --- |
| S7 glossary | tier A | confirmed; build first, it is the cheapest reliable gain |
| S3 provision index including notes | tier A | confirmed; the notes field carries terminology (a small rise by itself that is not distinguishable on either set; a clear one in fusion with bge-m3: 0.52 to 0.61 and 0.56 to 0.65) |
| S6 local-model query understanding | experiment pending | **run at 1.5B: fails its promotion test.** Stays experimental; next run at 3B to 8B and as a selector over the table of contents |
| H1 dense fusion | experiment pending | **run.** Worth having on the un-rewritten path (bge-m3). Neutral for primary recall after rewriting; helps consequential recall. The earlier "do not fuse by default" note is withdrawn as a general rule |
| H2 reranking | experiment pending | **run with the one reranker held: harmful after rewriting.** Do not enable. Re-test only with the rewritten query as input |
| G3 graph-assisted completion | experiment pending | **run.** Append, never fuse. Gain is small on printed links, with a measured ceiling of 55%. Next: candidate-derived links |
| H3 stage-based completion | tier A | unchanged, but its yardstick is now explicit: beat 0.64 consequential recall at 20 on SET2 |

Engineering should repeat S1 (measure the application's own search) on both question files before adopting any of this. A third question set written by the owner or a serving officer would be worth more than any further model comparison here.

## 4. Method notes

- Index: 410 provisions; 1,127 printed cross-reference edges; 483 co-citation pairs.
- Embedding: five local ONNX models (e5 small, base, large; bge-m3; arctic-embed-m v2), three chunks of up to 900 characters per provision, best chunk scores; 256-token limit. Three are 8-bit quantised builds, which may understate them.
- Reranker: mmarco multilingual MiniLM cross-encoder, top 30.
- Fusion: reciprocal rank fusion, constant 60.
- Hosted terms: written by a large model given only the question id and text, with no access to law text, gold or the index. For SET1 from the earlier round; for SET2 by a fresh agent this round.
- Glossary authorship: the author had seen SET1 and one question of SET2. Its SET1 figure may flatter it; the SET2 figure is the cleaner one, and they agree.
- Stage labels: SET2 only, against the question author's label.
- Intervals: 2,000 bootstrap resamples over questions, seed fixed.
- Files: `experiments2.py`, `EXPERIMENTS2_RESULTS.json`, `legal_glossary.json`, `local_llm_query_understanding.py`, `local_llm_understanding_qwen25_1p5b.json`, `llm_term_expansions_set2.json`, `dev_questions_set2.json`, `format_results.py`.
- The local model (Qwen2.5-1.5B-Instruct, pinned revision) and an ONNX runtime were downloaded to the private data area for these runs. Nothing was uploaded.

## 5. Full tables

"**+**" marks a paired interval wholly above zero against plain lexical search, "**-**" wholly below. `[RAW]` question as asked; `[GLOSS]` glossary; `[LOCAL]` local-model terms; `[HOSTED]` hosted-model terms; `LEX` law text; `LEXN` law text plus manual notes; `SEM` embedding; `HYB` fusion; `GRAPH` neighbours fused; `APPEND` neighbours appended.
### SET1 (36 questions)

| Method | Primary recall@10 [95% interval] | Change against plain lexical [paired interval] | Primary recall@20 | First primary, mean reciprocal rank |
| --- | --- | --- | --- | --- |
| `LEX[RAW]` | 0.38 [0.28, 0.49] | baseline | 0.52 | 0.47 |
| `LEX[GLOSS]` | 0.54 [0.42, 0.65] | +0.15 [+0.06, +0.25] **+** | 0.63 | 0.55 |
| `LEX[LOCAL]` | 0.38 [0.28, 0.49] | -0.00 [-0.11, +0.11] | 0.50 | 0.44 |
| `LEX[HOSTED]` | 0.83 [0.75, 0.90] | +0.45 [+0.33, +0.56] **+** | 0.92 | 0.96 |
| `LEX[GLOSS_LOCAL]` | 0.54 [0.44, 0.64] | +0.16 [+0.04, +0.28] **+** | 0.64 | 0.60 |
| `LEXN[RAW]` | 0.45 [0.35, 0.55] | +0.07 [-0.03, +0.15] | 0.58 | 0.55 |
| `LEXN[HOSTED]` | 0.83 [0.75, 0.90] | +0.45 [+0.32, +0.57] **+** | 0.91 | 0.93 |
| `LEXN[GLOSS_LOCAL]` | 0.60 [0.51, 0.70] | +0.22 [+0.08, +0.37] **+** | 0.72 | 0.61 |
| `SEM:e5-small[RAW]` | 0.37 [0.27, 0.47] | -0.02 [-0.15, +0.10] | 0.46 | 0.42 |
| `SEM:e5-small[HOSTED]` | 0.74 [0.65, 0.82] | +0.36 [+0.24, +0.47] **+** | 0.80 | 0.89 |
| `HYB(LEX[RAW],SEM:e5-small[RAW])` | 0.48 [0.37, 0.59] | +0.10 [+0.01, +0.18] **+** | 0.56 | 0.54 |
| `HYB(LEX[HOSTED],SEM:e5-small[HOSTED])` | 0.81 [0.74, 0.89] | +0.43 [+0.33, +0.54] **+** | 0.89 | 0.97 |
| `SEM:e5-base[RAW]` | 0.35 [0.25, 0.45] | -0.04 [-0.16, +0.08] | 0.44 | 0.47 |
| `SEM:e5-base[HOSTED]` | 0.65 [0.55, 0.74] | +0.27 [+0.13, +0.40] **+** | 0.78 | 0.81 |
| `HYB(LEX[RAW],SEM:e5-base[RAW])` | 0.43 [0.33, 0.54] | +0.05 [-0.06, +0.15] | 0.57 | 0.57 |
| `HYB(LEX[HOSTED],SEM:e5-base[HOSTED])` | 0.80 [0.72, 0.88] | +0.42 [+0.29, +0.54] **+** | 0.90 | 0.91 |
| `SEM:e5-large-q8[RAW]` | 0.44 [0.33, 0.56] | +0.06 [-0.08, +0.19] | 0.60 | 0.46 |
| `SEM:e5-large-q8[HOSTED]` | 0.74 [0.66, 0.82] | +0.36 [+0.24, +0.48] **+** | 0.84 | 0.85 |
| `HYB(LEX[RAW],SEM:e5-large-q8[RAW])` | 0.49 [0.39, 0.60] | +0.11 [+0.03, +0.20] **+** | 0.62 | 0.53 |
| `HYB(LEX[HOSTED],SEM:e5-large-q8[HOSTED])` | 0.83 [0.76, 0.90] | +0.45 [+0.33, +0.56] **+** | 0.91 | 0.94 |
| `SEM:bge-m3-q8[RAW]` | 0.53 [0.42, 0.64] | +0.14 [-0.00, +0.28] | 0.69 | 0.52 |
| `SEM:bge-m3-q8[HOSTED]` | 0.77 [0.68, 0.84] | +0.38 [+0.26, +0.50] **+** | 0.84 | 0.95 |
| `HYB(LEX[RAW],SEM:bge-m3-q8[RAW])` | 0.52 [0.41, 0.62] | +0.14 [+0.05, +0.22] **+** | 0.66 | 0.55 |
| `HYB(LEX[HOSTED],SEM:bge-m3-q8[HOSTED])` | 0.85 [0.78, 0.92] | +0.47 [+0.34, +0.58] **+** | 0.94 | 0.97 |
| `SEM:arctic-m-v2-q8[RAW]` | 0.51 [0.42, 0.61] | +0.13 [+0.00, +0.26] **+** | 0.62 | 0.56 |
| `SEM:arctic-m-v2-q8[HOSTED]` | 0.79 [0.70, 0.87] | +0.40 [+0.29, +0.52] **+** | 0.85 | 0.94 |
| `HYB(LEX[RAW],SEM:arctic-m-v2-q8[RAW])` | 0.47 [0.37, 0.58] | +0.09 [-0.01, +0.18] | 0.62 | 0.60 |
| `HYB(LEX[HOSTED],SEM:arctic-m-v2-q8[HOSTED])` | 0.87 [0.80, 0.93] | +0.48 [+0.37, +0.59] **+** | 0.91 | 0.97 |
| `OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL])` | 0.66 [0.56, 0.75] | +0.27 [+0.13, +0.40] **+** | 0.78 | 0.80 |
| `HYB(LEXN[RAW],SEM:bge-m3-q8[RAW])` | 0.61 [0.52, 0.71] | +0.23 [+0.11, +0.34] **+** | 0.76 | 0.65 |
| `HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED])` | 0.85 [0.78, 0.92] | +0.47 [+0.36, +0.58] **+** | 0.96 | 0.96 |
| `RERANK(HYB(LEX[RAW],SEM:bge-m3-q8[RAW]))` | 0.50 [0.41, 0.61] | +0.12 [+0.02, +0.22] **+** | 0.64 | 0.63 |
| `RERANK(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.62 [0.51, 0.72] | +0.23 [+0.12, +0.34] **+** | 0.82 | 0.64 |
| `GRAPH:XREF_OUT(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.55 [0.47, 0.64] | +0.17 [+0.02, +0.32] **+** | 0.76 | 0.65 |
| `GRAPH:XREF_BOTH(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.75 [0.66, 0.84] | +0.37 [+0.20, +0.53] **+** | 0.83 | 0.64 |
| `GRAPH:COCITE(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.52 [0.39, 0.64] | +0.14 [-0.04, +0.32] | 0.75 | 0.54 |
| `GRAPH:ALL(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.71 [0.62, 0.80] | +0.33 [+0.17, +0.49] **+** | 0.81 | 0.61 |
| `APPEND:XREF_BOTH(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.85 [0.78, 0.92] | +0.47 [+0.36, +0.58] **+** | 0.90 | 0.96 |
| `APPEND:ALL(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.85 [0.78, 0.92] | +0.47 [+0.36, +0.58] **+** | 0.89 | 0.96 |
| `APPEND:ALL(OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL]))` | 0.66 [0.56, 0.75] | +0.27 [+0.13, +0.40] **+** | 0.76 | 0.80 |
| `APPEND:ALL(LEX[HOSTED])` | 0.83 [0.75, 0.90] | +0.45 [+0.33, +0.56] **+** | 0.89 | 0.96 |
| `GRAPH:ALL(OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL]))` | 0.52 [0.41, 0.63] | +0.14 [-0.04, +0.30] | 0.62 | 0.49 |
| `GRAPH:ALL(LEX[RAW])` | 0.30 [0.20, 0.41] | -0.08 [-0.23, +0.06] | 0.47 | 0.30 |

### SET2 (60 questions)

| Method | Primary recall@10 [95% interval] | Change against plain lexical [paired interval] | Consequential recall@20 | Change [paired interval] | Consequential recall@50 | Questions with everything in top 20 |
| --- | --- | --- | --- | --- | --- | --- |
| `LEX[RAW]` | 0.41 [0.30, 0.52] | baseline | 0.22 | baseline | 0.44 | 1 |
| `LEX[GLOSS]` | 0.55 [0.44, 0.65] | +0.14 [+0.02, +0.25] **+** | 0.35 | +0.13 [+0.05, +0.21] **+** | 0.50 | 5 |
| `LEX[LOCAL]` | 0.47 [0.36, 0.57] | +0.06 [-0.03, +0.15] | 0.28 | +0.06 [+0.00, +0.12] **+** | 0.44 | 1 |
| `LEX[HOSTED]` | 0.87 [0.81, 0.93] | +0.46 [+0.36, +0.57] **+** | 0.53 | +0.30 [+0.22, +0.39] **+** | 0.73 | 8 |
| `LEX[GLOSS_LOCAL]` | 0.63 [0.53, 0.72] | +0.22 [+0.10, +0.33] **+** | 0.36 | +0.14 [+0.05, +0.22] **+** | 0.55 | 4 |
| `LEXN[RAW]` | 0.47 [0.38, 0.58] | +0.07 [-0.02, +0.16] | 0.27 | +0.05 [-0.01, +0.11] | 0.47 | 0 |
| `LEXN[HOSTED]` | 0.88 [0.81, 0.93] | +0.47 [+0.35, +0.57] **+** | 0.54 | +0.32 [+0.23, +0.42] **+** | 0.80 | 12 |
| `LEXN[GLOSS_LOCAL]` | 0.64 [0.54, 0.73] | +0.23 [+0.10, +0.35] **+** | 0.42 | +0.20 [+0.10, +0.29] **+** | 0.66 | 5 |
| `SEM:e5-small[RAW]` | 0.44 [0.34, 0.55] | +0.04 [-0.07, +0.15] | 0.25 | +0.03 [-0.05, +0.12] | 0.41 | 1 |
| `SEM:e5-small[HOSTED]` | 0.75 [0.67, 0.84] | +0.34 [+0.22, +0.46] **+** | 0.40 | +0.17 [+0.09, +0.26] **+** | 0.63 | 4 |
| `HYB(LEX[RAW],SEM:e5-small[RAW])` | 0.53 [0.43, 0.64] | +0.12 [+0.04, +0.21] **+** | 0.29 | +0.07 [+0.00, +0.14] **+** | 0.46 | 1 |
| `HYB(LEX[HOSTED],SEM:e5-small[HOSTED])` | 0.83 [0.76, 0.90] | +0.43 [+0.30, +0.54] **+** | 0.53 | +0.30 [+0.22, +0.39] **+** | 0.71 | 7 |
| `SEM:e5-base[RAW]` | 0.46 [0.36, 0.57] | +0.05 [-0.07, +0.17] | 0.21 | -0.01 [-0.10, +0.09] | 0.39 | 1 |
| `SEM:e5-base[HOSTED]` | 0.76 [0.68, 0.84] | +0.35 [+0.24, +0.47] **+** | 0.38 | +0.16 [+0.08, +0.24] **+** | 0.57 | 3 |
| `HYB(LEX[RAW],SEM:e5-base[RAW])` | 0.55 [0.45, 0.65] | +0.14 [+0.04, +0.23] **+** | 0.31 | +0.09 [+0.03, +0.15] **+** | 0.46 | 2 |
| `HYB(LEX[HOSTED],SEM:e5-base[HOSTED])` | 0.87 [0.80, 0.93] | +0.46 [+0.34, +0.57] **+** | 0.50 | +0.28 [+0.20, +0.37] **+** | 0.71 | 6 |
| `SEM:e5-large-q8[RAW]` | 0.52 [0.41, 0.62] | +0.11 [-0.01, +0.22] | 0.30 | +0.08 [-0.01, +0.17] | 0.46 | 1 |
| `SEM:e5-large-q8[HOSTED]` | 0.81 [0.73, 0.88] | +0.40 [+0.28, +0.51] **+** | 0.42 | +0.20 [+0.12, +0.29] **+** | 0.62 | 6 |
| `HYB(LEX[RAW],SEM:e5-large-q8[RAW])` | 0.55 [0.44, 0.65] | +0.14 [+0.06, +0.22] **+** | 0.31 | +0.09 [+0.03, +0.16] **+** | 0.48 | 1 |
| `HYB(LEX[HOSTED],SEM:e5-large-q8[HOSTED])` | 0.89 [0.82, 0.94] | +0.48 [+0.36, +0.59] **+** | 0.49 | +0.27 [+0.18, +0.37] **+** | 0.75 | 8 |
| `SEM:bge-m3-q8[RAW]` | 0.59 [0.49, 0.69] | +0.18 [+0.07, +0.29] **+** | 0.34 | +0.12 [+0.03, +0.21] **+** | 0.51 | 1 |
| `SEM:bge-m3-q8[HOSTED]` | 0.79 [0.72, 0.86] | +0.39 [+0.26, +0.51] **+** | 0.46 | +0.24 [+0.15, +0.33] **+** | 0.71 | 5 |
| `HYB(LEX[RAW],SEM:bge-m3-q8[RAW])` | 0.56 [0.46, 0.66] | +0.15 [+0.07, +0.24] **+** | 0.33 | +0.10 [+0.05, +0.17] **+** | 0.53 | 1 |
| `HYB(LEX[HOSTED],SEM:bge-m3-q8[HOSTED])` | 0.86 [0.80, 0.92] | +0.46 [+0.34, +0.56] **+** | 0.55 | +0.33 [+0.24, +0.42] **+** | 0.76 | 10 |
| `SEM:arctic-m-v2-q8[RAW]` | 0.52 [0.41, 0.63] | +0.11 [-0.01, +0.22] | 0.28 | +0.05 [-0.04, +0.14] | 0.53 | 0 |
| `SEM:arctic-m-v2-q8[HOSTED]` | 0.82 [0.74, 0.89] | +0.41 [+0.28, +0.53] **+** | 0.44 | +0.22 [+0.12, +0.32] **+** | 0.69 | 7 |
| `HYB(LEX[RAW],SEM:arctic-m-v2-q8[RAW])` | 0.50 [0.39, 0.61] | +0.09 [+0.02, +0.16] **+** | 0.29 | +0.07 [+0.01, +0.12] **+** | 0.49 | 1 |
| `HYB(LEX[HOSTED],SEM:arctic-m-v2-q8[HOSTED])` | 0.86 [0.79, 0.92] | +0.45 [+0.33, +0.56] **+** | 0.55 | +0.33 [+0.23, +0.42] **+** | 0.75 | 12 |
| `OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL])` | 0.73 [0.65, 0.82] | +0.33 [+0.20, +0.45] **+** | 0.42 | +0.20 [+0.10, +0.30] **+** | 0.72 | 4 |
| `HYB(LEXN[RAW],SEM:bge-m3-q8[RAW])` | 0.65 [0.56, 0.74] | +0.24 [+0.13, +0.35] **+** | 0.38 | +0.16 [+0.09, +0.24] **+** | 0.59 | 2 |
| `HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED])` | 0.86 [0.79, 0.92] | +0.45 [+0.33, +0.57] **+** | 0.60 | +0.38 [+0.29, +0.47] **+** | 0.80 | 15 |
| `RERANK(HYB(LEX[RAW],SEM:bge-m3-q8[RAW]))` | 0.60 [0.50, 0.69] | +0.19 [+0.07, +0.31] **+** | 0.30 | +0.07 [+0.00, +0.15] **+** | 0.53 | 1 |
| `RERANK(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.69 [0.60, 0.78] | +0.28 [+0.17, +0.39] **+** | 0.47 | +0.25 [+0.16, +0.34] **+** | 0.80 | 7 |
| `GRAPH:XREF_OUT(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.61 [0.51, 0.71] | +0.20 [+0.04, +0.36] **+** | 0.59 | +0.37 [+0.27, +0.46] **+** | 0.80 | 11 |
| `GRAPH:XREF_BOTH(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.73 [0.63, 0.82] | +0.32 [+0.16, +0.47] **+** | 0.58 | +0.36 [+0.27, +0.45] **+** | 0.82 | 11 |
| `GRAPH:COCITE(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.56 [0.46, 0.67] | +0.15 [+0.02, +0.29] **+** | 0.42 | +0.20 [+0.10, +0.31] **+** | 0.76 | 8 |
| `GRAPH:ALL(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.72 [0.63, 0.81] | +0.32 [+0.15, +0.47] **+** | 0.61 | +0.39 [+0.30, +0.48] **+** | 0.83 | 13 |
| `APPEND:XREF_BOTH(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.86 [0.79, 0.92] | +0.45 [+0.33, +0.57] **+** | 0.63 | +0.41 [+0.32, +0.49] **+** | 0.83 | 14 |
| `APPEND:ALL(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))` | 0.86 [0.79, 0.92] | +0.45 [+0.33, +0.57] **+** | 0.64 | +0.41 [+0.32, +0.50] **+** | 0.83 | 16 |
| `APPEND:ALL(OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL]))` | 0.73 [0.65, 0.82] | +0.33 [+0.20, +0.45] **+** | 0.51 | +0.28 [+0.19, +0.39] **+** | 0.77 | 9 |
| `APPEND:ALL(LEX[HOSTED])` | 0.87 [0.81, 0.93] | +0.46 [+0.36, +0.57] **+** | 0.56 | +0.34 [+0.25, +0.44] **+** | 0.78 | 14 |
| `GRAPH:ALL(OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL]))` | 0.58 [0.48, 0.68] | +0.17 [+0.02, +0.32] **+** | 0.54 | +0.32 [+0.21, +0.42] **+** | 0.76 | 13 |
| `GRAPH:ALL(LEX[RAW])` | 0.30 [0.22, 0.40] | -0.11 [-0.21, -0.01] **-** | 0.35 | +0.13 [+0.06, +0.19] **+** | 0.50 | 2 |

### Graph completion from oracle seeds (SET2)

| Edge type | Consequential provisions reachable in one hop | Mean neighbourhood size | Share of neighbourhood that is gold |
| --- | --- | --- | --- |
| XREF_OUT | 0.34 | 8.0 | 0.13 |
| XREF_BOTH | 0.47 | 13.6 | 0.11 |
| COCITE | 0.18 | 4.8 | 0.12 |
| ALL | 0.55 | 16.5 | 0.10 |

### Expansion sources

| Source / set | Mean terms added | Questions with no terms | Share of gold provisions sharing a newly added word |
| --- | --- | --- | --- |
| GLOSS/SET1 | 3.2 | 10 | 0.60 |
| GLOSS/SET2 | 3.6 | 16 | 0.58 |
| LOCAL/SET1 | 7.3 | 0 | 0.83 |
| LOCAL/SET2 | 7.4 | 0 | 0.78 |
| HOSTED/SET1 | 13.2 | 0 | 1.00 |
| HOSTED/SET2 | 12.3 | 0 | 0.97 |

