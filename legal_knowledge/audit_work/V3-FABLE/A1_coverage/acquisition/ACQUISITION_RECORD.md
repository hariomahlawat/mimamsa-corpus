# Scoped acquisition record (owner decision 4, 7 December 2026)

Research-side acquisition from allow-listed official sources. **Nothing was written to the corpus, to the engineering working stores or to Hugging Face.** The files sit in the private research data area with their original bytes; ingestion, source classification and any upload are for engineering (Opus) under the existing corpus governance. Machine record: `ACQUISITION_RESULT.json`; every request: `request_log.csv`; tool: `fetch_scoped.py`.

Requests made: 28 (indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com: 24, egazette.gov.in: 1, www.mod.gov.in: 2, indiacode.gov.in: 1). Rate limit, robots.txt and the configured User-Agent were applied by the tool. No login, CAPTCHA or commercial database was used.

## Result by target

| Target | Golden source | Result | SHA-256 (first 16) | Bytes |
| --- | --- | --- | --- | --- |
| 1. Regulations for the Army (Defence Service Regulations), Revised Edition 1987, any volume | GS-0003 | NOT_FOUND_ON_OFFICIAL_SOURCE |  |  |
| 2a. SRO 17(E) dated 6.12.1993 (Army Rules amendment) | GS-0065 | ALREADY_HELD |  |  |
| 2b. SRO 188 of 4 Jun 1979 (Army Rules amendment) | GS-0065 | ALREADY_HELD |  |  |
| 2c. SRO 258 dated 27 Nov 2002 (alleged Army Rules amendment) | GS-0065 | ALREADY_PLANNED_BY_ENGINEERING |  |  |
| 2d. Later Army Rules amendments | GS-0065 | ALREADY_HELD |  |  |
| 3. Supreme Court, 1993 INSC 280, Bhuwneshwar Singh v. Union of India |  | ALREADY_HELD |  |  |
| 4. L. Chandra Kumar v. Union of India (1997) | GS-0139 | ACQUIRED | a59ab09ddeb36a28 | 2334803 |
| 4. Rojer Mathew v. South Indian Bank Ltd (2019) | GS-0142 | ACQUIRED | 3480f36be885c42a | 2989387 |
| 4. Joginder Singh v. State of Himachal Pradesh (1970) | GS-0167 | ACQUIRED | d4bb609bc01c04ee | 531398 |
| 4. Balbir Singh v. State of Punjab (1994) | GS-0168 | ACQUIRED | 0e73e51899af0d93 | 722834 |
| 4. D.S. Nakara v. Union of India (1982) | GS-0207 | ACQUIRED | bde0abe96a149893 | 1561133 |
| 4. Union of India v. SPS Vains (2008) | GS-0208 | ACQUIRED | 28a441fcf6ffa107 | 379399 |
| 4. Major General I.P.S. Dewan v. Union of India (1995) | GS-0217 | ACQUIRED | 2b67e86631cf53c0 | 405934 |
| 4. Union of India v. Major Bahadur Singh (2005) | GS-0218 | ACQUIRED | c54ae9b922f1a29c | 405811 |
| 4. Sukhdev Singh v. Union of India (2013) | GS-0219 | ACQUIRED | 5177eb34ebaacc67 | 281507 |
| 4. Major E.G. Barsay v. State of Bombay (1961) | GS-0165 | ALREADY_HELD |  |  |
| 4. Ex-Havildar Ratan Singh v. Union of India (1991) | GS-0183 | ALREADY_HELD |  |  |
| 4. Union of India v. Thomas Vaidyan M. (CA 5327/2015) | GS-0146 | ALREADY_HELD |  |  |
| 4. Union of India v. Col. NC Isaac (Retd.), 2026 INSC 993 | GS-0205 | ALREADY_HELD |  |  |
| 4. Ram Sarup v. Union of India (1963) | GS-0164 | ALREADY_HELD |  |  |
| 4. State of Sikkim v. Jasbir Singh (2022) | GS-0170 | ALREADY_HELD |  |  |
| 4. Indian Ex-Servicemen Movement v. Union of India (2022), 2022 INSC 315 | GS-0209 | ALREADY_PLANNED_BY_ENGINEERING |  |  |
| 4. Union of India v. Lt Gen Rajendra Singh Kadyan (2000), 2000 INSC 358 | GS-0216 | ALREADY_PLANNED_BY_ENGINEERING |  |  |
| 4. Union of India v. Ram Avtar (C.A. 418/2012, order of 10-12-2014) | GS-0203 | ALREADY_PLANNED_BY_ENGINEERING |  |  |
| 4. Major G.S. Sodhi v. Union of India (1990/1991) | GS-0159 | PROPOSED_ALLOWLIST_ADDITION |  |  |
| 4. Major General Inder Jit Kumar v. Union of India (1997) | GS-0160 | PROPOSED_ALLOWLIST_ADDITION |  |  |
| 4. Major (Retd) Hari Chand Pahwa v. Union of India (1994) | GS-0211 | PROPOSED_ALLOWLIST_ADDITION |  |  |
| 4. Union of India v. Colonel G.S. Grewal (2014) | GS-0220 | PROPOSED_ALLOWLIST_ADDITION |  |  |

## Host notes

- `egazette.gov.in`: robots.txt request failed TLS verification; no further request
- `www.mod.gov.in`: robots.txt 200 (Allow: /); one page fetched; the source is enabled:false in config (earlier 403), this time it answered 200
- `indiacode.gov.in`: robots.txt HTTP 500; no further request made
- `indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com`: robots.txt 404; 3 listings, 11 year metadata indexes (kept under index/, not corpus documents), 9 PDFs

## What each result means

- **ACQUIRED**: the official PDF was fetched once from the Supreme Court open-data bucket named in `config/sources.yaml`, hashed, and checked against the party names and year. The source class of this bucket (official reproduction versus court-hosted original) is an owner or engineering decision and is not asserted here.
- **ALREADY_HELD**: the document is in the held corpus or the engineering working store; no request was made. Two golden-register entries were held under garbled titles (Barsay, Ratan Singh); the register correction is noted in the JSON.
- **ALREADY_PLANNED_BY_ENGINEERING**: engineering has an open acquisition item; left to it to avoid duplicate acquisition.
- **PROPOSED_ALLOWLIST_ADDITION**: the judgment appears to be available only from a Supreme Court host that is not on the allow-list. No request was made. Adding a host is an owner decision.
- **NOT_FOUND_ON_OFFICIAL_SOURCE**: no official copy was located. The Regulations for the Army remain a custodian request (engineering reference A4-ACQ-041).

## Open items for the owner

1. Source class to record for the nine acquired Supreme Court PDFs, and instruction to engineering to ingest them.
2. Whether to allow-list the Supreme Court hosts needed for the four judgments marked PROPOSED_ALLOWLIST_ADDITION.
3. The e-Gazette host fails TLS verification from this machine (incomplete certificate chain). No request beyond robots.txt was made; Gazette amendments not already held (notably the alleged SRO 258 of 2002) stay open.
4. Regulations for the Army: obtain through the custodian with a stated access marking.
