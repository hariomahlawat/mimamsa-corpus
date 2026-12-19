# PREREG_A amendment A5: blind audit of Opus's provision scope table v1 (19 December 2026)

**What was audited:** Opus's scope table, sha 70e59bd1 (1,498 units; 76 scoped, 1,422 GENERAL).
- **Sample:** seed 0x70e59bd1. 60 of the 76 scoped units and 40 GENERAL units, shuffled.
- **Reader:** one AI reader labelled the personnel category each unit AFFECTS, from the unit text only, without seeing Opus's labels.
- **Status:** this is AI reading (Fable-commissioned self-audit, not independent or legal verification).
- Unit numbers only are given here. The table holds Regulations text and stays local.

## Precision of scoped labels (gate: ≥ 95%)

An error counts when Opus's label would make a provision **incompatible with a person the reader finds it covers**. That is the error that would wrongly label or demote a provision.

The reader's OTHER_RANKS for "persons other than officers" (AA s.26, s.91) came from Fable's own example mapping in the brief. Literally, the phrase covers JCOs, WOs and NCOs too. So Opus's label is counted correct there.

| Item kind | Units (Opus label → reader) | Count |
| --- | --- | --- |
| Officer label where the officer is only the person exercising a duty or power | Regs Vol I paras 353, 616, 862, 757, 913, and para 51 (arguable) | 6 |
| A mixed paragraph labelled by one limb | Regs paras 395 (NCO; also sepoys), 1340 (officer; also JCO/WO/OR), 324 (officer; also JCO/WO/OR) | 3 |
| Wrong category | Regs para 177 (officer; the reader finds JCO) | 1 |

- **Result: 50/60 correct = 83%** (85% if para 51 is counted correct). **FAILS the 95% gate.** Under PREREG_A the table is not used.
- **Minor, not counted as errors:** paras 417 and 623 differ only in whether NCOs are included. Opus's label is the more lenient, so it would not cause a wrong demotion.

## Missed scope among GENERAL units (reported, not gated)

The reader found a category limit in **10 of 40 GENERAL units (25%)**:
- AA s.120 (the SCM limit in sub-s. 3), AA s.119 (WO proviso);
- Regs paras 1337, 178, 106, 746, 1012, 331, 931, 157.

## Main causes, for the next version

1. **Duty and command paragraphs.** In the Regulations, a heading such as "duties of officers" or "commanders" names the person who performs the duty, not the person affected. The A2 rule must apply to headings too, not only to "by …" clauses and role words.
2. **Mixed units.** Paragraphs whose limbs address different categories need MIXED, meaning no action, rather than the first limb's category.
3. **Sub-section provisos** (AA s.119, s.120) are missed when the first sentence is general.

The question-side audit is still in progress and is recorded separately.
