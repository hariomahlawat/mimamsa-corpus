# Relevance and reading-burden acceptance criterion RB1, 23 December 2026

**Owner direction (23 December, verbatim in part).** "Future retrieval improvements must be evaluated on both coverage and precision. An experimental change that retrieves additional correct provisions by flooding the officer with substantially more irrelevant information should not qualify for adoption solely because it preserves existing results. Establish an explicit relevance and reading-burden acceptance criterion before further promotion."

**Status.** Established by Fable under that direction, before any further promotion and before any run on sealed set W. The thresholds are Fable's and are open to amendment by the owner. They are not tuned to pass any current arm: on the dev evidence below, no arm that adds passages passes as built.

## What RB1 applies to

Any change that shows the officer additional passages, whether in the main list or under a collapsed heading. It applies in addition to the existing rules (coverage gain, no keyed losses, misleading not higher, duplicates, latency). Changes that add only a note to a passage already shown are outside RB1 and stay under the false-qualification rule.

## The rules (all must hold)

Measured by two blind judges on the packets of every question whose result differs from the control.

| Rule | Requirement |
| --- | --- |
| RB1-1 Precision of additions | At least **40%** of the added passages are judged relevant to the question asked. |
| RB1-2 Cost of a gain | No more than **3** irrelevant added passages for each checklist item gained. |
| RB1-3 Main-list burden | Median shown characters per question in the main list rise by no more than **10%** over the control. Anything beyond that goes under a collapsed heading. |
| RB1-4 Collapsed heading | At most **3** items per question, and RB1-1 and RB1-2 still apply to them. |
| RB1-5 Overall precision | The irrelevant share of everything shown (main list plus collapsed) is no more than **2 percentage points** above the control's. |
| RB1-6 Sufficiency | Preserving existing results is necessary and never sufficient. An arm that meets coverage but fails any of RB1-1 to RB1-5 is not promoted. |

**Why these figures.** The control's own tail (places 7 onwards) is judged about 20% relevant on dev, and a whole control list about 31% relevant (set L, trimmed arm). Additions should be clearly better than the weakest part of what is already shown, so 40% is twice the tail's rate. Three irrelevant passages per gain is roughly one extra screen of reading for each point an officer would otherwise miss.

## Dev evidence already held (blind, AI judgement, not legal review)

| Arm | Added passages judged | Relevant | Precision | Items gained | Irrelevant per gain | RB1 |
| --- | --- | --- | --- | --- | --- | --- |
| LC1 (lane carry-through) | 149 | 9 | 6% | 7 | 20.0 | Fails 1, 2 |
| B1g (glossary search) | 110 | 18 | 16% | 7 | 13.1 | Fails 1, 2 |
| A1x (exception, proviso, limit neighbours) | 70 | 11 | 16% | 8 | 7.4 | Fails 1, 2 |
| XRc (carry-alongside, first version) | 26 | 6 | 23% | 5 (1 lost) | 4.0 | Fails 1, 2 |
| XRc2 (carry-alongside, chained) | 13 | 3 | 23% | 4 | 2.5 | Fails 1 |

RL2b and IL3 were judged on sealed sets R and S before the irrelevant flag existed, so they have no precision figure. They were retained or excepted by the owner earlier and are not re-opened here. A precision measurement of both is owed before either is promoted beyond development.

## Consequences

1. **No arm that adds passages is promoted as built.** LC1 and its collapsed-heading variant, B1g, A1x and XRc2 all need a more selective design first.
2. **XRa and XRb are unaffected.** They add no passages (table hygiene and a note) and pass their own rules on dev.
3. **Sealed set W stays unrun.** An arm goes to W only after it meets RB1 on dev. RB1 replaces the irrelevance rule in the W plan (Amendment 2).
4. **Direction for mechanisms (Opus owns the design).** The evidence points to selection, not volume: add only when the added provision bears on the question's own terms, and cap additions at one or two. Fable will judge any such arm against RB1.
