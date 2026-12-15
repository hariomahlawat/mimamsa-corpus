# Provision-level qualification: a proposal, with tested records for the Army Rules 1954

Date: 2026-12-15. Preliminary. A proposal with evidence; **nothing here changes the quotation policy or the
gate**, and no record here should be applied without Codex and owner agreement.

## 1. The problem

The gate asks whether the *copy* is the whole work. The India Code copy of the Army Rules is not: it has rules
1 to 205 and no appendices. So no rule in it can be quoted, although each rule is itself fully printed. The same
will be true of any large publication held in part, or whose end cannot be anchored (the Navy regulations, the
Code of Criminal Procedure copy).

## 2. The proposal

Keep the policy as it is: a quotation needs a complete source unit, with its text bound by hash. Change only the
*unit*. For Acts, rules and regulations, let the unit be the provision, which the project brief already defines
as a section-level record (`rules-army-rules-1954#r22`).

A provision is quotable when all of these hold:

| Check | What it shows |
|---|---|
| P1 Text bound | The held text and the original both hash to the values the record names |
| P2 Bounded | The provision's own number opens its span and the next provision's heading follows it. Nothing of the provision lies outside the span |
| P3 Located | The span's words are found, in order, in the original's own native text on the pages named. Never an OCR layer |
| P4 Internal sequence | Sub-rule labels (1), (2), … run without a gap |
| P5 Corroboration | For a span that crosses a page: an independent print agrees with it, or P4 holds |
| P6 Rule text only | Editorial notes are excluded from the quotable span |

What the claim is and is not:

- **Is:** "this is the whole of rule N as printed in this publication."
- **Is not:** that the publication is the whole work, that the rule is in force, or that it is the current
  wording. The label must say so: for example "Rule 22, Army Rules 1954, as printed in the India Code
  compilation; currency not verified; appendices not held."

A provision that refers to material the copy does not hold (a form "in Appendix III") stays quotable for its own
words. The answer must not describe the form.

## 3. Results for the Army Rules 1954

This reuses the 216 rule records already built in `V3-C1`, which separate rule text from notes and carry text
offsets. Each span was tested independently by `tools/qualify_provisions.py`. The 1954 Gazette print served
only as a witness for P5; it is an OCR facsimile and is never quoted.

| State | Rules | Meaning |
|---|---|---|
| `SPAN_COMPLETE_SINGLE_PAGE` | 90 | Bounded; lies on one page |
| `SPAN_COMPLETE_CORROBORATED_BY_1954_PRINT` | 65 | Crosses a page; at least 80% of its six-word runs occur in the 1954 print, over a stretch of matching length |
| `SPAN_COMPLETE_SUBRULE_SEQUENCE_ONLY` | 35 | Crosses a page; sub-rule labels unbroken; not matched to the 1954 print, usually because the rule was later amended |
| `SPAN_BOUNDED_MULTIPAGE_UNCORROBORATED` | 20 | Crosses a page; no sub-rules and no match. Needs a look |
| `NOT_ESTABLISHED` | 5 | Rules 172–175 (printed only as one "cancelled" line shared with 176) and rule 105 (sub-rule labels not consecutive) |
| `NO_TEXT_IN_THIS_COPY` | 1 | Rule 59A, known only from Gazette instruments |

So **190 of 215** printed rules test as complete spans, and 155 of those on the two stronger grounds.

Limits:

- Page ranges in the records include the notes, so some "multi-page" rules have rule text on one page. The
  classification errs toward asking for more evidence.
- P5 shows agreement with the rule *as made in 1954*. For an amended rule a low match is expected and is not a
  defect.
- Twelve rule spans carry an "SRO" authority line inside the rule text. It is a compiler's annotation and
  should be shown as such.
- Nothing here checks the wording against the amendment chain. `currency` is `NOT_VERIFIED` on every record.

## 4. What the producer would do, if this is accepted

1. Add a provision source unit to the served records: provision id, parent copy, text span, span hash, state.
2. Apply the existing gate to that unit. No new refusal reason is needed; a provision not in a `SPAN_COMPLETE`
   state refuses as completeness-not-established.
3. Quote only from the provision's rule-text span. Notes stay searchable and are shown labelled as notes.
4. Print the scope label with every quotation.
5. Enable state by state: single-page and corroborated first.

The same method fits the Pension Regulations (196 regulations, contents table to check against), the Navy
regulations and the Code of Criminal Procedure. Each needs its provision records cut first.

## 5. Decisions for Codex and the owner

1. Is the provision an acceptable source unit for the completeness test?
2. Is `SUBRULE_SEQUENCE_ONLY` enough for a span that crosses a page, or must there be an independent witness?
3. Must currency be established before a statutory provision is quoted, or is the scope label enough?
