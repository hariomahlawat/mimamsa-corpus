# Source completeness plan: getting quotation eligibility back through verified evidence (DRAFT)

- Date: 2026-12-10. This is a draft for the owner, Codex and the coordinator. It is a planning document only. Nothing
  was edited, committed, downloaded or run at corpus scale while preparing it.
- **When it applies:** after the replacement build (window Stage 1 and Stage 2 on r2 `32703e75`). It does not
  change, block or reorder the current build. The owner said on 2026-12-10: "No further expansion of engineering
  scope is required before the replacement build."
- **Owner direction (2026-12-10):** "The conservative quotation restrictions must remain, but we should progressively
  restore quotation eligibility through verified evidence rather than permanently leave most documents
  discovery-only."
- **Sources read:**
  - Tree `<REPO>` at r2 `32703e75`, read only.
  - Branch `claude/v3-streamA-exec` at `85f2436b`, for `CLOSURE_REGISTER.md` and `WINDOW_PLAN_STAGED_2026-12-10.md`.
    These are marked "(exec)" below.
  - Relative paths below start at `legal_knowledge/audit_work/V3-STREAM-A/`, written `SA/`, unless they start with
    `app/` or `docs/`.
- **Counting rule.** Every figure comes from committed data. Where a count was worked out from a committed file for
  this draft, the table says "computed here".

---

## 0. Summary

1. **Where things stand.** Almost nothing is quotable today.
   - The gate needs `COMPLETE` on every completeness signal (`app/b1/src/Mimamsa.Core/Generation/SourceCompleteness.cs:70-73`).
   - The real-corpus producer writes v1 `NOT_CHECKED` for every copy (`app/b1/build/build_sample.py:196`). The F-2
     rule flags 22 copies `TRUNCATED_AT_SOURCE`.
   - The C16 adapter turns v1 `COMPLETE` into `NOT_CHECKED` (`app/contract/mimamsa_contract/c16/adapters.py:183-186`).
   - Route B writes `NOT_CHECKED` for all 1,069 eligible identities (`SA/P2/build_route_b.py:693`).
   - So the number of copies with completeness established is **0 of 5,458 served**. Stage 1 will confirm this with
     the S4 `quote_permission` audit.
2. **Two separate problems.**
   - **Completeness evidence (B8):** missing for every copy.
   - **Permission agreement (B1):** applies only to the 763 C16 copies with native text.
   - Route B denies quotation **because** completeness was not checked: the basis is `COMPLETENESS_NOT_CHECKED`
     (`SA/P2/build_route_b.py:711-714`). So once completeness is evidenced, B1 can be settled mechanically by a
     regenerated identity revision. It needs no new policy.
3. **Approach.**
   - Define one evidence standard per source family and representation. It is structural, uses an independent count,
     and covers per page.
   - Record the results as append-only evidence records, bound to the copy sha256 and the bound derivative hash.
   - Codex reruns the checks independently.
   - The producer writes `COMPLETE` only for copies whose evidence has been accepted, and the result reaches the app
     through the next signed build.
   - Roll out in phases ordered by user value: (1) Acts, Rules, Gazettes and golden-set sources; (2) Supreme Court;
     (3) AFT; (4) High Courts; (5) historical and scanned material; (6) continuous ingestion.
4. **Hard limit.** OCR text stays non-quotable under the v1 contract (`app/contract/mimamsa_contract/rules.py:246-247`).
   - Completeness evidence lifts *discovery-only* for OCR copies, which restores whole-work inference.
   - It does **not** make OCR text quotable. That needs a separate owner and legal decision (Q7).
   - **Ceiling.** Quotation can reach about the share of copies with native text that pass the checks. The estimate
     is about 65-80% of served documents (section 7).

---

## 1. Inventory: completeness state today by source family

### 1.1 What the gate reads

| Signal | Where it is written | Values on the real corpus | Gate use |
|---|---|---|---|
| v1 `source_copy.completeness` | `app/b1/build/build_sample.py:196` (`NOT_CHECKED`); `app/kbuild/mimamsa_kbuild/real_corpus.py:300-307` (F-2: `TRUNCATED` gives `TRUNCATED_AT_SOURCE`; `UNDETERMINED` is reported but the record is unchanged) | `NOT_CHECKED`, or `TRUNCATED_AT_SOURCE` (22). `COMPLETE` is written only by the fixture builder (`app/b1/build/build_fixture_site.py:130`) | Must be `COMPLETE` (`SourceCompleteness.cs:72`) |
| C16 `representation.completeness` | `SA/P2/build_route_b.py:693` (`NOT_CHECKED`, `content_scope: UNDETERMINED`); v1 adapter `adapters.py:183-186` (`COMPLETE` becomes `NOT_CHECKED`) | `NOT_CHECKED` on all 1,069 | Must be `COMPLETE` for a C16 copy (`SourceCompleteness.cs:73`; `Models.cs:125,132-133`) |
| C16 `research_eligibility.quoting_permitted` and derivative `quoting_permitted` | `SA/P2/build_route_b.py:711-714` (`false`, basis `COMPLETENESS_NOT_CHECKED`, plus `OCR_TEXT_SEARCH_ONLY` where OCR was used) | `false` on all 1,069 | Must be `PERMITTED` (`Models.cs:127,130`) |
| v1 `derived_text.quoting_permitted` | v1 producer; OCR is forced to false (`rules.py:246-247`) | `true` for native text and `false` for OCR | Must be true (`Models.cs:140`) |
| `source_integrity` axis | v1 status axes; route B gives `BYTE_VERIFIED` when G01 passes (`build_route_b.py:709`) | Damaged only for the 22 | Must not be `TRUNCATED_AT_SOURCE` or `MISMATCH` (`SourceCompleteness.cs:61-66`) |

