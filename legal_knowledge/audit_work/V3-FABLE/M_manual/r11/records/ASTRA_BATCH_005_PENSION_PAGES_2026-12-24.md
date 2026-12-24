# Batch 005: 121 pension pages for Astra (24 December 2026)

Owner, 24 December: Astra is to verify all 121 pension pages independently, comparing complete pages; packages go to the private dataset; AI review and human review are recorded separately. It does not hold up the internal evaluation build.

**Version 1 is withdrawn (same day).** Its controls were pages repeated from another package, so the index and the odd document in each package gave them away before any reading. The engineering session found this. If any version 1 result exists, its control score is void.

- **Where:** private dataset `hariomahlawat/mimamsa-corpus`, folder `verification/astra/batch_005_v2_pension_121_pages/`, commit in `tools_pkg/HF_COMMITS.csv`. Additive only. Version 1 (commit 47fcbd1e) stays as history with a `WITHDRAWN.md` note.
- **What:** ten packages. `P01` to `P02` Entitlement Rules 2008 (23 pages), `P03` to `P04` Entitlement Rules 2023 pp. 1 to 19, `P05` to `P10` the 17 letters (79 pages). Each has `_A_IMAGES.zip` and `_B_TRANSCRIPTIONS.zip`. `ORIGINAL_PDFS.zip` holds the 19 source files, none of which was on the dataset as a file of its own.
- **Records here:** `tools_pkg/` holds the builder, instructions, finding schema, scorer, staged manifest, page index, commit and re-download check.

## Design
1. Astra writes out each whole page before opening our text. Batch 001 returned one extract a page and could clear nothing.
2. Each package has one declared control: the transcription of one page carries three planted errors. No page is repeated, so nothing in the package shows which. The key stays local; its SHA-256 is published. The page is still reviewed, because the scorer compares Astra's own reading with the true text. A reading that repeats a planted error was copied, not read, and does not count. A control text has no matching hash in the register, so it cannot be approved.
3. `score_astra_returns.py` recomputes the differences from Astra's reading and ours. A page whose reading covers less than nine tenths of the words is AI_PARTLY_READ, whatever Astra says. It also writes the reviews file that the notice tool reads, always with the human review empty.

## Status fields
| Field | Set by | Values |
| --- | --- | --- |
| ai_review_status | the scorer, from Astra's return | AI_NOT_REVIEWED, AI_PARTLY_READ, AI_DIFFERENCES_FOUND, AI_MATCHES_PAGE |
| human_review_status | a named person only | NOT_REVIEWED until then |

All 121 pages stand at AI_NOT_REVIEWED and NOT_REVIEWED today. Neither field approves a correction.

## Limits
Astra is a different company's model, but still an AI: agreement is evidence, not proof. Both models may misread the same faint digit. Planted errors measure whether differences are noticed, not whether every real one is. The true texts are in version 1 and elsewhere on the dataset, so a reader who went looking could still find the controls; Astra should be given only the version 2 files.

## Material for the human reviewer (25 December 2026)
Four offline check sheets with a guide, in the owner's internal folder `Check-Sheets-Pension-121-pages`: Entitlement Rules 2008 (23 pages), 2023 Rules pp. 1 to 19, the 17 letters (79), and, beyond the 121, the 2023 Rules pp. 20 to 187 (167; page 54 has no typed text). Page and text side by side, enlargement, three answers, a note for each difference, results saved to a file. Tested in a browser. `tools_pkg/read_human_checks.py` reads the results; it refuses a result for a text that is not the registered one and approves nothing. The reviewer is asked not to see the AI review first.
