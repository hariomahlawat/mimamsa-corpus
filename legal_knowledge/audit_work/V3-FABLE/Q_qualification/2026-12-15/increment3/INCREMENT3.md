# Corpus qualification, increment 3: running page numbers without a printed total

Date: 2026-12-15. Same branch, pin (`2a9eeef413b8`) and limits as before: preliminary, read-only, nothing applied,
no document text reproduced.

## 1. Result

**No copy is added to the qualified pool. It stays at 2,414.** The rule tried here is not sound enough to
establish completeness. 258 copies are published as provisional candidates only
(`records/PROVISIONAL_SC5_CANDIDATES.jsonl`): Punjab and Haryana 141, J&K 84, Allahabad 32, one other.

Do not apply these records. They are for Codex to decide whether the narrower claim in section 3 is ever enough.

## 2. What was tried

Most unqualified judgments print a running page number but no total, so there is no declared count to test
against. Rule SC-5 asks for: a court title block opening page 1; each later page printing its own number in the
same place; the court's terminal block closing the last page; and no earlier page closing with one.

## 3. Ground-truth probe

`tools/probe_prefix.py` takes the 2,220 judgment copies whose completeness is already established by a printed
total or an issuing body's signature, cuts each to every shorter prefix, and applies SC-5. Every prefix is an
incomplete copy by construction, so every acceptance is a false one.

| Version | Change | Falsely accepted |
|---|---|---|
| 1 | End anchor on signature words ("JUDGE", "MEMBER", "J."); single-page variant SC-5s | 108 of 40,162 prefixes. Page 1 alone passed in 102 copies (Delhi 84, J&K 15, AFT 2, Punjab and Haryana 1); 6 longer Punjab and Haryana prefixes also passed |
| 2 (final) | End anchor on the court's own terminal block only; SC-5s withdrawn | 5 of 40,162 prefixes, all Punjab and Haryana |

Version 1 would have added 1,109 copies. It was withdrawn; its candidate list is not published.

The five remaining false acceptances are instructive. In four, the page cut off holds only a running header and
no text. In the fifth, the file holds a second, separate order after the first. So the most SC-5 can show is:
**the first judgment in the file is complete through its terminal block.** It cannot show that the file holds
nothing more. That is narrower than `COMPLETE` with `content_scope: WHOLE_WORK`, which is what the gate needs.

## 4. Why this matters beyond SC-5

- Signature words are not end markers. They occur on page 1 (the coram) and at the foot of earlier pages.
- Some court files carry a trailing page, or a second order, after the terminal block. Any end-anchor rule will
  miss the loss of those pages. Only a declared total (SC-1) or a signature over the file (SC-4) excludes it.
- The same weakness applies in principle to SC-3 (Supreme Court reports, increment 1), which also rests on an end
  anchor. Its page-removal probe was clean, but no ground-truth set exists for those copies. This is a further
  reason to leave SC-3 for Codex, as already recommended.

## 5. What would move these copies

| Group | Unqualified | Realistic route |
|---|---|---|
| Punjab and Haryana | about 960 | Court signature present on about 425 already used; the rest need a carrier listing with a page count or checksum |
| AFT Guwahati | 665 | No printed total, no signature. Carrier listing, or manual |
| Delhi | about 500 | Older files without "Page i of N"; carrier listing, or manual |
| Supreme Court | 209 | A second read of scanned page numbers, or the court's own listing |
| Statutes and rules | 44 | Manual examination against an authoritative table of sections or rules |

A carrier listing means metadata the issuing site publishes about the file (page count, size or checksum),
captured at acquisition. None is preserved for these copies today. Capturing it would need a new acquisition
run, which is outside this assignment and needs the owner's approval.

## 6. Files

| File | Content |
|---|---|
| `records/PROVISIONAL_SC5_CANDIDATES.jsonl` | 258 candidates; not qualified, not to be applied |
| `probes/PROBE_PREFIX_GROUND_TRUTH_v1.jsonl`, `_v2.jsonl` | Per-copy results for both versions of the rule |
| `tools/qualify3.py`, `tools/probe_prefix.py` | The rule and the probe |
