# Pension pages for independent AI verification (Batch 005, version 2, 24 December 2026)

121 pages: Entitlement Rules 2008 (23), Entitlement Rules 2023, PDF pages 1 to 19 (19), and 17 Defence Ministry pension letters (79). The transcriptions were typed by Claude models from the page images. Nobody has verified them. Your task, as a reader from a different model family, is to say whether each transcription is exactly what the page prints. Do not judge whether the law is right or in force.

Use only this folder. Version 1 (`batch_005_pension_121_pages`) is withdrawn.

## Files
- `P01` to `P10`: ten packages of 9 to 14 items. Each has `_A_IMAGES.zip` (page images, `PAGES.csv`) and `_B_TRANSCRIPTIONS.zip` (one text file an item).
- Each item has three images at 200 dpi: the full page, and its top and bottom halves, which overlap. Work from the halves; the full page is for layout.
- `ORIGINAL_PDFS.zip`: the source files, named by SHA-256, for closer inspection.
- `PAGE_INDEX.csv`: every item with its document, PDF page and hashes.

## Order of work, one package at a time
1. **Open A only.** Read each page from top to bottom and write out the whole page as you read it: headings, numbering, tables cell by cell (cells separated by ` | `), footnotes, provisos, notes, copy list. Keep misprints. Write `[illegible]` where you cannot read, and `[?word?]` where you doubt. Save it as `readings/<item_id>.txt`.
2. **Then open B.** Compare your reading with the transcription, word by word. Go back to the image for every difference.
3. **Check these on purpose, even where nothing differs:** numbers, dates, percentages and rates; every table cell; not, shall, may, must, unless, except, provided that; exceptions and provisos; rule, paragraph, letter and annexure references; names of authorities; missing or repeated lines.
4. **Record one line for each difference** in `findings.jsonl` (`finding.schema.json`), and one line for each item in `page_results.csv`.

If you cannot read a complete page, say so. A page counts as reviewed only when its whole reading is returned. Extracts were returned last time and could not clear any page.

Marks in the transcriptions that are not differences in themselves: `[handwriting]`, `[signature]`, `[stamp]`, `[illegible]`, `[?word?]`. Say if you can read what such a mark leaves open. Line breaks and spacing do not matter; the order of the text does.

## Controls
In each package one transcription has a few errors planted in it on purpose. You are not told which. This shows whether differences are being found. Report them like any other difference. Your own reading of that page still counts, because it is compared with the unaltered text afterwards. The key is held by the preparer; its SHA-256 is in `CONTROL_KEY_SHA256.txt`, and it will be released after your results are in.

## What to return, for each package
- `readings/<item_id>.txt` for every item
- `findings.jsonl`
- `page_results.csv` with the columns: item_id, transcription_sha256, whole_page_read (yes/no), ai_review_status, differences_found, remarks

`ai_review_status` is one of:

| Value | Meaning |
| --- | --- |
| AI_MATCHES_PAGE | whole page read, no difference |
| AI_DIFFERENCES_FOUND | whole page read, differences recorded |
| AI_PARTLY_READ | some of the page could not be read or was not read |
| AI_NOT_REVIEWED | not done |

## Two separate statuses
This review fills only the AI review status. The human review status stays `NOT_REVIEWED` until a named person has compared the page with its image. An AI result is never entered as human review, does not approve a correction and is not legal validation.
