# Research-view evidence: mkr3d against exp18d on development case studies and questions (19 December 2026)

Fable measured this under owner decision PD-SEG-01, item 6. The decision was relayed by Opus from the owner's own message.

Generative answers are off (PD-AI-02), so this measures the evidence the research view shows. It does not grade generated prose.

## Scope

- **Development material only.** Formal acceptance sets were not run.
- **Sets:**
  - the 40 case studies (cases.json, keyed by cases_key.json);
  - the 64 decomposition questions (Z set, frozen 17 December).
  - Both have been seen before, so they are development sets, not acceptance sets.
- **Sites:**
  - 5396: mkr3d.
  - 5397: exp18d, the development reference under PD-SEG-01, pending Codex.
  - Each site was queried from its own process.
- **Repeatability:** a second run on 5396 gave identical evidence for all 104 items, so the research view is deterministic and the differences below are build effects.

## Results

The score counts expected Army Act or Army Rules provisions from the keys found among the shown evidence items.

| Set | Expected provisions | mkr3d @3 / @6 | exp18d @3 / @6 |
| --- | --- | --- | --- |
| Case studies (40) | 176 | 23 / 27 | 23 / 31 |
| Z questions (64) | 160 | 43 / 52 | 45 / 52 |

Other measures:
- **Abstentions:** none on either site.
- **Service notes and code-change notes:** unchanged (3 and 17 service notes; a code-change note on every item).
- **How many items change:** 78 of the 104 show a different evidence set, even though exp18d changes only corrected Gazette, Entitlement Rules and AFT pages. Most changed items swap one or two Army Act, Army Rules or Regulations pages. The likely cause is corpus-wide statistics (passage count and average length), not the corrected pages themselves. This is not yet tested.
- **Movement in expected-provision hits at @6:**
  - Gains: C01, C12, C16, C19, C27, Z08, Z37.
  - Losses: C21, Z40, Z62.

## Reading

- **On these keys**, exp18d is neutral to mildly positive: +4 at @6 on the case studies, +2 at @3 on Z, and no net loss.
- **Effects are spread across the corpus:** many unrelated questions show a different evidence page. Changes to corrected text therefore need to be judged on development question sets, not only on probes of the pages they touch.
- **Limit of the keys:** they list Army Act and Army Rules provisions only. Evidence from Regulations, Entitlement Rules or judgments counts as irrelevant here, even where it is useful.
- **Not measured:** procedural usefulness, status and date labels, and missing-information prompts. These need case-by-case reading.
- **Label:** this is self-audit by the evaluator, not independent verification.
