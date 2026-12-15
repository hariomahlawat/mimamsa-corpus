# Directive for Opus: incorporating the Manual of Military Law

**From:** Fable (research). **To:** Opus (engineering). **Status:** research directive. It becomes work only when the owner schedules it. It grants no approval to write to the corpus, publish manual text, promote anything in AUTH-LEDGER or merge to `main`.

> **Update, 7 December 2026.** The single ordered work list is now `../ROADMAP/CONSOLIDATED_ENGINEERING_ROADMAP_FOR_OPUS.md`; section 11 below is superseded by it. Owner direction: locator-only publication provisionally, designed so that authorised full-text search, display and local model use can be switched on per work and per role without a rebuild. Corrections: (1) the Army Rules are held as an unsplit India Code document that also prints notes; split from it, keeping notes in a separate field; (2) currency states in section 6 are replaced by the evidence axes in `MANUAL_KNOWLEDGE_MODEL.md` section 5, and a missing record must display as "not verifiable", never "no issue"; (3) the manual is also an extraction source for knowledge candidates under the checks in that document; rule 2 below is unchanged.

Read first: `MANUAL_INCORPORATION_STRATEGY.md` (this folder), `docs/legal-audit/MML_SOURCE_PRIORITY.md`, `docs/legal-audit/MML_REPRODUCIBILITY.md`, `legal_knowledge/audit_work/WS-C-MML/`, `../D_graph/` and `../J_instructions/ENGINEERING_INSTRUCTIONS_FOR_CLAUDE.md`.

## 0. Rules that override everything below

1. **No manual wording in Git, logs, diagnostics, test fixtures, model prompts sent off the machine, or release artefacts.** Commit only hashes, locators, counts, states, headings of 60 characters or fewer, and tool versions. Extracted text lives in a private store outside every repository.
2. **The manual is never the source of the law.** Statute and rule text come from the held statute records. A manual unit can never satisfy a requirement for legal authority, never create a mandatory checklist item, and never reach AUTH-LEDGER.
3. **All eight files stay `UNVERIFIED_MANUAL` / `USER_SUPPLIED`, edition authentication `NONE`.** No code path may raise these. Only a recorded owner or Legal Reviewer act can.
4. **Fixed determinations are data, not to be recomputed:** Rule 23(3) CONFLICTING; Rule 193 = C-08 OPEN; Rule 194 = C-09 PROPOSAL.
5. **No edge is created by a model.** Edges come from deterministic parsing of pointers the manual itself prints, or from the committed indices. Model output may propose note functions only, marked `llm_proposed`.
6. **Default publication mode is locator only.** Text display is a separate switch that only the owner's recorded access decision can turn on.
7. **No "current" state exists.** Do not add one.
8. Do not send manual text to any hosted model or external service. Local models only, on the offline machine or the build machine.

## 1. Admission

| Step | Requirement |
| --- | --- |
| A1 | Read the eight originals at a pinned dataset commit; verify SHA-256 against `MML_Originals_Manifest.csv`. Stop on any mismatch |
| A2 | Create one `manual_rendition` row per file: sha256, filename, bytes, format, page count or line count, work, access marking (`NOT_YET_ASSESSED`), source class, edition authentication (`NONE`) |
| A3 | Extract text with the pinned toolchain in `MML_REPRODUCIBILITY.md` so `Lnnnnn` locators match the committed indices. Record tool versions and the derived-file hash. Derived text goes to the private store |
| A4 | Admission is an Admin action in the app's ingestion path (CORPUS_INGESTION), staged and invisible to Users |
| A5 | Admission is blocked from publication of text until three recorded owner decisions exist: access marking, redistribution, and whether the manuals join the restricted-material register |
| A6 | The existing base64 transfer copy in repository history is untouched; do not add another copy anywhere |

Admission into the central dataset beyond what is already preserved is a corpus write. It needs the governance route in ADR-0004 and is **not** authorised by this directive. Build against the local private store first.

## 2. Parsing and indexing

Start from the committed indices, not from fresh pattern detection (my detector found 340 of 410 provisions).

