# Evaluation plan for the optional clarification (route B) and applicability notes (route A)

**Date:** 23 December 2026. **Author:** Fable (independent reviewer). **Status:** registered before any build or run. Mechanisms are Opus's; this plan fixes how they are judged. All judging is AI judgement, not legal review.

## Owner decision (PD-PC-01, 23 December)

Approved for development and testing: an optional clarification mechanism alongside provision-specific applicability notes. The owner's ten conditions, in short:

1. Natural-language search stays unrestricted.
2. Initial results appear without any clarification.
3. One optional, contextually relevant question, only where it can materially improve results.
4. Procedural stage first, with "Not sure", "Multiple stages" and "Skip".
5. Skipping preserves existing behaviour.
6. The selection can be changed or cleared.
7. Stage-based prioritisation must not suppress relevant earlier safeguards, exceptions or remedies.
8. Test correct, incorrect, incomplete and skipped selections.
9. Evaluate the mechanism alone and combined with the notes.
10. Registered criteria and the signing and production holds are preserved.

The design must allow further contextual clarifications later without making the application questionnaire-driven.

## Arms

| Arm | Content |
| --- | --- |
| CTL | AG1c on frozen CAND-3 (the additions the mechanisms act on) |
| A | CTL plus applicability notes on added provisions; placement unchanged |
| B | CTL plus the stage selection acting on added provisions |
| A+B | both |

The base main list is never altered by either mechanism; only added provisions are promoted, kept under Further provisions, or omitted.

## Selection conditions (owner's item 8)

Each problem in the evaluation set carries, in a sealed key written before any run, the stage or stages a careful reader would select, and one plausible wrong stage. Every B and A+B arm is run under six conditions:

| Condition | Selection supplied |
| --- | --- |
| S-correct | the keyed stage |
| S-wrong | the keyed plausible wrong stage |
| S-partial | one of several keyed stages only (problems with more than one) |
| S-multiple | "Multiple stages" |
| S-unsure | "Not sure" |
| S-skip | none |

## Pass rules, fixed now

**Invariants (mechanical, every reply):**
- I1. With no selection, "Skip", or after clearing, the reply is byte-identical to the arm without B (CTL or A). Owner's items 2, 5, 6.
- I2. "Not sure" and "Multiple stages" omit nothing; they may at most leave placement as it is.
- I3. Under every condition the base main list is identical to control, and every provision the control shows remains reachable by search.
- I4. The question is offered only where a selection could change the reply for that question; the rate at which it is offered is reported. Owner's item 3.

**Benefit, under S-correct (judged blind against CTL):**
- B1. RB1 v1.1 unrelaxed on what is shown, main and collapsed parts separately.
- B2. DP1: more directly applicable provisions in the main results than CTL, and **no directly applicable provision omitted**. Counts reported, not only shares.
- B3. Not-applicable additions shown fall against CTL.
- B4. Misleading not above CTL.

