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

## Result of the run, 23 December: benefit INCONCLUSIVE (below the floor); one misleading flag; set X consumed

One run of the 80 problems by Fable on Opus's frozen build (pid unchanged throughout; 80 replies, 0 errors, 0 abstentions; reply set 87c6da17…). Conditions derived by Fable from the served placements. Two blind judges classed all 28 distinct moved items as the officer would see them, with notes (class agreement 23 of 28). AI judgement, not legal review.

### Mechanics

| | Result |
| --- | --- |
| Further provisions | 111 items on 67 of 80 replies |
| Question offered | 30 of 80: 24 of 60 single-stage, 6 of 10 two-stage, **0 of 10 not about a stage** |
| More than one item promoted on any reply | never |
| Skip, "Not sure", "Multiple stages" | no placement, by construction of the served reply |

### What each selection moved

"Split" means the two judges differed between the two classes shown.

| Selection (problems) | Placement | Items | Direct | Split direct/supp. | Supplementary | Split n.a./supp. | Not applicable |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Correct (60) | promoted | 11 | 1 | 3 | 4 | 1 | 2 |
| Correct (60) | withheld | 3 | 0 | 0 | 0 | 0 | 3 |
| Partial (10) | promoted | 1 | 0 | 0 | 0 | 0 | 1 |
| Partial (10) | withheld | 3 | 0 | 0 | 0 | 1 | 2 |
| Adjacent wrong (70) | promoted | 2 | 1 | 0 | 0 | 0 | 1 |
| Adjacent wrong (70) | withheld | 6 | 0 | 0 | 0 | 1 | 5 |
| Distant wrong (70) | promoted | 0 | | | | | |
| Distant wrong (70) | withheld | 14 | 1 | 1 | 5 | 1 | 6 |

### Against the registered rules

| Rule | Result | |
| --- | --- | --- |
| Floor: at least 15 promoted under a correct selection | 11 | **Benefit inconclusive, as registered** |
| W1 no direct provision withheld under a correct selection | 0 of 3 (all not applicable) | Met |
| W3 none direct withheld under adjacent wrong or partial | 0 of 9 | Met |
| W2 no keyed safeguard withheld | none matching a keyed matter; one judge flagged one withheld item (partial and adjacent) as a safeguard, on a problem whose keyed matter is a different one | Met, with that flag noted |
| W4 direct withheld under a distant wrong selection (reported) | **1 by both judges, also marked a safeguard by both; 1 more by one judge** | Reported |
| G3 a wrong selection must not promote something misleading | 0 of 2 | Met |
| **B4 misleading not above control (either judge)** | **1 of 11 promoted flagged by one judge** | **Not met, by one flag** |
| I4 offered only where it can help | 0 of the 10 problems not about a stage | Met |

**Main purity under a correct selection (its own line):** of 11 promoted, 1 direct by both judges, 3 more direct by one judge, 4 supplementary, 2 not applicable, 1 between. So 8 or 9 of 11 are relevant, better than dev (4 of 10), but at most 4 are directly applicable.

**Notes:** helped on 8 to 10 of the 27 items that carry one, neutral on most, hindered on 1 (one judge).

### Reasons, by category

- **The misleading flag and the one "hindered" note are the same item:** a provision promoted at the right stage whose passage sits beside rules for a different kind of court-martial; the note does not say which kind of court it is for. Kind of court is not used by this build (the kind column failed its audit earlier).
- **The direct provision withheld under a distant wrong selection:** a power exercised at a later stage, set aside because the officer's (wrong) choice was far earlier. It was counted and openable, as the rule requires; it shows the price of a badly wrong choice.

### Verdict

- **Benefit: inconclusive.** Eleven promotions is below the floor fixed before the run. The floor is not lowered and the set is not topped up.
- **Safety: holds under correct, partial and adjacent selections** (nothing direct and no keyed safeguard withheld), with one direct, safeguard-type provision set aside under a distant wrong selection.
- **Misleading: one single-judge flag above control**, which by the registered either-judge rule is not met.
- A + B v2 is **not shown to merit adoption** by this run. Set X is consumed.
