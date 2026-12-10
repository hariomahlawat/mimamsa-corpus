# R2_ACQ2_RECORD: remaining 1958-1972 Army Rules Gazettes (owner decision of 2026-12-10)

Status: sections 1-4 were committed in `04682204` before any request was sent. Sections 5-9 record the run.

- **Branch:** `claude/v3-r2-acq2-gazettes`. **Base:** replacement r2 `32703e75`.
- **No finding is closed and nothing is reclassified.** C4 re-derives its runs from these files.
- **Authority:** owner decision 2026-12-10, "Approve targeted acquisition of the remaining 1958–1972 public Gazette
  instruments under existing acquisition and provenance controls". Nothing else is authorised by this package.
- No Hugging Face write, no push. Nothing is added to the corpus, the MIML comparison set or any index.
- Store (not in git): `<DATA>/v3-fable/acquisition/r2-acq2-2026-12-10/`, same layout as R2-ACQ.

## 1. Target list (fail closed)

Rule (`R2_ACQ2/tools/run_acq2.py targets`): every Gazette of India item dated 1958-1972 that
- C13 pinned for the Army Rules chain (`C13-A7-ACQUISITION/acquisition/TARGETS_C13.csv`, rows `C13-G2-acq03-*`,
  pins in `allowlist/ARCHIVE_ITEM_NODES.csv`),
- C9 records as `NOT_HELD` (`C9-LEGAL-EVIDENCE/STATUTORY/acquisition_reconciliation.csv`), and
- R2-ACQ did not obtain (`R2_ACQ/C1C2_RESULTS.csv`).

Result: 13 targets, exactly the items R2-ACQ listed as remaining. Full rows: `R2_ACQ2/TARGETS_ACQ2.csv`.

| # | archive.org item | C13 target | C9 row / instrument | Committed description (C13, from OCR; unverified) |
|---|---|---|---|---|
| 1 | in.gazette.central.w.1958-12-13.95784 | C13-G2-acq03-037-c2 | C9-ACQ-063 / I-AR-AMD-038 | Army Rules amendment of r.187(1) item (r), dated 28-11-1958 |
| 2 | in.gazette.central.w.1958-12-27.95984 | C13-G2-acq03-038-c2 | C9-ACQ-064 / I-AR-AMD-039 | Army Rules amendments of r.95, dated 12-12-1958 |
| 3 | in.gazette.central.w.1959-12-12.90633 | C13-G2-acq03-039-c2 | C9-ACQ-065 / I-AR-AMD-040 | Army Rules amendments, 1959 |
| 4 | in.gazette.central.w.1960-10-22.88377 | C13-G2-acq03-012-b2 | C9-ACQ-046 / I-AR-AMD-004 | S.R.O. 351 dated 07-10-1960, Army (Third Amendment) Rules 1960 |
| 5 | in.gazette.central.w.1964-03-07.83271 | C13-G2-acq03-040-c2 | C9-ACQ-066 / I-AR-1954 | any r.187 amendment (issue to check) |
| 6 | in.gazette.central.w.1964-03-14.83272 | C13-G2-acq03-041-c2 | C9-ACQ-067 / I-AR-1954 | any r.187 amendment (issue to check) |
| 7 | in.gazette.central.w.1964-03-21.83273 | C13-G2-acq03-042-c2 | C9-ACQ-068 / I-AR-1954 | any r.187 amendment (issue to check) |
| 8 | in.gazette.central.w.1964-03-30.83284 | C13-G2-acq03-043-c2 | C9-ACQ-069 / I-AR-1954 | any r.187 amendment (issue to check) |
| 9 | in.gazette.central.w.1964-04-04.83285 | C13-G2-acq03-044-c2 | C9-ACQ-070 / I-AR-1954 | any r.187 amendment (issue to check) |
| 10 | in.gazette.central.w.1967-01-07.73211 | C13-G2-acq03-002-b1 | C9-ACQ-036 / I-AR-AMD-013 | unknown Army Rules amendment ("further to amend the Army Rules, 1954") |
| 11 | in.gazette.central.w.1967-12-16.75707 | C13-G2-acq03-003-b1 | C9-ACQ-037 / I-AR-AMD-041 | unknown Army Rules amendment |
| 12 | in.gazette.central.w.1970-01-17.63332 | C13-G2-acq03-006-b1 | C9-ACQ-040 / I-AR-AMD-044 | unknown Army Rules amendment |
| 13 | in.gazette.central.w.1972-02-19.59085 | C13-G2-acq03-007-b1 | C9-ACQ-041 / I-AR-AMD-045 | Army (First Amendment) Rules 1972 |

