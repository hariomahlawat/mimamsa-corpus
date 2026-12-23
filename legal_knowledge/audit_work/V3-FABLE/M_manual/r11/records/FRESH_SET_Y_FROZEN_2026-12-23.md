# Fresh sealed set Y, frozen 23 December 2026 (unrun)

Prepared under the owner's overnight direction, because sets V and X are consumed. AI-authored evaluation material, not legal review; nothing here determines that a held text is current law. Sealed: Opus does not see the problems or the key.

- 60 problems (Y01 to Y60), Army only, two questions each, facts plus questions at most 950 characters; no section, rule or instrument is named in the text.
- Key: 442 issues, 549 keyed provisions (Army Act 316, Army Rules 233; 104 distinct sections, 91 distinct rules); governing rules 116, not-engaged rules 180. Every anchor verified on its cited page through the document-text route (checker PASS: 549 checked, none missing).
- New field **whole_provision**: on 53 of the 60 problems, 93 keyed references where the point depends on a later sub-section, proviso or sub-rule of a long provision, so that a passage showing only the opening of the provision would not answer it. This lets a run test the cut-off defect found on set V.
- Recorded as found: the writer keyed Y11 to Y40 from an earlier reading of the route text after its context was shortened (anchors machine-verified; about two dozen provisions re-read, no discrepancy); overlap with V01 to V60 was controlled by subject selection only (highest word overlap of any Y problem with any V problem: see scratch check).

| File | sha256 |
| --- | --- |
| FRESH_PROBLEMS_Y.json | c8e3d2f287b187b51c13a4800c6a09165eb5e4050362ef186f04f03eba2a39ad |
| FRESH_PROBLEMS_Y_key.json | e1ed85547f659c06d00555e8c3a8461d093b226741d20e0b31d76eaec3c018a1 |
| FRESH_PROBLEMS_Y_rules.json | 80431b921cd063437c18cffdb617fcb6960765b1596d3f9cefdbc7be60517a1f |
| check_fresh_y.py | 814b6949e57e215729fe3556d4029d2f81d6f4b8005f8d0cb4a687beece70942 |

No run is registered yet. A run registration (arm, control, verdicts, floors) is added here before any question is asked.

## Counting rules fixed on 24 December, before any arm is frozen and before any question is asked
These settle how two new kinds of output are counted under RB1 v1.1. The criterion itself is unchanged. No run is registered by this section.

1. **Second part of a passage the control also shows** (the rest of a provision shown as a further quotation with its own page). It is not an added passage for RB1-1 and RB1-2. Its characters count in full towards the main-list length under RB1-3. The passage is judged once, as shown in each arm (first part alone in the control; both parts in the arm), for class and for misleading.
2. **Second part of a passage the control does not show** counts with its passage as one added passage.
3. **A link line** (provision number, printed heading and link, with no quoted text) is not a passage: it is left out of RB1-1, RB1-2 and RB1-5. Link lines are reported separately: number per reply, the largest number on any reply, and for each line whether both judges, either judge or neither find it applicable on the facts. A link line flagged misleading by either judge counts in the arm's misleading total exactly as a passage does.
4. **RB1-4** (three collapsed items at most) is applied to items under Further provisions. Whether link lines under their own heading should also fall under that limit is an interpretation the owner has not ruled on; it is recorded for the owner (PD-Y-01) and the per-reply link-line count is reported so that either reading can be applied without a second run.
5. Control for the registration: the frozen CAND-3 baseline. Two judges per unit; figures are the mean of the two judges, each reported; misleading counts if either judge flags it (as for set V).
6. The whole_provision points are scored separately: of the 93, how many are identifiable from what is shown in the control and in the arm.

## Run registration for set Y (24 December, before any question is asked): arm WP7 against CAND-3

**Arm.** The mechanism owner's frozen build WP7 (freeze record sha256 e0d7a7bb5f3a7a9f…; code ea285106, never pushed). Over CAND-3 it holds: agreement-selected additions under Further provisions; remedies as one-line links instead of quoted passages; a section completed on the next page; the provision the searches found quoted in place of a neighbour; the opening of a provision shown where a passage starts part-way; a line saying whom a class-limited section covers. **Control.** The frozen CAND-3 baseline on its own server. Both are served through the owner's serving script (sha256 3fd8619cfea28484…), one server at a time, port 5399, new databases.

