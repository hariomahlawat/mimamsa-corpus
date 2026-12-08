# C3 acquisition package: review guide

**Status:** research acquisition, T0_RESEARCH_ONLY. Nothing written to Hugging Face, the corpus or any release. No document bytes are in Git; they are on the acquiring machine's scratch disk, named by sha256. Authority: owner decision 3 (7 Dec 2026), scoped to the 70 golden sources missing from MKR-1 and the exact URLs of the 5 route A copies held as `NO_EXACT_SOURCE_URL`.

## What is here

| File | Content |
| --- | --- |
| `MANIFEST.json` | the 23 documents obtained: sha256, bytes, exact source URL, `retrieved_at`, identity evidence, matched golden id, source class |
| `DISPOSITION.md` / `.json` | all 70 missing sources with an outcome and reason |
| `HELD_BY_RESEARCH.json` | the nine Supreme Court PDFs Fable already holds, with full sha256 recomputed from the files (read-only); listed for ingestion, not re-fetched |
| `ROUTE_A_RECOVERY.json` | result for the 5 route A copies |
| `request_log.csv` | every request: time, method, URL, status, bytes, purpose |
| `acq_fetch.py`, `fetch_indiacode.py`, `fetch_sc.py`, `fetch_items.py`, `explore_indiacode.py`, `build_package.py` | the tools that produced the above; `explore_indiacode_results.json` and `manifest_*.json` are their raw outputs |

## Result

70 sources: 22 obtained and identity-verified from their own text, 1 obtained but identity unverified, 9 held by research, 6 held elsewhere per research, 32 not obtained (reasons in `DISPOSITION.md`). Route A: Act 13 of 1975 exact URL **not confirmed**; the four C14-only copies **not attempted**.

## Rules applied

Allow-listed hosts only (`config/sources.yaml`); robots.txt fetched per host; at least 2 s between requests to a host (open-data bucket included); generic User-Agent, no contact e-mail, no From header; no login, CAPTCHA or paywall met. India Code answers 500 for robots.txt; the documented, owner-approved exception in the config (`robots_5xx: allow`) was applied to that host only. Each tool run starts with its own robots.txt request, so the log shows repeated robots requests. 103 requests: indiacode.gov.in 97, the Supreme Court bucket 5, egazette.gov.in 1.

## How identity was decided (check these)

- India Code: the record title equals the target title exactly and is the CENTRAL record; the PDF's own first three pages contain every title word and the year, with a real text layer. The file name was not used.
- Supreme Court: the year index maps the neutral citation to a path; the PDF's own first four pages contain the parties' names. Rendition is the SCR reproduction, possibly with a headnote that must not be indexed as a holding.
- Not VERIFIED: the Indian Air Force Act 1932 PDF is a scan with no usable text layer; only the India Code record title supports it. It needs OCR.

## Things for the reviewer to challenge

1. **Act 13 of 1975.** Three India Code records carry the Act; each file's text names it and 1975, but none matches the held copy's sha256 (`8358d2b3…`). Do not record any of the three URLs as the held copy's source. Which rendition the held copy came from is open.
2. **Third-party class.** The two judgments from the open-data bucket are a reproduction of the court record, the same class as Fable's nine.
3. **Title equality.** The match for 19 Acts relies on exact title equality plus the PDF text; a reviewer may spot-check three Acts against the India Code page.
4. **Air Force Rules 1969 and the Constitution.** India Code has the records but no file (empty ORIGINAL bundle), recorded as not obtained, not as absent.
5. **"Not obtained" is not "does not exist."** Several rows were searched only on India Code. The MoD pages are script-rendered; e-Gazette gave no robots.txt (a one-off retry with Fable's TLS chain bundle timed out).
6. **Held elsewhere (6).** Barsay, Ratan Singh, Thomas Vaidyan, NC Isaac, Ram Sarup, Jasbir Singh are taken from Fable's record as already held; this session did not verify them. The MKR-1 gap for them is an identity or alias issue (roadmap Q6, Q12).

## Not done, and what unblocks it

| Item | Needs |
| --- | --- |
| Sodhi, Inder Jit Kumar, Pahwa, Grewal (Supreme Court) | owner adds a verified court host to the allow-list and a direct document address; or a person supplies the files |
| Ram Avtar (2014) | a Parquet reader (system package) or a title index; may not be a reported judgment |
| e-Gazette items (commencement notices, SROs, active-service and AFSPA notifications) | robots.txt served; retry outside Indian working hours |
| Regulations for the Army 1987 | custodian (A4-ACQ-041) |
| Pension regulations, entitlement rules, guide, manuals, MoD letter | a way to enumerate MoD pages, or custodian supply |
| Four C14-only route A copies | title, number and date per sha256 from Stream A |

## Reproduce

Set `MIMAMSA_ACQ_RAW` and `MIMAMSA_ACQ_TEXT` to scratch folders, run `fetch_indiacode.py`, `fetch_sc.py`, `fetch_items.py`, then `build_package.py` with `MIMAMSA_FABLE_RAW` pointing at research's raw folder. The scripts need `pdftotext` and nothing else beyond the standard library.
