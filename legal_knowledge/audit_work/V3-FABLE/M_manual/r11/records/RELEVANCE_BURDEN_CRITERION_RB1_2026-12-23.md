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

## RB1 v1.1 (23 December, later): two gaps closed, both tightening

Opus accepted RB1 and pointed out two gaps, with mechanical measurements (median main-list characters per question on dev). No arm has been judged under RB1 since it was set, and no threshold is loosened.

| Arm | Against its own control | Against CAND-3 |
| --- | --- | --- |
| IL3 | +10.1% | +10.1% |
| A1x | +8.4% | +19.3% |
| B1g | +14.0% | +25.5% |
| LC1 | +29.3% | not measured |
| XRc2 | 0.0% | not measured |
| XRa / XRb | −1.3% | not measured |

**Gap 1, cumulative burden.** RB1-3 compared an arm with its immediate control, so successive arms could each add 10%. **RB1-3 now has two limbs, both required:** no more than 10% over the immediate control, and no more than 10% over the fixed anchor CAND-3 (the frozen build). IL3 alone is at +10.1% against the anchor. So in practice **any further addition must go under the collapsed heading**, and IL3 itself sits fractionally over the limit.

**Gap 2, the median hides rare firing.** An arm that fires on fewer than half the questions shows 0% (XRc2). **RB1-3 adds a third limb:** over the questions the arm changes, the median main-list rise is reported and must be no more than 20%.

B1g and LC1 also fail RB1-3 on the original limb.

**For the owner (PD-RB1-01).** IL3 was approved by exception as a development candidate before RB1 existed. At +10.1% against the anchor it uses the whole main-list allowance and is 0.1 point over. Options: accept IL3 in the main list as the one permitted addition; or move IL3's rules under the collapsed heading too. Fable's recommendation: move them under the heading unless IL3 meets RB1-1 when its precision is measured.

## Owner direction on PD-RB1-01 (23 December, interim)

- Final placement of IL3's implementing rules awaits the precision results. They are not moved solely because main-list burden is 0.1 point over the limit; operational relevance decides placement.
- **Preferred product behaviour:** directly applicable implementing provisions in the main results; supplementary or less certain provisions under the collapsed heading.
- RB1 is preserved as registered. If IL3 stays in the main list while over RB1-3, that is recorded as an explicit owner exception, not as a pass.
- The precision evaluation of IL3 and RL2b continues, and Opus's selective design proceeds in parallel.

## Precision of IL3 and RL2b on dev (owner direction on PD-RB1-01), 23 December

**Method.** Two blind judges per arm on dev, sides randomised (AI judgement, not legal review). Added passages are now identified exactly: the arm's tail passages whose text is absent from the control's tail (reach/precision.py). The same exact method is applied to the arms judged earlier; their figures barely move.

| Arm (control) | Cases judged | Added passages | Relevant | Precision | Items gained / lost | Irrelevant per gain | Misleading (arm v control) | Control tail relevant |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **IL3** (CAND-3) | 30 | 49 | 14 | **29%** | 5 / 0 | 7.0 | 1 v 1 | 23% |
| **RL2b** (CAND-2) | 38 | 74 | 10 | **14%** | 8 / 0 | 8.0 | 4 v 4 | 20% |
| A1x | 31 | 70 | 11 | 16% | 8 / 0 | 7.4 | 4 v 4 | 20% |
| B1g | 39 | 110 | 18 | 16% | 7 / 0 | 13.1 | 5 v 4 | 23% |
| XRc2 | 12 | 15 | 3 | 20% | 4 / 0 | 3.0 | 2 v 2 | 28% |

Nothing was displaced from the control's tail in either IL3 or RL2b.

**Reading against RB1.**
- **IL3 does not meet RB1-1 (29% against 40%) or RB1-2 (7.0 against 3).** It is the most precise of the appended lanes and somewhat better than the control's own tail, but about seven in ten of its rules do not bear on the question asked.
- **RL2b does not meet RB1-1 (14%) or RB1-2 (8.0).** It is below the control tail's own relevance. This matches the earlier caveat that it appends the same two provisions on most questions.
- Both passed their sealed sets on coverage and misleading material. Those verdicts stand as recorded; RB1 is a later, additional criterion.

