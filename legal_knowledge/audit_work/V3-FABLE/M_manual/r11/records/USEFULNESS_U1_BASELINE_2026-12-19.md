# Usefulness baseline U1: what an officer can identify from the evidence shown (19 December 2026, Fable)

**Basis:** the owner's consolidated directions, item 3.

**Rubric:** USEFULNESS_RUBRIC_U1, sha e19e6c08…, frozen before any judging.

**Checklist (oracle):** the 40 development case-study keys, giving 421 items: issues, exceptions and missing information. A tagger who saw no evidence assigned each item to one of six dimensions.

**Judging:**
- 120 units (40 cases × D6, L1+F1, R3), 1,263 item verdicts.
- Six blind AI judges. No judge knew the site, and no judge saw the same case twice.
- A second reader is checking a seeded 10% for agreement.
- This is **AI judgement, not legal review**.

**Format:** each cell is found in the first six / found anywhere / total, then "mis" = items where the evidence would push an officer the wrong way.

| Dimension (items) | D6 | L1+F1 (reference) | R3 |
| --- | --- | --- | --- |
| Applicable provisions (50) | 11 / 11, mis 1 | 12 / 15, mis 2 | 14 / 15, mis 1 |
| Competent authorities (31) | 13 / 13, mis 0 | 14 / 15, mis 0 | 14 / 15, mis 1 |
| Procedures and safeguards (43) | 13 / 13, mis 0 | 14 / 20, mis 1 | 16 / 23, mis 1 |
| Courses of action (18) | 6 / 6, mis 0 | 6 / 6, mis 0 | 5 / 5, mis 0 |
| Exceptions, limits, remedies (110) | 14 / 14, mis 6 | 15 / 20, mis 6 | 20 / 23, mis 6 |
| Additional facts needed (169) | 40 / 40, mis 0 | 43 / 52, mis 3 | 53 / 61, mis 2 |
| **All (421)** | **97 / 97 (23%)** | **104 / 128 (30%)** | **122 / 142 (34%)** |

**Findings (demonstrated on these 40 cases, under the limits above):**
1. **Usefulness is low across the board.** Even the best arm lets an officer identify only about a third of what a realistic problem needs.
2. **The weakest dimensions are exceptions, limitations and remedies, followed by applicable provisions and courses of action.**
   - Exceptions: 18–21% found.
   - Applicable provisions: 22–30% found.
   - Courses of action: about a third found, and no arm improves it.
3. **L1+F1's extra places 7–10 add real usefulness.** They raise items found anywhere from 97 to 128, a 32% rise. Most of the gain is in facts, procedures and exceptions. This complements the precision finding that places 7–10 are mostly irrelevant: they carry a few high-value items among much noise.
4. **R3's direction is the most useful so far**, at 122 items in the first six against 104 for the reference. It did not pass its retrieval gate, because of 1 keyed loss and Z @6.
5. **Misleading items concentrate in exceptions**: 6 per arm.

**Product priorities this suggests (Fable's view):**
- **Exceptions and remedies.** Proviso, saving, appeal and petition provisions are under-retrieved. Stage X notes may help a reader notice them, but the main gap is that they are never retrieved at all.
- **Courses of action.** The disposal routes (summary disposal, the court-martial types, administrative action) are rarely shown together. This links to the planned proceeding/forum map.
- **Recall over the first six.** About 70% of needed points are absent from all 10 places, so ranking changes alone cannot close the gap.

**Second reader (a seeded 12 units, 121 item verdicts, judged blind):**
- Agreement 95%, Cohen's kappa 0.89.
- Found vs not found agrees in 95% of verdicts. Disagreements split both ways: 3 + 1 were raised by the second reader and 2 lowered.
- The U1 figures are stable enough to compare arms. Treat differences of 5 items or fewer per dimension as noise.
