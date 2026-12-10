# R2_ACQ_RECORD: controlled external acquisition (owner decisions B4, C1, C2 of 2026-12-10)

- **Branch:** `claude/v3-r2-acq`. **Base:** `305d045b`. Commit: the commit that adds this file.
- **No finding is closed here.** V3A-09 dispositions are unchanged; proposed changes are listed for Codex.
- **No Hugging Face write, no push.** Nothing was added to the corpus, the MIML comparison set or any index.
- Run window: 2026-12-09 23:50 UTC to 2026-12-10 00:09 UTC. 133 requests in total.
- Held store (not in git, as in the C4 R4 run): `<DATA>/v3-fable/acquisition/r2-acq-2026-12-10/`.
  - `raw/<host>/<sha256>.pdf`: original bytes, never modified.
  - `provenance/<sha256>.json`: every sighting of those bytes, with its full response headers.
  - `index/<host>/`: discovery answers and form pages.
  - `request_log.csv`, `responses.jsonl` and `fetch_state.json`.
  - `cookies/`: ASP.NET session cookies. These are never committed.
- Store size: 18 MB. E: had 18 GiB free before and after the run, so the 2 GB stop was never near.

## Authority used, and nothing else

| Decision | Owner wording (2026-12-10) | Used for |
|---|---|---|
| B4 | "targeted re-fetch of the 19 sources with upstream MD5 discrepancies, recording complete provenance and response metadata" | The 19 India Code bitstreams whose U1 check disagrees in `V3-C3/RECONCILE/C3_FROZEN_METADATA.json`, plus each bitstream's metadata record. GS-0209 and GS-0216 are not among the 19; they were not fetched and their status is untouched. |
| C1 | "source-specific allow-listing of archive.org storage hosts for the identified public Gazette facsimiles" | 9 archive.org items: the 1956-1974 Army Rules amendment Gazettes that the C4 R4 record names as NOT_OBTAINED because they were only on storage nodes. |
| C2 | "normal eGazette public-search form interactions. No circumvention of CAPTCHA, authentication or access restrictions." | The egazette public search, used to find the official copies of the same 9 Gazette issues. |

No CAPTCHA, login, paywall or block was met on any host. No access marking was found.

## Files

### Configuration change (`config/sources.yaml`)

- The change adds `sources.archive.item_scopes`: 9 entries, each giving `identifier`, `file`, `md5` and `size`.
- The pins come from `C13-A7-ACQUISITION/allowlist/ARCHIVE_ITEM_NODES.csv` and were checked equal by script.
- `allowed_hosts` for archive.org is unchanged: still only `archive.org`. No storage node and no wildcard was added.
- The main crawler ignores the new key. `crawler.config.is_url_allowed('archive', <node URL>)` still refuses the
  nodes, and `check_config` gives the same result before and after: 0 errors and the same 3 warnings.

### Committed files under `R2_ACQ/`

| File | Content |
|---|---|
| `tools/acquire_r2.py` | Fetch helper. It reuses `V3-C4/ACQUISITION_R4/tools/acquire_r4.py` unchanged (see below for what it adds) |
| `tools/run_r2.py` | Writes `PLAN_B4.csv`, `PLAN_C1.csv` and `B4_TARGETS.json`, then dry-runs or runs them |
| `tools/aspnet_form.py` | Builds an ordinary ASP.NET post-back body from a stored page (see below) |
| `tools/egazette_rows.py` | Reads egazette result rows |
| `tools/egazette_download.py` | Follows one result row's own download button, then the PDF that `ViewPDF.aspx` frames |
| `tools/analyse_b4.py` | Read-only B4 comparison; writes `B4_RESULTS.json` and `B4_RESULTS.csv` |
| `tools/build_r2_record.py` | Writes `FILES_R2.csv`, `C1C2_RESULTS.csv`, `REQUEST_LOG_R2.csv` and `RESPONSES_R2.jsonl`; `--check` re-hashes every stored file |
| `PLAN_B4.csv`, `PLAN_C1.csv`, `DRY_RUN_B4.jsonl`, `DRY_RUN_C1.jsonl`, `RUN_B4.jsonl`, `RUN_C1.jsonl`, `NEGATIVE_CHECKS.json` | Plans, dry runs, live results and offline refusal checks |
| `REQUEST_LOG_R2.csv` | All 133 requests, robots.txt included, in the V3 Fable log format |
| `RESPONSES_R2.jsonl` | Full response headers, request headers (cookie values left out) and md5/sha256 of every response. Set-Cookie values are redacted |
| `SHA256SUMS` | Checksums of this folder |

