# Mimamsa Release 1 (Research Edition, Windows): release notes. DRAFT r3, candidate, not a release

Release 1 is an offline research library of published Indian military-law sources with a local AI research assistant.
It is **research and candidate data**. It is not legally verified, and no legal approval exists (AUTH-LEDGER version 0).
This candidate is signed with a **development key**. Production signing is on hold, and an installation configured for
production mode refuses this release.

## 1. What this candidate contains

| Item | Value |
| --- | --- |
| Corpus generation | `R16-mkr2g-0be2b74d-20261215-21b41146` (build B-20261215-mkr2g-0be2b74d; S9 VERIFIED) |
| Corpus inputs | HF dataset revision 2a9eeef4; completeness register v3.2 (2,149 entries); held copies v2 (247 entries) |
| Documents served | 5,138 (5,133 searchable; 5 Hindi Act copies have no English text) |
| Quotable documents | 2,005: 8 Acts, 1,986 judgments, 11 notifications |
| Discovery-only documents | 3,128: exact text is shown and labelled "Discovery only", never as a quotation |
| Application | `claude/r1-ai-research`; package `pkg-<commit>` with `SHA256SUMS` (see the RC record) |
| Local model | Qwen3 1.7B ONNX (CPU int4), in the package with its licence; the planner and selector only |

## 2. What a user can do

- **Search** words, phrases or identifiers (sections, case numbers, citations), with exact identifier matches first.
- **Read** each document as the original page image or as extracted text. Quotable copies are marked "Quotable: all
  pages present".
- **Ask** a question in plain English. The local model plans searches and picks passages. Every passage shown is either:
  - a **verifier-issued quotation**: exact text matched to the current served page; or
  - **discovery only**: exact text, but from a copy whose completeness is not established, so it is not a quotation.

  No answer text is written for the user. Opening an evidence item shows the exact quoted span marked on its page.
- **Statutes, Graph, Commander and Studio** workspaces, as in the earlier R1 drafts. All are research aids, not legal
  advice.

## 3. Corpus scope and disclosed exclusions (owner decisions, 15 Dec 2026)

The corpus scope is frozen at this generation. Nothing is deleted: each original and its record stays in the corpus
repository.

| Held out of the served corpus | Copies | Reason |
| --- | --- | --- |
| General-law judgments, item-reviewed, no military-law content | 224 (106 + 94 + 24) | `HELD_NOT_MILITARY_LAW_ITEM_REVIEWED` |
| Damaged source PDFs (repaired cross-reference) | 23 | `HELD_SOURCE_DAMAGED_REPAIRED_XREF` |

Retained by owner decision: 80 adjacent judgments (central armed police forces, resettlement and similar) and 18
unclear ones. They may appear in results. They are not decisions under the service Acts unless their text says so.

## 4. Why a copy is quotable or not

A copy is quoted only when every check permits it:
- its pages are complete, checked against its own printed page numbering (completeness register);
- its text layer is native: R11 checks every page for invisible, zero-opacity or white text and for text that
  extraction sees but the page does not draw;
- its derived text is the bound derivative;
- for C16-governed copies, its identity record also permits quoting.

Of the 2,149 register entries, 2,005 copies are quotable in this candidate:
- 2 J&K judgments carry hidden text on page 1 (R11), so they stay discovery-only;
- 14 are among 74 High Court judgments the importer withholds because their text is not bound to the identity receipt;
- 128 C16-governed copies (mostly AFT) have identity completeness `NOT_CHECKED`, so the identity layer does not permit
  quoting.

The last two are fail-closed checks, not defects of the text. Fixes are queued for R1.1.

"All pages present" is not a determination that the legal text is current, authentic or correct.

## 5. Known limitations

- **Selection quality.** On the six reference questions, the model usually could not rank the candidates, and the
  order fell back to search rank. Evidence can therefore include passages that bear only loosely on the question. One
  example: for "court of inquiry, cross-examination", BNSS/BSA provisions are shown ahead of Army Rule 180, which is
  discovery-only.
- **Statute lane.** When a question names an Act ("Army Act 1950"), that Act's provisions are preferred. When it does
  not, the Act chosen can be another service Act: "soldier ... overstaying leave" quoted the Air Force Act. Read the
  title of every evidence item.
- **No contrary-authority check.** Contrary or limiting authority may exist, and the answer says so.
- **Not quotable in R1:** the Army Rules 1954 (copy lacks the appendices), the regulations and the AFT Procedure Rules.
  These are discovery-only.
- **One generation change per service start.** After its start-up load, the web service allows one activation or
  rollback. Restart before the next change (`R1_OPERATOR_RUNBOOK.md`). Memory under repeated in-process switching is
  not qualified (V3A-16, open).
- **Installation.** The Windows service installation (virtual accounts, ACLs, firewall) has not been rehearsed on an
  isolated host for this candidate. It needs an isolated host (PD-R1-B5-HOST). Backup, restore and rollback were run
  with test data on the development host (see the RC record).
- **Model time budget.** Each model call is limited to 120 s. On overrun the step falls back and the answer says so.
- **Unsigned application package.** Authenticode and production release signing are owner gates.

## 6. Queued for R1.1 (not in this candidate)

- C16 identity completeness for the 128 register-complete governed copies.
- G06 binding for the 74 withheld High Court judgments.
- Research aids from Fable's increment 9:
  - authority signal ("order without reasons");
  - ranked provision-to-judgment second hop;
  - glossary subjects reaching the judgment query;
  - display labels for adjacent and unclear judgments.
- Relevance-filter correction:
  - require a service or force term with "invalidation";
  - never use a keyword match as the relevance test.
- 17 unreadable OCR texts; 149 originals labelled OCR that carry native text.
- R11 additions: scan-resolution and draw-order checks.
