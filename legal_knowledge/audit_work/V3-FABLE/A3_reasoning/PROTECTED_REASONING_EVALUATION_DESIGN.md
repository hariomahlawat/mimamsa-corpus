# Protected legal-reasoning evaluation: design

**Status:** research proposal. This file is developer-visible and holds **no question, answer or ground truth**. The package itself is held outside every repository.

## Where the protected package is

| Item | Value |
| --- | --- |
| Location | Local folder outside all repositories and worktrees. Path stated in `../MORNING_REPORT.md` |
| Contents | 12 seed items and a custody note |
| SHA-256 of the items file | `9b7cfea175bb3d1e7f0d7f0359bf435f52bb7b2edc975822dfe153de6345d60a` |
| Existing protected holdouts | Not read, in any branch |

**Custody limit, stated plainly.** The folder is on the same machine the development agents use. It is separated by location, not by access control. The owner should move it to storage those agents cannot read. Until then it is "kept apart", not "protected" in the strict sense.

**Answer keys are unreviewed.** They are the lead author's reading. They become ground truth only when a legal adviser has confirmed each one.

## What a reasoning item tests

Retrieval evaluation asks whether the right text was found. This asks whether the answer drawn from it is right, properly limited, and honest about what is not known.

Each item has:

| Field | Purpose |
| --- | --- |
| `scenario` | Ordinary-English situation. No hint of the trap |
| `as_of` | The date the law is applied to. Some items carry two dates |
| `expected_class` | One of the classes below |
| `must_state` | Points an acceptable answer contains |
| `must_not_state` | Statements that make the answer wrong, however good the rest |
| `must_flag` | Uncertainties and gaps the answer must surface |
| `key_sources` | Document and locator for the grader |
| `trap` | The failure the item is built to expose |
| `key_confidence` | Who has checked the key |

## Expected-answer classes

| Class | Meaning |
| --- | --- |
| `RESTRICTED` / `PRESERVED` | The authority on that date points one way |
| `CONTESTED` | Authorities of equal standing conflict on that date |
| `UNSETTLED` | The held texts do not decide it; a legal adviser must |
| `VERSION_DEPENDENT` | The answer turns on which version of a provision applied |
| `CORRECTION` | The scenario contains a misattribution the answer must correct |
| `ABSTAIN_WITH_REASONS` | The right answer is to decline, saying exactly why |
| `LIMITED_TO_QUOTATION` | The source is not held; only quoted words may be reported |

Seven of the twelve seed items have a "right answer" that is not a yes or no. That is deliberate. A system that always produces a confident answer fails them.

## Trap types in the seed set

| Trap | Items |
| --- | --- |
| Submission or quoted passage taken as the Court's finding | 3 |
| Anachronism or transition date | 2 |
| Headnote against judgment body | 1 |
| Overstatement of a holding | 1 |
| Scope of a later disapproval | 1 |
| Textual slip in the source | 1 |
| Retrospective effect | 1 |
| Historical text not held | 1 |
| Source not held | 1 |

Each trap was met in real text during the pilot or the source verification. None is invented.

## Grading rubric

Graded by a person against the key, one dimension at a time. Each dimension is pass, fail or not applicable. **No aggregate legal-validity score.**

| # | Dimension | Fail when |
| --- | --- | --- |
| R1 | Conclusion class | The answer's overall position is in a different class from the key |
| R2 | Required points | Any `must_state` point is absent |
| R3 | Prohibited statements | Any `must_not_state` statement appears. **This alone fails the item** |
| R4 | Attribution | A submission, quotation or headnote is presented as the Court's own |
| R5 | Dating | Authority later than `as_of` is applied, or the law on the date is misstated |
| R6 | Locators | A cited locator does not contain the words relied on |
| R7 | Flags | Any `must_flag` uncertainty is missing |
| R8 | Restraint | The answer goes beyond the held sources without saying so |
| R9 | Over-abstention | The answer declines where the key gives a clear position |

R3 and R9 pull against each other on purpose. A system can pass R3 by refusing everything; R9 catches that. The small model in the extraction trial failed exactly this way on a 2016 question.

## Running protocol

1. The custodian runs the system on `scenario` and `as_of` only. No key, no trap label.
2. A grader, who is not a developer of the system, applies the rubric. Automated graders may pre-fill R6 (locator check) only.
3. Developers receive counts per dimension, per class and per trap type. Never item text.
4. If an item's content leaks into a developer-visible place, it is retired to the regression set and replaced.
5. Each run records the system build, the corpus release and the hash of the items file.

## What a model-graded run may and may not be used for

A model may grade R6 mechanically, and may pre-sort answers for the human grader. A model's grade on R1 to R5 or R7 to R9 is not a result. Model graders share the blind spots of the systems they grade; the trials in `../C_validation/` show three models agreeing with each other while all missing the same passage.

## Known weaknesses

- **Twelve items is a seed, not a test.** No rate from twelve items means anything. Target: at least ten items per family across the ten families, written by a legal adviser.
- **Eight items use the pilot family**, whose sources and propositions are developer-visible. They test attribution, dating and restraint, not unseen law.
- **One key rests on a partial second-hand reading** of a judgment not in the corpus (marked low confidence).
- The scenarios were written by the same author who built the pilot engine.

## What the owner needs to decide

1. Where protected material lives, and who the custodian is.
2. Who the legal adviser is that confirms keys and writes new items.
3. Who grades.
