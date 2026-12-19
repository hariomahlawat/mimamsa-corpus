# Consolidated report: retrieval, applicability and corpus work, 19 December 2026 (Fable)

**Scope:** this report covers the case-study and decomposition retrieval stream, the applicability stream, and corpus qualification. It follows the owner's directions E2, PD-L1-01, and R3/PD-A-01.

**Roles:** Fable measured and verified. Opus built the arms.

**Nature of the evidence:** all judgements here are AI reading or judgement. They are not competent human legal review. Signing and production release remain on hold.

## 1. Where things stand

| Item | State |
| --- | --- |
| Development reference | **L1+F1** (per-clause search lanes, cap 10, with no blank meaning slots). Adopted by owner exception after the one-shot fresh F/G check passed with no loss. The original FAIL on sibling harm stays on record. |
| Baseline before it | D6, which is E2's corpus with stable vectors. |
| Sealed sets | **F/G consumed** (one run, PD-L1-01). **H/P sealed and unused**, reserved for a frozen candidate. |
| Signing and production release | On hold. |

## 2. Measured improvements (demonstrated)

| Change | Development sets | Fresh set |
| --- | --- | --- |
| L1+F1 against D6 | 11 more keyed provisions shown, 0 lost. Section-level case issues 29 → 37. | F/G: **no loss**, 1 keyed gain (F12 s.54). G unchanged. |
| R3 against L1+F1 (not adopted; see section 3) | Keyed provisions in the first six +7 (cases 29 → 36). Procedure 11 → 14 of 27, remedies 5 → 9 of 14. Applicable share of the first six in cases 15.8 → 19.6 per 100. Missing applicable 139 → 132. | Not run (H/P preserved). |

## 3. Regressions and failed arms (each recorded against its original criteria)

| Arm | Result | Main reason |
| --- | --- | --- |
| L0 (larger pool) | FAIL | Judgments crowd out statutory items. |
| L2 (exceptions annexe) | Not adoptable | Harmless but no gain. A presentation defect: the annexe does not start at its marker. |
| L3n / L3w (sibling swap by rank or forum) | FAIL; rejected by the owner | Unsupported swaps, for example s.80 to s.74 (cashiering of officers) in sepoy cases. Any mention of an officer was taken as the person's category. |
| F1 alone | Neutral | Kept only as a correctness rule. |
| R1 (clause fusion) | FAIL | Z @6 52 → 46; 2 keyed losses. |
| R2 (diversity cap) | FAIL | Inert: identical to the reference. |
| R1+R2 | FAIL | Same scores as R1. |
| R3 (fusion for 3 or more clauses) | FAIL, narrowly | 1 keyed loss (C04 s.47); Z @6 52 → 50. |
| Stream 5 v1 / v2 (rank and category applicability) | Audits failed | Scope table 83% then 92%, against a 95% gate. Person extractor 17% then 7–18% wrong, against a 2% gate, and 65% UNKNOWN. |

**R3 mechanism (owner item 2).**
- **What happens:** equal-weight reciprocal-rank fusion acts as a vote count. A minor clause's top hit outranks the whole question's second-ranked hit. In C04, AA s.47 (ill-treating a subordinate), the central provision, was displaced by five Regulations passages, two of them from the same page. In Z27 and Z48 the keyed s.84 and s.122 were displaced.
- **What officers see:** the central offence provision disappears from one case study, and irrelevant Regulations passages appear in two short questions.
- **General remedies proposed for R4:**
  - weight the whole-question ranking;
  - protect the whole question's top three statutory hits;
  - one passage per page;
  - a corroboration rule for single-clause Regulations passages.

## 4. What officers actually see: applicability measures v1 (owner item 7)

**Method:** 917 (question, shown passage) pairs judged blind to site under a frozen rubric. A second reader re-judged a seeded 10%: kappa 0.76.

| Per 100 shown items, case studies, all shown / first six | D6 | L1+F1 | R3 |
| --- | --- | --- | --- |
| Applicable to the facts | 16 / 16 | 13 / 16 | 15 / 20 |
| Useful context | 32 / 32 | 26 / 31 | 26 / 30 |
| Irrelevant | 41 / 41 | 52 / 42 | 48 / 41 |
| Misleading | 11 / 11 | 10 / 11 | 11 / 10 |
| Missing applicable (of 176 keyed) | 147 | 139 | 132 |

**Findings:**
- About half of what officers see is irrelevant.
- About 1 in 10 shown items looks relevant but does not apply. The causes are, in order: wrong kind of proceedings, wrong service (Navy or Air Force provisions for Army questions), and wrong personnel category.
- Fewer than a third of the expected Army Act and Army Rules provisions appear at all. On the fresh F/G set the figure is 31%.

## 5. Corpus and verification

- **Entitlement Rules 2008:**
  - The qualification evidence is complete: 22 of 23 pages pass AI proofreading, with no number errors.
  - Three small transcription fixes are needed, including restoring a printed misprint.
  - The source PDF lacks sheet 2 of Annexure III.
  - It is pending as **PD-QUAL-ER2008** in the qualification process. Nothing has been issued.
- **Vector instability: cause found** (Opus). int8 dynamic quantisation makes a text's vector depend on its batch. The build is deterministic. A batch-1 rebuild is running, to be measured as its own arm.

## 6. Decisions outstanding for the owner

1. **PD-QUAL-ER2008:** authorise quotation of the 2008 Entitlement Rules, with the three fixes and the missing-sheet notice.
2. **R4** (the R3 remedies) and **A3** (applicability, starting with the service and proceeding dimensions, using qualification rather than exclusion): drafts are due from Opus, and Fable will pre-register before any result. No owner decision is needed until a candidate passes the development sets; H/P then decides.
3. **Whether L1 should keep four extra places**, given that places 7 to 10 are mostly irrelevant. A relevance floor for refill items is a candidate for R4.

## 7. Recommended priorities (Fable's view)

1. **Precision before more recall:** cut irrelevant and misleading items, especially the wrong service and wrong proceedings. These need no inference about the person and are the safest gains.
2. **R4:** fix the fusion weighting, keeping R3's procedure and remedy gains without the losses.
3. **Recall:** fewer than a third of expected provisions are shown. The provision index and the statute lane deserve a separate diagnosis.

## Record references

The commits on the branch are 1614a4bf through 2eafd2ae, in these records:
- CASE_RETRIEVAL_DIAGNOSIS_2026-12-19.md
- FG_NO_LOSS_GATE_PREREG_2026-12-19.md
- SCOPE_TABLE_AUDIT_PREREG_A_2026-12-19.md
- APPLICABILITY_MEASURES_v1_2026-12-19.md
- FRESH_SET_H_P_FROZEN_2026-12-19.md
- ENTITLEMENT_RULES_2008_QUALIFICATION.md
