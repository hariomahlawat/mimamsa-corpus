# R2_ACQ3_RECORD: documented re-acquisition of the 10 A2 instruments (owner decision of 2026-12-10, P2)

Status: sections 1-4 were committed in `e15049ae` before any request was sent. Sections 5-9 record the run.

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

## 5. The run

- **Run window:** 2026-12-10 06:41:36 to 06:48:56 UTC (12:11 to 12:18 IST; see the timing assumption in section 4).
- **Requests:** 85 in total, against a planned maximum of 147. The Act fallback was not needed and was not run.
- **Retries:** 4, all on India Code robots.txt (HTTP 500 five times, as in R4; the existing config exception applies).
- **Free space:** E: 17.6 GiB before and after. **Store:** 13 MB.
- **No blocks:** no CAPTCHA, login, paywall or block on any host.

| Host | Requests | Bytes | Planned maximum | Notes |
|---|---:|---:|---:|---|
| indiacode.gov.in | 10 | 163,900 | 11 | robots.txt 500 x5; item; bundles; bitstream content; home; `/info/end-user-agreement` |
| archive.org | 12 | 44,571 | 11 | robots.txt; 9 metadata calls; `terms.php` (302) and `/about/terms`. **One over the host line of the plan**: the terms redirect hop is a second logged request, which the plan counted as one. Total stayed far under the cap |
| 8 storage nodes | 17 | 5,696,461 | 18 | 8 robots.txt (all 404) and 9 PDFs; every node named live by the metadata API; ia802805 served two items |
| egazette.gov.in | 46 | 6,877,199 | 100 | robots.txt (404); 6 session steps; 9 searches; 9 button post-backs; 9 `ViewPDF.aspx`; 9 PDFs; `Disclaimer.aspx` (302) + `error.aspx`; `Aboutus.aspx` |
| **Total** | **85** | **12,782,131** | **147** | |

- Every e-Gazette search on Part II-Section 4 returned exactly one row (no CSL or any-part fallback was used), and
  every `ViewPDF.aspx` named a file ending in the target's own numeric id.
- Live archive.org metadata md5 and size equalled the pin for all 9 items before any node was contacted.
- India Code's bundle listing names bitstream `8ce21d84-...` as `A1992-37.pdf` in the ORIGINAL bundle of item
  `ad6815b1-...` (title "The Army (Amendment) Act, 1992, 37 of 1992 (Rep., Act 30 of 2001)"), so the content was fetched.

## 6. Results per target

**Fidelity:** every official copy is **byte-identical to the release copy** (sha256 equal), 10 of 10. The archive.org
copies of the 9 Gazettes are also byte-identical to the release copies. No text comparison was needed.

**Official file names** are in `RESULTS_ACQ3.csv`, e.g. `egazette.gov.in/WriteReadData/1962/O-1902-1962-0001-85365.pdf`
(Last-Modified 08 to 12 March 2013 across the 9); India Code `.../bitstreams/8ce21d84-.../content`
(`inline;filename="A1992-37.pdf"`, Last-Modified 09 July 2026).

**India Code observation.** The bundle listing gives `A1992-37.pdf` size 132,774 and MD5 `b52bdd72...`; the bytes
served are 135,440 bytes, MD5 `c08742c8...`, with a faint "indiaCode" watermark on the page. The site evidently stamps
the file on download. The served bytes are the release bytes, so the release copy is India Code's served (stamped)
file, not the deposited bitstream. Recorded, not resolved.

**Identity** (read by the producer, an agent and not a human reviewer, from page images rendered at 100 dpi from the
stored official bytes; identity only, not authenticity, commencement or currency):

