# P2-2 / P2-5: route B generation — evidence for H-G2

**Status:** engineering result. T0_RESEARCH_ONLY. Nothing has been uploaded, released, promoted or merged. The generation is staged on scratch and is written to the HF branch only in P2-6.

| Item | Value |
| --- | --- |
| Generation | `CG-20261206-streama-c14-623479cf`, contract 2.1 strict exchange. It supersedes `CG-20261206-streama-c14-412cb9f2` (commit `99593854`), which had no relevance review |
| Producer | `P2/build_route_b.py` at commit `b6860372`, the commit recorded in the generation, run with `--relevance-decisions P2/RELEVANCE_DECISIONS.jsonl` |
| Inputs | Hashes are in `ROUTE_B_REPORT.json`: originals from the P1 pinned read at `f8a46dfa`; Cycle 15 v7 `records.jsonl` and `pages.jsonl.gz` at `217020db`; `config/restricted_material.json`; `app/kbuild/config/page_rederive.json`; `P2/RELEVANCE_DECISIONS.jsonl` |
| Population | 2,383 C14 copies that are Cycle 15 v7 candidates, exactly the P1 route B set |
| Validation | `rules.exchange_issues(mode="strict")`: 0 issues. `receipts.resolve_receipts` with the reference site recomputation: 0 issues |
| Reproducibility | `--check` rebuild is byte-identical |

## Outcome

| Population | Eligible (ADMITTED_AS_PRIMARY, SEARCHABLE) | Rejected (REJECTED_NON_RELEVANT) | Held |
| --- | --- | --- | --- |
| AFT Guwahati (685) | **496** | 0 | 189 HELD_OCR_REQUIRED (embedded images) |
| HC Delhi (748) | **66** | 314 | 142 relevance; 226 images |
| HC Punjab and Haryana (533) | **17** | 117 | 244 relevance; 155 images |
| HC Allahabad (247) | **9** | 156 | 78 relevance; 4 images |
| HC J&K and Ladakh (146) | 0 | 107 | 4 relevance; 35 images |
| SC (22, incl. Rojer Mathew) | **1** | 16 | 2 relevance; 3 images |
| CA carriers (2) | 0 | 0 | 1 image; 1 identity (non-official host) |
| **Total (2,383)** | **589** | **710** | 470 relevance; 613 images; 1 identity |

Receipts: 5,301 typed artefacts, of which 3,534 are site-verified kinds and 1,767 are asserted-and-bound (G04, G08, G09). No admission was excluded as restricted: the register had 0 hits.

## P2-3 item-level relevance review (owner decision: "review each item")

- **Scope.** Every HC and SC copy in route B: 1,698 items. AFT is relevant by definition and is not reviewed. No keyword hit was used as a decision.
- **Criteria.** [RELEVANCE_REVIEW_CRITERIA.md](RELEVANCE_REVIEW_CRITERIA.md): R1–R2 relevant, N1–N3 not relevant, B1–B4 borderline. Evidence for each item came from its own verified page text ([relevance_evidence.py](relevance_evidence.py)).
- **Two passes.** A first pass decided every item. A second, independent pass re-checked all 257 first-pass RELEVANT decisions and a seeded random sample of 90 NOT_RELEVANT ones. [reconcile_relevance.py](reconcile_relevance.py) reconciles them conservatively: where the passes disagree, the item becomes BORDERLINE. Result: 195 RELEVANT and 86 NOT_RELEVANT agreed; 62 RELEVANT and 4 NOT_RELEVANT disagreed and were held; 1,351 first-pass decisions (727 BORDERLINE, 624 NOT_RELEVANT) stand unchecked.
- **Decisions** ([RELEVANCE_DECISIONS.jsonl](RELEVANCE_DECISIONS.jsonl)): 195 RELEVANT, 710 NOT_RELEVANT, 793 BORDERLINE. Each records the criterion, a one-line rationale and the page relied on.
- **How they enter the generation.** Each RELEVANT or NOT_RELEVANT item gets an admission **revision 2** that supersedes the unchanged automated revision 1, so nothing is overwritten.
  - G08 is PASS or FAIL, with a bound G08 receipt whose `decided_by_kind` is PRODUCER_OPERATOR (`claude-streamA-relevance-review`), and whose basis gives the criterion, rationale and page.
  - A RELEVANT copy is eligible only if no other hold remains: 93 are eligible, and 102 stay HELD_OCR_REQUIRED for embedded images.
  - BORDERLINE items get no revision 2 and stay HELD_RELEVANCE_UNRESOLVED (or held for images).