**What this means for placement (for the owner; nothing is moved here).**
- On precision alone, neither lane as a whole earns a main-list place under RB1.
- The owner's preferred behaviour needs a split: the directly applicable rules in the main results, the rest under the collapsed heading. A second blind pass is classifying IL3's 49 added passages as directly applicable, supplementary or not applicable, to show how large the main-list part would be.
- RL2b is in the frozen CAND-3 build. Moving its additions under the collapsed heading would change that build, so it needs an owner decision (PD-RB1-02).

### IL3's added rules by applicability (second pass), 23 December

Two judges each classified IL3's 49 added passages on the 30 judged dev cases, mixed with 60 unlabelled control-tail passages so that judges could not assume every passage was an implementing rule (AI judgement, not legal review). "Direct" was defined strictly: the facts must engage the rule.

| Class | IL3's added rules (49) | Control-tail passages (60) |
| --- | --- | --- |
| Directly applicable (both judges) | **5 (10%)** | 7 (12%) |
| Supplementary (both judges) | 13 (27%) | 14 (23%) |
| Not applicable (both judges) | 30 (61%) | 37 (62%) |
| Judges differed | 1 | 2 |

- The judges agreed on 48 of 49 IL3 passages. Agreement this high between two AI judges is not independent confirmation.
- A directly applicable implementing rule appeared on **4 of the 30** judged cases.
- Direct plus supplementary is 37%, consistent with the 29% "relevant" found by the first pass under a different question.

**Reading for placement.** Under the owner's preferred behaviour, about one in ten of IL3's rules belongs in the main results, about a quarter under the collapsed heading as supplementary, and about six in ten should not be shown at all. IL3's present table cannot make that distinction, since it fires on the parent section being shown, not on the facts engaging the rule. The split needs a selection step; whether one can be built without question-specific tuning is for Opus's mechanism work and a fresh test.

## Version history, and results under both versions

The owner's direction on PD-RB1-01 says: "Preserve the registered evaluation criteria and record any exception explicitly." So that the owner can see exactly what was registered and when:

| Version | Commit | What it is |
| --- | --- | --- |
| RB1 v1.0 | a2a7c873 (19:52 IST, 23 Dec) | The criterion as first established: rules RB1-1 to RB1-6, with RB1-3 measured against the immediate control only. |
| RB1 v1.1 | 6e98691a (20:01 IST) | **An amendment by Fable**, made before the owner's "preserve" direction was received (recorded at d3162551, 20:03 IST) and before any arm was judged under RB1. It only tightens RB1-3: a fixed-anchor limb (CAND-3) and a changed-questions limb (≤20%). Rules 1, 2, 4, 5 and 6 are unchanged. |

No amendment has been made since the owner's direction, and none will be without the owner. The owner may confirm v1.1 or revert to v1.0; both sets of results are shown.

**RB1-3 (main-list burden) under each version, dev, median characters:**

| Arm | Against its own control | v1.0 (≤10% over own control) | Against CAND-3 | v1.1 (also ≤10% over CAND-3) |
| --- | --- | --- | --- | --- |
| IL3 | +10.1% | Not met, by 0.1 point | +10.1% | Not met, by 0.1 point |
| A1x | +8.4% | Met | +19.3% | Not met |
| B1g | +14.0% | Not met | +25.5% | Not met |
| LC1 | +29.3% | Not met | not measured | Not met |
| XRc2 | 0.0% | Met | not measured | Changed-questions limb not yet measured |

**Overall verdict is the same under both versions:** every arm above fails RB1-1 (precision of additions below 40%), which is identical in v1.0 and v1.1. The version matters only for A1x's burden limb.

IL3's 0.1-point overshoot exists under both versions. By the owner's direction it is not a ground for moving the rules; placement follows operational relevance.

### ILS1 (placement split of IL3's rules) on dev: precision of each part, 23 December

**ILS1 (Opus, PREREG_ILS):** the same rules and cap as IL3; only the place changes. A rule goes in the main list when a section that brings it in is in the first six results and was found at least two ways; otherwise it goes under the collapsed heading. Against its same-binary control C8, main plus collapsed equals the control's items on 104/104. Median main-list characters +4.0% against CAND-3.

