# Embedded legal intelligence in the local collection: extraction completeness report (V3 Stream A)

**Requirement.** The owner's direction of 2026-12-06, "Preservation of Embedded Legal Intelligence", is a mandatory corpus-engineering completeness requirement.

**Scope.**
- Inputs: folder hierarchy and filenames of the owner's local collection (`<DATA>/Judgements`), plus the C16 local inventory for copy identity.
- Not done: no document content was read, no OCR was run and nothing was reprocessed.
- Aggregate figures: [NOMENCLATURE_COMPLETENESS.json](NOMENCLATURE_COMPLETENESS.json).
- Folder-level review queue: [FOLDER_REVIEW_QUEUE.json](FOLDER_REVIEW_QUEUE.json).
- Per-document records stay local (`<DATA>/v3-exec/nomenclature/`, with SHA256SUMS): FILES, FOLDERS, NODES, EDGES and GROUPS.

**Status of the output.** Everything produced is a **provenance-backed, human-curated research candidate**:
- every edge carries `is_finding: false`, `has_legal_effect: false`, its `basis`, the verbatim label and the relative path;
- it is not a verified legal proposition or judicial finding;
- it creates no AUTH-LEDGER, publication or serving effect.

## 1. Audit of the existing taxonomy-v2 (C16, generation-v5)

The taxonomy-v2 is `c16_taxonomy.py` plus `parse_filename_legal_metadata` in `c16_reconcile.py`, on the Codex branch (read-only). It was measured against the real population of 1,965 files and 369 folders.

| Gap in taxonomy-v2 | Measured effect |
| --- | --- |
| Filename parser matched only `AA\|AR\|AFA\|NA\|AFT <n>[, <n>]` prefixes | 1,320 of 1,965 files (67%) had no extracted element; case names existed only for the 633 prefixed files |
| No parties, dates, courts or citations extracted | 0 files carried them |
| `&`, `and`, spaces and ranges in provision lists not handled | 12 range labels unresolved; `AR 43, 44 & 48`, `AA Sec 71, 72 &73`, `AA Sec 34 36` lost provisions |
| Alphanumeric provisions truncated | `AR 13A`, `15A`, `16A` and `16C` read as 13, 15 and 16; `AA SECTION 166` read as 16; `39 (a)` read as 39 |
| Bare `AFT 2014` read as a provision | The year became a provision (the owner rule says bare AFT is the forum) |
| Folder provisions only for `AA 12`-style labels | 2 folder-based provision edges in the whole collection |
| No instruments other than AA, AR, AFA, NA and AFT | IPC, CrPC, Evidence Act, RTI Act and Constitution folders were subjects only |
| Chapters not parsed | 223 folder labels sent to unresolved as "range not expanded" |
| No union across duplicates or renditions | A judgment filed under several rules kept only its own path's associations |

## 2. What the new parser extracts

The new parser is [nomenclature.py](nomenclature.py) and the builder is [build_nomenclature.py](build_nomenclature.py).

**Folders.** Every segment is classified as one of:
- INSTRUMENT;
- CHAPTER (number, title and stated section or rule range);
- PROVISION (lists, ranges, alphanumeric and sub-clauses, with a trailing subject such as "Sec 83 Dolli Incapax");
- SUBJECT, CONTAINER, or TOOL_ARTEFACT (conversion-tool folders, which are not subjects).

**Instrument.** The instrument of a section or rule folder is never guessed. It is recorded with one of these bases:

| Basis | Folders | Meaning |
| --- | --- | --- |
| EXPLICIT_LABEL | 27 | The label names it (`ARMY RULE 34`, `Sec 403 _ 405 ipc`, `(AR 22-176)`, `Art 32_226`) |
| ANCESTOR_EXPLICIT | 55 | A parent folder names the instrument (`CrPC/Sec 159`) |
| ANCESTOR_CONTEXT_INFERRED | 53 | The parent is a context folder: Discipline is read as the Army Act, Topic Wise Cases as the IPC, Section wise case laws, evidence compilation and confession as the Evidence Act |
| SIBLING_LABEL_INFERRED | 42 | The identical label sits under exactly one instrument elsewhere (`JUDGMENTS wrt HR/Sec 159` → CrPC) |
| SIBLING_LABEL_INFERRED_VIA_CONTEXT_FOLDER | 24 | As above, but the sibling's instrument is itself context-inferred |
| NONE | 23 | No instrument is determinable; left unresolved for legal review |

**Files.** Recognised patterns:
- provision prefix: 654;
- Indian Kanoon style `X_vs_Y_on_D_Month_YYYY`: 650;
- case name only: 399;
- reporter style `X vs. Y (DD.MM.YYYY - COURT)`, counted within the prefix and case-name shapes;
- curator note with case: 20;
- person with curator note: 5;
- Supreme Court download names: 30;
- SCC download names: 18 (the email fragment in each name is redacted in all outputs);
- case number with date: 2;
- truncated 8.3 names: 18;
- descriptive or non-judgment names: 169.

**Elements extracted:**

| Element | Files |
| --- | --- |
| Parties | 1,725 |
| Judgment date | 741 |
| Year only | 134 |
| Court | 232 |
| Citation (SCC, SCC OnLine, ILR, AIR, INSC) | 132 |
| Case number | 33 |
| Filename provisions | 654 |
| Provisions embedded in free text (e.g. "sec 494 ipc") | 53 |
| Owner's curator notes kept as text | 295 |

## 3. Completeness

