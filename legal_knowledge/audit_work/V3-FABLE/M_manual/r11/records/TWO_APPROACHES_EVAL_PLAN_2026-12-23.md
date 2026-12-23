# Evaluation plan: implicit legal relationships (approach A) and everyday-to-legal vocabulary (approach B)

Fable, 23 December 2026. This plan is registered before any mechanism exists and before set W is seen by anyone but its writer. It implements owner directions 3–7.

## Arms

All arms are served on the same binary, one at a time. Set W is asked once per arm. Logs go unread to holdback10/logs.

| Arm | Content |
| --- | --- |
| CTL | The development reference at the time of the run (CAND-3 plus IL3 by owner exception) |
| A | CTL + the implicit-relations mechanism |
| B | CTL + the vocabulary mechanism |
| A+B | Both mechanisms together |

## Constraints on both mechanisms (owner items 4, 5 and 8)

- **Original searches preserved.** The control's result list must be an identical prefix of every arm. Added material is appended, or shown under a separate "Further provisions" heading.
- **No guessed facts.** Inferred issues and translated terms are research hypotheses. No added text may assert a fact not in the question, or a legal conclusion. Notes may only say why an item is shown.
- **Generality.**
  - Mappings come from source text, the existing graph or MIML assets, or general legal usage.
  - Nothing is built from dev issue keys, from the 30 unretrieved items, or from set W.
  - Opus records the provenance of every mapping row.
- **Offline.** No runtime generative LLM and no network.

## Development

- Dev development may use the 104 dev questions, but not the 30 items' keys.
- Each arm must first meet BURDEN v1 and DEV-REACH v1.1 on dev without losses before it is served for W.

## Measures on W

- **Coverage:** keyed AA/AR/AFT provisions found at @6, @10 and @all.
  - Reported per route (implicit, everyday, explicit) and per dimension.
  - Exact provision-level crediting, from Opus's unit logging where it is available, else devreach crediting.
- **Burden:** BURDEN v1 (fire rate, added items and characters, unit and text duplicates).
- **Latency:** median and 95th-percentile ms per question, from each reply's timings_ms. Each arm against CTL.
- **Judged:** a blind pairwise tail judgement of each arm against CTL, by two judges. Each judge gives, per checklist item, identifiable and misleading. For each added passage the judge also gives an irrelevant flag.

## Pass rules (per approach, judged independently)

| | Approach A | Approach B |
| --- | --- | --- |
| **Target** | Implicit-route items found @all rise by at least 10% of the creditable implicit items | Everyday-route items found @all rise by at least 10% of the creditable everyday items |
| **Displacement** | 0 keyed losses at @6/@10; identical prefix | same |
| **Misleading** | not higher than CTL (judged) | same |
| **Irrelevant** | at most 25% of added passages | same |
| **Text duplicates** | at most 10% of added passages | same |
| **Latency** | median rises by no more than 30% and by no more than 3,000 ms | same |
| **Losses** | judged gains ≥ judged losses | same |

- **A+B** is reported against CTL and against the better single arm. To be adopted, it must pass all rules and must not be lower than that arm on coverage, nor higher on misleading.
- **No post-hoc changes.** Narrow failures go to the owner.
- **Set W** is consumed after one run of the four arms.

## Amendment 1 (owner decision PD-W-01, 23 December 2026), made before any run on W

**Why.** The original rule capped irrelevant additions at 25%. That figure was set before any irrelevance data existed. Dev judging since shows every appended lane adds material judged 77–94% irrelevant to the particular question, and the control's own tail (places 7 onwards) is about 80%. The owner chose to amend the rule. No arm has been run on W.

**Rule replaced.** "Irrelevant added ≤ 25%" becomes both of:
1. **Relative irrelevance.** The share of the arm's added passages judged irrelevant must be no higher than the share of the control's tail passages (places 7 onwards) judged irrelevant, both taken from the same blind packets and the same two judges.
2. **Separate presentation.** The arm's additions are returned in a separate field shown under a collapsed heading, and the main list is identical to the control's (items, order, notes and disclosures) on every problem.

**Unchanged.** Every other pass rule, the arms (CTL, A, B, A+B), the thresholds (A at least 10 implicit items; B at least 4 everyday items), the single run, and the judged measures. The irrelevant counts are still reported in full.

**Reach crediting with a separate field.** "@all" counts the main list plus the further-provisions field. "@6" and "@10" count the main list only, so they must equal the control's.

## Amendment 2 (owner direction on coverage and precision, 23 December 2026), made before any run on W

Item 1 of Amendment 1 (irrelevance no higher than the control's own tail) is **replaced by criterion RB1** (RELEVANCE_BURDEN_CRITERION_RB1_2026-12-23.md): precision of additions at least 40%, at most 3 irrelevant added passages per item gained, main-list burden within 10%, at most 3 collapsed items, and overall irrelevant share within 2 points of the control. Item 2 of Amendment 1 (separate collapsed field, main list identical) stands.

An arm is served on W only after it meets RB1 on dev. On W each of A, B and A+B must meet RB1 as well as the other registered rules. No arm has been run on W.