**Method.** ILS1 shows exactly the rules IL3 showed, so no new judging was needed. The existing blind judgements of IL3's 49 added passages on the 30 judged cases (relevance from the first pass; direct, supplementary or not applicable from the second) were joined to ILS1's placement by passage text (reach/ils_join.py). The join was checked on IL3 itself: all 49 land in the main list with the totals already recorded.

| Part | Rules | Relevant | Precision | Directly applicable | Supplementary | Not applicable |
| --- | --- | --- | --- | --- | --- | --- |
| Main list | 16 | 8 | **50%** | 2 | 6 | 7 (1 split) |
| Collapsed | 33 | 6 | **18%** | 3 | 7 | 23 |
| IL3 as a whole | 49 | 14 | 29% | 5 | 13 | 30 |

**Reading.**
- **The split carries information:** the main part is 50% relevant against 18% for the collapsed part. On RB1-1 the main part meets the 40% rule; the collapsed part does not.
- It does not yet deliver the owner's preferred behaviour: 3 of the 5 directly applicable rules land under the collapsed heading, and 7 of 16 main-list rules are not applicable.
- The sample is small (16 main-list rules) and comes from dev cases the mechanism's authors have seen. It is a preliminary finding, not a pass. RB1-2 (irrelevant per item gained) for the main part needs the item gains attributed to each part, which this join does not give.
- The collapsed part at 18% is no better than the control's own tail, which argues for not showing most of it at all. That is what ILS2 attempts.

## Owner decision PD-RB1-02 and the direct-placement measure DP1, 23 December

**Owner decision (direct).** RL2b is left as it is in the frozen CAND-3 build, with no additional exception; CAND-3 is preserved for comparison. Selective mechanisms are to be developed for both implementing rules and remedy provisions. The desired behaviour:
- directly applicable provisions in the main results;
- useful supplementary provisions under "Further provisions";
- irrelevant provisions omitted from the answer, while remaining searchable.

Directly applicable provisions are to be measured separately from supplementary relevance, and unnecessary relegation of directly applicable provisions to the collapsed section is to be tracked. The existing criteria are not relaxed.

**Measure DP1 (reported with every arm that places added provisions; RB1 is unchanged).** Two judges classify every added or re-placed provision as direct, supplementary or not applicable, with "direct" defined strictly (the facts engage the provision), mixed with unlabelled control passages. Counted on both-judges agreement:

| DP1 figure | Meaning |
| --- | --- |
| Direct in main | Directly applicable provisions shown in the main results |
| **Direct relegated** | Directly applicable provisions placed under Further provisions |
| **Direct omitted** | Directly applicable provisions the arm had available and did not show |
| Main purity | Share of the arm's main-list additions that are direct |
| Further usefulness | Share of Further provisions that are direct or supplementary |
| Not applicable shown | Not-applicable provisions shown anywhere |

DP1 is a measure, not a new gate. No thresholds are attached; setting any would be for the owner.

**DP1 for the arms already scored (dev, 30 judged cases, seen data):**

| Arm | Direct in main | Direct relegated | Direct omitted | Main purity | Further usefulness | Not applicable shown |
| --- | --- | --- | --- | --- | --- | --- |
| IL3 (all in main) | 5 | 0 | 0 | 5/49 (10%) | no Further part | 30 |
| ILS1 | 2 | **3** | 0 | 2/16 (13%) | 10/33 (30%) | 30 |

ILS1 relegates three of the five directly applicable rules. That is the specific fault the owner asked to be tracked.

### RL2b's added remedy provisions by applicability (DP1), 23 December

Two judges classified RL2b's 74 added passages on the 38 judged dev cases, mixed with 76 unlabelled control-tail passages (AI judgement, not legal review; "direct" strict).

| Class | RL2b's added provisions (74) | Control-tail passages (76) |
| --- | --- | --- |
| Directly applicable (both judges) | **7 (9%)** | 9 (12%) |
| Supplementary (both judges) | 6 (8%) | 16 (21%) |
| Not applicable (both judges) | 51 (69%) | 49 (64%) |
| Judges differed | 10 | 2 |

