# Progress

## 2026-12-09: V3 integration items 4–7, MIML disclosure re-examination, D-3 IR, copy links

- **D-3 importer (`dfe9fae8`).**
  - IR-1: a served text that is not the effective G06 derivative is quarantined (`C16_SERVED_TEXT_NOT_G06_BOUND`).
  - IR-2: the image-OCR derivative check is limited to eligible copies.
- **MIML disclosure (`18792753`).**
  - Comparison set: 7,347 inputs, each with provenance and hash. Indexes rebuilt; C4's original strict index is
    preserved.
  - Strict gate over the whole revision: 8 failing before, 0 after.
  - 12-word residue (941 matches, 93 files) referred to the C4 reviewer (`MIML_DISCLOSURE/REFERRAL_C4_2026-12-08.md`).
    Not classified, nothing changed.
- **Integration items 4–7** (`legal_knowledge/audit_work/V3-STREAM-A/INTEGRATION_ITEMS_4_7_eb33cf5b.md`):
  - S5–S9 at eb33cf5b: bundle and served results identical to corrected-r3.
  - Research installation: 32 of 32 probes. Gap found: the query "Army Rules 1954 rule 22" misses r22.
  - Safeguards: pass. Activation-on journeys were not run.
  - Item 7 scaffolding `ceaf56f6`: OFF by default, tests pass.
  - The swap-rollback finding stays OPEN.
- **Copy links:** 9 links. HF `fc51640c` on `stream-a-mkr2`, re-verified.
- **Next:**
  - owner approval of pushes (`dfe9fae8`, `18792753`, this commit, and the copy-links, item-7 and D-3 branches);
  - owner answers to D-3 Q1–Q4;
  - C4 reviewer classification;
  - the S1 glossary-digest gap.

## 2026-12-08: Stream A, corrected MKR-2 build (WP-1 + WP-2 successor + F-2)

- **Inputs.** `app/kbuild/specs/mkr2c-78d21136.{spec,fetch}.json`, plan `a291a55b…`. Producer generations: the predecessor `e4732b81` at `2a9eeef4`, then the successor `95dfc4c6` at HF `78d21136`.
  - `make_fetch_plan.py --receipts-transport` now takes `FILE@REVISION`.
  - The baseline plan reproduces `fb21ed98…` byte for byte.
- **Two S1 refusals, fixed.** The successor has no loose `registers/receipts/`. Under the build's httpx2 client a 404 came through as a raw `HTTPStatusError`.
  - `2e0d8815` adds bounded retries.
  - `1cf71059` treats a 404 as empty only when `X-Error-Code` is `EntryNotFound`. RevisionNotFound and RepoNotFound are still refused.
  - kbuild suite: 192 passed.
- **Result (r3, `1cf71059`).** BUILT and S9 passed, with final manifest `65bcd1c9…`.
  - Bundle: 22,419 files, SHA256SUMS `9649484f…`.
  - Peak 2.605 GiB (65%); wall time 5,689 s.
  - **5,458 served** (4,390 v1 + 1,068 C16), against 5,017 in the baseline.
  - UNVERIFIABLE 442 → 1. The one is the `/Matte` J&K HC copy, quarantined (R4).
  - Per copy: WP-1 406 of 407 have G07 site-verified; WP-2 113 of 113 have G06 site-verified.
  - 22 are marked `TRUNCATED_AT_SOURCE`.
  - Record: `legal_knowledge/audit_work/V3-STREAM-A/P2/mkr2/corrected/MKR2_CORRECTED_BUILD_RECORD.md`.
- **Reproducibility: established.** The fresh-cache rebuild is byte-identical: final manifest, all 10 stage manifests, 22,419 bundle files, the reference import and the S9 records.
- **Population.** 5,471 selected = 5,458 served + 12 dropped `PDF_UNOPENABLE` + 1 quarantined.
- **Recovery.** 34 truncated originals: 9 recovered in the corpus; 25 (22 judgments) need manual download from the official portals by the owner; the mirror holds the same truncated bytes.
- **Push.** The branch and the producer tag `wp2-successor-tool-0fe8f519` were pushed, as approved.
- **Models.** Fable copied the models to C: and verified them; removal of the E: copies awaits owner confirmation in Fable's session.
- **Next.**
  - Codex independent acceptance (package updated).
  - V3 integration per `V3_INTEGRATION_PLAN_2026-12-08.md`.
  - Owner decisions: WP-1 R1, R2, R4 and R7; WP-2 D-3 to D-5; DHC7/F-2 item review and re-fetch.
- **Resource note.** E: is below its 10 GiB floor (8.7 GiB) after about 20 GiB of model downloads under `v3-fable`, written by another session. The builds use C: only.

## 2026-12-07: Stream A WP-2, F-1C derivative reconciliation (prepared, not published)

- **Root cause.** F-1C is a layout defect, not missing bytes. Route B 1.0.0 named every page-rederive derivative by the source copy sha256. B01, the build's S1 and the site look derivatives up by their own sha256.
- **The 113 copies.** All 113 are `IN_GENERATION_PATH_BY_COPY_SHA_REPRODUCIBLE`, with bytes in `e4732b81` at HF `2a9eeef4`. Report: `legal_knowledge/audit_work/V3-STREAM-A/WP2/WP2_REPORT.md`.
- **Reproducibility.** The pinned generation rebuilds byte for byte from `8c5b237b` under two conditions: PyMuPDF 1.26.6, and the CRLF renderings of two registers.
- **Successor.** `CG-20261207-streama-c14-95dfc4c6` was built locally at `0fe8f519`, with derivatives at their by-hash paths and processing history. It is strict-valid and its `--check` is byte-identical.
- **Site verification (simulated).** G06 verifies for all 113 copies: 35 are fully verifiable, and 78 are refused only on G07 (F-1B, WP-1).
- **Next.** Producer and coordinator decisions D-1 to D-5. The HF write follows the route in report section 8.
- **Section 8 follow-up (D-2 = successor; no network writes).**
  - **Step 1, fresh rebuild.** A fresh rebuild at `0fe8f519` (PyMuPDF 1.26.6) was byte-identical:
    - GENERATION.json `e7cb8225…`;
    - 14,875 of 14,875 files and the register match;
    - `--check` OK;
    - validation and comparison outputs are identical to the committed ones.
    The command recipe is in report section 9.2.
  - **Step 2, tooling and dry run.** Batch `wp2_2026-12-07` was added to `P2/hf_branch_write.py` and `P2/hf_receipts_transport.py`, with 13 new tests. The dry-run plan is in `WP2/HF_UPLOAD_*_wp2_2026-12-07.*`:
    - 14,875 logical files;
    - 4,850 physical files (65,072,745 bytes);
    - archive `9fc8a8f8…`;
    - 2 commits.
    The upload requires a re-plan against a live `tree` listing.
  - **Step 4, prepared only.** `WP2/MKR2_SUCCESSOR_SPEC_NOTE.md`.
## 2026-12-07 — Stream A WP-1: site-side PDF image accounting (C16 IMAGE_ACCOUNTING receipts)

- **What changed.** `app/importer/mimamsa_importer/pdf_images.py` is new. It recomputes the producer's PyMuPDF image enumeration and image bytes without PyMuPDF, using only pypdfium2 and the standard library.
  - `c16.site_facts` now supplies `occurrences` for PDF copies.
  - Contract 2.1, receipts and the gates are unchanged.
  - 33 new tests are in `tests/test_c16_pdf_images.py`.
- **Results on P1b** (read only):
  - 406 of the 407 PDF receipts that were previously refused as UNVERIFIABLE now resolve SITE_VERIFIED. 78 of these copies are still blocked by WP-2.
  - 0 mismatches.
  - 1 remains UNVERIFIABLE: an SMask with `/Matte`, which fails closed.
  - All 17 negative cases fail closed.
- **Tests.** The importer suite passes 335 of 335. The contract suite passes 539 of 548; the 9 failures are pre-existing Windows filesystem cases in `test_bundle.py`.
- **Report.** `legal_knowledge/audit_work/V3-STREAM-A/WP1/WP1_REPORT.md`, with residual risks R1 to R8.
- **Next.** Owner and producer decisions on R1 (encoder dependence of PNG hashes), R2 (PyMuPDF version pin) and R3 (ocr_state is asserted, not recomputed).

## 2026-12-07 — Stream A: HF batch 2 verified at `2a9eeef4` via receipts transport archive; MKR-2 pin updated

- **Blocker.** Hugging Face allows at most 10,000 files per folder, while contract 2.1 requires all receipts in the flat `registers/receipts/` folder. Generation `e4732b81` has 10,028 receipts, so part 7 of the upload was refused; nothing from it landed.
- **Owner decision, option 1.** A deterministic receipts archive, used strictly as a transport and storage adaptation; contract 2.1 is unchanged.
  - Implementation: `P2/hf_receipts_transport.py`, covering the archive, the fail-closed reader and the clean-directory materialiser. 32 tests pass.
  - Git-held manifests: `P2/HF_TRANSPORT_*_v3a_2026-12-07.*`.
  - The 8,137 loose receipts already uploaded stay on the branch as a redundant partial transport copy.
