# F-2: PDF originals truncated at source (MKR-2 finding F-2)

Date: 2026-12-08. Scope: a structural truncation rule for PDF originals, implemented in the kbuild S2 conversion, plus
tests. No network access, no Hugging Face writes, and no change to any cache or build tree. Inspection scripts held at
most one PDF in memory at a time and ran single-threaded.

Inputs read (local paths replaced by placeholders):

- The signed MKR-2 baseline bundle `<BUILD>/B-20261207-mkr2-2a9eeef4/S8/bundle`, read only: `RELEASE.json` (the 5,152
  files of kind `original`, all PDF), `originals/<sha256>.pdf` and `data/documents.jsonl`.
- `../DHC7/DHC7_REPORT.md` and `../P2/mkr2/full/MKR2_BASELINE_RECORD.md` (finding F-2, status `open`).
- Contract: `app/contract/schemas/v1/document.schema.json` (`source_copy.completeness`),
  `app/contract/schemas/v1/status_axes.schema.json` (`source_integrity`), `app/contract/mimamsa_contract/rules.py`
  (`PUBLISHED_TRUNCATED`), and the C16 adapter (`identity_from_v1_document`, pass-through of `TRUNCATED_AT_SOURCE`).
- Site: `app/b1/src/Mimamsa.Web/wwwroot/assets/js/research.js` and `ui.js` (the "Truncated at source" notice and chip),
  and the importer (`app/importer/mimamsa_importer/importer.py`, which refuses on contract **errors** only).

## 1. What the contract prescribes, and whether these records are valid

- `source_copy.completeness` allows `COMPLETE`, `TRUNCATED_AT_SOURCE`, `UNOPENABLE` and `NOT_CHECKED`. The matching
  status axis is `status_axes.source_integrity`, which allows `TRUNCATED_AT_SOURCE`.
- `rules.py` allows a `PUBLISHED` copy with `source_integrity = TRUNCATED_AT_SOURCE`. It emits the **warning**
  `PUBLISHED_TRUNCATED` ("UI must warn"), not an error. The importer refuses only on errors.
- The site shows a "Truncated at source" notice when `copy.completeness` is `TRUNCATED_AT_SOURCE`. It renders the
  `TRUNCATED_AT_SOURCE` axis value as a warning chip.
- C16 maps v1 `TRUNCATED_AT_SOURCE` unchanged into `representation.completeness` and `integrity.source_integrity`. None
  of the 22 baseline copies has a C16 identity or admission in `corpus-v2/`, so no C16 gate is affected.

So `TRUNCATED_AT_SOURCE` is valid for these records and the site accepts them with a warning. No contract, schema,
oracle, fixture expectation or gate was changed. Publication stays `PUBLISHED`, as the contract allows.

## 2. The rule

Implemented in `app/kbuild/mimamsa_kbuild/pdf_completeness.py` (`classify`):

> Let E be the offset of the last `%%EOF` in the file, and R the bytes after it (R is the whole file if there is no
> `%%EOF`). The copy is **TRUNCATED** if there is no `%%EOF` at all, or if R, after leading whitespace and NUL bytes,
> begins PDF body syntax. That is an indirect-object header `<n> <g> obj`, or `xref`, `trailer`, `startxref`, or a
> `%PDF-<digit>` header. Such an R is an appended revision that never reached its own `%%EOF`.
> If R holds other non-whitespace bytes, the result is **TRAILING_DATA**: junk after a complete file, reported but not
> changed. If R is empty or only whitespace/NUL, the result is **COMPLETE_TAIL**.

The rule applies only to PDFs that PDFium opens. Unopenable PDFs are dropped as `PDF_UNOPENABLE` exactly as before,
and the check runs after that drop.

### Justification

- **Why the earlier `%%EOF` does not settle it.** A PDF may contain several `%%EOF` markers. Each incremental update
  (here, a digital signature) and a linearised first section ends with one. PDFium opens such a file from the last
  complete revision it can find and ignores the unterminated bytes after it. The page count therefore looks complete
  although the bytes are not. Every one of the 22 cases has this shape (section 3).
- **Why not only the 1,024-byte window.** The window (no `%%EOF` in the last 1,024 bytes) was the starting point. It
  has two failure modes:
  - It flags a complete file followed by padding or junk (for example a proxy page or NUL padding) as truncated.
  - It misses an update cut off within 1,024 bytes of the previous `%%EOF`.

  The refined rule reads what actually follows the last `%%EOF`:
  - bytes that begin a PDF object or cross-reference section, with no closing `%%EOF`, are an incomplete update and
    count as truncation;
  - anything else is not.

  The window result is still recorded as evidence (`eof_in_last_1024`).