| Measure | Count |
| --- | --- |
| Folders examined | 369 |
| Files examined | 1,965 (all matched to the C16 inventory) |
| Files fully parsed | 1,821 (92.7%) |
| Files partially parsed | 9 |
| Files unresolved | 135: 18 truncated 8.3 names; 117 topic or article names with no case identity in the name (e.g. "Permanent Commission", news articles) |
| Folder segments parsed | 227 |
| Folder segments parsed with recorded inference | 119 |
| Folder segments with unresolved instrument | 23 |
| Graph nodes | 8 instruments, 19 chapters, 221 provisions, 369 subject folders |
| Documents with at least one resolved provision | 1,189 (taxonomy-v2: 635) |
| Documents with several provisions | 140 |
| Judgment–provision edges | 765 from filenames, 586 from folders, 46 from references embedded in filenames |
| Judgment–subject edges | 4,587 |
| Judgment–chapter edges | 628 |
| Subject–provision edges | 174 |
| Provision–chapter edges | 686 (from chapter ranges) |
| Unresolved provision edges | 48: 41 from folders, 7 embedded in filenames; kept with their raw number and candidates |

**Comparison with taxonomy-v2 on the same files:**
- 115 provisions were added.
- 17 v2 provisions were replaced by the correct value, all of them corrections: 13A, 15A, 16A, 16C, 166 and 39(a) where v2 had truncated values, and the bare-AFT year.
- No v2 association was lost.

## 4. Duplicate and rendition reconciliation (union of classifications)

**How copies are grouped.**
- Copies are grouped by binary identity, and by the C16 normalised-text or content identity.
- Each group carries the union of every member's subject, chapter and provision associations. A judgment filed under several rules keeps every association. For example, one 1987 Punjab and Haryana High Court judgment is filed under rules 70, 71 and 72 and keeps all three.
- Result: 287 groups covering 677 copies. Group sizes are 209 pairs, 63 of 3, 11 of 4, 2 of 5, 1 of 7 and 1 of 9.
- Recovered associations, meaning associations a copy lacked on its own path: 2,011 in total. That is 1,830 subject, 123 provision and 58 chapter associations.

**Guard against false merges.**
- The C16 text identity is degenerate for empty or image-only text. One content hash is shared by 46 different judgments.
- A text identity that would join copies naming different parties or citations is therefore not used: 123 hashes, touching 406 copies.
- Those copies still group by binary identity, and their associations are kept on their own paths.

## 5. Classifications requiring review (FOLDER_REVIEW_QUEUE.json)

158 folder entries are listed with their basis and flags. The main groups:
- **23 section folders with no determinable instrument.** These are flat folders directly under "JUDGMENTS wrt HR", such as Sec 154, 156, 157, 161, 313, 438, sec 2(q) and 8 (e). They could belong to the CrPC, IPC, Evidence Act or RTI Act. Each is kept unresolved with its raw number.
- **119 inferred instruments** (context or sibling). Each needs confirmation that the curator's placement means that instrument. Examples: Discipline/SECTION n read as Army Act sections; "Rule 22" under Discipline read as Army Rules.
- **2 chapter folders that name the Army Rules inside the "Army Act" folder.** These are "Army Act/Chapter 3 - (AR 11-18)" and "Army Act/Chapter 5 - (AR 22-176)". The original placement is preserved and the proposed instrument (AR-1954) is recorded separately with the flag `CHAPTER_INSTRUMENT_DIFFERS_FROM_PARENT_FOLDER`.
- **16 filename provisions outside the stated range** of the chapter folder holding them. They are recorded as `provision_outside_folder_chapter_range` edges.
- **List separators.** Underscore separators read as lists, never ranges: `Sec 403 _ 405 ipc` gives 403 and 405, and `Art 32_226` gives Articles 32 and 226. Small numeric ranges are expanded with the raw range kept (`Sec 85-86` gives 85 and 86). Large ranges such as chapter spans are never expanded into associations.
- **Abbreviation and spelling lexicon.** Each entry records the original label, a *proposed* reading and alternatives: SCM, DSR, AL CL, HR (Human Rights or Human Resources), RED INK ENTRIES, Dolli Incapax, culapable, charachter, Pwrs and evid.

## 6. Compatibility with GraphRAG, statutory navigation and hybrid retrieval

**Node identifiers** follow the existing conventions, so these edges can be loaded beside the contract 2.1 exchange without remapping:
- `INST:<code>`;
- `CHAP:<code>:ch.<n>`;
- `PROV:<code>:<s|r|art>.<n>` (the same form as taxonomy-v2 and the contract adapters);
- `SUBJ:local:<slugs joined by __>` (the contract's `local_subject_id`).

**Edges** are typed (`classified_under_subject`, `classified_under_chapter`, `associated_with_provision`, `subject_concerns_provision`, `provision_within_chapter`) and carry basis, verbatim label, path and instrument basis. Retrieval can use them as filters or boosts. Review can promote individual edges through the existing relationship review flow; nothing here is self-promoting.

## 7. Custody and reproducibility

**Custody.**
- Committed: code, tests, aggregate counts and folder labels only.
- Not committed: filenames, party names and document paths. Per-document records stay in `<DATA>/v3-exec/nomenclature/`.

**Reproducibility.**
- Rebuild with `build_nomenclature.py --check`.
- Regression tests: `test_nomenclature.py`, 28 tests. They reproduce real filename and folder shapes from the collection, use only reported public judgments, and replace personal identifiers.

**Not done here.**
- No contract-2.1 relationship records were emitted, so there is no exchange write.
- The local collection's admission remains under the C16/MKR-2 rules (P4).
- No inferred instrument has been confirmed by legal review.
