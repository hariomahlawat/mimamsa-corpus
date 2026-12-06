# Knowledge graph and taxonomy integration design

**Status:** research proposal for review. Not an implementation or legal-review approval. No AUTH-LEDGER effect.

**Inputs read:** the recovered taxonomy outputs under `<DATA>/v3-exec/nomenclature/` (local, read-only, aggregates only reported here); the nomenclature report on `claude/v3-streamA-exec`; the pilot in `../B_pilot/`.

## 1. What the curated taxonomy actually contains

Counted from the local files on 6 December 2026.

| Item | Count |
| --- | --- |
| Files classified | 1,965 (1,821 fully parsed, 9 partly, 135 unresolved) |
| Nodes | 617: 369 subject folders, 221 provisions, 19 chapters, 8 instruments |
| Edges | 7,536, every one marked `is_finding: false`, `has_legal_effect: false`, `verification: CANDIDATE` |
| Files with at least one provision edge | 1,234 |
| Duplicate-rendition groups | 287 |

Instruments with a node: Army Act 1950, Army Rules 1954, Constitution, CrPC 1973, Evidence Act 1872, IPC 1860, Navy Act 1957, RTI Act 2005.

| Edge kind | Count | How it was derived |
| --- | --- | --- |
| `classified_under_subject` | 4,587 | Folder path |
| `associated_with_provision` | 1,445 | 765 from an explicit abbreviation in the filename; 22 from a reference embedded in the filename with a stated or unknown instrument; the remaining 658 inferred from folder context |
| `provision_within_chapter` | 686 | Folder range |
| `classified_under_chapter` | 628 | Folder path |
| `subject_concerns_provision` | 174 | Folder label |
| `provision_outside_folder_chapter_range` | 16 | Inconsistency flag |

### Three findings that shape the design

1. **It is a provision index, not an issue index.** The most-linked provisions are Evidence Act sections 24 and 27, Army Act sections 71, 19 and 69, Army Rules 13 and 37. It reflects how a practitioner files cases for trial and disciplinary work.
2. **Whole areas are absent.** There is no node for the Armed Forces Tribunal Act 2007, the Air Force Act 1950, the pension and entitlement rules, or the 2023 criminal laws. Of the pilot family, Shri Kant Sharma, Balkrishna Ram and Rojer Mathew do not appear by name at all. A search for subjects about the Tribunal or writ jurisdiction finds one folder on Articles 32 and 226 with seven files.
3. **Less than half the provision edges rest on an explicit filename label.** The rest are inferred from where a file sits. The two groups should not be weighted alike.

**Consequence.** The taxonomy is a valuable second route to judgments on Army Act and evidence provisions. It cannot be the main route, and for jurisdiction, pension and Tribunal questions it is close to silent. Retrieval must work without it.

### Edge support test (preliminary)

`edge_support_test.py` asks a narrow question: where a curated edge links a judgment to a provision, does the judgment text name that provision? Result and limits are in `EDGE_SUPPORT_RESULTS.md`.

## 2. Four layers, kept physically apart

The risk the owner named is that a filing habit gets read as a legal finding. The design prevents that by structure, not by labels alone.

| Layer | Holds | Source | May support a statement of law? |
| --- | --- | --- | --- |
| **L0 Source** | Documents, sections, section versions, citation mentions | Deterministic extraction | No. It says what a text contains |
| **L1 Navigation** | Curated taxonomy nodes and edges | The owner's collection | **Never** |
| **L2 Evidence** | Spans with roles, propositions, treatments, the knowledge log | AI-assisted extraction, deterministic checks, review | Only as a labelled research candidate, with its span shown |
| **L3 Authority** | Approved entries | AUTH-LEDGER | Yes. Empty at v0 |

Each layer has its own tables. No foreign key runs from L3 or from an answer's assertion to L1. That is the guard: a navigation edge cannot be cited as support because the schema has nowhere to put the citation.

### Data structures (PostgreSQL)