- **Why bytes only.** The rule is a pure function of the original's bytes. It has no reader, version, locale or clock
  dependence, so it is deterministic and reproducible from the sha256-addressed original.
- **What it does not claim.**
  - `COMPLETE_TAIL` is not a completeness finding. v1 `COMPLETE` needs evidence about the whole document. Records
    that are not flagged therefore keep `NOT_CHECKED`, as before.
  - A truncated revision hidden behind an embedded `%%EOF` inside a stream (an attached PDF) would not be caught. No
    such case exists in the baseline.

### What the build now does (S2, `real_corpus.convert_canonical`)

For each opened PDF original, `classify` runs on the bytes already in memory.

- **TRUNCATED.**
  - `source_copy.completeness` is set to `TRUNCATED_AT_SOURCE`.
  - `status_axes.source_integrity` is set to `TRUNCATED_AT_SOURCE`. Its basis states that the SHA-256 still matches
    the pinned manifest and gives the byte evidence; `recorded_at` is unchanged; `evidence_ref` names the rule module.
  - The document is listed in the conversion record under `report.canonical.completeness_flagged` with the reason
    code **`PDF_TRUNCATED_AT_SOURCE`**. Each entry carries the doc_id, sha256, bytes, number of `%%EOF` markers, last
    `%%EOF` offset, bytes after it, `eof_in_last_1024`, what follows it, and the pages PDFium opened.
  - There is also a count `completeness_flagged_by_reason`, and the rule text is recorded as `completeness_rule`.
- **TRAILING_DATA.** The document is listed in `report.canonical.pdf_trailing_data_not_flagged`. The record is not
  changed.
- **Other documents** are byte-identical to before (tested).

All of this is in `S2/CONVERTED.json` and `S2/VALIDATION.json` (`conversion`), and in the `documents.jsonl` blob.
These are S2 outputs, hashed into the S2 stage manifest.

The code lives in `mimamsa_kbuild`, which the S1 inventory digests (`code:mimamsa_kbuild`), so a change to the rule
re-runs the build from S1. `app/b1/build/build_sample.py` is **not** among the digested `CODE_INPUTS`, which is a
pre-existing gap. For that reason the rule and the record update were placed in `mimamsa_kbuild`, and
`build_sample.py` (`pdf_pages`, `document_record`) is unchanged.

## 3. The 22 baseline cases

Applying the rule to all 5,152 originals in the baseline bundle gives:

| Class | Count |
| --- | --- |
| COMPLETE_TAIL | 5,130 |
| TRUNCATED | **22** |
| TRAILING_DATA | 0 |

The 22 are exactly the 22 originals with no `%%EOF` in their last 1,024 bytes. No original has non-whitespace bytes
after a `%%EOF` inside its last 1,024 bytes, so the refinement changes nothing on this corpus. **No complete PDF is
caught.** Every one of the 5,130 others ends in `%%EOF` followed by at most whitespace.

### The common shape

All 22 have the same shape. Each is a Delhi High Court writ judgment from the third-party AWS Open Data mirror
(`aws-open-data:indian-high-court-judgments`). The baseline records all have `publication PUBLISHED`,
`source_integrity BYTE_VERIFIED` and `completeness NOT_CHECKED`.

- **Complete first revision.** The first revision of the judgment is complete and ends in `%%EOF`.
  - In 18 files it ends with two markers 184-187 bytes apart.
  - In 4 linearised files it ends with one marker at 17-47 KB. Their `/Linearized /N` equals the page count.
- **Unterminated signature update.** It is followed by the start of a **digital-signature incremental update**.
  - 18 files: a signature widget annotation (`/FT/Sig`, `/Widget`, appearance `/XObject`), then the signature
    dictionary.
  - 4 files: the signature dictionary directly (`/Location`, `/Reason`, `/ByteRange`).
  - Every file **ends inside the hexadecimal `/Contents` string of that signature dictionary**. There is no rest of
    the signature, no cross-reference section, no trailer and no closing `%%EOF`.
- **Size of the complete file.** The signature's own `/ByteRange` gives the size of the complete signed file
  (`ByteRange[2] + ByteRange[3]`). Each copy holds 4.0% to 90.0% of it.
