# Research survey: what is demonstrated, 2023 to late 2026

**Produced by:** an independent research subagent with web access, 6 December 2026. Condensed here; not re-verified by the lead author.

**Verification marks.** **[F]** the subagent fetched the paper and read the figures. **[S]** search-result snippet only; check at source before quoting in a decision record.

**Scope warning.** Almost every figure is from US, EU or general-domain data. The Indian evidence covers tax, criminal and general Supreme Court material. None is military law. Rows marked "no benchmark" are engineering judgement, not results.

## 1. Legal RAG reliability

| Source | Result | Mark |
| --- | --- | --- |
| Magesh et al. 2025, "Hallucination-Free?", J. Empirical Legal Studies, arXiv 2405.20362 | Commercial legal research tools hallucinated between 17% and 33% of the time | F |
| Dahl et al. 2024, "Large Legal Fictions", arXiv 2401.01301 | Closed-book hallucination 69% to 88% on verifiable US case questions | S |
| Pipitone and Houir Alami 2024, LegalBench-RAG, arXiv 2408.10343 | Best precision@8 4.36%, recall@8 26.3%, recall@64 62%; a reranker did not help. The paper has internal inconsistencies | F |
| Joshi et al. 2024, IL-TUR (ACL) | Indian tasks: legal NER 48.6 strict F1; rhetorical roles 69.0 macro-F1; statute identification 28.1; prior-case retrieval 39.2. GPT-4 prompting scored 37 to 38 on rhetorical roles | F |

No Indian-law study measuring hallucination rate was found. A 50-question set is too small to estimate a rate.

## 2. GraphRAG

| Source | Result | Mark |
| --- | --- | --- |
| Han et al. 2025, "RAG vs. GraphRAG", arXiv 2502.11371 | Plain RAG beat GraphRAG on single-hop QA (68.2 vs 65.4 F1) and lost on multi-hop (65.8 vs 71.2 accuracy). Only about 65% of answer entities survived into the LLM-built graph | F |
| Gutiérrez et al. 2025, HippoRAG 2 (ICML), arXiv 2502.14802 | Self-reported: 59.8 F1 vs 57.0 for a strong dense retriever; GraphRAG 49.6; LightRAG 6.6. Indexing 11,656 passages cost 115.5M input tokens for GraphRAG | F |
| Zeng et al. 2025, arXiv 2506.06331 | After correcting evaluation bias, GraphRAG's gains over naive RAG shrink or vanish | S |

LLM-extracted graphs lose facts and add noise. A human-curated taxonomy and a citation graph are a different asset.

## 3. Rhetorical roles (speaker and role attribution)

| Source | Result | Mark |
| --- | --- | --- |
| Kalamkar et al. 2022 (LREC), arXiv 2201.13125 | 354 Indian judgments. Weighted F1 0.79. Per class: analysis 0.83, petitioner argument 0.62, respondent argument 0.55, ratio 0.54, precedent not relied on 0.00. Human agreement kappa 0.59 | F |
| Modi et al. 2023, SemEval LegalEval, arXiv 2304.09548 | Best weighted F1 0.859; petitioner and respondent confusion noted | F |

The classes that matter most here (ratio, party submission, precedent distinguished) are the weak ones, and the human ceiling is low. No test of 2025 to 2026 frontier models on this task was found.

## 4. Overruling and citation treatment

| Source | Result | Mark |
| --- | --- | --- |
| "Do LLMs Truly Understand When a Precedent Is Overruled?", JURIX 2025, arXiv 2510.20941 | 236 US Supreme Court pairs over full opinions: best models 71% to 73% | S |
| Demir and Canbaz 2026, arXiv 2605.17691 | Negative-treatment classification 79.1% coarse, 67.7% fine-grained | S |

Nothing covers Indian courts or implied and partial overruling.

## 5. Claim verification

| Source | Result | Mark |
| --- | --- | --- |
| Tang et al. 2024, MiniCheck (EMNLP), arXiv 2404.10774 | Balanced accuracy: GPT-4 75.3, MiniCheck 74.7, AlignScore 70.4 | F |
| Gao et al. 2023, ALCE, arXiv 2305.14627 | NLI citation metric agrees with humans 85% on recall, 78% on precision; cannot detect partial support | S |

Entailment checkers are right about three times in four. No published measurement of deterministic quote-match pipelines was found; that control is argued from structure.

## 6. Agreement between models, and confidence

| Source | Result | Mark |
| --- | --- | --- |
| Kim et al. 2025, "Correlated Errors in LLMs" (ICML) | Across 350+ models, when two are both wrong they agree 60% of the time; more accurate models correlate more | S |
| Smit et al. 2024 (ICML); Zhang et al. 2025, arXiv 2502.08788 | Multi-agent debate does not reliably beat single-agent self-consistency | S |
| Xiong et al. 2024 (ICLR), arXiv 2306.13063 | Verbalised confidence is overconfident; failure-prediction AUROC about 63% | S |
| Mohri and Hashimoto 2024 (ICML) | Conformal claim filtering raised correctness from 30% to 80%, with marginal guarantees that break under distribution shift | S |

## 7. Representation and temporal storage

- **Akoma Ntoso:** in production in Italy, the EU and the UK [S]. Useful for identifier and point-in-time conventions.
- **LegalRuleML, LKIF:** no production deployments found.
- **Catala:** encoded French family-benefit law and found a bug in the official implementation (Merigoux et al., ICFP 2021) [S]. Suits arithmetic rules, not open-textured doctrine.
- **PostgreSQL 18:** ships application-time `WITHOUT OVERLAPS` keys; no native system-versioning [S].
- **XTDB 2:** generally available June 2025 with full bitemporality [S].

## 8. Local retrieval models

- BM25 remains hard to beat on long legal text; fusing with dense retrieval raised recall from 0.578 to 0.649 in COLIEE 2026 [S].
- BGE-M3 (567M parameters): Hindi-BEIR nDCG@10 46.2 [S].
- Reranker and CPU latency figures were not verified.

## Summary

| Technique | Evidence | Recommendation |
| --- | --- | --- |
| BM25 plus dense hybrid, fused | Strong | Adopt now |
| Curated taxonomy and citation graph as filters and expansion | No benchmark | Adopt and measure |
| Verbatim-span propositions with exact-match check | No benchmark; structural | Adopt now |
| Rule-based abstention (status, date, no support) | No benchmark; deterministic | Adopt now |
| PostgreSQL valid-time ranges plus append-only history | Strong, mature | Adopt now |
| Cross-encoder reranker | Moderate; one null result on legal text | Pilot on the golden set |
| Rhetorical-role tagging | Strong coarse, weak on ratio and arguments | Pilot as a candidate signal; never a gate |
| Automated treatment detection | Moderate, 70% to 80% | Pilot as an edge proposer |
| Entailment checker for paraphrase | Strong at its level, about 75% | Pilot as a secondary filter |
| Rules-as-code for computable provisions | Moderate, narrow | Pilot on two or three arithmetic rules |
| LLM-built GraphRAG, LightRAG, RAPTOR | Weak to negative | Avoid |
| Model panels or debate as validation | Strong negative | Avoid as validation; keep for triage |
| Verbalised confidence for abstention | Strong negative | Avoid |
| LegalRuleML, LKIF | None | Avoid |
| XTDB or a second database | Moderate | Defer |
| Conformal filtering | Moderate | Defer; needs a large calibration set |
