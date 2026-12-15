# R2-P4: direct PDF text-layer scanning in the MIML release gate

**Owner decision P4 (2026-12-10):** implement direct PDF text-layer disclosure scanning in the MIML release gate.

Branch `claude/v3-r2-p4-gate-pdf-scan`, base `cec3d57c` (`claude/v3-stage1-mkr2d`).

## 1. Spec (written before implementation)

Gap closed: on the mkr2c release tree the gate counted 5,060 binary PDFs as `unscanned`; a PDF's text layer was
checked only through its derived `text/<doc_id>.txt` (classification record, section 3).

S1. **Which units are PDFs.** A unit (a tree file, an archive member, or a file embedded in or attached to a PDF) is
a PDF when its name ends in `.pdf` (any case), its bytes start with `%PDF-` (after optional whitespace), or it is
binary (NUL in the first 8 KiB, the gate's existing test) and holds `%PDF-` in its first 1,024 bytes (the header
window readers accept). A *non-binary* unit with `%PDF-` later in its first 1,024 bytes is a *lenient candidate*:
its raw bytes are already scanned as text; its layer is extracted if MuPDF opens it, and if MuPDF cannot, that is
counted (`lenient_not_openable`), not a failure.

S2. **Extraction runtime.** PyMuPDF with MuPDF `(VersionBind, VersionFitz)` in `ACCEPTED_MUPDF`
= `{("1.26.6", "1.26.11")}` (same value as `app/kbuild/mimamsa_kbuild/pdf_completeness.py`; a test asserts
equality). Any other runtime, or no PyMuPDF, when the tree holds a PDF: every PDF is a failure
`RUNTIME_NOT_ACCEPTED` / `MUPDF_NOT_AVAILABLE` (gate UNVERIFIED). A tree without PDFs does not need the runtime.

S3. **What is extracted, per PDF.** Every page's text (`get_text("text")`, MediaBox clipping OFF so text placed
off-page is included, ligatures expanded, then NFKC; NUL removed); every annotation's content/title/subject;
every form field's value, label and choice values; document metadata, XMP metadata, outline titles and embedded
file descriptions; every embedded file (EmbeddedFiles name tree) and every file-attachment annotation, recursively
(an embedded PDF is extracted the same way; any other embedded file goes through the gate's existing archive /
SQLite / text expansion). Nesting deeper than 3 levels or an embedded file over 256 MiB is a failure.

S4. **Checks.** Exactly the gate's checks and thresholds, unchanged: leak-guard `scan_unit` (manual file hash,
structural layout, 12-word residue shingles: ANY match FAILS) and the 9-word index (`fail_at_words`, 40; shorter
runs are diagnostic). Text is scanned as three streams per PDF (page text in page order; annotation/form text;
metadata), each stream as ONE text so a shingle or run crossing a page break is not lost. Findings are mapped back
to unit ids: `<path>#p<N>` (page text), `<path>#p<N>!annot`, `<path>#meta`, `<path>!embedded[<i>]`,
`<path>#p<N>!attachment[<j>]`, with the line inside that unit. The raw-byte checks the gate ran before (file hash;
text checks on a PDF without NUL bytes) still run.

S5. **Failures (fail closed, no exemptions).** Recorded per unit with a reason code: `OPEN_FAILED`,
`ENCRYPTED_NEEDS_PASSWORD`, `REPAIRED_XREF`, `NO_PAGES`, `PAGE_LOAD_ERROR`, `PAGE_CONTENT_UNREADABLE`,
`EMBEDDED_EXTRACT_ERROR`, `EMBEDDED_TOO_LARGE`, `NESTING_TOO_DEEP`, `TIMEOUT`, `MEMORY_LIMIT`, `WORKER_CRASHED`,
`EXTRACT_ERROR`, `RUNTIME_NOT_ACCEPTED`, `MUPDF_NOT_AVAILABLE`, `RESOURCE_GUARD_UNAVAILABLE`. Any failure makes the
gate UNVERIFIED (exit 2) unless there is also a finding (then FAIL, exit 1: a definite disclosure outranks an
unverified one; both are reported). **Decision on "documented reasons":** none. Any reason list the gate could
accept would be an allow-list of documents or of failure kinds, which P4 rule 6 excludes; a PDF the gate cannot read
is not known to be clean. A PDF encrypted with an owner password only (opens with an empty user password) is NOT a
failure: every reader shows its text, and it is extracted and scanned (`encrypted_open_without_password` count).