- **Page counts.** PDFium's page count equals the first revision's `/Count` (or `/Linearized /N`) in all 22.
- **Sizes.**
  - 2 sizes are exact powers of two (512 KiB and 1 MiB).
  - 4 are multiples of 64 KiB (those two plus 704 KiB and 896 KiB).
  - 9 are multiples of 4 KiB.
  - The rest are arbitrary.
  - The pattern fits an interrupted transfer, but that origin is an inference.
- **Strict prefixes of complete copies.** Two groups are byte-for-byte prefixes of a complete copy held in the same
  bundle under other doc_ids of the same common judgment:
  - 7 copies dated 2025-08-05 (17 pages) are prefixes of `ce55eaab…e06` (1,687,604 bytes, ends in `%%EOF`). That
    copy is served for 6 other writs.
  - 2 copies dated 2025-07-17 (35 pages) are prefixes of `e1eafb46…eba` (1,806,406 bytes). That copy is served for
    31 other writs.

  Both complete sizes equal the `/ByteRange` totals, which confirms the reading.

What is lost is the signature revision: the PKCS#7 signature value, the rest of the signature dictionary and probably
the signature appearance. That revision's `/ByteRange` leaves 5-21 KB after `/Contents` for the remaining update
objects, cross-reference section and trailer. The page text of the first revision is present and opens. This is an
inference from structure, not a page-by-page comparison. For the 9 prefix cases, the complete copy has the same page
count.

### Case table

Doc_ids come from `documents.jsonl`, matched by `source_copy.sha256`. "Military" is decided from document metadata
only: party designations that carry a service rank (Ex/Col/Lt Col/Maj/Maj Gen/Capt/JWO/MWO/HFO/WO/Cpl/Sep/Nk/Hav/Sub/
Sgt/PO). "Undetermined" means the metadata names no rank. The metadata never records an AFT order, so "military" here
means an Armed Forces service matter; an AFT link is not established from metadata.

