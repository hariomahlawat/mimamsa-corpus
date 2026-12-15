# Corpus source-coverage interface (V3, owner direction 6)

This folder answers one question: **are the sources an evaluation question relies on in the corpus, and in what state?**

It is **corpus coverage testing**. It is not an evaluation of answers or of legal reasoning; that is a separate instrument for the legal-knowledge stream, with its own schema. Golden-set content is authored separately (assigned to Astra). Nothing here creates or reads evaluation questions or answers.

| File | Role |
| --- | --- |
| `SOURCE_CITATION_SET.schema.json` | The input contract: per question, its citations (type, raw text, and optional exact identifiers such as neutral citation, doc_id, sha256 or normalised instrument and section). It has no answer, reasoning or rubric fields. `protected` must be `false` |
| `source_coverage_report.py` | Resolves each citation against the corpus registers. Inputs: the MKR-1 outcome register, the unopenable-originals register, the C13 acquisition manifest, the SA-F1 draft and, optionally, the cached C15 records. It writes a JSON and a Markdown report with no local paths |
| `SYNTHETIC_INTERFACE_DEMO.citations.json` | Five synthetic citations that exercise every status. It is **not** golden-set content |
| `test_source_coverage_report.py` | Tests: the demo statuses, refusal of protected paths and sets, and ambiguity reported rather than guessed |

**Statuses per citation:**

| Status | Meaning |
| --- | --- |
| `PRESENT_SERVED` | In the MKR-1 release and lexically searchable |
| `PRESENT_NOT_SEARCHABLE` | In MKR-1 but not searchable: excluded for a source defect, or served with no lexical passages |
| `MKR2_CANDIDATE` | In the approved MKR-2 candidate population; subject to H-G1/H-G2 |
| `OBSERVED_LATER_RELEASE` | Held and inventoried, but not scheduled for MKR-2 |
| `AMBIGUOUS` | More than one corpus identity matches; a reviewer must choose |
| `NOT_FOUND` | Identifiers were sufficient and nothing matched |
| `INSUFFICIENT_IDENTIFIER` | Nothing exact to match on |

Section citations are reported as `INSTRUMENT_ONLY`: the instrument is matched, but section records are not yet checked. Matching is exact: digest, doc_id, neutral citation or corpus slug. Token containment is used only as a fallback, and it reports `AMBIGUOUS` when more than one identity matches. Titles are never used to decide identity.

**Per-question outcomes:**

| Outcome | Meaning |
| --- | --- |
| `COVERED_NOW` | Every essential citation is present and served |
| `COVERED_AFTER_MKR2` | Every essential citation is present or an MKR-2 candidate |
| `NEEDS_REVIEW` | At least one essential citation is ambiguous or lacks an identifier |
| `GAP` | Anything else |

**Protected holdout.** The tool refuses any set whose path names a holdout, blind, sealed or protected set. It also refuses any set whose `protected` is not `false` or whose `purpose` is not `CORPUS_COVERAGE`. In both cases the refusal happens before anything is parsed.

Run it as follows:

```
python -I source_coverage_report.py --set <citations.json> --repo <repo root> [--c15 <cached C15 records.jsonl>] --out-json <report.json> --out-md <report.md>
```

**Planned extensions** (when the golden citation list arrives):
- section-level checks against the section records (P2);
- temporal checks for `required_as_of` against provision versions;
- a `--release` switch to report against a built MKR-2 inventory instead of candidate registers.
