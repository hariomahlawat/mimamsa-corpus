# WP-1: PDF image accounting at the site (IMAGE_ACCOUNTING, G07)

Date: 2026-12-07. Base: `claude/v3-streamA-exec` at `9e2f05ab`. Pilot data: MKR-2 P1b bundle
`<BUILD>/S8/bundle` (generation `CG-20261206-streama-c14-e4732b81`), read only.

## Summary

- **Before.** The site importer recomputed `IMAGE_ACCOUNTING` occurrences only for DOCX. For a PDF with images it
  supplied no fact, so the receipt failed closed as `C16_RECEIPT_UNVERIFIABLE`. In the P1b pilot this was 407 of the
  1,069 eligible copies: 329 for this reason alone, and 78 that also lack their G06 derivative (WP-2).
- **Now.** The importer reads the PDF itself (`app/importer/mimamsa_importer/pdf_images.py`) and rebuilds the
  producer's occurrence list from the original bytes, without PyMuPDF.
- **Result on the 407:**

  | Result | Copies | Notes |
  | --- | --- | --- |
  | SITE_VERIFIED | 406 | Fact equals receipt. 328 had only this problem; 78 still wait on WP-2. |
  | MISMATCH | 0 | |
  | UNVERIFIABLE | 1 | An SMask with `/Matte`, which the site does not reproduce. It fails closed. |

- **Negative cases.** All 17 checks fail closed on real copies (16 negatives and one isolation check), plus the
  committed unit tests.
- **Tests.**
  - Importer: 335 of 335 pass, 33 of them new.
  - Contract: 539 of 548 pass. The 9 failures are in `app/contract/tests/test_bundle.py`, which this work does not
    touch: Windows filesystem cases (symlink privilege, reserved names, case collision, 8.3 short names).
- **Unchanged.** Contract 2.1, receipt resolution, the admission gates, and existing oracles and fixtures.

## 1. Producer methodology found

### 1.1 Who produced the receipts

All 407 copies come from route B, generation `e4732b81`. The receipt producer is `v3-streamA-route-b` 1.0.0,
commit `8c5b237b`.

### 1.2 Enumeration and hashing

The same enumeration appears in three places, which agree:
- `P2/build_route_b.py` lines 298-310: the identity inventory;
- `P2/build_route_b.py` `site_occurrences`, lines 138-156: the reference site recomputation used in its own `--check`
  run, called at about line 631;
- `P2/image_ocr.py` `_do_copy`, lines 94-111: the OCR keyed by sequence.

The details:
- **Library.** PyMuPDF (`import pymupdf`). The working venv has PyMuPDF 1.26.6 on MuPDF 1.26.11. Re-running the
  producer's method in that venv reproduces the shipped `image_sha256` list for **all 407 copies (3,035 images)**.
  Neither the receipt nor GENERATION.json records the PyMuPDF version (see residual risk R2).
- **Enumeration.** `for page in doc: for x in page.get_images(full=True)`, which is MuPDF's resource walk
  (`JM_scan_resources` / `JM_gather_images`):
  - the page's own `/Resources` (inherited if absent), and only its `/XObject` dictionary;
  - images first, in dictionary order; then a recursive walk into every XObject that has `/Resources`, i.e. forms;
  - no de-duplication;
  - images that are listed but never drawn are included;
  - inline images are not listed;
  - a form already visited on the page ends the walk of the current level;
  - a resource cycle is skipped.
- **Dictionary order.** MuPDF keeps file order up to 101 keys and sorts the dictionary by key from 102 keys on. Both
  sides were tested against MuPDF and agree.
- **Bytes hashed.** `sha256(doc.extract_image(xref)["image"])`; an exception hashes empty bytes. From
  `_make_image_dict` in PyMuPDF:
  - DCT (JPEG): MuPDF's compressed buffer, which is the stream after any filters before DCTDecode. In P1b this
    equals the raw stream for all 1,742 JPEGs. A CMYK JPEG is re-encoded instead.
  - Everything else (Flate, CCITT, JBIG2, raw): the image is decoded to a pixmap and re-encoded by MuPDF as PNG.
    The PNG has:
    - chunks `IHDR`, `pHYs` (3,780 px/m, i.e. 96 dpi), one `IDAT` and `IEND`;
    - 8-bit gray or RGB samples, with row filter 0;
    - zlib at the default level.
    - In P1b this applies to 1,293 images: 709 Flate RGB/gray, 55 Flate with SMask, 15 Indexed, 9 1-bit Flate,
      3 with `Decode [1 0]`, 497 CCITT G4 and 5 JBIG2.
    - An SMask is **not** applied (no alpha) unless the SMask has `/Matte`.