| # | doc_id | Case; date | Parties (metadata) | Bytes | `%%EOF` offsets | Bytes after last | Follows | PDFium / declared pages | Complete size from `/ByteRange` (share held) | Military |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | hc-delhi-2025-w-p-c-1019-2025-dlhc010029062025-1-2025-08-05 | W.P.(C) 1019/2025; 2025-08-05 | UoI v. Ex MWO Vijender Singh Teotia | 860,056 | 353541, 353728 | 506,323 | obj 1171 (sig widget) | 17 / 17 | 1,687,604 (51.0%), prefix of `ce55eaab` | yes |
| 2 | hc-delhi-2025-w-p-c-10779-2025-dlhc010490312025-1-2025-07-25 | W.P.(C) 10779/2025; 2025-07-25 | UoI v. Ex Cpl Dilip Kumar Roy | 257,704 | 44428 (linearised) | 213,271 | obj 38 (sig dict) | 8 / 8 | 1,367,722 (18.8%) | yes |
| 3 | hc-delhi-2025-w-p-c-11223-2025-dlhc010513192025-1-2025-07-31 | W.P.(C) 11223/2025; 2025-07-31 | Major Nupur Shekhwat (discharged) v. UoI | 999,304 | 163830, 164015 | 835,284 | obj 139 (sig widget) | 3 / 3 | 1,491,245 (67.0%) | yes |
| 4 | hc-delhi-2025-w-p-c-11227-2025-dlhc010513232025-1-2025-07-31 | W.P.(C) 11227/2025; 2025-07-31 | UoI v. Ex Sep Kartar Singh | 540,608 | 292970, 293155 | 247,448 | obj 321 (sig widget) | 8 / 8 | 1,622,493 (33.3%) | yes |
| 5 | hc-delhi-2025-w-p-c-11300-2025-dlhc010513972025-1-2025-07-31 | W.P.(C) 11300/2025; 2025-07-31 | UoI v. Ex PO EL P Raj Kumar Sah | 1,245,032 | 293223, 293408 | 951,619 | obj 323 (sig widget) | 8 / 8 | 1,622,746 (76.7%) | yes |
| 6 | hc-delhi-2025-w-p-c-11442-2025-dlhc010522202025-1-2025-08-01 | W.P.(C) 11442/2025; 2025-08-01 | UoI v. Col Mukesh Kumar Khattar (Retd) | 241,666 | 207683, 207868 | 33,793 | obj 188 (sig widget) | 4 / 4 | 1,535,623 (15.7%) | yes |
| 7 | hc-delhi-2025-w-p-c-1279-2025-dlhc011044222024-1-2025-08-05 | W.P.(C) 1279/2025; 2025-08-05 | UoI v. Ex MWO HFL Amrit Lal Sekhri | 671,690 | 353541, 353728 | 317,957 | obj 1171 (sig widget) | 17 / 17 | 1,687,604 (39.8%), prefix of `ce55eaab` | yes |
| 8 | hc-delhi-2025-w-p-c-13403-2025-dlhc010633642025-1-2025-09-01 | W.P.(C) 13403/2025; 2025-09-01 | UoI v. Lt Col Devendra Singh (Retd) | 788,410 | 45182 (linearised) | 743,223 | obj 38 (sig dict) | 8 / 8 | 1,372,932 (57.4%) | yes |
| 9 | hc-delhi-2025-w-p-c-13409-2025-dlhc010634592025-1-2025-09-01 | W.P.(C) 13409/2025; 2025-09-01 | UoI v. Capt TS Ashish Chopra Retd | 1,135,506 | 285326, 285511 | 849,990 | obj 313 (sig widget) | 8 / 8 | 1,618,564 (70.2%) | yes |
| 10 | hc-delhi-2025-w-p-c-13815-2025-dlhc010663582025-1-2025-09-24 | W.P.(C) 13815/2025; 2025-09-24 | Jashvir Singh v. UoI | 53,274 | 17014 (linearised) | 36,255 | obj 21 (sig dict) | 1 / 1 | 1,346,828 (4.0%) | undetermined |
| 11 | hc-delhi-2025-w-p-c-1472-2025-dlhc010050772025-1-2025-08-05 | W.P.(C) 1472/2025; 2025-08-05 | UoI v. Ex WO Surendra Kumar Singh | 393,194 | 353541, 353728 | 39,461 | obj 1171 (sig widget) | 17 / 17 | 1,687,604 (23.3%), prefix of `ce55eaab` | yes |
| 12 | hc-delhi-2025-w-p-c-14906-2025-dlhc010732812025-1-2025-09-25 | W.P.(C) 14906/2025; 2025-09-25 | UoI v. Ex Hav Padam Singh Rajput | 196,584 | 47158 (linearised) | 149,421 | obj 40 (sig dict) | 9 / 9 | 1,377,128 (14.3%) | yes |
| 13 | hc-delhi-2025-w-p-c-16646-2024-dlhc010881022024-1-2025-07-17 | W.P.(C) 16646/2024; 2025-07-17 | UoI v. Ex Hav Ram Prakash Singh | 1,048,576 (2^20) | 467616, 467803 | 580,768 | obj 2398 (sig widget) | 35 / 35 | 1,806,406 (58.0%), prefix of `e1eafb46` | yes |
| 14 | hc-delhi-2025-w-p-c-1885-2025-dlhc010071512025-1-2025-08-05 | W.P.(C) 1885/2025; 2025-08-05 | UoI v. Ex WO Dubey Awdhash Narayan | 802,816 | 353541, 353728 | 449,083 | obj 1171 (sig widget) | 17 / 17 | 1,687,604 (47.6%), prefix of `ce55eaab` | yes |
| 15 | hc-delhi-2025-w-p-c-1907-2025-dlhc011067402024-1-2025-08-05 | W.P.(C) 1907/2025; 2025-08-05 | UoI v. HFO Ramanand Saini | 1,519,616 | 353541, 353728 | 1,165,883 | obj 1171 (sig widget) | 17 / 17 | 1,687,604 (90.0%), prefix of `ce55eaab` | yes |
| 16 | hc-delhi-2025-w-p-c-2011-2025-dlhc010076222025-1-2025-08-05 | W.P.(C) 2011/2025; 2025-08-05 | UoI v. JWO Madan Lal Kaushik | 1,445,888 | 353541, 353728 | 1,092,155 | obj 1171 (sig widget) | 17 / 17 | 1,687,604 (85.7%), prefix of `ce55eaab` | yes |
| 17 | hc-delhi-2025-w-p-c-2318-2025-dlhc011080072024-1-2025-07-17 | W.P.(C) 2318/2025; 2025-07-17 | UoI v. Ex Sub Rajender Singh | 524,288 (2^19) | 286406, 286591 | 237,692 | obj 312 (sig widget) | 8 / 8 | 1,614,550 (32.5%) | yes |
| 18 | hc-delhi-2025-w-p-c-3004-2025-dlhc011098562024-1-2025-07-17 | W.P.(C) 3004/2025; 2025-07-17 | UoI v. Ex Nk Kuldeep Singh | 720,896 (11 x 64 KiB) | 467616, 467803 | 253,088 | obj 2398 (sig widget) | 35 / 35 | 1,806,406 (39.9%), prefix of `e1eafb46` | yes |
| 19 | hc-delhi-2025-w-p-c-3525-2025-dlhc010148212025-1-2025-08-07 | W.P.(C) 3525/2025; 2025-08-07 | UoI v. MWO (HFL) Manoj Kumar Singh (Retd) | 466,944 | 301190, 301375 | 165,564 | obj 332 (sig widget) | 9 / 9 | 1,632,046 (28.6%) | yes |
| 20 | hc-delhi-2025-w-p-c-4596-2022-dlhc010111202022-1-2025-08-27 | W.P.(C) 4596/2022; 2025-08-27 | Nidhi Parihar v. UoI | 745,384 | 333639, 333824 | 411,555 | obj 545 (sig widget) | 12 / 12 | 1,669,025 (44.7%) | undetermined |
| 21 | hc-delhi-2025-w-p-c-7153-2025-dlhc010329542025-1-2025-08-28 | W.P.(C) 7153/2025; 2025-08-28 | Maj Gen Devendra Arora (Retd), through his wife, v. UoI | 217,088 | 146326, 146510 | 70,573 | obj 81 (sig widget) | 1 / 1 | 1,474,649 (14.7%) | yes |
| 22 | hc-delhi-2025-w-p-c-990-2025-dlhc011027202024-1-2025-08-05 | W.P.(C) 990/2025; 2025-08-05 | UoI v. Ex Sgt Mukesh Kumar Pandey | 917,504 (14 x 64 KiB) | 353541, 353728 | 563,771 | obj 1171 (sig widget) | 17 / 17 | 1,687,604 (54.4%), prefix of `ce55eaab` | yes |

