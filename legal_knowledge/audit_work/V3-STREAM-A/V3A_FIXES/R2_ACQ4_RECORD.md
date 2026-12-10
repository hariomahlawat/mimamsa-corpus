# R2_ACQ4_RECORD: documented re-acquisition of the 7 core statutes from India Code (owner decision of 2026-12-10, (b))

Status: sections 1-4 were committed in `02db6380` before any request was sent. Sections 5-9 record the run.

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

## 5. The run

- **Run window:** 2026-12-10 07:10:36 to 07:14:39 UTC (12:40 to 12:44 IST). India Code is not configured `heavy`.
- **Requests:** 26 to indiacode.gov.in, the only host contacted (planned maximum 33).
  - robots.txt: HTTP 500 on all 5 tries (as in R4 and R2-ACQ3); the existing config exception applies.
  - Then, for each of the 7 targets: bitstream record, bundle with embedded item, and content.
  - Every bundle embedded its item, so no `I-xxd` request was needed.
- **Bytes:** 8,312,268. **Store:** 8.1 MB. E: had 17.6 GiB free before and after.
- **No blocks:** no CAPTCHA, login, paywall or block.
- **Bundles:** every bitstream sits in the ORIGINAL bundle of the expected India Code item (`RESULTS_ACQ4.csv`: item
  uuid, handle, title).

## 6. Results per target

**Fidelity.** All 7 re-fetched files are **byte-identical to the corpus raw file** (same sha256 as on 2026-11-21).
- No watermark- or `/ID`-stripped comparison was needed.
- The stripped-comparison code in `build_acq4_record.py` was therefore not exercised.
- This time India Code's stamped output did **not** vary per download (contrast R2-ACQ B4, where two fetches differed
  only in the trailer `/ID`).

**Stamped files.** For every target the bitstream record lists a smaller size and a different MD5 than the bytes served.
For example, the Army Act is listed as `a1950-46.pdf`, 615,644 bytes, MD5 `0ae0daa2...`, but 733,498 bytes are served.
India Code stamps its files with an "IndiaCode" watermark on download, and both the corpus raw and the re-fetch are
that stamped output. The deposited (unstamped) bitstream cannot be obtained through the public API. Recorded, not
resolved.

**Identity** (`IDENTITY_ACQ4.json`): read by the producer, an agent and not a human reviewer, from page-1 images
(80 dpi) of the stored bytes, together with the India Code item record. Identity only, not authenticity or currency.

| # | doc_id | Instrument read (page image + item record) | Re-fetch sha256 (12) | Byte-identical to corpus raw | Outcome |
|---|---|---|---|---|---|
| 1 | act-army-1950 | The Army Act, 1950 [Act No. 46 of 1950] (As on 21 July 2025); item 123456789/496203 | e47a4265813e | yes | OBTAINED_FOR_COMPARISON_USE |
| 2 | rules-army-rules-1954 | Army Rules, 1954 (S.R.O. 484 of 27-11-1954), India Code compilation; item 123456789/509254 | 48f52219121b | yes | OBTAINED_FOR_COMPARISON_USE |
| 3 | act-armed-forces-tribunal-2007 | The Armed Forces Tribunal Act, 2007 (Act No. 55 of 2007) [As on 1 Sept 2026]; item 123456789/496204 | 665863d1abb8 | yes | OBTAINED_FOR_COMPARISON_USE |
| 4 | act-armed-forces-tribunal-2007-hi | Hindi text of the AFT Act 2007 (same item; file H2007-55.pdf) | 48f57c81bbc1 | yes | OBTAINED_FOR_COMPARISON_USE |
| 5 | act-bnss-2023 | The Bharatiya Nagarik Suraksha Sanhita, 2023 (Act No. 46 of 2023) [As on 6 Oct 2025]; item 123456789/496550 | 572c79880b9f | yes | OBTAINED_FOR_COMPARISON_USE |
| 6 | act-bsa-2023 | The Bharatiya Sakshya Adhiniyam, 2023 (Act No. 47 of 2023) [As on 6 Oct 2025]; item 123456789/496549 | 554b2b4ae3d9 | yes | OBTAINED_FOR_COMPARISON_USE |
| 7 | act-the-tribunals-reforms-act-2026 | Gazette Extraordinary Pt II s.1 No.31, 13-08-2026 (CG-DL-E-13082026-275447): Tribunals Reforms Act 2026, No. 17 of 2026; item 123456789/620683 | be619533e457 | yes | OBTAINED_FOR_COMPARISON_USE |