The refusal order is `SOURCE_INCOMPLETE` > `TEXT_NOT_BOUND` > `OCR_TEXT` > `QUOTE_PERMISSION_CONFLICT` >
`SOURCE_COMPLETENESS_NOT_ESTABLISHED` (`SA/V3A_FIXES/R2_B1_QUOTATION_GATE.md:60-73`; `Models.cs:152-153`).

### 1.2 Population

| Population | Count | Source |
|---|---|---|
| Served in the corrected MKR-2 build | 5,458 = 4,390 v1-only + 1,068 C16 | `SA/P2/mkr2/corrected/MKR2_CORRECTED_BUILD_RECORD.md:65,114` |
| Selected | 5,471: 5,458 served, 12 dropped as `PDF_UNOPENABLE`, 1 C16 quarantined (`/Matte`) | same file, lines 106-117 |
| v1 eligible at dry-run revision `2a9eeef4` | 4,408 | `SA/P2/mkr2/DRY_RUN_POPULATION_2a9eeef4.json` `eligible.documents` |
| C16 route-B eligible | 1,069 (2,383 identities) | `SA/P2/ROUTE_B_REPORT.json` (`eligible`, `identities`) |

The 4,408 + 1,069 split does not reconcile exactly to 5,471. There is probably an overlap through canonical copies
that carry a v7 hash (`DRY_RUN…json` `comparison.v7_candidates`). The exact per-family split of the 4,390 served v1
documents is **unknown** from committed data (see 1.4).

### 1.3 Completeness state by source family

**v1 rows** use the `by_source` and `by_court` counts in `DRY_RUN_POPULATION_2a9eeef4.json`. **C16 rows** were
computed here from `SA/D3/SERVED_DERIVATIVES.jsonl`, grouping on the doc_id prefix.

**Column key:**
- **COMPLETE:** recorded in a record.
- **NOT_CHECKED:** recorded in a record.
- **Incomplete:** truncated or unopenable.
- **F-2 structural:** pre-V3A-07 rule, baseline. Not a completeness finding.
- **Text:** `pdf_text` / `ocr`.

| Family | Documents | COMPLETE | NOT_CHECKED | Incomplete | F-2 structural | Text |
|---|---|---|---|---|---|---|
| India Code (v1) | 63 | 0 | 63 | 0 | in the 5,130 COMPLETE_TAIL | unknown (L1) |
| India Code: the 19 re-fetched golden bitstreams (R2-ACQ; not in the build) | 19 files | n/a | n/a | n/a | each has a single `%%EOF` (`SA/V3A_FIXES/R2_ACQ_RECORD.md:142`) | stamped "IndiaCode" on every page (`:136-141`) |
| MoD | **no `mod` family in `by_source`**; 4 `official_copies` | 0 | 4 (`official_copies`) | 0 | — | unknown (L1) |
| eGazette (v1) | 17 | 0 | 17 | 0 | — | unknown (L1) |
| eGazette and archive.org: the 9 Army Rules Gazettes (R2-ACQ; not in the build) | 9 issues, two carriers each | n/a | n/a | n/a | — | scanned with an OCR layer (`R2_ACQ_RECORD.md:213-214`) |
| archive.org (v1) | 28 | 0 | 28 | 0 | — | unknown; probably mostly OCR |
| Supreme Court (v1) | 384 | 0 | 384 | 0 | — | unknown (L1) |
| High Courts (v1) | 3,912 (Delhi 1,959; P&H 1,229; J&K 413; Allahabad 311, by court) | 0 | about 3,878 | 22 `TRUNCATED_AT_SOURCE`, 12 dropped `UNOPENABLE`; all Delhi HC from the AWS mirror | 22 TRUNCATED | unknown (L1) |
| Of which: Delhi HC from the third-party AWS Open Data mirror | **unknown** (L2) | 0 | — | the 34 above | — | — |
| AFT (v1) | **0**: no `aft` family in `by_source` | — | — | — | — | — |
| C16 route B: AFT Guwahati | 682 | 0 | 682 | 0 | — | 496 / 186 |
| C16 route B: Delhi HC | 202 | 0 | 202 | 0 | — | 196 / 6 |
| C16 route B: P&H HC | 168 | 0 | 168 | 0 | — | 55 / 113 (the WP-2 page-OCR copies) |
| C16 route B: Allahabad 11, J&K 3, CDA 1, SC 2 | 17 | 0 | 17 | 0 | — | 16 / 1 |
| **C16 total** | **1,069** | **0** | **1,069** | **0** | — | **763 / 306** |

**Notes on the table:**
- **F-2 baseline over all 5,152 baseline originals:** 5,130 `COMPLETE_TAIL`, 22 `TRUNCATED`, 0 `TRAILING_DATA`
  (`SA/F2/F2_REPORT.md:97-103`). This was under the pre-V3A-07 rule. The stricter rule (`pdf_completeness.py:48-56`)
  will move some copies to `UNDETERMINED`, and that has not been measured yet. Window Stage 1, step 3 measures it
  (exec `WINDOW_PLAN_STAGED_2026-12-10.md:49`).
- **The 34 truncated copies.** Nine have a verified complete copy in the corpus ("linked, never merged"). The other
  25 (22 distinct judgments) need manual recovery from an official portal (`SA/RECOVERY/TRUNCATED_RECOVERY_REGISTER.md:15-21`).
  The official searches are CAPTCHA-gated, so this work is manual (`SA/RECOVERY/MANUAL_RECOVERY_LIST.md:5-7`).
- **The 763 / 306 split** matches `R2_B1_QUOTATION_GATE.md:19-21` (956 bound = 763 `pdf_text` + 193 `ocr`; 113
  WP-2).
- **Image accounting (G07)** on the 1,069: 662 have an empty list, 406 are `SITE_VERIFIED` and 1 is `/Matte`
  (`SA/V3A_FIXES/R2_B2_SOFTMASK.md:73`). The B2 measurement may quarantine between 1 and 406 of them (`:79`;
  `SA/V3_REPLACEMENT_R2_RECORD.md:44-45`).
