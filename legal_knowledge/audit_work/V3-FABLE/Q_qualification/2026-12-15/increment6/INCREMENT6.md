# Increment 6: item review of 109 judgments, and a fault in the relevance filter

Date: 2026-12-15. Preliminary; read-only. **Nothing was removed, excluded or changed.** The review was asked for
by the owner. Its classes are an AI reader's single pass, not a legal or owner determination.

## 1. Result of the item review

The 109 long judgments in the qualified pool with no military-law term were each read (opening, a middle
sample, ending, every use of "invalidation", every mention of a service or of defence; more of the text where
that did not settle it).

| Class | Records | Distinct judgments |
|---|---|---|
| General law, no military or defence connection | 106 | 50 |
| Adjacent | 3 | 2 |
| Military law | 0 | 0 |
| Unclear | 0 | 0 |

- **Adjacent:** a pay-parity contempt matter for civilian office staff of the ordnance factories (two records,
  one text), and a Railway Protection Force recruitment dispute (low confidence; arguably general law).
- **General law:** customs, income tax, GST and excise; foreign-trade licensing; Look Out Circulars; arbitration;
  patents; land; elections; environmental clearance; education; service disputes of bank, postal and railway
  staff.
- **Courts (distinct judgments):** Delhi 30, Supreme Court 19, Allahabad 2, Punjab and Haryana 1.

I checked ten distinct judgments against their own text and titles; all ten agreed with the class given.

## 2. Why they are in the corpus

`pipeline/judgments.py` line 37 defines the "invalided" keyword as
`\binvalided\b|\binvalidment\b|\binvalidation\b|\binvaliding\b`. "Invalidation" is an ordinary legal word. In
these judgments it means the invalidation of a statute, order, award, tender, patent or trade-policy letter. In
two it is medical invalidation of civilian railway staff.

- 107 of the 109 match the filter on that word and on nothing else.
- The other two (the ordnance-factory matter) do not contain the word; they quote a passage naming the Armed
  Forces Tribunal.

Across every High Court and Supreme Court judgment held, patterns copied from the same file give:

| Court | Matched only by "invalidation" | Matched by no keyword |
|---|---|---|
| Delhi | 144 | 230 |
| Supreme Court | 76 (of 370 held) | 2 |
| Punjab and Haryana | 17 | 41 |
| Allahabad | 16 | 11 |
| Jammu and Kashmir | 4 | 3 |
| **Total** | **257** | **287** |

Only the 109 in the qualified pool have been item-reviewed. The other 148 "invalidation only" judgments are
very likely the same kind, but that is an inference. The 287 with no keyword were not examined; many are short
orders with a service member as a party. Both lists are in `records/FILTER_MATCH_ONLY_INVALIDATION_OR_NONE.jsonl`.

## 3. Two other things the review showed

1. **Connected petitions are held as separate records with identical text.** The 109 records are 52 distinct
   judgments. One Look Out Circular judgment is held 24 times, one customs judgment 18 times. Counts of
   "judgments held" overstate the number of distinct decisions, and a search can return the same passage many
   times.
2. **The topic tag follows the same pattern.** The filter's keyword also sets the topic `invalidment`, so these
   records can carry a military topic they do not have.

## 4. Suggested actions (none taken)

| Action | Who decides |
|---|---|
| Drop `\binvalidation\b` from the keyword, or require a service term near it, for future runs | Producer |
| Decide whether the 106 general-law records stay in the corpus. Under the progressive-release policy they can be isolated as an identified set; removing source documents needs separate owner approval | Owner |
| Until then, keep them out of the assistant's authority results by default and label them general authority | Producer |
| Collapse identical-text records to one result in search and in the assistant | Producer |
| Item-review the other 148 before any decision on them | Owner |

## 5. Files

| File | Content |
|---|---|
| `records/RELEVANCE_ITEM_REVIEW_109.jsonl` | One row per record: class, subject in the reviewer's words, how "invalidation" is used, identical-text group |
| `records/FILTER_MATCH_ONLY_INVALIDATION_OR_NONE.jsonl` | The 257 and the 287 |
| `tools/filter_cause.py` | The count in section 2 |

## 6. Owner decision, 2026-12-15

Asked whether the 106 general-law records should be isolated from the Release 1 corpus or kept and labelled
only, the owner answered: "Isolate them".

`records/ISOLATION_LIST_GENERAL_LAW_106.jsonl` is the exact list for the producer: document identifier, original
SHA-256, derived-text SHA-256 and the reviewed subject for each record. The three adjacent records are not on
it. Isolation means the records are not served in Release 1. The source documents and their records are kept;
nothing is deleted. The other 148 "invalidation only" judgments are not covered: they have not been
item-reviewed.

Removing these 106 from the served corpus also removes them from the qualified pool, which becomes 2,253.
