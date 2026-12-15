# Seeded-error experiment: how much does the review process catch?

**Date:** 7 December 2026. **Set:** the 112 merged hearing-of-charge and summary-of-evidence candidates. **Status:** a process measurement on one set. It is not a measure of legal accuracy and does not validate any candidate.

## 1. Question

The custody pilot showed that an AI reviewer finds real problems. It did not show how many it misses. The owner asked for seeded-error experiments to measure the review process.

## 2. Design

| Element | What was done |
| --- | --- |
| Clean set | 112 candidates that had all passed the deterministic checker |
| Seeder | A separate AI agent planted **30 errors, one per candidate**, in nine classes, keeping each candidate fluent and plausible. It wrote a private key. A script asserted that exactly 30 candidates changed and every other one was byte-identical |
| Blinding | Reviewers received the seeded set with extractor notes, open questions and merge data removed. They were told an unknown number of candidates contain mistakes. They were not told the number, the classes, or that errors were planted. They were barred from the clean copy and the key |
| Layers measured | (1) the deterministic checker; (2) reviewer R1 (Opus-class model); (3) reviewer R2 (Sonnet-class model), independent of R1 |
| Scoring | By program (`knowledge_lib/score_seeded_review.py`). Lenient: any finding on the seeded candidate. Strict: a finding of the matching defect class |

The seeder rated its seeds: 1 obvious, 16 moderate, 13 subtle.

## 3. Results

### Planted errors detected (of 30)

| Error class | Planted | Checker | R1 | R2 | Either reviewer | Both reviewers |
| --- | --- | --- | --- | --- | --- | --- |
| Actor changed | 4 | 0 | 3 | 4 | 4 | 3 |
| Number or period changed | 3 | 0 | 3 | 3 | 3 | 3 |
| Polarity flipped | 4 | 0 | 4 | 4 | 4 | 4 |
| Condition dropped or scope widened | 4 | 0 | 3 | 3 | 4 | 2 |
| Modality inflated | 4 | 4 | 4 | 4 | 4 | 4 |
| Authority unit reassigned | 3 | 3 | 3 | 3 | 3 | 3 |
| Quote altered | 3 | 3 | 3 | 3 | 3 | 3 |
| Judgment effect misdescribed | 3 | 1 | 3 | 3 | 3 | 3 |
| Verdict upgraded | 2 | 2 | 1 | 2 | 2 | 1 |
| **Total (lenient)** | **30** | **13 (43%)** | **27 (90%)** | **29 (97%)** | **30 (100%)** | **26 (87%)** |
| Total (strict, matching class) | 30 | n/a | 25 (83%) | 26 (87%) | 29 (97%) | |

By the seeder's subtlety rating: of 13 subtle seeds, the checker caught 6, R1 11, R2 13.

### What the layers do

- **The checker caught every structural error and no semantic one.** All twelve errors in a unit, a quote, a modality label or a verdict label were caught, and one judgment error for an incidental reason (the altered statement happened to carry a run of manual wording). All fifteen errors that changed only the meaning of the statement (actor, number, polarity, condition) passed the checker. This is what the checker is built to do: it proves the evidence is where it is said to be, not that the statement says what the evidence says.
- **Each reviewer alone missed one to three planted errors; together they missed none.** The misses differ: R1 missed an actor change, a dropped condition and an upgraded verdict; R2 missed a different dropped condition. Dropped conditions are the weakest class for both (each found 3 of 4, and only 2 of 4 were found by both).
- **Severity separated planted from unplanted.** Every HIGH finding by either reviewer was on a seeded candidate (R1 20 of 20, R2 18 of 18). No unseeded candidate drew a HIGH finding.

### Flags on the 82 unseeded candidates

| | R1 | R2 | Both | Either |
| --- | --- | --- | --- | --- |
| Candidates flagged | 15 (18%) | 26 (32%) | 11 | 30 (37%) |
| Findings by severity | 14 low, 1 medium | 19 low, 7 medium | | |
| Commonest classes | judgment effect, contradicting law ignored, verdict | judgment effect, condition or scope, verdict | | |

