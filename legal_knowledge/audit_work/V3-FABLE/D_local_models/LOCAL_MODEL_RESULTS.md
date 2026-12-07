# Local language models, 3B to 8B: seven tasks on this project's material

**Date:** 7 December 2026. **Status:** development measurements on 60 research-written questions (and 36 from the earlier set for the terms task). One run per model, greedy decoding. Not accuracy claims. Scores are against one AI author's lists; a provision outside a list may still be relevant.

## 1. Set-up

| Item | Value |
| --- | --- |
| Machine | Intel i7-10750H (6 cores), 16 GB RAM, GTX 1650 Ti with 4 GB VRAM, Windows 11 |
| Runtime | official llama.cpp release b13041, `llama-server`, driven over local HTTP. No network at inference |
| Quantisation | Q4_K_M GGUF for every model. Revisions and SHA-256 in `MODEL_RECORD.json` |
| Context | 8,192 tokens, 6 threads |
| Tools | `run_local_tasks.py`, `score_local_tasks.py`, `make_tables.py`; scores in `LOCAL_MODEL_RESULTS.json`; raw outputs in the private store |

Tasks, each scored by program:

| Task | What the model is asked | How it is scored |
| --- | --- | --- |
| Terms | give legal search terms for an ordinary-English question | retrieval recall@10 with the terms added, against the plain query and the fixed glossary |
| Stage | pick the procedural stage from a fixed list | match with the author's label |
| Issues | return structured issues as JSON | valid structure; retrieval recall with the issues added |
| Selection | pick provisions from the statutory contents list (about 4,400 tokens) | recall@8 of the author's primary provisions |
| Consequential | name further provisions that will matter | recall@8 of the author's consequential provisions |
| Answer | draft an answer from supplied passages, citing them, or decline | citations point to supplied passages; declines when the needed provision was not supplied |
| No-evidence | same, but only irrelevant passages are supplied | declines |

## 2. Results: models that fit fully on the 4 GB GPU

| Measure | Llama 3.2 3B | Qwen 2.5 3B | Phi-4 mini (3.8B) |
| --- | --- | --- | --- |
| File size, GB | 1.88 | 1.96 | 2.32 |
| Peak RAM, MB | 5,830 | 5,662 | 7,092 |
| Peak VRAM, MB | 2,975 | 2,299 | 3,553 |
| Seconds per call: stage label | 1.3 | 1.0 | 1.3 |
| Seconds per call: issues | 4.1 | 3.6 | 4.5 |
| Seconds per call: selection from contents | 2.1 | 1.9 | 2.9 |
| Seconds per call: answer draft | 6.2 | 6.6 | 6.3 |
| **Stage** accuracy | 0.60 | 0.65 | 0.57 |
| **Terms**: recall@10, plain query (no model) | 0.41 | 0.41 | 0.41 |
| Terms: fixed glossary (no model) | 0.55 | 0.55 | 0.55 |
| Terms: model terms only | 0.33 | 0.46 | 0.45 |
| Terms: glossary + model terms | 0.54 | 0.59 | 0.56 |
| Terms: gain over glossary alone (95% interval) | −0.01 (−0.12 to 0.09) | +0.04 (−0.02 to 0.12) | +0.02 (−0.03 to 0.07) |
| Terms: questions with no terms returned (of 60) | 5 | 0 | 44 |
| **Issues**: valid JSON, all fields | 1.00 | 1.00 | 0.98 |
| Issues: recall@10 with issues added | 0.44 | 0.53 | 0.52 |
| Issues: gain over plain query | +0.03 (−0.07 to 0.12) | +0.12 (0.02 to 0.22) | +0.11 (0.03 to 0.20) |
| **Selection** from contents: recall@8 | 0.20 | 0.10 | 0.07 |
| Selection: items returned outside the author's lists (of about 8) | 6.4 | 7.2 | 5.2 |
| **Consequential** requirements: recall@8 | 0.07 | 0.16 | 0.10 |
| **Answer**: declined (of 60) | 2 | 22 | 25 |
| Answer: declined although the primary provision was supplied (of 41) | 0 | 14 | 15 |
| Answer: declined where it was not supplied (of 19) | 2 | 8 | 10 |
| Answer: share of citations pointing to a supplied passage | 0.92 | 0.97 | 0.97 |
| Answer: citations to passages not supplied (total) | 6 | 2 | 1 |
| Answer: answers with no citation | 2 | 17 | 1 |
| **No-evidence** test: declined (of 60) | 0 | 27 | 36 |