- A directly applicable remedy appeared on 4 of the 38 cases.
- The judges differed on 10 of RL2b's 74, far more than on the control passages or on IL3's rules (1 of 49). Whether a remedy provision is "direct" or "supplementary" when the question does not ask about remedies is evidently a harder call.

**DP1 for RL2b as it stands (all additions in the main list):** direct in main 7, relegated 0, omitted 0; main purity 7/74 (9%); not applicable shown 51.

**Reading for the selective remedy arm.** About one in ten of RL2b's additions is directly applicable and at least two in three should be omitted. A selective arm succeeds if it keeps those seven in the main results while dropping most of the 51. Opus's registered cap of about one remedy item per four questions is in that range.

## AG1 on dev against RB1 and DP1, 23 December

**AG1 (Opus, PREREG_AG):** a provision is added only when two separate searches found it independently; at most 2; shown only under the collapsed heading. Control C8, same binary.

**Mechanical.** Main list identical to the control 104/104. Fires on 91/104 questions; 148 Further items; median 1,036 added characters where it fires; text duplicates 8 (5.4%); median stage latency 1,104 ms against 1,565 ms. Reach counting Further: ALL @all 50 → 57 (+7), keyed 54 → 61, no losses.

**Blind judgement** (two judges, 32 cases, 333 items; AI judgement, not legal review). The judges also classed every tail passage as direct, supplementary or not applicable.

| RB1 rule | AG1 | Result |
| --- | --- | --- |
| RB1-1 precision of additions (≥40%) | 20 of 50 relevant = **40%** | Met, exactly at the line |
| RB1-2 irrelevant per item gained (≤3) | 30 irrelevant / 12 gained = **2.5** | Met |
| RB1-3 main-list burden | 0% (main list identical) | Met |
| RB1-4 collapsed items (≤3) | at most 2 | Met |
| RB1-5 overall irrelevant share | 67.0% against the control's 68.7% | Met |
| Other rules | gains 12, losses 0; misleading 2 against 2; duplicates 5.4% | Met |

**AG1 is the first arm to meet RB1 on dev.** Two cautions: the precision is exactly at the threshold on 50 passages, so a single passage judged otherwise would fail it; and dev is seen data.

**DP1 for AG1 (one judge per passage in this pass, so softer than the two-judge DP1 figures above):**

| Class of added passage | Count | Where shown |
| --- | --- | --- |
| Directly applicable | 7 | all under Further provisions |
| Supplementary | 13 | Further provisions |
| Not applicable | 30 | Further provisions |

So AG1 relegates 7 directly applicable provisions to the collapsed section, by design, since it never adds to the main list. Under the owner's desired behaviour those belong in the main results. AG1 finds useful material; it does not yet place it.

### ILS2a (strict cut-off, N = 1) on dev, 23 December: FAILS

**ILS2a (Opus, PREREG_ILS2, primary):** each implementing rule is ranked against the question's own searches by words and by meaning; main list if its section is strong and the rule ranks within N on both; collapsed if within N on one; otherwise not shown. N = 1.

**Mechanical, against C8.** 119 of the control's main-list rule items are removed, 1 new item enters the main list, 21 items go under Further provisions (13 of them not shown by the control at all).

| Measure | Control C8 | ILS2a (main + Further) |
| --- | --- | --- |
| ALL @all | 50 | 47 (−3) |
| Keyed @all | 54 | 48 (−6) |
| Keyed @10 | 38 | 37 (one keyed provision lost: C24 r.182) |

**DP1, by joining the existing judgements of IL3's 49 rules:** shown 3 (1 main, 2 collapsed); **not shown 46, including all 5 directly applicable rules** and 12 of the 14 relevant ones.

**Verdict.** ILS2a fails: it loses keyed coverage, including one keyed provision from the first ten, and it omits every directly applicable rule. It is precise only because it shows almost nothing. This is the over-correction the owner's direction warns of in the other direction: directly applicable provisions must not be dropped. ILS2b (N = 3) was declared exploratory before scoring and is scored when its run completes.

## AG2 and AG3 on dev against RB1 and DP1, 23 December

**AG2 (words and meaning rankings agree):** main list identical 104/104; fires on 32/104; 37 Further items, at most 2; median 690 added characters where it fires; text duplicates 3; reach counting Further ALL @all 50 → 56, keyed 54 → 58, no losses.