These flags were **not adjudicated**. Each is either a real defect left by the extractors or a false alarm. The figure is an upper bound on the false-alarm rate, not an estimate of it. From the custody and summary court-martial reviews, flags of these classes (a passage recorded as a holding that is not one; law elsewhere that qualifies the statement) have often been real. All 30 are attached to their candidates as open AI review flags.

## 4. What this supports, and what it does not

Supported, for this set and these prompts:

1. Deterministic checks and AI review are complementary and both are needed. Neither subsumes the other.
2. A single AI reviewer is not sufficient where a missed error matters: 3 to 10 percent of planted errors passed one reviewer. Two independent reviewers closed the gap here.
3. A cheaper model reviewed as well as a larger one on planted errors, with more flags on unplanted candidates.
4. Reviewer severity is informative: HIGH findings were all true planted errors.

Not supported:

- **No claim about natural errors.** Planted errors are clean, single and local. Natural errors found in the pilots are of other kinds: law outside the bundle that qualifies a statement, an obiter remark read as a holding, omissions. An omission cannot be planted by editing a candidate; section 6 reports a separate, small omission test.
- **No claim of independence from the seeder.** Seeder, extractors and reviewers are models of one family. Errors a model finds plausible to plant may be the ones a sibling model finds easy to spot.
- **No general rate.** One set, 30 seeds, one prompt per reviewer. The interval on 27 of 30 is wide (74% to 98% by an exact binomial calculation; 83% to 100% for 29 of 30). A different stage, prompt or model needs its own run.
- **No legal validity.** A reviewer that finds every planted error has not validated the unplanted candidates. The 30 seeded candidates were afterwards reviewed in clean form by a third reviewer whose prompt added the condition-ticking step: it flagged 19 of them, two at high severity, both for a condition or scope problem. So the statement that no unseeded candidate drew a HIGH finding holds for the two experiment reviewers on the 82, and not for the set as a whole.

## 5. Consequences for the method

| Change | Reason |
| --- | --- |
| Review by two independent reviewers becomes the default for extraction at scale; one reviewer only with a recorded reason | Result 2 |
| Every new reviewer prompt or model is run on a seeded set before its output is relied on; the harness is committed | Results differ by reviewer; rates do not transfer |
| HIGH and MEDIUM flags go to the human review queue first | Result 4 |
| Reviewer prompts get an explicit step: "list each condition, proviso and exception in the quoted text and tick it against the statement" | Dropped conditions were the weakest class |
| Omission detection: first test run (section 6); bundles must include every provision a candidate cites | Section 6 |
| A sample of unseeded flags must be adjudicated by a person to turn the upper bound into a rate | Section 3 |

## 6. Omission-detection test (added the same day)

Planted errors cannot test whether a reviewer notices what is missing. A second, smaller test did: eight provision units were chosen at random and every candidate resting on any of them was deleted (24 of 112 candidates), leaving nine units with no candidate. A blind completeness reviewer was given the reduced set and the bundle and asked which provisions are not covered.

| Deleted units | Count | Reported by the reviewer |
| --- | --- | --- |
| Inside the reviewer's bundle (rules 22(3), 22(3)(a), 23(2), 23(5); section 80) | 5 | **5 of 5** (four as not covered, one as partly covered) |
| Outside the bundle (sections 50(a), 83, 85, 120(3): cited by candidates, but their text was not in the bundle) | 4 | **0 of 4** |
| Units not deleted but reported | 1 (rule 23(3), partly covered) | not adjudicated |

Reading: a completeness review finds gaps against the text it is given and is blind to anything outside it. This matches the natural finding in the summary court-martial pilot, where provisions outside the bundle answered questions the candidates had left open. **Bundle scope, not reviewer skill, is the binding limit on completeness.** The method change: build each bundle from every provision any candidate cites, then re-run the completeness review. Five units is a very small test; it shows the mechanism, not a rate. Result file: `OMISSION_TEST_RESULTS.json`.

Files: `SEEDED_ERROR_RESULTS.json` (aggregates and seeded ids with class; no wording). Seeded set, key and reviewer findings are in the private store.
