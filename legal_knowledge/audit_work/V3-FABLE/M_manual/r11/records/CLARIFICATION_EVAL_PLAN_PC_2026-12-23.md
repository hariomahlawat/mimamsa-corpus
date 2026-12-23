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
