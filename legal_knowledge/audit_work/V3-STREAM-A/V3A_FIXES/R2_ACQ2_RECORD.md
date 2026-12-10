# R2_ACQ2_RECORD: remaining 1958-1972 Army Rules Gazettes (owner decision of 2026-12-10)

Status: PLAN AND DRY RUN (written before any request was sent). The results section is added after the run.

- **Branch:** `claude/v3-r2-acq2-gazettes`. **Base:** replacement r2 `32703e75`.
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