**Recorded before the run.** The dev read that preceded the freeze judged an earlier wording of the class line; the frozen build names the section each line speaks for. No reader has read the reworded line before this run. The dev pass rested partly on reader variance (COMMANDER_ASSISTANCE_DEV record) and is not evidence for this verdict.

**Procedure.** Each of the 60 problems is asked once on the arm and once on the control (ask script y_ask.py, 6dcae30cba3d9f13…: facts plus questions, one retry on a failed reply). A problem with a failed reply on either side is left out of both sides and reported. Replies are written out as the page shows them (pack script y_pack.py, f9278342d3e248f7…): document and page, law-status line, class line, applicability note, opening, passage, continuation; then the link lines once. The control is written out from its own reply in the same way. Readers are fresh AI agents working from one fixed prompt (hash prefix recorded below). **No reader sees both sides of a problem.** Each side of each problem is read by two readers. AI judgement, not legal review.

**What a reader records.** For each checklist point: identifiable from the quoted passages; identifiable from the first six main results; if not quoted, identifiable only through a link line; whether something shown misleads on that point. For each passage: direct, supplementary or not applicable; misleading; stops before a needed limit. For each link line: whether the remedy is open on the facts; misleading.

**Definitions.**
- A point is *found* on a side by a reader if it is identifiable from quoted passages. Two readings are reported for links: the **strict** reading (quoted only) and the **link** reading (quoted, or identifiable through a link line). The registered rules below use the **strict** reading for gains and the **link** reading for losses, so a quoted remedy replaced by a link is not a loss where both arm readers can still identify the point from the link line, and is a loss where they cannot.
- *Firm loss*: both control readers find the point, neither arm reader does. *Firm gain*: both arm readers, neither control reader. *Net gain*: mean points found in the arm less mean points found in the control (strict reading).
- *Added passage*: an arm passage, main or Further, whose document and page are not among the control's passages for that problem. Continuations and openings belong to their passage (counting rules 1 and 2 above; an opening is not an added passage and its characters count). Link lines are not passages (rule 3).
- *Main-list characters*: every character written out for the main results of a reply, notes, openings and continuations included, plus the link lines in the arm (the control quotes its remedies in the main list, so the arm's links are counted against it). The figure without link lines is also reported.

**Rules, RB1 v1.1 unrelaxed. All must hold.**

| Rule | Requirement |
| --- | --- |
| No loss | No firm loss. A firm loss where every control passage for that point's keyed pages is also present in the arm with text at least as full is reported as reader variance and is not a loss. |
| Coverage | Net gain is not negative. |
| RB1-1 | At least 40% of added passages relevant (direct or supplementary), mean of the two arm readers. |
| RB1-2 | At most 3 not-applicable added passages (mean of the two readers) per point of net gain. A net gain of zero or less fails this rule. |
| RB1-3 | Median main-list characters in the arm no more than 10% above the control; over the problems whose main list changes, median rise no more than 20%. |
| RB1-4 | At most 3 items under Further provisions on any reply. Link lines per reply reported for the owner's ruling on PD-Y-01; both readings stated. |
| RB1-5 | Not-applicable share of all passages shown in the arm no more than 2 points above the control's (mean of two readers each side). |
| Misleading | Passages and link lines flagged misleading by either reader: arm not above control. Points flagged misled by either reader: arm not above control. Both must hold. |

**Floor.** Fewer than 60 added passages makes RB1-1 and RB1-2 inconclusive whatever the figures.

**Reported, not rules.** The 93 whole-provision points: found in control and in arm. Passages that stop before a needed limit. Directly applicable provisions that appear only under Further provisions. Points found in the first six. Link lines: number per reply, the most on any reply, and how many both, either or neither reader finds open on the facts. Each reader's own figures beside every mean. Agreement between the two readers of a side.

**Standing rules.** One run. No amendment and no second run on Y for this arm. No criterion relaxed afterwards. A narrow failure goes to the owner. The set is consumed by the run. Results go to the mechanism owner as counts and categories only. A pass is not adoption and not legal approval; signing and production release stay on HOLD.

Reader prompt template sha256 prefix: 2e41a3dc37044820.

## Result of the run, 24 December: every rule met except RB1-5 (overall irrelevant share), which is not met; to the owner; set Y consumed

One run. Each of the 60 problems asked once on the arm (reply set 56efbfbe…, build confirmed from the process) and once on the control (54ba7871…); 60 replies each, no errors, none left out. 20 fresh readers, two per side per problem; no reader saw both sides of a problem. 442 checklist points. AI judgement, not legal review.

| Rule | Control | Arm | Result |
| --- | --- | --- | --- |
| Points found from quoted text (reader A, reader B) | 117, 115 | 148, 149 | |
| Points found counting link lines | 117, 115 | 149, 150 | |
| Net gain (strict) | | +32.5 | Coverage: **met** |
| Firm gains / firm losses | | 31 / 1 | The one firm loss traced: the control's passages on the keyed pages are in the arm with identical extent, so reader variance under the registered rule. No loss: **met** |
| RB1-1 added passages relevant (at least 40%; 77 added, floor 60) | | 32 of 77 (41.6%), 35 of 77 (45.5%); mean 43.5% | **Met**, narrowly |
| RB1-2 not-applicable added per point of net gain (at most 3) | | 43.5 / 32.5 = 1.34 | **Met** |
| RB1-3 median main-list characters | 8,818 | 8,935 with link lines (+1.3%); 8,305 without (−5.8%); median change over changed problems −0.7% | **Met** |
| RB1-4 items under Further provisions, most on a reply | 0 | 2 | **Met**. Link lines: 6 on 58 replies, 3 and 4 on the other two (PD-Y-01 reading: with link lines counted the limit of 3 is exceeded on 59 replies) |
| RB1-5 not-applicable share of all passages (arm at most 2 points above control) | 54.0%, 55.6%; mean 54.8% | 58.9%, 58.1%; mean 58.5% | **Not met**: +3.7 points |
| Misleading passages and link lines, either reader | 6 | 4 (no link line flagged) | **Met** |
| Points misled, either reader | 9 | 6 | **Met** |

**Why RB1-5 fails, by category.** The passages both sides show are judged alike (not applicable 59.6% in the control, 59.2% in the arm). The 77 added passages are 56.5% not applicable, slightly better than the shared ones. The difference comes from what the arm takes out: the control quotes 110 remedy passages (56 from the Tribunal Act, 54 from the Army Act) that its readers class as supplementary seven times in ten and never as direct (29.5% not applicable). The arm replaces them with link lines, which the counting rule fixed on 24 December leaves out of RB1-5. Removing passages that are better than average raises the share of the rest. The rule is applied as registered and is not relaxed; whether link lines that both readers find open on the facts should count as shown material is a question for the owner (PD-Y-02).

**Reported, not rules.**
- Whole-provision points (119 checklist points that cite one of the 93 keyed references): found by 19 and 19 in the control, 30 and 30 in the arm.
- Passages that stop before a needed limit (reader A, reader B): control 156, 118 of 691; arm 66, 78 of 661.
- Points found within the first six results: control 107, 106; arm 121, 123.
- Directly applicable provisions that appear only under Further provisions: 11 and 13 of the 83 Further items.
- Link lines: 355 on 60 replies; open on the facts for both readers 201, either 263, neither 92; none flagged misleading. One point in 442 was identifiable only through a link line.
- Passage class agreement between the two readers of a side: control 615 of 691, arm 609 of 661.

**Verdict.** Not met, on RB1-5 alone. Coverage, relevance of additions, cost per gain, reading burden, collapsed items, losses and misleading are all met on 60 fresh problems, and the cut-off defect is measurably reduced. Not relaxed; put to the owner. Set Y is consumed. Not adoption and not legal approval; signing and production release remain on HOLD.

## Owner decision on PD-Y-02, 24 December: exception granted
Asked "Do you want to grant an exception for this build on the one rule it missed?", the owner answered: "Grant exception". The option put to the owner was to accept the frozen build WP7 as the development candidate despite the missed rule.

- This is recorded as an **explicit owner exception to RB1-5 for WP7 on set Y, not as a pass.** The verdict above stands as measured (RB1-5 not met, +3.7 points against +2). RB1 v1.1 is unchanged for every later arm.
- Scope: development candidate only. Not adoption for release, not legal approval. Signing and production release remain on HOLD.
- Not decided by this answer: PD-Y-01 (whether link lines count towards the collapsed-heading limit) and how link lines are to be counted under RB1-5 in future runs.