- **Status.** These are operator research-scope decisions, not legal findings or owner approvals. A rejection can be reversed by a later revision. The owner may confirm or override any decision.

**BORDERLINE items for owner review (470 still held for relevance only).**
- 356 are B3: the text is insufficient or garbled. Most are Punjab and Haryana copies whose font encoding produces unreadable text. They need re-extraction or targeted OCR of the cover pages before they can be decided. No bulk OCR is implied.
- 63 are B2 (ex-servicemen schemes outside the service), 45 are B4 (mixed), and 6 are B1 (central armed police forces).
- The doc_ids, with criterion and rationale, are the `BORDERLINE` rows of `RELEVANCE_DECISIONS.jsonl` whose `final_decision` in `ROUTE_B_REGISTER.jsonl` is HELD_RELEVANCE_UNRESOLVED.

## Gate basis (contract section 10)

- **G01 hash.** The bytes are re-hashed from the pinned read at `f8a46dfa`, and the identity's integrity is BYTE_VERIFIED.
- **G02 format.** Magic bytes give `%PDF-`.
- **G03 restricted register.** 0 matches on sha256, doc_id, preservation path and source URL.
- **G04 access marking.** The standalone-line marking pattern is applied to the text of **every** page, not only the first two. A copy passes only if it has no embedded images and no textless page with drawings, so the screened text is the whole visible content.
- **G05 identity.** `rules.record_issues` returns 0 issues.
- **G06 derivative.** The v7 page list is re-serialised by the build's own `page_format.rederive`. Every page equals the v7 `page_text_sha256`; all 2,383 copies matched. The coverage is the physical page count.
- **G07 images.** Every embedded image is inventoried by page. None is read or called decorative, so **any image holds the copy** (924).
- **G08 relevance.** AFT is relevant by definition under the owner brief (pipeline step 3), recorded as an OWNER decision with that basis. For HC and SC, revision 1 is NOT_RUN, because a keyword signal alone is never a PASS. Revision 2 carries the P2-3 item-level decision (see above).
- **G09 duplicates.** Byte hash against the P1 register of 8,476 binaries: unique.
- **G10 schema.** The copy-records digest, and 0 strict exchange issues.

**Carrier provenance.**
- aftrbghy.nic.in is recorded as ISSUING_AUTHORITY.
- The eCourts S3 open-data buckets are THIRD_PARTY_ARCHIVAL_FACSIMILE, a mirror rather than a government host. Their copies are not claimed as carrier-issued.
- One copy from a non-official host is held.

**Identities.**
- work_kind JUDGMENT is used for AFT only, on the basis that the bench lists these files as judgements. All other copies are UNKNOWN.
- Every legal identity is a CANDIDATE.
- `retrieved_at` is null: the v7 package records no retrieval time.
- Research state is SEARCH_ONLY. No quoting, no whole-work claims and no graph evidence are permitted, and completeness is not checked.

## Negative cases (P2-5, `ROUTE_B_NEGATIVES.json`)

The cases run against the real staged generation, and all 15 behave as expected.
- **Receipts:** a receipt that is missing, altered, recomputed differently at the site, unverifiable, or recorded against another register revision is refused.
- **Eligibility:** an eligible admission is refused if its relevance comes from an automated signal only, if its identity is NOT_ASSESSED, or if it has an unread image.
- **SG-1:** a held copy relabelled as v1 is refused, and so are eligible bytes under another doc_id. A v1 record of an eligible copy is established.
- **Review path (P2-3):** a copy rejected as non-relevant and relabelled eligible is refused, and so is a borderline copy given an eligible revision without receipts. Both are refused at the contract schema level.

## Open items before these copies can be served (H-G2 / P2-6 / P4)

1. **v1 records for the 589.** `release.source_accounting` serves a C16 copy only when a v1 record exists. AFT titles, case numbers, dates and parties must come from **cover-page parsing**, not from file names. This is the same work as route A's 43 C13 judgments.
2. **HC/SC relevance.** Done item by item (P2-3, above). Remaining: the 470 BORDERLINE items held for relevance, of which 356 need readable text first.
3. **Images (613 still held, including 102 copies already reviewed as RELEVANT).** Targeted image accounting is needed: decorative with a stated basis, or OCR DONE. No bulk OCR.
4. **P2-6.** Write the generation (exchange, receipts and derivatives) as new paths on HF branch `stream-a-mkr2`, re-download it for verification, and record it in git.
