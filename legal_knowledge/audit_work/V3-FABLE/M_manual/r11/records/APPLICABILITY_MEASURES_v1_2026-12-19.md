# Applicability measures v1 (owner direction 7 on PD-A-01, 19 December 2026), frozen before any judgement

**Status:** method frozen. Results are recorded separately when produced. This replaces the single misleading-provision measure proposed at c21c931f.

**The four measures (per site, per question set)**

| Measure | Definition |
| --- | --- |
| Missing applicable | Keyed AA and AR provisions not shown in any shown item (section-level, gate_sec2 rule), as a count and a share of keyed. |
| Misleading | Shown items judged MISLEADING, per 100 shown items, overall and within the first six, broken down by dimension: rank, personnel_category, service, jurisdiction, proceeding, temporal, exception, other. |
| Irrelevant | Shown items judged IRRELEVANT, per 100 shown items, overall and within the first six. |
| Useful context | Shown items judged CONTEXT, per 100 shown, together with APPLICABLE items per 100 shown. |

Shown items marked uncertain (applicability depends on an unstated fact) are reported separately. They are where the owner asked for contextual qualification rather than exclusion.

**Oracle and blinding**
- Every (question, shown passage) pair from every site under comparison is pooled and de-duplicated.
- Pairs are judged once each, under a frozen rubric (RUBRIC_v1, sha256 ef34625b…). The judge never sees which site showed a passage.
- New sites add only their new pairs, judged under the same rubric.
- Pair set v1: 917 pairs from D6, L1+F1 and R3 on the 104 development items (sha a826ebb1…). The judges are AI readers working in 6 batches by question. This is AI judgement, not legal review.
- The keys define "applicable" only for the missing-applicable measure. The judges do not see the keys.

**Integrity**
- A seeded 10% of pairs will be judged a second time by a separate reader, to report agreement.
- Disagreements are reported, not silently resolved.
- No mechanism under test may use these judgements.