| Stage | Input | Output | Check |
| --- | --- | --- | --- |
| P1 Provision anchors | `provision_index.csv` (410) | start and end locators per provision per rendition | every index row resolves to a heading in the derived text |
| P2 Notes | text between anchors in the annotated volume | one unit per numbered note, with sequence check (1, 2, 3 … no gap) | gaps and restarts logged for review, not guessed |
| P3 Part I paragraphs | `mml1_para_index.csv` (352) | one unit per paragraph, with chapter, sub-heading, side-heading | paragraph numbers monotonic within a chapter |
| P4 Pointers | each unit | typed pointers: Army Act section, Army Rule, Regulations paragraph, form number, appendix, note-to-note, legacy code section | pointer target exists, or is recorded unresolved |
| P5 Amendment footnotes | annotated volume | footnote units linked to their provision | compared with held section amendment history; differences logged |
| P6 Appendices | PDF pp. 232 to 327 | one unit per form or specimen; fields list only | page range recorded |
| P7 General index | PDF pp. 329 to 339 | term → provision or page | terms become search synonyms |
| P8 Volume 3 | both renditions | instrument and provision anchors only, first pass | every unit flagged by gate 4 where it reproduces a replaced code |
| P9 Rendition alignment | units across files | same work unit linked across renditions; wording difference flag | no silent merge; `doc_pdf_fidelity_register.csv` findings attached |

Prefer `MML 2.pdf` as the display rendition for the Act and Rules. Use the transcriptions for comparison.

Search indexing: a separate manual index (lexical and, if used, local embeddings), built from the private store, shipped only in the offline package, never mixed into the statute or judgment index. Query results carry the authority class in the result row.

## 3. Metadata

```
manual_work        (work_id, title_as_shown, part, note)                         -- 4 works
manual_rendition   (rendition_id, work_id, sha256, filename, format, pages, lines,
                    access_marking, source_class, edition_auth, toolchain, derived_sha256)
manual_unit        (unit_id, work_id, unit_type, chapter, sub_heading, para_no,
                    provision_key, note_no, appendix, heading_60, functions[], function_basis)
manual_occurrence  (unit_id, rendition_id, pdf_page, printed_page, line_from, line_to,
                    text_sha256, image_checked, image_check_ref)
manual_pointer     (unit_id, pointer_type, target_key, target_resolved, raw_ref_60)
manual_state       (unit_id, edition_auth, fidelity, currency, legal_review,
                    publication, dependency_freshness, evidence_ref, set_at, set_by)
manual_issue_link  (unit_id, register, row_id, priority)        -- PC-, PG-, FID-, FIXED-, C-
responsibility     (resp_id, stage, actor, modality, modality_basis, legal_basis[],
                    manual_units[], time_limit, form_unit, state_ref)
stage              (stage_id, title, order, source: MANUAL_PART_I | CURATED_MODULE | BOTH)
```

Constraints to enforce in the database, not only in code:

- `responsibility.modality = 'MUST'` requires `modality_basis IN ('STATUTE','RULE')` and a non-empty `legal_basis` that resolves to held statute records.
- `manual_state.currency` has no value meaning current.
- `manual_state` is append-only; a change is a new row.
- `manual_occurrence.text_sha256` lets the app prove the shown text is the admitted text without storing text in Git.
- Authority class is derived from `unit_type` and cannot be edited.

Unit identifiers follow section 4.1 of the strategy.

## 4. Provenance

Every unit shown or used must trace: unit → occurrence → rendition sha256 → original file at a pinned dataset commit, plus toolchain and derived-file hash. Every state must trace to its evidence row. Every link to a curated record, taxonomy node or judgment must name the shared provision that produced it and the index it came from. Build outputs carry a manifest with input hashes so the whole manual layer can be rebuilt and compared.

## 5. Authority classification and where the manual sits in the graph

Add the manual as a **commentary layer** beside the navigation layer of `../D_graph/`:

| Layer | Holds | Manual's place |
| --- | --- | --- |
| L0 Source | files, renditions | renditions |
| L1 Navigation | taxonomy, stages, index terms | stages from Part I; index terms; pointers |
| **L1c Commentary** | manual units and their states | all manual units |
| L2 Evidence | spans, propositions, treatments from judgments and statute | none |
| L3 Authority | legally reviewed | none |

Rules: no edge from L1c may be typed as a legal finding; no query that answers "what is the law" may read L1c for its conclusion; L1c may be displayed beside an L2 or statute answer with its class label. A test must prove there is no path from a manual unit to L3.

## 6. Currency gates