| # | Instrument read from the page image | Official copy | Byte-identical to release | Outcome |
|---|---|---|---|---|
| 1 | Army (Amendment) Act 1992, No. 37 of 1992 [6th September 1992], p.1 (typeset Act text, not a Gazette image) | India Code | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 2 | Gazette No.1, 06-01-1962, Pt II s.4, p.1: S.R.O. 1 of 22-12-1961, Army (Second Amendment) Rules 1961 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 3 | Gazette 28-03-1964, Pt II, p.282: S.R.O. 126 of 12-03-1964, Army (Amendment) Rules 1964 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 4 | Gazette 03-07-1965, Pt II, p.172: S.R.O. 215 of 17-06-1965, Army (2nd Amendment) Rules 1965 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 5 | Gazette No.2, 11-01-1969, Pt II s.4, p.9: S.R.O. 5 of 23-12-1968, "Army (------ Amendment) Rules 1968" (blank as printed) | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 6 | Gazette 28-07-1979, Pt II s.4, p.258: S.R.O. 188 of 04-06-1979, Army (Amendment) Rules 1979 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 7 | Gazette 13-11-1982, Pt II s.4, p.413: S.R.O. 246 of 12-10-1982, Army (Amendment) Rules 1982 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 8 | Gazette 30-05-1987, Pt II s.4, p.197: S.R.O. 169 of 15-05-1987, Army (Amendment) Rules 1987 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 9 | Gazette 10-10-1987, Pt II s.4, p.367: S.R.O. 302 of 18-09-1987, Army (Amendment) Rules 1987 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |
| 10 | Gazette 02-12-1989, Pt II s.4, p.736: S.R.O. 332 of 26-09-1989, Army (Amendment) Rules 1989 | e-Gazette | yes | OBTAINED_FOR_COMPARISON_USE (was ON_HOLD, reuse; see section 10) |

Each instrument read agrees with the C6-01 addendum description. Totals as first recorded (`90498239`): OBTAINED 0,
ON_HOLD 10, IDENTITY_UNVERIFIED 0, NOT_OBTAINED 0. After the owner decision in section 10:
**OBTAINED_FOR_COMPARISON_USE 10**; the reuse finding below is unchanged.

**Why ON_HOLD (owner conditions).** Identity, fidelity and provenance are established for all 10. Permitted reuse is
not, on what the sites themselves state (`REUSE_ACQ3.csv`: URLs, retrieval times, hashes):
- **e-Gazette** (`https://egazette.gov.in/Aboutus.aspx`, retrieved 2026-12-10 06:48:47 UTC, linked from the home page):
  says the Gazette can be accessed free of cost by the public and calls it available in the public domain, but also
  says the Controller of Publications is its publisher and custodian "with its copy right" and warns that infringement
  of the Indian Copyright Act is an offence. No licence or reuse terms were found. `Disclaimer.aspx` redirected to an
  error page. The statement is mixed; no legal conclusion is drawn here.
- **India Code** (`https://indiacode.gov.in/` and `/info/end-user-agreement`, 06:48:53 and 06:48:56 UTC): both served
  only an empty JavaScript application shell to this client; the item record has no `dc.rights`. No statement observed.
- archive.org (not the copy proposed for use): the terms page needs JavaScript; item `rights`/`licenseurl` are empty.

## 7. Access markings

Every page of the 10 files was scanned for restricted, for official use only, confidential, secret and not for
publication (`FILES_ACQ3.csv`). 8 files: none. S.R.O. 126/1964 issue (`cce0d06e`): "confidential" once, in another
notice's body text (recruitment rules, "confidential reports", page 8 of the file). Act 37/1992 (`f1e69a74`):
"restricted" once, in the Act's operative text (p.3). Neither is an access marking. Nothing was ingested.

## 8. Committed files (`R2_ACQ3/`)

| File | Content |
|---|---|
| `tools/run_acq3.py` | Target list, plan, dry run, live run (indiacode, archive, egazette, terms; Act fallback unused). Uses `R2_ACQ/tools/acquire_r2.py`, `aspnet_form.py`, `egazette_rows.py` unchanged |
| `tools/build_acq3_record.py` | Builds the manifests below; `--check` re-hashes every stored file and sighting |
| `TARGETS_ACQ3.csv` | The 10 targets with release hashes, pins and pin sources |
| `PLAN_*.csv`, `PLAN_COUNTS.json`, `DRY_RUN.jsonl` | Plan and dry run (committed before the run) |
| `RUN_INDIACODE.jsonl`, `RUN_ARCHIVE.jsonl`, `RUN_EGAZETTE.jsonl`, `RUN_TERMS.jsonl` | Live step results |
| `REQUEST_LOG_ACQ3.csv` | All 85 requests, robots.txt included, V3 Fable log format |
| `RESPONSES_ACQ3.jsonl` | Full response and request headers (cookie values left out), md5 and sha256 of every response; Set-Cookie values redacted |
| `FILES_ACQ3.csv` | One row per stored PDF: hashes, size, pages, every URL, times, ETag, Last-Modified, Content-Disposition, access-marking scan |
| `RESULTS_ACQ3.csv` | One row per target: official and archive copies, byte comparison with the release copy, identity, provenance, reuse, outcome |
| `REUSE_ACQ3.csv` | The reuse/terms pages: requested and final URL, redirects, time, sha256, what each states (paraphrase) |
| `STORE_SHA256SUMS` | sha256 of every file in the held store except `cookies/` |
| `SHA256SUMS` | Checksums of this folder |

