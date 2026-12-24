# Production library: the 237 corrected documents, and what a production site lacks today

**As of** 25 December 2026. Measured on the last library built before the corrections, and confirmed by a second count from that library's
files. List by document: [PRODUCTION_LIBRARY_237.csv](PRODUCTION_LIBRARY_237.csv).

## Today a production site offers nothing
Four things stop it, each by itself. None is a fault: these are the controls working.

| What stops it | What is unavailable | What opens it |
| --- | --- | --- |
| Setup cannot install a production site | everything | PR 207 and PR 208 merged, then the owner releases the step |
| Five sampled checks have no approved limits | the **whole** library, search by words included | measurement here, then on the target computer; the owner accepts the limits |
| No release, register or trust-list key; no exclusion list | the whole library | the owner, after the hold |
| No purpose for signing the search model | search by meaning, and with it the research profile that was evaluated: the profile does not start without the model | the owner's decision, and vectors that a site can reproduce |

Search by words alone is not a substitute. On 80 used questions it showed 27 of 150 critical provisions, against 51 with search by meaning.

## The 237 corrected documents
AI read 2,056 pages again from their images. None is approved, so a production library leaves the corrections out and keeps the earlier
text. **No document disappears**, and no page is lost: the original page image stays.

| Group | Documents | Corrected pages | Pages left with no words | Words of the correction that search still finds, average per page |
| --- | ---: | ---: | ---: | ---: |
| Tribunal orders, Guwahati | 186 | 1,486 | 0 | 97% |
| High Court (11) and Supreme Court (1) judgments | 12 | 97 | 0 | 94% |
| Notifications of the Army Rules | 20 | 185 | 0 | 95% |
| Entitlement Rules 2008 | 1 | 23 | **15** | **33%** |
| Entitlement Rules 2023 | 1 | 186 | 29 | 84% |
| Ministry of Defence pension letters | 17 | 79 | 13 | 82% |
| **Together** | **237** | **2,056** | **57** | |

What this means:
- **The Entitlement Rules 2008 are the serious loss.** Most of the document cannot be searched, and it governs many pension cases.
- **Three pension letters lose much of their text:** 27 October 1998 (duty and leave), 31 January 2001 (casualty pension) and 1 September
  2005 (stages of decision).
- **Tribunal orders and judgments lose little for search.** A wrong figure or name can still stand in any of them.
- **A risk to close first:** the 185 pages of Army Rules notifications may be quoted in that library, from scanner text. [These pages](PRODUCTION_SCAN_PAGES.csv),
  must carry the scanner-text warning in the library that is built, or not be quoted. The list names the pages only: for each library it is made
  again from the text that library serves (`scan_page_pictures.py`, `add_transcription_notices.py`), and the build must fail if one of these
  pages can be quoted without a notice. The current development
  library has 223 of the 237 documents corrected (1,990 pages); 66 pages of the letters are re-pinned for the next one.

## Other documents that are held but do not serve well
| Document | State | Repair |
| --- | --- | --- |
| AFT (Procedure) Rules 2008 and three more Tribunal instruments | the unreadable half in Hindi comes before the English | 30 English pages transcribed and read a second time by AI; for the next library |
| Pension Regulations for the Army, Part I, 2008 | filed as an untitled judgment, about 193 regulations not separated | for the next library |
| 67 pension regulations of Part II | separated wrongly | for the next library |
| 572 judgments, 479 of them orders of the Guwahati bench | searchable, not quotable: the older identity record refuses only because completeness was not checked; no defect is recorded | open for the owner (PD-QP-02): let the register override this one reason |
| 49 register entries | name judgments the library does not hold | removed when the register is bound to a library |

## Recommended order of admission
1. Entitlement Rules 2008 (23 pages), then the three letters above (38 pages).
2. Entitlement Rules 2023 (186 pages) and the other letters (41 pages).
3. Notifications of the Army Rules (185 pages).
4. Leave the 198 Tribunal orders and judgments on their earlier text for the pilot: 77% of the pages for little gain in search.

An AI reading supports a person's check and does not replace it. The owner names the person for the pension pages.