- **Batch 2 is on `stream-a-mkr2`** in 7 commits (`7575e44c` → `2a9eeef4`), and main is unchanged.
  - 443 new v1 records, 628 versioned v1 metadata corrections, generation `e4732b81`, and the archive.
- **Verification at `2a9eeef4`.**
  - Every physical file was re-downloaded and matches.
  - The tree delta is exactly the new paths plus the listed corrections.
  - All 14,934 logical generation files were reconstructed, including all 10,028 receipts, and the reconstruction's `SHA256SUMS` is byte-identical to the producer stage's.
  - On the reconstruction, the unchanged strict validation is clean, negatives are 19/19, and the v1 check is all_ok.
- **Records.**
  - Evidence for Codex H-G1/H-G2: `P2/HF_TRANSPORT_EVIDENCE.md`.
  - Build pin: `P2/MKR2_BUILD_INPUTS.json` is now version 1.1, pinning `2a9eeef4`.
- **Disk.** E: went down to its 10 GiB floor, mainly from preparation-session output; it is back at about 11 GiB after that session removed its own regenerable build output. All transport work used C:.

## 2026-12-07 — Stream A: P2-7 reassessment, page OCR, route B e4732b81 (1,069 eligible)

- **Image OCR, HC/SC.** 3,766 images in 504 OCR-held copies; 0 failed (3 recovered by an image-area render fallback).
  - Review classes: 2,268 OK. 20 images in 7 copies are HOLD_LOW_CONFIDENCE_TEXT and keep the copy held. 1,478 are REVIEW_NO_LEGIBLE_TEXT, small images with under 5 words such as QR stamps and signature badges; these are queued for review but do not hold the copy.
  - Registers: `P2/IMAGE_OCR_REGISTER.jsonl`, `P2/IMAGE_OCR_SUMMARY.json`.
- **Unreadable text rectified.** Whole-copy page OCR covered 794 copies and 2,990 pages; 18 pages in 8 copies are low-confidence and 0 failed (`P2/PAGE_OCR_*`).
  - A page-OCR derivative is added where the native layer is unreadable, meaning vocabulary overlap with the page OCR is below 0.5; the measured distribution is bimodal.
  - 113 eligible copies now read from page OCR.
- **P2-7 borderline reassessment** of the 793 P2-3 BORDERLINE items. Two blind passes by different models; only agreement decides. Round 2 re-reviewed 383 items on page OCR.
  - RELEVANT 196, NOT_RELEVANT 151, BORDERLINE 446 (B3 311, B4 135), which stay in the review queue.
  - These are research-scope decisions, not legal findings (`P2/P27_RECONCILIATION.json`).
- **Route B regenerated: `CG-20261206-streama-c14-e4732b81`** (builder at `8c5b237b`). It supersedes `5be469e2`.
  - **Eligible 1,069**, up from 628: AFT 682, Delhi HC 202, P&H HC 168, Allahabad 11, J&K&L 3, SC 2, CDA 1.
  - REJECTED 861. Held: relevance 442, OCR 10, identity 1.
  - Strict-valid; 10,028 receipts; `--check` byte-identical; negatives 19/19 as expected (`P2/ROUTE_B_NEGATIVES.json`).
  - The SG-1 "held copy relabelled" case now picks a copy held in its latest state. It had picked a revision-1 hold that P2-7 later made eligible, and the check correctly accepted that copy.
- **AFT image holds:** 186 of 189 copies resolved; 3 stay held for low OCR confidence.
- **v1 records:** 1,069, 0 invalid (pdf_text 763, ocr 306). The rebuild is byte-identical. `check_route_b_v1` reports all_ok, and the superseded generation is refused for 441.
- **Route A:** 94 records, 88 ready. 6 held: 5 have no exact source URL (finding one would be new acquisition), and 1 is S.R.O. 8(E)/2003, held for low OCR confidence.
- **Roadmap preparation (owner direction of 2026-12-07).** Fable's roadmap at `e9c5777f` was accepted. Isolated sessions were started, each in its own worktree and branch, with no corpus or HF writes:
  - C1, Army Rules rule-level records;
  - S1–S3, retrieval baseline and exact matching;
  - C2/K1/K2/E1, evidence states, quote verifier and candidate interfaces;
  - C4/M1, the manual private store;
  - C3, golden coverage.
  - Stream A continues here.
- **Next:**
  - second verified HF batch for `e4732b81` and the v1 records;
  - nomenclature validation;
  - build memory streaming;
  - P3 capacity pilot;
  - MKR-2 construction;
  - H-G1/H-G2 evidence packages.

## 2026-12-06 (overnight) — Stream A: P2-6 verified, legacy paths reconciled, targeted OCR under way

Under the owner's autonomous overnight directive of 2026-12-06.
- **P2-6 HF branch write: verified.**
  - HF was reached with a process-scoped IPv4 workaround and the saved credential (never read or logged).
  - Five additive commits went to the private `stream-a-mkr2` branch from parent `f8a46dfa`; the final revision is `7575e44c`.
  - Re-download verification passed: all 10,226 files match the git-held manifest by sha256 and size, no parent path changed, the added paths equal the manifest, and main is unchanged.
  - The attributes file gained only 117 LFS rules for uploaded paths.
  - Records: `P2/HF_WRITE_RECORD.json`, plus the build pin `P2/MKR2_BUILD_INPUTS.json`.
- **Legacy path-only identities.**
  - All 1,650 `data/raw` git-blob paths at `f8a46dfa` are BYTE_VERIFIED: the sha256 equals the file name, the git blob id equals the tree's, and the size matches. Register: `P2/LEGACY_PATH_RECONCILIATION.*`.
  - The handover figure was 1,631; the population rule here (every blob-stored raw path) finds 1,650.
  - 6 HC paths are absent from the canonical raw manifest; none disagree with it.
- **Route A identity holds.** The two C13 pin mismatches are confirmed as Navy Act S.R.O. 24(E)/2022 and S.R.O. 9(E)/2022: the printed Gazette id equals the locator. The register's "Army Rules amendment" title is corrected (`P2/ROUTE_A_IDENTITY_CHECKS.json`).
- **AFT image holds (189 copies, 1,542 images).** Targeted Tesseract OCR with a pinned, hashed configuration (`P2/image_ocr.py`) is done; 3 images are below the confidence threshold of 60. The decision is recorded in `P2/IMAGE_HOLDS_AFT.md`.
- **In progress:**
  - image OCR of the HC/SC OCR-held copies;
  - page OCR of the 410 garbled-text borderline items;
  - then the P2-7 independent borderline reassessment (criteria addendum R3/N4, with a second pass);
  - then route B regeneration, v1 records, and a second HF batch.
- **Statutory holds that stay:**
  - 5 copies with no exact source URL: the Air Force and Army Laws (Amendment) Act 1975 (No. 13 of 1975), plus 4 C14-only copies. Finding a source would be new acquisition.
  - S.R.O. 8(E)/2003: page OCR mean 64.9, with page 1 below threshold, so it is queued for review.

## 2026-12-06 — Stream A P2: route A C13 judgments, shared eCourts index rule, image-hold sizing

- **Shared rule.** `cover_metadata.ecourts_index_fields` is now the single parser for HC/SC index fields (case number, parties, CNR, bench, object-key date). It is used by route A and by the route B v1 builder. It accepts hyphenated case types (`RA-CW/353/2026`). Tests: 10/10.
- **Route A.** All 43 C13 judgments (33 HC, 10 SC) are filled from their index descriptions: parties 43, date 42, case numbers 33, neutral citation 1. The run has 94 records: 86 ready and 8 held (5 with no exact URL, 2 pin mismatches, 1 that needs OCR). None are invalid, and the non-judgment records are unchanged. Register: `ROUTE_A_REGISTER.jsonl`.
- **Date rule.** The same rule now applies in both routes. Where the index decision date and the object key's date disagree, `issue_date` is null and the note gives both dates: 1 route A record and 2 route B Delhi records.
- **Route B v1.** The records were rebuilt (628, all valid). The `--check` rebuild is byte-identical. `check_route_b_v1.py` reports all_ok, SG-1 is clean, and the negatives hold: the superseded generation refuses exactly 39.
- **Image holds sized.**
  - 697 copies carry the image hold; it is the final hold for 503.
  - The next targeted batch is the 189 AFT copies held only for images: 173 have text on every page, and 16 have scanned pages.
  - The 508 HC/SC copies wait for the borderline relevance review.
- **Still open:**
  - the 541 borderline relevance items, for the owner (410 need readable text first);
  - P2-6, the HF branch write, is blocked because huggingface.co is unreachable and the shell has no credential;
  - the P3 capacity pilot.