Totals: **OBTAINED_FOR_COMPARISON_USE 7**, ON_HOLD 0, NOT_OBTAINED 0.

**Observations, not resolved:**
- **TRA item linkage:** the TRA 2026 item carries the AFT Act's `act_id`. It is recorded as served.
- **Consolidated texts:** items 1, 3, 5 and 6 are India Code consolidated texts "as on" the dates shown. They are not
  the as-enacted Gazette texts.

**Reuse (as observed; no legal conclusion):** `REUSE_NOT_RESOLVED_NO_STATEMENT_OBSERVED`.
- No new request was made. R2-ACQ3 found, the same day, that India Code's home page and `/info/end-user-agreement`
  served only a JavaScript shell (`REUSE_ACQ3.csv`).
- None of the 7 item records carries a `dc.rights` field.
- Under the owner decision this does not block comparison use. It is not a reuse or republication determination.

## 7. Access markings

All pages were scanned (`FILES_ACQ4.csv`). Hits appear only in operative statutory text, so none is an access marking:

| File | Word found | Context |
|---|---|---|
| Army Rules | "secret" | p.127, evidence "of a secret or top secret nature" (in camera) |
| BSA | "Confidential" | s.134, confidential communication with legal adviser |
| BNSS | "secret" | wrongful confinement in secret |
| BNSS and Army Act | "restricted" | sentence "restricted to the remainder" |

Nothing was ingested.

## 8. Committed files (`R2_ACQ4/`)

| File | Content |
|---|---|
| `tools/run_acq4.py` | Target list, plan, dry run and live run, through `R2_ACQ/tools/acquire_r2.py` unchanged |
| `tools/build_acq4_record.py` | Manifests, the fidelity comparison (byte, trailer `/ID`, watermark-stripped) and `--check` |
| `TARGETS_ACQ4.csv`, `PLAN_INDIACODE.csv`, `PLAN_COUNTS.json`, `DRY_RUN.jsonl` | Committed before the run |
| `RUN_INDIACODE.jsonl` | Live step results with bitstream, bundle and item records |
| `IDENTITY_ACQ4.json` | Identity read from page images (agent) |
| `REQUEST_LOG_ACQ4.csv`, `RESPONSES_ACQ4.jsonl` | All 26 requests; full headers (Set-Cookie redacted), md5 and sha256 of every response |
| `FILES_ACQ4.csv`, `RESULTS_ACQ4.csv` | Per file and per target |
| `STORE_SHA256SUMS`, `SHA256SUMS` | Store and folder checksums |

Store (not in git): `<DATA>/v3-fable/acquisition/r2-acq4-2026-12-10/`. It holds 7 PDFs under `raw/indiacode.gov.in/`
(never modified), `provenance/`, `index/`, the logs and `cookies/` (never committed).

## 9. Tests, assumptions, open items

**Tests.**
- Command: `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q` over the R2-ACQ, R2-ACQ2, R2-ACQ3 and
  R2-ACQ4 scope modules and `tests/test_crawler_security.py`.
- Result: **34 passed**. That includes the new `test_legal_audit_v3_r2_acq4_scope.py` (4 tests), which checks:
  - the 7 targets;
  - inventory URL and size;
  - the C5 undocumented class;
  - no host or scope added;
  - plan and dry run limited to the 7 bitstreams.
- `build_acq4_record.py --check`: 7 files, 0 re-hash failures.

**Assumptions.**
- The corpus raw file is compared through the mkr2c release original with the same sha256. The C10 inventory names
  `data/raw/indiacode/<yyyy>/<sha256>.pdf` for each.
- "Identity" is the instrument as served by India Code, consolidated where so labelled.

**Left open.**
- **C4:** the 7 statutes can return to the public comparison set as documented-retrieval rows (`RESULTS_ACQ4.csv`).
- **Owner:** permitted reuse is still unresolved as observed; this matters only for use beyond comparison.
- **Coordinator:** screening and upload under ADR-0004, and the push. None was done here.
