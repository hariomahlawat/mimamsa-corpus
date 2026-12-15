# P2-2 / P2-5: route B generation — evidence for H-G2

**Status:** engineering result. T0_RESEARCH_ONLY. Nothing has been uploaded, released, promoted or merged. The generation is staged on scratch and is written to the HF branch only in P2-6.

| Item | Value |
| --- | --- |
| Generation | `CG-20261206-streama-c14-5be469e2`, contract 2.1 strict exchange. It supersedes `623479cf` (commit `03916636`; no image accounting) and `412cb9f2` (commit `99593854`; no relevance review) |
| Producer | `P2/build_route_b.py` at commit `d63d233f`, the commit recorded in the generation, run with `--relevance-decisions P2/RELEVANCE_DECISIONS.jsonl --decorative-images P2/DECORATIVE_IMAGES.json` |
| Inputs | Hashes are in `ROUTE_B_REPORT.json`: originals from the P1 pinned read at `f8a46dfa`; Cycle 15 v7 `records.jsonl` and `pages.jsonl.gz` at `217020db`; `config/restricted_material.json`; `app/kbuild/config/page_rederive.json`; `P2/RELEVANCE_DECISIONS.jsonl`; `P2/DECORATIVE_IMAGES.json` |
| Population | 2,383 C14 copies that are Cycle 15 v7 candidates, exactly the P1 route B set |
| Validation | `rules.exchange_issues(mode="strict")`: 0 issues. `receipts.resolve_receipts` with the reference site recomputation: 0 issues |
| Reproducibility | `--check` rebuild is byte-identical |

## Outcome

| Population | Eligible (ADMITTED_AS_PRIMARY, SEARCHABLE) | Rejected (REJECTED_NON_RELEVANT) | Held |
| --- | --- | --- | --- |
| AFT Guwahati (685) | **496** | 0 | 189 HELD_OCR_REQUIRED (embedded images) |
| HC Delhi (748) | **105** | 314 | 197 relevance; 132 images |
| HC Punjab and Haryana (533) | **17** | 117 | 244 relevance; 155 images |
| HC Allahabad (247) | **9** | 156 | 78 relevance; 4 images |
| HC J&K and Ladakh (146) | 0 | 107 | 20 relevance; 19 images |
| SC (22, incl. Rojer Mathew) | **1** | 16 | 2 relevance; 3 images |
| CA carriers (2) | 0 | 0 | 1 image; 1 identity (non-official host) |
| **Total (2,383)** | **628** | **710** | 541 relevance; 503 images; 1 identity |

Receipts: 5,691 typed artefacts, of which 3,807 are site-verified kinds (now including G07 image accounting) and 1,884 are asserted-and-bound (G04, G08, G09). No admission was excluded as restricted: the register had 0 hits.

## P2-3 item-level relevance review (owner decision: "review each item")

- **Scope.** Every HC and SC copy in route B: 1,698 items. AFT is relevant by definition and is not reviewed. No keyword hit was used as a decision.
- **Criteria.** [RELEVANCE_REVIEW_CRITERIA.md](RELEVANCE_REVIEW_CRITERIA.md): R1–R2 relevant, N1–N3 not relevant, B1–B4 borderline. Evidence for each item came from its own verified page text ([relevance_evidence.py](relevance_evidence.py)).
- **Two passes.** A first pass decided every item. A second, independent pass re-checked all 257 first-pass RELEVANT decisions and a seeded random sample of 90 NOT_RELEVANT ones. [reconcile_relevance.py](reconcile_relevance.py) reconciles them conservatively: where the passes disagree, the item becomes BORDERLINE. Result: 195 RELEVANT and 86 NOT_RELEVANT agreed; 62 RELEVANT and 4 NOT_RELEVANT disagreed and were held; 1,351 first-pass decisions (727 BORDERLINE, 624 NOT_RELEVANT) stand unchecked.
- **Decisions** ([RELEVANCE_DECISIONS.jsonl](RELEVANCE_DECISIONS.jsonl)): 195 RELEVANT, 710 NOT_RELEVANT, 793 BORDERLINE. Each records the criterion, a one-line rationale and the page relied on.
- **How they enter the generation.** Each RELEVANT or NOT_RELEVANT item gets an admission **revision 2** that supersedes the unchanged automated revision 1, so nothing is overwritten.
  - G08 is PASS or FAIL, with a bound G08 receipt whose `decided_by_kind` is PRODUCER_OPERATOR (`claude-streamA-relevance-review`), and whose basis gives the criterion, rationale and page.
  - A RELEVANT copy is eligible only if no other hold remains: 132 are eligible, and 63 stay HELD_OCR_REQUIRED for embedded images that are not decorative.
  - BORDERLINE items get no revision 2 and stay HELD_RELEVANCE_UNRESOLVED (or held for images).