## 2026-12-06 — Stream A P2: image accounting, v1 records for eligible route B copies

- **Targeted image accounting (no OCR).**
  - Every image recurring in 3 or more route B copies and covering at most 30% of a page (45 images) was reviewed visually.
  - 42 are court emblems (seals, watermarks, alpha masks). They are recorded with a basis in `P2/DECORATIVE_IMAGES.json`.
  - 3 stay as content: a QR code, a printed citation and a blank image.
- **Route B regenerated.**
  - `CG-20261206-streama-c14-5be469e2` (`build_route_b.py` at `d63d233f`). It supersedes `623479cf`.
  - **Eligible 628:** 496 AFT, 105 Delhi HC, 17 P&H HC, 9 Allahabad HC, 1 SC.
  - Rejected 710. Held: 503 images, 541 relevance, 1 identity.
  - Strict exchange and receipts 0 issues; `--check` byte-identical; negatives 19/19, with 4 new decorative-image cases.
- **v1 records** (`build_route_b_v1.py`, `cover_metadata.py`).
  - Schema-valid records for exactly the 628. The text is the G06-verified derivative. AFT fields come from rules-only cover-page parsing; HC/SC from the source system's index fields. `retrieved_at` is a stated upper bound from the C14 git records.
  - AFT coverage: case numbers 495, coram 496, both parties 481, printed date 464; gaps are recorded, not guessed.
  - Byte-identical rebuild. The build's own record logic and SG-1 rule accept all 628, and the negatives are refused (`P2/ROUTE_B_V1_CHECK.json`).
- **Blocked: P2-6 HF branch write.** huggingface.co was unreachable from this machine (connection reset), and the shell has no HF credential.
- **Next.**
  - Route A's 43 C13 judgments (33 HC, 10 SC) need cover-page rules.
  - Remaining image holds: images recurring in fewer than 3 copies, full-page scans, QR codes.
  - The 541 borderline relevance items (410 unreadable).
  - P3 capacity pilot.

## 2026-12-06 — Stream A P2-3: item-level relevance review; embedded nomenclature preserved

- **Relevance review (owner: "review each item").**
  - All 1,698 HC/SC route B copies were reviewed item by item against `P2/RELEVANCE_REVIEW_CRITERIA.md`, with a second pass and conservative reconciliation.
  - Result: 195 RELEVANT, 710 NOT_RELEVANT, 793 BORDERLINE (`P2/RELEVANCE_DECISIONS.jsonl`). These are operator research-scope decisions, not legal findings.
- **Route B regenerated.**
  - `CG-20261206-streama-c14-623479cf` (`build_route_b.py` at `b6860372`). It supersedes `412cb9f2`.
  - Decisions enter as admission revision 2 with PRODUCER_OPERATOR G08 receipts; revision 1 is unchanged.
  - **Eligible 589** (496 AFT, 66 Delhi HC, 17 P&H HC, 9 Allahabad HC, 1 SC). 710 REJECTED_NON_RELEVANT. Held: 613 images, 470 relevance, 1 identity.
  - Strict exchange 0 issues; receipts 0 issues; `--check` byte-identical; negatives 15/15 as expected, including 2 new review-path cases.
- **Embedded legal intelligence (owner requirement).**
  - `P2/nomenclature/`: parser for the local collection's folder hierarchy and filenames, union-of-classifications reconciliation across copies, 28 regression tests, and the completeness report.
  - Of 1,965 files: 1,821 fully parsed, 9 partly, 135 unresolved (18 truncated names, 117 with no case identity in the name).
  - Documents with a resolved provision: 1,189 (taxonomy-v2 had 635). 2,011 associations were recovered through duplicate reconciliation. 158 folder classifications are queued for legal review.
  - Per-document records stay local. Every edge is a research candidate with no legal effect.
- **Owner review needed.**
  - 470 BORDERLINE items held for relevance. 356 have unreadable text (mostly P&H font encoding) and need cover-page re-extraction first.
  - The folder review queue: 23 section folders with no determinable instrument, and 119 inferred instruments.
- **Next.** v1 records for the 589 (cover-page metadata) and route A's 43 C13 judgments; targeted image accounting; P2-6 HF branch write.

## 2026-12-06 — Stream A P2-2/P2-5: route B C14 producer generation (strict 2.1, typed receipts)

- **Generation.**
  - `CG-20261206-streama-c14-412cb9f2` (`P2/build_route_b.py` at `0c57414d`; `P2/ROUTE_B_EVIDENCE.md`).
  - 2,383 C14 v7-candidate identities and admissions.
  - The strict exchange has 0 issues, and receipt resolution with the reference site recomputation has 0 issues.
  - The `--check` rebuild is byte-identical.
- **Eligible: 496 AFT Guwahati copies**, with 4,464 typed G01–G10 receipts. The held copies:
  - 924 for embedded images. They are inventoried, and none is read or called decorative.
  - 962 for HC/SC relevance. A keyword signal is never a PASS, so these await a recorded decision.
  - 1 from a non-official host.
- **Carriers.** The eCourts S3 mirror is recorded as third-party, not government-hosted.
- **Negatives (P2-5).** 13 cases against the real generation, all as expected (`P2/ROUTE_B_NEGATIVES.json`).
- **Not done.**
  - v1 records for the 496, which need AFT cover-page metadata.
  - The P2-3 relevance register.
  - Image accounting.
  - The P2-6 HF branch write.
- **Owner decision needed.** Whether the brief's HC/SC keyword rule counts as an owner relevance decision. (Settled: the owner ruled "review each item"; see the entry above.)

## 2026-12-06 — Stream A P2: route A records, SG-1 build alignment, Hindi rectification

- **Route A** (`P2/build_route_a.py`, `P2/ROUTE_A_REGISTER.jsonl`):
  - 94 C13/C5/C14-only candidates. Every record validates against `schema/document.schema.json`.
  - 43 are ready for staging and 51 are held. The holds:
    - 43 C13 judgments are waiting for cover-page metadata.
    - 5 have no exact source URL: Act 13/1975 and the 4 C14-only items.
    - 2 C13 downloads have a pin mismatch.
    - 1 needs OCR: S.R.O. 8(E) 2003.
  - The URLs for 12 C5 copies were recovered from recorded evidence only:
    - 8 S.R.O.s carry an archive.org locator matched to our copy by md5 and size in the C13 pin check.
    - 4 India Code locators come from auditor source records that name the exact sha256.
  - Two Act 37/1992 copies share one URL with different bytes. Both record this as a variant.
  - No URL was invented, and the `-0000` doc_id suffix has been removed.
  - The records are staged on C: only.
- **SG-1 alignment (P2-2b).**
  - The build side now follows the contract reference (`mimamsa_contract.c16.legacy`): a v7 copy is established only when there is an eligible effective C16 admission for the same (doc_id, sha256). This touches `release.eligible_c16_keys`, `legacy_issues` and `convert_canonical`, threaded through `stages.convert_real`.
  - 7 new tests compare the build side against the reference.
  - Without admissions, behaviour is unchanged.
- **Hindi (P2-4).** `P2/HINDI_GAP_DIAGNOSIS.md`.
  - Cause: a legacy-font text layer, caught by `TextQuality`. It is not the tokenizer.
  - Five documents were OCR'd with the generation-v5 configuration. All now pass: signature ≤ 0.18%, mean confidence ≥ 92.7, no low-confidence pages.
  - Nothing has been uploaded yet.
- **Next.**
  - P2-2: C14 route B producer.
  - P2-3: relevance pass.
  - P2-6: HF branch write.
  - Route A follow-ups: judgment cover metadata and the pin-mismatch identity check.

## 2026-12-06 — WP-0 accepted; Stream A execution started: P1 definitive inventory (H-G1 evidence), P2 design

- **Authority.** The owner accepted Codex's final verification (`ada59274`); `88dfcc5d` is the accepted lexical baseline with Codex's 8 conditions. Execution branch `claude/v3-streamA-exec` = `88dfcc5d` + build streaming (`158f4163`) + Stream A records.
- **P1** (`legal_knowledge/audit_work/V3-STREAM-A/P1/`, `H-G1_EVIDENCE.md`):
  - 8,476 unique binaries (8,422 + 54) and 8,477 observations (8,422 + 55). Every binary has exactly one outcome, and the builder's `--check` is byte-reproducible.
  - 2,477 MKR-2 admission candidates: C14 2,387, C13 60, C5 statutory 30.
  - Holds kept: C13 marking 3, ER-2023 1, local 143.
