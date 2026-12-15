# Integration requirements: applying completeness qualification records

Date: 2026-12-15. For the engineering producer. Preliminary; acceptance stays with Codex. Nothing here is applied:
no build, no corpus write, no AUTH-LEDGER change. Code references are to `ea79dd68` (`claude/r1-ai-research`).

## 1. What blocks quotation today

A copy is quotable only when every link below holds. Each link is currently hardcoded shut for every copy, so a
completeness record alone changes nothing.

| # | Link | Where it is written today | Value today |
|---|---|---|---|
| L1 | v1 `source_copy.completeness` | `app/b1/build/build_sample.py:196` | `NOT_CHECKED`, always |
| L2 | identity `representation.completeness`, `content_scope` | `P2/build_route_b.py:693`; `c16/adapters.py:186` | `NOT_CHECKED`, `UNDETERMINED` |
| L3 | identity `text_derivatives[].text_reliability`, `quoting_permitted` | `P2/build_route_b.py:638, 649` | `not_assessed`, `false` |
| L4 | identity `research_eligibility` | `P2/build_route_b.py:712` | `SEARCH_ONLY`, `quoting_permitted: false`, basis `COMPLETENESS_NOT_CHECKED` |
| L5 | G06 binding of the served text | existing | unchanged by this work |
| L6 | v1 `derived_text.quoting_permitted`, OCR rule | existing | unchanged by this work |

The only rule that touches L1 is F-2 (`pdf_completeness.py`), which can lower it to `TRUNCATED_AT_SOURCE` and never
raises it. The adapter maps a v1 `COMPLETE` back to identity `NOT_CHECKED` (contract 6.2). So no input can produce
`COMPLETE` on both L1 and L2. That is by design until evidence exists; the records here are that evidence.

## 2. The records

`records/QUALIFIED_SUBSET.jsonl`, one row per copy:

| Field | Meaning |
|---|---|
| `doc_id`, `original_sha256` | The copy. Apply only on an exact match of both |
| `corpus_revision` | The pinned corpus commit the evidence was read at |
| `derived_text_sha256` | The paged text whose fidelity was checked (`data/text/<doc_id>.txt` at that commit) |
| `pages`, `bytes` | Of the original |
| `completeness_rule`, `completeness_evidence` | `SC-1`, `SC-2` or `SC-3` and what it found |
| `text_fidelity` | `REDERIVED_IDENTICAL` or `REDERIVED_NEAR` |
| `legal_validity` | `NOT_ASSESSED`, always |

`records/QUALIFICATION_RECORDS.jsonl` holds the full four-axis record for every metadata record at the pin, qualified
or not. `records/NOT_QUALIFIED_REGISTER.jsonl` gives the reason for each copy left out.

## 3. Requirements

**R1. Exact identity.** Apply a record only when `doc_id` and `original_sha256` both equal the copy being built.
A record for other bytes is ignored and reported, never applied to a sibling or alternate copy.

**R2. Served text must be the checked text.** Compare `derived_text_sha256` with the SHA-256 of the text the
generation serves for that copy. If they differ, the completeness record still stands (it is about the original),
but the text-fidelity result does not transfer: leave L3 as it is, and the copy stays unquotable until the
qualifier is re-run on the served text. `qualify.py` accepts any `[[page N]]` text.

**R3. Never raise a damaged copy.** Skip the record when F-2 has set `TRUNCATED_AT_SOURCE`, when `source_integrity`
is `MISMATCH`, when the copy is in `held_copies.json`, in the exception register, restricted, withdrawn or
boundary-excluded. Order of evaluation: damage first, qualification second.

**R4. What to write for an applied record.**

- L1: `source_copy.completeness = "COMPLETE"`.
- L2: `representation.completeness = "COMPLETE"`, `content_scope = "WHOLE_WORK"`,
  `completeness_basis = "<rule> fable-qualify/4 @<corpus_revision[:12]>: <one-line evidence>"` (500 characters at most).
- The adapter must stop downgrading for these copies. Do not change the general mapping in contract 6.2: give the
  adapter the record as an explicit input and let it write `COMPLETE` only when one is present for that exact copy.
- L3: `text_reliability = "reliable"` and `quoting_permitted = true` only for the derivative whose
  `derivative_text_sha256` equals `derived_text_sha256`, and only when its `methods` hold no OCR.
- L4: drop `COMPLETENESS_NOT_CHECKED` from `basis`; add `TEXT_RELIABLE_NATIVE`; `quoting_permitted = true`;
  `whole_work_claims_permitted = true`; `state = "ELIGIBLE_FULL"` only if no other basis entry forbids it.
  Recompute rather than assign: any remaining basis entry keeps its effect.
- L5 and L6: no change. A qualified copy whose text is not G06-bound is still refused `TEXT_NOT_BOUND`.

**R5. No change to the gate.** `SourceCompleteness.IsEstablished`, the refusal order and `release.py`'s
`quotable_after_gate` stay as they are. The count should rise only because inputs changed.

**R6. Enable rule by rule.** Carry the rule id into the build so a rule can be switched off without touching the
others. Suggested order: `SC-1` first (it is the contract's own example of acceptable evidence), then `SC-2`, then
`SC-3` once Codex has looked at it.

**R7. Registered input.** Treat the subset file as a build input like any other: pinned by SHA-256 in the spec,
covered by the dependency digest, refused if it changes mid-build. `records/SHA256SUMS` gives the hashes.

**R8. User-facing wording.** `Api.CompletenessLabel` says "Byte-level completeness of the held copy as received".
For a qualified copy the claim is different and narrower than it sounds: every page of the print is present, judged
by the print's own page numbering. Suggested label: "All pages of this copy are present, checked against its own
printed page numbering. Not a determination that the legal text is current, authentic or correct." Keep
`source_authenticity`, `legal_applicability` and `legal_approval` displayed unchanged.

**R9. Tests to add.**

1. A record whose `original_sha256` differs by one character is not applied.
2. A qualified copy that F-2 marks truncated stays `SOURCE_INCOMPLETE`.
3. A qualified copy with a different served text keeps `quoting_permitted: false` on the identity.
4. A qualified OCR copy stays `OCR_TEXT`.
5. A qualified, unbound copy stays `TEXT_NOT_BOUND`.
6. Removing the subset file returns every copy to today's state.
7. With the subset applied, `quotable_after_gate` equals the number of applied records that also pass L5 and L6,
   and no copy outside the subset becomes quotable.

**R10. Re-qualification.** A new corpus pin, a replaced original or a changed served text voids the record for that
copy. Re-run the qualifier; do not carry records forward by `doc_id`.

## 4. What these records do not establish

- **Not authenticity.** `source_authenticity` stays `UNKNOWN`, `copy_fidelity` `HASH_ONLY`.
- **Not currency or legal force.** A complete print of the Army Act "as on" a date says nothing about later
  amendment. `legal_applicability` stays `NOT_ESTABLISHED`, `legal_approval` `T0_RESEARCH_ONLY`.
- **Not that the carrier's print is itself right.** The rules test the copy against its own numbering.
- **Not content scope beyond one work.** `SC-3` copies are law-report prints; a first or last page may also carry
  lines of a neighbouring report. The whole of the work is present; the copy may hold slightly more.
- AUTH-LEDGER stays at v0. No record here is a legal approval.
