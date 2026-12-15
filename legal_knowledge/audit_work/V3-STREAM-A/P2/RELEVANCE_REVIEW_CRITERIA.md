# P2-3: item-level relevance review criteria (G08) for route B High Court, Supreme Court and other copies

**Authority.** On 2026-12-06 the owner decided that every High Court and Supreme Court item gets an item-level recorded review. A keyword hit is evidence, never a decision. AFT judgments stay relevant by definition under the owner brief.

**Reviewer.**
- The review is an AI producer-operator review (Claude subagents, then a sample spot-checked by the producing engineer).
- It is **not** a human legal review. It is recorded as `decided_by_kind: PRODUCER_OPERATOR` and may be audited or overturned by the owner.
- A decision is a corpus-scope (relevance) decision only. It has no legal effect and makes no statement about legal correctness.

**Evidence per item.** The cover lines of page 1, the brief's keyword counts, other service signals, and up to five passages with page numbers. All of it comes from the G06-verified derivative text. The reviewer decides from that item's own text only. Nothing is inferred from file names or doc_ids.

## Outcomes

| Outcome | Meaning | Admission effect (a new revision; nothing overwritten) |
| --- | --- | --- |
| RELEVANT | Meets R1 or R2 | G08 PASS (the copy is admitted only if every other gate also passes) |
| NOT_RELEVANT | Meets N1, N2 or N3, and neither R1 nor R2 | REJECTED_NON_RELEVANT (G08 FAIL), reversible |
| BORDERLINE | B1–B4, or any doubt | Stays HELD_RELEVANCE_UNRESOLVED and is listed for the owner |

## Criteria

**RELEVANT if either holds:**
- **R1.** A party, applicant, accused or deceased is a serving or former member of the Indian Army, Navy or Air Force (including the Territorial Army), **and** the dispute concerns that service. This covers:
  - discipline, court martial or summary trial;
  - enrolment, discharge, dismissal or release;
  - promotion, seniority, pay or allowances;
  - service, disability, family or liberalised pension, medical boards or invalidment;
  - any right or liability that flows from that service.
- **R2.** The judgment applies or interprets:
  - the Army Act 1950, Air Force Act 1950, Navy Act 1957 or the AFT Act 2007;
  - the Army, Air Force or Navy Rules or Regulations;
  - the Pension Regulations for the armed forces or the Entitlement Rules;
  - or it reviews an AFT order, or AFT jurisdiction.

**NOT_RELEVANT if any holds:**
- **N1.** The military connection is incidental. A party or witness is or was a member of the forces, but the matter does not concern that service. Examples: probate, property, matrimonial, an ordinary criminal case or bail, tax, a civilian job not reserved for ex-servicemen.
- **N2.** No connection with the armed forces appears in the item's text at all.
- **N3.** The matter concerns civilian employees of defence establishments under civil service rules, with no question under the Acts in R2.

**BORDERLINE (any doubt goes here):**
- **B1.** Central armed police forces and Assam Rifles (BSF, CRPF, ITBP, CISF, SSB) under their own Acts.
- **B2.** Ex-servicemen schemes outside the service itself: reservation or re-employment in civil posts, ECHS, Sainik welfare, land allotment.
- **B3.** The text is insufficient or garbled, so the subject cannot be determined.
- **B4.** Any other case where R1/R2 and N1–N3 cannot be cleanly separated.

## P2-7 addendum: independent reassessment of BORDERLINE items (2026-12-06)

**Authority.** The owner's overnight directive of 2026-12-06 does three things relevant here:
- it delegates research-scope relevance and classification decisions within the established policies;
- it asks for an independent reassessment of the borderline decisions;
- it asks that recovery of relevant legal material be maximised.

The addendum resolves the two policy categories (B1 and B2) by rule. It also gives every B3 item readable text: page OCR where the text layer is garbled, and image OCR where the copy is a scan. These remain corpus-scope decisions by a PRODUCER_OPERATOR. They are reversible and have no legal effect.

**New codes:**
- **R3 (RELEVANT).** The dispute concerns a right, benefit or status conferred on a person because of service in the Army, Navy or Air Force. Examples:
  - ex-servicemen reservation or re-employment benefits;
  - ECHS or other veterans' medical entitlement;
  - Sainik, gallantry or war-disability grants;
  - land or allotment schemes for ex-servicemen or their families.

  Formerly B2. Mere ex-servicemen status in an unrelated dispute is still N1.
- **N4 (NOT_RELEVANT).** The matter concerns a central armed police force or the Assam Rifles under that force's own Act or rules, and none of the R2 instruments is applied. Formerly B1. If the Army Act or an R2 instrument is applied (for example, Army personnel serving with the Assam Rifles), the item is R2.

**B3 after OCR.** Decide from the readable text. If that text is still insufficient (for example, very low-confidence OCR, or a cover page only), the item stays B3 and remains in the review queue.

**B4.** Decide when the fuller evidence (more of the cover, the operative last page, more passages) separates R from N. Otherwise B4 stays in the queue.

**Second pass.** Every RELEVANT or NOT_RELEVANT outcome is checked by a separate reviewer:
- agreement confirms the decision;
- disagreement makes the item BORDERLINE (B4) and sends it to the queue.

The rule never turns doubt into RELEVANT.

**Rationale.** Each decision records:
- the criterion code;
- a rationale of at most 300 characters stating the concrete fact from the item's text, such as who the parties are, what is sought, and which statute applies;
- the page relied on.