- **SA-F2.** Codex's rule was applied: 28 Nov baseline with the r2 access overlay. The 79 holds are kept. All 222 r2-cleared candidates were reviewed item by item against five recorded criteria, and all 222 were restored to their 27 Nov disposition. Local items stay local custody, and none is in MKR-2.
- **Pinned read.** The HF-held additions were read at `f8a46dfa` into the C: cache, with byte verification, including the 1,692 git-blob originals (`P1_PINNED_READ.json`).
- **P2 design** (`P2_ADMISSION_DESIGN.md`). C14/C15 are v7 candidates, so B01 §5.3 forbids relabelling them as v1 documents. They need a strict C16 producer generation with G01–G10 receipts (route B). C13, C5 and the 4 C14-only binaries take the v1 canonical path with I-5 establishment (route A). Both are written as new paths on a separate HF branch.
- **Golden set.** It is not held. No golden-set coverage criterion is claimed.
- **Next.** P2-1 (route A records), P2-2 (C14 producer), P2-3 (relevance pass), P2-4 (Hindi diagnosis). Codex: H-G1 review.

## 2026-12-06 — Stream A owner direction 2: build memory branch, acquisition plan, coverage interface

- **Record.** `legal_knowledge/audit_work/V3-STREAM-A/STREAM_A_DIRECTION_2_RECORD.md`.
- **Scope.** MKR-2 = C14 core + C13 + C5 statutory subset (H-G1/H-G2) + Hindi diagnosis. The 222 local candidates become `RECONSIDERATION_CANDIDATE`, decided by reviewers; the 79 stay held.
- **Build memory** (branch `claude/v3-kbuild-streaming`, `158f4163`, pushed, fixtures only):
  - KBuildVerify now runs under the build budget, with a disk text store.
  - Parent-process state is released before the verifier runs.
  - Committed memory is recorded per stage.
  - 143 passed; release outputs are byte-identical to `88dfcc5d`.
  - Still to do: S2 streaming, streamed digest, lazy inputs, the S9 validator, and the capacity pilot after WP-0.
- **Acquisition plan.** `ACQUISITION_PLAN_DRAFT.md`, packages P1–P9. Nothing has been fetched; scope and source permissions are needed first. The Navy Regulations I–IV are in MKR-1: the register's NOT_HELD rows are stale.
- **Evaluation interface.** `coverage/`: citation-set schema, coverage report tool (refuses protected sets), synthetic demo, 9 tests. This is coverage testing only; there is no reasoning evaluation and no holdout.
- **Next.** WP-0 acceptance (Codex); golden citation list (Astra); owner source permissions; Codex SA-F1/SA-F2.

## 2026-12-06 — Stream A P0 (read-only) after the owner's six decisions (#101 comment 7456050942)

