# Finding requirements the user did not mention: candidate-derived graph against other methods

**Date:** 7 December 2026. **Status:** development measurement. Every edge comes from an unvalidated research candidate. Nothing here is legal validation, and the graph stays in the research layer.

## 1. Question

The earlier round showed that printed cross-references alone do not lead from the provision a question is about to the other provisions that matter (time limits, approvals, safeguards, consequences). This round asks whether typed relationships taken from the research candidates do better, and how that compares with stage-based completion, a scripted second query, and an agent that researches in several steps.

## 2. Material

| Item | Value |
| --- | --- |
| Questions | 60 research-written questions (set 2). Each lists primary provisions and "consequential" provisions the question does not mention. 184 consequential elements in all |
| Candidates | 1,684 active candidates in ten procedure sets, after independent AI review |
| Typed links | 806 distinct provision-to-provision edges of 12 types (precondition, next step, time limit, approval, safeguard, exception, consequence of breach, remedy, form, definition, limit on power, prescribes for). 229 of 410 indexed provisions carry at least one |
| Baseline retrieval | best retrieval method of the previous round, top 20 |
| Tool and outputs | `candidate_graph.py`; `CANDIDATE_GRAPH_RESULTS.json`; `CANDIDATE_GRAPH_EDGES.json` (provision identifiers and counts only) |

Measure: share of the consequential provisions found. Intervals are 95% bootstrap intervals on the gain over the baseline, by question.

## 3. Results

### 3.1 If the primary provision is already known (upper bound for one hop)

| Neighbourhood | Consequential provisions reachable | Mean size |
| --- | --- | --- |
| Printed cross-references | 0.55 | 16.5 |
| Candidate typed links | 0.38 | 9.3 |
| Same-candidate co-citation | 0.16 | 3.4 |
| Typed links + co-citation | 0.40 | 10.1 |
| Candidate graph + cross-references | 0.60 | 20.7 |
| Stage list (author's stage label, top 20) | 0.36 | 20 |

One hop from the right provision reaches at most 60% of what the author listed. About nine in ten neighbours are not on the author's list.

### 3.2 End to end (retrieve, then complete)

| Method | Consequential recall | Gain over baseline (95% interval) |
| --- | --- | --- |
| Retrieval only, top 20 | 0.351 | |
| + printed cross-references | 0.426 | +0.075 (0.011 to 0.149) |
| + candidate typed links | 0.446 | +0.095 (0.033 to 0.158) |
| + candidate graph (links and co-citation) | 0.468 | +0.117 (0.053 to 0.182) |
| + candidate graph and cross-references | 0.475 | +0.124 (0.058 to 0.193) |
| + stage list, stage voted from retrieved provisions | 0.404 | +0.053 (−0.014 to 0.119) |
| + stage list, stage labelled by a 3B local model (two models) | 0.451 | +0.100 (0.02 to 0.18) |
| + stage list, author's stage label | 0.461 | +0.110 (0.049 to 0.175) |
| Scripted second query on candidate topics | 0.467 | +0.116 (0.058 to 0.171) |
| Agent researching in several steps (law text only) | 0.836 | +0.485 (0.408 to 0.562) |

Using only candidates that passed AI review without being queued (1,539) changes these figures by 0.01 or less.

## 4. Reading

1. **The candidate graph helps, modestly.** It adds about 12 points of recall and is at least as good as printed cross-references with a smaller neighbourhood. Its gain over cross-references alone is within the intervals, so it is not shown to be better, only to be a second independent source that combines with them.
2. **All one-step methods land in the same band (0.43 to 0.48).** Graph, stage list and scripted re-query are near-substitutes on this set. None gets past half.
3. **A small local model can supply the stage label.** A 3B model's stage label gives almost the same result as the author's label (0.451 against 0.461), while voting from retrieved provisions does not reach significance. This is the one place a local model clearly earned its cost.
4. **Multi-step research is far ahead**, with the caveats in section 5. The gap suggests the missing requirements are found by reading the provisions and following what they say, which fixed one-hop expansion cannot do.
5. **Precision is the unsolved part.** Each method adds many provisions the author did not list. Some will be relevant and unlisted; most are probably not. No method here ranks or explains its additions.

## 5. Limits that matter

- The agent result is not comparable on equal terms. The agent was **given the primary provisions**, had about 15 minutes for 60 questions, was the same model family as the question author, and may have drawn on memory as well as the text supplied. It shows what is possible, not what an offline system will reach. A 3B to 8B local model driving the same loop has not been tested.
- The questions and their "consequential" lists were written by one AI author. A provision outside the list may still be relevant. Recall against that list is not legal completeness.
- Three procedure sets (civil offences, evidence, post-trial) have no matching stage label in the question set, so stage completion could not use them.
- Edges come from candidates that are AI-reviewed only. In the five reviews that reported how many links they read, examiners rejected 90 of about 566 (16%). Links on many candidates were sampled, not read in full, so a similar share of unread links is probably wrong.
- 79 cross-set duplicate groups remain among the candidates; duplicate candidates can double an edge's count but do not add edges.

## 6. Requirements for engineering

1. Keep completion as a separate, labelled step after retrieval. Show the user which provisions were retrieved and which were added, and by which relationship type.
2. Use both sources: printed cross-references and candidate typed links. Store the candidate edges in a research-layer table keyed by candidate id and state, so that an edge disappears when its candidate is retired or rejected.
3. Offer stage completion with the stage chosen by the user or by a small local model; fall back to no stage step when no model is present. The deterministic path (retrieval, cross-references, candidate graph) needs no model.
4. Do not present added provisions as requirements. Present them as "related provisions to check", with the relationship type and the candidate's state.
5. Next experiment for research: the multi-step loop driven by a local model, without the primary provisions given, scored by a reader who did not write the questions.
