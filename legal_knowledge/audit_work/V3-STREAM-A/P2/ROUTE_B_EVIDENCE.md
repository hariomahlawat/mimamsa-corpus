# P2-2 / P2-5: route B generation — evidence for H-G2

**Status:** engineering result. T0_RESEARCH_ONLY. Nothing has been uploaded, released, promoted or merged. The generation is staged on scratch and is written to the HF branch only in P2-6.

| Item | Value |
| --- | --- |
| Generation | `CG-20261206-streama-c14-412cb9f2`, contract 2.1 strict exchange |
| Producer | `P2/build_route_b.py` at commit `0c57414d`, the commit recorded in the generation |
| Inputs | Hashes are in `ROUTE_B_REPORT.json`: originals from the P1 pinned read at `f8a46dfa`; Cycle 15 v7 `records.jsonl` and `pages.jsonl.gz` at `217020db`; `config/restricted_material.json`; `app/kbuild/config/page_rederive.json` |
| Population | 2,383 C14 copies that are Cycle 15 v7 candidates, exactly the P1 route B set |
| Validation | `rules.exchange_issues(mode="strict")`: 0 issues. `receipts.resolve_receipts` with the reference site recomputation: 0 issues |
| Reproducibility | `--check` rebuild is byte-identical |

## Outcome

| Population | Eligible (ADMITTED_AS_PRIMARY, SEARCHABLE) | Held |
| --- | --- | --- |
| AFT Guwahati (685) | **496** | 189 HELD_OCR_REQUIRED (embedded images) |
| HC Delhi / P&H / Allahabad / J&K (1,674) | 0 | 956 HELD_RELEVANCE_UNRESOLVED; 718 HELD_OCR_REQUIRED |
| SC (22, incl. Rojer Mathew) | 0 | 6 relevance; 16 images |
| CA carriers (2) | 0 | 1 image; 1 identity (non-official host) |

Receipts: 4,464 typed artefacts, 9 per eligible copy (G07 is NOT_APPLICABLE). Of these, 2,976 are site-verified kinds and 1,488 are asserted-and-bound (G04, G08, G09). No admission was excluded as restricted: the register had 0 hits.

## Gate basis (contract section 10)

- **G01 hash.** The bytes are re-hashed from the pinned read at `f8a46dfa`, and the identity's integrity is BYTE_VERIFIED.
- **G02 format.** Magic bytes give `%PDF-`.
- **G03 restricted register.** 0 matches on sha256, doc_id, preservation path and source URL.
- **G04 access marking.** The standalone-line marking pattern is applied to the text of **every** page, not only the first two. A copy passes only if it has no embedded images and no textless page with drawings, so the screened text is the whole visible content.
- **G05 identity.** `rules.record_issues` returns 0 issues.
- **G06 derivative.** The v7 page list is re-serialised by the build's own `page_format.rederive`. Every page equals the v7 `page_text_sha256`; all 2,383 copies matched. The coverage is the physical page count.
- **G07 images.** Every embedded image is inventoried by page. None is read or called decorative, so **any image holds the copy** (924).
- **G08 relevance.** AFT is relevant by definition under the owner brief (pipeline step 3), recorded as an OWNER decision with that basis. HC and SC relevance is NOT_RUN, because a keyword signal alone is never a PASS.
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

The cases run against the real staged generation, and all 13 behave as expected.
- **Receipts:** a receipt that is missing, altered, recomputed differently at the site, unverifiable, or recorded against another register revision is refused.
- **Eligibility:** an eligible admission is refused if its relevance comes from an automated signal only, if its identity is NOT_ASSESSED, or if it has an unread image.
- **SG-1:** a held copy relabelled as v1 is refused, and so are eligible bytes under another doc_id. A v1 record of an eligible copy is established.

## Open items before these copies can be served (H-G2 / P2-6 / P4)

1. **v1 records for the 496.** `release.source_accounting` serves a C16 copy only when a v1 record exists. AFT titles, case numbers, dates and parties must come from **cover-page parsing**, not from file names. This is the same work as route A's 43 C13 judgments.
2. **HC/SC relevance (owner decision).** The brief says a keyword pass "keeps candidates", and the contract says an automated signal alone is never a PASS. P2-3 will produce the keyword register. Admitting HC/SC then needs a recorded relevance decision by the owner or an operator, as a new admission revision; nothing is overwritten.
3. **Images (924).** Targeted image accounting is needed: decorative with a stated basis, or OCR DONE. No bulk OCR.
4. **P2-6.** Write the generation (exchange, receipts and derivatives) as new paths on HF branch `stream-a-mkr2`, re-download it for verification, and record it in git.
