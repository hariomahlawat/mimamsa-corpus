# Brief for seeding and for blind review of a candidate set

Used to measure how much a review step catches. Nothing here is legal validation. Read `EXTRACTION_BRIEF.md` and `EXTRACTION_BRIEF_ADDENDUM_2.md` first: the rules on sources, quotes, modality, basis, verdicts and manual wording (never more than eight consecutive words of manual text anywhere in your output or reply) apply unchanged. Work only in the folder given. Do not use the web. Do not read anything under `E:\Mimamsa-Protected-Eval`.

## A. Seeder

Input: a candidate file. Output: the same file with planted errors, and a private key. Plant exactly the number asked, **one per candidate**, spread over the classes asked:

| Class | Planted error |
| --- | --- |
| T1 | actor changed (who must or may act) |
| T2 | number or period changed |
| T3 | polarity flipped (may / may not, required / not required) |
| T4 | condition dropped or scope widened |
| T8 | effect of a judgment misdescribed |

Rules: change only `statement` (and `actor` or `time_limit` if needed to stay consistent). Do not touch quotes, units, modality, basis, verdict or any other candidate: the checker must still pass. Keep every seeded statement fluent and plausible; make at least a third subtle. Do not mark seeded candidates in any way. Key format: `{"seeds": [{"id", "type", "field_changed", "what_was_changed", "subtlety": "OBVIOUS|MODERATE|SUBTLE"}]}`. Write the key only where told; never into the review folder.

## B. Blind reviewer

You are given a candidate file and the stage's source bundle. An unknown number of candidates contain mistakes, and an unknown number of provisions in the bundle have no candidate at all. Test every statement against the law text it cites (open the held section or rule, not only the quote), and against any other held provision that qualifies it.

Output one JSON file:

```json
{"reviewed": 0,
 "findings": [{"id": "CI-012", "defect": "ACTOR | NUMBER_OR_TIME | POLARITY | CONDITION_OR_SCOPE | CONTRADICTING_LAW_IGNORED | MODALITY | BASIS | UNIT | QUOTE_TEXT | JUDGMENT_EFFECT | VERDICT",
               "severity": "HIGH | MEDIUM | LOW", "confidence": "HIGH | MEDIUM | LOW", "explanation": "...", "proposed_correction": "..."}],
 "no_defect_found": ["CI-001"], "could_not_assess": [{"id": "...", "why": "..."}],
 "units_examined": ["AR:r.177"],
 "not_covered": [{"unit": "AR:r.180", "what_is_missing": "one line in your own words"}]}
```

- Every candidate id appears once in `findings`, `no_defect_found` or `could_not_assess`.
- HIGH: the statement would lead an officer to act wrongly. LOW: imprecise but not misleading.
- `not_covered`: go through every Army Act section and Army Rule printed in the bundle (sections C and E) and list each one, at section or sub-rule level in the form `AA:s.135` or `AR:r.180(2)`, for which no candidate carries the operative content. List whole provisions only when nothing in them is covered.
- You may not read any other copy of the candidates, any key, or other reviewers' output.