- **Scope.** P0 only. WP-0 formal acceptance is pending Codex's execution report. No build, admission, reprocessing, OCR, fetch or upload.
- **Addendum.** `legal_knowledge/audit_work/V3-STREAM-A/STREAM_A_P0_ADDENDUM.md`.
- **Local generations.** All 301 differences come from access state: the 28 Nov assessment followed the *interim* screening. 79 are still held under r2. 222 were cleared by r2 and are candidates, needing reviewer decisions, to recover their 27 Nov disposition. The 28 Nov state stays binding provisionally. Script: `reconcile_local_generations.py`.
- **SA-F1 (54).** All are matched to registers and given draft dispositions (`SA_F1_DRAFT_DISPOSITIONS.json`).
  - C5 holds the 1954 Army Rules Gazette (42 anchors), about 25 Army Rules amendment S.R.O.s, Army Act amendment Acts including 37/1992, and Dharamvir Singh.
  - The C5 statutory subset is recommended for MKR-2 (needs the owner's scope word).
- **Build memory.** About 2.2 GB of the 3.47 GB peak was in .NET children. KBuildVerify runs without a heap cap and keeps text in memory.
  - MKR-2 on the current code is estimated at 4.4–5.4 GB, over the 4 GiB cap.
  - Streaming changes 1–2 are a hard prerequisite for MKR-2. Each needs byte-identical output.
- **Coverage.**
  - MKR-1 has no AFT judgments; MKR-2 adds Guwahati only, so 10 of 11 benches are missing.
  - The golden test set is not in the repository.
  - The 2026 Entitlement Rules ruling, Entitlement Rules 1982/2008 and Regulations for the Army 1987 are missing.
  - C14-D01 comes from a non-official host.
  - The 5 Hindi gaps are confirmed as the Hindi military Acts.
- **Next.** Codex: execution report and SA-F1/SA-F2. Owner: golden set; C5 subset scope; later AFT and pension-layer acquisition. After WP-0: P1 per addendum §7.

## 2026-12-06 — Version 3.0 Stream A: preparatory work (read-only), branch `claude/v3-streamA-prep`

- **Scope.** Preparatory only, from the preserved Cycle 16 head `88dfcc5d`. Nothing built, admitted, reprocessed, OCR'd, uploaded, moved or deleted. Codex's package and worktrees were only read. Execution waits for the owner's acceptance of the lexical development baseline.
- **Handover verified.**
  - Independent verifier `legal_knowledge/audit_work/V3-STREAM-A/verify_codex_handover.py`; summary `HANDOVER_VERIFICATION.json`.
  - Package checksums: 6 of 6.
  - Manifest: 8,422 distinct identities.
  - MKR-1 (4,007 selected / 3,995 served), C14 (2,387), C15 (2,383, a subset of C14) and C13 (63) each match their primary sources.
  - All 1,965 local originals re-hashed in place (1,889,520,054 bytes).
  - The 4,415 additional originals have 0 exact overlap with MKR-1.
  - Verdict: VERIFIED_WITH_NAMED_EXCEPTIONS.
- **Findings.**
  - SA-F1: 54 preserved binaries (C5 working store, C12 not-ingested) are outside the union.
  - SA-F2: a later, more conservative local disposition generation is not used by the handover (301 records differ).
  - SA-F3: stale top-level OCR configuration.
  - SA-F4: 1,692 git-blob preservation files are identified by path only.
  - SA-F5: the MKR-1 outcome register has null digests for its 12 exclusions.
  - SA-F6 and SA-F7: copy and rendition candidates.
- **Plan.** `legal_knowledge/audit_work/V3-STREAM-A/STREAM_A_PREPARATORY_REPORT.md`:
  - proposed MKR-2 = C14 core + C13 + Hindi-gap diagnosis;
  - MKR-3 = truncated-DHC repair, SA-F1 sets, additions-only;
  - MKR-4+ = authorised local items;
  - admission requirements, gaps, phases P0–P7 against H-G1–H-G5.
- **Constraints found.** E: has about 6 GiB above the 10 GiB floor (MKR-1 needed 13.1 GiB). MKR-1 build memory peaked at 3.47 of 4 GiB.
- **Next.** Owner decisions (report §8), Codex confirmation on SA-F1/SA-F2, then P0/P1 after baseline acceptance.

## 2026-12-06 — C16 round-3 re-review (#101 review 6209434212): R3-01..R3-06 corrected, pending re-review

- **Disposition received.** REVISE BEFORE ACCEPTANCE (bounded scope). All dispositions and findings are in the register, §2.3.
- **Method.** Test seams only first (`1151a829`, no behaviour change). Then reproductions that fail on that baseline, committed before the fixes (`a337ba9f`); the model and importer reproductions were run on the unmodified files. Interleavings are barrier-controlled; no sleeps. Redacted outputs are in `app/b1/evidence/c16_ir/R3_*`.
- **Commits on `claude/c16-s4-integration`:**

  | Commit | Findings | Correction |
  |---|---|---|
  | `0022e3af` | R3-01, R3-02, R3-03, R3-06 | Keep-alive gate around beats and BEGIN; recovery's pointer repair under the site lock; preparation bound to the connection session and PREPARE generation; poisoned writer always `WRITER_POISONED` (exit 4) |
  | `8df87b38` | R3-04 | Manifest read once and hash-bound to the signed inventory; external-data graphs refused at staging and serving (pre-semantic blocker) |
  | `47467e53` | R3-05 | Importer creates the site root and takes the importer lock first; no classic-lock fallback (`SITE_LOCK_UNSUPPORTED`) |
  | `bdb7a773` | MKR1-GRAPH-01 condition | Post-commit refresh failure and retry test |

- **Re-run at the corrected head.**
  - Full-corpus operations journey: 376 of 376 (`fe544c04`).
  - C# suite (Release, private PostgreSQL 18): 646 of 646 (`bdb7a773`).
  - Importer: 302 of 302, normal and parity; kbuild: 138 of 138 (`fe544c04`).
  - Parity harness: ignores the empty `SITE_OPERATION.lock` a new-site import now creates (`fe544c04`, R3-05).
- **MKR-1 release of record.** Preserved, no rebuild. Semantic serving stays disabled.
- **Next.** Independent re-review of round 3; owner decision on lexical development acceptance (`docs/architecture/c16/RR_FINAL_ACCEPTANCE_BRIEF.md`). Version 3.0 work follows that acceptance.

## 2026-12-06 — C16 independent re-review (#101 review 6208360108): RR-01..05 and residual conditions corrected, pending re-review

- **Disposition received.** The re-review of head `37d3e401` gave 1 accepted, 6 accepted with conditions, 3 not resolved, plus new findings RR-01..RR-05. All are now in the register, §2.2.
- **Method.** Each confirmed defect was first reproduced against a detached `37d3e401` worktree. Interleavings are barrier-controlled. Baseline outputs are saved, redacted, in `app/b1/evidence/c16_ir/`.
- **Commits on `claude/c16-s4-integration`:**

  | Commit | Findings | Correction |
  |---|---|---|
  | `a7bf7fca`, `1d3da9b4` (merged `34ac78b1`) | RR-01, RR-04 | Model staging decisions under the lease, in their own namespace; transactional restage; full embedder identity binding |
  | `ecb7d995` | RR-05, IR97-03 (b), IR101-01, IR101-02 | Preparation bound to epoch, transaction and pair; exact protocol; in-guard BEGIN check; in-flight reporting; poisoned writer, exit 4 |
  | `19f8c3bd` | RR-02, RR-03 | Token-checked reservation release under the site lock; one importer per site (enforced); KNOWLEDGE pointer under the site-operation lock |
  | `46cbf11c` | MKR1-GRAPH-01 (found by the full-scale re-run) | Graph planner statistics refreshed after publication; a non-owner publisher is refused |
  | `abfe0a6a` | MKR1-ACT-02 (found by the full-scale re-run) | The staged-evidence check never uses the advisory-lock session |

- **Re-run on `abfe0a6a`.**
  - Full-corpus operations journey: 376 of 376.
  - C# suite (Release, private PostgreSQL 18): 635 of 635.
  - Importer: 302 of 302, normal and parity.
  - kbuild: 135 of 135.
- **MKR-1 release of record.** Preserved, no rebuild.
- **Not done.** Nothing is merged, and no gate is closed. No Hugging Face upload and no Codex handover. IR97-01 (c) stays OPEN, because semantic serving stays disabled. OG-6 stays OPEN. The reviewer's independent re-runs are outstanding.
- **Next.** Independent re-review of this round, then an owner decision.

## 2026-12-06 — C16 independent-review corrective actions (#97, #101): ten findings fixed, pending re-review

- **Disposition.** The independent reviews of #97 and #101 returned REVISE BEFORE ACCEPTANCE.
- **Method.** Each finding was first reproduced by an executable test against the pre-fix code (`a6dba5e1`). Each fix commit carries a regression test that fails before the fix and passes after.
- **Commits on `claude/c16-s4-integration`:**

  | Commit | Findings | Correction |
  |---|---|---|
  | `4f815fcb` | IR101-01/02 | Keep-alive failures are latched and fail the transition closed; Dispose is bounded |
  | `05c7336e` | IR97-04 / IR101-04 | Transactional model staging; release ids are immutable |
  | `2ee7fbb9` | IR97-01 | Served slot and scorer are bound to the (knowledge, model release) pair |
  | `08d209df` | IR97-03 | B06 channel protocol version; mixed versions refused; PREPARE never skipped |
  | `54c7d0fe`, `2bcf66fd` | IR97-02 / IR101-05 | Import decisions bound to the validated signed snapshot |
  | `541df947` | IR101-03 / IR101-06 | Site-operation protocol for DELTA import, prune and activation; fail-closed delta base; scalability wording |

- **Evidence.** `app/b1/evidence/c16_ir/` and the register `docs/architecture/c16/CYCLE16_CORRECTIVE_ACTION_REGISTER.md` §2.1. Every finding is now FIXED and pending independent re-review.
- **MKR-1 release of record.** Preserved, no rebuild. No defect affects its bytes or reproducibility.
- **Not done.** No gate is closed, and nothing is merged. The Codex handover is not started. OG-6 stays open: the PREPARE wire change requires a coordinated tool and web upgrade, as documented in B06.
- **Next.** Independent re-review of all ten corrections, then an owner decision.

## 2026-12-06 — C16 Tranche B completion: Stage 4 integration and MKR-1 full-corpus release (development)

- **Stage 4 integration.**
  - Branch `claude/c16-s4-integration` merges #98, #99 and #100 (draft PR #101). CI is green on Linux and Windows.
  - The one semantic conflict is fixed: offline-kit media now carry the DELTA bundles.
- **MKR-1 build.**
  - `R16-real-full-f8a46dfa-20261205-d4b30c9c`, built from the pinned HF revision `f8a46dfa`.
  - All 4,314 selected documents are accounted for: 4,302 served, and 12 truncated preserved originals excluded.
  - An independent clean rebuild is byte-identical.
- **Commissioning.** 124/124 on an isolated development install.
- **Performance.** Load tests at 1/10/25 users, 0 errors. The disk engine meets ADR-0007's search target at full corpus.
- **DELTA at scale.** Byte-identical to a FULL import except provenance; 5/5 refusals.
- **Operations at scale.** Switch, backup, restore, rollback: 376/376.
- **P1 defect fixed (MKR1-ACT-01).** The live switch fenced its own writer at full scale; fixed with a writer keep-alive. **Independent review required.**
- **Package.** `docs/architecture/c16/CYCLE16_COMPLETION_REPORT.md`, `CYCLE16_COMPLETION.json` and `CYCLE16_CORRECTIVE_ACTION_REGISTER.md`.
- **Not done.** Independent acceptance, legal approval, target-host commissioning and merging are all outstanding. No HF writes. Every FG gate stays OPEN.
- **Next.**
  - Independent reviews: #97, OG-6, MKR1-ACT-01.
  - Owner decisions: re-acquire the 12 truncated originals; the disk-engine default; designate the target host.
  - Then the controlled offline commissioning milestone, and the Codex handover (plan prepared, not started).

## 2026-11-27 — C16 Tranche B Stage 2, B02: build pipeline skeleton

- `python -m mimamsa_kbuild build --spec <spec>` (app/kbuild): stages S0-S9 with chained stage manifests, the
  contract resume rule, deterministic output (two builds byte-identical) and a shared-host budget applied through a
  Windows job object (half the CPUs and memory at most, below-normal CPU and low I/O priority).
- Builds a development-signed, explicitly degraded (lexical-only) MKR-1 release from the contract fixtures and the SYN
  site; it validates under the contract rules. Fixture level only; no FG gate closed.
- Finding for B04: the text store's source digest covers the bundle's own SHA256SUMS digest, so a prebuilt text
  store can never match the site; it is accounted SITE_BUILDS_CHEAP until B04 changes the digest.
- Next (Stage 3): HF fetch, real canonical layout, S3 re-derivation, B01/B03/B04/B06 integration, vectors, deltas.
## 2026-11-22 — Filter bug fixed; all removed judgments re-checked

- Bug: the keyword "Armed Forces Tribunal" matched only in all-lowercase or all-capitals, not the
  usual title case. Found while checking why Allahabad was thin. Fixed in `pipeline/judgments.py`
  with a test.
- Re-check (`scripts/recheck_removed.py`): all 121,027 removed judgments downloaded again from the
  open-data buckets and filtered again. Recovered 846. Judgments now: 2,871 relevant, 1,341
  borderline, 47 not checked (38 poor scans, 9 damaged PDFs), 120,185 removed.
  Corpus 4,327 documents, 2,755 relations, 0 validation errors. Both stores current (4,039 raw files).
- The text of removed judgments is kept in `state/rejected_text/` (local only, never pushed) so that
  a change to the keywords can be tested without downloading again.
- Why Allahabad is thin (309 kept of 30,658 pre-selected): bucket coverage starts in 2018; most
  files are one-page orders that use none of the brief's ten keywords; 92% were pre-selected only
  on "Union of India".
- OPEN (owner to decide): widen the keyword list. Counted on the removed text: 2,234 removed
  judgments have 2+ wider military terms or 3+ mentions (Delhi 1,150, Allahabad 320, P&H 296,
  J&K 249, SC 219); 6,067 have at least one. Paramilitary-only matches (CRPF, BSF...) excluded.

## 2026-11-22 — OCR of the scanned judgments

- 944 scanned judgments (4,705 pages) read with Tesseract, English only, 300 dpi, then run through the
  military filter: 11 kept (5 relevant, 6 borderline), 895 removed as not military.
- 38 scans (28 Delhi, 10 Punjab and Haryana) were read with mean confidence below 70. A "no keyword"
  result on such text is not trusted: they are kept as `not_checked` for a person to look at, and are
  listed in `reports/ocr_review.md`. Rule added in `pipeline/judgments.py` (`OCR_TRUST`).
- 9 Delhi files are damaged PDFs that cannot be opened; kept as `not_checked`.
- Judgment totals now: 2,331 relevant, 1,035 borderline, 47 not checked, 121,027 removed.
  Corpus 3,481 documents, 0 validation errors. Both stores current (3,197 raw files).
- `python -m pipeline ocr --langs eng` (new option); run script `scripts/ocr_judgments.sh`.
  The statute OCR review list is `reports/ocr_review_statutes.md`.

## 2026-11-21 — Judgment collection from the open-data buckets finished

Supreme Court (1950-2026) and four High Courts (Delhi, Jammu and Kashmir, Punjab and Haryana,
Allahabad; every year the bucket has an index for). 124,446 pre-selected judgments downloaded and
checked with the brief's keywords; only armed-forces judgments are kept.

| Court | relevant | borderline | removed | scans awaiting OCR |
| --- | --- | --- | --- | --- |
| Supreme Court | 240 | 110 | 3,566 | 2 |
| Delhi | 1,198 | 480 | 36,993 | 64 |
| Jammu and Kashmir | 199 | 70 | 5,062 | 53 |
| Punjab and Haryana | 635 | 290 | 44,020 | 834 |
| Allahabad | 54 | 79 | 30,497 | 0 |
| Total | 2,326 | 1,029 | 120,138 | 953 |

- Corpus: 4,376 documents, 2,998 sections, 2,596 relations (1,535 `cites` edges from judgments), 0
  validation errors. Both stores current (4,086 raw files; `raw-data` 2.29 GB of 10 GB).
- 161 downloads failed (missing from the bucket, or not valid PDFs); logged in the crawl state.
- Fixes during the run: extraction saves each record at once (an interrupted run resumes);
  `push_hf.py` uses the fixed dataset name (the account lookup is rate-limited); per-run removal log
  and relevance reports are kept in the data stores, not on `main`.
- Known reporting error: the per-year progress line in `collect.log` often says "downloaded 0".

Next / open
- OCR for the 953 scans, then the relevance check on them (they are neither kept nor removed yet).
- Second look at the 1,029 borderline judgments (single keyword, 1-2 mentions).
- Allahabad: only 133 kept of 30,630; check whether the party-name pre-selection suits this court
  and whether the Lucknow bench sits in a separate bucket folder (not verified).
- AFT judgments: still blocked from this container; waiting for the owner's request log.

## 2026-11-21 — Hugging Face is the central data repository

Decision (owner): the private Hugging Face dataset `hariomahlawat/mimamsa-corpus` holds ALL corpus
data for the application; the GitHub `raw-data` branch is a second copy (raw files capped at 10 GB).
- `scripts/push_hf.py` uploads every raw source folder, meta, sections, text, correspondence,
  relations, manifests and now `schema/`. The statute files that were on GitHub (India Code, official
  copies, 88 raw files), sections and correspondence tables were uploaded today; metadata, text and
  judgments follow at the collection run's next checkpoint.
- Cross-links: `README.md` (main), the dataset card, and `README_RAW_DATA.md` on `raw-data` (added at
  the next checkpoint by `scripts/push_data.py`).
- Collection run: High Courts expanded (Delhi all years, J&K, Punjab & Haryana, Allahabad), parallel
  download for the open-data buckets only, checkpoint to both stores after each court.

## 2026-11-21 — Supreme Court and High Court judgments from the open-data buckets (downloads in progress)

Decision (owner): collect SC and HC judgments from the AWS Open Data buckets; keep ONLY judgments
about the armed forces, not civil or other unrelated ones.

Collector (`crawler/opendata.py`; sources `sci` and `hc` in sources.yaml)
- Reads the buckets' yearly metadata indexes. The indexes have no judgment text, so cases are
  pre-selected by party names (`party_terms`: Union of India, defence bodies, service ranks), and only
  those PDFs are queued. Slices: `discover --source sci --only 2013`, `--source hc --only delhi:2023`.
- Supreme Court, all years 1950-2026: 43,594 index entries, 4,302 pre-selected and queued.
- Delhi High Court, 2023 only: 8,465 index entries, 1,203 pre-selected and queued. Other years and
  courts (Punjab & Haryana, Allahabad, J&K are configured) are not started.
- These buckets may be fetched faster than government sites (0.3 s between requests; flag
  `open_data_bucket`). The 2-second floor still applies to every government host.
- The index column `pdf_exists` is unreliable ("False" on every Delhi 2023 row) and is ignored.

Pipeline
- `pipeline/judgments.py`: a metadata record per judgment from its index row (parties, judges,
  neutral and reported citations, decision date, outcome); stage `relevance` (part of `all`) runs the
  brief's keywords on the text: relevant (2+ keywords or 3+ hits), borderline (1-2 hits of one keyword),
  rejected (none).
- REJECTED judgments are removed from the corpus (metadata, text, raw file). One line each stays in
  `data/excluded_judgments.jsonl` and `reports/relevance.csv`. To re-check after changing the keywords:
  delete that file's entries and re-queue the addresses.
- For kept judgments: `statutes_cited` ("section 69 of the Army Act") and `cites` relations to the
  section records in the corpus.
- Text extraction is now incremental (already-extracted files are skipped).
- 122 tests passing.

First results (Delhi HC 2023, 355 of 1,203 downloaded when checked): 4 relevant, 7 borderline,
344 removed. Download of the rest and of the Supreme Court set was still running when this was written.

AFT, first live try from the owner's PC (Chandigarh): stopped at robots.txt after one request
("disallowed by robots.txt"). Not yet known whether the file forbids the path or could not be read.

## 2026-11-21 — AFT module built (not run live); secondary sources for judgments checked

AFT module (`crawler/aft.py`, `python -m crawler discover --source aft --only <bench>`)
- NOT run against the live sites: they reset connections from the cloud container. Built from, and
  tested on, excerpts of listing pages saved from the live sites in 2023 (MIT-licensed repository
  github.com/L-Bellingcat/army-tribunals; excerpts in tests/fixtures/aft/). The sites may have changed.
- Two listing styles: `joodb` (Principal Bench, Chandigarh on aftdelhi.nic.in: labelled rows + ViewPDF
  link; asks for all results with limit=0 and pages on if the site returns fewer than its own
  "Results a - b of c") and `table` (Kolkata, Lucknow, Jabalpur: tables of PDF links; Kolkata's
  page:N links are followed).
- Configured with listing addresses: Principal Bench, Chandigarh, Kolkata. Layout known but listing
  address missing: Lucknow, Jabalpur. Nothing known: Guwahati, Chennai, Kochi, Mumbai, Jaipur, Srinagar.
- Reads listing pages only; queues each PDF link with the row's fields (case number, court, year,
  month, members). Heavy source: live runs only 20:00-08:00 IST. `aft` stays disabled in sources.yaml.
