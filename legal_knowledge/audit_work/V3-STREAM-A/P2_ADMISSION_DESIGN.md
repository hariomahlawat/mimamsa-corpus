# P2 (H-G2): MKR-2 admission design

Prepared 2026-12-06 on `claude/v3-streamA-exec`, after P1. It applies the established Cycle 16 architecture. Nothing in it is a deviation from approved scope. It records how the 2,477 P1 admission candidates reach an MKR-2 release without weakening any contract rule.

## 1. Two admission routes, fixed by the contract

| Route | Who | Why | Mechanism |
| --- | --- | --- | --- |
| **A. v1 canonical path** | C13 (60), the C5 statutory subset (30), and the 4 C14 binaries that are not v7 candidates | They are not Cycle 15 v7 candidates, so I-5 establishment applies: a v1 record with complete provenance (pinned HF revision and acquisition record) | Canonical metadata records in the established schema (`schema/document.schema.json`, v0.2.0): `data/meta/<doc_id>.json`, `data/text/<doc_id>.txt` in `[[page N]]` format, `data/raw/<source>/<yyyy>/<sha>.pdf` and rows in `data/manifest.csv`. This is the C13 A1 pattern (`legal_knowledge/ingestion_candidates/c13_a1`) promoted to the canonical layout the pinned adapter reads |
| **B. C16 producer generation** | C14 / C15 v7 candidates (2,383) | B01 §5.3 forbids relabelling a v7 candidate as a v1 document. Such copies are served only by an **eligible C16 admission** (contract §10) in a signed generation | A strict contract 2.1 exchange: identities, anchors, relationships, taxonomy, admissions with G01–G10 results and typed receipts, plus `GENERATION.json`. The build pins it as a producer generation (spec `inputs.producer_generations`; S1 fetches `registers/receipts`). Validated with the in-repo `mimamsa_contract.c16` reference (`rules.exchange_issues(mode="strict")`, `receipts`, `accounting`) |

Both routes write to a **separate HF branch** (`stream-a-mkr2`, cut from `f8a46dfa`) as new paths only. Canonical `main` is unchanged. Every write is:
- hashed before upload;
- re-downloaded at the new commit and compared with a manifest held in git;
- recorded with the HF commit id (governance §2).

MKR-2 then pins that branch commit. This needs a new owner revision pin record, made under the 2026-12-06 direction ("Proceed through P1–P6").

### 1a. Route B also needs a v1 record and a build-side alignment (found in P2)

**A C16 copy is served only with a v1 record.** `release.source_accounting` serves an eligible C16 copy only when a v1 record exists for the same (doc_id, sha256) and its original ships; otherwise it reports `C16_ONLY_NOT_SERVABLE`. Route B therefore also produces the canonical v1 record (as in route A) for every C14 copy it admits.

**The normative reference permits such copies.** `mimamsa_contract.c16.legacy.legacy_issues`, which the site importer uses, refuses a v1 record whose copy is a candidate hash **only when** it has no eligible effective C16 admission. This is B01 §5.3: "…without an eligible admission is refused".

**The build side is stricter than that reference:**
- `real_corpus.convert_canonical` stages every v7-candidate copy unconditionally;
- `release.legacy_issues` refuses every v7-candidate v1 record unconditionally.

**Planned change (P2-2b).** Align both with the reference. A v7-candidate copy is v1-servable **iff** a pinned producer generation holds an eligible effective admission for exactly that (doc_id, sha256). Otherwise it keeps today's behaviour (STAGED, refused).

**Tests:**
- Positive: an eligible admission leads to the copy being served.
- Negative:
  - no admission;
  - a HELD or REJECTED admission;
  - an admission for another doc_id with the same bytes;
  - an admission in an unpinned generation;
  - a later revision that withdraws eligibility.

This change touches an SG-1 safeguard, so it is flagged for Codex's adverse review at H-G5. It is not a weakening: it reproduces the contract's own rule on the build side.

## 2. Gate evidence per route B admission (contract §10)

