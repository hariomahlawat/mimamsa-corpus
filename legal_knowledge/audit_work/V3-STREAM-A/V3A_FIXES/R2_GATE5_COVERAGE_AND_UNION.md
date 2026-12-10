# R2 gate 5: required coverage (Codex C2) and the finding-level 9-gram union (Codex C3)

Branch `claude/v3-r2-gate5`, from `d7277a5d`. `GATE_VERSION` is now `miml-release-gate-5`. No threshold, oracle, pin, spec or public-subtraction rule was changed. Only synthetic fixtures were used.

## C2: required coverage

**Codex finding.** A synthetic PDF nested one level past the traversal limit gave PASS, with zero classified PDFs and an empty `unscanned`. A damaged ZIP gave PASS, with only `unreadable_zip` recorded. A missing scan root also gave PASS.

**Change.**

- `tools/legal_audit/miml_surfaces.py`
  - `REQUIRED_GAPS` and `INFORMATIONAL_GAPS` (lines 41-55).
  - `expand`, `expand_path`, `_sqlite_units`, `_sqlite_path` and `_sqlite_bytes` take an optional `coverage` list (lines 89-223).
  - Each surface that is not fully expanded is appended to that list as `{unit, reason}`.
  - A container at `MAX_DEPTH` is now recorded (`container_nesting_limit`, lines 148-153). Before, it was skipped silently.
  - Encrypted ZIP members are recorded (`encrypted_member`, lines 165-168).
  - A ZIP member whose declared size understates its real size is recorded (`too_large_member`). Before, it was dropped silently.
  - `RuntimeError`, `NotImplementedError` and `zlib.error` are recorded when `coverage` is given (line 204). Without `coverage` they still propagate, so the disclosure check and the leak guard behave as before.
  - An ordinary SQLite table that fails, or stops mid-read, is a gap. So is a virtual table whose module is not available.
- `tools/legal_audit/miml_release_gate.py`
  - Module docstring, "Gate 5" paragraph.
  - `GATE_VERSION` and `GATE_REQUIRED_GAPS` (lines 78-88).
  - `_Scanner.coverage` holds the gaps.
  - `file()` passes the coverage list down, and new `large()` handles over-size files (lines 521-555).
  - The embedded-file expansion passes coverage too.
  - Root state in `run_gate` (lines 777-786).
  - An unreadable file is also recorded as a gap.
  - `coverage_block()` (line 890).
  - The new refusal: `coverage incomplete: N required surface(s) not fully scanned (<reason counts>)` (line 852). It gives `MIML_GATE_UNVERIFIED`, exit 2.
  - The CLI summary adds `coverage_gaps`.

**Verdict order** (unchanged apart from the last step):

1. Findings: FAIL.
2. Internal error: UNVERIFIED.
3. PDF failures: UNVERIFIED.
4. Coverage gaps: UNVERIFIED.

**Required surface classes.** If any of these is not fully scanned, the gate refuses:

| Surface | Reason codes |
| --- | --- |
| The scan root | `missing_root`, `root_not_a_directory`, `empty_root` (unit `.`) |
| Every file | `unreadable_file` (also the existing `NOT_SCANNED_UNREADABLE` finding, so FAIL) |
| ZIP, TAR, gzip, bzip2 and xz containers, with every member, within `MAX_DEPTH` (3) container levels | `container_nesting_limit`, `unreadable_zip`, `unreadable_tar`, `unreadable_gzip`, `unreadable_bz2`, `unreadable_xz`, `encrypted_member`, `too_large_member` |
| SQLite databases, with every table | `unreadable_sqlite`, `sqlite_table_unreadable`, `sqlite_virtual_table_unreadable` |
| Every PDF (`MAX_PDF_NESTING` levels) | `pdf_extraction_failed`, with `pdf_reason` set to the existing failure code (for example `NESTING_TOO_DEEP`, `ENCRYPTED_NEEDS_PASSWORD`, `REPAIRED_XREF`, `OPEN_FAILED`, `TIMEOUT`) |
| A non-container, non-PDF text file over `MAX_MEMBER_BYTES` | `too_large_text_file` |
| A gap with an unknown reason | treated as required |

**Not required.** Binary units that are neither containers nor PDFs (images, fonts, weights) are not text surfaces. They are hash-checked and counted under `binary_types`, as before. A binary file over the size limit is now hash-checked by streaming; before, it was skipped. A "lenient" text file with a late `%PDF-` that cannot be opened stays as before: its bytes are scanned as text.

**Report block `coverage`:**

- `root`;
- `required_surfaces` and `not_required` (text descriptions);
- `files_discovered`;
- `units_scanned`;
- `pdf_units_classified`;
- `pdf_units_extracted`;
- `not_scanned` (unit and reason only, never text);
- `not_scanned_by_reason`;
- `informational`;
- `complete`.

**Privacy.** The block holds unit ids and reason codes only. Every gate-5 test asserts that no synthetic manual word appears in the report.

## C3: finding-level 9-gram union

**Codex finding.** One malformed unit produced a 45-word qualifying run in the replaced form and a different 55-word qualifying run in the deleted form. Gate 4 dropped the 45-word finding and tagged the 55-word finding with both representations.

**Change** (`miml_release_gate.py`):

- `_best_run` (line 468) still picks one run per unit for the diagnostic class counts. It now also keeps `by_representation`, the full `scan_text` result of each form.
- New `nine_gram_findings()` (line 859):
  - A unit scanned once gives at most one `MANUAL_PASSAGE_9GRAM` finding, exactly as before.
  - A twice-scanned unit gives one finding for each representation whose longest run is at least `fail_at`.
  - Two results are merged, with `representations: ["deleted", "replaced"]`, only when path, run length and the full `run_hashes` list are all equal.
  - Distinct results stay separate. Each keeps its own path (a PDF page range is computed per form), its own detail and hashes, and only its own representation.
  - The `malformed_text` counters count each finding.