On the earlier 36-question set, adding model terms to the glossary did not help any model (−0.10, −0.02, −0.07).

## 3. Larger models and CPU-only timing

Runs for Llama 3.1 8B (20 layers on the GPU, the rest on CPU), Gemma 3 4B, Qwen 2.5 7B and CPU-only samples were still in progress when this document was first committed. This section will be completed from those runs in a follow-up commit.

First measured figure: the 8B model at partial offload took 10.7 seconds per call on the terms task, against 2.2 to 2.6 seconds for the 3B models fully on the GPU. A 7B or 8B model is therefore four to five times slower on this machine before any quality difference is considered.

## 4. Reading

1. **No model beat the fixed glossary for search terms.** Model terms alone are worse than the glossary (0.33 to 0.46 against 0.55). Added to the glossary they give at most +0.04, inside the interval, and on the earlier set they hurt. The glossary costs nothing at run time and is the default.
2. **Stage classification works well enough to be useful.** 57% to 65% exact match on a fixed list in about one second, and the label is good enough to drive stage completion (0.451 consequential recall against 0.461 with the author's label, `D_graph/CANDIDATE_GRAPH_FINDINGS.md`).
3. **Structured issue extraction is reliable in form and helps retrieval for two of three models.** JSON was valid in 98% to 100% of calls. Adding the issues to the query raised recall@10 from 0.41 to about 0.52 for Qwen and Phi (intervals exclude zero). That is still below the glossary alone (0.55); issues plus glossary was not measured.
4. **Picking provisions from the contents list fails.** Recall@8 of 0.07 to 0.20 with five to seven wrong picks of eight. Retrieval does this far better. The same holds for naming consequential requirements from memory and the contents list (0.07 to 0.16).
5. **Abstention is the weak point and it differs sharply by model.** Llama 3.2 3B never declined when given only irrelevant passages (0 of 60), so it cannot be used for answer drafting. Qwen and Phi declined in 45% and 60% of those cases, which is still an answer from irrelevant evidence four to five times in ten. They also declined in a third of cases where the right provision was in front of them. None of these models can be the safeguard against unsupported answers. That check must be deterministic: no answer text unless a supplied passage is cited and the citation resolves.
6. **Citations mostly stay within the supplied passages** (92% to 97%), but each model produced some citations to passages it was not given. A program must verify every citation.
7. **Review of candidates by a local model** (the cross-model diversity question) was not tested as a task. Given points 4 and 5, a 3B to 4B model is unlikely to be a useful adversarial reviewer of legal statements; a larger local model would need its own seeded-error test before any reliance.

## 5. Practical configurations

| Machine | Configuration | What it gives |
| --- | --- | --- |
| Any (deterministic fallback, no model) | lexical and embedding retrieval, fixed glossary, printed cross-references, candidate graph, citation checks | every core function. This is the default path and must keep working with no model present |
| CPU only, 8 GB RAM | no language model, or a 3B model for stage labels only | see section 3 for measured CPU speed |
| CPU only, 16 GB RAM | Qwen 2.5 3B (Q4_K_M, about 2 GB file, under 6 GB RAM) for stage label and issue extraction | optional query help; no answer drafting |
| GPU, 4 GB VRAM | Qwen 2.5 3B or Phi-4 mini fully on GPU: 1 to 5 seconds per call | stage label, issue extraction; answer drafting only behind the deterministic citation check and marked as experimental |
| GPU, 8 GB VRAM or more | 7B to 8B models fully on GPU | not measurable on this machine at full offload; section 3 reports partial offload |

Deployment needs: one runtime executable and one model file per model, no Python at inference, no network. Model licences differ by model and by size, and some restrict use. Research did not verify them. Engineering must confirm the licence of the exact files before bundling any model.

## 6. Limits

- One run per model, one quantisation, one prompt per task. Different prompts could change the ordering.
- 60 questions by one AI author. Intervals are wide. Nothing here generalises beyond these sets.
- Abstention was tested with one kind of irrelevant evidence.
- The 4 GB card cannot hold a 7B or 8B model. Speeds for those are for partial offload on this machine only.
