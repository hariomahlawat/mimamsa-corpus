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