- **`image_sequence_id`.** `IMG:<copy sha256>:<k>`, where k counts from 1 across all pages in the order above. A
  repeated XObject gets one occurrence per listing; for example, a court emblem on 4 pages gives sequences 1, 3, 5
  and 7.
- **`location`, PDFs.** `{"kind": "PDF_PAGE_XOBJECT", "container_part": null, "pdf_page": <page>, "body_order": k,
  "occurrence_ref": null, "relationship_id": null}`, in `build_route_b.py` lines 404-413. It is not part of the
  receipt payload.
- **Decorative images.** `image_state` (lines 127-135) marks an image `NOT_REQUIRED_DECORATIVE` when its
  `image_sha256` is in the reviewed register `P2/DECORATIVE_IMAGES.json`. The match is on the hash, so all
  occurrences of the same bytes match.
- **`ocr_state` values.**
  - `NOT_REQUIRED_DECORATIVE`.
  - `DONE`: `P2/IMAGE_OCR_REGISTER.jsonl` holds an OCR derivative for exactly this (copy, sequence, image hash).
  - `FAILED`.
  - `NOT_RUN`.
- **G07 result.** G07 is PASS only when no image is `NOT_RUN` or `FAILED` and none is held for low confidence
  (line 492). In P1b: 2,738 DONE and 297 decorative.
- **`ocr_derivative_sha256`.** The sha256 of the UTF-8 NFC Tesseract text (`image_ocr.py` lines 131-133), shipped
  as `image_ocr/<2>/<sha>.txt`, kind `text` (`build_route_b.py` lines 660-661). An image that yields empty text has
  the empty-string hash `e3b0…`; that derivative is shipped as an empty file.

### 1.3 The receipt and what the site compares

- **Payload.** `{"occurrences": [{image_sequence_id, image_sha256, ocr_state, ocr_derivative_sha256}]}`
  (`build_route_b.py` lines 511-513).
- **`artefact_issues`** (`receipts.py` lines 79-81). PASS is allowed only if every state is DONE or
  NOT_REQUIRED_DECORATIVE, and DONE needs a derivative.
- **`_payload_vs_exchange`** (lines 239-244). The payload must equal the identity's inventory.
- **`_site_mismatch`** (lines 250-259). The site's `occurrences` must equal the payload exactly: same list, same
  order, same four fields.

## 2. Compatibility analysis

- **PyMuPDF is not an option at the site.** It is AGPL; `app/importer/requirements.txt` states it is not used, and
  the importer pins only pypdfium2 (Apache/BSD). PDFium's public API gives neither resource dictionaries nor object
  numbers. The site therefore needs:
  - its own PDF object reader for the enumeration;
  - an exact copy of the bytes MuPDF hashes.
- **Encoder.** PNG bytes are deterministic given the pixels, the chunk layout and zlib. CPython's zlib 1.3.1 at
  level 6 gave bytes identical to MuPDF's for every PNG in P1b, checked by rebuilding each one from MuPDF's own rows.
- **Decoders.**
  - Flate, predictors, bit unpacking, Decode and Indexed are exact integer operations, done in Python.
  - CCITT and JBIG2 need a real decoder. PDFium's (`FPDFImageObj_GetBitmap`, 8-bit gray) gave pixels identical to
    MuPDF's for every CCITT and JBIG2 image in P1b.
  - The site decodes such an image from a one-image PDF it builds around a copy of the stream, so object numbers
    never have to be matched to PDFium's page objects. Indirect parameters such as JBIG2Globals are copied as their
    own objects.
- **What stays the producer's word.** `ocr_state` (decorative or OCR'd) cannot be recomputed by the site: the
  decorative register and the OCR register are not shipped. As in the existing DOCX path, the state is taken from
  the identity entry with the same position-derived sequence id. Everything else is recomputed:
  - the sequence;
  - every image hash;
  - each sequence id, from the hash of the bytes;
  - whether each DONE derivative is present in the bundle.
- **Fail closed.** Any image class not reproduced, or any PDF the reader cannot read exactly, gives **no fact**,
  never a partial list. A wrong reading therefore cannot produce a pass: a pass requires the site's SHA-256 list to
  equal the producer's.

## 3. Implementation notes

