# Acquisition record, addendum 2 (7 December 2026)

Follows the owner decisions in "Research Consolidation and Systematic Knowledge Construction". Nothing was written to the corpus, to engineering stores or to Hugging Face.

## 1. Nine acquired Supreme Court judgments: ready for governed ingestion by Opus

The owner approved ingestion. Research hands over; it does not ingest.

| Item | Value |
| --- | --- |
| Files | nine PDFs, original bytes, named by SHA-256, in `E:\Mimamsa-Data\v3-fable\acquisition\raw\indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com\` |
| Hashes, URLs, sizes, times | `ACQUISITION_RECORD.md` (this folder) and `request_log.csv` beside the files |
| Source class to apply | third-party open-data reproduction of a court record (the existing class). **Not** a direct court-hosted original |
| Rendition | scanned pages of the Supreme Court Reports with a reporter's headnote before the judgment. The headnote is not the judgment and must not be indexed as a holding |
| Text | Research made a working text copy with `pdftotext` for its own reading (`acquisition\text\`). The scans carry OCR noise in running heads and margins. Engineering should run its own extraction and OCR quality step |

## 2. Four outstanding Supreme Court judgments: not acquired

Targets: Major G.S. Sodhi (1990/1991), Inder Jit Kumar (1997), Pahwa (1994), Grewal (2014).

| What was tried | Result |
| --- | --- |
| Year indexes of the allow-listed open-data bucket | no matching entry found for the four |
| Web search limited to government domains | no official document URL. Two snippets gave particulars to verify: Pahwa as Civil Appeal 831 of 1993 decided 26 July 1994; Grewal as Civil Appeal 3879 of 2013 decided 28 or 30 May 2014 |
| Supreme Court sites | not contacted by the fetch tool. No Supreme Court host is on the allow-list in `config/sources.yaml`, and the configuration records that the court's judgment search is behind a CAPTCHA |
| Built-in browser to the court's digital reports site | the navigation was refused. Not retried |

During the search, a helper fetched five files from a court judgment-information address that turned out to be unrelated cases. They are recorded as discovery requests. They are not corpus documents and should be discarded.

**What is needed to finish.** The approval covers "verified official Supreme Court hosts", but the crawler's allow-list has none. Engineering owns that file. To proceed: (a) engineering adds a verified court host with its rate limit, and (b) a direct document address for each judgment is identified that does not require solving a CAPTCHA. If the only route is the CAPTCHA search, the judgments must be supplied by a person. Until then the four stay on the missing-source list, and no candidate asserts their holdings except through what a held judgment says about them.

## 3. e-Gazette TLS failure: diagnosed, with a secure remedy

Certificate verification was never disabled.

| Finding | Detail |
| --- | --- |
| Cause | the server sends only its own certificate and omits the intermediates. Clients that do not fetch missing intermediates (Python, curl) cannot build a chain. Browsers do fetch them, which is why the site opens in a browser |
| Server certificate | `CN=egazette.gov.in`, issued by Let's Encrypt `YR1`, valid to 14 January 2027 |
| Missing intermediate 1 | Let's Encrypt `YR1`, issued by `ISRG Root YR`. SHA-256 `13:94:96:34:D9:9C:D6:FD:6A:A8:0B:C0:34:FE:FA:CC:EB:19:69:FE:EF:98:65:86:71:3E:CD:BB:05:75:8D:3F` |
| Missing intermediate 2 | `ISRG Root YR`, cross-signed by `ISRG Root X1`. SHA-256 `07:26:39:D0:B1:40:D5:BF:FA:E1:6A:D9:C3:F6:CC:60:86:04:06:21:F5:1E:E6:1A:6D:46:A8:91:5C:07:CF:76` |
| Where they came from | the issuer addresses printed in the certificates themselves (the certificate authority's own publication points) |
| Check | with the two intermediates supplied as untrusted chain certificates, `openssl verify` succeeds against the standard root store. Trust still rests on `ISRG Root X1`, which was already trusted |

**Remedy.** Use a certificate bundle made of the standard roots plus these two intermediates, and point the fetch tool at it (`REQUESTS_CA_BUNDLE` or the `verify=` argument of the HTTP client). Research built one at `acquisition\tls\ca_bundle_with_le_yr_chain.pem`. No root is added and no check is weakened: the intermediates are only accepted because they chain to a root already trusted.

Maintenance: the intermediates expire in 2028 and 2032, and the site may change issuer. On a new TLS failure, repeat the diagnosis; do not turn verification off. Engineering should verify the two fingerprints independently against the certificate authority's published list before adopting the bundle.

**State after the fix.** With the bundle, the TLS handshake completed and `robots.txt` returned HTTP 503 ("service unavailable"). Under the crawl rules an unavailable robots file means stop, so no further request was made. The Gazette notifications remain outstanding for a server reason, no longer a certificate reason. Retry at a later time, outside Indian working hours.

## 4. Unchanged

- Regulations for the Army: custodian acquisition requirement (owner decision 5). The seven new stage records list about 40 paragraphs of the Regulations that the manual or the courts rely on (`M_manual/stage_*/STAGE_RECORD.json`).
- India Code returned HTTP 500 for `robots.txt` on 6 December; not retried in this round.