`acquire_r2.py` keeps every R4 control:
- HTTPS only, the allow-list, and blocked hosts (subdomains included);
- robots.txt is obeyed, with the India Code 5xx exception that is already configured;
- requests to one host are at least 2.5 s apart;
- backoff of 4, 8, 16 and 32 s, and at most 5 tries;
- the config User-Agent, with no From header and no e-mail address;
- TLS verification, with egazette's pinned intermediates;
- a CAPTCHA or login page stops the source, and is never stored as a document;
- caps on request count and file size, and the disk floor.

`acquire_r2.py` adds:
- the full header set and md5 for every response;
- redirects followed hop by hop, and only to targets that pass the same check;
- the item-scope rule for storage nodes;
- form POSTs that reuse the host's session cookie.

`aspnet_form.py` copies the page's own hidden fields and current control values. It refuses any page that has a
CAPTCHA, password or login control.

**Storage-node rule (C1).** A node `ia<N>.us.archive.org` or `dn<N>.<ca|us|eu>.archive.org` is contacted only for
the exact path `/<n>/items/<identifier>/<file>` of a scoped item. It must also be a node that
`archive.org/metadata/<identifier>` named (`server`, `d1` or `d2`) in the same run. Its robots.txt is fetched first,
and all 7 nodes answered 404.

Offline refusals (`NEGATIVE_CHECKS.json`, tests):
- node not yet named by the metadata API;
- another node for the same item;
- another file in the scoped item;
- an unscoped item (the 1978 Gazette);
- a node root;
- a plain http:// URL;
- indiankanoon.org;
- egazette.nic.in;
- indianarmy.nic.in.

## Dry run, then the run (requests per host)

### B4 and C1

The dry runs (`DRY_RUN_B4.jsonl`, `DRY_RUN_C1.jsonl`) planned 56 requests, all `WOULD_FETCH`, plus robots.txt per host:
- indiacode.gov.in: 38 (19 bitstream records, 19 contents);
- archive.org: 9 metadata calls;
- storage nodes: 9 PDFs, on nodes named by the metadata.

### C2

C2 cannot be dry-run, because every post-back depends on the page before it. The plan drafted before the run was
this. Its CSV write failed at the time; the text is given here and was not changed afterwards:

| Step | Purpose | Maximum requests |
|---|---|---:|
| robots.txt | robots | 1 |
| Home page (session) | discovery | 1 |
| 'Search Gazette' post-back | discovery | 2 |
| Search-type selection | discovery | 4 |
| One search per issue | discovery | 12 |
| Download each listed official PDF | document | 9 |
| **Total** | | **29** |

### Actual requests

| Host | Requests | Bytes | Notes |
|---|---:|---:|---|
| indiacode.gov.in | 44 | 7,609,685 | 5 robots.txt attempts (HTTP 500; India Code exception), 19 records, 19 contents, and 1 extra GS-0007 content fetch (see B4) |
| archive.org | 10 | 41,415 | robots.txt (200, obeyed: only `/control/` and `/report/` are disallowed) and 9 metadata calls |
| 7 storage nodes | 16 | 3,809,543 | 7 robots.txt requests (all 404) and 9 PDFs |
| egazette.gov.in | 63 | 6,268,460 | robots.txt (404), 33 POST post-backs, 6 redirect hops, and 9 PDFs |
| **Total** | **133** | **17,729,103** | |

