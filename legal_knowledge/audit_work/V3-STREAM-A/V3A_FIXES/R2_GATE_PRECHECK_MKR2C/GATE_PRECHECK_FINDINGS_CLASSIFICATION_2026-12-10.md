# Stage 1 step 2b: classification of the MIML release-gate findings on the mkr2c release tree (2026-12-10)

Requested by the Stream A coordinator after the pre-check failed (115 findings). Work by the V3-C4 session (an agent):
read-only, store used only through `miml_index_pin.verify`, nothing changed in the gate, pins, threshold or public set.
This record holds paths, counts, classes and hashes only: no Manual wording, no fingerprint values, no key.

`<RELEASE>` is the mkr2c corrected-r3 release tree (`B-20261208-mkr2c-78d21136/S7/release`); `<GATE_REPORT>` the local pre-check
output. Pins in force: disclosure_index manifest `aed37d25…`, fingerprints manifest `940eb092…` (R2-B3/C3); public inventory
7,349 items.

## 1. Result

| Class | Findings | Of which 40+ word passages | Documents / records |
| --- | --- | --- | --- |
| **(a) public-source overlap** | **114** | 5 | 30 corpus documents + 4 lines of one research artefact |
| **(b) Manual-derived residue in a corpus artefact** | **0** | 0 | – |
| **(c) undetermined** | **1** | 0 | 1 line of the research artefact |

Per-finding table: `FINDINGS_CLASSIFIED_mkr2c_2026-12-10.csv` (unit, line, check, document, source host, class, subclass, basis).

Subclasses of (a), each with why the public set does not subtract it:

| Subclass | Findings | Documents | Public source | Why not subtracted |
| --- | --- | --- | --- | --- |
| A1 official source acquired after the inventory | 78 (73 shingle, 5 passage) | 20: AFT Guwahati orders/judgments ×9 (`aftrbghy.nic.in`), e-Gazette notifications ×10 (`c13-g1-*`, `c13-g2-acq03-*`), High Court judgment ×1 (`c13-g5-exc-1183`, HC open-data mirror) | the document itself: official text with a crawler record on an allow-listed host, not restricted, no access marking | the public set's held-corpus rows are pinned to corpus revision `f8a46dfa`; these documents came later (the release's records are at `2a9eeef4`) and have no inventory row. 1,156 named release texts have no row (AFT 682, HC 384, C13 60, notifications 24, Acts 4, SC 2) |
| A2 official copy whose C5 provenance is not yet effective | 33 | 10: Army Rules amendment notifications 1961–1989 ×9 (archive.org Gazette facsimiles) and the Army (Amendment) Act 1992 (No. 37) India Code scan; plus research-artefact line 327 | the same documents | same bytes as C5 copies registered `PROVENANCE_UNDOCUMENTED_COPY`; the public set excludes that class by rule (`miml_index_pin` `C5_PROVENANCE_UNDOCUMENTED*`). Recovery is proposed (C5 recovery r2; C6-01 v1 addendum, owner intent recorded) but not ledger-effective (AUTH-LEDGER v0) |
| A3 verified quotation, wording variant | 3 | research artefact lines 232, 309, 329 | held judgments already in the public set (C4 r3 R1) | the artefact's wording differs from the held copy inside the 12-word window, so no exact-shingle subtraction can remove it |

The research artefact `research/a4_provision_versions.jsonl` is written by `app/b1/build/build_sample.py` from
`C13-A4-STATUTORY/records/PROVISION_VERSIONS_C13.jsonl`. The same records (lines 232, 309, 327, 329, 332, 351, all in the
`change_summary` field, instruments AR-009/011/023/025/029/031) are the C4 r3 register row (7 runs: 5 verified, 2 unresolved at
327 and 332). With the release's Gazette facsimiles, line 327 is now 97.2% token-aligned to S.R.O. 215/1965 (A2), and line 332 is
88.2% (15 of 17 tokens) to S.R.O. 332/1989, which stays **(c)** until a page-image check.

## 2. Evidence

