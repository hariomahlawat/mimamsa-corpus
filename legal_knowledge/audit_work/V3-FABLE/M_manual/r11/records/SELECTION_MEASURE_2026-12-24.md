# How a change to the choice of passages will be judged (24 December 2026)

Fixed before any design exists. Applies to any mechanism that adds, removes, replaces or reorders main passages. RB1 v1.1 is unchanged and applies as well; this adds the officer's page (CE1) to it.

**Baseline (CE1, build a8ab97ea, 40 development cases, both readers agreeing):** critical points in the main passages 50 of 179; useless main passages 230 of 381; directly applicable 100; cases with a misleading item 17. Between the two readers the totals differ by 0 of 51 critical points and 10 of about 270 useless passages.

**Claim, named in the registration before building.** One of:
- **S1, better choice:** more of the critical law on the page and less that is useless.
- **S2, pruning only:** less that is useless, nothing lost. No claim about coverage.

| Condition (both readers agreeing) | S1 | S2 |
| --- | --- | --- |
| Critical points in the main passages | at least 10 more than the comparison | no fewer |
| Critical points lost that the comparison shows | at most 3, each listed | 0 |
| Useless main passages | at least 20% fewer | at least 25% fewer |
| Directly applicable main passages | no fewer | no fewer |
| Cases with a misleading item | no more | no more |
| Median length of the main passages | no more than 5% longer | shorter |

All conditions must hold. Moving a useful passage to the collapsed part or to a link counts as losing it from the main passages. Links and collapsed passages are counted separately and never offset a loss.

**Reading.** The comparison build is captured and read again in the same run, not taken from the CE1 figures. Both versions are balanced inside every reader's file and no agent sees a case twice. Two readers. The points, tiers and questions are those of CE1.

**What a pass allows.** The 40 cases have been seen and used for diagnosis, so a pass allows one sealed evaluation of a complete candidate and nothing more. A narrow miss goes to the owner; the figures are not moved.

**What must be stated in the registration:** the operational deficiency; why the design differs from the arms already closed; the expected size of the gain; that no provision is listed by hand, no mapping comes from the cases, and nothing from a case's answer key is used; and that an inferred fact is never shown to the officer as a fact.

AI judgement, not legal review. If the readers are again the same model family as the application's author, that is stated with the result.