**C2 deviation.** egazette took 63 requests, not the planned 29.
- The Gazette ID and publish-date searches did not cover pre-portal Gazettes.
- The Ministry search lists only Extraordinary issues for most of those months.
- The weekly issues were found through "Search by Gazette Category" (Weekly, Part II-Section 4, one date at a time).
- Each download is three steps: the row's button post-back, `ViewPDF.aspx`, and the framed PDF.
- One GET without a Referer was sent to `error.aspx`.

Every request stayed on egazette.gov.in, used only the site's own public controls, and is logged. Two
document-purpose requests returned HTML: the button post-back and `ViewPDF.aspx` for the 16-11-1974 issue. Those
two files sit under `raw/egazette.gov.in/` unmodified. `FILES_R2.csv` marks them `NOT_A_DOCUMENT` and they are
excluded.

## B4 results: the 19 MD5 discrepancies

All 19 are explained by the same mechanism: India Code stamps every PDF on download.

**What was observed:**
- Every page of every served file has 3 content streams:
  - a prepended stream holding only `q`;
  - the original content;
  - an appended stream that draws `(IndiaCode) Tj`.
- Every served file is larger than the record's declared `sizeBytes`, by 1,802 to 335,888 bytes.
- Each file has a single `%%EOF`.
- The response headers carry no `Content-MD5` and no `ETag`. Last-Modified ranges from 10-07-2026 to 20-11-2026.
- Content-Disposition is `inline` with the stored file name. File names were not used for identity.

**Why the digests disagree.** The declared checkSum is therefore most probably the MD5 of the stored, unstamped
bitstream. The public API serves only the stamped file, so the stored bytes cannot be checked against the declared
digest from outside. The prefix test (is the declared bitstream a prefix of the served file?) is negative for all
19, so this is not an incremental update appended to the stored file.

**GS-0007 also varies per download.** Two re-fetches, `5d9ad27d…` and `64aaa205…`, have the same size and differ only
in the trailer `/ID`. The held blob `b9f759e8…` has the same size, 165,367 bytes, which accounts for the difference
from the re-fetch. This was not compared byte by byte, because the C3 blob store is not on this machine; only the
recorded sha256 was used.

**The other 18 are stable.** Their re-fetched bytes have the same sha256 as the held blob.