**Owner candidates, not fetched** (`R2_ACQ2/OWNER_CANDIDATES_ACQ2.csv`): committed 1958-1972 Army Rules / Army Act
rows that are NOT_HELD but carry no pinned public locator. Finding one would need open-ended discovery, which this
package does not do.
- C9-ACQ-134: Repealing and Amending Act 1960 (58 of 1960).
- C9-ACQ-135: Army Rules E-7 (7(E)) of 1960.
- C9-ACQ-137: "S.R.O. 34 dated 5-6-1963", listed in Gazette notes (if a distinct instrument).

## 2. Configuration change

`config/sources.yaml`, `sources.archive.item_scopes`: 13 entries added (identifier, file, md5, size), copied from
`ARCHIVE_ITEM_NODES.csv` and checked equal by script and by test. `allowed_hosts` is unchanged (`archive.org`
only; no storage node, no wildcard). `crawler.config.check_config` gives 0 errors and the same 3 warnings on the
base config and on the changed config.

## 3. Controls

All requests go through `R2_ACQ/tools/acquire_r2.py` **unchanged** (with the R4 helper it extends): HTTPS only,
allow-list and blocked hosts, robots.txt obeyed, at least 2.5 s between requests to one host, backoff 4/8/16/32 s
with at most 5 tries, the config User-Agent with no From header and no e-mail, egazette TLS pins, a CAPTCHA or login
page stops the source, 150 requests per store, 200 MB per file, and a 10 GiB floor on E:. Storage nodes are reached
only for `/<n>/items/<identifier>/<file>` of a scoped item, and only on a node that `archive.org/metadata/<id>`
named in this run.

`R2_ACQ2/tools/run_acq2.py` adds only the following:
- the target list;
- the plan;
- a 1 GiB cap on the store;
- a check that the live metadata md5 and size equal the pin before a node is contacted;
- the egazette sequence, which uses the public "Search by Gazette Category" form: Weekly, Part II-Section 4, one
  issue date at a time. If that finds no row, the same date is searched with any part.
- An egazette PDF is fetched only when `ViewPDF.aspx` names a file ending in the target's own numeric id.

## 4. Plan and dry run (before the run)

Free space before the run: E: 17.60 GiB (floor 10 GiB). Expected document bytes: 25,561,540, the pinned sizes
twice. That is far below the 1 GiB stop.

| Host | Planned maximum requests | Plan file |
|---|---:|---|
| archive.org | 14 (robots.txt and 13 metadata calls) | `PLAN_ARCHIVE.csv` |
| storage nodes named live by the metadata API | 26 (at most 13 robots.txt and 13 PDFs) | `PLAN_ARCHIVE.csv` |
| egazette.gov.in | 98 (robots.txt, 6 session steps, then per target at most 2 searches, 2 download-button and ViewPDF pairs, and 1 PDF) | `PLAN_EGAZETTE.csv` |
| **Total maximum** | **138** (under the 150 per-store cap) | `PLAN_COUNTS.json` |

Dry run (`DRY_RUN.jsonl`, no network):
- 52 `WOULD_FETCH`.
- 13 storage-node URLs `REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA`, as intended before the metadata names a node.
- Negative checks, all refused: an unscoped item (1978) on a node; egazette.nic.in; indiankanoon.org; plain http.

## 5. The run

- **Run window:** 2026-12-10 01:38:20 to 01:43:34 UTC, which is 07:08 to 07:13 IST, outside Indian working hours.
- **Requests:** 99 in total. No retry was needed.
- **Free space:** E: had 17.60 GiB free before the run and 17.58 GiB after.
- **Store size:** 27 MB. The 1 GiB stop was never near.
- **No blocks:** no CAPTCHA, login, paywall or block was met on any host.