Full sha256 values, in the same order:

1. `ef700c5dc063a979376585c49565a1d756d1910366f95b5b9ffef27ba2f10ecc`
2. `31e7ddead4a8cc84e734a6797909bd3d05b0a243fa27aa0fa078cbf2ba7af2f0`
3. `610c2bfd2e711c9e4c7024f82c2f787c10c724ebbdedd41c3fa47c13e5d266f0`
4. `33811c34df7484ea4cae74bd2895e405ed8ee082f23c1284f7c2bac1768e4286`
5. `7fbf3e5736d1445b89a800126c6d0cc6fc1e7849d0dc270f1b3f1d24db5f89b0`
6. `1ec6da41fcaabe7c5393fd26dfd937f0b7851c1453af02c4c94601fe48b25c85`
7. `03439ba04b14b9f079f8da49bb6cfe17a9e9af2ae4decf44109096563efffc6d`
8. `b0e55ad712c2d100736ec8ba160afb57ec43545bec8c3225846219d1223ae47e`
9. `fdd7c7ab9012438a72ee658f7b4ad91a89a87456b350f1fa115ddd217eebbb0e`
10. `b2698d44f4d8a3a5527de282d8f3547aa295a09e8639f95e81e967d14697c178`
11. `50ed026f70e7be0aaf287cb6d4b42781b53c09de90348f1559ae456ab192851d`
12. `b76d5486dbea9b3f562ca3ba71a90536016f1d49f6469ecce2ed3d19bbaf432e`
13. `b17da38647e077ffd20a00134695dbbc27d795259c4297736a0591fe82079f47`
14. `fd7076a43faa7fba5d579c13c53901484a50d09787008673b73d70750f19b7b8`
15. `3416aeebaa66be5b6e2ffff63ec69c0ec893746c8fd672f8b13df720ddb5c16e`
16. `2e14a2a0aafdd50ec685c5b860b70155466b63745b2baa6aa5610eb0008c2645`
17. `b4320988beebe7ea24795b73a073f57730517f258abe45d4bc2a17b092ec9f90`
18. `9f299cc2467f2a6ab49d508813fae3da2a79e0bfe39c457cfae27b00a75f55fd`
19. `c038752cf4daddeb5dd4cab31b860720c8130ebccb9f85421b748e2fee54c8de`
20. `9809fac1c6611f508e9ea6218e547671b780068fba627ecf0d5460aa1584b2c7`
21. `b602cdf555e04f1cc39709c798a1837c4b3d6b83e624bc72ce0adc52650a6bac`
22. `ce6748620beeadf66ae07c04d3275d536d5a38af8fe12cd956ffdde809fa08f6`

Complete copies referred to above:

