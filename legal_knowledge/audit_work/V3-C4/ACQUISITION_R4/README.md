# V3 C4 R4: targeted acquisition for the 401 outstanding MIML runs (area MIML_TARGETED_ACQUISITION)

Branch `claude/v3-miml-targeted-acquisition`, base `4546814b`. Run on 2026-12-09, 14:17-14:22 UTC.

Owner approval (2026-12-09, as relayed by the coordinator): targeted acquisition of missing statutory instruments,
amendments and Gazette forms from authoritative public sources for the 401 outstanding runs; follow existing
acquisition controls; no restricted manuals; no circumvention of access restrictions.

Scope was exactly the 29 targets in `../C4_ACQUISITION_TARGETS_R4_2026-12-09.csv`. Nothing was added to the MIML
public comparison set. No index was rebuilt. The private MIML store was not opened. No Hugging Face write, no push.
These are engineering acquisition results, not legal-authority or currency findings. C4 re-derives the classification.

## Files

| File | Content |
|---|---|
| `DRY_RUN_PLAN.csv`, `DRY_RUN_PLAN_R2.csv`, `DRY_RUN_PLAN_DOCS.csv` | Every URL with its target and expected item. Each plan was dry-run before it was sent |
| `DRY_RUN_OUTPUT.jsonl` | The dry-run results (37 rows, all `WOULD_FETCH`, no network) |
| `ACQUISITION_RECORD_R4.csv` | One row per target: status, reason or identity summary, source URLs, sha256, sizes, and the runs (of 401) it is expected to cover |
| `FILES_R4.csv` | One row per stored document: sha256, size, URL, retrieved_at, content type, ETag / Last-Modified / Content-Length / Content-Disposition, robots decision, whether already held, identity evidence, access-marking scan |
| `REQUEST_LOG_R4.csv` | Every request (42, robots.txt and retries included), in the existing V3 Fable request-log format. Stored paths use `<DATA>` = `<DATA>/v3-fable/acquisition/miml-r4-2026-12-09` |
| `tools/acquire_r4.py` | Polite single-request fetcher (controls listed in its docstring) |
| `tools/run_plan.py` | Runs or dry-runs a plan file through `acquire_r4.py` |
| `tools/summarise_discovery.py`, `tools/inspect_pdf.py` | Read stored API answers and PDFs (metadata and identity checks only) |
| `tools/build_record.py` | Builds the three CSVs from the run's provenance; `--check` re-hashes every stored file |
| `SHA256SUMS` | Checksums of every file in this folder |

The held store (not in git) is `<DATA>/v3-fable/acquisition/miml-r4-2026-12-09/`. It contains `raw/<host>/<sha256>.pdf`
(original bytes, never modified), `provenance/<sha256>.json`, `index/<host>/` (API answers, robots.txt, egazette
home page), `request_log.csv` and `fetch_state.json`.

## Controls applied

- Hosts: only `indiacode.gov.in` and `egazette.gov.in` were contacted. Both are on the allow-list in `config/sources.yaml`.
  The tool refuses non-HTTPS URLs, blocked hosts and their subdomains, and hosts not on the allow-list. Dry checks:
  indiankanoon.org and scconline.com were refused as blocked; ia800503.us.archive.org and indianarmy.nic.in were
  refused as not on the allow-list; http:// was refused.
- robots.txt: indiacode.gov.in answered HTTP 500 five times. The tool backed off at 4, 8 and 16 s and then gave up.
  The configured India Code exception applied (`robots_5xx: allow`, approved 2026-11-21). egazette.gov.in answered
  404, which under RFC 9309 means it has no robots file. On 2026-12-07 it had answered 503.
- At least 2 s between requests to a host. Timeouts, 5xx and 429 were retried with exponential backoff, at most
  5 tries. Redirects were not followed.
- User-Agent `Mimamsa-Corpus/0.1 (research collection of public military-law texts)` from the config. No From header
  and no e-mail address was sent.
- TLS verification was on. For egazette, the C13 pinned Let's Encrypt intermediates were used, with partial chains refused.
- No login, CAPTCHA or paywall was met. egazette `SearchMenu.aspx` redirected (302) to `error.aspx` without an ASP.NET
  session. Its search works only through form post-backs, and none was submitted.
