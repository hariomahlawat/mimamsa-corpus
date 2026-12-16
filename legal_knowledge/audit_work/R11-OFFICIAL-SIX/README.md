# Six official files (owner approval 2026-12-16)

Uploaded to the private dataset `hariomahlawat/mimamsa-corpus`, branch `stream-a-mkr2`, as new paths only. `main` is unchanged.

**Pin: `89fe0f3d87ee905699a652b9703b5541405feb81`** (batch a `67c1dd47`, batch b `89fe0f3d`; parent `a55fe511`).

| Document | Text served | Points to note |
|---|---|---|
| `act-inter-services-organisations-2023` | all 5 pages | Act 28 of 2023; in force 10 May 2024 |
| `notification-iso-act-2023-commencement-sro-13e-2024` | both pages | S.R.O. 13(E), 8 May 2024 |
| `rules-inter-services-organisations-2025` | all 4 pages | S.R.O. 10(E), 27 May 2025 |
| `rules-criminal-courts-court-martial-adjustment-1978` | pages 408 to 411 of 438 | As reproduced in High Court rules; Gazette text not held; 1987 amendment not verified |
| `rules-entitlement-casualty-pensionary-awards-2008` | pages at or above 80 confidence | Scan; annexed papers (9 to 23) held back |
| `rules-entitlement-casualty-pension-disability-2023` | pages at or above 80 confidence | Scan; includes the Guide to Medical Officers 2023; annexed papers (20 to 35) and some form pages held back |

- Status is `unknown` for all six: later amendment or repeal has not been checked.
- No edition of the entitlement rules is marked as governing. The 1982 edition is not held. Supersession is recorded only as a proposal (`llm_proposed`) with the source sentence, awaiting legal review.
- 80 is this batch's confidence threshold (mean per page), not a project-wide rule. Served OCR text has not been proofread. Full recognition output, including weak pages, is in `data/text_ocr/r11/` and is not evidence.
- An earlier, shorter copy of the 2023 edition (`29f6fa2c...`, 35 pages) stays where it was preserved.

`official_six.py` plans, uploads and verifies. `HF_UPLOAD_MANIFEST_*.tsv` were committed before each upload; `HF_WRITE_RECORD_*.json` hold the commit ids and the fresh-download checks (26 files, no mismatch).
