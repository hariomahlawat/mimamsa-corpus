# R1.1 retrieval: research agent statute lane

Development benchmark only. The sets are `legal_knowledge/audit_work/V3-S1/queries/` (`dev_queries.json`, 38 judgment queries; `dev_questions.json` SET1, 36 questions and 122 gold provisions; `dev_questions_set2.json` SET2, 60 questions and 112 primary gold provisions). No protected evaluation material was used. The sets were not edited.

## What was measured

`SearchService.AgentCandidates` supplies the Ask (research agent) evidence candidates: a statute lane taken from the provision index, interleaved with the plain passage ranking. The agent asks for `HitsPerQuery` = 8 candidates per planned query (`ResearchAgentOptions`). RetrievalEval now has an `agent_candidates` method that scores those 8 candidates. For a provision question, each Army Act or Army Rules passage among them counts for its provision. For a judgment query, it records the rank of the first passage from a relevant judgment.

Site: the RC-3 site, read-only (generation `R16-mkr2g-0be2b74d-20261215-21b41146`). Flags: `s2,s3`. `r1lane` gives the R1 lane shape.

## Finding

In R1 the lane held max(2, k/3) = 2 of the 8 candidates, and it took the opening **two** passages of each provision. In practice both lane slots came from the single top provision. A second relevant provision, such as the rule that goes with a section, did not reach the agent. The change keeps the lane size and takes **one** opening passage per provision. The lane then carries two different provisions. The lane scans up to max(6, 2 x lane) provisions.

## Results (8 candidates, before → after)

| Set | Gold found | Mean recall | MRR | Questions with no gold |
| --- | --- | --- | --- | --- |
| SET1 (36 q, 122 gold) | 27 → **31** | 0.248 → **0.274** | 0.394 → **0.401** | 17 → **16** |
| SET2 (60 q, 112 gold) | 14 → **21** | 0.136 → **0.231** | 0.144 → **0.198** | 47 → **39** |

Judgment queries (38): a relevant judgment's passage within the first 6 candidates (the agent's `MaxEvidence`) in 20 before and 20 after. Some relevant judgment among the 8 candidates in 23 before and 23 after. Six queries' first relevant passage moved down one place (for example 3 → 4). None left the first six.

Per question: SET1 improved 2, worse 0. SET2 improved 8, worse 1 (NQ24, one gold provision lost).

Other shapes were tried on SET2. "Lane d-m-p" means max(m, k/d) lane passages, with p passages from each provision.

| Shape | Gold found | Judgment queries with a relevant judgment among the 8 candidates |
| --- | --- | --- |
| 3-2-2 (R1) | 14 | 23 |
| **3-2-1 (adopted)** | **21** | **23** |
| 3-3-1 | 28 | 22 |
| 2-3-1 | 29 | 20 |

The larger lanes recall more provisions but cost judgment queries. Those were not adopted. A larger lane is a product trade-off for the owner, not a measurement question.

## Limits

- This scores retrieval candidates only. The agent's later selection, its quotation choice and the verifier are unchanged and not measured here.
- The gold sets are development material written during V3-S1. They are not independent oracles for acceptance.
- The search page, the glossary (still off) and the R1 web defaults are unchanged.

## Reproduce

```
dotnet run -c Release --project app/b1/bench/RetrievalEval -- --site <SITE> --judgment-queries legal_knowledge/audit_work/V3-S1/queries/dev_queries.json --provision-questions legal_knowledge/audit_work/V3-S1/queries/dev_questions_set2.json --out after.json --label after --flags s2,s3 --repeat 1
```

For "before", add `r1lane` to `--flags`. For a scan, add `laneD-M-P`. Runs: `runs/`.