| Golden id | Bitstream uuid | Declared MD5 / sizeBytes | Re-fetch MD5 / bytes | Re-fetch sha256 = held | Stamped pages | Classification |
|---|---|---|---|---|---|---|
| GS-0007 | 7a05a1f5-506a-4e9c-afae-c2e4fc1e989e | 007769e17433... / 162975 | 58c1b8e69aa1... / 165367 | NO (2nd fetch differs only in trailer /ID) | 4/4 | EXPLAINED_SERVER_WATERMARK |
| GS-0008 | 79aac818-52f2-406d-8753-fe86042eed38 | b10aea22f4c5... / 186825 | 990d543b3f4c... / 202178 | yes | 7/7 | EXPLAINED_SERVER_WATERMARK |
| GS-0013 | 14ce9f48-d2a2-4bd0-a6c0-c8c4dab6eb01 | 4c433251b8e0... / 288732 | 42d1d7b44cfc... / 293900 | yes | 13/13 | EXPLAINED_SERVER_WATERMARK |
| GS-0020 | 13d7b38f-28e1-460b-99c6-77880b89d8f3 | fdd9765fc534... / 246875 | 74570bdb66a9... / 267041 | yes | 9/9 | EXPLAINED_SERVER_WATERMARK |
| GS-0037 | aa44ec9f-8753-466b-9889-a53a4868733a | bd070d7b79a5... / 549254 | dc936e724c9a... / 555335 | yes | 14/14 | EXPLAINED_SERVER_WATERMARK |
| GS-0039 | 8fd8807b-9c1a-4250-a75f-82073c945c49 | 3a91983e9be5... / 240954 | 00c954f4b8a9... / 242996 | yes | 6/6 | EXPLAINED_SERVER_WATERMARK |
| GS-0040 | ef57fe96-ab29-4dac-a695-df2946ff3d06 | 08f9a5609224... / 247513 | 5f0afd739d31... / 260665 | yes | 6/6 | EXPLAINED_SERVER_WATERMARK |
| GS-0041 | b02ea6d6-6262-4089-a5d9-89436ce79e74 | a90b83b497ee... / 342537 | 67e372971737... / 346161 | yes | 9/9 | EXPLAINED_SERVER_WATERMARK |
| GS-0042 | 78f68a27-8902-4081-8d53-a3932264ca52 | 2a4a894d20f0... / 388220 | 7d6b6934a0c3... / 447103 | yes | 25/25 | EXPLAINED_SERVER_WATERMARK |
| GS-0043 | 2a5ab29a-5f3e-4893-803e-a29aba53f640 | b9b7af481426... / 311998 | b0154694c06d... / 354751 | yes | 17/17 | EXPLAINED_SERVER_WATERMARK |
| GS-0044 | 7400c487-8064-4728-b6ff-7af971e4e164 | c4d7cc0edef8... / 438018 | 718447e39d51... / 512357 | yes | 20/20 | EXPLAINED_SERVER_WATERMARK |
| GS-0045 | 54dfd58e-7946-4041-b25d-5e0c85ba9aca | 87b59f65f358... / 422755 | 936b0a06edc6... / 472793 | yes | 20/20 | EXPLAINED_SERVER_WATERMARK |
| GS-0046 | 017c6ff1-388e-4442-8b3e-6a3b0d995224 | 024491664e5a... / 400395 | fa34fbeeb701... / 505969 | yes | 40/40 | EXPLAINED_SERVER_WATERMARK |
| GS-0047 | 70e9942e-07c0-47f1-89a6-b053075412cb | f973ba65c0b2... / 1138936 | 5c41bff902a7... / 1474824 | yes | 122/122 | EXPLAINED_SERVER_WATERMARK |
| GS-0048 | ec25d251-8d88-46dc-98ce-96b20ad2eb50 | e4ee79e131f3... / 263206 | 4f42fe51e85b... / 265008 | yes | 5/5 | EXPLAINED_SERVER_WATERMARK |
| GS-0049 | f7da3e67-6a64-4c3a-afb4-daa2cd7eedf7 | 8d9448ed54f8... / 428593 | f28f6e189e63... / 470962 | yes | 18/18 | EXPLAINED_SERVER_WATERMARK |
| GS-0050 | e8d7d1bd-7603-4a96-a074-83bbc2d6213e | 63018535f4fd... / 159162 | bf0bf058d021... / 168856 | yes | 5/5 | EXPLAINED_SERVER_WATERMARK |
| GS-0051 | 022cbc71-8e42-4703-aba5-f353202a4c60 | 5cd33e9f22c8... / 235216 | 07a8f4ef010e... / 244401 | yes | 4/4 | EXPLAINED_SERVER_WATERMARK |
| GS-0060 | 611ce72a-6abb-4b36-ab6d-0d1d105e74b8 | fb2819a8c9dd... / 152950 | 0b2b55ed1508... / 166686 | yes | 6/6 | EXPLAINED_SERVER_WATERMARK |

Full values (all headers, both digests, Last-Modified, Content-Disposition) are in `B4_RESULTS.csv` and `.json`.

Totals:
- explained: 19
- still mismatched: 0
- unavailable: 0

One extra request was sent: a second GS-0007 content fetch, to test whether the bytes change per download. It
re-fetches one of the 19 URLs. It was not in the dry-run plan and is recorded here as a deviation.

### Proposed V3A-09 changes (not applied; for Codex)