- Access markings: every page of each stored PDF was scanned. No document carries a restricted, confidential or FOUO
  marking. The term hits in the Evidence Act, the CrPC and the Army Rules are ordinary body text, for example
  "confidential communications".
- Disk: E: had 18 GiB free before and after the run; the run used 15 MB. C: had 136 GiB free.

## Results

Requests: 42 in total. indiacode.gov.in had 39 requests and 14,708,456 bytes: 5 robots.txt attempts, 22 API
discovery answers and 12 documents. egazette.gov.in had 3 requests and 67,691 bytes: robots.txt (404), the home
page, and `SearchMenu.aspx` (302). Five requests failed: the five India Code robots.txt 500s. Nothing else failed.

Stored documents: 12 files, 13,948,980 bytes. All 12 re-hash correctly (`build_record.py --check`).
- 7 files are new, none of them held before:
  - Indian Tolls (Army and Air Force) Act 1901, English and Hindi texts
  - Indian Soldiers (Litigation) Act 1925, English and Hindi texts
  - India Code Territorial Army Rules compilation
  - Act 13 of 1975 as the Gazette of India Extraordinary Pt II s.1 No.16 of 29-03-1975
  - Act 13 of 1975, India Code repealed-record copy
- 5 files are byte-identical to copies already held. They were re-fetched with documented provenance:
  - Army Rules 1954
  - DPP Rules 1953
  - Act 19 of 1955
  - Evidence Act 1872
  - CrPC 1973

  India Code's `sizeBytes` metadata lists different sizes for these five files, but the bytes served are the same as
  the held copies.

| Status | Targets | Runs (of 401) |
|---|---|---|
| OBTAINED | T05, T07, T08, T24, T25, T28 | 60 (T05, T25 and T28 = 26 runs are byte-identical to held copies) |
| OBTAINED_IDENTITY_UNVERIFIED | T10, T16 | 15 |
| NOT_OBTAINED | T01-T04, T06, T09, T11-T15, T17-T23, T26, T27, T29 | 326 |

Main reasons for NOT_OBTAINED:
- **Army Rules forms and rule amendments** (T01-T04, T06, T09, T11, T14, T15, T19, T21, T23, T26, T29; 297 runs).
  India Code lists only "Army Rules,1954" and the Act's Schedule under the Army Act, and that file is the held copy.
  Earlier work found 1956-1974 amendment Gazettes (S.R.O. 348/1960, 404/1960, 331/1960, the 1966, 1968, 1969 and
  1974 amendments). Their egazette numeric URLs returned 404 on 2026-11-25. Their only other known copies are on
  archive.org storage nodes, which are not on the allow-list. **Stop condition: those hosts were not contacted.**
  egazette search needs session form post-backs, and none was submitted.
- T12: India Code has a record for the Indian Soldiers (Litigation) Rules 1938, but it has no file.
- T17: India Code has no 1941 "... Rifles Act".
- T13: the India Code s.129 footnote names no amending instrument. The as-enacted Gazette is already held from C13.
- T18, T20 and T22 are unidentified without opening the MIML page, so no request was made for them.
- T27 is already held, so no request was made.

## Residual items for the owner and coordinator

1. The 1956-1974 Army Rules amendment Gazettes could be fetched if `ia*.us.archive.org` / `dn*.archive.org` storage
   nodes were allow-listed for historical Gazette facsimiles. That needs an owner decision. The current approval
   covers archive.org only if it is allow-listed. Item-scoped redirect rules were proposed in C13
   (`C13-A7-ACQUISITION/proposed/`).
2. egazette search could also be used to find the 1950s-1970s weekly Gazettes. It needs form post-backs. Those are
   form submissions and were not made without explicit approval.
3. The identity of T10 and T16 must be confirmed by a person against the MIML locators. The TA compilation prints no
   notification number or date.
4. Act 13 of 1975: the new Gazette copy (`c2603ca0`) differs from the held C5 copy (`8358d2b3`). C4/C5 may register
   the documented-provenance copy.
