# Leak-check indexes: second rebuild, and the S4 refusal (2026-12-16)

The first rebuild (`leak_index_2026-12-16`) was not sufficient. Build mkr3b stopped at S4 (`MIML_GATE_FAILED`, 11 findings,
two PDFs). S0 to S3 had passed. The refused build and its report are kept.

| PDF | Findings | Cause | Action |
|---|---|---|---|
| `78e58832...` Regulations for the Army, volume I | 5 (page 105) | The corpus text has a `[[page N]]` marker between pages. The gate reads the PDF across the break, so phrases that run over a page end had not been subtracted | Both volumes listed a second time without markers. Same words; no document added. Covered by the owner's decision of 2026-12-16 |
| `a723ded8...` Rajasthan High Court General Rules, 438 pages | 6 (pages 88 to 90, 418) | It is the original behind `rules-criminal-courts-court-martial-adjustment-1978`. Only 4 of its pages are in the corpus text; the gate reads the whole file | **Not** in the owner's index approval, so not subtracted. The document is left out of build mkr3c and awaits an owner decision |

Evidence (`pagebreak_check.py`, `pdfcheck.py`; counts only):

- Volume I: PDF and corpus text have the same 101,777 words in the same order. 12-word matches: 0 with markers, 11 without, and the same 11 in the PDF.
- After the rebuild: volumes I and II have 0 matches of either kind. `a723ded8` still has 438 twelve-word matches (longest 9-gram run 44), as expected.

The gate, the allow-list and the 40-word limit are unchanged. The earlier indexes are preserved as `*.2026-12-16-r4.json` and
`*.2026-12-10-r3.json`. Build mkr3c is the mkr3a selection less that one document (5,478 documents).