1. **Change U1 for these 19 rows.** Replace "DISAGREE" with a stated limitation, for example
   `EXPLAINED_SERVER_WATERMARK: stored-bitstream digest unverifiable`, treated like H5 `NOT_RECORDED`.
   - This would return 16 U1-only rows to OBTAINED: GS-0008, 0013, 0020, 0037, 0039, 0040, 0041, 0042, 0043, 0045,
     0047, 0048, 0049, 0050, 0051 and 0060.
   - GS-0007, GS-0044 and GS-0046 stay held on their other checks: I3/I4/I5, I4 and P1 respectively.
   - Whether an unverifiable upstream digest may count as a limitation is Codex's call. The rank guard in `dispose`
     would need that rule.
2. **Text extraction.** The held India Code files carry a watermark token, "IndiaCode", on every page. It should be
   filtered out of extracted text.
3. **GS-0007's held bytes are not reproducible.** Every download differs in its trailer `/ID`. Identity rests on
   the content, not on the sha256.

## C1 and C2 results: the 9 Army Rules amendment Gazettes

All 9 were OBTAINED twice, with byte-identical results:
- from archive.org's storage node, where md5 and size equal the pin and the live metadata;
- from egazette.gov.in's official `WriteReadData` file, found through the public search.

The official file names carry the same numeric ids, for example `O-1963-1960-0048-88383.pdf`. The official files
have a Last-Modified of 08 to 12 March 2013. The egazette numeric URLs that returned 404 in C13 are not the current
paths.

**Identity.**
- I read each instrument from a rendered page image of the stored bytes, and the OCR text layer agrees.
- Each one is the Gazette of India, Part II-Section 4, of the stated date, carrying a Ministry of Defence
  notification under section 191 of the Army Act that amends the Army Rules 1954.
- File names were not used.
- `C1C2_RESULTS.csv` gives the exact notification, short title and page.
- This is instrument identity only. It is not an authenticity, commencement or currency finding.

| Target (archive.org item) | C4 R4 targets naming it | Instrument (from the page image) | Official egazette URL | Outcome | sha256 | md5 check | egazette = archive bytes |
|---|---|---|---|---|---|---|---|
| in.gazette.central.w.1956-04-21.100216 | T15 | S.R.O. 111 of 10-04-1956 (App. I Form I) | egazette.gov.in/WriteReadData/1956/O-2190-1956-0016-100216.pdf | OBTAINED | 40a269d8007e5e77... | MATCH | yes |
| in.gazette.central.w.1960-10-08.88375 | T23 | S.R.O. 331 of 23-09-1960, Army (Second Amendment) Rules 1960 | egazette.gov.in/WriteReadData/1960/O-1963-1960-0040-88375.pdf | OBTAINED | 48babff0da6a620a... | MATCH | yes |
| in.gazette.central.w.1960-10-15.88376 | T15 | S.R.O. 348 of 03-10-1960, Army (Amendment) Rules 1960 | egazette.gov.in/WriteReadData/1960/O-1963-1960-0041-88376.pdf | OBTAINED | 2bdfe838b6ab9688... | MATCH | yes |
| in.gazette.central.w.1960-12-03.88383 | T02, T03, T23 | S.R.O. 404 of 21-11-1960, Army (Fourth Amendment) Rules 1960 | egazette.gov.in/WriteReadData/1960/O-1963-1960-0048-88383.pdf | OBTAINED | ab8ddeba8fe4b6a6... | MATCH | yes |
| in.gazette.central.w.1966-08-27.76274 | T02 | S.R.O. 175 (30-07-1966), Army (First Amendment) Rules 1966 | egazette.gov.in/WriteReadData/1966/O-1672-1966-0034-76274.pdf | OBTAINED | c1f1e6aad370d703... | MATCH | yes |
| in.gazette.central.w.1968-11-16.72289 | T15 | S.R.O. 339 (04-11-1968), Army Amendment Rules 1968 | egazette.gov.in/WriteReadData/1968/O-1603-1968-0043-72289.pdf | OBTAINED | d7d0b2c97cad434b... | MATCH | yes |
| in.gazette.central.w.1969-03-01.68684 | T15 | S.R.O. 66 (14-02-1969), Army Amendment Rules 1969 | egazette.gov.in/WriteReadData/1969/O-1529-1969-0009-68684.pdf | OBTAINED | 422472bb49e6f546... | MATCH | yes |
| in.gazette.central.w.1974-08-17.55730 | none | S.R.O. 254 (31-05-1974), Army (----Amendment) Rules 1974 | egazette.gov.in/WriteReadData/1974/O-1260-1974-0033-55730.pdf | OBTAINED | 170a6cb29b42efab... | MATCH | yes |
| in.gazette.central.w.1974-11-16.55738 | T15 | S.R.O. 382 (28-10-1974), Army (Second Amendment) Rules 1974 | egazette.gov.in/WriteReadData/1974/O-1260-1974-0046-55738.pdf | OBTAINED | 20b6e62d1ebc7305... | MATCH | yes |

