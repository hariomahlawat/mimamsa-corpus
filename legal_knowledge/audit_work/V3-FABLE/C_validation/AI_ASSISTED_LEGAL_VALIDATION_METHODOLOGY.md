# AI-assisted legal validation methodology

**Status:** research proposal for review. It does not change the existing legal validation framework, `EVIDENCE_STANDARD.md` or `SOURCE_AUTHORITY_POLICY.md`, which stay controlling. AUTH-LEDGER stays at v0.

## The principle

A legal proposition passes through three kinds of check. Each catches different errors. None substitutes for another.

| Check | What it can establish | What it cannot |
| --- | --- | --- |
| **Deterministic** | The words are in the source, at this place, in this version | What the words mean |
| **Independent AI review** | A second reader found nothing wrong, or found something | That the proposition is right |
| **Legal adviser** | The proposition is right, for a stated scope and date | — |

**Agreement between AI agents is not validation.** In the trials three models agreed with me on 85 of 85 speaker labels, and all four of us had missed a Constitution Bench passage on the point. Models of one family share blind spots. The record must show which check each item passed, never a blended confidence figure.

## What each tier does

### Tier 1: automated, deterministic. Run on everything, every time.

| Check | Rule | Fails closed? |
| --- | --- | --- |
| Source identity | Document hash matches the release manifest | Yes |
| Quote | The quoted words occur at the stated offsets in the stated text version | Yes |
| Locator | Page and line agree with the offsets | Yes |
| Role and kind | A proposition recorded as the Court's is supported only by spans with a court role | Yes |
| Bench line | Judges' names parsed from the cover; count recorded, with the span | Flag if unparsed |
| Dates | Decision date present; no treatment dated before the treating decision | Yes |
| Second-hand authority | A proposition from a source not held is marked quoted, and tied to the judgment that quotes it | Yes |
| Section version | For a cited provision and date, the section record and its amendment history are consulted | Flag where history is undated or the old text is not held |
| Citation resolution | Each cited case resolves to exactly one held document, or is marked unresolved | Flag |
| Replay | Rebuilding from the log reproduces the recorded answer hash | Yes |

What Tier 1 cannot see, shown by the trials: an omitted passage; a paraphrase wider than its quote; a wrong role label that is internally consistent.

### Tier 2: independent AI review. Run on every proposition that could support an answer.

Three separate jobs, each blind to the others' output.

| Job | Brief | Trial evidence |
| --- | --- | --- |
| **Second extraction** | Extract from the text without sight of the first extraction. Diff the two | Found one omission in the lead author's work |
| **Adversarial review** | Attack each proposition against the text: wrong voice, overstatement, omitted contrary passages, treatment scope | 7 material findings, 4 confirmed as real faults |
| **Treatment reading** | Read each deterministic treatment candidate and say what it is, with the span | Not yet run by AI. Read by the lead author: 2 of 8 real |

Rules that make Tier 2 worth having:

- **Independence is engineered, not assumed.** Different prompts; no shared context; where the offline deployment allows, a different model vendor for at least one job. Record the model and prompt version of each.
- **Reviewers must cite line numbers and quote.** A finding without a locator is discarded.
- **Reviewers must list what they did not check.** The adversarial reviewer did, and that list is as useful as its findings.
- **A reviewer's "no fault found" changes nothing.** Only findings change the record. The state moves to `INDEPENDENT_AI_REVIEWED`, which means reviewed, not approved.
- **Every finding is checked against the text before it is applied**, by a deterministic check where possible and otherwise by a person.

What Tier 2 does poorly: holding against passing remark (three models gave 29, 36 and 44 holdings for the same judgments); scope of a disapproval; anything that needs a source not held.

### Tier 3: legal adviser. Required before anything is relied on.

These need a qualified human and no automation should attempt to settle them:

1. Whether a statement is ratio or a passing remark.
2. What a later disapproval reaches. Example open now: does Parashotam Dass dispose of Shri Kant Sharma's statement on Article 227(4)?
3. Which authority prevails where benches conflict, and whether a decision is per incuriam.
4. Whether a later declaration of law affects acts done before it.
5. Which dates control: conduct, proceeding, procedural step, or review. And any saving or transitional provision.
6. Whether a provision's text on a date is what the held record shows, where the amendment history is incomplete.
7. Whether the corpus is missing an authority that changes the answer.
8. The wording of any proposition a user will see as guidance.

The adviser's decision is recorded with name, date, scope, the spans relied on, and the tier of approval, through the designation the project has yet to create. Admin capacity does not record legal approval.

## States of a proposition

```
AI_CANDIDATE
   └─ Tier 1 passes ─▶ CHECKED_DETERMINISTIC
         └─ Tier 2 run, findings resolved ─▶ INDEPENDENT_AI_REVIEWED
               └─ adviser decision recorded ─▶ LEGAL_REVIEWED (scope, date, reviewer)
                     └─ existing framework ─▶ AUTH-LEDGER entry
```

- Any correction or new contrary material returns the proposition to `AI_CANDIDATE` for the affected scope.
- The first three states are all "research candidate" to a user. The interface shows the state by name.
- Nothing below `LEGAL_REVIEWED` may be shown as guidance, a checklist item or a template requirement.

## How the adviser's time is spent

The adviser should read what machines cannot settle, in this order:

1. Items where the two extractions disagree.
2. Adversarial findings the lead could not resolve.
3. Every treatment candidate confirmed as real, and every one marked uncertain.
4. A random sample of items nobody flagged. This is the only measure of what all the machines missed, and it is the number that says whether the method works.

Item 4 must not be skipped when time is short. Without it there is no estimate of the undetected error rate.

## What may be claimed, and when

| Claim | Permitted when |
| --- | --- |
| "Every quotation is verified against the source" | Tier 1 quote check passes for the release |
| "Reviewed by an independent AI reader" | Tier 2 jobs recorded for the item |
| "X% of propositions were correct" | Only for a stated sample that an adviser read, with the sample size and how it was drawn |
| "Validated" or "authoritative" | Only through the existing framework |

No figure from the trials in `TRIAL_RESULTS.md` supports a general accuracy claim. They cover one family, three judgments, one author, one model family and no legal adviser.

## Known weaknesses of this method

- It finds omissions only if some reader notices them. An authority absent from the corpus and unknown to every reader stays invisible. The adviser's item 7 is the only defence.
- Independence between models of one vendor is partial at best.
- The deterministic checks depend on the text rendition. Paragraph numbers differ between renditions of the same judgment; locators must name the rendition.
- Speaker labels were set by reading. A deterministic labeller from headings ("Submissions on behalf of...") would help for reported judgments and has not been built.