- **`pdf_images.py`** (new, about 980 lines, standard library plus the pinned pypdfium2) has three parts:
  - **Bounded PDF reader:**
    - classic xref tables, xref streams, hybrid `XRefStm` and `/Prev` chains;
    - object streams;
    - indirect `/Length`, with the stream required to end at `endstream`;
    - limits on size, depth, object count, pages, decoded bytes and pixels;
    - encrypted files refused;
    - no repair of a broken cross-reference.
  - **MuPDF resource walk** (`page_image_refs`). It follows MuPDF's tracer and mark semantics, keeps `null` values
    as MuPDF stores them, and handles inheritable `/Resources`.
  - **Image bytes** (`_image_bytes`):
    - JPEG: the bytes after any preceding filters. CMYK is refused.
    - Flate, ASCIIHex and ASCII85, with PNG and TIFF predictors.
    - 1-, 2-, 4- and 8-bit samples, unpacked as MuPDF unpacks them (scaled, except Indexed).
    - `Decode`: the default, or `[1 0]` using MuPDF's `fz_mul255` arithmetic.
    - Indexed over gray or RGB, with the index clamped to hival.
    - CCITT and JBIG2 (plain 1-bit gray, no Decode) decoded through PDFium.
    - An SMask without Matte is ignored; with Matte the image is refused.
    - Each decoded image is written as a MuPDF-style PNG.
    - Refused: CMYK, Lab, Cal\*, Separation, DeviceN, JPX, LZW, RunLength, 16-bit, image masks, colour-key masks,
      and direct image dictionaries (the producer hashed empty bytes for these).
  - **Entry point.** `image_hashes(original) -> list[str] | None`.
- **`c16.py`.**
  - `_pdf_occurrences` (lines 365-386) builds the fact, with the same rule for DONE derivatives as the DOCX path.
  - `site_facts` calls it for PDFs (line 421).
  - `byte_issues` is unchanged.
  - The module docstring was updated.
- **Performance.** Single thread, about 65-70 s for the 407 copies (3,035 images, of which 497 are A4 300-dpi
  CCITT scans). The slowest copy took about 2 s, and the peak working set was 204 MiB.

## 4. Results on the P1b pilot

`wp1_verify_bundle.py` (committed) reads the bundle and computes every fact with the importer's own
`c16._pdf_occurrences`. It compares each fact with the receipt artefact through `receipts._site_mismatch`, exactly as
`resolve_receipts` does. The full output is in `WP1_P1B_RESULTS.json`.