Totals:
- OBTAINED: 9
- IDENTITY_UNVERIFIED: 0
- NOT_OBTAINED: 0

The C4 target columns are only the R4 record's own candidate mentions. C4 re-derives which of its 401 runs these
cover. 55730 was named in the earlier work ("the 1974 amendments") but under no specific R4 target.

**Access markings.** Every page of all 29 stored PDFs was scanned for restricted, confidential, secret, FOUO and
not-for-publication. There are 0 hits in the Gazettes. In the India Code Acts, 7 files (6 Acts; GS-0007 is held twice) have hits, and all are ordinary body text, for
example "secret official code" in the Official Secrets Act and "not restricted to" in the corruption Acts.

## Tests

- `<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/test_legal_audit_v3_r2_acq_scope.py tests/test_crawler_security.py`
  gives **16 passed**: 5 new scope tests and 11 existing tests.
- `tests/test_crawler_foundation.py` and `tests/test_pipeline.py` **cannot be collected** in this venv:
  `ModuleNotFoundError: No module named 'bs4'`, raised from `crawler/aft.py`. This is an environment gap and is
  independent of this change. Nothing was installed. Instead, `check_config` was run on the base config and on the
  changed config: both give 0 errors and the same 3 warnings.
- `python -I tools/build_r2_record.py --root <DATA>/v3-fable/acquisition/r2-acq-2026-12-10 --config <REPO>/config/sources.yaml --check`
  re-hashed all 31 stored files: 31 files, 0 failures.

## Assumptions (fail-closed choices)

- **C1 scope.** I took the items the R4 record names: S.R.O. 331, 348 and 404 of 1960, and the 1956, 1966, 1968,
  1969 and 1974 amendments. The 1974 amendments are two items, 55730 and 55738.
  - These Army Rules Gazettes were not included: 88377 (S.R.O. 351/1960), 73211, 75707, 63332 and 59085
    (1967-1972), 95784, 95984 and 90633 (1958-1959), and the 1964 issues. C13 also lists them. Including them needs
    the owner or coordinator. The egazette path found here probably serves them too.
- **Node trust.** Storage nodes are trusted only when the live metadata API names them. The 2026-11-25 node pins are
  not used, because nodes move: 100216 is now on ia600804 instead of ia800804.
- **B4 classification.** Called "explained" because the stamping mechanism is shown in the bytes. The stored
  bitstream itself stays unverifiable, and that is stated rather than hidden.
- **Image checks.** The identity image checks were done by the producer (an agent), not by a human reviewer.

## Left open

- Codex: the proposed U1 rule for the 19 rows (above). GS-0209 and GS-0216 stay with Codex under B5; they were not touched.
- C4: re-derive the classification for T02, T03, T15 and T23 (and any runs that 55730 covers) from these 9 files.
- Coordinator: screen the store and upload under ADR-0004. Neither the HF upload nor the push was done here.
- Owner, optional: whether to extend C1/C2 to the other 1958-1972 Army Rules Gazettes listed above.
