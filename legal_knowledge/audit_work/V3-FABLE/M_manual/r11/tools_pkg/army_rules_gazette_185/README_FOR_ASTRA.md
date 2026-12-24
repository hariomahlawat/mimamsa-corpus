# Army Rules in the Gazette: 185 pages for independent AI verification (Batch 008, 25 December 2026)

The Gazette print of the Army Rules, 1954 (S.R.O. 484 of 1954, 53 pages, packages P01 to P04) and 19 amending notifications of 1961 to 2022 (132 pages, P05 to P15, in order of year). Claude models typed the transcriptions from the page images. Nobody has verified them. Say whether each transcription is exactly what the page prints; do not judge whether a rule is right or in force.

This follows Batches 006 and 007 (31 and 14 passages) and does not replace them. If time is short, do P01 to P04 first.

## Order of work, one package at a time
1. **Open the A folder only.** Each page has a full image and an overlapping top and bottom half, 200 dpi. Read from the halves and write out the whole page: headings, rule numbers, forms and tables cell by cell (cells separated by ` | `), footnotes, provisos. Keep misprints. Write `[illegible]` where you cannot read and `[?word?]` where you doubt. Save as `readings/<item_id>.txt`.
2. **Then open the B folder.** Compare word by word and go back to the image for every difference.
3. **Check on purpose:** rule and sub-rule numbers, dates, periods and amounts; not, shall, may, unless, except, provided that; which words an amendment omits, inserts or substitutes, and in which rule; missing or repeated lines.
4. **Record** one line for each difference in `findings.jsonl` (`finding.schema.json` is in every A folder), and one line for each item in `page_results.csv`.

If you cannot read a whole page, say so: a page counts as reviewed only when its whole reading is returned. A page that is Hindi only: say so and go on.

## Afterwards: `C_MINOR_DIFFERENCES.csv`
99 places where the typed copy of the Rules in the application differs from the Gazette without changing the sense, as far as we can tell. For each, look at the Gazette image and return `minor_results.csv`: n, gazette_words_seen, agrees (yes/no), changes_the_meaning (yes/no/unsure), remarks. The column `gazette_items_to_look_at` is found by script and can be wrong or empty. A later amendment may explain a difference; say so if you see it.

## Controls
In each package one transcription has a few errors planted on purpose. You are not told which. Report them like any other difference. Your own reading of that page still counts. The key is held by the preparer; its SHA-256 is in `CONTROL_KEY_SHA256.txt`.

## Return for each package
`readings/<item_id>.txt` for every item, `findings.jsonl`, and `page_results.csv` with: item_id, transcription_sha256, whole_page_read (yes/no), ai_review_status, differences_found, remarks. `ai_review_status` is AI_MATCHES_PAGE, AI_DIFFERENCES_FOUND, AI_PARTLY_READ or AI_NOT_REVIEWED.

This fills only the AI review status. The human review status stays `NOT_REVIEWED` until a named person has compared the page with its image. An AI result approves nothing and is not legal validation.
