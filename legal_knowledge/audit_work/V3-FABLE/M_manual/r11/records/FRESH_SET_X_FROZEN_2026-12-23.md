# Fresh sealed set X: frozen before any run

**Date:** 23 December 2026. **Owner of the set:** Fable (independent reviewer). **Purpose:** the single adoption test of the optional stage question combined with applicability notes (arm A + B v2), under CLARIFICATION_EVAL_PLAN_PC_2026-12-23.md. AI-authored evaluation material, not legal review. Sealed from Opus: aggregates only are shared.

## Contents

- 80 Army problems written by a separate agent that saw only a list of existing scenario openings to avoid. Each is a short narrative (66 to 86 words) ending in one to three plain questions. No section or rule numbers.
- **Mix, fixed before writing:** 60 state one procedural stage in ordinary words (5 for each of the twelve stages); 10 span two stages; 10 are not about a stage.
- **Class of person concerned:** other ranks 22, NCOs 18, officers 14, JCOs 12, recruits 4, civilians 4, warrant officers 3, mixed 3.
- **Sealed key per problem:** correct choice, all correct stages, the partial choice for two-stage problems, one adjacent wrong and one distant wrong choice, class of person, and whether the answer turns on a safeguard, exception, limit or remedy from another stage (16 problems: 6 single-stage and all 10 two-stage).

## Hashes

| File | sha256 |
| --- | --- |
| FRESH_PROBLEMS_X.json | 72048aa83dc1f0619f2f1a030d11d5ae7beff3c134d887f536fe3c0e601dedc6 |
| FRESH_PROBLEMS_X_key.json | 0c1c61b685910ce8fda7b1704e599a8296f2d73bc78cd3abe634280379cd7b31 |
| x_ask.py (ask script) | 09752514229f32fe… |

Checksums verified after writing.

## Input length

All 80 problems are between 492 and 633 characters; none exceeds the build's 1,000-character limit, so none will be refused. This set therefore gives no evidence on the limit either way.

## Run registration (before any run)

- **Build:** Opus's FREEZE_X_AB2 (bin-A4g; page script ed756291…; stage table v2 e436e9dd…; notes file 41a3ebe1…, verified by Fable as the 333 notes of the audited conditions table a14fab06…, identical). Control AG1c is inside the same replies.
- **One run** of the 80 problems by Fable; replies and the server log stay in the sealed folder. Conditions (correct, adjacent wrong, distant wrong, partial, "Multiple stages", "Not sure", skip) are derived from the served placements by Fable's own derivation.
- **Judging:** two blind judges class every moved item, shown with its notes as the arm shows it (direct, supplementary, not applicable; safeguard; would mislead if prominent). For the 16 problems whose key marks another stage's safeguard as mattering, the judges' safeguard flag on any withheld item is checked against the key.
- **Pass rules:** exactly those of the plan and its Amendment 1 (I1 to I4, B1 to B4, W1 to W5, G1 to G3), unrelaxed. Misleading counts if either judge flags it, as for earlier arms. Main purity (how many promoted items are direct, supplementary and not applicable) is reported on its own line.
- **Minimum for a verdict:** if fewer than 15 items are promoted under a correct selection, the result is reported as inconclusive on benefit, whatever the counts; the safety rules (W, G, I) are still judged.
- Set X is consumed by this run.