- `ce55eaab30f497c4d5e55f8af4d6f074ddca2789971d438a2467c772ae541e06`
- `e1eafb46003e5324578fe7f60d20008d799b11852d7a60388ad5d2e29d8d8eba`

### Military relevance (metadata only)

- **20 of 22 are Armed Forces service matters by metadata.** In 18 the Union of India is the petitioner against a
  respondent named with a service rank (serving, retired or ex-serviceman). In 2 a named officer is the petitioner
  against the Union of India (#3 Major, discharged; #21 Maj Gen (Retd)).
- **2 are undetermined from metadata**: #10 Jashvir Singh v. UoI and #20 Nidhi Parihar v. UoI.
- **Bench.** All 22 were decided by Delhi High Court division benches presided over by C. Hari Shankar J. (with Om
  Prakash Shukla J., or Ajay Digpaul J. for #13, #17 and #18). DHC7 identifies this bench as the one hearing writs
  against AFT orders.
- **AFT link.** The metadata does not name an AFT order. Whether each writ challenges an AFT order, and whether #10
  and #20 are service matters, needs a reading of the judgment text (item review, per the owner's 2026-12-06
  direction that HC relevance is decided by item review, not keywords).

## 4. Effect on the next build

Rebuilding the MKR-2 full spec with this code would change exactly the 22 records above. For each:

- `source_copy.completeness` becomes `TRUNCATED_AT_SOURCE`;
- `status_axes.source_integrity` becomes `TRUNCATED_AT_SOURCE`.

The S2 conversion record would list the 22 under `PDF_TRUNCATED_AT_SOURCE`, and the v1 validation in S2 would add the
warning code `PUBLISHED_TRUNCATED`. The site would show its "Truncated at source" notice on each. No document is
dropped and no other record changes.

The baseline bundle itself is signed and was not modified. These values take effect at the next build, which is not
run here.

## 5. Recommended follow-ups (not done here)

- **Re-acquisition.** Re-acquire complete copies of the 13 cases with no complete copy in the corpus from the official
  Delhi High Court source. Re-acquisition needs owner approval.
- **Linking the 9 prefix cases.** Link each of the 9 prefix cases to its complete copy (`ce55eaab…`, `e1eafb46…`) as an
  alternate or replacement copy. That is an item-review decision, not a build rule.
- **Digested code inputs.** Add `app/b1/build/build_sample.py` to the digested `CODE_INPUTS` so that a change to its
  record logic also re-runs the build from S1. This is a separate change to the S1 inventory, not made here.
- **Baseline record.** Update F-2 in `MKR2_BASELINE_RECORD.md` once a build with this code has been reviewed.

## 6. Tests

New: `app/kbuild/tests/test_f2_truncation.py` (10 tests).

- **Synthetic PDFs, bytes only:**
  - A complete PDF, a complete PDF with CR/LF, NUL or whitespace padding, and a PDF with a complete incremental
    update are not flagged. The padded case also shows that the window alone would have flagged it.
  - A signature update cut inside `/Contents` is flagged as `INDIRECT_OBJECT 6 0` and still opens in PDFium. A cut
    within 1,024 bytes of the last `%%EOF` is flagged too.
  - `xref`, `trailer`, a `%PDF-` header after the last `%%EOF`, and a file with no `%%EOF` are flagged.
  - Trailing HTML or text junk is `TRAILING_DATA`, not truncation.
  - Classification is a pure function of the bytes.
- **S2 `convert_canonical` over the fixture canonical layout:**
  - The fixture originals are all `COMPLETE_TAIL`, and nothing is flagged.
  - A truncated original is converted (not dropped) with `completeness` and `source_integrity` set to
    `TRUNCATED_AT_SOURCE`, is listed with reason `PDF_TRUNCATED_AT_SOURCE`, keeps `PUBLISHED`, and passes the v1
    contract record rules. The only finding is the `PUBLISHED_TRUNCATED` warning.
  - A trailing-junk original is reported but not changed.
  - Every other document is byte-identical to the unmodified conversion.
  - Two conversions are identical.
  - An unopenable original is still dropped as `PDF_UNOPENABLE` and not flagged.

Full kbuild suite (`python -m pytest -q -p no:cacheprovider tests` from `app/kbuild`, with `PYTHONPATH` covering
`app/kbuild`, `app/contract` and `app/importer`; at most 2 threads): **176 passed** in 4 min 45 s, exit 0. This
includes the 10 new tests and the unchanged real-layout end-to-end test (`test_s3a`), in which nothing is flagged.