| Gate | Evidence source (reused; nothing re-done unless it fails) |
| --- | --- |
| G01 hash | P1 pinned read: byte-verified at `f8a46dfa` against the content address |
| G02 format | Format detected from the bytes (PDF header and opens) |
| G03 restricted register | `config/restricted_material.json`, checked against hash, doc_id, path and record strings. Its sha256 equals the generation's `restricted_register_sha256` |
| G04 access marking | Printed-marking scan of the existing text on every page. Image-only pages are listed, and targeted OCR is used only for those pages (no bulk OCR). Any hit is held for a human check |
| G05 identity valid | Schema and rules (`rules.record_issues`) |
| G06 derivative | The C14 `text.txt` re-hashed against the v7 `derivative_sha256` and `page_text_sha256`, in page format. The 59 review-required records (empty pages) are SEARCHABLE only when every page is covered; otherwise NAVIGATION_ONLY, or targeted OCR of the empty pages |
| G07 images | Embedded-image inventory from the PDF. Decorative images need a stated basis; content images need reading (OCR DONE) or the copy is not SEARCHABLE |
| G08 relevance | Owner direction: AFT judgments are relevant by definition. For HC and SC, the brief's keyword pass on the existing text with a logged reject list; borderline items go to a recorded reviewer decision. An automated signal alone is not a PASS |
| G09 duplicates | Exact-binary duplicates against MKR-1 and C13 (0 found in P1). Text-equal copies are never merged (rendition candidates only) |
| G10 schema | The whole strict exchange validates |

An item failing any gate is carried and accounted (HELD or REJECTED with a reason), never dropped silently.

## 3. Metadata (both routes)

Rules first, using the existing text only (brief, pipeline step 4):
- **AFT:** OA/TA/MA numbers, bench, date of order, parties and coram from the cover page.
- **HC:** CNR and decision date from the source system's own key (the eCourts S3 object name, recorded as `source_record`, which is the convention MKR-1's HC records use), plus case numbers, parties and judges from the cover page.
- **Statutes and Gazette:** number, date and issuing authority from the Gazette heading.

Fields that cannot be filled are `null`. Every filled field carries `field_provenance`. No legal identity, status, supersession or relationship is inferred from a title or file name, and anything uncertain stays a reversible candidate. All records are `T0_RESEARCH_ONLY`, `legal_applicability: NOT_ESTABLISHED`.

## 4. Work packages and order

| # | Package | Output |
| --- | --- | --- |
| P2-1 | Route A records for C13, C5 statutory and the 4 C14-only binaries, including the two C13 pin mismatches (identity check) and the marking re-scan of image-only and unscanned C5 pages | Staged canonical records and a validation report |
| P2-2 | Route B identity, anchor and admission producer for C14, with G01–G10 receipts | A strict exchange, validated |
| P2-3 | Relevance pass for the HC and SC C14 records (PHHC recovery, tier-1 extension, curated SC), with the reject log | Relevance register |
| P2-2b | Build-side SG-1 alignment with `mimamsa_contract.c16.legacy` (§1a) | Code, tests, review flag |
| P2-4 | Hindi gaps. **Diagnosed:** the tokenizer is not the cause; the PDF text layers use a legacy Devanagari font, so the shared reliability test marks them unreliable. **Repair:** targeted OCR of the 5 documents with the generation-v5 configuration (`P2/hindi_rectification.py`, `P2/HINDI_RECTIFICATION.json`); then a metadata correction (text_path, text_method `ocr`, confidence) on the HF branch | OCR text and report |
| P2-5 | Negative cases: R6-held, partial, restricted, v7 relabel attempt, missing receipt | Tests |
| P2-6 | HF branch write (new paths only), re-download verification, record in git | HF commit id, verification record |

H-G2 is passed when strict validation and the negative cases pass, with no legal promotion.

## 5. Build side (P3 and P4)

- The streaming and instrumentation commit (`158f4163`) is in this branch.
- The capacity pilot (P3) runs under the 4 GiB job object, measuring the job-wide committed peak per stage, on MKR-1 plus bounded slices of the additions.
- The remaining streaming items (S2 rows, streamed digest, lazy inputs, S9 validator) are done only if the pilot shows less than 20% headroom.
- MKR-2 FULL and DELTA on the MKR-1 base follow (P4), then H-G3 and H-G4.