- In 2023 Chandigarh listed 8,685 judgments on one page. Kolkata's site needed certificate checks
  switched off in that project's scraper; this crawler will not do that.
- 116 tests passing.

Secondary sources for Supreme Court and High Court judgments (checked, nothing collected)
- AWS Open Data, bucket `indian-supreme-court-judgments`: reachable from the container. Taken from the
  Supreme Court's own e-SCR portal; CC-BY-4.0; per-year metadata + PDFs. The 2013 index has 854
  reported judgments, including Dharamvir Singh v. Union of India (2013 INSC 408, decided 02-07-2013).
  The index has no judgment text, so keyword filtering needs the PDFs.
- AWS Open Data, bucket `indian-high-court-judgments`: reachable. From the eCourts judgments portal;
  25 High Courts, about 17.8 million judgments, about 1.25 TiB; CC-BY-4.0.
- No bulk dataset of AFT judgments was found. Indian Kanoon, Casemine and vLex carry AFT judgments
  but are commercial or restricted, which the brief excludes.
- DECISION NEEDED: the brief says official sites only. These two buckets are a third party's copy
  of official court data, not the courts' own sites.

## 2026-11-21 — Better CrPC text and the correspondence tables

Corpus now: 68 documents, 2,998 section records, 1,061 relations, 1,194 correspondence rows; all validate.

Sources tried
- Legislative Department (lddashboard.legislative.gov.in): connection reset from the cloud container.
- BPR&D (bprd.nic.in): its TLS certificate has expired; not bypassed.
- NCRB (cytrain.ncrb.gov.in): connection reset.
- Reachable official copies used instead (new source `official_copies`, hand-listed documents only):
  CRPF site (Ministry of Home Affairs) for the CrPC; Kerala Prisons for the three BPR&D tables.
  The three unreachable sites are on the allow-list for a run from a machine in India.

CrPC
- `act-crpc-1973-consolidated`: consolidated text, 226 pages, amendment footnotes. Latest amending Act
  mentioned is of 2014, so it is NOT the text as it stood at repeal in 2024.
- `act-crpc-1973` sections are now cut from that copy: 532 of 532 in its table, 224 amendment notes,
  37 chapters. Each section names the copy in `text_source_doc_id`.
- Splitter improvements made for this file: type sizes judged per page; footnote blocks set in body
  size recognised by wording; a non-bold section start accepted when it is exactly the next one in
  the table. IPC stays 574/574 (457 notes), Evidence Act 185/185 (145 notes).