S6. **Pages without a text layer.** A page whose extracted text is empty is counted (`no_text_layer_pages`, with
`no_text_layer_pages_with_images`, and `no_text_layer_files` for PDFs with no text on any page). Not a failure, not
OCRed (OCR out of scope).

S7. **Original vs derived.** Bundle records found in the tree (`derived_text.jsonl`: `source_copy_sha256` ->
`text_path`; `documents.jsonl`: `alternate_copy_sha256` -> `doc_id` -> that document's derived `text_path`; paths
relative to the folder holding `data/`) bind a PDF (by its sha256) to derived text files. For each bound PDF the
full sets of matching 12-word fingerprints are compared: counts of PDFs/fingerprints where a match is only in the PDF
layer, only in the derived text, and named derived files missing from the tree; unit refs only (paths/page ids), never
fingerprints or words. Every match on either side is already a finding.

S8. **Other binaries.** Unchanged (`unscanned` by extension); also listed as `binary_types`.

S9. **Resources.** Extraction runs in spawned worker processes (default 2), each job with a wall-clock limit
(default 300 s) and a sampled RSS limit (default 1,024 MiB; psutil, pinned); `workers x limit <= 3 GiB` so the
whole gate stays inside a 4 GiB job. A worker over a limit is killed and replaced; the unit is a failure.

S10. **No threshold change, no exemption, no allow-list.** The report holds paths, unit ids, counts, run lengths and
hashes only.

## 2. What changed

| File | Change |
|---|---|
| `tools/legal_audit/miml_release_gate.py` | PDF detection, MuPDF extraction in spawned workers (time and RSS limits), stream scanning with unit-id mapping, embedded-file recursion, original-vs-derived comparison, `pdf` and `binary_types` report sections, UNVERIFIED on any extraction failure; CLI flags `--pdf-workers`, `--pdf-timeout`, `--pdf-worker-mem-mib`, `--measure`. `GATE_VERSION` `miml-release-gate-2`. Text-unit checks unchanged. |
| `app/kbuild/mimamsa_kbuild/stages.py` | S8 refusal details also list PDF failures (`PDF_<reason>`, unit id). Two lines; S8 already calls `run_gate(tree)` with defaults. |
| `tests/test_miml_release_gate_pdf.py` (new) | 30 tests, synthetic store and synthetic PDFs generated in the test. |
| `app/kbuild/tests/test_r2p4_miml_gate_pdf.py` (new) | 2 tests: the S8 report covers the shipped synthetic originals; a planted / encrypted PDF in a copy of the release tree refuses. |

Implementation finding: PyMuPDF `get_text` drops text outside the page's MediaBox unless an infinite clip is given
(clearing `TEXT_MEDIABOX_CLIP` alone is not enough). The gate passes `clip=INFINITE_RECT()`; a planted off-page
canary (below and left of the page) is a test.

Thresholds, fingerprints, index, pins, the C13-A4 producer and the Codex oracles are untouched. No exemption or
allow-list exists. Existing tests are unchanged.

## 3. Coverage semantics for Codex's independent review

Exit 0 PASS, 1 FAIL, 2 UNVERIFIED. Store/index/pin problems keep their existing UNVERIFIED path (checked first).
When findings and PDF failures both exist the exit is 1 (FAIL) and both are reported.