- **Text-store rows.** All 18 `accelerators/text-store/text.sqlite` findings are chunks of the `texts` table. All 5,458 rows are
  byte-identical to their `text/<doc_id>.txt`, and each finding line maps to a flagged document (line semantics as the scanner's).
  The two text-store passages carry the same 9-gram hashes as `aft-guw-783` (151 words) and `c13-g2-acq03-018-b3` (40 words).
- **Residue really is in the original.** For all 30 flagged documents, the original PDF in `<RELEASE>/originals` re-hashes to the
  record's `source_copy.sha256`. Every 12-word residue run in the corpus text aligns 100% with the PDF's own text layer
  (PyMuPDF; 22 documents also match every fingerprint exactly with pdftotext). So the overlap is the official document's own
  wording: AFT orders quoting the Act or Manual-reproduced provisions, Gazette amendment notifications, a Bill reproducing Act
  sections, the Army Act as enacted, and so on.
- **Full residue beyond the gate cap.** The gate reports at most 5 shingle lines per unit. In the 30 texts there are 363
  shingle lines in 202 runs: A1 316 lines/173 runs, A2 47/29.
- **The 40+ word passages** are all in A1: `aft-guw-54` (57), `aft-guw-783` (151), `c13-g2-acq03-018-b3` (40), plus the two
  text-store copies.

## 3. The 5,060 unscanned PDFs

**They do not make the gate UNVERIFIED.** The gate returns exit 2 only for store, index, manifest, pin or coverage failures;
unscanned binaries are counted under `unscanned`. The manual file-hash check (`MANUAL_FILE_COPY`) runs on every unit, binary included.

What was checked, read-only:
- `<RELEASE>/originals` holds 5,152 PDFs. 92 decode as text and were scanned; 5,060 were not.
- All 5,152 are named by their sha256 and re-hash to it.
- Each is bound to a `documents.jsonl` record (source or alternate copy).
- Each bound document has a `text/` file that the gate scanned, as well as a byte copy in the text store.
- None is restricted or marked.

**Remaining gap:** a PDF's text layer is checked only through its derived text. Where pages used OCR, or have method `none`, the
two can differ. For the 30 flagged documents they agree (see §2). Scanning PDF text layers directly would close the gap (proposal P4).

## 4. Proposals (for owner/Codex decision; nothing applied)

- **P1 (A1, 78 findings).** Refresh the public comparison set's held-corpus rows to the release corpus revision.
  - Scope: release texts whose documents have a crawler record on an allow-listed host.
  - Exclusions: restricted-register filtering as now; `C5_PROVENANCE_UNDOCUMENTED*` excluded.
  - Then a B3-style controlled rebuild and new pins.
  - Evidence: §2 and the CSV (20 documents, every run aligned to its original).
  - Effect: the gate stops failing on official texts that quote or reproduce wording the Manual also prints. It does not admit
    any non-official wording.
- **P2 (A2, 33 findings).** These stay failing until either:
  - the C6-01 v1 addendum (9 facsimiles) and the C5 r2 recovery of the 1992 Act copy become ledger-effective. That needs a
    person's decision record, the review, the merge and BIND. Then add them as `C5_DOCUMENTED_*` rows; or
  - copies are acquired from e-Gazette or India Code with documented retrieval, and added as in C3.

  **For the owner:** these same undocumented-provenance copies are published in the release corpus to all users. That is a
  corpus eligibility matter, outside this classification.
- **P3 (A3, 3 findings).** No inventory change removes these. Proposed fix: have the C13-A4 producer stop quoting substituted
  rule text in `change_summary` and give the instrument locator instead, then rebuild the sample. This is a producer change for
  the C13-A4 owner.
- **P4 (gate coverage, optional).** Extend the release gate to scan PDF text layers, instead of only counting them as unscanned.
- **P5 (c, 1 finding).** Page-image check of the S.R.O. 332/1989 facsimile against research-artefact line 332.

## 5. Reproduction

Tools in `tools/` (read-only; arguments: repository root, `<RELEASE>`, `<GATE_REPORT>`, public TSV; store via
`MIMAMSA_MIML_STORE`, opened only through `miml_index_pin.verify`):

| Tool | What it does |
| --- | --- |
| `gate_findings_classify.py` | per-unit full counts and provenance |
| `gate_part3.py` | text-store rows against text files |
| `gate_part8.py` | text-store finding lines to documents |
| `gate_part6.py` | originals binding and residue in the PDF text layer |
| `gate_part7.py` | run alignment to the original |
| `gate_part2.py`, `gate_part4.py`, `gate_part5.py` | research-artefact records, instruments and alignment |

They print counts only.