- **Status.** These are operator research-scope decisions, not legal findings or owner approvals. A rejection can be reversed by a later revision. The owner may confirm or override any decision.

**BORDERLINE items for owner review (541 held for relevance only).**
- 410 are B3: the text is insufficient or garbled. Most are Punjab and Haryana copies whose font encoding produces unreadable text. They need re-extraction or targeted OCR of the cover pages before they can be decided. No bulk OCR is implied.
- 71 are B2 (ex-servicemen schemes outside the service), 52 are B4 (mixed), and 8 are B1 (central armed police forces).
- The doc_ids, with criterion and rationale, are the `BORDERLINE` rows of `RELEVANCE_DECISIONS.jsonl` whose `final_decision` in `ROUTE_B_REGISTER.jsonl` is HELD_RELEVANCE_UNRESOLVED.

## Targeted image accounting (P2, no bulk OCR)

- **Selection.** Every embedded image whose identical bytes recur in 3 or more route B copies and that covers at most 30% of its page: 45 images. Each was extracted and reviewed visually.
- **Decorative (42).** They are all court emblems: 14 header seals, 24 faint background watermarks behind the text, and 4 alpha masks of emblem images. They come from the High Courts of Delhi, Allahabad and Jammu & Kashmir and Ladakh. Each carries only the State Emblem, the court's name and the motto. They are recorded in [DECORATIVE_IMAGES.json](DECORATIVE_IMAGES.json), with a per-image basis, under reviewer `claude-streamA-image-review` (PRODUCER_OPERATOR).
- **Reviewed and not decorative (3).** A QR code (data not read), an image carrying a printed neutral citation, and a blank image whose content cannot be seen. They stay NOT_RUN.
- **Never decorative here.** Full-page images are excluded, including 21 full-page scans that recur identically in 9 copies and 3 in 5 copies.
- **Effect.** 110 copies no longer need OCR. 39 of them were already reviewed as RELEVANT and are now eligible (all Delhi HC). 71 are BORDERLINE and stay held for relevance. 503 copies remain held for images.

## Gate basis (contract section 10)

- **G01 hash.** The bytes are re-hashed from the pinned read at `f8a46dfa`, and the identity's integrity is BYTE_VERIFIED.
- **G02 format.** Magic bytes give `%PDF-`.
- **G03 restricted register.** 0 matches on sha256, doc_id, preservation path and source URL.
- **G04 access marking.** The standalone-line marking pattern is applied to the text of **every** page, not only the first two. A copy passes only if it has no embedded images other than register-reviewed court emblems and no textless page with drawings, so the screened text plus the reviewed emblems is the whole visible content.
- **G05 identity.** `rules.record_issues` returns 0 issues.
- **G06 derivative.** The v7 page list is re-serialised by the build's own `page_format.rederive`. Every page equals the v7 `page_text_sha256`; all 2,383 copies matched. The coverage is the physical page count.
- **G07 images.** Every embedded image is inventoried by page. An image is NOT_REQUIRED_DECORATIVE only if the reviewed register `DECORATIVE_IMAGES.json` names its exact bytes, and it then carries that register's `decorative_basis`. G07 is PASS, with a site-recomputable IMAGE_ACCOUNTING receipt, only when every image is decorative. Any other image holds the copy. No image is OCR-read here, and decorative images never count as extracted text.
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
- `retrieved_at` is null: the v7 package records no retrieval time. (The v1 records carry a stated upper bound; see below.)
- Research state is SEARCH_ONLY. No quoting, no whole-work claims and no graph evidence are permitted, and completeness is not checked.

## Negative cases (P2-5, `ROUTE_B_NEGATIVES.json`)

The cases run against the real staged generation, and all 19 behave as expected.
- **Receipts:** a receipt that is missing, altered, recomputed differently at the site, unverifiable, or recorded against another register revision is refused.
- **Eligibility:** an eligible admission is refused if its relevance comes from an automated signal only, if its identity is NOT_ASSESSED, or if it has an unread image.
- **SG-1:** a held copy relabelled as v1 is refused, and so are eligible bytes under another doc_id. A v1 record of an eligible copy is established.
- **Review path (P2-3):** a copy rejected as non-relevant and relabelled eligible is refused, and so is a borderline copy given an eligible revision without receipts. Both are refused at the contract schema level.
- **Decorative images:** a copy whose only images are register-decorative resolves. A decorative image without a basis is refused. So is a G07 receipt when the site's register does not name the image, and an image relabelled NOT_RUN after its receipt was bound.