- Unchanged: the 12-word residue union (already keyed on path, line, check and detail with the `fp=` id), the thresholds, the handling of genuine whitespace, and per-window public subtraction.

## Tests

### `tests/test_miml_release_gate_gate5.py` (22 tests)

**C2, `RequiredCoverage`:**

- Clean tree, including a PDF exactly at the container limit: PASS, zero findings, `complete`, 2 PDFs classified and extracted.
- PDF one container level past the limit: UNVERIFIED, `container_nesting_limit` on `bundle.zip!l2.zip!l3.zip!l4.zip`, 0 PDFs classified. This is the Codex case.
- PDF nested inside PDFs past `MAX_PDF_NESTING`: the gap is `pdf_extraction_failed`, with `pdf_reason` `NESTING_TOO_DEEP`.
- Truncated ZIP, and a ZIP with a corrupt deflated member: `unreadable_zip`.
- Encrypted ZIP member: `encrypted_member`.
- Truncated gzip: `unreadable_gzip`. Truncated tar.gz: `unreadable_tar`.
- Missing root, root that is a file, empty root: refuse.
- Truncated PDF: mirrored into coverage.
- Opaque virtual table and broken SQLite schema: refuse.
- With the size limit patched down:
  - an over-size binary passes and is accounted by type;
  - an over-size text file refuses (`too_large_text_file`);
  - an over-size ZIP member refuses (`too_large_member`).
- A finding still outranks a coverage gap (FAIL).
- The CLI exits 2 on a gap.
- Other callers of `miml_surfaces` without `coverage` behave as before.

**C3, `FindingLevelUnion`:**

- The distinct 45-word (replaced) and 55-word (deleted) runs in one unit are both kept, each with only its own representation and different hashes. This is tested on a text unit and on a PDF metadata stream (lone surrogates).
- An identical run in both forms gives one finding with both representations.
- A 39-word run gives no 9-gram finding in either form (threshold unchanged).
- Clean input is scanned once and gives exactly one finding, with no `representations` field.

All positive assertions check `len(...) > 0` first.

**Reproduced against gate 4.** I ran the same file against the `d7277a5d` gate and surfaces in a scratch copy: 18 failed and 4 passed. The C2 cases gave PASS, the C3 distinct cases gave 1 finding instead of 2, plus the version and `coverage` key checks. The 4 that passed are controls: the identical-run test, the 39-word threshold test, the clean-input-once test and the other-callers check.

### Gate 4 and gate 3 tests strengthened

- `test_miml_release_gate_gate4.py` and `test_miml_release_gate_surrogates.py`: the version is `miml-release-gate-5`.
- Every `all(...)` over findings that could be empty now first asserts `len(hit) > 0`. These are the genuine-FFFD text case and the public-subtraction control, which were vacuous before, plus the `hit and all` forms.

### `app/kbuild/tests/test_r2_gate5_coverage_stages.py` (3 tests, no build needed)

- `stages.miml_disclosure_gate` (S8) refuses `BUILD_MIML_GATE_UNVERIFIED` on a damaged ZIP, a container past the limit and a missing root. The refusal evidence file holds `coverage` with the reason, and no synthetic words.
- `miml_integration.precheck` (S4) refuses `BUILD_MIML_PRECHECK_UNVERIFIED` on the same three cases.
- A clean synthetic tree passes with `coverage.complete`.

No build-side code change was needed.

## Commands and results

Python: `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q`

| Files | Result |
| --- | --- |
| `tests/test_miml_release_gate.py`, `_gate4.py`, `_gate5.py`, `_pdf.py`, `_surrogates.py` | 80 passed, 5 subtests |
| `tests/test_miml_disclosure_check.py`, `test_miml_leak_guard.py`, `test_miml_public_reconcile.py` (shared `miml_surfaces`) | 64 passed, 1 skipped |
| `app/kbuild/tests/test_r2_gate5_coverage_stages.py` | 3 passed |

The coordinator runs the full suites. The `built` fixture tests (S4/S8 on the CP-1 release) were not run here. They should still pass: that tree has no nested containers or virtual tables, and the clean-tree tests pass.

## Choices for Codex (stricter versus looser)

1. **Empty scan root refuses.** This is stricter. The looser option would let an empty tree PASS with `root: "empty"` recorded.
2. **A virtual SQLite table with an unavailable module is required (refuses).** This is stricter. The looser option, informational only, would rely on shadow tables, but a contentless or custom module may store no text in them. FTS5 is built into Python's sqlite3, so real FTS tables are read normally.
3. **An over-size non-container text file (over 256 MiB) refuses.** An over-size binary is hash-checked and accounted by type, not refused. The stricter option would refuse every over-size file.
4. **C3 granularity is the result per representation** (each form's longest run, as `scan_text` reports it), merged only when identical.
   - A finer option would emit a finding for every qualifying run. That would also change the one-finding-per-unit behaviour for clean units, so it was not done.
   - Consequence: if both forms contain run A and the deleted form also contains a longer run B, the findings are A tagged `replaced` and B tagged `deleted`. A's hash also appears in the deleted result's `run_hashes`, but A is not tagged `deleted`.
5. **Optional build-side improvement, not needed for the refusal.** `stages.miml_disclosure_gate` could add one detail per coverage gap (`COVERAGE_<reason>`: unit), and `miml_integration.precheck` could copy `coverage` into `MIML_PRECHECK.json`. Today the reasons appear in the refusal message and in the evidence report. Under the brief, `app/kbuild/mimamsa_kbuild/` was not touched.
