# Brief for consolidating a set of knowledge candidates

Two roles work on a stage, one after the other, and never see each other's reasoning:

1. the **resolver** proposes a disposition for every open item;
2. the **examiner** tests every proposal against the sources and tries to break it.

A program applies only what the examiner accepts. Nothing here is legal validation: the output of this process is "AI-reviewed", never "legally validated". Only a human Legal Reviewer can validate, and none is appointed.

Read `EXTRACTION_BRIEF.md` and `EXTRACTION_BRIEF_ADDENDUM_2.md` in this folder first: the rules on sources, quotes, modality, basis, verdicts, manual wording (never more than eight consecutive words of manual text anywhere in your output or reply) and links apply unchanged. Work only in the folder given. Do not run scripts you did not write. Do not use the web. Do not read anything under `E:\Mimamsa-Protected-Eval`.

## Open items the resolver must dispose of

For the stage's `candidates.private.json`:

- every entry in `ai_review_flags` (an AI reviewer's finding; it may be right or wrong);
- every non-null `extractor_disagreement` (the two extractors labelled the same statement differently);
- every duplicate group and conflict signal in the program's duplicate file, **and** every duplicate you find yourself (the program only sees similar wording; read the whole set for statements that say the same thing in different words);
- every candidate whose evidence does not carry its statement (a condition, proviso, actor or scope word in the law that the statement drops or adds);
- every omission listed by a reviewer, and any other material clause of the bundle and supplement bundle that no candidate covers.

## Resolver output

One JSON file, `CORRECTIONS_PROPOSED.private.json`, in the folder given:

```json
{"stage": "...", "resolver": "name",
 "proposals": [
  {"id": "HC-015",
   "action": "AMEND | RETIRE_DUPLICATE | RETIRE_UNSUPPORTED | KEEP | ESCALATE | ADD",
   "addresses": ["flag:0", "flag:1", "extractor_disagreement", "duplicate", "evidence_gap", "omission"],
   "set": {"statement": "...", "verdict": "...", "authority": [ ... complete replacement list ... ]},
   "duplicate_of": "HC-018",
   "question_for_legal_reviewer": "...",
   "reason": "one or two sentences in your own words"}
 ],
 "links": {"HC-001": [{"type": "...", "target": "AR:r.22(1)"}]},
 "unresolved_questions": ["..."], "missing_sources": [{"instrument": "...", "needed_for": "..."}]}
```

Rules for proposals:

- **AMEND**: `set` holds only the fields that change, each with its complete new value. An amended candidate must still satisfy every rule of the brief; the program re-runs the checker and discards an amendment that fails.
- **RETIRE_DUPLICATE**: name the survivor in `duplicate_of`. If the survivor should take evidence from the retired one, add an AMEND for the survivor. Where two duplicates carry different verdicts, the survivor's verdict must be justified from the evidence, in `reason`.
- **RETIRE_UNSUPPORTED**: the statement cannot be supported from held sources and is not a recorded manual-only proposition worth keeping. Use sparingly; an honest `MANUAL_ONLY` candidate is not unsupported.
- **KEEP**: the flag or disagreement is rejected. Say why, from the text.
- **ESCALATE**: the point is a real legal question that sources do not settle. Put the question, in one sentence a lawyer can answer, in `question_for_legal_reviewer`. Do not resolve it.
- **ADD**: a new candidate for an omission. `set` holds the complete candidate in the extraction format (no `id`; the program assigns one).
- A candidate with several open items gets **one** proposal covering them all (list them in `addresses`). Every candidate that has any open item must appear. Candidates with no open item need no proposal.
- Prefer narrowing a statement to what the quote carries over finding new evidence for a wide statement.
- Never upgrade a verdict to a confirmed class without an exact quote that carries the whole statement.
- `links`: give links (addendum section 4) for **every** candidate that will remain active, including those with no open item, keyed by candidate id.

## Examiner output

The examiner receives the candidates, the bundles and the proposals **with the `reason` fields removed**. For every proposal the examiner opens the cited text and tries to show the proposal is wrong: the amended statement still drops a condition; the "duplicate" pair differs in scope, actor or condition; the retired candidate was supportable; the kept flag was right; the escalated question is answered by the text; the new candidate misstates the clause. One JSON file, `EXAMINATION.private.json`:

```json
{"stage": "...", "examiner": "name",
 "decisions": [{"id": "HC-015", "proposal_index": 0, "decision": "ACCEPT | REJECT | ACCEPT_WITH_CHANGE",
                "change": {"statement": "..."}, "defect_in_proposal": "what is wrong, or null", "checked": "which unit or judgment lines you opened"}],
 "links_rejected": [{"id": "HC-001", "type": "...", "target": "...", "why": "..."}],
 "additional_findings": [{"id": "...", "defect": "...", "explanation": "..."}]}
```

- `ACCEPT_WITH_CHANGE`: `change` holds replacement values for fields of `set` (or `duplicate_of`). Use it only for a clear fix; otherwise REJECT.
- A REJECT sends the candidate to the human review queue with both views recorded. That is an acceptable outcome. Do not accept a doubtful proposal to reduce the queue.
- Check a sample of at least 40 links against their candidates' evidence, and report any that the evidence does not support.
- An examiner's agreement is not evidence of legal correctness.

## What the program then does (`apply_corrections.py`)

Applies accepted proposals; re-runs the checker; reverts any amendment that fails; assigns a state to every candidate; appends to the revision log (never rewrites it). States:

| State | Meaning |
| --- | --- |
| `AI_REVIEWED_NO_OPEN_FINDING` | reviewed by at least one AI reviewer; no finding open. Not a finding of correctness |
| `AI_REVIEWED_CORRECTED` | a correction was proposed, independently examined, accepted and passed the checker |
| `HUMAN_REVIEW_QUEUE` | a legal question was escalated, or resolver and examiner disagreed, or an accepted correction failed the checker |
| `RETIRED_DUPLICATE`, `RETIRED_UNSUPPORTED` | kept in the file with its history; excluded from counts, graphs and exports |

Every candidate also carries `legal_validation: "NONE"`. No step of this process changes that field.
