# MKR-2 capacity pilots and findings (2026-12-07)

Pinned input: HF dataset revision `2a9eeef4`, producer generation `CG-20261206-streama-c14-e4732b81` (receipts read
through the deterministic transport archive). Budget in every spec: 4 GiB job object, 2 workers, below-normal CPU
and I/O priority. Development keys only. Nothing was published, promoted or activated outside scratch sites.

Run evidence (local paths replaced by `<BUILD>`, `<REPO>`, `<DATA>`, `<SCRATCH>`): `RUN_pilot-*.json` in this folder.

## Runs

| Run | Spec | Documents selected | Code | Wall time | Job peak (stage) | Outcome |
|---|---|---|---|---|---|---|
| P0 | mkr2-pilot-p0 | 2,236 | 528e0809 | 1,280 s | 1.323 GiB (S9) | signed, S9 passed |
| P1 | mkr2-pilot-p1 | 3,314 | 528e0809 | 3,188 s | 2.114 GiB (S9) | signed, S9 passed |
| hard stop | mkr2-pilot-hardstop (1 GiB cap) | 3,314 | 528e0809 | — | 0.885 GiB (S6) | REFUSED at S6, `BUILD_ACCEL_FAILED` (KBuildAccel out of memory); only `S6.partial`, no manifest |
| P1b | mkr2-pilot-p1 | 3,314 | 2c0fffed | 2,254 s | 1.646 GiB (S9) | signed, S9 passed |

P1b per-stage job peaks (cumulative job peak): S1 0.169, S2 0.890, S6 1.379, S9 1.646 GiB.

## Capacity

- **Finding C-1 (resolved).** On P1, S9 peaked at 2.114 GiB. A per-process probe showed the central B04 verifier
  (KBuildVerify verify-accel, full-population GRAPH and LEXICAL_INDEX checks) at 1.6 GiB of a 1.96 GiB S9 peak. The
  lexical check held every re-derived posting of the corpus as an object. Linear projection to the 5,471-document
  MKR-2 selection was about 3.7 GiB (about 92% of the budget), above the 80% acceptance line, and the verifier's
  live set would have passed its 2 GiB GC heap limit.
- Fix 2c0fffed: compact re-derived postings (one varint stream per term, decoded on demand). On the P1 site and
  bundle the B04 evidence is identical; the verifier peak fell from 1.36 to 1.13 GiB, and it now verifies under a
  768 MiB heap limit (it ran out of memory at 1 GiB before). Full-population verification is kept; no sample was reduced.
- P1b projection to 5,471 documents (linear in documents from the P1b S9 peak): about 2.7 GiB, about 68% of the
  budget. To be confirmed by the full build's own record.
- **Finding C-2 (open, minor).** An out-of-memory child is reported as the generic `BUILD_ACCEL_FAILED`; the build
  refuses correctly, but a distinct resource-exhaustion code would make the cause explicit in the record.

## Site serving: C16 copies (finding F-1)

Of 1,069 eligible C16 copies, the P1 site served 627 and refused 442. Two causes were found.

**F-1A (fixed in 1fdafc04).** Derivative texts the eligible copies need (text derivatives, DONE image-OCR derivatives,
gate-receipt derivatives) are in the generation's `derivatives/`, `image_ocr/` and `page_ocr/` folders but were never
fetched. S1 now fetches exactly those (sha256 = file name, refused otherwise) and S4 ships them as `text/<sha256>.txt`.
P1b: 1,745 fetched, 1,633 shipped (112 were already v1 texts). `C16_IMAGE_OCR_DERIVATIVE_MISSING` fell from 504 to 60.
This did not change the served count, because every affected copy is also blocked by F-1B or F-1C.

**F-1B (open, site importer).** For a PDF with embedded images the importer recomputes no image occurrences (it does so
only for DOCX containers), so the `IMAGE_ACCOUNTING` receipt is unverifiable and the copy fails closed
(`C16_RECEIPT_UNVERIFIABLE`). Affects 407 of the 442 (329 alone, 78 together with F-1C). Closing it requires the
importer to extract and hash PDF images exactly as the producer did; the producer's method must be confirmed first.
This is a design item for the importer, not a build defect, and does not block MKR-2: those copies are refused, as the
contract requires.

**F-1C (open, producer).** 113 eligible copies declare a G06 derivative (`...@c15-candidate-v7-pagelist/page-rederive-1`)
whose bytes are only in the v7 package, not in the generation. Shipping v7 text would contradict "v7 derivatives never
shipped", so `DERIVATIVE_VERIFICATION` stays unverifiable (78 overlap F-1B; 35 alone). Needs a producer decision.

P1b reference import: activated; documents verified 2,865 (2,238 legacy v1 plus 627 C16); unresolved 0. Codes:
`C16_SUBJECT_NOT_SERVABLE` 1,756 (1,314 not eligible plus the 442), `C16_RECEIPT_UNVERIFIABLE` 442,
`C16_IMAGE_OCR_DERIVATIVE_MISSING` 60.

## Conversion drops

P1 conversion dropped 7 documents as `PDF_UNOPENABLE` (Delhi High Court, 2025). MKR-1 evidence records the same class
of drop. They are recorded in the build's conversion record, not served, and not counted as served documents.

## Next

Full MKR-2 build from `mkr2-2a9eeef4` (5,471 documents), then a reproducibility rebuild, then the H-G1/H-G2 evidence
packages for independent Codex verification.