```sql
-- L1: navigation. Loaded from the signed taxonomy release. Read-only in the app.
create table nav_node (
  node_id      text primary key,            -- INST:AA-1950, PROV:AA-1950:s.69, SUBJ:local:...
  kind         text not null check (kind in ('statutory_instrument','chapter','provision','subject_folder')),
  label        text not null,
  resolves_to  text null,                   -- L0 section id, e.g. act-army-1950#s69; null if unresolved
  release_id   text not null
);
create table nav_edge (
  edge_id      text primary key,
  source_ref   text not null,               -- content hash of the curated copy, or a nav_node id
  doc_id       text null,                   -- L0 document, where reconciliation matched one
  target       text not null references nav_node,
  edge_kind    text not null,
  basis        text not null,               -- FILENAME_PATTERN, FOLDER_PATH, ...
  instrument_basis text null,               -- EXPLICIT_ABBREVIATION, ANCESTOR_CONTEXT_INFERRED, ...
  strength     smallint not null check (strength in (1,2,3)),  -- 3 explicit filename, 2 explicit folder label, 1 inferred
  is_finding       boolean not null default false check (is_finding = false),
  has_legal_effect boolean not null default false check (has_legal_effect = false),
  release_id   text not null
);

-- L0: citation mentions, extracted.
create table citation_mention (
  mention_id   bigserial primary key,
  citing_doc   text not null, page int, char_start int, char_end int,
  raw          text not null,
  kind         text not null check (kind in ('statute','case')),
  resolved_to  text null,                   -- doc_id or section id
  resolution   text not null check (resolution in ('EXACT_IDENTIFIER','NAME_AND_DATE','AMBIGUOUS','UNRESOLVED'))
);

-- L2: evidence. Shapes as in B_pilot/evidence.
create table evidence_span (
  span_id text primary key, doc_id text not null, text_sha256 char(64) not null,
  page int, line_start int, line_end int, char_start int not null, char_end int not null,
  quote text not null, quote_sha256 char(64) not null,
  role text not null,                       -- COURT_REASONING, PARTY_SUBMISSION, EDITORIAL_HEADNOTE, ...
  role_basis text not null                  -- DETERMINISTIC_HEADING, AI_PROPOSED, REVIEWED
);
create table proposition (
  prop_id text primary key, source_doc text not null, kind text not null,
  sub_issue text not null, statement text not null, polarity text not null,
  review_state text not null check (review_state in ('AI_CANDIDATE','CHECKED_DETERMINISTIC','INDEPENDENT_AI_REVIEWED','LEGAL_REVIEWED'))
);
create table proposition_support (prop_id text references proposition, span_id text references evidence_span, primary key (prop_id, span_id));
create table treatment (
  treatment_id text primary key, by_prop text references proposition, target_prop text references proposition,
  type text not null, effective date not null, review_state text not null
);
create table knowledge_log (                 -- append-only: no update or delete grant
  seq bigserial primary key, recorded_at timestamptz not null default now(),
  actor text not null, op text not null check (op in ('INGEST','CORRECT','WITHDRAW')),
  payload jsonb not null
);
```

A trigger rejects a `proposition` whose `kind` is a court kind unless every supporting span has a court role. This is the pilot's `ROLE_KIND_MISMATCH` check moved into the database.

## 3. How retrieval uses the graph

The research survey found little evidence that a graph built by a language model improves legal retrieval, and solid evidence for lexical plus dense search fused. So the graph here is curated and extracted, and it is used for two limited jobs.

**Job 1: candidate expansion.** After lexical search returns its list:

- if the query names or resolves to a provision, add documents with an L1 edge to that provision, and documents with an L0 citation mention of it;
- for each of the top results, add documents that cite it and that it cites (one hop only).

**Job 2: fusion with a capped contribution.** Each route yields a ranked list. Combine by reciprocal rank fusion. The L1 list enters with weight proportional to edge `strength`, and its total contribution is capped so that a navigation edge alone cannot put a document in the top five. It can lift a document that the text search also found.

