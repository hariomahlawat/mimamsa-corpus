# Master corpus text corrections (TC-1)

Owner standing decision, 17 December 2026: precompute-first architecture. Claude's capabilities, including visual
transcription of page images, are used during development to improve the master corpus. Approved improvements become a
permanent part of the master corpus and of every later offline package. The deployed application never depends on
Claude, external AI services or internet access.

## The three layers

| Layer | What it holds | Where |
| --- | --- | --- |
| 1. Original and faithful transcription | Raw source bytes (never modified), extracted text, approved page corrections | HF canonical dataset (raw, extracted text); `app/kbuild/config/text_corrections.json` (TC-1) |
| 2. Verified structure and metadata | Metadata corrections, completeness, held copies, quotation policy | `metadata_overlays.json`, `completeness_register.json`, `held_copies.json`, `config/quotation/*` |
| 3. AI-assisted enrichment | Statement candidates, vocabulary, annotations | Research inputs, never presented as legal text |

## What one TC-1 entry preserves

| Requirement | Field |
| --- | --- |
| The original source document and its SHA-256 | `doc_id`, `source_copy_sha256`; raw bytes unchanged in the dataset |
| The original extracted text | `original_page_text_sha256` pins the exact text replaced; the text itself stays in the dataset |
| The AI-assisted or reconciled text | `corrected_text`, `corrected_page_text_sha256` |
| Page-level provenance | `page` (physical page of that copy) |
| Extraction method and version | `method`, `method_version` |
| Verification status | `verification` (who or what compared it with the page image) |
| Approval | `approval` {state, by, date, basis}; only APPROVED entries are applied |
| Correction history | `supersedes` chain; the register's git history |
| Unresolved discrepancies and errors in the source itself | `discrepancies` (recorded, never silently "corrected") |

## Rules

- **Fidelity.** A correction restores what the page prints. It never corrects the law, modernises language, infers
  unreadable words, reconstructs missing propositions, or folds later amendments into historical text. An error in the
  original source is preserved, recorded in `discrepancies`, and restricted at passage level through the quotation
  policy. Example: Army Rules r.23(3) in held copy 48f52219 omits "not" against the 1954 Gazette.
- **Source-pinned.** An entry applies only to the exact copy (`source_copy_sha256` of the verified bytes) and only while
  the extracted page text still hashes to `original_page_text_sha256`. Another edition, a replaced file, or a changed
  extractor is reported and left untouched.
- **Independent verification.** The verifier must not be the producer. An agent's own recheck is not independent
  verification, and the same model's agreement with its own output is not conclusive.
- **C16-governed copies** are served only with their G06-verified derivative. A corrected text needs a new admission, so
  TC-1 refuses these (`C16_GOVERNED_NEEDS_NEW_ADMISSION`).
- **Disclosure.** Corrected text of the Regulations and of Manual wording is never committed to the public repository;
  the register refuses it. Those sources need a private correction store, which is not built yet.

## Survival

The register is a committed build input, pinned by the build spec (`config_sha256` of tool
`mimamsa_kbuild.text_corrections`) and checked at S0, S1 and S2. S2 applies it before the derived record is built, so
every later product is derived from the corrected text:
- passages;
- provision records;
- search indexes;
- the disclosure gate;
- the release tree;
- meaning vectors, through `--build-meaning` over the new generation;
- packages.

Corrections therefore survive clean builds, cache rebuilds, corpus updates (an entry stays valid while its copy and page
text are unchanged), database regeneration, offline packaging and fresh installation. No build needs Claude or a
network service to reproduce them. To roll back, supersede or remove the entry and re-pin. Every applied and every
refused entry is listed in the S2 conversion report.

## Producing entries

`tools/corrections/propose.py` drafts a PROPOSED entry from a built generation and a corrected page-text file.
Approving is a separate, attributable edit.

## Not yet done

- A private store for Regulations and Manual corrections.
- Quoting OCR copies whose every page carries a verified correction (at present the copy's derivative flag still refuses
  OCR quotation).
- New G06 admissions for corrected C16 copies.
- The in-app review and correction interface for future offline ingestion.