| # | Case | Exit | Report | Test |
|---|---|---|---|---|
| 1 | Clean text-layer PDF | 0 | `pdf.extracted`; no `binary.pdf` in `unscanned` | `test_clean_pdf_passes_and_is_not_unscanned` |
| 2 | 12-word synthetic shingle on a page | 1 | `MANUAL_SHINGLE` at `<path>#p2:<line>` | `test_planted_shingle_in_text_layer_fails` |
| 3 | Shingle split across a page break | 1 | finding at the page where it starts | `test_shingle_across_a_page_break_fails` |
| 4 | Run of >= 40 index words | 1 | `MANUAL_PASSAGE_9GRAM` (and shingle) | `test_passage_of_40_words_trips_the_9gram_gate` |
| 5 | Text drawn outside the MediaBox | 1 | finding on that page | `test_text_outside_the_mediabox_fails` |
| 6 | Annotation text; form field value | 1 | `<path>#p1!annot` | `test_annotation_and_form_text_fail` |
| 7 | Embedded text file; embedded PDF; file-attachment annotation | 1 | `!embedded[0]`, `!embedded[0]#p1`, `#p1!attachment[0]` | `test_embedded_text_file_and_embedded_pdf_fail` |
| 8 | PDF inside a ZIP | 1 | `bundle.zip!x/a.pdf#p1` | `test_pdf_inside_a_zip_fails` |
| 9 | Owner-password-only encryption (opens without a password) | 1 if planted, else 0 | `encrypted_open_without_password` | `test_owner_password_only_pdf_is_extracted_and_fails` |
| 10 | PDF without a `.pdf` name (header sniffed) | by content | | `test_pdf_named_otherwise_is_still_a_pdf` |
| 11 | Finding in PDF layer, derived text clean | 1 | `discrepancy.only_in_pdf_layer` (pdfs, fingerprint count, unit refs) | `test_derived_text_missing_the_finding_fails_and_is_reported` |
| 12 | Finding in derived text (via alternate copy), PDF clean | 1 | `discrepancy.only_in_derived_text` | `test_finding_only_in_derived_text_of_an_alternate_copy_is_reported` |
| 13 | Both sides agree | 1 | no discrepancy | `test_agreeing_pdf_and_derived_text_report_no_discrepancy_but_fail` |
| 14 | Bound derived file missing from the tree | 0 (the PDF itself is scanned) | `discrepancy.derived_text_missing` | `test_missing_derived_file_is_reported` |
| 15 | Image-only page; blank page | 0 | `no_text_layer_pages`, `..._with_images`, `no_text_layer_files` | `test_image_only_page_passes_with_no_text_layer_count` |
| 16 | User-password encryption | 2 | `ENCRYPTED_NEEDS_PASSWORD` | `test_password_encrypted_pdf_is_unverified` |
| 17 | Garbage after header; truncated; `.pdf` that is not a PDF | 2 | `OPEN_FAILED` / `REPAIRED_XREF` / `NO_PAGES` | `test_corrupt_pdfs_are_unverified` |
| 18 | Runtime other than MuPDF 1.26.6/1.26.11, or none | 2 | `RUNTIME_NOT_ACCEPTED` / `MUPDF_NOT_AVAILABLE`; `pdf.runtime` | `test_wrong_runtime_is_unverified` |
| 19 | Per-file wall-clock exceeded | 2 | `TIMEOUT` | `test_timeout_is_unverified` |
| 20 | Worker RSS over the limit | 2 | `MEMORY_LIMIT` | `test_memory_limit_is_unverified` |
| 21 | PDF nesting deeper than 3 | 2 | `NESTING_TOO_DEEP` | `test_nesting_too_deep_is_unverified` |
| 22 | Finding plus an unreadable PDF | 1 | both listed | `test_finding_outranks_an_extraction_failure` |
| 23 | Text file with `%PDF-` inside its first 1 KiB (not at start, no NUL) | 0 if clean | `lenient_candidates`, `lenient_not_openable` (raw bytes scanned as text) | `test_text_file_mentioning_a_pdf_header_is_scanned_as_text_only` |
| 24 | Tree without PDFs, wrong runtime | 0 | `pdf.runtime` null | `test_no_pdf_tree_needs_no_runtime` |
| 25 | Non-PDF binaries | unchanged | `unscanned` and `binary_types` | `test_non_pdf_binaries_listed_by_type` |
| 26 | 1 vs 3 workers | identical report | | `test_parallel_workers_give_the_same_report` |
| 27 | CLI | 0 / 2 / 1 | `--measure` adds timings | `test_cli_exit_codes` |
| 28 | S8 build | refuses `BUILD_MIML_GATE_FAILED` / `BUILD_MIML_GATE_UNVERIFIED` with `PDF_<reason>` details | | `app/kbuild/tests/test_r2p4_miml_gate_pdf.py` |
| - | `PAGE_LOAD_ERROR`, `PAGE_CONTENT_UNREADABLE`, `ANNOTATION_EXTRACT_ERROR`, `EMBEDDED_EXTRACT_ERROR`, `EMBEDDED_TOO_LARGE`, `WORKER_CRASHED`, `UNREADABLE`, `EXTRACT_ERROR`, `RESOURCE_GUARD_UNAVAILABLE` | 2 | failure code | same path as 16-21; not separately planted |

