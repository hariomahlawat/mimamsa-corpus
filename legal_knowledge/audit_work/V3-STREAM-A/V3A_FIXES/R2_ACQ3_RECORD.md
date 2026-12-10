# R2_ACQ3_RECORD: documented re-acquisition of the 10 A2 instruments (owner decision of 2026-12-10, P2)

Status: sections 1-4 are committed before any request is sent. The run is recorded in later sections.

- **Branch:** `claude/v3-r2-acq3-a2-documented`. **Base:** `origin/claude/v3-r2-acq2-gazettes` `05620f45` (on r2 `32703e75`).
- **Authority:** owner decision 2026-12-10, "Re-acquire and fix" (proposal P2 of
  `R2_GATE_PRECHECK_MKR2C/GATE_PRECHECK_FINDINGS_CLASSIFICATION_2026-12-10.md`, branch `claude/v3-r2-b3-miml-index`
  `d1444ac9`), with the owner's conditions of the same day: for each instrument establish **identity, fidelity,
  provenance and permitted reuse**; where any of the four is unresolved the copy is **ON_HOLD**, not OBTAINED-for-use.
  For reuse, record what the source site itself states (URL, retrieval time), without a legal conclusion.
- No Hugging Face write, no push, no ingestion. Nothing is added to the corpus, the MIML comparison set or any index.
  No finding is closed and nothing is reclassified; C4 re-derives.
- Store (not in git): `<DATA>/v3-fable/acquisition/r2-acq3-2026-12-10/`, same layout as R2-ACQ / R2-ACQ2.

## 1. Target list

`R2_ACQ3/TARGETS_ACQ3.csv` (built by `tools/run_acq3.py targets --release <RELEASE>`), the 10 release doc_ids named in
the brief. `<RELEASE>` is the mkr2c release tree (`B-20261208-mkr2c-78d21136/S7/release`); every release copy in
`<RELEASE>/originals` was re-hashed and equals the sha256 in `V3-STREAM-A/P2/ROUTE_A_REGISTER.jsonl`.

| # | Release doc_id | Release sha256 (12) | Documented route | Locator / pin source |
|---|---|---|---|---|
| 1 | act-the-army-amendment-act-1992-no-37-of-1992-act-37-of-1992-f1e69a74 | f1e69a7415e3 | India Code REST API | item `ad6815b1-...`, bitstream `8ce21d84-...` (PILOT-01 S-STAT-009); fallback e-Gazette Extraordinary Pt II s.1, 07-Sep-1992 |
| 2 | notification-army-second-amendment-rules-1961-s-r-o-1-1961 | b76bf4aac230 | e-Gazette + archive.org | in.gazette.central.w.1962-01-06.85365 (ACQ-02 snapshot) |
| 3 | notification-army-amendment-rules-1964-s-r-o-126-1964 | cce0d06e8624 | e-Gazette + archive.org | in.gazette.central.w.1964-03-28.83274 (ACQ-02) |
| 4 | notification-army-2nd-amendment-rules-1965-s-r-o-215-1965 | be7fefc96676 | e-Gazette + archive.org | in.gazette.central.w.1965-07-03.79361 (ACQ-01) |
| 5 | notification-army-amendment-rules-1968-ordinal-blank-as-printed-s-r-o-5-1968 | 5126efa258a7 | e-Gazette + archive.org | in.gazette.central.w.1969-01-11.68677 (ACQ-02) |
| 6 | notification-army-amendment-rules-1979-s-r-o-188-1979 | 7edc4de1f9a7 | e-Gazette + archive.org | in.gazette.central.w.1979-07-28.46533 (ACQ-01) |
| 7 | notification-army-amendment-rules-1982-s-r-o-246-1982 | d283767e9150 | e-Gazette + archive.org | in.gazette.central.w.1982-11-13.41015 (ACQ-02) |
| 8 | notification-army-amendment-rules-1987-s-r-o-169-1987 | eaa233f8c70a | e-Gazette + archive.org | in.gazette.central.w.1987-05-30.30211 (ACQ-02) |
| 9 | notification-army-amendment-rules-1987-s-r-o-302-1987 | 4392f326c1b9 | e-Gazette + archive.org | in.gazette.central.w.1987-10-10.30228 (ACQ-02) |
| 10 | notification-army-amendment-rules-1989-s-r-o-332-1989 | 31fedb68e25a | e-Gazette + archive.org | in.gazette.central.w.1989-12-02.25809 (ACQ-02) |