- **Golden set.** The register has 222 sources: 147 `PRESENT_VERIFIED`, 5 `PRESENT_IDENTITY_UNCHECKED` and 70
  `MISSING`. By kind, 74 are instruments and 84 judgments (`legal_knowledge/audit_work/V3-C3/GOLDEN_COVERAGE.md:5-28`).
  This was measured on MKR-1 with 4,314 documents.
- **Out of scope:** the R6 local corpus (1,822 identities, 0 served; `DRY_RUN…json` `codex_material.c16_local_corpus_r6`)
  and the MML manuals (separate authority work).

### 1.4 Unknowns and how to measure them

None of these was run for this draft.

| # | Unknown | How to measure | Cost |
|---|---|---|---|
| L1 | Text method (`pdf_text` / `ocr` / `html`) per v1 family, and the v1 `quoting_permitted` counts | **Light read:** JSONL over the Stage 1 build's `S4/tree` `derived_text.jsonl` joined to `documents.jsonl`. The S4 `quote_permission` audit (`app/kbuild/mimamsa_kbuild/release.py:129-163`) already writes most of this into `G06_BINDING.json` | Seconds, < 200 MB RAM, no extra disk |
| L2 | High Court copies by carrier: official court host or the third-party AWS mirror | **Light read:** `source_record.system` / `source_url` host in `<DATA>` `data/meta/*.json` (5,502 records, about 22.7 MB, `DRY_RUN…json` `canonical.meta_bytes`) | Seconds |
| L3 | V3A-07 class distribution (`COMPLETE_TAIL` / `UNDETERMINED` / `TRUNCATED`) over 4,302 PDFs | **Window job:** Stage 1 step 3, already planned | ≤ 60 min CPU, about 2 GiB |
| L4 | Exact B1/B8 counts on the real build | **Window job:** the Stage 1 step 5 build writes `G06_BINDING.json` `quote_permission` | Part of the build |
| L5 | Pages with no text layer, per copy | **Light read** of the `flags.some_pages_without_text` count (116 documents) and per-page `method` in `derived_text.jsonl` | Seconds |
| L6 | Signed PDFs: final-revision `/ByteRange` coverage | **New light-to-medium job:** byte scan only, no rendering. Same I/O as the F-2 pass over about 2 GB of originals | Under 15 min, < 1 GiB |

---

## 2. What evidence establishes COMPLETE

### 2.1 What COMPLETE means

**C16.** Per the schema, `COMPLETE` "needs evidence (all pages present against the work's own pagination or a carrier
statement); it is never inferred" (`app/contract/schemas/c16/DOCUMENT_IDENTITY_SCHEMA.json:234-243`). The schema also
needs:
- `completeness_basis`, at least 3 characters;
- `content_scope` set to `WHOLE_WORK` or `COMPILATION` (`:524-548`).

**v1.** `COMPLETE` today means "byte completeness against a carrier" (`R2_B1_QUOTATION_GATE.md:220-225`). This plan
proposes that v1 `COMPLETE` be written only under the **same** work-completeness evidence (Q3), so the app does not
apply two standards.

**Completeness is its own axis.**
- It is not authenticity (`copy_fidelity`), legal authority (`document_authority`), currency (`amendment_chain_status`)
  or relevance (`docs/legal-audit/SOURCE_AUTHORITY_POLICY.md:47-52, 101-109`).
- A `COMPLETE` verdict says only this: *this copy carries every page or part of the work it purports to carry*.
- It does not say the work is genuine, current or binding.
- No record or display may merge completeness with those axes. This follows the "never share a boolean field" rule in
  `docs/architecture/CONTINUOUS_DOCUMENT_INGESTION.md:60`.

### 2.2 Evidence checks

Each check is deterministic for given bytes and runtime, or is a recorded page-image observation.