Implement the seven gates in section 6 of the strategy as pure functions over committed registers and held section records. Gates 1, 2 and 7 exist in `build_manual_demos.py` and are the reference behaviour. A P1 issue blocks display of the unit as usable guidance in every publication mode. Gate 3 needs the Army Rules amendment chain, and gate 5 needs a Regulations edition concordance: until those exist the gates return their "unresolved" state, never a pass.

## 7. Integration

- **Curated records:** join on provision key, then stage. Produce a comparison row where a record and a note on the same provision differ on a number, period or authority. Neither side is changed.
- **Taxonomy:** join on provision node. Edges remain `is_finding: false`.
- **Judgments:** attach by provision through resolved citation mentions; show as candidates with the passage. The manual supplies none.
- **Army Rules:** rule-level statute records do not exist in the dataset. This is the first dependency: without them every rule's law text would come from the manual, which rule 2 forbids. Split the Army Rules from an official source before the manual layer goes beyond locator mode for any rule.

## 8. Commander-facing behaviour

- Entry by task (stages), by law (contents), by word (index).
- A stage page shows, in fixed order: provisions with version on the date; manual units with class and state; curated checklist; candidate judgments; recorded issues; what the manual does not cover.
- Citation string as in section 4.4 of the strategy, always ending "Edition not authenticated" until that changes.
- A blocked unit shows the block and its reason. It never falls back to showing the text.
- No aggregate score, no "verified" badge.

## 9. Offline deployment

| Requirement | Detail |
| --- | --- |
| Packaging | The manual layer is a separate, optional component of the snapshot with its own `SHA256SUMS`, so a snapshot can ship with locators only |
| Text store | Encrypted at rest on the offline machine; text served only through the app's access check; never written to shared diagnostics or caches |
| Models | Local only. Manual text in a model context is isolated per session and treated as untrusted content (prompt-injection isolation) |
| No network | The layer makes no outbound call. Test with the network disabled |
| Rebuild | Deterministic: same inputs and toolchain give byte-identical metadata |
| Refresh | A new rendition or a changed register produces a change list; affected units go stale until rechecked |
| Withdrawal | Admin can withdraw the whole manual layer in one action; search, stage pages and exports must then show no manual text and no dangling links |
| Backup | Metadata with the application database; text store separately, under the same custody as the originals |

## 10. Acceptance tests

| # | Test |
| --- | --- |
| M1 | 8 of 8 rendition hashes match the manifest |
| M2 | All 410 provision index rows and 352 paragraph index rows resolve to units |
| M3 | Note numbering per provision is sequential, or the gap is logged |
| M4 | Repository scan: no manual text beyond 60-character headings in any tracked file, fixture or log |
| M5 | No path from any manual unit to L3; no manual unit can satisfy a legal-authority requirement |
| M6 | A `MUST` responsibility with a manual-only basis is rejected by the database |
| M7 | Omitted sections 75, 76 and rules 172 to 176 gate as historical |
| M8 | Rule 23(3), Rule 193 and Rule 194 carry their fixed determinations and block |
| M9 | The twelve demonstration questions reproduce the committed state counts (41, 14, 4, 2) |
| M10 | Locator mode shows no wording; text mode cannot be enabled without the recorded owner decision |
| M11 | User role cannot see staged manual material; cross-session access to manual text contexts fails |
| M12 | Withdrawal leaves no manual text reachable |
| M13 | Rebuild is byte-identical; network-disabled run passes |
| M14 | Every displayed citation resolves to a rendition hash and locator that contains the unit |
| M15 | Rendition differences on the fidelity register are shown, never merged |

## 11. Order of work

1. Army Rules rule-level statute records (dependency; needs owner approval for the source download).
2. Admission to the private store, P1 to P4, metadata, gates 1 and 2, locator-mode stage pages for Part I Chapter III. Tests M1 to M10.
3. P5 to P9, gates 3 to 7, integration joins, comparison rows.
4. Responsibility records for Chapter III and IV stages, for Legal Reviewer attention.
5. Text modes, only after the owner's access decisions.

## 12. Decisions needed from the owner before step 5

1. Access marking of the eight files, and what the word "CONFIDENTIAL" inside one file refers to.
2. Whether manual text may be shown to all app users, to Admin only, or not at all.
3. Whether the manuals go on the restricted-material register.
4. Covers or a custodian's confirmation of edition (OQ-C-01 to 04).
5. Which edition of the Regulations for the Army the manual's paragraph numbers refer to.
6. Appointment of the Legal Reviewer, without whom no unit leaves `legal_review: NONE`.
