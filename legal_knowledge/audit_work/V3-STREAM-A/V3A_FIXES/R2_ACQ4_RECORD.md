# R2_ACQ4_RECORD: documented re-acquisition of the 7 core statutes from India Code (owner decision of 2026-12-10, (b))

Status: sections 1-4 are committed before any request is sent. The run is recorded in later sections.

- **Branch:** `claude/v3-r2-acq3-a2-documented` (continues after R2-ACQ3 `85c1324a`).
- **Authority:** owner decision 2026-12-10, "Approve all three", item (b), relayed by the coordinator: re-acquire
  documented official copies of the 7 core statutes whose corpus raw files are byte-identical to C5
  `PROVENANCE_UNDOCUMENTED_COPY` registrations, from India Code (already allow-listed), with the R2-ACQ3 method and
  controls. Outcomes: OBTAINED_FOR_COMPARISON_USE (identity + fidelity + provenance established), ON_HOLD, NOT_OBTAINED.
  The site's reuse statement is recorded as observed, with no legal conclusion.
- No Hugging Face write, no push, no ingestion, no PDF committed. Nothing is reclassified; C4 re-derives.
- Store (not in git): `<DATA>/v3-fable/acquisition/r2-acq4-2026-12-10/`, same layout as R2-ACQ3.

## 1. Target list

`R2_ACQ4/TARGETS_ACQ4.csv`, built by `tools/run_acq4.py targets --release <RELEASE> --corpus <DATA>/v3-fable/corpus`.
- **doc_ids:** the 7 named in C4's P1 prep record (`origin/claude/v3-r2-b3-miml-index` `c9ec86d0`,
  `R2_P1_PUBLIC_REFRESH/P1_PREP_RECORD_2026-12-10.md`; dry-run list `now_ineligible`).
- **Raw sha256 and source_url:** from each corpus metadata record. They must equal the row of the committed C10
  `UNIFIED_CORPUS_INVENTORY.csv`. That inventory leaves doc_id empty for the Army Rules, so rows are matched on sha256.
- **C5 class:** from `SOURCE-LIBRARY-C5/registers/source_copy_register.csv`.
- **Release copy:** `<RELEASE>/originals/<sha256>.pdf` (mkr2c tree), re-hashed.

| # | doc_id | Corpus raw sha256 (12) | Bytes | India Code bitstream | C5 copy (PROVENANCE_UNDOCUMENTED_COPY) |
|---|---|---|---:|---|---|
| 1 | act-army-1950 | e47a4265813e | 733,498 | 71a1fbdd-... | C5-SRC-P0-ARMY-ACT-1950-INDIACODE~C1 |
| 2 | rules-army-rules-1954 | 48f52219121b | 1,525,458 | a7bf1768-... | C5-SRC-P0-ARMY-RULES-1954-INDIACODE~C1 |
| 3 | act-armed-forces-tribunal-2007 | 665863d1abb8 | 334,417 | ffb6dad9-... | C5-SRC-P0-AFT-ACT-2007-INDIACODE~C1 |
| 4 | act-armed-forces-tribunal-2007-hi | 48f57c81bbc1 | 600,088 | 6a9895ac-... | C5-SRC-P0-AFT-ACT-2007-INDIACODE~C2 |
| 5 | act-bnss-2023 | 572c79880b9f | 2,872,470 | 73f93470-... | C5-SRC-P0-BNSS-2023-INDIACODE~C1 |
| 6 | act-bsa-2023 | 554b2b4ae3d9 | 642,831 | fa0f7526-... | C5-SRC-P0-BSA-2023-INDIACODE~C1 |
| 7 | act-the-tribunals-reforms-act-2026 | be619533e457 | 637,026 | 6a3e7da4-... | C5-SRC-P0-TRA-2026~C1 |

The Army Rules 1954 source is India Code's own record of the Rules (the corpus crawler's URL), so no MoD request is needed.

## 2. Configuration

No change. India Code (`indiacode.gov.in`) is already allow-listed, with its robots exception. There is no item-scope
mechanism for India Code: the script fetches only the 7 bitstream UUIDs above, and their own bundle and item records.
`backend.indiacode.gov.in` stays off the list. The archive scopes are unchanged at 31.

## 3. Controls

All requests go through `R2_ACQ/tools/acquire_r2.py` unchanged (see R2_ACQ3_RECORD section 3). For each target:
1. The bitstream record (name, sizeBytes, checkSum).
2. The bitstream's bundle with its item embedded. If the item is not embedded, the bundle's own item link
   (`/server/api/core/bundles/<uuid>/item`).
3. The content, only if the bundle is ORIGINAL.

**Fidelity.** Where the bytes differ from the corpus raw file, the comparison uses the R2-ACQ method
(`R2_ACQ/tools/analyse_b4.py`):
- trailer `/ID` normalised;
- the India Code stamp removed (the prepended `q` stream and the appended `(IndiaCode) Tj` stream of each page);
- the remaining page content streams, image streams and text layer compared.

Both hashes are recorded. The comparison is in memory; no text is written.

**Reuse.** No new request. The India Code statement is the one R2-ACQ3 observed the same day (`REUSE_ACQ3.csv`): the
site served only a JavaScript shell to this client.

## 4. Plan and dry run (before the run)

| Host | Planned maximum requests | Plan file |
|---|---:|---|
| indiacode.gov.in | 33 (robots.txt up to 5 tries; per target at most 4 metadata/content requests) | `PLAN_INDIACODE.csv` |
| **Total maximum** | **33** (cap 150 per store) | `PLAN_COUNTS.json` |

Expected document bytes are about 7.3 MB.

Dry run (`DRY_RUN.jsonl`, no network):
- 21 `WOULD_FETCH`, all on the 7 bitstreams.
- Negative checks, all refused: backend.indiacode.gov.in (not allow-listed), plain http, indiankanoon.org and
  scconline.com (blocked).