- Known residue: 6 footnote lines across the three codes are still inside section text.

Correspondence tables (`python -m pipeline correspondence`, part of `all`)
- BPR&D "Correspondence Table and Comparison Summary" PDFs: BNSS<->CrPC 487 rows, BNS<->IPC 525,
  BSA<->Evidence Act 182. Output `data/correspondence/<key>.jsonl` (schema/correspondence.schema.json):
  cells as printed, section numbers read from them, the table's summary of the change.
- Cross-check: every new-code and old-code section the tables name exists in the corpus section
  records, except CrPC "105I". 24 rows have no readable old section (see the report).
- Rows are `extracted`; a person should verify before the app relies on a mapping.

Curated fields
- Documents listed by hand in sources.yaml carry provenance "llm" for the fields written there
  (title, authority) until a person confirms them.

## 2026-11-21 — OCR, the three repealed codes, and sections cut from PDFs

Corpus now: 64 documents, 2,466 section records, 738 relations; 100% validate. 84 raw files.

OCR (`python -m pipeline ocr`; Tesseract 5.3.4 installed in the cloud container, hin+eng)
- 4 documents, 526 pages: the Hindi texts of BNS (145 pp, mean confidence 92.7), BNSS (319 pp, 90.8),
  BSA (61 pp, 91.6) and the bilingual AFT Guwahati notification (1 p, 86.2). No page fell below the
  review threshold of 70, so `reports/ocr_review.md` lists none.
- Two passes per page: Hindi-first reads Hindi words best but drops the digit 1 ("2010" -> "200");
  English-first reads numbers correctly. Number-bearing words are taken from the English-first pass.
  Residual errors remain (seen: "31st" read as "318"). OCR text is for search, not for quoting.
- Resumable: pages are cached in data/ocr/ (not in git).

IPC 1860, CrPC 1973, Evidence Act 1872: found on India Code in its "Repeal Acts" collection
- One PDF each, no section records at the source. Record titles read "... (Rep., Act 45/46/47 of 2023)".
- Recorded as `repealed`; `repeals` edges BNS->IPC, BNSS->CrPC, BSA->Evidence Act built from those
  titles (confidence `extracted`; need human verification).
- No enactment dates on these records (year only), so issue_date is null.

Sections cut from PDFs (`python -m pipeline split`, part of `all`)
- For Acts without section records at the source. Each section start must match the Act's own table of
  sections, in order; nothing is written below 98% coverage.
- IPC: 574 of 574 sections, 422 amendment notes, 23 chapters. Evidence Act: 185 of 185, 81 notes.
  Chapters ARE recorded for these (taken from the PDF).
- CrPC: NOT split. The file is a scan of the original 1974 print with a poor text layer (e.g.
  "Cfilef Judicial Ma2is•trate"), no amendments shown (no "Ins. by" notes; s.41A absent), and it fails
  the layout check. It is in the corpus as a whole document only. Needs a better source text.
- Found while checking: 18 places where the Act's table of sections and its body print a heading
  differently (source typos such as "miscarraige"), and IPC s.17 printed without its full stop.
  Listed in `reports/phase2_report.md`; kept as printed.
- A few sections have no separate heading where the source prints none in the usual form
  (IPC 216B; Evidence Act 4, 86).

## 2026-11-21 — Phase 2 pipeline built and run on the India Code files (awaiting review)

Commands: `python -m pipeline records | extract | validate | report | all` (each re-runnable alone).
Full results: `reports/phase2_report.md`.

Results on the real data
- 61 document records, 1,707 section records, 232 relations; 100% validate against the schemas
  (now v0.2.0; see below). `data/manifest.csv` written.
- Sections come from India Code's own section records (text + footnotes), not from cutting up PDFs.
  Section status: 9 omitted/repealed, ~130 amended, the rest in force. 191 amendment notes read by
  rules; each becomes an `amended_by` edge with the note as evidence (none resolved to a document yet).
- Brief's known cases: Army Act ss.75, 76, 127 are `omitted` with the 1992 Act as the reason.
- Text: 55 documents extracted cleanly, 2 flagged suspect (very short), 4 need OCR (the second files of
  BNS/BNSS/BSA, which are scans, and one AFT notification). No text is kept for those four.
- The "IndiaCode" download watermark is removed by dropping slanted text (41,670 characters dropped).
- Dates the source prints wrongly or with 2-digit years (e.g. "6-9-192", "16-12-74") are kept as
  printed in `effective_date_raw` and NOT turned into dates.

Needs a human look
- "Regulations for the Air Force (Reprinted Edition 2000)" is printed "For Official Use Only" on its
  first page, although India Code publishes it openly. Recorded in `access_marking`; decide whether
  it belongs in the corpus.
- All non-`cites` relations are `extracted`, not `human_verified`.

Schema v0.2.0 (changes from 0.1.0)
- document: new doc_types `schedule` and `executive_order`; new fields `language`, `parent_doc_id`,
  `original_filename`, `source_record`, `text_path`, `text_quality`, `needs_ocr`, `pages_without_text`.
- section: `notes`, `source_record`; amendment entries gain `origin` and `effective_date_raw`,
  and `by_ref_raw` may be null.

Not done
- OCR stage (4 documents waiting; Tesseract is a system package, not installed; Prism reuse is still
  an open question).
- Golden-set coverage report: the golden test set has not been given to the pipeline.
- Chapters on sections (the source records carry none).
- `supersedes` edges BNS->IPC etc.: the repealed central codes are not in the corpus.

## 2026-11-21 20:06 IST — Supreme Court first check: judgment search needs a CAPTCHA (stopped)

- www.sci.gov.in: robots.txt served (only /wp-admin/ disallowed) and obeyed; home page loads (200).
- https://www.sci.gov.in/judgements-case-no/ loads, but its search form carries a CAPTCHA image
  (the same form family covers Case Number, Diary No, Judge, Judgment Date, Free Text and
  Neutral Citation tabs; only the Case Number tab was opened). Per the brief: no CAPTCHA bypassing,
  stop and report. 4 requests in total, no documents downloaded. `sci` stays disabled.
- Options to decide: another official route for Supreme Court judgments that needs no CAPTCHA
  (to be identified and checked), or a hand-made list of judgment PDF addresses fed to the crawler.

## 2026-11-21 — India Code download run (approved): all 75 queued files fetched

- Run 20261121T143022Z-0c8b86: 76 requests, 74 new files, 1 duplicate (same bytes under two
  addresses, kept once with an alias), 0 failed, 0 skipped. 240 MB in this run.
- India Code total now: 82 documents queued and fetched, 81 files on disk, 246 MB, for 8 Acts:
  Army, Air Force, Navy, AFT, Army & Air Force (Disposal of Private Property), BNS, BNSS, BSA.
  Per Act: English text (tagged with the doc_id), a second file (Hindi, by file name), every
  linked rule / regulation / schedule / notification / order / amendment-Act file, and the JSON pages
  of section records.
- 57 PDFs differ from the MD5 in the site's listing (expected: download watermark).
- Largest files: BNSS second file 76.5 MB, AFT Procedure Rules 2008 46.8 MB, BNS second file 41 MB.
  The second files of BNS/BNSS/BSA do not follow the a…/h… naming, so their language is unconfirmed.
- Raw files are NOT in git and live only in this cloud container (data/raw/indiacode/). The crawl
  state (state/crawl.sqlite) is also local. Re-running `discover` + `fetch` on another machine
  reproduces them.

## 2026-11-21 — India Code works end to end against the live site (Phase 1 step 3 done for real)

What was found
- India Code MOVED: www.indiacode.nic.in only shows a migration notice; the site is now
  https://indiacode.gov.in, a DSpace 9 application built in the browser from a public REST API at
  /server/api. That is why robots.txt and the guessed search page hung on the old address.
- robots.txt on the new site answers HTTP 500 (generic error page). The India Code exception was
  extended to cover that (`robots_5xx: allow`, India Code only, reason in sources.yaml).
- The API gives structured records: one ACT record with its PDFs, one SECTION record per section
  (text + amendment footnotes), and RULE / REGULATION / SCHEDULE / NOTIFICATION records, all linked by
  `dc.identifier.act_id`.

What was built
- `crawler/indiacode.py` rewritten for the API (search -> Act record -> files -> all linked records).
  Old page-scraping code and the synthetic HTML fixtures are gone; tests now replay REAL recorded API
  answers (`tests/fixtures/indiacode_api/`). 74 tests passing.
- Pages of linked records are saved as raw documents (they hold the section text).
- State copies of central Acts share the title: the CENTRAL copy is chosen; otherwise unresolved.

Army Act 1950: downloaded (7 files, 6.3 MB, in data/raw/indiacode/, not in git)
- Act text a1950-46.pdf (51 pages, "as on the 21st July, 2025"), Hindi H195046.pdf, Army Rules 1954,
  the Schedule, and 3 JSON pages holding all 198 section records.