| Host | Requests | Bytes | Planned maximum | Notes |
|---|---:|---:|---:|---|
| archive.org | 14 | 59,413 | 14 | robots.txt (200, obeyed: only `/control/` and `/report/` are disallowed); 13 metadata calls |
| 12 storage nodes | 25 | 12,782,606 | 26 | 12 robots.txt (all 404) and 13 PDFs. Every node was named live by the metadata API; ia803106 served two items |
| egazette.gov.in | 60 | 14,416,116 | 98 | robots.txt (404), 6 session steps, 14 searches, 13 download-button post-backs, 13 ViewPDF.aspx, 13 PDFs |
| **Total** | **99** | **27,258,135** | **138** | |

Every node request was for the exact item path of a scoped item.

**Before any node was contacted:** the live metadata md5 and size equalled the pin for all 13 items.

**Deviation: one extra search (83284).** "Weekly, Part II-Section 4, 30-Mar-1964" returned "No Gazette Found". The
planned fallback, any part on the same date, listed one row, labelled Part II-Section 4.
- The page image shows that issue is an **Extraordinary** Part II-Section 4 (Monday, 30-03-1964).
- This was within the plan's 2 searches per target.

**Not deviations:**
- Every `ViewPDF.aspx` named the target's own numeric id, so no row was skipped.
- No HTML response was filed under `raw/`: the button post-backs and `ViewPDF.aspx` are discovery requests, stored
  under `index/`.

Official file names (e.g. `WriteReadData/1960/O-1963-1960-0042-88377.pdf`) are in `RESULTS_ACQ2.csv`. They have a
Last-Modified of 08 to 11 March 2013. The `WriteReadData/<year>/<id>.pdf` URLs that returned 404 in C13 are not the
current paths, as R2-ACQ found.

## 6. Results per target

Every one of the 13 items was obtained twice:
- from the archive.org storage node: md5 and size equal the pin and the live metadata;
- from egazette.gov.in's official `WriteReadData` file, found through the public category search: md5 and size
  equal the pin.

The two responses have the same sha256 for every item. Each item was stored once, and its provenance file records
both sightings. Byte-identical: 13 of 13.

**Identity** (`RESULTS_ACQ2.csv`, `identity_evidence`):
- Read by the producer, an agent and not a human reviewer, from page images rendered from the stored bytes (110 dpi,
  300 dpi for one detail) and viewed.
- The text layer agrees.
- File names were not used.
- This is instrument identity only. It is not an authenticity, commencement or currency finding.

