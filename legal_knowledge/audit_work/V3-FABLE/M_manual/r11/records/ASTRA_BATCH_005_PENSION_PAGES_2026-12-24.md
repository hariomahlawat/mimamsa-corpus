# Batch 005: 121 pension pages for Astra (24 December 2026)

Owner, 24 December: Astra is to verify all 121 pension pages independently, comparing complete pages; packages go to the private dataset; AI review and human review are recorded separately. It does not hold up the internal evaluation build.

- **Where:** private dataset `hariomahlawat/mimamsa-corpus`, folder `verification/astra/batch_005_pension_121_pages/`, commit `47fcbd1e2c645ff5641476ef8551fc7368ac5bc8`. 26 files, additive only.
- **What:** ten packages. `P01` to `P02` Entitlement Rules 2008 (23 pages), `P03` to `P04` Entitlement Rules 2023 pp. 1 to 19, `P05` to `P10` the 17 letters (79 pages). Each has `_A_IMAGES.zip` and `_B_TRANSCRIPTIONS.zip`. `ORIGINAL_PDFS.zip` holds the 19 source files, none of which was on the dataset as a file of its own.
- **Records here:** `tools_pkg/` holds the builder, instructions, finding schema, scorer, staged manifest, page index, commit and re-download check.

## Design
1. Astra writes out each whole page before opening our text. Batch 001 returned one extract a page and could clear nothing.
2. Each package has one declared control: a page repeated from another package with three planted errors. The instructions say so, but not which item it is. The key stays local; its SHA-256 is published. A control text has no matching hash in the register, so it cannot be approved.
3. `score_astra_returns.py` recomputes the differences from Astra's reading and ours. A page whose reading covers less than nine tenths of the words is AI_PARTLY_READ, whatever Astra says.

## Status fields
| Field | Set by | Values |
| --- | --- | --- |
| ai_review_status | the scorer, from Astra's return | AI_NOT_REVIEWED, AI_PARTLY_READ, AI_DIFFERENCES_FOUND, AI_MATCHES_PAGE |
| human_review_status | a named person only | NOT_REVIEWED until then |

All 121 pages stand at AI_NOT_REVIEWED and NOT_REVIEWED today. Neither field approves a correction.

## Limits
Astra is a different company's model, but still an AI: agreement is evidence, not proof. Both models may misread the same faint digit. Planted errors measure whether differences are noticed, not whether every real one is.