| Id | Check | What it shows | Notes |
|---|---|---|---|
| S1 | **F-2 structure:** class `COMPLETE_TAIL` under the V3A-07 rule. This means an empty tail; the final xref or xref stream parses; entries point at their objects; the trailer has `/Root`; signature ranges end at revision ends; and MuPDF 1.26.6/1.26.11 opens the file without repair and loads every page and content stream (`app/kbuild/mimamsa_kbuild/pdf_completeness.py:48-56`) | The file is structurally whole as a PDF | Necessary for a PDF, **never sufficient**. The module says it is "Not a legal-completeness oracle" (`:55-56`) |
| S2 | **Revision chain:** every incremental update is terminated; for a signed PDF, the final signature's `ByteRange[2]+ByteRange[3]` equals the file length and covers the last revision | The bytes are the whole signed file | This is what exposed the 22 (copies held 4.0-90.0% of the signed size; `SA/F2/F2_REPORT.md:121-122`). **Not** a signature-validity or authenticity finding |
| S3 | **Two-reader page count:** PDFium (the build reader) and MuPDF agree without repair. A third reader (Poppler `pdfinfo`, already on the host per `WP1_IMAGE_OCCURRENCE.md:115`) is used in Codex's rerun | The readers agree | Only consistency **within the file**. The 22 truncated files' page counts matched their own page trees (`F2_REPORT.md:123`), so S3 alone proves nothing |
| P1 | **Independent page or part count** reconciled to the physical page count, from one of: a court cover sheet or listing page stating pages; a carrier metadata statement (for example India Code `sizeBytes` / page fields, archive.org `imagecount`); printed "Page x of y" on the first **and** last page; a Gazette Part/Section page range against printed page numbers; for Acts and Rules, the arrangement of sections or table of contents against the sections present | All pages or parts are present against something the producing pipeline did not generate | **Required for COMPLETE.** The count must come from outside the file's own page tree |
| P2 | **End-of-work markers** on the final page: signature block, judge names, "pronounced"/date line, or Gazette issue end, as the family requires; and, for judgments, paragraph-number continuity with no gap | The work ends where the copy ends | A page-image observation; source-neutral (2.4) |
| T1 | **Text-layer coverage per page:** each physical page has a native text layer passing the existing sanity thresholds, **or** is accounted as an image-only page with OCR output (T2) or a recorded blank or decorative page | No silent text gaps | Uses `flags.some_pages_without_text` and the per-page `method` |
| T2 | **OCR page coverage:** every image-only page has OCR output, a confidence value, and a below-threshold review listing | OCR covers every page | Uses existing OCR registers only. **No new bulk OCR** (5.4) |
| I1 | **Image accounting:** G07 `SITE_VERIFIED`, or an empty list confirmed by the byte census (WP-1 / B2 rules) | No content image is silently unaccounted | Needed for C16 copies. A copy quarantined under B2 cannot be `COMPLETE` while quarantined |
| U1 | **Upstream digest:** the carrier's digest equals our bytes. Examples: S3 single-part ETag = MD5 (`TRUNCATED_RECOVERY_REGISTER.md:27-29`); archive.org md5 (`R2_ACQ_RECORD.md:207-208`) | We hold exactly what the carrier holds | Corroborating only. The AWS mirror's ETag matched the **truncated** bytes. India Code digests cannot be verified (the bitstream is stamped per download; `R2_ACQ_RECORD.md:146-149`) |
| R1 | **Second retrieval:** byte-identical, or for stamped carriers, equivalent after normalisation (see 2.3 India Code) | The carrier is stable | Corroborating only. Needs approved network use. The mirror re-serves the same truncated bytes (`TRUNCATED_RECOVERY_REGISTER.md:27-31`) |
| D1 | **DOCX container:** zip central directory and local headers consistent; `[Content_Types].xml`, `document.xml` and every related part present and parsing; media parts inventoried | The container is whole | `docProps/app.xml` `Pages` is producer self-assertion. P1 must come from outside the file |
| H1 | **HTML:** logged `Content-Length` equals the bytes; the document parses to its closing element; for India Code section pages, the section list equals the Act's table of contents | The HTML is whole | Request logs exist (C3 `H1`-`H4`; `SA/V3A_FIXES/V3A09_C3_RECONCILE.md:21-28`) |

### 2.3 Rules per family and representation

**Rule for every row:** `COMPLETE` needs **every** check listed for that row to pass and **no** check that fails or
cannot be determined. U1 and R1 never substitute for P1.