| # | Target | Outcome | Instrument read from the page image | C4 targets it may resolve (candidates; C4 re-derives) |
|---|---|---|---|---|
| 1 | 1958-12-13.95784 | OBTAINED | Gazette No.49, 13-12-1958, Pt II s.4, p.229: S.R.O. 397 of 28-11-1958, s.191 AA; r.187(1) item (r) substituted. No short title | T04, T11 (only for runs on r.187) |
| 2 | 1958-12-27.95984 | OBTAINED | Gazette No.51, 27-12-1958, Pt II s.4, p.238: S.R.O. 407, printed "dated 28th Dec. 1958", which is after the issue date (as printed; C13 OCR said 12-12-1958; not resolved); r.95(1), (2). No short title | T04, T11 |
| 3 | 1959-12-12.90633 | OBTAINED | Gazette 12-12-1959, Pt II s.4, p.209: S.R.O. 348 of 26-11-1959, s.191 AA ("Commander-in-Chief" replaced by "Chief of the Army Staff"; r.27(3)). Same page: S.R.O. 349 (s.8 AA; cancels S.R.O. 258/1956) and S.R.O. 350 (Disposal of Private Property Rules 1953, r.24(c)) | T04, T11; T05 for S.R.O. 350/1959, which the R4 India Code copy cites |
| 4 | 1960-10-22.88377 | OBTAINED | Gazette No.42, 22-10-1960, Pt II s.4, p.203: S.R.O. 351 of 07-10-1960, Army (Third Amendment) Rules 1960, table below r.13 | T04, T11 |
| 5 | 1964-03-07.83271 | IDENTITY_UNVERIFIED | Issue identified (No.10, 07-03-1964, Pt II s.4): S.R.O. 74 Navy (Pension) Regulations 1964 and S.R.O. 75-86 (Cantonments). **No Army Rules / Army Act instrument** | none |
| 6 | 1964-03-14.83272 | IDENTITY_UNVERIFIED | Issue identified (No.11, 14-03-1964, Pt II s.4): S.R.O. 88-95. **No Army Rules / Army Act instrument** | none |
| 7 | 1964-03-21.83273 | IDENTITY_UNVERIFIED | Issue identified (No.12, 21-03-1964, Pt II s.4): S.R.O. 96-111. **No Army Rules / Army Act instrument** | none |
| 8 | 1964-03-30.83284 | IDENTITY_UNVERIFIED | Issue identified (Extraordinary No.10, 30-03-1964, Pt II s.4): S.R.O. 11-E to 13-E (Cantonments). **No Army Rules / Army Act instrument** | none |
| 9 | 1964-04-04.83285 | IDENTITY_UNVERIFIED | Issue identified (No.14, 04-04-1964, Pt II s.4): S.R.O. 133-148. **No Army Rules / Army Act instrument** | none |
| 10 | 1967-01-07.73211 | OBTAINED | Gazette 07-01-1967, Pt II s.4, p.4: S.R.O. 8 (22-12-1966), Army (Amendment) Rules 1966, App. I Form No. 1 | T15, T26 |
| 11 | 1967-12-16.75707 | OBTAINED | Gazette 16-12-1967, Pt II s.4, p.292: S.R.O. 386 (02-12-1967), short title printed "Army (Amendment) Rules, 1957" [sic], App. I Forms 1 and II. Same issue: S.R.O. 385, Territorial Army (Fourth Amendment) Rules 1967 | T15, T26; T16 for S.R.O. 385 |
| 12 | 1970-01-17.63332 | OBTAINED | Gazette 17-01-1970, Pt II s.4, p.9: S.R.O. 24 (03-01-1970), Army (2nd Amendment) Rules 1969, App. I Forms I and II, question 7 | T15, T26 |
| 13 | 1972-02-19.59085 | OBTAINED | Gazette No.8, 19-02-1972, Pt II s.4, p.49: S.R.O. 41 (09-12-1971), Army (First Amendment) Rules 1972, App. IV Forms 1 and 2 notes | T02, T26 |

Totals:
- OBTAINED: 8
- IDENTITY_UNVERIFIED: 5
- NOT_OBTAINED: 0

The 5 IDENTITY_UNVERIFIED are the 1964 issues.
- Their bytes are obtained, pin-verified and byte-identical on both hosts, and the Gazette issue is identified.
- But the C13 candidate ("any r.187 amendment") is not borne out.
- A regex over the text layer of every page finds no "section 191 of the Army Act", no "Army Rules, 1954" and no
  "section 8 of the Army Act". The page-1 images agree.
- They are recorded as IDENTITY_UNVERIFIED with reason NO_ARMY_RULES_INSTRUMENT_FOUND, rather than as a target
  instrument.
- An instrument on a page whose OCR failed cannot be excluded from the text layer alone. Only page 1 of each issue
  was image-checked; for 83271 that is 1 of 200 pages.

## 7. Access markings

Every page of all 13 PDFs was scanned for restricted, for official use only, confidential, secret and not for
publication (`FILES_ACQ2.csv`).
- **12 files:** no hits.
- **83271 (Navy (Pension) Regulations 1964, Gazette of 07-03-1964):**
  - "CONFIDENTIAL" is printed as a caption on blank form specimens in the Regulations' appendices (pp.72-137 of the
    file).
  - "restricted" appears twice in ordinary body text.
  - The page image checked (p.72) shows a printed Gazette page ("THE GAZETTE OF INDIA: MARCH 7, 1964", Part II).
    These are form captions inside a published Gazette, not an access marking of the document.
  - This was an agent check. Because the file is off-target (item 5) and carries those captions, the
    **recommendation is not to ingest 83271** unless the owner decides otherwise.
- Nothing was ingested.

## 8. Committed files (`R2_ACQ2/`)