| Eligible copies (1,069) | Count |
| --- | --- |
| G07 NOT_APPLICABLE (no images) | 662 |
| PDF with images, SITE_VERIFIED | **406** |
| ... of which the G06 derivative is shipped (now resolvable as far as P1b's known gaps go) | 328 |
| ... of which the G06 derivative is not shipped (still blocked by WP-2) | 78 |
| PDF with images, MISMATCH | **0** |
| PDF with images, UNVERIFIABLE | **1** |

The unverifiable copy is `hc-jkl-2025-wp-c-2914-2024-jkhc020064662024-1-2025-01-03`:
- its image has an SMask with `/Matte [0 0 0]`, which MuPDF un-blends and turns into RGBA; the site does not
  reproduce that;
- its G06 derivative is shipped.

The producer method in the same venv reproduces all 407 identities. Run it with `wp1_producer_oracle.py bundle`.

## 5. Negative cases

### Real P1b copies, in memory

The claims are the identity and receipt, kept consistent with each other. All 17 checks fail closed:

| Case | Site verdict |
| --- | --- |
| Baseline, unchanged | PASS |
| Claim: image 1 hash altered | MISMATCH |
| Claim: last image dropped | MISMATCH |
| Claim: first image dropped, sequence renumbered | MISMATCH |
| Claim: two images reordered | MISMATCH |
| Claim: sequence ids swapped | MISMATCH |
| Claim: one image more than the PDF has | MISMATCH |
| Claim: images in a PDF that has none | MISMATCH |
| Claim: OCR derivative DONE but not bundled | MISMATCH |
| Claim: malformed sequence id | MISMATCH |
| Bytes: PDF truncated to 60% | UNVERIFIABLE (no fact) |
| Bytes: PDF truncated by 1 byte | MISMATCH (copy hash, hence every sequence id) |
| Bytes: startxref offset corrupted | UNVERIFIABLE |
| Bytes: header removed | UNVERIFIABLE |
| Bytes: one byte flipped in a JPEG stream | MISMATCH |
| Isolation: that JPEG flip changes exactly that image's 4 occurrences (1, 3, 5, 7 of 8) | — |
| Bytes: one byte flipped in a Flate/CCITT stream | UNVERIFIABLE (corrupt data) |

### Unit tests

The unit tests are in `app/importer/tests/test_c16_pdf_images.py`, 33 tests. Their expected hashes are an
independent oracle: they were computed once with the producer's PyMuPDF method over the builders' exact bytes and
pinned. Regenerate them with `wp1_producer_oracle.py test-oracle`. They cover:
- a mixed PDF covering every reproduced image class, with repeats across pages, a form, an unused image, an inline
  image and inherited resources;
- the same objects in an object stream with an xref stream;
- the 101- and 102-key dictionary order;
- 15 fail-closed inputs: Matte, truncation, startxref, `/Length`, encryption, not a PDF, empty, CMYK Flate, CMYK
  JPEG, JPX, 16-bit, short data, corrupt Flate, and a direct image dictionary;
- single-byte corruption across the file: the reader never raises;
- a tampered stream changes only that image's hash;
- receipt resolution through `c16.site_facts` and `receipts.resolve_receipts`:
  - the verified case: `SITE_VERIFIED`;
  - 7 kinds of claim edit, an image claimed in a PDF with none, and an OCR derivative not bundled:
    `C16_RECEIPT_SITE_MISMATCH`;
  - an unreadable PDF and a Matte image: `C16_RECEIPT_UNVERIFIABLE`.

## 6. Residual risks and decisions needed

- **R1. Encoder dependence (producer decision recommended).** For non-JPEG images the producer hashes a
  MuPDF-version-specific PNG re-encoding, not PDF bytes or pixels. The site matches it only while its zlib's
  default-level deflate output equals MuPDF's. That holds today for CPython 3.13's zlib 1.3.1. A site Python built
  on zlib-ng (for example CPython 3.14 on Windows), or another zlib, would make these copies MISMATCH. That fails
  closed, but nothing would verify.
  - Recommendation for a future additive contract item: hash an encoder-independent form, such as the raw stream
    bytes or decoded samples with their dimensions and colour space.
  - Until then, keep the site on a zlib whose output equals MuPDF's.
- **R2. Producer library version is not pinned in the exchange.** The receipts and GENERATION.json do not record
  the PyMuPDF or MuPDF version. The site emulates the behaviour of 1.26.6 / 1.26.11, which was verified on all 407
  copies. A different PyMuPDF could change dictionary sorting, SMask handling or the PNG layout, and the site would
  then MISMATCH. Recommendation: record the extraction library and version in the G07 receipt config or in
  GENERATION.json.
- **R3. `ocr_state` and decorative status are asserted, not recomputed.** They are bound to the identity and
  receipt, as for DOCX. The decorative register (`P2/DECORATIVE_IMAGES.json`) and the image OCR register are not in
  the bundle. Owner or producer decision: ship them (or their digests) so the site can recompute `ocr_state`, or
  record G07's OCR state as asserted in documentation.
- **R4. Unsupported classes fail closed.** These are Matte (1 copy in P1b), CMYK, JPX, LZW, RunLength, 16-bit,
  Separation, DeviceN and image masks. Other MKR-2 batches may contain some of them; they will appear as
  UNVERIFIABLE with a reason, never as a pass.
- **R5. The CCITT/JBIG2 decoder is PDFium, not MuPDF.** The two were identical on all 502 such images in P1b.
  Damaged or exotic streams (`EncodedByteAlign`, odd K values, JBIG2 refinement) could differ; that is a mismatch,
  never a pass.
- **R6. Strict reader.** PDFs that MuPDF silently repairs are UNVERIFIABLE here: broken xref, wrong `/Length`, a
  wrong object offset. There were none in P1b. Hybrid-xref precedence and stored-null semantics follow MuPDF's
  documented behaviour but were not exercised by P1b.
- **R7. An identity that omits images is not checked (gate-level gap, not a WP-1 change).** A copy whose identity
  lists no images gets G07 NOT_APPLICABLE and no receipt, so nothing compares it with the PDF. The site's enumeration
  finds no images in all 662 such P1b PDFs. Owner decision: whether to add a byte check in `byte_issues` that
  refuses a PDF whose recomputed inventory is not empty while the identity lists none. It was not added here,
  because the task forbids changing admission behaviour or fixture expectations.
- **R8. `location` (`pdf_page`, `body_order`) is not part of the receipt and is not verified.** The site could check
  it once the receipt carries it.

## 7. Files

- `app/importer/mimamsa_importer/pdf_images.py`: new.
- `app/importer/mimamsa_importer/c16.py`: the PDF branch in `site_facts`, and `_pdf_occurrences`.
- `app/importer/tests/test_c16_pdf_images.py`: new tests only.
- `legal_knowledge/audit_work/V3-STREAM-A/WP1/`:
  - `wp1_verify_bundle.py`: the site side; no PyMuPDF.
  - `wp1_producer_oracle.py`: the producer method; analysis only.
  - `WP1_P1B_RESULTS.json`.
  - This report.
- .NET (`app/b1`): no image-accounting or receipt-recomputation path exists there. It consumes generations the
  Python importer writes, so no .NET change was needed.