- Checked: ss.75, 76 and 127 are marked "Omitted by the Army (Amendment) Act, 1992 (37 of 1992)".
  Note the source itself has a typo in the date on ss.75-76 ("w.e.f. 6-9-192").
- The site stamps an "India Code" watermark on PDFs at download, so the bytes differ from the MD5 in
  its own listing (counted, not treated as damage). The watermark letters show up in extracted
  text; text extraction must strip them, or use the section records / the site's TEXT files instead.

Discovery for all India Code targets (listings only, nothing else downloaded yet; 75 files queued)
- Resolved: Army Act, Air Force Act, Navy Act, AFT Act (13 rules, 16 notifications, 3 amendment
  Acts, 1 order), Army & Air Force (Disposal of Private Property) Act, BNS, BNSS, BSA.
- NOT resolved: IPC 1860, CrPC 1973, Evidence Act 1872. India Code now lists only STATE copies of
  these (Chhattisgarh, Rajasthan, ...); no CENTRAL copy was found by title. Needs a decision:
  another source for the repealed central texts, or pick a state copy knowingly.
- NOT found: Regulations for the Army 1987 (no record on India Code).
- Gap: the Air Force Rules 1969 record exists but has no file attached.

Next
- Review, then run `fetch` for the remaining 75 queued India Code files (Phase 2).
- Phase 2 pipeline: metadata records + section records from the saved JSON (no PDF parsing needed
  for section splitting), validated against the schemas.

## 2026-11-21 — First live checks (from the cloud container, US address)

Setup
- Contact email set in `defaults.user_agent`. New `probe` command: reads robots.txt and a few listing
  pages through the polite client, lists links, downloads no documents.

Results
- mod.gov.in: BLOCKED. robots.txt and the home page both answered HTTP 403 to the crawler's
  User-Agent (2 requests, then stopped). An earlier plain reachability check with a different
  User-Agent got 200 for robots.txt, so the block may be on the User-Agent wording or on the address.
  Not retried. Needs a decision.
  Follow-up the same day: User-Agent reworded without "Bot"/"crawler" (now `Mimamsa-Corpus/0.1 (...)`),
  retried once: still 403 ("Access Denied" page from the site's Akamai front end), from both httpx and
  curl. The earlier check string `Mimamsa-corpus-setup/0.1 (reachability check)` still gets 200 from the
  same address, so the filter reacts to something in the User-Agent text (untested which part; the
  contact email is the main difference). Stopped there; MoD stays blocked pending a decision.
  DECISION (2026-11-21): skip MoD for now. `sources.mod.enabled: false`. Army Rules 1954, Air Force
  Rules 1969 and AFT (Procedure) Rules 2008 are to come from India Code's subordinate-legislation
  listings; `expect_subordinate` on those targets makes discovery warn if one is not listed.
  Still without a source: Regulations for the Army 1987 (India Code search first) and any MoD-only manuals.
- From the user's PC in India (same day): mod.gov.in AND indiacode.nic.in both answer 403 to robots.txt
  and the first page. So the block follows the identification string, not the address.
  Change: contact email moved from User-Agent to the HTTP `From` header (`defaults.contact_email`);
  User-Agent stays descriptive, no browser impersonation. Awaiting one retest from the PC.
  If still 403: stop; options are asking NIC how automated access should be done, or manual
  browser downloads fed in as `manual_upload`.
- Retest from the PC with the `From` header: no more 403 on either site, so the email in the
  User-Agent was the trigger.
  - indiacode.nic.in: robots.txt never answers (times out in the crawler and in a desktop browser).
    DECISION: per-source exception `robots_unreachable: allow` for indiacode only, reason recorded in
    sources.yaml. Awaiting retest of `discover`.
  - mod.gov.in: home page now 200, but 8277 bytes with no links and no title: either a JavaScript-only
    page or a bot-check page. Unknown until the recorded file is looked at. MoD stays disabled.
- archive.org: OK. robots.txt allows the search API. Title searches found the Indian Army Act 1911,
  the Manual of Indian Military Law (1911 and 1937) and British Manual of Military Law scans;
  identifiers recorded under `sources.archive.candidates` (unreviewed).
- sci.gov.in: not run; heavy source, only allowed 20:00-08:00 IST.
- Not reachable from this container: aftdelhi.nic.in (connection reset), egazette.gov.in (certificate
  cannot be verified), indiacode.nic.in (home page loads, robots.txt hangs, so the crawler refuses).

## 2026-11-21 — Phase 1, step 3 (built against SYNTHETIC pages; NOT verified on the live site)

Done
- `crawler/http.py`: PoliteClient, the only HTTP path. Allow-list on every hop (redirects included),
  robots.txt (unreachable robots = disallow; Crawl-delay honoured), per-host delay, size cap, audit of
  every request, stop on 401/403/login redirects, refuses live requests while the contact email is the
  placeholder. Replay mode (`--replay DIR`) serves saved pages; `--record DIR` saves live pages.
- `crawler/indiacode.py`: search -> Act page -> queue Act PDF + subordinate legislation PDFs.
  Resolves a target only on exactly one exact title match; otherwise reports candidates.
- `crawler/fetch.py` + `fetch --yes-download`: downloads queued documents to
  `data/raw/<source>/<yyyy>/<sha256>.<ext>`; duplicates become aliases; non-PDF answers for PDF links fail.
- CLI: `discover`, `fetch`; replay runs use separate state (`state/replay.sqlite`, `state/replay_data/`).
- Crawl-state schema v2 (`urls.meta`: listing title, category, printed date, parent doc).
- 65 tests passing.

Unverified (needs the live site or real saved pages)
- India Code page layout, link shapes (`/handle/`, `/bitstream/`, `ViewFileUploaded`) and the
  `search_url_template` come from memory. `tests/fixtures/indiacode/` is hand-written, with invented
  handles, dates and robots rules.
- First real check: `python -m crawler discover --source indiacode --only act-army-1950 --record <dir>`
  (listing pages only, 3 requests), then review the output before any `fetch`.

Open points
- Subordinate documents have no doc_id or year at download time (stored under `/0000/`); the metadata
  stage assigns them.
- Section pages (`show-data` links) are counted but not queued; decide in Phase 2 whether section
  splitting uses them or the PDF.
- Listing pages are not saved to data/raw (only their hash is kept).

## 2026-11-21 — Phase 1, step 2 (approved)

Done
- `crawler/state.py`: SQLite crawl state (`state/crawl.sqlite`, WAL, schema v1): URL queue with
  queued/fetched/failed/skipped, attempts + exponential backoff with jitter (give up after max_retries),
  ETag/Last-Modified, sha256 file registry with duplicate-URL aliases, runs table, request audit table.
  Every change commits immediately, so a killed crawler resumes where it stopped.
- `crawler/audit.py`: console + rotating `state/logs/crawl.log`; every request goes to
  `state/logs/requests-YYYYMMDD.jsonl` and the `requests` table.
- `crawler/config.py`: loads and checks sources.yaml (politeness floor, robots on, no off-site links,
  exact-host allow-list, blocked hosts, doc_id format, quiet hours in IST for heavy sources).
- `crawler/plan.py` + `python -m crawler dry-run`: per-source plan from config + crawl state, written to
  `reports/dry_run_<run_id>.{md,json}`. Makes no network requests (tested). Commands: `config-check`,
  `init-db`, `status`, `dry-run [--source S] [--all] [--json]`.
- 40 tests passing.

Notes
- Targets show "discover: needs source module" until step 3 adds the India Code module, which
  will plug in via `plan.register_planner("indiacode")`.
- The polite HTTP client (robots.txt, per-host rate limit, retries, User-Agent guard) is built in step 3
  with its first user, the India Code fetcher.

## 2026-11-21 — Phase 1, step 1 (approved)

Done
- Project skeleton per CLAUDE.md layout; CLAUDE.md = brief exported from the Claude Docs doc.
- `schema/document.schema.json`, `section.schema.json`, `relation.schema.json` (JSON Schema 2020-12, v0.1.0).
- `pipeline/schemas.py` loader + `tests/test_schemas.py` (18 tests passing).
- `config/sources.yaml` with Phase 2 seeds (India Code, MoD) enabled; later phases stubbed and disabled.
- `.venv` + pinned `requirements.txt` (from `requirements.in`).

Not done / blocked
- Seed hosts (indiacode.nic.in, mod.gov.in, aftdelhi.nic.in, sci.gov.in, egazette.gov.in, archive.org,
  delhihighcourt.nic.in) are blocked by this cloud environment's network policy (proxy 403).
  Nothing in sources.yaml has been checked against the live sites; entries are marked `verify: true`.
- User-Agent contact email is a placeholder; crawler will refuse to start until it is set.

Next (after approval)
- Step 3: India Code fetcher for the Army Act 1950 only, dry run.
