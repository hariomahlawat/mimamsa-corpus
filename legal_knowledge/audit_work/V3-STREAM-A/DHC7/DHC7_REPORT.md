# DHC7: the seven Delhi High Court originals dropped as `PDF_UNOPENABLE` (MKR-2 pilot P1)

Date: 2026-12-07. Scope: read-only investigation. No network access, no Hugging Face writes, no change to any cache
or build tree. Peak memory of the inspection scripts stayed well under 1 GiB (one PDF in memory at a time).

Inputs read (local paths replaced by placeholders):

- `<BUILD>/B-20261207-mkr2-pilot-p1/S2/CONVERTED.json` (`report.canonical.dropped`, `dropped_by_reason:
  {"PDF_UNOPENABLE": 7}`) and the same list in `S2/VALIDATION.json`.
- The MKR-2 content-addressed HF cache (`<CACHE>/cas/<sha[:2]>/<sha>`) and its index for canonical revision
  `2a9eeef413b85f845af8b34748a2db59d4754906`: `data/manifest.csv`, `data/raw_manifest.csv`, `data/meta/<doc_id>.json`,
  `data/text/<doc_id>.txt` and the raw originals.
- For siblings outside the P1 selection, the MKR-1 cache (`<DATA>/c16mkr1/cache/cas`), read only.
- Code: `app/kbuild/mimamsa_kbuild/real_corpus.py` (`convert_canonical`) and `app/b1/build/build_sample.py` (`pdf_pages`).
- MKR-1 evidence: `app/b1/evidence/c16_mkr1/UNOPENABLE_ORIGINALS.json`, `OUTCOME_REGISTER.md`, and register row
  MKR1-SRC-01 in `docs/architecture/c16/CYCLE16_CORRECTIVE_ACTION_REGISTER.md`.

## Where the drop is raised

`convert_canonical` (S2) first checks that the fetched original's sha256 equals the manifest sha256 (otherwise
`ORIGINAL_NOT_FETCHED_OR_HASH`). Only then does it call `build_sample.pdf_pages(data)`, which opens the bytes with
**pypdfium2** (`pdfium.PdfDocument(data)`) and returns `None` on any exception. `None` becomes `PDF_UNOPENABLE`. So
every `PDF_UNOPENABLE` document has already passed the hash check. The exception text is swallowed and not recorded.

Readers available in the data venv: pypdfium2 5.15.2 (PDFium `159.0.8149.0`), the build's reader, and PyMuPDF
1.26.6 (MuPDF 1.26.11). **pypdf and pdfplumber are not installed**, so they were not tried.

## Summary finding

All seven are **truncated downloads**, not HTML error pages, zero-byte files, encrypted PDFs or a reader limitation.
Each starts with a valid `%PDF-1.5`/`%PDF-1.7` header and a normal catalog/page tree. Each then stops partway through
an object stream: there is no `startxref`, no xref table or stream, no trailer and no `%%EOF` anywhere in the file.
Objects are referenced far beyond the last object present. Five of the seven stop before the end of the page content.

