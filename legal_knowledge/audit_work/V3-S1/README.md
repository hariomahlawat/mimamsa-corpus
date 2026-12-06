# V3-S1 — application search baseline (roadmap S1), partial

**Status:** S1 measured; S2 and S3 not started (session usage limit). Development query files only; figures are counts on small single-author sets, not accuracy rates.

**What was measured:** the application's `SearchService` (app/b1), in-process, with Mimamsa.Web defaults (memory engine, provision-heading boost on, no semantic layer, no reranker, no service preference, no eligibility fence). Index: a new private dev site imported from the MKR-1 full dev bundle `R16-real-full-f8a46dfa-20261205-d4b30c9c` (4,302 documents, 266,832 passages). Code commit: recorded in `S1_BASELINE.json` (`code_commit`); search code unchanged — only an unused `ProvisionSegmenter` and the harness `app/b1/bench/RetrievalEval` were added.

## Judgments (A2_retrieval/dev_queries.json)
| Class | Queries | First relevant at rank 1 | Any in top 10 | Any in top 20 | None in top 100 | MRR |
| --- | --- | --- | --- | --- | --- | --- |
| Situation | 30 | 2 | 21 | 25 | 2 | 0.269 |
| Name | 8 | 7 | 8 | 8 | 0 | 0.906 |

Research plain BM25 (whole documents) for comparison: situation 14 / 23 / 27; name 3 / 7 / 7. The app is passage-level; on situation queries Acts, Rules and High Court passages often take rank 1. The one name failure is RN03 "Dharamvir Singh v Union of India" (rank 4) — the S2 target.

## Provisions (M_manual/retrieval/dev_questions.json, 36 questions, 122 gold elements)
Method: passage results with type filter act+rules; each Army Act / Army Rules passage attributed to every provision it overlaps.
Gold found: 29 at 5, 43 at 10, 57 at 20; first gold at rank 1 for 12 questions; MRR 0.466 (mean recall 0.27 / 0.35 / 0.47). Research "lexical, legal text" was 0.27 / 0.35 / 0.47.

Latency (in-process, shared host, indicative): judgments p50 49 ms, p95 146 ms; provisions p50 25 ms, p95 67 ms.

## Known issues / next
- Segmenter: Army Act 196 units, Army Rules 215 units, no numbers missing; but the `omitted` flag does not fire for Rules printed "Omitted vide"/"Cancelled vide" (rules 25, 172–176) — fix before S3 and S5.
- S2: exact case-name/citation/court/provision fields; acceptance all 8 name queries at rank 1 (RN03 outstanding).
- S3: provision index built on `ProvisionSegmenter` (separate provision result list; notes field behind a flag pending M3).
- C1 (Army Rules split) runs in a sibling session; S3 should reuse its records if they land first.