**Blind judgement of AG2** (two judges, 19 cases, 200 items; AI judgement, not legal review):

| Rule | AG2 | Result |
| --- | --- | --- |
| RB1-1 precision of additions | 10 of 24 = 42% | Met |
| RB1-2 irrelevant per item gained | 14 / 5 = 2.8 | Met |
| RB1-3, RB1-4 | main identical; at most 2 collapsed | Met |
| RB1-5 overall irrelevant share | 63.1% against 63.9% | Met |
| Gains / losses | 5 / 0 | Met |
| **Misleading not higher** | **2 against 1** | **Not met** |

**The misleading flag, examined.** It is on one item (C29-I3, attachment of pay).
- The original judge's reason named a Regulations paragraph that is in both tails, yet flagged one side only. That is inconsistent.
- A third blind judge re-read that case under an explicit same-standard instruction. It again flagged the arm's side, this time naming a passage AG2 added: an Armed Forces Tribunal Act passage on interim orders, which could be misread as governing the civil court's attachment order.
- The same passage is among AG1's additions, where AG1's judges did not flag it.

So two of three readings attribute a misleading passage to the arm, for different reasons. **AG2 is recorded as a narrow fail on the misleading rule on dev.** The rule is not relaxed. AG1's "2 against 2" stands as judged, with the note that the same passage is present there and one later reading found it misleading; AG1's dev pass is therefore fragile on this rule as well as on precision.

**DP1 across the AG arms** (classes joined from the AG1 and AG2 blind judgements; only items on judged cases can be classed):

| Arm | Further items (all dev) | Classed | Direct | Supplementary | Not applicable | Direct share |
| --- | --- | --- | --- | --- | --- | --- |
| AG1 (two searches) | 148 | 50 | 7 | 13 | 30 | 14% |
| AG2 (words and meaning) | 37 | 24 | 3 | 7 | 14 | 13% |
| AG3 (both conditions) | 17 | 7 | 1 | 2 | 4 | 14% |

**Reading.** Tightening the agreement condition cuts volume sharply (148 → 37 → 17) but does **not** enrich the share of directly applicable provisions: it stays near one in seven in every arm. Agreement between searches is a signal of general relevance (it lifts precision from about 20% to about 40%), not of direct applicability. It is therefore not a basis for promoting items to the main list. AG3's classed sample is only 7 items.

### ILS2b (looser cut-off, N = 3; declared exploratory before scoring) on dev, 23 December: FAILS

Against C8: base list unchanged; 12 rules in the main list and 47 under Further provisions over the 104 questions; 27 of the rules shown are outside IL3's set and unjudged.

| Measure | Control C8 | ILS2b (main + Further) |
| --- | --- | --- |
| ALL @all | 50 | 50 |
| Keyed @all | 54 | 50 (−4) |
| Losses @6 / @10 | none | none |

**DP1 over IL3's 49 judged rules:** shown 14, not shown 35.

| | Direct | Supplementary | Not applicable |
| --- | --- | --- | --- |
| Main list (3; one unclassed) | 0 | 1 | 1 |
| Further provisions (11) | 1 | 4 | 6 |
| **Not shown (35)** | **4** | 8 | 23 |

**Verdict.** ILS2b omits four of the five directly applicable rules, relegates the fifth, and puts none in the main results. It also drops four keyed provisions. It fails on the owner's stated behaviour without further judging. Both ILS2 cut-offs fail the same way: ranking a rule against the question's searches does not identify the rules the facts engage.

## What the directly applicable items have in common (category level), 23 December

From the two judges' stated reasons on the items where both agreed (IL3: 5 direct, 13 supplementary, 30 not applicable; RL2b: 7 direct, 6 supplementary, 51 not applicable). Categories only; AI judgement, not legal review; seen dev data.

**Direct items share one or more of:**
1. **Stage match.** The proceeding the provision governs has actually occurred or is the step in hand on the facts (for a remedy: a court-martial finding or sentence exists; for a rule: the trial or action of that very kind is the one described).
2. **The question asks for what the provision gives.** A question asks who decides, what avenue is open, or whether something may be used, and the provision states exactly that.
3. **Same section, same limb.** The provision names the authority or procedure for the specific sub-provision the problem turns on, not merely the same section.