Store (not in git): `<DATA>/v3-fable/acquisition/r2-acq3-2026-12-10/`: `raw/<host>/<sha256>.pdf` (10 distinct files in 19
stored copies: each Gazette from egazette.gov.in and from its storage node, the Act from India Code; never modified),
`provenance/<sha256>.json` (19 sightings), `index/` (robots, metadata, form and terms pages), `request_log.csv`,
`responses.jsonl`, `fetch_state.json`, `cookies/` (never committed). No PDF is committed.

## 9. Tests, assumptions, open items

**Tests.**
- `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/test_legal_audit_v3_r2_acq_scope.py
  tests/test_legal_audit_v3_r2_acq2_scope.py tests/test_legal_audit_v3_r2_acq3_scope.py tests/test_crawler_security.py`
  gives **30 passed** (ACQ2 recorded 23 passed for the first, second and fourth modules on the base).
- New module `test_legal_audit_v3_r2_acq3_scope.py` (7 tests): the 9 scopes equal the committed archive pins; the
  target list is exactly the 10 doc_ids and each scope equals the release copy's md5 and size; no host added; new
  items need a metadata-named node and the exact path; unscoped neighbouring items and off-list hosts are refused.
- Edits to existing producer tests (R2-ACQ and R2-ACQ2, not Codex oracles), each still exact:
  - `test_config_scopes_are_items_not_hosts`: `len(scopes) == 22` becomes `== 31`; the year bound 1974 becomes 1989
    (the exact set and each item's pin are tested in the new module).
  - `test_scope_set_is_exactly_r2_acq_plus_r2_acq2`: the exact set now includes the 9 R2-ACQ3 items.
  - `test_items_outside_the_years_still_refused`: 83274 is now in scope by this decision, so the unscoped example
    becomes 84713 (another held, unscoped copy).
- `python -I R2_ACQ3/tools/build_acq3_record.py --root <DATA>/v3-fable/acquisition/r2-acq3-2026-12-10 --check`:
  10 files, 19 sightings, 0 re-hash failures.
- `check_config`: 0 errors and the same 3 warnings on the base and the changed config.

**Assumptions (fail closed).**
- Reuse is "established" only if the source site itself states a reuse permission; a mixed statement or no statement
  is unresolved, so all 10 are ON_HOLD although the bytes are documented and identical to the release copies.
- The archive.org fetch documents the carrier of the release facsimiles; it is not proposed as the copy for use.
- Run during Indian working hours: none of these sources is configured `heavy`; 85 light requests.

**Left open.**
- **Owner: permitted reuse.** One decision covers all 10: whether the e-Gazette statement (free public access, "public
  domain", with a copyright claim by the Controller of Publications) and India Code (no statement observable without
  JavaScript) permit reuse in the offline corpus. If yes, the 10 move to OBTAINED with no further fetching.
- **C4:** once reuse is resolved, the official copies are byte-identical to the release copies, so C4 can add them to
  the MIML public comparison set as documented-retrieval rows (`RESULTS_ACQ3.csv`: official URL, retrieval time, sha256).
- India Code stamps files on download (served MD5 differs from the listed bitstream MD5): a note for any future India
  Code fidelity check.
- Coordinator: screen the store and upload under ADR-0004. Neither the HF upload nor the push was done here.

## 10. Owner decision (2026-12-10, "Approve all three", item (a))

Relayed by the coordinator: the 10 ACQ3 copies may be used for the MIML public comparison set, for internal
subtraction only. This is **not** a reuse or republication determination.

- `RESULTS_ACQ3.csv` now gives `outcome = OBTAINED_FOR_COMPARISON_USE` for all 10, with the decision date in
  `outcome_reason`. Rule in `tools/build_acq3_record.py` (`OWNER_DECISION_A`): identity, fidelity and provenance
  established, and permitted reuse the only open point.
- `permitted_reuse_state` and `permitted_reuse_observed` are unchanged (e-Gazette: mixed statement; India Code: no
  statement observed). The "Owner: permitted reuse" item in section 9 stays open for any use beyond the comparison set.
- No new request was made for this change. The store and `STORE_SHA256SUMS` are unchanged.
- C4 may now add the 10 official copies (byte-identical to the release copies) to the public comparison set as
  documented-retrieval rows.