**Not done:** community summaries, model-written node descriptions, embedding of graph neighbourhoods, multi-hop traversal. Each adds unverifiable text or unbounded recall with no measured gain. Any of them can be trialled later against the retrieval evaluation in `../A2_retrieval/`.

### Interface

```
GET /search?q=...&as_of=YYYY-MM-DD&routes=lexical,citation,navigation

result item:
{ "doc_id": "...", "score": 0.0312,
  "routes": [
    {"route": "lexical",    "rank": 4},
    {"route": "navigation", "rank": 2, "edge_id": "E-...", "target": "PROV:AA-1950:s.69",
     "strength": 3, "label": "Filed under this provision in the curated collection. Not a finding." },
    {"route": "citation",   "rank": 7, "mention_id": 88121, "resolution": "EXACT_IDENTIFIER"} ] }
```

Every result states why it was returned. The navigation label text is fixed in code and cannot be switched off.

```
GET /provision/{section_id}/judgments?as_of=...
  -> three separately headed lists:
     "Cites this provision (extracted from the text)"
     "Filed under this provision (curated collection)"
     "Research propositions about this provision (not validated)"   -- L2, each with its span
```

The three lists are never merged into one "judgments on section 69" list.

## 4. Worked examples

**Army Act section 69.** The query resolves to `act-army-1950#s69`. L1 offers 28 curated files; L0 offers every held judgment whose text cites the section; lexical search offers its own list. The fused result explains each route. The section page also shows the date warning from the A1 work: since 1 July 2024 "civil offence" points to a different penal code, and the section's footnotes do not say so.

**Writ jurisdiction over Tribunal orders (the pilot issue).** L1 contributes almost nothing. Lexical search and the citation route find Parashotam Dass, and one hop along citations finds Shri Kant Sharma and Balkrishna Ram. The L2 treatment edge from Parashotam Dass to Shri Kant Sharma then drives the warning shown on Shri Kant Sharma: "held not to lay down the correct law by a larger bench on 21 March 2023 (research candidate)". This is the case that shows the system must not depend on the taxonomy.

**A curated edge that is wrong or stale.** A file sits in a folder for section 63 but its text never mentions it. The edge keeps `strength` 1, the edge support test records "not mentioned", and the search still works because the edge can only lift, never place.

## 5. Acceptance tests

| # | Test | Pass condition |
| --- | --- | --- |
| G1 | Insert a `nav_edge` with `is_finding = true` | Rejected by the database |
| G2 | Insert a court-kind proposition supported only by a headnote span | Rejected |
| G3 | Search with `routes=navigation` only | No result carries an assertion; every result carries the fixed label |
| G4 | Remove the taxonomy release entirely and rerun the retrieval evaluation | Recall at 20 on the non-taxonomy query set does not fall; the system still answers |
| G5 | Compare retrieval evaluation with and without the navigation route | Reported per query class. The route ships only where it helps and does no harm elsewhere |
| G6 | A document reachable only through an inferred (`strength` 1) edge | Never in the top five |
| G7 | Provision page | Three lists, separately headed; counts match the three tables |
| G8 | Update or delete a `knowledge_log` row as the application role | Permission denied |
| G9 | Replay: rebuild L2 state from the log at an earlier `known_as_of` | Answer hashes match those recorded at that time |
| G10 | Every `nav_edge.doc_id` that is not null | Resolves to an L0 document whose content hash matches the reconciliation record |
| G11 | Export or report generated from search results | Navigation-route results carry the label in the export |
| G12 | Load a taxonomy release whose `SHA256SUMS` does not verify | Load refused |

G4 and G5 are the tests that decide whether the taxonomy route earns its place. They need the retrieval evaluation set and should be run before any work on graph features beyond this document.

## 6. What this design does not do

- It does not turn subject folders into a legal ontology. The 369 subject labels are the curator's words and stay that way. A controlled topic list can be built later and mapped to them; that mapping would be another candidate layer.
- It does not resolve the 135 unresolved files or the 48 provision edges with no target. They stay out of L1 until resolved.
- It does not make L2 authoritative. Promotion to L3 goes only through the existing legal validation framework.