**Not-applicable items are overwhelmingly one of:**
1. **Stage mismatch** (by far the largest class, and nearly all of RL2b's 51): the provision presupposes a court-martial, custody or trial stage that has not occurred, has passed, or is not in issue.
2. **Kind mismatch:** the provision is for a different kind of court-martial, a different class of person, or an administrative rather than disciplinary route.
3. **Generic companions:** in IL3, 29 of the 30 not-applicable items come from about five rules of general application that the table attaches to widely cited sections, whatever the question.
4. **Wrong section's officer:** a "prescribed officer" rule for sections the problem does not touch.

**Supplementary items** are mostly heading-only fragments with no operative text, or the neighbouring limb of the right rule.

**Implication.** Directness turns on whether the facts establish the stage and kind of proceeding the provision presupposes, and on whether a question asks for what it provides. Neither rank nor agreement between searches measures that. A general test would compare the provision's presupposed stage and kind with what the question states, which is what the audited forum map and the RT1 limits already encode for forums and exceptions. A small set of generic companion rules accounts for most of IL3's noise and could be handled as a class (rules attached to more than some number of sections), without naming any rule for any question.

### RMS (selective remedy arm, Opus, PREREG_RMS) on dev, 23 December: FAILS

Against its control C3V (identical to C3e, 104/104). RMS shows 1 remedy in the main list and 25 under Further provisions on 22 questions, and omits 163 of RL2b's 189; it shows nothing RL2b did not show.

| Measure | Control | RMS (main + Further) |
| --- | --- | --- |
| ALL @all | 46 | 41 (−5) |
| Keyed @all | 45 | 40 (−5) |
| Losses @6 / @10 | none | none |

**DP1 over RL2b's 74 judged remedies:** main 1 (supplementary); Further 11 (direct 1, supplementary 1, not applicable 7, judges differ 2); **not shown 62, including 6 of the 7 directly applicable remedies.**

**Verdict.** Fails as ILS2a and ILS2b did: coverage lost, six of seven direct remedies omitted, none in the main results. Opus recorded this expectation before the run. All three rank-based selective arms are closed.

## Stage-and-kind design (SK, Opus, PREREG_SK): audit of the provision table, 23 December

Fable's audit of Opus's seeded samples (seed 20261223) against each unit's heading and opening words. AI audit, not legal review.

**Stage or track labels: 49 of 50 correct (98%), at the proposed bar.** One error: a provision on custody of an offender already under sentence is labelled as the arrest-or-custody stage; it belongs to execution of sentence. One further row is debatable (an offence-creating section labelled by the stage its subject concerns) and is counted correct.

**Kind labels: FAIL.** 13 of the 50 rows carry a kind; 8 of the 13 are wrong:
- kinds taken from an incidental mention (a convening power described by another court's name; previous convictions by a criminal court; a parenthetical on who signs): 6 rows;
- a kind taken from words that exclude it ("other than" that kind): 1 row;
- a kind omitted from a list of three: 1 row.

Because a kind conflict is the design's ground for omitting a provision, these errors would wrongly omit provisions. **Kind conflict may not be used until the kind column is rebuilt and re-audited on a new sample.** Proposed rule for the rebuild: a kind only where the heading names it or it is the subject of the enacting clause; exclusions read as exclusions; and kind conflict confined to the four kinds of court-martial among themselves. Forum (criminal court, Tribunal) belongs to the audited forum map, since a Tribunal appeal against a court-martial presupposes both.

**Unknown sample (30 rows, no bar):** about 8 have a clear stage in their own heading or opening that the table missed (mostly trial-stage and execution-stage rules). Unknown is the safe side: such rows stay under Further provisions and are merely not promoted.

**Limit reported by Opus before any run:** 35 of 104 dev questions name a stage; of AG1's 148 additions, 14 match a stage, 11 are at another stage and 123 are unknown; no negation conflicts. So this design can promote a few items into the main results but removes almost nothing. It addresses direct provisions being relegated, not irrelevant provisions being shown.

### SK question side: first audit, 23 December: FAILS

**Sample.** 160 fresh one- or two-sentence items written and labelled by a separate agent outside every existing set (sentences 0213a2da…, labels 23afa936…; labels held by Fable). Opus ran the frozen parser (7ba3ed66) once, without reading the sentences or the output (output 39538821…). The writer's labels are AI-authored, not legal review.

| Bar (registered before the run) | Result | |
| --- | --- | --- |
| Stage or track correct on what it claims, at least 95% | 92 of 94 = 98% | Met |
| Status correct on correctly claimed stages, at least 95% | 73 of 92 = 79% | **Not met** |
| Same, counting only denied against not denied | 86 of 92 = 93% | **Not met** |
| Denied items not read as "happened", at least 95% | 50 of 51 | Met |
| Trap wordings producing a claim, at most 5% | 2 of 24 = 8% | **Not met** |
| Unknown rate (reported) | 91 of 160 sentences; 104 of 196 labelled stages not claimed | |

**Reasons, by category.**
1. A denial spreads to a later stage in the same sentence that in fact happened (4 cases).
2. Some forms of denial are not recognised (an authority declining; "none of them"; "yet to be") (2 read as not denied; 23 further denials simply not claimed).
3. Ongoing states and completed steps are confused between "happened" and "current" (13 cases). This distinction does not affect the registered design, which acts only on denial and on stage match.
4. A procedural word with a non-disciplinary object is claimed (2 traps).
5. Reach is low: finding and sentence, execution, a trial in progress described without the term, and everyday wording are mostly not claimed. Unknown is the safe side but limits what the design can promote.

**Consequence.** As registered, the question side is corrected by Opus on sentences of its own and re-audited on a new fresh sample (commissioned). No arm may rely on it until it passes.

### SK question side: second audit (parser v2), 23 December: FAILS; the promotions list is void

**Sample.** A second fresh 160 sentences by a separate writer (sentences c96acacc…, labels a2c14341…, held by Fable): 56 with a denied stage, 31 of those also stating another stage that happened; 32 trap wordings; 26 everyday wordings. Opus corrected the parser from category reasons only, froze it (896d39b5), amended the registration openly to a two-way status (denied or not denied), and ran it once without reading sentences or output (output 2afdf7b9…).

| Bar | v1 (first sample) | v2 (second sample) | |
| --- | --- | --- | --- |
| Stage correct on what it claims, at least 95% | 92 of 94 = 98% | 67 of 73 = 92% | **Not met** |
| Two-way status correct on correctly claimed stages, at least 95% | 86 of 92 = 93% | 64 of 67 = 96% | Met |
| Denied stages claimed and not read as not denied, at least 95% | n/a (bar was "not read as happened": 50 of 51) | 31 of 33 = 94% | **Not met (narrow)** |
| Trap wordings producing a claim, at most 5% | 2 of 24 = 8% | 5 of 32 = 16% | **Not met** |
| Unknown (reported) | 91 of 160 | 104 of 160; 64 of 131 labelled stages not claimed | |

**Reasons, by category.** The denial-scope fault of v1 is fixed (no denial spread to a stage that happened). What remains: procedural words used of orders, policies, sport or appeals for help are still claimed as stages (5 of the 6 wrong stages are traps, three from one word family); two denial forms are still read as not denied; and one sentence naming an authority was read as naming that authority's stage.

**Consequence.** As registered, the list of 12 dev promotions computed from parser v2 is void and is not joined. Opus proposes to stop the stage-and-kind design here and not run a third correction round, since it could move at most 12 items on dev; Fable agrees. A word-list reader of the question cannot yet tell a procedural stage from the same word in ordinary use at the registered standard.

## Position after the selective experiments of 23 December

| Owner's desired behaviour | Best arm so far | Status |
| --- | --- | --- |
| Directly applicable provisions in the main results | none | **Unmet.** Rank (ILS2a, ILS2b, RMS) omits them; agreement (AG1–AG3) finds them at about 1 in 7 and cannot tell them apart; stage match (SK) is not reliable enough to use |
| Useful supplementary provisions under Further provisions | AG1 | Met RB1 on dev at the line (40%, 2.5 per gain); fragile on precision and on misleading; being rerun on plain CAND-3 |
| Irrelevant provisions omitted | none | **Unmet** without also omitting direct ones |

All of this is on seen dev data with AI judges. Sets V and W remain unrun.

### AG1c: AG1 rerun on plain CAND-3 (no IL3), control C3e, 23 December: RB1 holds by join, with two things not re-judged

**Why rerun.** AG1 was measured on a base that includes IL3, whose own main-list length exceeds RB1-3's anchor limit under an exception that covers IL3 only. AG1c is the same mechanism on the frozen CAND-3 build.

**Mechanical.** Main list identical to control 104/104; 149 Further items on 92 questions, at most 2; 147 shared with AG1, 2 new, 1 dropped; reach counting Further ALL @all 46 → 53, keyed 45 → 52, no losses; text duplicates 8 of 149.

**By join of AG1's blind classes** (no new judging; the dropped item was a not-applicable one on a judged case; the 2 new items are on unjudged cases):

| Rule | AG1 on C8 | AG1c on C3e |
| --- | --- | --- |
| RB1-1 relevant additions | 20 of 50 = 40% | 20 of 49 = 41% |
| RB1-2 irrelevant per gain | 30 / 12 = 2.5 | 29 / at least 12 = at most 2.4 |
| RB1-3, RB1-4 | main identical; at most 2 | same |
| DP1: direct / supplementary / not applicable | 7 / 13 / 30 | 7 / 13 / 29, all under Further (7 direct relegated) |

**Not re-judged, stated plainly.** (1) The gain count is a lower bound: the 12 gains were judged against a control that contained IL3's rules, and removing those from the control cannot reduce gains that came from AG's additions. (2) Misleading was 2 against 2 on the old base and has not been re-judged on the new one; the one added Tribunal Act passage that a later reader found misleading is still among the additions. AG1c's standing is therefore unchanged: RB1 met on dev at the line, fragile on precision and on misleading, seen data.

## Main results by rank on dev (CAND-3, 104 questions, 1,070 passages), 23 December

Diagnosis asked for by the owner's overnight direction (low relevance, including the first six). Every main-list passage of the frozen build classed blind, rank hidden from the judge; a second judge re-read 26 questions (266 passages): class agreement 255 of 266 (96%). Dev only; AI judgement, not legal review.

| Rank | Passages | Direct | Supplementary | Not applicable |
| --- | --- | --- | --- | --- |
| 1 | 104 | 35 | 33 | 36 (35%) |
| 2 | 104 | 34 | 27 | 43 (41%) |
| 3 | 104 | 21 | 28 | 55 (53%) |
| 4 | 104 | 12 | 33 | 59 (57%) |
| 5 | 104 | 8 | 28 | 68 (65%) |
| 6 | 103 | 8 | 22 | 73 (71%) |
| 7 to 12 | 447 | 22 | 61 | 364 (81%) |
| **First six** | **623** | **118 (19%)** | **171 (27%)** | **334 (54%)** |

- **Per question:** 26 of 104 have no directly applicable passage in the first six; 20 have none anywhere in the main list; 6 have one only at rank 7 or below. The median question has 3 not-applicable passages among its first six.
- **Why first-six passages are not direct (505):** different subject 191; different stage 58; different forum or kind of proceeding 52; different class of person or service 43; broken or incomplete passage 39; generic 35; duplicate 16; other 71.
- **From rank 7 (425 not direct):** different subject 127; different stage 117; different forum or kind 59; broken passage 56; class of person 27; generic 16.
- **What direct passages are (140):** procedure 49; safeguard or limit 26; power or authority 26; offence 20; remedy 11; punishment 6. Remedies are the most over-shown kind: 124 not-applicable remedy passages against 11 direct.

**Reading.** Ranking is informative (direct falls from a third at ranks 1 and 2 to under a tenth by rank 5) but relevance is exhausted early: ranks 5 and 6 are about two-thirds not applicable, and rank 7 onwards four-fifths. Set against set V, where 15 directly applicable provisions sat only under Further provisions on 60 problems, the lower main list is carrying material less relevant than what is collapsed. The largest single cause in the first six is not stage or forum but plain subject mismatch, which a stage question cannot fix. No mechanism is proposed here; the per-passage file goes to Opus (dev is not sealed).