- **PDFium (the build's reader)** fails on all seven with exactly
  `PdfiumError: Failed to load document (PDFium: Data format error).`
- **PyMuPDF** opens all seven only by **reconstructing the xref** (`is_repaired=True`), logging
  `format error: object out of range (N 0 R); xref size M` and `non-page object in page tree`. It reports the page
  count from the page tree's `/Count`, but the pages past the cut-off are empty.
- **Integrity:** for all seven, the sha256 of the cached bytes equals the `data/manifest.csv` sha256, the
  `data/meta` sha256, the `data/raw_manifest.csv` sha256 and the HF index entry. The recorded `bytes` equal the file
  size. **The repository preserved exactly what was downloaded; the download itself was incomplete.**
- **Origin of the truncation (inference, not verified offline).** All seven came from the third-party AWS Open Data
  mirror `indian-high-court-judgments` (a copy of eCourts records), not from an official court host. The crawler
  (`crawler/http.py`) reads the body through httpx, which raises an error when a body is shorter than its
  Content-Length. Several sizes are exact powers of two (32 KiB, 256 KiB) or 4 KiB multiples. Two different case
  numbers in the same group share one identical 16 KiB object (see LA.APP. below). Together these point to the
  **mirror's stored objects being truncated**, probably at the mirror's own upstream fetch, rather than to a broken
  transfer into this project. Re-downloading the same mirror URL would therefore most likely return the same bytes.
  One HEAD request per URL, comparing `Content-Length` and `ETag` with the recorded bytes and sha256, would settle this.
- **Same class as MKR-1.** All seven are among the 12 originals that MKR-1 (build `B-20261205-real-full-f8a46dfa`)
  recorded in `UNOPENABLE_ORIGINALS.json` as `EXCLUDED_SOURCE_DEFECT` (register MKR1-SRC-01). The other five of those
  12 were not in the P1 selection. Their sha256 and bytes match the MKR-1 record exactly, so nothing has changed
  between revisions `f8a46dfa` and `2a9eeef4`.
- **Derivative text** in the canonical repository: the two complete-content files have usable `pdf_text`
  derivatives. The other five have `ocr` derivatives with mean confidence 39.8–51.7, flagged `text_quality: suspect`,
  and largely garbage: OCR was run on pages rendered from the broken file. Pages past the cut-off have no text at all.

## Per-document findings

Common to all seven:

- `doc_type` judgment; `status` unknown.
- `source_record.system` is `aws-open-data:indian-high-court-judgments`; collection `dhcdb`; court code `7_26`.
- Source URL pattern: `https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2025/court=7_26/bench=dhcdb/<CNR>_1_<date>.pdf`.
- `source_aliases` is empty.
- Magic bytes are `25 50 44 46 2d 31 2e` (`%PDF-1.`), with a binary comment line after the header.
- No `/Encrypt`, no `startxref`, no `%%EOF`.

| # | doc_id | Case / CNR / date | Source sha256 | Bytes | What it is | PDFium | PyMuPDF (repaired) | Content present | Other copy in corpus |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `hc-delhi-2025-arb-p-1129-2025-dlhc010522572025-1-2025-09-19` | ARB.P. 1129/2025, Indo Auto Tech Ltd v. Govt of India, Integrated HQ of MoD (Army); `DLHC010522572025`; 2025-09-19 | `2137dd14d58a2c7269e2a36e6d0f00683150e2441d8903c833ca27d7c2cfc9ab` | 40,960 (exactly 40 KiB) | Truncated PDF-1.5: 31 of at least 122 objects; cut inside the content stream of object 31 | Data format error | 8 pages by `/Count`, repaired | pp. 1–3 of 8 (ends mid-paragraph 19) | None found (case number, CNR, party name) |
| 2 | `hc-delhi-2025-la-app-18-2016-dlhc010097512016-1-2025-09-26` | LA.APP. 18/2016, Mahipal (deceased) thr LRs v. Union of India; `DLHC010097512016`; 2025-09-26. The PDF is the 171-page **common judgment in LA.APP. 59/2017 and connected appeals** | `928d53398c7716f84ff7c1ee867f469152bcdf79847511bab62a5e6e8f9f6698` | 270,304 | Truncated PDF-1.7: 210 of at least 452 objects; cut inside the stream of object 210 | Data format error | 171 by `/Count`, repaired | pp. 1–84 of 171 | **Same judgment, also truncated:** `hc-delhi-2025-la-app-316-2010-dlhc010467072010-1-2025-09-26` (237,544 bytes, `38bd54ea…`, PDFium fails; an MKR-1 drop, not in P1). Five more connected LA.APP. rows dated 2025-09-26 (230/2022, 256/2017, 4/2019, 72/2016, 85/2015) were not in P1 and are not cached locally, so they could not be opened. Their recorded sizes are 65,528, 319,456, 16,384, 176,128 and 16,384 bytes; 4/2019 and 85/2015 share one sha256 (`cda4a726…`, 16 KiB). These are very likely truncated prefixes of the same file. **No complete copy known** |
| 3 | `hc-delhi-2025-o-m-p-comm-151-2024-dlhc010180002024-1-2025-07-31` | O.M.P. (COMM) 151/2024, Daulat Ram Brake Mfg Co v. Union of India (Ministry of Railways); `DLHC010180002024`; 2025-07-31 | `268ee3d706eadcd48f7db0029c28259c248a6114325ab8533156b06f8bdd92a0` | 262,144 (exactly 256 KiB) | Truncated PDF-1.5: 68 of at least 445 objects; cut inside a 1386×1633 JPEG image XObject (object 68) | Data format error | 34 by `/Count`, repaired | pp. 1–17 of 34 | None found |
| 4 | `hc-delhi-2025-w-p-c-13219-2025-dlhc010623652025-1-2025-09-16` | W.P.(C) 13219/2025, Union of India v. Ex Hav Birendra Kumar Singh; `DLHC010623652025`; 2025-09-16; C. Hari Shankar and Om Prakash Shukla JJ. A writ against an AFT disability-pension order, **dismissed in limine** | `e04a2422b7927c2d39b0ccea511a6afebd9c8a36593d7c12fc91c19c29fdf201` | 114,680 | Truncated PDF-1.7: cut inside embedded font program object 289 (`Length 61686`); the trailing font, metadata (302/303), xref and trailer are missing | Data format error | 8 of 8, repaired | **All 8 pages of text**, ending with the judges' signatures and "SEPTEMBER 16, 2025". The canonical `pdf_text` derivative is complete (`text_quality: ok`, relevance `relevant`, 19 keyword hits) | None found (other Birendra rows are different cases) |
| 5 | `hc-delhi-2025-w-p-c-274-2023-dlhc010004012023-1-2025-09-08` | W.P.(C) 274/2023, Avantha Holdings Ltd v. Union of India; `DLHC010004012023`; 2025-09-08 | `b1aa2d028bf8282d81fd8262c0b73e6a356f12932f36970641016be42ebf4c6e` | 32,768 (exactly 32 KiB) | Truncated PDF-1.5: 37 of at least 420 objects; cut inside the content stream of object 37 | Data format error | 32 by `/Count`, repaired | pp. 1–7 of 32 | None found |
| 6 | `hc-delhi-2025-w-p-c-3447-2025-dlhc010142802025-1-2025-08-07` | W.P.(C) 3447/2025, Union of India v. Wg Cdr Kameshwar Prasad Mishra (Retd); `DLHC010142802025`; 2025-08-07; C. Hari Shankar and Om Prakash Shukla JJ. A writ against an AFT disability-pension order | `30cf7d583e0151f35e3e05a5c25dad6df9388ac60b206e203de419e294a25574` | 188,400 | Truncated PDF-1.7: cut inside embedded font program object 301 (`Length 49087`); the trailing objects (to 307), xref and trailer are missing | Data format error | 9 of 9, repaired | **All 9 pages of text**, ending with the signatures and "AUGUST 07, 2025". The `pdf_text` derivative is complete (`text_quality: ok`, relevance `relevant`, 17 hits) | None found |
| 7 | `hc-delhi-2025-w-p-c-800-2025-dlhc010020062025-1-2025-08-01` | W.P.(C) 800/2025, CISS Services Ltd v. Union of India; `DLHC010020062025`; 2025-08-01. The PDF is the 32-page **common judgment in W.P.(C) 792/2025 and 800/2025** | `f841d3fb6761bd279293822254d0c66000262379a1c9f381a2a507e554b7321c` | 35,866 | Truncated PDF-1.7: 36 of at least 705 objects; cut inside the content stream of object 36 | Data format error | 32 by `/Count`, repaired | pp. 1–5 of 32 | **Same judgment, also truncated:** `hc-delhi-2025-w-p-c-792-2025-dlhc010019982025-1-2025-08-01` (32,768 bytes, `ed1344e0…`, PDFium fails; an MKR-1 drop, not in P1). **No complete copy known** |

Source URLs as recorded (the same in `data/manifest.csv`, `data/raw_manifest.csv` and `data/meta`):

1. `https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2025/court=7_26/bench=dhcdb/DLHC010522572025_1_2025-09-19.pdf` (retrieved 2026-11-22T03:25:25Z)
2. `…/bench=dhcdb/DLHC010097512016_1_2025-09-26.pdf` (2026-11-22T03:25:25Z)
3. `…/bench=dhcdb/DLHC010180002024_1_2025-07-31.pdf` (2026-11-22T03:25:25Z)
4. `…/bench=dhcdb/DLHC010623652025_1_2025-09-16.pdf` (2026-11-21T17:43:07Z)
5. `…/bench=dhcdb/DLHC010004012023_1_2025-09-08.pdf` (2026-11-22T03:25:25Z)
6. `…/bench=dhcdb/DLHC010142802025_1_2025-08-07.pdf` (2026-11-21T17:44:22Z)
7. `…/bench=dhcdb/DLHC010020062025_1_2025-08-01.pdf` (2026-11-22T03:25:25Z)

## Why "repair in the tool" is not appropriate

None of the seven is a valid PDF, so the precondition for a reader-side fix is not met: the defect is in the bytes,
not in PDFium. A more lenient reader, such as PyMuPDF's xref reconstruction, would still lose 50–91% of the pages for
#1, #2, #3, #5 and #7.

For #4 and #6 the page content is complete and only trailing font, metadata and xref data are lost. Serving them
would mean either publishing an original that standard readers reject, or serving a re-serialised, repaired derivative
in place of the preserved original. Either is a provenance and policy decision for the owner, not a build fix. The
originals must remain unchanged either way.

## Recommended disposition

Keep the current treatment in every case. Each document stays excluded from serving and accounted as a source defect
(MKR-1 term `EXCLUDED_SOURCE_DEFECT`), with its original unchanged. Re-acquisition is an external download and needs
owner approval under CLAUDE.md. Prefer the official source over the mirror (see note below).

| # | doc_id | Disposition |
|---|---|---|
| 1 | `hc-delhi-2025-arb-p-1129-2025-…-2025-09-19` | **Re-fetch from the official source, low priority**, after item-level relevance review. On the readable pages it is a contract-arbitration petition against Army HQ. Relevance is not decided here: the owner rule is item review, no keyword shortcut. If not re-acquired: permanent gap |
| 2 | `hc-delhi-2025-la-app-18-2016-…-2025-09-26` | **Re-fetch from the official source, low priority**, after relevance review (a land-acquisition common judgment). One complete official copy of the LA.APP. 59/2017 & connected judgment would cover this row, LA.APP. 316/2010 and probably the five other connected rows. Re-acquire once and record the other case numbers as aliases |
| 3 | `hc-delhi-2025-o-m-p-comm-151-2024-…-2025-07-31` | **Re-fetch from the official source, low priority**, after relevance review (a railways commercial arbitration challenge). Otherwise permanent gap |
| 4 | `hc-delhi-2025-w-p-c-13219-2025-…-2025-09-16` | **Re-fetch from the official source, HIGH priority.** It is military-relevant (AFT disability pension, HC writ against an AFT order). All 8 pages of text are present, so a complete copy can be checked page for page against the existing derivative. Do not serve a repaired derivative unless the owner decides to |
| 5 | `hc-delhi-2025-w-p-c-274-2023-…-2025-09-08` | **Re-fetch from the official source, low priority**, after relevance review (a corporate and forensic-audit writ). Otherwise permanent gap |
| 6 | `hc-delhi-2025-w-p-c-3447-2025-…-2025-08-07` | **Re-fetch from the official source, HIGH priority.** Same reasons as #4 (AFT disability pension; all 9 pages of text present) |
| 7 | `hc-delhi-2025-w-p-c-800-2025-…-2025-08-01` | **Re-fetch from the official source, low priority**, after relevance review (a tender and services writ). One official copy of the W.P.(C) 792 & 800/2025 common judgment would also cover the W.P.(C) 792/2025 row. Otherwise permanent gap |

### Official source for the coordinator (not fetched; not verified offline)

No per-document official URL is recorded anywhere in the corpus. The records carry only the mirror URL, and a stable
deep link cannot be derived offline. Identify each judgment on the official portals by court, case number, CNR and
decision date:

| # | Court / case | CNR | Decision date |
|---|---|---|---|
| 1 | High Court of Delhi, ARB.P. 1129/2025 | DLHC010522572025 | 19-09-2025 |
| 2 | LA.APP. 18/2016 (common judgment, LA.APP. 59/2017 & connected; also LA.APP. 316/2010, CNR DLHC010467072010) | DLHC010097512016 | 26-09-2025 |
| 3 | O.M.P. (COMM) 151/2024 | DLHC010180002024 | 31-07-2025 |
| 4 | W.P.(C) 13219/2025 | DLHC010623652025 | 16-09-2025 |
| 5 | W.P.(C) 274/2023 | DLHC010004012023 | 08-09-2025 |
| 6 | W.P.(C) 3447/2025 | DLHC010142802025 | 07-08-2025 |
| 7 | W.P.(C) 800/2025 (common judgment with W.P.(C) 792/2025, CNR DLHC010019982025) | DLHC010020062025 | 01-08-2025 |

Official entry points:

- `https://delhihighcourt.nic.in/` (the court's judgment search)
- `https://hcservices.ecourts.gov.in/` (CNR search)
- `https://judgments.ecourts.gov.in/` (the eCourts judgment search that the mirror copies)

The project records (`config/sources.yaml`, `crawler/opendata.py`) say the courts' judgment searches are
CAPTCHA-gated. Under CLAUDE.md, automated acquisition must therefore stop and fall back to manual acquisition by the
owner. These hosts are also not in the allow-list.

Re-downloading the AWS mirror URLs is **not** recommended as the fix: the evidence above suggests the mirror holds the
truncated bytes. If the coordinator wants to confirm that, a HEAD-only check of the seven mirror URLs is enough,
subject to the usual approval for network access.

## Adjacent observation (outside the seven; for the coordinator)

A tail scan of all 3,172 cached P1 originals found 18 without `%%EOF` in their last 2 KiB: these seven plus **11 that
PDFium opened and S2 converted**. The 11 are all Delhi HC 2025 rows from the same mirror. Each still has an earlier
`%%EOF`, from a linearised first section or an incremental update. PyMuPDF must repair all of them, and several have
power-of-two sizes (512 KiB, 1 MiB). Every page reports text or images, but a truncated tail may still have lost data.

The 11:

- `hc-delhi-2025-w-p-c-1279-2025-dlhc011044222024-1-2025-08-05`
- `hc-delhi-2025-w-p-c-11442-2025-dlhc010522202025-1-2025-08-01`
- `hc-delhi-2025-w-p-c-2011-2025-dlhc010076222025-1-2025-08-05`
- `hc-delhi-2025-w-p-c-10779-2025-dlhc010490312025-1-2025-07-25`
- `hc-delhi-2025-w-p-c-11223-2025-dlhc010513192025-1-2025-07-31`
- `hc-delhi-2025-w-p-c-11300-2025-dlhc010513972025-1-2025-07-31`
- `hc-delhi-2025-w-p-c-3004-2025-dlhc011098562024-1-2025-07-17`
- `hc-delhi-2025-w-p-c-13403-2025-dlhc010633642025-1-2025-09-01`
- `hc-delhi-2025-w-p-c-16646-2024-dlhc010881022024-1-2025-07-17`
- `hc-delhi-2025-w-p-c-13815-2025-dlhc010663582025-1-2025-09-24`
- `hc-delhi-2025-w-p-c-2318-2025-dlhc011080072024-1-2025-07-17`

The `PDF_UNOPENABLE` gate therefore does not detect every truncated original. Recommended follow-ups:

- add a structural completeness check (a final `%%EOF` and a resolvable last xref) to the S1/S2 originals checks or
  to the population dry run;
- review these 11 before relying on their final pages.

## Method

Each original was read once from the content-addressed cache and hashed (SHA-256), and its head, tail, `%%EOF`,
`startxref`, `/Encrypt` markers and object numbers were inspected. Each was then opened with pypdfium2, the build's
own call, and with PyMuPDF, which also gave per-page text and image presence and the repair flag. Metadata, manifest
rows and raw-manifest rows were read at the pinned revision. Duplicates were searched for in the manifest and raw
manifests by case number, CNR and party names. The scratch scripts used are not committed, because they embed local
paths.
