# Increment 7: item review of the remaining 150 "invalidation only" judgments

Date: 2026-12-15. Preliminary; read-only. **Nothing was removed, excluded or changed.** Asked for by the owner.
Classes are an AI reader's single pass over each distinct judgment, not a legal or owner determination.

## 1. Result

The remaining judgments matched by the relevance filter only through the word "invalidation" number 150
records (not 148 as first stated), which are 133 distinct texts. Each distinct text was read once.

| Class | Records | Distinct | In the qualified pool |
|---|---|---|---|
| General law | 94 | 82 | 15 |
| Adjacent (central armed police forces, Coast Guard, defence civilians, defence contracts) | 48 | 43 | 32 |
| Military law | 4 | 4 | 3 |
| Unclear | 4 | 4 | 1 |

- **Military law (4):** a Navy apprentice candidate's medical rejection; an Army posting with liberty to seek
  medical boarding out; a Defence Security Corps sepoy's posting or discharge; and a challenge to an Armed
  Forces Tribunal order granting invalid pension to an Army soldier.
- **Adjacent (48):** mostly medical boarding-out of ITBP, CRPF, BSF and SSB personnel, where "invalidation" is
  the forces' own word; also recruitment medicals, a Coast Guard vessel tender, an ordnance tender and a
  military engineering contract.
- **Unclear (4):** very short orders (640 to 4,200 characters) about discharge or a recruitment medical that
  never name the force. The court file would be needed.
- **General law (94):** 47 Supreme Court, 18 Delhi, 9 Punjab and Haryana, 8 Allahabad (distinct texts).
  Constitutional, tax, education, environmental and civilian service cases. Three calls are open to argument (the first two
  are marked medium or low confidence): a Railway Protection Force disability case, an invalid-pension suit under
  the civil pension rules whose department is never named, and a Major General's private land case.

I checked the four military, the four unclear, two of the arguable calls and six general-law items against their
own text; all agreed with the class given.

## 2. Both reviews together

All 257 judgments matched only by "invalidation" are now item-reviewed:

| Class | Records |
|---|---|
| General law | 200 |
| Adjacent | 49 |
| Military law | 4 |
| Unclear | 4 |

Two things follow.

1. **The word should not simply be dropped from the filter.** It did catch four military cases and 49 adjacent
   ones. The better fix is to require a service or force term in the same judgment. The existing pattern in
   `pipeline/relevance_states.py` (invalided, invalidment, invaliding) would have missed the four military
   cases that use only "invalidation".
2. **The corpus holds a body of central-armed-police case law.** 48 adjacent records here, plus 23 found in the
   earlier screen. They are not military law: those forces have their own Acts and the civil pension rules.
   They are useful by analogy on medical boarding-out. Whether they belong, and how they are labelled, is an
   owner decision that has not been put before.

## 3. Decisions for the owner (none taken)

| Question | Records |
|---|---|
| Isolate the general-law records from Release 1, as was decided for the first 106? | 94 (15 in the qualified pool) |
| Keep, label or isolate the adjacent records? | 48 here |

`records/CANDIDATE_ISOLATION_GENERAL_LAW_94.jsonl` is ready for the producer if the owner decides to isolate. It
is a candidate list only.

## 4. Files

| File | Content |
|---|---|
| `records/RELEVANCE_ITEM_REVIEW_150.jsonl` | One row per record: class, subject in the reviewer's words, how "invalidation" is used |
| `records/CANDIDATE_ISOLATION_GENERAL_LAW_94.jsonl` | The 94 general-law records with identifiers and hashes |

## 5. Owner decision, 2026-12-15

Asked whether the 94 general-law records should be isolated from Release 1 as well or kept for now, the owner
answered: "Isolate the 94".

`records/ISOLATION_LIST_GENERAL_LAW_94.jsonl` is the exact list for the producer (identifier, original SHA-256,
derived-text SHA-256, reviewed subject). It includes the two records marked medium or low confidence; they are
named in the handover so the producer and owner can see them. The adjacent, military and unclear records are
not on it. Sources and records are kept; nothing is deleted. Fifteen of the 94 were in the qualified pool,
which becomes 2,238.
