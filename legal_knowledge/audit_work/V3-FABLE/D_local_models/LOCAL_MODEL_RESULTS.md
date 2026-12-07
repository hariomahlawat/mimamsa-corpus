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

## 2. Results: three 3B-class models, fully on the 4 GB GPU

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

Gemma 3 4B fits the GPU fully. The 7B and 8B models do not fit 4 GB of VRAM, so 20 layers ran on the GPU and the rest on the CPU. The two CPU-only runs used 8 questions and are for timing only; their quality figures are not reported.

| Measure | Gemma 3 4B, GPU | Qwen 2.5 7B, 20 layers on GPU | Llama 3.1 8B, 20 layers on GPU |
| --- | --- | --- | --- |
| File size, GB | 2.32 | 4.36 | 4.58 |
| Peak RAM, MB | 8,330 | 6,016 | 7,006 |
| Peak VRAM, MB | 2,879 | 3,573 | 3,645 |
| Seconds per call: stage label | 1.8 | 2.7 | 7.8 |
| Seconds per call: issues | 6.2 | 16.7 | 19.7 |
| Seconds per call: selection from contents | 2.4 | 8.1 | 8.5 |
| Seconds per call: answer draft | 9.7 | 15.5 | 18.8 |
| **Stage** accuracy | 0.73 | 0.72 | 0.75 |
| **Terms**: model terms only (glossary alone is 0.55) | 0.55 | 0.51 | 0.38 |
| Terms: glossary + model terms | 0.65 | 0.63 | 0.53 |
| Terms: gain over glossary alone (95% interval) | +0.10 (0.02 to 0.19) | +0.09 (0.02 to 0.16) | −0.02 (−0.12 to 0.07) |
| **Issues**: valid JSON, all fields | 1.00 | 1.00 | 1.00 |
| Issues: recall@10 with issues added (plain query 0.41) | 0.54 | 0.53 | 0.52 |
| **Selection** from contents: recall@8 | 0.25 | 0.12 | 0.45 |
| Selection: items returned outside the author's lists (of about 8) | 7.1 | 7.3 | 6.3 |
| **Consequential** requirements: recall@8 | 0.14 | 0.18 | 0.09 |
| **Answer**: declined (of 60) | 9 | 17 | 15 |
| Answer: declined although the primary provision was supplied (of 41) | 4 | 7 | 8 |
| Answer: declined where it was not supplied (of 19) | 5 | 10 | 7 |
| Answer: answers citing a supplied primary provision | 0.97 | 0.82 | 0.85 |
| Answer: share of citations pointing to a supplied passage | 0.99 | 1.00 | 0.99 |
| Answer: citations to passages not supplied (total) | 5 | 0 | 1 |
| **No-evidence** test: declined (of 60) | 27 | 43 | 35 |

CPU only (6 threads, no GPU layers, 8 questions):

| Seconds per call | Llama 3.2 3B, CPU | Llama 3.1 8B, CPU | For comparison: 3B on GPU |
| --- | --- | --- | --- |
| Stage label | 1.8 | 4.3 | 1.3 |
| Terms | 11.6 | 22.3 | 2.2 |
| Issues | 17.7 | 33.4 | 4.1 |
| Selection from contents (prompt cached after the first call) | 11.3 | 21.3 | 2.1 |
| Answer draft | 15.2 | 25.0 | 6.2 |
| Peak RAM, MB | 5,515 | 7,120 | 5,830 |

Partial offload gave the 8B model little: it was only about a quarter faster than CPU alone on generation, and slower on the short stage call.

## 4. Reading