| Family | Representation | Mandatory | Corroborating |
|---|---|---|---|
| India Code Acts, Rules and Regulations | Born-digital PDF, **stamped per download** | S1, S2, S3, T1, P1 (sections present = the Act's arrangement of sections or India Code section list; omitted or repealed sections count as present when printed as "Omitted" or "Rep."), P2 (last section or schedule present) | R1 in **normalised form**: drop the per-page `q` / `(IndiaCode) Tj` wrapper streams (`R2_ACQ_RECORD.md:136-141`) and the trailer `/ID` (`:151-153`), then compare content-stream hashes. U1 is **not available** and is recorded `NOT_RECORDED`, never counted as agreement |
| eGazette notifications | Scanned PDF from the official `WriteReadData` | S1, S3, P1 (printed Gazette page numbers continuous over the issue or extract range stated on the first page), P2, T2 | U1 / R1 where the issue is also on archive.org: the 9 have byte-identical official and archive copies (`R2_ACQ_RECORD.md:206-211`) |
| archive.org facsimiles (Gazettes, historical) | Scanned PDF | S1, S3, P1 (archive.org `imagecount` **and** printed pagination), P2, T2 | U1 (archive.org md5) |
| MoD publications | PDF, born-digital or scanned | As India Code or eGazette, by representation; also record any access marking (the marking is an eligibility input, not a completeness input) | — |
| Supreme Court | Born-digital PDF, usually signed | S1, S2 (when signed), S3, T1, P1 ("Page x of y" or listing-page page count), P2 (signature block or judges' names on the last page; paragraph continuity) | R1 only with approval |
| AFT Guwahati (C16) | Born-digital or scanned PDF | S1, S2 (when signed), S3, T1 or T2, I1, P1, P2 (the order ends with the Members' signature block or date) | — |
| High Courts, official host | Signed born-digital PDF | S1, **S2 (mandatory when a signature exists)**, S3, T1, P1, P2 | — |
| High Courts, AWS mirror (Delhi HC) | Signed born-digital PDF from a third-party mirror | as above, **plus** S2 must pass; a mirror copy with no signature also needs P1 from a court source (cover sheet, or the case-status page count) | U1 (S3 ETag): corroborating only |
| Any | HTML | H1, P1, P2 | R1 |
| Any | DOCX | D1, P1 (from outside the file), P2, I1 (container media inventory; see `WP1_IMAGE_OCCURRENCE.md:155`) | — |
| Any | Mixed (native plus image pages) | Union of the native and scanned checks, page by page | — |

**When a check cannot be determined.** If any mandatory check is `UNDETERMINED` (for example S1 `UNDETERMINED`, or no
independent count found for P1), the verdict is `NOT_CHECKED`.
- The verdict stays `NOT_CHECKED` and is never `COMPLETE`.
- The reason is recorded in the evidence, so the copy enters a targeted follow-up queue. Examples: recovery,
  cover-sheet lookup, a reviewer page-image check.

### 2.4 What is NOT sufficient (each is recorded but never enough on its own)

| Not sufficient | Why |
|---|---|
| The file opens, or has a page count | PDFium opens the 22 truncated files, and their page counts match their own page trees (`F2_REPORT.md:123`). MuPDF opens the 7 unopenable ones by repairing the xref (`SA/DHC7/DHC7_REPORT.md:35-39`) |
| `COMPLETE_TAIL` (F-2) on its own | The rule says it is not a legal-completeness oracle and never sets v1 `COMPLETE` (`pdf_completeness.py:55-56`; `F2_INCOMPLETE_SOURCE.md:79-80`) |
| Producer self-assertion: metadata `page_count`, `/Linearized /N`, DOCX `Pages`, a producer note | Not independent of the bytes or the producing tool |
| sha256 / byte integrity | "SHA is byte integrity only, not legal authenticity, current status or correctness" (`docs/legal-audit/EVIDENCE_STANDARD.md:14`) |
| An upstream digest or a byte-identical second retrieval on its own | The carrier can itself be truncated: the mirror re-serves the truncated bytes, and its ETag matched them (`TRUNCATED_RECOVERY_REGISTER.md:27-31`) |
| The host domain, or "official" carrier status | `SOURCE_AUTHORITY_POLICY.md:52`; `EVIDENCE_STANDARD.md:6` |
| A reading by anyone (human or AI) with no recorded page-image evidence | Source-neutral rule (`EVIDENCE_STANDARD.md:3,120`). A P2 observation counts only with the page reference, the image hash and the stated marker, so another reviewer can repeat it. No observation counts because of who made it, and none is discounted for that reason |
| Agreement between copies by vote | `SOURCE_AUTHORITY_POLICY.md:52,86` |
| A recovery or copy link | It transfers nothing (5.3) |

---

## 3. The two gate signals, kept apart

### 3.1 Signal (a): completeness evidence (B8, `SOURCE_COMPLETENESS_NOT_ESTABLISHED`)

- **What reconciles it.**
  - An accepted evidence record with verdict `COMPLETE` for (copy sha256, bound derivative sha256, rule version).
  - The producer then writes v1 `source_copy.completeness = COMPLETE`, plus, for C16 copies,
    `representation.completeness = COMPLETE`, `completeness_basis = <evidence record id + rule id>` and
    `content_scope = WHOLE_WORK`.
- **Who records it.**

| Step | Who | Notes |
|---|---|---|
| Automated checks (S1-S3, T1, T2, I1, U1, H1, D1) | Producer tool (`actor_kind: AUTOMATED`) | Pinned runtime |
| P1 and P2 observations | A reviewer, human or agent, with recorded page-image evidence | Source-neutral |
| Independent rerun of the automated checks on a frozen manifest | **Codex** | Uses a different reader where possible (Poppler or qpdf next to PDFium and MuPDF). Codex also checks a sample of the P1 and P2 observations against the page images |
| Decision that a batch's evidence is accepted for producer use | Codex disposition | The producer never consumes its own unreviewed evidence |

- **Engineering or legal?** Mostly engineering and documentary. Two questions are **legal or editorial** and go to
  the legal side:
  - **Content scope.** Is a held "order", an operative-portion-only copy, or a judgment without annexures the
    *whole work*? Cases like this get `PARTIAL_EXTRACT` / `EXTRACT`, never `COMPLETE`, until a legal reviewer decides.
  - **Compilations.** For India Code consolidated texts, "complete" means the compilation is whole. It says nothing
    about whether the compilation reproduces the Gazette. That is `copy_fidelity` / `amendment_chain_status` and stays
    with the authority workflow (`SOURCE_AUTHORITY_POLICY.md:61,101-109`). The Rule 23(3) conflict is unaffected
    (`EVIDENCE_STANDARD.md:20`).

### 3.2 Signal (b): quotation permission (B1, `QUOTE_PERMISSION_CONFLICT`, the 763)

- **What the conflict is.** For the 763 bound copies with native text, the v1 flag says `true` and the C16 identity
  says `false`. The identity says `false` only because of `COMPLETENESS_NOT_CHECKED` (`build_route_b.py:711-714`). The
  derivative flag is also `false` (`R2_B1_QUOTATION_GATE.md:26-29`).
- **What reconciles it.** A route-B producer revision, under a new admission rule-set version, made the same way as
  the D-3 successor's revision records (`SA/V3A_FIXES/D3_SUCCESSOR_R2.md:16-21`). For each copy whose (a) evidence is
  accepted **and** whose bound derivative is native text, it sets:
  - `research_eligibility.state = ELIGIBLE_FULL` (schema `:1113-1121`);
  - `quoting_permitted = true` on the eligibility record **and** on the bound `text_derivatives[]` entry;
  - `whole_work_claims_permitted = true`;
  - basis `TEXT_RELIABLE_NATIVE`.

  No contract change is needed: contract 2.1 already allows these values. The v1 flag is **never** changed to match
  the identity; reconciliation always runs from the evidence to both flags.
- **What stays refused.**
  - OCR derivatives keep `quoting_permitted=false`; the contract rule is `OCR_QUOTING` (`rules.py:246-247`).
  - The route-B fence also holds: 280 of 280 page-OCR derivatives are not quotable (`D3_SUCCESSOR_R2.md:63`).
- **Who records it.**
  - The producer writes the revision.
  - The strict validator, `d3_successor_checks` and a comparison with the predecessor show that only the intended
    copies changed. This is the same pattern as `D3_SUCCESSOR_R2.md:56-64`.
  - Codex reruns those checks.
  - The S4 `quote_permission_audit` (`release.py:129-163`) then counts the remaining conflicts. The target is 0 for
    every copy with accepted evidence.
- **Engineering or legal?** This is engineering once (a) is accepted. The owner should still confirm (Q4) that B1 is
  closed by regenerating the identity revision, not by any change to the gate.

### 3.3 Questions that belong to the legal side, not engineering

1. **OCR quotation.** May OCR text ever be quoted after page-image verification of the quoted span, for example a
   per-anchor "verified quotation" path (`c16/evidence.verified_quote`, `R2_B1_QUOTATION_GATE.md:31`)? See Q7.
2. **Watermarked India Code text.** May its text be quoted with the "IndiaCode" token filtered out
   (`R2_ACQ_RECORD.md:199-201`)? This touches fidelity, not completeness. See Q8.
3. **Content scope.** Whether an extract or an operative-portion copy is the whole work (3.1).
4. **Third-party mirror copies.** Whether they may ever be quotable without an official-carrier corroboration
   (P1 from the court). This is an authority and provenance question. See Q6.

---

## 4. Phased rollout (after the replacement build)

### 4.1 Common to every phase

- **Inputs:** the Stage 1 signed development release, its `S4/tree` and S2 reports, and the pinned HF caches. All are
  read only.
- **Output: append-only `completeness_evidence` records** (JSONL), one per check run. Proposed fields:
  - `record_id`;
  - `copy_sha256`;
  - `derivative_sha256` (the bound text, or null);
  - `doc_ids[]`;
  - `family`;
  - `representation`;
  - `check_id`;
  - `rule_id@version`;
  - `tool`, `version`, `runtime` (for example PyMuPDF 1.26.6 / MuPDF 1.26.11);
  - `result` (`PASS` / `FAIL` / `UNDETERMINED`);
  - `observations` (counts, offsets, page refs, page-image sha256 for P2);
  - `actor_kind` (`AUTOMATED` / `REVIEWER`);
  - `produced_at`;
  - `supersedes`, `revokes`.

  Per-copy verdict records are **derived** from the check records by a pure function. They are never hand-written.
- **Rule module:** a new `completeness_evidence` rule file holding the matrices of 2.2 and 2.3. Its sha256 goes in
  every record, the same pattern as `rule_module_sha256` in the copy-link tool (`F2_INCOMPLETE_SOURCE.md:178-181`).
- **Acceptance test (each phase):** Codex runs its own oracle script against a frozen manifest of the phase's copies.
  It must:
  1. reproduce every automated `result` byte for byte, or with an independent reader where specified;
  2. recompute the verdicts from the check records and match them;
  3. confirm that no verdict is `COMPLETE` with any mandatory check missing, failed or undetermined;
  4. run the planted negatives (5.1) and find each one refused;
  5. after the next build, read the S4 `quote_permission` audit and the GenerationStore load. The set of newly
     quotable copies must equal the set of accepted `COMPLETE` + native-text copies, and no other copy may change
     state.
- **Host limits:** 15.8 GiB RAM, 12 cores, E: floor 10 GiB, C: floor 5 GiB (exec `WINDOW_PLAN…:15-20`).
  - Analysis jobs run at 2 workers, below-normal priority, under a 4 GiB job cap.
  - Outputs go to C: or `<SCRATCH>`, and no build output goes to E:.
  - No overlap with a Codex run on the same tree.
- **Getting results into the app:** a rebuild per phase or batch (6.2).

### 4.2 Phase table

| Phase | Population | Checks | Tooling | Resource estimate | Expected output |
|---|---|---|---|---|---|
| **0. Measure and define** (immediately after Stage 1) | Everything (measurement only) | L1, L2, L5 light reads; L3 and L4 come from Stage 1 | **Existing:** `release.quote_permission_audit`, Stage 1 S2 report. **New:** draft rule module and evidence schema (proposal only) | Minutes; < 1 GiB; < 50 MB output | Measured baseline table that replaces section 1.3's unknowns; owner answers to Q1-Q10 |
| **1. Acts, Rules, Gazettes and golden-set sources** | About 112 v1 instruments (India Code 63, eGazette 17, archive.org 28, official copies 4); the golden-set documents present (152 of 222 register rows; judgments among them go first); plus the 19 R2-ACQ India Code files and 9 Gazettes **once they are ingested through the normal route** | S1-S3, T1, P1 (section list against arrangement of sections; Gazette page ranges), P2, the India Code normalised R1 (using the 19 re-fetches already held), U1 for archive.org | **Existing:** `pdf_completeness.py`, PDFium, PyMuPDF, Poppler, `data/sections/`. **New:** section-list reconciler; India Code normalised-content comparer; reviewer P2 sheet with page-image hashes | CPU < 10 min; RAM < 1 GiB; reviewer effort about 150-250 page-image checks (two pages per document) | Evidence records; Codex rerun; **rebuild 1** |
| **2. Supreme Court** | 384 v1 + 2 C16 | S1, S2, S3, T1, P1 ("Page x of y", or the listing count where held), P2 | Existing plus a **new** signature `/ByteRange` scanner (L6) and a "Page x of y" footer reader over existing text (no OCR) | CPU < 10 min; reviewer effort: a sample, plus every copy without an independent P1 | **Rebuild 2.** The C16 SC pair goes into the route-B revision batch (3.2) |
| **3. AFT (C16 route B)** | 682 Guwahati: 496 native-text first, then 186 OCR | All of the AFT row in 2.3; I1 from the WP-1/B2 results | Existing plus the route-B revision tool (a **new rule-set version** on the D-3 successor pattern; producer branch only) | Checks < 15 min; route-B regeneration and checks about the D-3 successor cost (92 tests, strict validator, second build byte-identical); **rebuild 3** about 1.6 h, about 13 GB build root, peak 1.7-2.7 GiB (`D3_SUCCESSOR_R2.md:76-78`; exec `WINDOW_PLAN…:22-24`) | Settles B1 for the evidenced native-text AFT copies. OCR copies become not-discovery-only but stay non-quotable |
| **4. High Courts** | v1 about 3,878 (Delhi about 1,925 after the 34; P&H 1,229; J&K 413; Allahabad 311) + C16 384 (Delhi 202, P&H 168, Allahabad 11, J&K 3) | All of the HC rows in 2.3. **S2 is mandatory on signed copies.** Mirror copies need S2 or a court P1 | Existing plus the L6 scanner. P&H copies with unreadable font encoding (410 garbled copies noted in `SA/P2/ROUTE_B_EVIDENCE.md:42`) fail T1 and stay `NOT_CHECKED` | CPU 20-40 min at 2 workers over about 1.5-1.8 GB of originals; RAM < 2 GiB; reviewer: sampled P2 plus every copy without an independent P1; **rebuild 4** | The largest gain in share. The 25 manual-recovery items stay with the owner (CAPTCHA-gated, manual) |
| **5. Historical and scanned material** | The remaining OCR and archive.org copies, mixed-page copies, the WP-2 P&H page-OCR copies | T2 from existing OCR registers only; P1 from printed pagination | Existing registers. **Targeted OCR only with approval** (5.4) | Small | Whole-work inference restored where evidenced. Quotation stays refused unless Q7 is decided |
| **6. Continuous** | New acquisitions and Admin uploads | The same rule module at staging (`CONTINUOUS_DOCUMENT_INGESTION.md:26-28,91`) | Integrated into ingestion (future app work, not now) | Per document, seconds | New sources arrive with evidence instead of `NOT_CHECKED` |

**Planned order** is 1, 2, 3, 4: value first (golden set and statutes), then the families where the evidence is
cheapest and strongest. The order is subject to Q1.

---

## 5. Fail-closed rules that remain

1. **Unknown or conflicting stays discovery-only.**
   - Any missing, failed or `UNDETERMINED` mandatory check gives `NOT_CHECKED`.
   - Any disagreement gives `NOT_CHECKED` and a review item. That includes two readers disagreeing, or P1 disagreeing
     with the physical count.
   - The app gate is unchanged: `UNKNOWN`, missing or unrecognised still refuses (`R2_B1_QUOTATION_GATE.md:44-58,144-149`).
   - **Planted negatives in every acceptance test:**
     - a truncated signature update;
     - a P1 count off by one;
     - a repaired-xref open;
     - a stamped India Code file compared without normalisation;
     - an OCR copy marked native;
     - a `COMPLETE` verdict with one check removed.
2. **Contrary evidence revokes.**
   - Any later finding appends a `revokes` record. Examples: a truncation; a P1 mismatch; a new F-2 rule version that
     classifies the copy `UNDETERMINED`; a changed reader result.
   - The verdict function then returns `NOT_CHECKED`, or `TRUNCATED_AT_SOURCE` where the evidence shows truncation.
   - The next build writes that value. Revocation never waits for legal review.
   - Until that build, the copy is listed in a revocation report. Q5 asks whether a narrowing-only overlay may apply
     it immediately.
   - **A rule-version change re-evaluates every verdict made under the old version.** Old records are kept, never
     rewritten.
3. **Recovery links never transfer quotability.**
   - The CA-03 links are "linked, never merged" (`F2_INCOMPLETE_SOURCE.md:43-61`). The 9 links are on HF `fc51640c`
     on `stream-a-mkr2`.
   - Evidence on a complete copy is bound to **that copy's sha256**. It never attaches to the truncated copy or to a
     doc_id.
   - The truncated copy keeps `quotation_permitted=false` permanently.
4. **No bulk OCR.** This is a standing restriction (`SA/P2_ADMISSION_DESIGN.md:49`; `SA/STREAM_A_PREPARATORY_REPORT.md:141`;
   `SA/P2/ROUTE_B_EVIDENCE.md:42,46`).
   - This plan uses only OCR output that already exists.
   - Where T2 cannot be met, the copy stays `NOT_CHECKED` and goes on a **targeted OCR request list**, with per-copy
     page counts, estimated CPU and the reason. Each run needs owner approval (Q9).
   - OCR never creates quotation permission (rule `OCR_QUOTING`).
5. **Network.** No re-fetch is part of the default plan. R1, U1 refreshes and P1 lookups on listing pages need an
   approved acquisition run under `config/sources.yaml`, robots and politeness rules. There is no CAPTCHA, login or
   paywall handling (CLAUDE.md "Crawler requirements"). CAPTCHA-gated court searches stay manual (Q6).
6. **Permission independence.** Completeness `COMPLETE` never sets a quotation flag by itself. Signal (b) is
   reconciled by its own revision (3.2), and every other gate (binding, OCR, restriction, image accounting) still
   applies.

---

## 6. Governance

### 6.1 Versioning

- **Git.**
  - Evidence records, the rule module, oracle scripts and manifests live under a new audit folder, for example
    `legal_knowledge/audit_work/COMPLETENESS/<phase>/`.
  - Records are append-only JSONL with a `SHA256SUMS`, committed on a development branch. They are never merged to
    `main` without the normal gate.
- **Hugging Face.**
  - Records are uploaded to the private dataset on a **stream branch** (for example the existing `stream-a-mkr2`, or
    a dedicated `stream-completeness`), never `main`.
  - Each upload is versioned and non-destructive, re-downloaded at the pinned commit and SHA-256-verified against the
    git manifest, and the HF commit id is recorded in git (CLAUDE.md ADR-0004 summary;
    `docs/governance/CORPUS_REPOSITORY_GOVERNANCE.md`).
- **Identity revisions.** Route-B revisions use the existing revision-record mechanism (new admission rule-set
  version, withdrawn batches refused; `D3_SUCCESSOR_R2.md:16-29`).

### 6.2 How the app learns of new completeness

**Today a build is needed.**
- The gate reads v1 `source_copy.completeness` from the signed bundle.
- It reads identity completeness and quoting from the materialised `corpus-v2/identities.jsonl`, which must re-hash
  to the generation's `c16.files` digest, or every signal becomes `UNKNOWN` (`R2_B1_QUOTATION_GATE.md:75-85`).
- So every promotion needs:
  - a new C16 generation, where C16 copies change;
  - a full signed rebuild: S0-S9, about 1.6 h, about 13 GB build root (`D3_SUCCESSOR_R2.md:76-78`).
- The S1 cache limits rework, but every S1 digest changes once after B6 (`V3_REPLACEMENT_R2_RECORD.md:42-43`).

**Recommendation:** one rebuild per phase, so about four rebuilds in total, each in a booked window. The alternative
is an overlay.
- **Option O1 (narrowing only):** a signed `research/*completeness_revocations.jsonl`, admitted the way copy links
  are (`F2_INCOMPLETE_SOURCE.md:46-58`). It can only **remove** eligibility, so it is safe to apply without a
  rebuild.
- **Option O2 (promoting overlay):** a signed evidence overlay that raises copies to `COMPLETE` at load. This is new
  load-path engineering on the most safety-critical gate. **Not recommended** until the per-phase rebuild cadence
  proves too slow.
- Both options are post-build engineering and need owner approval (Q5).

### 6.3 Owner decisions needed (with recommended defaults)

| # | Question | Recommended default |
|---|---|---|
| Q1 | Phase order: golden set and statutes, then SC, AFT, HC (by value), or HC first (largest share)? | Value order 1, 2, 3, 4 as in section 4 |
| Q2 | Is the evidence standard in 2.2 and 2.3 accepted, especially "P1 independent count is mandatory" and "U1/R1 are corroborating only"? | Accept as drafted; Codex may tighten it, never loosen it without the owner |
| Q3 | Should v1 `COMPLETE` require the same work-completeness evidence as C16 (one standard), instead of carrier byte completeness? | Yes, one standard |
| Q4 | Is B1 closed for a copy by regenerating its route-B identity revision once its completeness is accepted (3.2), with the v1 flag never moved toward the identity? | Yes |
| Q5 | Delivery to the app: per-phase rebuilds only; plus O1 (narrowing-only revocation overlay); or plus O2 (promoting overlay)? | Rebuilds + O1; defer O2 |
| Q6 | May third-party mirror copies (Delhi HC AWS mirror) become `COMPLETE` on S2 alone, or do they need a court-side P1 as well? | Signed mirror copies: S2 + S1 + S3 + T1 + P2 suffice for completeness. Quotation display keeps the mirror's carrier-provenance label. Unsigned mirror copies need a court-side P1 |
| Q7 | OCR quotation: keep the absolute v1 ban, or ask the legal side for a per-span verified-quotation path (page-image-checked span) as a separate future decision? | Keep the ban now; refer the question to the legal side; no engineering until it is decided |
| Q8 | India Code watermark: may text be quoted with the "IndiaCode" token removed by a pinned filter, given that U1 cannot be verified? | Allow after the normalised-R1 check passes and the filter is pinned and tested; record `U1: NOT_RECORDED` |
| Q9 | Targeted OCR requests (5.4): approve per list, or give a standing cap (for example ≤ 200 pages per run, ≤ 30 min CPU)? | Approve per list |
| Q10 | Who gives the P1/P2 reviewer observations a second check, and at what sampling rate? | Codex checks 100% of Phase 1 (golden and statutes) and ≥ 10% per later phase, rising to 100% for any batch with a discrepancy |

---

## 7. Metrics: estimated quotation-eligible share by phase

**Measure:** quotation-eligible copies (`QuotingPermitted = true` at load) over served documents (5,458 in the
corrected MKR-2 build; the Stage 1 figure replaces it). Whole-work inference (not discovery-only) is tracked
separately, because it can also cover OCR copies.

**Basis and assumptions** (estimates, not commitments):
- **C16 native-text share** is 763 / 1,069 = 71.4% (computed here).
- **v1 native-text share** is unknown (L1). It is assumed to be 85-95%, because only 116 of 4,408 v1 documents carry
  `some_pages_without_text` (`DRY_RUN…json` `eligible.flags`). Stage 1 / L1 replaces this.
- **Structural pass rate** was 99.6% under the old F-2 rule (5,130 / 5,152). The V3A-07 rule will be lower by an
  unmeasured margin (L3). This draft assumes 90-99%.
- **Independent-count (P1/S2) pass rate** is assumed: 85-95% for statutes and signed court PDFs; 70-90% for unsigned
  judgments. These are assumptions to be replaced after Phase 1 and Phase 2.
- **B2 quarantine** may remove up to 406 C16 copies from service (1.3). The upper end would lower Phase 3 and
  Phase 4.

| After | Newly eligible (estimate) | Cumulative eligible | Share of served | Whole-work inference share |
|---|---|---|---|---|
| Replacement build (today's gate) | 0 | about 0 | **about 0%** | about 0% |
| Phase 1 (statutes, Gazettes, golden set) | 90-130 | 90-130 | **2-2.5%** | 2-3% |
| Phase 2 (SC) | 260-320 | 350-450 | **6-8%** | 7-9% |
| Phase 3 (AFT) | 420-470 native text (+ about 150-170 OCR inference only) | 770-920 | **14-17%** | 17-20% |
| Phase 4 (HC) | 2,600-3,300 | 3,400-4,200 | **62-77%** | 70-85% |
| Phase 5 (historical and scanned) | 0 quotable (OCR) unless Q7 changes | unchanged | **62-77% (ceiling without Q7)** | 75-90% |

**Checkpoints.** After each phase, the plan records the measured share next to the estimate. If a measured pass rate
is more than 10 points below the assumption, the rest of the plan is re-estimated before the next phase starts.

---

## 8. Not covered or changed by this plan

- No change to the current replacement build, its gate, the contract, the importer or the window plan.
- No authenticity, authority, currency, amendment-chain or AUTH-LEDGER promotion. Completeness is a separate axis.
- No acquisition. Recovery of the 25 manual items, and any re-fetch, follows the existing approval route.
- No change to the 22 + 12 truncated copies. They stay incomplete permanently. Their recovery copies are evaluated
  as separate copies.