Issue date, part and page per instrument are in `TARGETS_ACQ3.csv` (`description`, from the C6-01 v1 addendum draft).
For every Gazette target the archive metadata pin (md5, size) equals the release copy's md5 and size.

## 2. Configuration change

`config/sources.yaml`, `sources.archive.item_scopes`: 9 entries added (identifier, file, md5, size), the pins above.
No host is added: `allowed_hosts` of `indiacode`, `egazette` and `archive` are unchanged (`backend.indiacode.gov.in`
stays off the list; no storage node, no wildcard). `crawler.config.check_config`: 0 errors and the same 3 warnings on
the base and the changed config.

The archive.org fetch is a documented sighting of the **release facsimile itself** (to document its carrier
provenance); the official documented copy is the e-Gazette `WriteReadData` file. India Code needs no item scope: the
script fetches only the one item and bitstream named in PILOT-01, and only if the item's own bundle listing names
that bitstream.

## 3. Controls

All requests go through `R2_ACQ/tools/acquire_r2.py` **unchanged** (with `aspnet_form.py` and `egazette_rows.py`
unchanged): HTTPS only, allow-list and blocked hosts, robots.txt obeyed (India Code: the existing config exception
`robots_5xx/robots_unreachable: allow`), at least 2.5 s between requests to one host, backoff 4/8/16/32 s with at most
5 tries, the config User-Agent with no From header and no e-mail, egazette TLS pins, a CAPTCHA or login page stops
the source, 150 requests per store, 200 MB per file, 10 GiB floor on E:. `run_acq3.py` adds only the target list,
plan, a 1 GiB store cap, these sequences and the reuse-statement pages:
- **e-Gazette:** public "Search by Gazette Category" form, Weekly, one issue date at a time: Part II-Section 4; if no
  row, CSL (archive lists the 1979-1989 items as "CSL"); if no row, any part. At most 3 rows tried; a PDF is fetched
  only when `ViewPDF.aspx` names a file ending in the target's own numeric id.
- **archive.org:** metadata API, then the exact scoped item path on a node the metadata named, only if live md5/size
  equal the pin.
- **India Code:** item record, item bundles (with bitstreams and their MD5 checksums), then the bitstream content.
- **Reuse statements:** e-Gazette pages linked from its own home page (Disclaimer / About; at most 3), archive.org
  terms page, India Code home page and at most 2 linked terms/policy pages (else DSpace `/info/end-user-agreement`).
- **Act 37/1992 fallback (e-Gazette Extraordinary Pt II s.1, 07-Sep-1992):** only if India Code is NOT_OBTAINED.

## 4. Plan and dry run (before the run)

Free space before: E: 17.6 GiB (floor 10 GiB). Expected document bytes 11,525,914 (Gazette pins twice, the Act once).

| Host | Planned maximum requests | Plan file |
|---|---:|---|
| indiacode.gov.in | 11 (robots.txt up to 5 tries, item, bundles, content, home, 2 terms) | `PLAN_INDIACODE.csv` |
| archive.org | 11 (robots.txt, terms, 9 metadata) | `PLAN_ARCHIVE.csv` |
| storage nodes named live by the metadata API | 18 (at most 9 robots.txt, 9 PDFs) | `PLAN_ARCHIVE.csv` |
| egazette.gov.in | 100 (robots.txt, 6 session steps, 3 terms; per target at most 3 searches, 3 button+ViewPDF pairs, 1 PDF) | `PLAN_EGAZETTE.csv` |
| egazette.gov.in (Act fallback, conditional) | 7 | `PLAN_EGAZETTE_ACT_FALLBACK.csv` |
| **Total maximum** | **147** (under the 150 per-store cap; the cap stops the run) | `PLAN_COUNTS.json` |

Dry run (`DRY_RUN.jsonl`, no network, 58 checks): 43 `WOULD_FETCH`; 9 storage-node URLs
`REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA` (as intended before metadata names a node); negative checks all refused:
egazette.nic.in and backend.indiacode.gov.in (not allow-listed), indiankanoon.org (blocked), plain http, an unscoped
1978 item and a non-PDF file of a scoped item (`REFUSED_NODE_PATH_NOT_IN_ITEM_SCOPE`).

**Run timing.** The run starts about 12:10 IST, inside Indian working hours. None of these sources is `heavy` in
`config/sources.yaml` and the plan is at most 147 light requests at 2.5 s spacing, so this is within the brief
(only heavy sources must avoid working hours). Recorded as an assumption.
