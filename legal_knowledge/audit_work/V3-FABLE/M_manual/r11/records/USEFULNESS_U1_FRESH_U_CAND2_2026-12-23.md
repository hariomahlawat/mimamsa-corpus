# U1 usefulness on fresh set U: frozen CAND-2 against L1+F1 (19–23 December 2026)

**Status:**
- Demonstrated result on a sealed set, one run per arm.
- Judging is blind AI judgement under rubric USEFULNESS_RUBRIC_U1 (e19e6c08…). It is not legal review.
- Set U (FRESH_SET_U_FROZEN, e678f092) was never seen by Opus. Its questions passed through the servers, and the logs went unread to holdback7/logs.

## Arms

| Arm | Build | Reply file |
| --- | --- | --- |
| CAND-2 | FREEZE_CAND2 (b12726e4…): L1+F1 + S-D + notes T′+S+R′+X+C2 (table 1fed74b6, 518 notes) on bin-A3h | u_CAND2.json, sha b72e15cb… |
| Reference | the same binary with Applicability and ServiceDemote unset, i.e. L1+F1 | u_L1F1.json, sha 95eee3bb… |

- Asker: u_ask.py (3a009186…), facts plus questions, once per problem. 24 problems per arm, 0 errors.
- Judging:
  - 48 units, blinded and shuffled into 4 batches.
  - Each problem's two arms went to different judges; no judge saw the same problem twice.
  - Judge files: uj_1–4 (334e86d2, 35837b43, 7220562c, 1adeab08). Map: map_SEALED (27a83667).
  - All 376 checklist items were judged.

## Evidence differences between the arms

- The evidence sets were identical in 24 of 24 problems, and the order was identical in 20.
- **S-D reordering:**
  - It moved a Navy instrument (Regulations for the Navy, or Navy Pension Regulations) later in four problems.
  - In only one of those (U21) did this change the first six: the Navy pension regulations dropped from 6th to 10th, and Army Regulations vol 1 moved into 6th.
- **Notes:** 43 notes were shown.

## Results (188 checklist items per arm)

| Measure | CAND-2 | L1+F1 |
| --- | --- | --- |
| Identifiable in the first six | 48 | 52 |
| Identifiable anywhere in the 10 | 56 | 58 |
| Judged misleading | 5 | 6 |
| Identifiable only because of a note | 0 | — |
| First six: PROVISIONS (40) | 12 | 14 |
| First six: AUTHORITIES (26) | 11 | 12 |
| First six: PROCEDURES (25) | 4 | 4 |
| First six: COURSES (29) | 4 | 4 |
| First six: EXCEPTIONS (28) | 3 | 4 |
| First six: FACTS (40) | 14 | 14 |

## Reading

- **The arms are not distinguishable on U1.**
  - All 9 item-level disagreements (95% agreement) fall where both arms showed the same passages in the same first-six positions, or where the judges cited passages present in both arms.
  - So each is a difference between judges, not between builds. That matches the earlier second-reader agreement of 95%.
  - The 52 versus 48 gap is judge variance and must not be read as a loss.
- **Notes add nothing measurable to identifying checklist points: 0 of 188.**
  - This is expected by design. Notes qualify the passages shown; they do not add law.
  - Their measured value stays where K/Q found it: 0 false qualification and 25 helpful qualifications across stages.
- **S-D:** its one first-six change (U21) did not move any judged point.

## Absolute level, the main product finding

On realistic problems the frozen candidate makes about 28% of the needed points identifiable in the first six, and about 31% anywhere.

| Dimension | Identifiable |
| --- | --- |
| Exceptions | 3–4 of 28 |
| Procedures | 4 of 25 |
| Courses of action | 4 of 29 |
| Authorities | about 45% |
| Provisions | about 33% |

This repeats the dev picture on 40 cases (L1+F1 at 104 of 421 in the first six). The binding constraint on commander usefulness is retrieval reach for procedures, remedies and exceptions, not applicability labelling.

## Verdict

- CAND-2 shows **no usefulness loss** against L1+F1 on fresh set U, within judge variance, and no increase in misleading items.
- Its added value is safety and qualification (S-D and notes), as measured on K/Q.
- It does not improve the reach of retrieval.
