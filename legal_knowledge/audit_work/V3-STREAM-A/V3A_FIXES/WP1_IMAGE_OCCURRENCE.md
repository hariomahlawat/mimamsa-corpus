# V3A fixes, area WP1_IMAGE_OCCURRENCE: V3A-01 (P1), V3A-06 (P2), V3A-14 (P2)

Status: fixes and evidence submitted for Codex's independent rerun. No finding is marked closed here; the closure
disposition stays with Codex. Nothing under `V3-INDEPENDENT-ASSURANCE/` was changed. No contract file was changed.

- Branch: `claude/v3a-01-wp1-occurrence` (local, not pushed). Base: `e99a368a` (`claude/v3-streamA-exec`).
- Commit(s): see the coordinator's hand-off (the commit carrying this file).

## 1. What G07 protects (the definition V3A-01 asked for)

Under contract 2.1 the IMAGE_ACCOUNTING (G07) receipt binds **resource membership**: the producer's list, one entry
per image resource that each page lists (PyMuPDF `page.get_images(full=True)` semantics), with each entry's bytes
(`extract_image`: the compressed JPEG, or MuPDF's PNG of the decoded colour samples). The receipt schema is strict, so
it cannot carry a second, occurrence-level claim without a contract change.

The site now accepts that membership claim **only when it explains every rendered occurrence**:

| Rendered by a renderer | Site rule |
|---|---|
| a listed image XObject painted by the page or a nested form, once or many times | explained: the repeated draw is the same bytes, already accounted; the census records each paint, in order, with its transform |
| an inline image (BI/ID/EI), any filter (incl. CCITT) | reason `INLINE_IMAGE`: no fact |
| an image painted only by an annotation appearance, a tiling pattern, a Type 3 glyph or a soft-mask group (not in the page's list) | reasons `IMAGE_ON_ANNOTATION`, `IMAGE_IN_PATTERN`, `IMAGE_IN_TYPE3_GLYPH`, `IMAGE_IN_SOFTMASK_GROUP`; a page/form paint outside the list: `IMAGE_DRAW_UNLISTED` |
| a surface the site cannot read (unsupported content filter, malformed content, self-drawing form, limits) | `CONTENT_UNREADABLE`, `FORM_RECURSION`, `CENSUS_LIMIT`; an unreadable PDF: `PDF_UNREADABLE` |

So G07 protects **both**, in this sense: the receipt binds membership; the site refuses the binding (fail closed)
unless every rendered occurrence is a listed resource of its page. It does not claim an occurrence-exact count (the
producer list has none); the census is recorded for audit and future contract work.

**Mask binding (V3A-14).** The hash binds the base image's own samples. A soft mask **without** /Matte is a separate
resource that neither producer nor site hashes; it is not bound by the receipt and is recorded on the occurrence
(`smask: true`). This was already the accepted rule for non-JPEG images; it now applies to JPEG identically. Every mask
whose effect the hash cannot represent is refused for every filter, JPEG included, before the JPEG fast return:
`IMAGE_MASK_STENCIL` (ImageMask), `MASK_COLOR_KEY` (/Mask array), `MASK_STENCIL` (/Mask stream), `SMASK_MATTE`
(kept: the existing /Matte quarantine), `SMASK_INVALID`. **Open decision for the owner/Codex:** whether a soft mask
without /Matte should also be refused (strict binding of rendered pixels). The corpus audit (section 5) counts them
(`masked_draws`) so the decision can be made on numbers; a contract 2.2 rule could bind the mask hash separately.

## 2. What changed

`app/importer/mimamsa_importer/pdf_images.py`
- `check_class(doc, stream)`: every class and mask rule from the image dictionary alone, run for every listed image
  before any bytes are taken; `_image_bytes` calls it first, so the DCT return can no longer skip a mask (V3A-14).
- `Unsupported` carries a reason `code`; every raise site has one. `REASON_CODES` is the closed list (27 codes).
- Render census (`_Census`): a content-stream tokenizer independent of the producer list and of the membership walk;
  interprets `q`/`Q`/`cm`/`Do`/`BI` on the page contents (array streams joined), nested forms (with /Matrix, inherited
  resources, recursion detection), annotation normal appearances (all states), and every tiling pattern, Type 3 glyph
  procedure and soft-mask group a reached resource dictionary defines (conservative: read whether used or not).
  Inline images are skipped by their computed length when unfiltered, else by white-space-delimited `EI`; any inline
  image is a refusal, so the EI heuristic only affects diagnostic counts. Limits: 20 M operators, 1 M occurrences.
- `analyse(bytes, hashes=...)`: membership, census, reasons, hashes (only when no reason). `image_hashes` = its
  hashes (None on any reason). `census_summary` for reports. `_image_hashes` kept (raising form) for
  `WP1/wp1_verify_bundle.py`.
`app/importer/mimamsa_importer/c16.py`
- `image_issues(ident, original)`: for any PDF copy, from its bytes, whatever was declared:
  `C16_IMAGE_EMPTY_LIST_CONTRADICTED` (declared `[]`, PDF lists or paints an image), `C16_IMAGE_EMPTY_LIST_UNVERIFIED`
  (declared `[]`, account incomplete), `C16_IMAGE_CLASS_<reason>` per reason class (empty or non-empty lists).
  Run for eligible copies; the codes join the copy's verdict codes (quarantine). They are kept apart from
  `byte_codes`, so an image-account refusal does not unverify page mappings or anchors resting on the same bytes.
  This is the V3A-01 fix proper: for an empty list G07 is NOT_APPLICABLE, so no receipt was ever checked and the list
  was trusted as given.
- `site_facts`: a PDF's IMAGE_ACCOUNTING fact always comes from its bytes, the empty declared list included (no longer
  `[]` by construction). R2 UNVERIFIED still withholds the fact for a non-empty list; an empty account needs no image
  bytes, so it is computed under any runtime. R1 (zlib 1.3.1) is unchanged: `_png` still refuses another zlib
  (`ZLIB_RUNTIME_UNVERIFIED`).

Deliberately NOT changed: the contract and receipt schema; the producer; DOCX handling (an empty DOCX list is still
trusted: see residuals); R1/R2 rules; the membership walk and the byte reproduction (all WP-1 oracle hashes unchanged).

## 3. Tests (exact commands, counts)

Python: the project venv (CPython 3.13.14, zlib 1.3.1), from `app/importer` resp. `app/contract`:
`python -m pytest -q -p no:cacheprovider tests`.

| Suite | Base e99a368a | This branch |
|---|---|---|
| importer `app/importer/tests` | 355 passed | 449 passed (355 existing + 94 new) |
| contract `app/contract/tests` | 537 passed, 10 failed, 1 skipped (run from a `git archive` export of the base; see section 7) | 539 passed, 9 failed (contract code unchanged; the same 9 Windows-host failures as the base) |
| `tests/test_c16_pdf_images.py` alone | 46 passed | 139 passed; the same file run against the base module: 93 failed, 46 passed |

New tests (`test_c16_pdf_images.py`; fixtures built in the file):
- **Adverse, must give no fact, with the reason:** inline gray, inline CCITT (G4), inline beside a listed image
  (`INLINE_IMAGE`); image on an annotation appearance, in a tiling pattern, in a Type 3 glyph, in a soft-mask group;
  LZW content stream (`CONTENT_UNREADABLE`); self-drawing form (`FORM_RECURSION`); JPEG+SMask with /Matte
  (`SMASK_MATTE`), JPEG+colour-key (`MASK_COLOR_KEY`), JPEG+stencil /Mask (`MASK_STENCIL`), Flate+colour-key, stencil
  image mask, JPX, LZW image (`FILTER_UNSUPPORTED`), CMYK JPEG, Lab; the oracle PDF with an inline image added
  (`MIXED_INLINE`) is now unverifiable at receipt resolution (`C16_RECEIPT_UNVERIFIABLE`); every FAIL_CLOSED case
  carries a reason; every reason is in `REASON_CODES`.
- **Empty declared list:** drawn twice, listed-never-drawn, inline-only, annotation-only, nested-form-only, masked JPEG
  -> `C16_IMAGE_EMPTY_LIST_CONTRADICTED` (+ class codes); truncated PDF and unreadable content ->
  `C16_IMAGE_EMPTY_LIST_UNVERIFIED`; a PDF with no images -> no code. `site_facts` gives the bytes' own fact.
- **Positive:** the WP-1 oracle PDF (inline image removed; same image objects, same oracle hashes and order), object
  streams, >100-key ordering, drawn once/twice, nested forms, listed-never-drawn, JPEG, JPEG+SMask without /Matte
  (raw JPEG hash; `smask` recorded) - all equal to the pinned PyMuPDF producer hashes.
- **Oracles (independent, computed outside the importer, pinned):** membership of all 24 fixtures equals PyMuPDF
  1.26.6/MuPDF 1.26.11 `get_images`; rendered counts equal Poppler `pdfimages -list` (image+stencil rows) for the 9
  cases where Poppler lists them (drawn twice 2, nested forms 3, annotation 1, soft-mask group 1, inline 1, ...).
  Poppler lists nothing for the tiling-pattern and Type 3 cases, which the census counts: the census is conservative
  there (refuses, never admits). Regenerate: `python wp1_fixture_oracle.py <REPO>/app/importer`.
- **End to end** (`test_c16_importer.py::test_e2e_empty_image_list_contradicted_by_the_pdf_is_not_served`): signed
  bundle, copy A declares `[]` but its PDF paints one image twice -> QUARANTINED, not served, code present; the
  control bundle still serves A. On the base importer this copy is served (V3A-01 reproduced): run against the base importer the test fails with `outcome == 'ELIGIBLE'` (served).

## 4. Codex's adverse cases (read-only reuse of `codex_pdf_assurance_verify.py` @ 97af4ec9)

`python wp1_codex_repro.py <REPO> <importer dir> <label> [<BUILD>]` executes Codex's own `pdf` and `jpeg_mask`
functions (read with `git show`), redirecting `load_pinned_module` to the module under test.

| Case | Base e99a368a | This branch |
|---|---|---|
| `jpeg_mask` plain JPEG | site hash = producer | site hash = producer |
| `jpeg_mask` JPEG+SMask+/Matte | site hash = producer (V3A-14) | **no fact** |
| `jpeg_mask` JPEG+colour-key /Mask | site hash = producer (V3A-14) | **no fact** |
| `synthetic`: XObject drawn twice, identity declares `[]` | empty fact, no check (V3A-01) | membership 1, rendered 2; `C16_IMAGE_EMPTY_LIST_CONTRADICTED`; fact has 1 occurrence |
| actual held /Matte PDF (Codex's `cc1422f940098*`) | no fact | no fact, reason `SMASK_MATTE` (quarantine kept) |

Poppler (already installed on the host) was used read-only; nothing was installed.

## 5. Real-corpus audit: prepared, NOT run

`wp1_empty_list_corpus_audit.py` (this folder). `--plan` reads only `identities.jsonl` and `verdicts.json`; it was run
against the corrected-r3 build and gives: EMPTY 662 served copies (21.9 MB), DECLARED 925 copies (502.8 MB), largest
file 20.1 MB. `--run` analyses each PDF in a worker process with the fixed importer and Poppler, and writes
`copies.jsonl` + `summary.json` (counts, hashes and reason codes only) to `--out`.

Resource estimate (`--workers 4`):
- CPU: census about 15 ms per text-heavy page, about 2 ms per scan-like page (synthetic, single core, unloaded);
  hashing for DECLARED is dominated by the existing PNG/CCITT reproduction (WP-1 already measured it on these 406
  served copies). Expect 15-40 min wall time for both populations on 4 workers; Poppler adds a few minutes.
- RAM: per worker the PDF bytes plus about 0.1 kB per page of census (53 MB Python heap measured for a 500-page
  12 MB synthetic file): budget 1 GB per worker, 4 GB total.
- Disk: output under 5 MB; no copies of PDFs are written.
- Reads the build tree read-only; must not overlap a Codex run on the same tree (CPU only; no locks).

What it decides: how many of the 662 EMPTY copies are contradicted (Codex found images in 29 with Poppler) or
unverified, and how many of the currently served DECLARED copies move to quarantine under the new rules (inline
images, annotation/pattern/Type 3/soft-mask images, unreadable content), by reason. Those numbers are needed before
accepting the fix's effect on the served set.

## 6. Residual limits and open items

1. Soft mask without /Matte stays accepted with colour-only binding (decision above).
2. Conservative surfaces: every pattern, Type 3 font and soft-mask group a reached resource dictionary defines is
   read, used or not, and all annotation appearance states are read (hidden ones too). This can refuse copies that
   render no such image; it cannot admit one. Signature-widget appearances with images will be refused as
   `IMAGE_ON_ANNOTATION`; the audit will show how common that is.
3. Content-stream reading is strict: an unsupported content filter (e.g. LZW) or malformed content gives
   `CONTENT_UNREADABLE` where a repairing renderer would proceed (fail closed).
4. DOCX: an empty declared DOCX list is still trusted (not part of V3A-01's PDF finding); a container scan for media
   parts would be the analogous check.
5. Occurrence-exact binding (counting repeated draws in the receipt) and mask binding need a contract 2.2 rule; the
   census (order, page, surface, transform, mask flags) is the basis for it. Not proposed here beyond this note.
6. The census does not decode inline image data and does not compare transforms with Poppler (Poppler's list has no
   transform); transform values are checked only against hand-computed expectations in the tests.

## 7. Pre-existing failures on the base

- Contract suite, base and branch alike: 9 failures in `tests/test_bundle.py` (symlink creation needs a Windows
  privilege, WinError 1314; Windows path hazards `:hidden`, `nul`, trailing dot/space, `?`, `|`; case collision; 8.3
  short-name alias). Host-filesystem dependent, outside this area; the contract package is not changed by this branch.
- The base run from an export (no `.git`, other drive) had one more environment failure,
  `test_c16_interfaces.py::test_loader_has_no_ddl_and_docs_state_2_1_is_authoritative` (reads files outside the
  export); it passes in the worktree run.
- Importer suite: no failures on base or branch.