## v1 records for the eligible copies (design section 1a)

`release.source_accounting` serves an eligible C16 copy only when a v1 record exists for the same (doc_id, sha256). [build_route_b_v1.py](build_route_b_v1.py) writes one record for each of the **628** eligible copies, and for no other copy. The records are in the established schema (v0.2.0) and staged on scratch.

- **Text.** The G06-verified route B derivative, byte for byte.
- **AFT (496).** Rules-only cover-page parsing ([cover_metadata.py](cover_metadata.py), 7 regression tests):
  - court and bench on all 496;
  - case numbers on 495, including parent cases printed in brackets;
  - coram on 496;
  - both parties on 481;
  - printed date on 464, from a "Date of Judgment/Order" label or a single order-date line;
  - outcome on 100, from the operative sentence on the last page.
  - Where several order dates appear (15) or none is printed (17), the date stays null and the gap is recorded in the record. The title is composed from the printed case number and parties, because the cover has no title line, and the curation note says so.
- **HC (131) and SC (1).** Title, court and decision date are the source system's own index fields, which is the MKR-1 convention. Case number and parties come from that title. The CNR and bench come from the object key. Judges and outcome are not parsed. The shared rule is `cover_metadata.ecourts_index_fields` (3 tests). It accepts hyphenated case types such as `RA-CW`. Where the index decision date and the object key's date disagree (2 Delhi records), `issue_date` stays null and the note gives both dates.
- **statutes_cited.** The pipeline's own statute-reference rule.
- **retrieved_at.** C14 recorded no retrieval time. The value is the commit date of the C14 git record that first names the HF revision holding the copy ([C14_REVISION_RECORD_DATES.json](C14_REVISION_RECORD_DATES.json), branch `corpus/c14-collection-discovery-20261126` at `9837bb38`). It is therefore an upper bound, and each record's curation note says so.
- **Status.** Status `unknown`, no relations, `T0_RESEARCH_ONLY`. Nothing comes from a file name.
- **Checks** ([ROUTE_B_V1_CHECK.json](ROUTE_B_V1_CHECK.json), [ROUTE_B_V1_SUMMARY.json](ROUTE_B_V1_SUMMARY.json)):
  - all 628 are schema-valid, and a `--check` rebuild is byte-identical;
  - every original re-hashes;
  - the build's unchanged `build_sample.document_record` and `derived_record` accept every record, with text in page format within the physical pages;
  - `release.legacy_issues` against this generation returns nothing.
  - Negatives: a changed doc_id is refused for all 628, and so is an HF pin that is not a build input. The superseded generation `623479cf` refuses exactly the 39 copies it did not admit.
- **Pin placeholder.** The check uses a placeholder HF pin. The real revision is fixed by the P2-6 branch write.

## Open items before these copies can be served (H-G2 / P2-6 / P4)

1. **v1 records.** Built for the 628 (above). Done for route A's 43 C13 judgments (33 High Court, 10 Supreme Court) too. [build_route_a.py](build_route_a.py) now parses each C13 index description (court, decision date, title) with the same shared rule. The results:
   - parties on 43;
   - decision date on 42 (one where the two dates disagree is left null);
   - case numbers on 33 (every High Court record);
   - neutral citation on 1, where it is printed on page 1.

   The route A run has 94 records: 86 ready and 8 held (5 with no exact source URL, 2 pin mismatches, 1 that needs OCR). None are schema-invalid, and no non-judgment record changed.
2. **HC/SC relevance.** Done item by item (P2-3, above). Remaining: the 541 BORDERLINE items held for relevance, of which 410 need readable text first.
3. **Images (503 still held, including 63 copies reviewed as RELEVANT).** The recurring court emblems are accounted (see the image accounting section). What remains are images that recur in fewer than 3 copies, full-page scans, QR codes and images with printed text: each needs targeted OCR (DONE) or an individual decorative basis. No bulk OCR. Sizing (697 copies carry the image hold; it is the final hold for 503):
   - **AFT, image hold only: 189.** 173 have text on every page and are held only by non-recurring images. 16 have pages with under 200 characters, so those pages are scanned. These 189 are the next targeted batch.
   - **HC, SC and 2 `ca01` copies: 508**, all also held for relevance. Image work on them waits for the borderline review, because a rejection makes it unnecessary.
4. **P2-6.** Write the generation (exchange, receipts and derivatives) and the v1 records as new paths on HF branch `stream-a-mkr2`, re-download them for verification, and record the HF commit in git. **Blocked at present:** huggingface.co was unreachable from this machine on 2026-12-06 (connection reset), and the shell has no HF credential.
