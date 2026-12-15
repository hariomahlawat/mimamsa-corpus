# Increment 8: item review of the 287 High Court and Supreme Court judgments that match no filter keyword

Date: 2026-12-15. Preliminary; read-only. **Nothing was removed, excluded or changed.** Asked for by the owner.
Classes are an AI reader's single pass over each judgment, not a legal or owner determination.

## 1. Result

All 287 texts are distinct. Each was read once; I then checked 30 against their own text.

| Class | Records | In the qualified pool |
|---|---|---|
| Military law | 220 | 113 |
| Adjacent | 29 | 13 |
| General law | 24 | 0 |
| Unclear | 14 | 0 |

**This set is mostly genuine military case law that the keyword list does not describe.** Of the 220: 179 Delhi,
28 Punjab and Haryana, 10 Allahabad, 3 Supreme Court. They are short writ orders identified by the parties'
rank and the relief sought. The recurring subjects are:

- postings and transfers (Army, Navy, Air Force), including compassionate and last-leg postings;
- Air Force discharge or clearance to take up civil employment;
- pro rata pension for former airmen;
- selection for UN missions, secondment to the quality assurance organisation, promotion boards;
- premature retirement and resignation of commission;
- challenges by the Union to Armed Forces Tribunal pension orders, including second service pension in the
  Defence Security Corps.

**Adjacent (29):** almost all are ex-servicemen resettlement matters: empanelment of security agencies and coal
transport sponsorship under the resettlement directorate, ex-servicemen quota in other employment, and pay
fixation on re-employment.

**General law (24):** 21 are one family of Delhi land acquisition appeals of 2011 (compensation for village
land; no defence word found in any of them); the other three are Punjab and Haryana matters where "Major" or
"Capt." is a personal name or an administrative officer's style.

**Unclear (14):** the text is illegible or states no subject. Six of these the reader had called general law
at low confidence, only because nothing military could be seen; I record them as unclear, since absence of
evidence in an unreadable or two-line order is not a finding.

## 2. Two findings beyond relevance

1. **Seventeen records have unreadable derived text although a better source exists or the label is wrong.**
   All carry `text_method: ocr`. For the Delhi 2025 ones the original has a native text layer that reads
   properly (with some doubled letters dropped), so re-extracting from the text layer would repair them. The
   Punjab and Haryana ones are page images whose only native text is the signature stamp; my text-layer scan
   labelled those NATIVE_TEXT, which is wrong for the body. None of the 17 is in the qualified pool. The
   register originals were checked for this pattern in the R11 review (image page with little text: 6 Delhi
   watermark copies only), so the register is not affected.
2. **The filter keywords are not what admitted these.** 220 military judgments match none of them. Collection
   was evidently by party or case type as well. So a keyword match must not be used as the test of relevance in
   either direction; the owner's rule of item review is the right one.

## 3. Whole relevance review, all three sets (544 judgments)

| Class | Invalidation only (257) | No keyword (287) | Total |
|---|---|---|---|
| Military law | 4 | 220 | 224 |
| Adjacent | 49 | 29 | 78 |
| General law | 200 (isolated by owner decision) | 24 | 224 |
| Unclear | 4 | 14 | 18 |

## 4. Decisions for the owner (none taken)

| Question | Records |
|---|---|
| Isolate the 24 general-law records? | 24, none in the qualified pool; `records/CANDIDATE_ISOLATION_GENERAL_LAW_24.jsonl` |
| Keep, label or isolate adjacent records? | 78 in all (49 central armed police and defence contracts; 29 ex-servicemen resettlement) |

## 5. Files

| File | Content |
|---|---|
| `records/RELEVANCE_ITEM_REVIEW_287.jsonl` | One row per record: class, subject in the reviewer's words, basis, legibility |
| `records/CANDIDATE_ISOLATION_GENERAL_LAW_24.jsonl` | Candidate list only |

## 6. Owner decision, 2026-12-15

Asked whether the 24 general-law records should be isolated from Release 1 as well or kept for now, the owner
answered: "Isolate the 24".

`records/ISOLATION_LIST_GENERAL_LAW_24.jsonl` is the exact list for the producer. One row carries medium
reviewer confidence (a contempt petition against a district officer styled "Capt."). None of the 24 is in the
qualified pool, which stays at 2,238. The adjacent, military and unclear records are not on the list. Sources
and records are kept; nothing is deleted.