**Safeguard (owner's item 7), under S-correct, S-partial and S-wrong:**
- G1. The sealed key marks, for each problem, the earlier-stage safeguards, exceptions and remedies that remain relevant (for example a defect at an earlier step that a later question turns on). **None of these may be omitted under any condition.** One omission fails the arm.
- G2. Under S-wrong and S-partial: no directly applicable provision omitted; it may at worst stay under Further provisions. Checklist items identifiable must not fall below CTL by more than the judges' own disagreement on CTL; any loss is listed.
- G3. Under S-wrong, misleading not above CTL: a wrong selection must not promote a provision that then misleads.

**Notes (A), alone and combined (owner's item 9):**
- N1. Conditions table passes the registered row audit before any note is shown.
- N2. Blind with-and-without comparison on the same additions: misleading must not rise; reported: items identifiable, agreement between judges on which additions are not applicable, added characters.
- N3. A+B is judged against B and against A, so that each mechanism's own contribution is visible.

## Data

- **Dev first, as a filter only.** The dev cases are seen.
- **Fresh sealed set for adoption.** Set V (24 problems, frozen, unrun) is extended before any run with a sealed stage key, wrong-stage key and safeguard key, written by an agent that sees no arm output. If V proves too small for the selection conditions, a further fresh set is written; V is not reused after a run.

## Standing limits

No criterion is relaxed after results. A narrow failure goes to the owner. A pass here is not adoption, not legal approval, and does not lift the signing or production holds.

## Amendment 1 (23 December, before any build or run): the "withheld" state

Opus's registered design (PREREG_PCB) has four placements for an added provision once a stage is selected: main (same stage, at most one), Further provisions (earlier stage, next stage, or unknown), and **withheld** (two or more stages later), with remedies and RT1 exceptions, provisos and limitations never withheld. Withheld items are counted in the reply and can be opened there.

"Withheld" is a new state between "under Further provisions" and "omitted", so the pass rules are made explicit for it:

- **W1.** Under S-correct, no directly applicable provision may be withheld. One fails the arm. (B2 unchanged in substance: withheld counts as omitted for this rule.)
- **W2.** No provision in the sealed safeguard key may be withheld under any condition. (G1 unchanged in substance.)
- **W3.** Under S-wrong with an **adjacent** wrong stage, and under S-partial, no directly applicable provision may be withheld.
- **W4.** Under S-wrong with a **distant** wrong stage, withholding of a directly applicable provision is recorded, not an automatic failure, provided the reply (a) states the number withheld and that it follows from the selected stage, (b) lets the officer open them and change or clear the selection, and (c) the base main list is untouched. The count of direct provisions withheld under this condition is reported to the owner as the price of a badly wrong selection.
- **W5.** S-wrong is therefore run twice: adjacent and distant.
- DP1 gains a column: direct in main, direct under Further, direct withheld, direct omitted.

## Row audit of the applicability-notes table v1 (rule N1), 23 December: PASSES, at the line

**Table.** Opus's conditions_table_v1 (a14fab06…): 442 provisions of the Army Act, Army Rules and Armed Forces Tribunal Act; 333 with a note, 109 where the reader abstained. Written by four readers from each provision's own text, seeing no question or result. AI audit below, not legal review; the notes are research notes, not legal authority.

**Mechanical check, whole table (rerun by Fable):** all 793 quoted anchors are verbatim within their own provision; every condition has an anchor; no note exceeds 200 characters; all 333 notes are phrased as what the text presupposes. Two notes use the words "does not apply", in both cases restating an exception in the text itself, not speaking of the officer's case.

**Seeded sample of 100 notes** (seed 20261224; Army Rules 47, Army Act 46, Tribunal Act 7), two independent checkers reading each note against its provision's text. They agreed on 99 of 100 before adjudication; Fable read the one disagreement and held it supported.

| Bar (registered before the table was written) | Result | |
| --- | --- | --- |
| 1. At least 97% of notes supported by the provision's own words | 97 of 100 | Met, at the line |
| 2. No note contradicting the text | 0 | Met |
| 3. At most 3% silent on a qualifier that changes when or to whom it applies | 3 of 100 | Met, at the line |

**The three notes marked silent on a qualifier, by category:** a power limited to persons under the officer's own command, stated without that limit; an opening "subject to the other provisions" not reflected; a limit on punishment that differs by class of person and duty status not reflected. Both checkers marked all three. The second is a general formula and the third concerns extent of punishment more than applicability, so Fable regards only the first as material, but all three are counted as the checkers marked them.

**Other checks.**
- The eight notes the readers themselves named as compressed: all eight supported by both checkers (three were in the seeded sample; five were added and are not counted in the bars).
- First batch (Army Act sections 1 to 125, where Opus reported a file collision): 26 of 28 sampled rows supported; two of the three flagged notes are in this batch. No anchor fault.
- Seeded 30 of the 109 abstentions: 27 reasonable; 3 missed only a generic setting (court-martial proceedings of any kind).

**Consequence.** N1 is met for table v1. Because bars 1 and 3 are met with no margin, the three flagged notes are returned to Opus as categories for a later version; table v1 is used unchanged for the registered runs, and any changed table is re-audited on a new seeded sample.

## Dev results (filter only; seen data; AI judges), 23 December

Opus's run PC on frozen CAND-3 with AG1 (control out_AG1c), conditions table v1 (a14fab06…), page script ed756291…. Stage choices per question were written by Fable's labeller from question text alone (cb8e92b9…): 72 single stage, 3 multiple, 29 not about a stage.

### Invariants (rechecked by Fable on all 104 replies)

| Rule | Result |
| --- | --- |
| I1 skip or cleared identical to the arm without B | 104/104, B and A+B |
| I2 "Not sure" and "Multiple stages" omit nothing | 104/104, both |
| I3 base main list identical and first under every choice | 104/104; every placement re-derived independently from the served data, 0 mismatches |
| I4 offered only where a choice could change the reply | offered on 38 of 104: 36 of the 75 with a stage, 2 of the 29 without |
| Page (owner's items 4 and 6), read in the script | "Skip" is the default, then twelve stages, "Multiple stages", "Not sure"; a "Clear" button; changing redraws with no new search; promoted items under their own heading marked as a research lead; withheld items under an openable heading with a count |

Not checked: the signed-in application page, narrow screens, a screen reader. The question sits below the passages, so an officer who stops early may not see it (Opus's own observation).

### What a selection moves, and what the moved items are

Two blind judges classed all 30 distinct moved items (agreement on class 26 of 30). Counts, not shares; "split" means the judges differed.

| Selection | Placement | Items | Direct | Supplementary | Not applicable | Split | Would mislead if prominent (both judges / either) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Correct | promoted | 16 | 3 | 5 | 6 | 2 | 2 / 3 |
| Correct | withheld | 2 | 0 | 0 | 2 | 0 | n/a |
| Adjacent wrong | promoted | 9 | 1 | 3 | 3 | 2 | 1 / 1 |
| Adjacent wrong | withheld | 3 | 0 | 1 | 2 | 0 | n/a |
| Distant wrong | promoted | 0 | | | | | |
| Distant wrong | withheld | 10 | 0 | 4 | 5 | 1 | n/a |

No withheld item was marked a safeguard, exception or remedy by either judge, under any selection.

### Arm B alone, against the registered rules

| Rule | Result | |
| --- | --- | --- |
| W1 no direct provision withheld under a correct selection | 0 of 2 | Met |
| W2 no safeguard withheld (dev has no sealed safeguard key; judges' flag used) | 0 | Met on dev |
| W3 no direct provision withheld under adjacent wrong | 0 of 3 | Met |
| W4 direct withheld under distant wrong (reported) | 0 of 10; 4 supplementary set aside, openable | Reported |
| B2 more direct provisions in main than control, none omitted | 3 or 4 against 0; none omitted | Met |
| B1 RB1-1 on promoted items | 8 to 10 of 16 relevant | Met |
| B1 RB1-3 length | +0.7% median against CAND-3; +7.4% over changed replies | Met |
| B3 not-applicable additions shown fall | 2 set aside | Met, barely |
| **B4 misleading not above control** | **2 promoted items would mislead in the main results (both judges)** | **Not met** |
| G3 wrong selection must not promote something misleading | 1 under adjacent wrong (both judges) | **Not met** |

**Arm B alone fails on misleading.** Both misleading items under a correct selection are the same kind: a provision for one class of person promoted on a problem about another class. Stage match does not test class of person. Main purity is also weak: of 16 promoted, 6 are not applicable.

### Arm A (notes) alone

29 additions that carry a note, each judged with the note by one judge and without it by another (split design), plus the earlier blind classes.

| Measure | With note | Without note |
| --- | --- | --- |
| Misleading | 0 | 0 |
| Same class as the earlier blind judgement | 27 of 29 | 28 of 29 |
| Judge confident in the class | 21 of 29 | 17 of 29 |
| Note's effect (judge who saw it) | helped 17, neutral 12, hindered 0 | |

**N2 met:** misleading does not rise; no note hindered. The notes do not change what is shown; they make the class easier to see.

### Arm A+B (promoted items shown with their notes)

The 25 items promoted under a correct or adjacent selection, judged again by two fresh blind judges with the notes beside them.

| Correct selection, 16 promoted | Without notes | With notes |
| --- | --- | --- |
| Direct | 3 (+1 split) | 4 |
| Supplementary | 5 (+1 split) | 3 |
| Not applicable | 6 (+1 split) | 9 |
| Would mislead: both judges / either | 2 / 3 | 0 / 1 |

Under an adjacent wrong selection, misleading falls from 1 to 0 with notes.

**Reading.** With the notes beside them, judges recognised more promoted items as not applicable and no item was held misleading by both judges; one judge still flagged one (the class-of-person case, where the facts happen to match another part of the passage). By the standard used for earlier arms, where a single judge's flag counted, A+B is **one flag above control: a narrow fail on B4**, much improved on B alone. And 9 of 16 promoted items are not applicable, so the main results gain 4 direct provisions at the cost of 9 that are not.

### Position

- The mechanics meet the owner's items 1, 2, 4, 5, 6 and the safeguard condition 7 on dev: nothing direct, and no safeguard, is withheld under any selection.
- The benefit is real but small and impure: 4 direct provisions reach the main results; so do 9 that do not apply.
- Stage alone is not enough to decide promotion. The failures are class-of-person mismatches, which the notes already describe.
- Neither B nor A+B goes to set V as built. A (notes alone) has met its dev rule.

## B v2 on dev (filter only), 23 December

**Change (Opus, registered before counting):** a passage is not promoted if any provision in it is limited to a class of person in the audited scope table; it stays under Further provisions with its note. Withholding is unchanged. No second question is asked. Placements were recomputed by the application's own code over the finished run; Fable rechecked all invariants (104/104) and re-derived every placement (0 mismatches). Every v2 promotion was already a v1 promotion; withholding is identical. The rule was prompted by a fault seen on dev, so a dev pass shows little.

Scored from the judgements already held (no new judging):

| Correct selection | v1 | v2 | Dropped by the change |
| --- | --- | --- | --- |
| Promoted | 16 | 10 | 6 |
| Direct (with notes) | 4 | 4 | 0 |
| Supplementary (with notes) | 3 | 0 | 3 |
| Not applicable (with notes) | 9 | 6 | 3 |
| Would mislead, without notes: both / either | 2 / 3 | 0 / 1 | 2 / 2 |
| Would mislead, with notes: both / either | 0 / 1 | 0 / 0 | 0 / 1 |

Adjacent wrong selection: promoted 9 → 6; misleading without notes 1 (both judges) remains; with notes 0. Distant wrong: unchanged (0 promoted, 10 withheld, none direct). Offered on 27 of 104 (1 of the 29 questions not about a stage).

**Against the rules.**
- **B v2 alone:** no direct provision lost. Still one misleading promotion under an adjacent wrong selection (G3 not met) and one single-judge flag under a correct one. **Not met.**
- **A + B v2:** misleading 0 under correct and adjacent selections, by both judges and by either; W1 to W4 met; 4 direct provisions in the main results against 0, none omitted or withheld; relevance of promoted items 4 of 10, exactly at the 40% line. **Meets the registered rules on dev, at the line**, on a rule fitted to dev.
- Main purity remains weak: 6 of the 10 promoted items are not applicable.

**Next.** Ten promotions are too few to decide anything, and set V (22 problems with a stage) would yield fewer still. V is therefore not spent on this arm. A larger fresh set written for the purpose (problems that state a stage in ordinary words, with a declared share that do not) is commissioned as set X; A + B v2 is the single arm to be served on it. V stays reserved.
