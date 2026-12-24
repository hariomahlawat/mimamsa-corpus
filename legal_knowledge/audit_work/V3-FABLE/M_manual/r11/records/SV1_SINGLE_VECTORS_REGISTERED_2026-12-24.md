# SV1: vectors a site can reproduce, against the evaluated ones (registered 24 December 2026)

Written before any question exists, before either arm is asked anything, and before any reading. AI judgement throughout, not legal review.

**Why now.** A signed site re-embeds a sample and compares it with the released vectors. The evaluated WP7 vectors were made in batches of 16 and the model's output depends on the batch, so they fail (0.029 against a tolerance of 0.0001) and the site would search by words only. Vectors made one text at a time pass. They change answers: 149 of 933 main passages over 114 seen questions (Opus). This is a stated operational deficiency, not a ranking experiment. The tolerance is not in question here and stays.

**What is already known, and stands.** On 19 December such vectors FAILED the registered gate of no keyed loss (15 gained, 5 lost; decision PD-V1-01). That result is not reopened. The gate is kept below unchanged.

## Arms
- **B:** WP7 as evaluated, batched vectors.
- **S:** the same program, library, profile and tables, with `meaning-r22-exp18g-single.mvs` (SHA-256 beginning 4d593b73).

Only the vector file differs. Opus supplies the program hash, release name, settings and both vector hashes before the run. Neither arm changes afterwards. The two arms must agree exactly when both are given the same vector file (10 seen questions); otherwise the run is invalid.

## Questions
80 new ones: 40 officer problems and 40 plain questions, spread over discipline, administrative action, courts of inquiry and court-martial procedure, remedies, and pension and disability. The writers see only held prints. No question names a provision or an instrument. Other agents mark the critical provisions from the question alone; a provision counts when writer and marker both name it. Every key is checked against its page. The set stays sealed from Opus and is used once. Sets W and Z stay unopened. Fingerprints are added here before either arm is asked.

## Tests

**Test 1, the standing gate.** No critical provision shown by B is missing from S. Reported as pass or fail, with every loss.

**Test 2, net effect.** All needed:

| # | Condition |
| --- | --- |
| 1 | Critical provisions shown in the main list: S not more than 2 percentage points below B, and the lower end of the 95% interval (resampled by question) above −5 points. |
| 2 | Critical provisions in the first six: S not more than 2 points below B. |
| 3 | Irrelevant share of everything shown (main list and collapsed): S at most 2 points above B (RB1-5). |
| 4 | Median characters in the main list: S at most 10% above B (RB1-3), and at most 20% above over the questions that changed. |
| 5 | Questions with a misleading passage, both readers: S no more than B. |
| 6 | Among passages shown by only one arm, the share that bears on the question is no lower for S than for B. |

If the interval in condition 1 is too wide to decide, the result is "not shown", which counts as not met. The set is not enlarged afterwards.

**Reading.** Two readers judge every question whose answer differs. They see the question and one arm's passages at a time, do not know the arm or the key, and no reader sees the same question twice. Conditions 3, 5 and 6 use both readers. Conditions 1, 2 and 4 are mechanical.

## What each result allows
- **Both tests pass:** S may replace B in the candidate, with this record.
- **Test 1 fails and Test 2 passes:** this is a FAIL of the standing gate. S is adopted only if the owner grants an explicit exception. Losses are listed for the owner by provision.
- **Test 2 fails:** S is not recommended. A signed site searches by words only until another remedy is found.

Test 2 is less strict than Test 1. It is here because replacing vectors always swaps some passages, so the owner needs the size and direction of the change. It does not replace Test 1.

## Reported, not gated
Results by area and by question type; the distance from the frozen CAND-3 anchor for the main-list length (WP7 itself stands by the owner's exception PD-Y-02); abstentions; time to answer.

## Limits
Questions, keys and reading come from one model family, which also built the application. Agreement among them is not independent confirmation. A pass approves neither the law shown nor signing; signing stays on hold.