| File | Content |
|---|---|
| `tools/run_acq2.py` | Target list, plan, dry run, live run (archive and egazette). Uses `R2_ACQ/tools/acquire_r2.py`, `aspnet_form.py` and `egazette_rows.py` unchanged |
| `tools/build_acq2_record.py` | Builds the manifests below; `--check` re-hashes every stored file |
| `TARGETS_ACQ2.csv`, `OWNER_CANDIDATES_ACQ2.csv` | Target list with identifier sources; owner candidates not fetched |
| `PLAN_ARCHIVE.csv`, `PLAN_EGAZETTE.csv`, `PLAN_COUNTS.json`, `DRY_RUN.jsonl` | Plan and dry run (committed before the run) |
| `RUN_ARCHIVE.jsonl`, `RUN_EGAZETTE.jsonl` | Live step results (egazette search rows included) |
| `REQUEST_LOG_ACQ2.csv` | All 99 requests, robots.txt included, in the V3 Fable log format |
| `RESPONSES_ACQ2.jsonl` | Full response headers and request headers (cookie values left out), with md5 and sha256 of every response. Set-Cookie values are redacted. The cookie `path` attribute egazette sends shows a server-side Windows path; that is the server's, not ours |
| `FILES_ACQ2.csv` | One row per stored PDF: hashes, size, pages, every source URL, times, ETag, Last-Modified, pin check, Army wording pages, access-marking scan |
| `RESULTS_ACQ2.csv` | One row per target: both copies, pin checks, byte comparison, outcome, identity evidence, C4 candidates |
| `STORE_SHA256SUMS` | sha256 of every file in the held store except `cookies/` |
| `SHA256SUMS` | Checksums of this folder |

Store (not in git): `<DATA>/v3-fable/acquisition/r2-acq2-2026-12-10/`.
- `raw/<host>/<sha256>.pdf`: 13 PDFs, original bytes, never modified.
- `provenance/<sha256>.json`: 13 files, each with 2 sightings (node and egazette) and the full response headers.
- `index/`: robots, metadata and form pages.
- `request_log.csv`, `responses.jsonl`, `fetch_state.json`.
- `cookies/`: never committed.

PDFs are not committed.

## 9. Tests, assumptions, open items

**Tests.**
- `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/test_legal_audit_v3_r2_acq_scope.py tests/test_legal_audit_v3_r2_acq2_scope.py tests/test_crawler_security.py`
  gives **23 passed**: 5 R2-ACQ scope tests, 7 new R2-ACQ2 tests and 11 crawler-security tests. R2_ACQ_RECORD gives
  16 passed for the R2-ACQ and security modules; that base figure was not re-run here.
- The one edit to an existing test is in `test_config_scopes_are_items_not_hosts`:
  - `len(scopes) == 9` becomes `== 22`.
  - It is still an exact count, not weakened.
  - The new module pins the exact 22-item set and each new pin against `ARCHIVE_ITEM_NODES.csv`.
  - That test is an R2-ACQ producer test, not a Codex oracle.
- `python -I R2_ACQ2/tools/build_acq2_record.py --root <DATA>/v3-fable/acquisition/r2-acq2-2026-12-10 --check`
  gives 13 files and 0 re-hash failures.
- `check_config` on the base config and on the changed config gives 0 errors and the same 3 warnings.

**Assumptions (fail closed).**
- **Target rule.** "Identified in committed records as not yet held" was read as: C13 pinned item, C9 `NOT_HELD`,
  and not obtained by R2-ACQ. The 1964 issues were kept as targets because C13 and C9 list them (and R2-ACQ named
  them as remaining), although their committed description was only "any r.187 amendment".
- **Owner candidates.** C9-ACQ-134, -135 and -137 have no pinned locator. They were not searched for; finding them
  would be open-ended discovery.
- **C4 mapping.** The C4 targets listed are subject matches against the target descriptions only. T04 and T11 are
  IDENTIFY_FIRST targets, so they need the MIML locator to confirm. No classification was changed.
- **Printed anomalies** were recorded as printed, not corrected:
  - S.R.O. 407 is printed with a date after its issue;
  - "1957" is printed in the 1967 short title;
  - "Army Rules, 1950" is printed in S.R.O. 351/1960.

**Left open.**
- C4: re-derive T02, T04, T05, T11, T15, T16 and T26 runs from these files, together with the 9 R2-ACQ files.
- Owner: whether to pursue C9-ACQ-134, -135 and -137.
- Owner: whether 83271 (off-target; form captions "CONFIDENTIAL") should be ingested at all. The recommendation is
  no.
- Owner: whether the other four 1964 issues, which hold no Army Rules instrument, should be kept as context only.
- Coordinator: screen the store and upload under ADR-0004. Neither the HF upload nor the push was done here.