1. **Search terms: the glossary remains the default, but two models add to it.** Model terms alone never beat the fixed glossary (0.33 to 0.55 against 0.55). Added to the glossary, Gemma 3 4B and Qwen 2.5 7B gave +0.10 and +0.09 with intervals that exclude zero; the three 3B-class models and the 8B model gave nothing. This is one question set and one run, so it justifies an optional step behind a flag, not a default.
2. **Stage classification is the most dependable use.** 57% to 65% for the 3B-class models and 72% to 75% for Gemma 3 4B and the larger models, in one to three seconds on the GPU. The label is good enough to drive stage completion (`D_graph/CANDIDATE_GRAPH_FINDINGS.md`).
3. **Structured issue extraction is reliable in form.** JSON was valid in 98% to 100% of calls for every model. Adding the issues to the query raised recall@10 from 0.41 to 0.52 to 0.54 for every model except Llama 3.2 3B. That is no better than the glossary alone (0.55); issues plus glossary was not measured.
4. **Picking provisions from the contents list is not usable.** The best model (Llama 3.1 8B) reached recall@8 of 0.45 with six wrong picks of eight; the others 0.07 to 0.25. Retrieval does this better and cheaper. Naming consequential requirements was worse still (0.07 to 0.18 for every model).
5. **No model is a safeguard against unsupported answers.** Given only irrelevant passages, the models declined in 0% (Llama 3.2 3B), 45%, 45%, 58%, 60% and at best 72% (Qwen 2.5 7B) of cases. The best model still answered from irrelevant evidence in 17 of 60 cases. Models that decline more also decline more often when the right provision is in front of them (7 to 15 of 41). The no-answer rule must be deterministic: no answer text unless a supplied passage is cited and the citation resolves, and no answer when retrieval finds nothing above threshold.
6. **Citations mostly stay within the supplied passages** (92% to 100%), but five of six models produced at least one citation to a passage they were not given. A program must verify every citation.
7. **Bigger is not uniformly better here.** Gemma 3 4B matched or beat the 7B and 8B models on stage, terms, issues and answer citation, at a quarter to a half of their latency on this machine. The 8B model was best only at selection from contents.
8. **Review of candidates by a local model** (the cross-model diversity question) was not tested as a task. Given points 4 and 5, a model of this size is unlikely to be a useful adversarial reviewer of legal statements; any such use needs its own seeded-error test first.

## 5. Practical configurations

| Machine | Configuration | What it gives | Measured speed |
| --- | --- | --- | --- |
| Any (deterministic fallback, no model) | lexical and embedding retrieval, fixed glossary, printed cross-references, candidate graph, citation checks | every core function. This is the default path and must keep working with no model present | no model latency |
| CPU only, 8 GB RAM | no language model | the fallback | |
| CPU only, 16 GB RAM | a 3B-class model for the stage label only | optional stage completion | about 2 seconds for a stage label; 12 to 18 seconds for anything longer, which is too slow for interactive use |
| GPU, 4 GB VRAM | Gemma 3 4B fully on GPU (2.9 GB VRAM, 8.3 GB RAM); Qwen 2.5 3B where RAM is tight (2.3 GB VRAM, 5.7 GB RAM) | stage label; optional term expansion on top of the glossary; issue extraction; answer drafting only behind the deterministic citation and no-answer checks, marked experimental | 2 to 10 seconds per call |
| GPU, 8 GB VRAM or more | 7B to 8B fully on GPU | not measured: this machine cannot hold them. At partial offload they took 8 to 20 seconds per call and were not better than Gemma 3 4B on most tasks | to be measured on such a machine |

Deployment needs: one runtime executable and one model file per model, no Python at inference, no network. Model licences differ by model and by size, and some restrict use. Research did not verify them. Engineering must confirm the licence of the exact files before bundling any model.

## 6. Limits

- One run per model, one quantisation, one prompt per task. Different prompts could change the ordering.
- 60 questions by one AI author. Intervals are wide. Nothing here generalises beyond these sets.
- Abstention was tested with one kind of irrelevant evidence.
- The 4 GB card cannot hold a 7B or 8B model. Speeds for those are for partial offload on this machine only, and their quality at Q4 quantisation may differ from full precision.
- CPU-only runs used 8 questions: timing only.