## 4. Resources

Measured on synthetic fixtures (60 PDFs, 2,800 dense text pages of about 420 words, 6.7 MB; this workstation):

| Workers | Wall | Longest PDF job | Peak worker RSS | Gate process peak |
|---|---|---|---|---|
| 1 | 16.6 s | 1.6 s (500 pages) | 64 MiB | 94 MiB |
| 2 | 11.4 s | 2.9 s | 62 MiB | 94 MiB |
| 3 | 10.0 s | 2.8 s | 62 MiB | 95 MiB |

The gate process (single-threaded shingle and 9-gram hashing) is the bottleneck beyond 2 workers: about
250-280 text pages/s. Estimate for the mkr2c tree (5,152 PDFs, ~525 MB): at the MKR-1 ratio of about 19.7 pages
per PDF (4,302 PDFs, 84,769 pages) about 100,000 pages, so roughly 6-7 min of PDF scanning at fixture density, and
20-30 min allowing a 3-5x factor for real fonts and object structure (image-only pages add little scanning). Memory:
default 2 workers x 1,024 MiB limit plus the gate process (real-index footprint as before this change, plus one
PDF's text at a time), inside the 4 GiB job. Not run on the real tree (coordinator pre-check).

## 5. Assumptions (fail closed, reversible)

- A1. No documented-reason exemption for extraction failures (S5). Consequence: a real tree with any PDF MuPDF must
  repair, that is password-encrypted, or that times out makes the gate UNVERIFIED until the owner decides.
- A2. Owner-password-only encryption is not a failure (readable by every reader; it is scanned).
- A3. MuPDF warnings that do not raise, repair or lose a content stream are not failures; an unreadable content
  stream is `PAGE_CONTENT_UNREADABLE`.
- A4. Normalisation: ligatures expanded and NFKC; no de-hyphenation (a line-end hyphen splits a word in two, as in
  text units). Optional-content (hidden layer) text is whatever MuPDF's default extraction returns.
- A5. RSS is sampled every 0.2 s (psutil); a spike shorter than that can briefly exceed the limit.
- A6. Lenient candidates (S1) MuPDF cannot open are counted, not failures: their bytes were already scanned as text.
- A7. `ACCEPTED_MUPDF` is duplicated in the gate (tools/legal_audit does not import app/kbuild); a test pins equality.

## 6. Tests

- `tests/test_miml_release_gate_pdf.py`: 30 passed (resource-limit and parallel tests repeated 3x: all passed).
- Gate/disclosure suites (`test_miml_release_gate`, `_pdf`, `test_miml_disclosure_check`, `test_miml_leak_guard`,
  `test_miml_store`, `test_miml_builder_guard`, `test_miml_app_access_parity`, `test_legal_audit_c13_eval_leakguard`):
  117 passed, 2 skipped, 1 failed. The failure, `test_legal_audit_c13_eval_leakguard::test_decision_wording_corrected_and_hashed`,
  compares a committed decision file's hash with PROTOCOL_C13.md; neither file nor anything it imports is touched here, and it fails identically at base `cec3d57c` (pre-existing).
- kbuild: `test_r2p4_miml_gate_pdf.py` + `test_v3a05_miml_gate.py` 13 passed; `test_build_inputs.py`,
  `test_app_release.py`, `test_f2_truncation.py` 176 passed.
- CLI run as `python -I` with spawned workers: verified (exit 1 on a planted synthetic PDF).

## 7. Disclosure check on commit `e47cd637`

Configured private store, tools only (the store was never opened directly):
- `miml_disclosure_check.py check --rev e47cd637 --require-index`: PASS, exit 0; committed pin, index verified;
  4,503 text units; 0 failing; diagnostic only (159 files with short or sentence-length runs; none at 40 words).
- `miml_release_gate.py` (this branch, committed pin) over the 5 changed files: PASS, exit 0, 0 findings
  (12-word residue and 9-word index).

## 8. Left open

- PDFs stored as SQLite BLOB values are not extracted (`miml_surfaces` reads TEXT values only; outside P4's file
  scope). The mkr2c tree's PDFs are files.
- The real-tree run (failures by reason, no-text-layer pages, discrepancies) is the coordinator's pre-check.
