# Manual of Military Law: incorporation strategy

**Status:** research proposal for the owner. Not an implementation approval, not legal validation. All eight files remain `UNVERIFIED_MANUAL`; no edition is authenticated. AUTH-LEDGER stays at v0. No corpus write was made. **No manual wording is in this document or anywhere in this folder**: only locators, headings already committed by earlier work, counts and states.

> **Refined on 7 December 2026 after the owner's review.** Read with:
> - `MANUAL_KNOWLEDGE_MODEL.md`: the manual as a source of checked knowledge candidates, not only a commentary layer; replaces the currency states of section 6 with separate evidence axes; adds the duty-basis table.
> - `ACCESS_MARKING_EVIDENCE.md`: the "CONFIDENTIAL" word noted in section 11 is the heading of a specimen form, not a classification marking.
> - `retrieval/RETRIEVAL_FINDINGS.md`: measured provision discovery and record selection; replaces the architectural preferences of section 9.
> - `pilot_arrest_custody/`: a complete knowledge pilot on one stage.
> - **Correction.** Where this document says no Army Rule text is held: the Army Rules are held as one unsplit India Code document, which also prints most of the notes on the Rules. What is missing is rule-level records.

**What I did.** Fetched the eight originals read-only at the pinned dataset commit, checked each hash against the manifest (8 of 8), extracted text to a private folder outside the repository, read representative chapters and annotated pages myself, profiled structure, and measured overlap with the 658 curated records and the recovered taxonomy.

**What I did not repeat.** Edition evidence, the provision index (410 rows), the Part I paragraph index (352), the provision crosswalk (858), the 20 procedural contradictions, the 17 gap rows and the 14 fidelity findings from `WS-C-MML` are taken as given and built on.

## 1. What the eight files are

Four works in eight files.

| Work | Files | Size | Content |
| --- | --- | --- | --- |
| **Part I: commentary** | `MML 1.doc` | 52,000 words; 8 chapters; 352 indexed paragraphs | Narrative explanation written for officers |
| **Annotated Act and Rules, later typesetting** | `MML 2.pdf` | 188,000 words; 339 pages | Army Act and Army Rules with numbered notes, appendices of forms, general index |
| **Annotated Act and Rules, earlier transcription** | two Army Act files, two Army Rules files | 79,000 and about 102,000 words | Retyped from a 1980s printing; some 1992 and 1993 changes noted, some not |
| **Volume 3: other instruments** | DOC and PDF | 207,000 words | Other Acts and extracts: special powers, criminal codes, evidence, official secrets and others |

Word counts within each DOC and PDF pair agree to within two per cent, consistent with the earlier finding that the PDFs are exports of the transcriptions. Earlier work found these pairs are **not** word-for-word reliable (a missing "not" in section 41(2), for one).

## 2. The manual's own knowledge structure

This is the part earlier work did not characterise.

### Part I is a process narrative

| Chapter | Subject | Indexed paragraphs |
| --- | --- | --- |
| I | Origin and extent of military law | history |
| II | Outline of the Army Act | 13 detected |
| III | Arrest; investigation of charges; summary powers of a commanding officer | 25 |
| IV | Courts-martial, in 18 stages from convening to suspension of sentence | 81 detected |
| V | Evidence, in 18 topics | 104 detected |
| VI | Civil offences | 29 detected |
| VII | Duties in aid of the civil power | 17 detected |
| VIII | Service privileges | short |

Each paragraph has a number, usually a side-heading, a few sentences of explanation, and bracketed pointers to Army Act sections, Army Rules and paragraphs of the Regulations for the Army. Chapter III reads in the order a commanding officer meets the problem: who may arrest, what kind of arrest, the 48-hour duty, hearing the charge, the summary of evidence, remand, summary powers, review, pay consequences.

### The annotated volume is a provision-by-provision note system

Measured on `MML 2.pdf` (`profile_manual_structure.py`; layout detection, so these are lower bounds):

| Measure | Army Act | Army Rules |
| --- | --- | --- |
| Provision headings detected | 175 | 165 |
| Provisions carrying numbered notes | 133 | 98 |
| Numbered notes | 778 | 507 |
| Most notes on one provision | 25 | 16 |
| Note-to-note cross-references ("see note n to section x") | 55 | 17 |
| Provisions whose notes point to the Regulations for the Army | 25 | 6 |
| Provisions whose notes discuss proof | 21 | 24 |
| Provisions whose notes discuss framing the charge | 20 | 17 |

The detector found 340 of the 410 provisions earlier work indexed. It misses bracketed and deeply indented headings (the court of inquiry rules among them), so a production parser must start from the committed provision index, not from my pattern.

The most heavily annotated provisions are the ones a unit meets most: offences in respect of property, pay deductions, definitions, punishments, mutiny, desertion, conduct unbecoming, absence without leave, striking or disobeying a superior, and, in the Rules, remand, the charge-sheet, defence preparation, discharge, tentative charges and the summary of evidence.

Then come Appendices I to V (PDF pp. 232 to 327): specimen charges, the court-martial application, proceedings forms for each kind of court-martial, the delay report, warrants and other forms; and a general index (pp. 329 to 339).

### Three structural facts that decide the design

1. **The manual cites almost no case law.** Across all eight files the usual citation patterns find two lines. Its notes rest on the Act, the Rules, the Regulations and the custom of the service. **Judgments cannot be reached through the manual; they must be attached to it from outside, by provision.**
2. **It predates much of the present law.** Part I's latest internal year is 1976. It describes field punishment, the abstract of evidence and the old Rule 25, all gone since 1992 and 1993. Nothing in it knows of the Armed Forces Tribunal (2007) or the 2023 criminal laws. Volume 3 reproduces the three codes replaced on 1 July 2024.
3. **It hands off to the Regulations for the Army for administration.** On courts of inquiry the annotated volume has three short notes and a pointer to the Regulations. Arrest, minor punishment scales and review of summary awards are likewise referred there. Which edition of the Regulations its paragraph numbers belong to is not established.

## 3. Can the manual's structure be the foundation?

**Yes for the disciplinary spine. No as the whole frame. Never as the source of the law itself.**

Measured (`overlap_manual_kb_taxonomy.py`; aggregates in `MANUAL_KB_TAXONOMY_OVERLAP.json`):

| Question | Result |
| --- | --- |
| Curated records with an Army Act or Rules pinpoint | 282 of 658 |
| Of those, records reaching a manual note through a shared provision | 209 |
| Of those, records reaching a Part I paragraph | 237 |
| Curated records with no Army Act or Rules pinpoint at all | 376 |
| Taxonomy files on Army Act or Rules provisions | 833 |
| Of those, on provisions that carry manual notes | 596 |
| Provisions with manual notes that neither the records nor the taxonomy touch | 55 |

How the curated modules line up with Part I, by shared provisions:

| Curated module | Records | Strongest Part I chapter |
| --- | --- | --- |
| M03 Hearing of charge and evidence | 55 | III Arrest and investigation |
| M05 Courts-martial | 78 | IV Courts-martial |
| M09 Civil offences and jurisdiction | 93 | VI Civil offences, with II and IV |
| M06/M07 Administrative action | 63 | II Outline only: thin |
| M04 Courts of inquiry | 52 | Weak: the manual defers to the Regulations |
| M13 Evidence, including post-2024 | 96 | V Evidence, weakly: the law changed |
| M08 Pension | 96 | None |
| M10 Tribunal and remedies | 88 | None |
| M11, M12 Case-law method, record bundles | 32 | None or incidental |

**Reading.** For hearing of charge, summary powers, courts-martial and civil offences, the manual's order of topics matches how the curated records are already organised and how a commander meets the problem. For administrative action, courts of inquiry, pension, the Tribunal and the new criminal laws, it offers little or nothing, and more than half the curated records have no anchor in it.

**Recommended architecture: a commander spine with the manual as its first and best-developed limb.**

```
Commander situation  (ordinary English; the entry point)
      │
Procedure stage      (arrest → hearing → summary of evidence → disposal → trial → post-trial;
      │               inquiry; administrative action; civil offence; aid to civil power; …)
      │   Stages for discipline are taken from Part I Chapters III, IV, VI, VII.
      │   Stages the manual lacks are taken from the curated modules (M04, M06/07, M08, M10).
      ▼
Provision            (Army Act section / Army Rule / other instrument, with version on the date)
      ├── Statute record            the law          (held corpus; governs)
      ├── Manual units              explanation      (Part I paragraphs, notes, forms: commentary)
      ├── Curated records           how-to           (checklists, workflows, scenarios: review pending)
      ├── Judgments                 qualification    (citation mentions; taxonomy; evidence layer)
      └── Recorded issues           currency         (contradictions, fidelity, omissions, conflicts)
```

The provision is the join. Everything else hangs on it and keeps its own authority class.

## 4. Extraction plan

### 4.1 Units

| Unit type | Source | Approx. count | Identifier |
| --- | --- | --- | --- |
| Part I paragraph | Part I | 352 | `mml:p1:ch3:para10` |
| Part I sub-heading group | Part I | about 60 | `mml:p1:ch4:sec-xiii` |
| Provision as reproduced | annotated volumes | 410 | `mml:aa:s39:text`, `mml:ar:r23:text` |
| Note | annotated volumes | at least 1,285 | `mml:aa:s39:n13` |
| Amendment footnote | annotated volumes | at least 80 lines | `mml:ar:r22:fn1` |
| Appendix form or specimen | annotated volume | about 45 | `mml:app3:p4:delay-report` |
| Specimen charge | Appendix II | to count | `mml:app2:charge:<n>` |
| General index entry | annotated volume | 11 pages | `mml:index:<term>` |
| Volume 3 instrument extract | Volume 3 | about 25 instruments | `mml:v3:<instrument>:<provision>` |

Each identifier names the **work unit**. Each unit then has one **occurrence per rendition** (file), because the files differ in wording. Nothing is merged silently.

### 4.2 What to capture inside a note or paragraph

A note is typed by function. One note can have several.

| Function | What it gives a commander |
| --- | --- |
| `DEFINITION` | Meaning of a term in the provision |
| `ELEMENTS` | What makes up the offence |
| `PROOF` | What must be proved and how (documents, witnesses, certificates) |
| `CHARGE_FRAMING` | Which section to charge under, what the particulars must state |
| `PROCEDURE_STEP` | Who does what, in what order |
| `AUTHORITY` | Who may act (rank, appointment) |
| `TIME_LIMIT` | A period or deadline |
| `PUNISHMENT_SCALE` | What may be awarded, and limits |
| `EXCEPTION` | When the rule does not apply |
| `ILLUSTRATION` | A worked example or specimen |
| `FORM_POINTER` | A numbered form or appendix |
| `REGULATION_POINTER` | A paragraph of the Regulations for the Army |
| `CROSS_REFERENCE` | Another note, section or rule |
| `CUSTOM_OF_SERVICE` | Practice not resting on a provision |
| `HISTORICAL` | Origin or earlier position |

Typing is by rule first (the patterns in my profiler are a start), model-proposed where rules fail, and marked as such.

### 4.3 Commander responsibility records

Derived from `PROCEDURE_STEP`, `AUTHORITY` and `TIME_LIMIT` material, one record per duty or power:

```json
{ "resp_id": "resp:arrest:delay-report",
  "stage": "ARREST_CUSTODY",
  "actor": "commanding officer",
  "modality": "MUST",                       // MUST | MUST_NOT | MAY | SHOULD (custom or advice)
  "trigger": "person detained beyond the period fixed",
  "action_summary": "<written by the project, not copied>",
  "time_limit": {"value": 48, "unit": "hours", "source_provision": "act-army-1950#s102"},
  "form": "mml:app3:p4:delay-report",
  "legal_basis": ["act-army-1950#s102", "rules-army-rules-1954#r27"],
  "manual_units": ["mml:p1:ch3:para10"],
  "modality_basis": "STATUTE",              // STATUTE | RULE | REGULATION | MANUAL_ADVICE | CUSTOM
  "state": { "fidelity": "...", "currency": "...", "legal_review": "NONE" } }
```

`modality_basis` matters most. "Must" from the Act and "should" from the manual's advice look alike in prose and are different in law. A `MUST` may only carry a statute or rule basis; a duty found only in commentary is `SHOULD` with basis `MANUAL_ADVICE`.

Earlier work already groups 198 curated records into 20 procedure steps (`procedure_crosswalk.csv`). Those 20 steps are the starting list of stages.

### 4.4 Citations

Every display of manual material cites the work unit and the exact rendition:

> Manual of Military Law, Part I, Chapter III, para 10. Source file `MML 1.doc` (sha256 3a2e3a4f…), line L00110. Edition not authenticated.

> Manual of Military Law, note 13 to Army Act section 39. Source file `MML 2.pdf` (sha256 db211918…), PDF page 28, printed page 28. Edition not authenticated.

Rules:

- PDF page and printed page are both recorded; they are separate fields.
- DOC files have no pages. The locator is the derived line of the reproducible extraction (`MML_REPRODUCIBILITY.md`), plus the embedded printed page where the transcription carries one.
- The volume label is given only as the file shows it. No volume or edition is asserted beyond that.
- Negations, numbers, dates and amendment footnotes need a page-image check before display, as policy already requires.

## 5. Authority classification

Four classes, never merged, each shown by name.

| Class | What it is | May support a statement of law? |
| --- | --- | --- |
| `MANUAL_REPRODUCED_LEGAL_TEXT` | The Act or Rule as printed in the manual | **No.** It points to the statute record. A difference between the two is a fidelity finding |
| `MANUAL_COMMENTARY` | Part I paragraphs and notes | **No.** It explains. It may be shown beside the law |
| `MANUAL_FORM_OR_SPECIMEN` | Appendix forms, specimen charges | Only so far as the form is itself part of the Rules' appendices, and then its authority is the Rule's |
| `CUSTOM_OF_SERVICE` | Practice the manual reports without a provision | **No.** Shown as practice |

And six independent states per unit, as the project's design rules require:

| State | Values |
| --- | --- |
| Edition authentication | `NONE` for all files today |
| Fidelity | `TEXT_LAYER_ONLY`, `IMAGE_CHECKED`, `RENDITIONS_DIFFER`, `DIFFERS_FROM_STATUTE_RECORD` |
| Currency | see section 6 |
| Legal review | `NONE` until a Legal Reviewer exists |
| Publication | whether the app may show text, locator only, or nothing |
| Dependency freshness | stale when a cited provision, regulation or code has changed since the check |

## 6. Finding obsolete guidance and judicial qualification

Seven deterministic gates. Each sets a currency state and records its evidence. The demonstrator runs gates 1, 2 and 7 already.

| # | Gate | Evidence used | State set |
| --- | --- | --- | --- |
| 1 | Cited provision omitted or repealed | Held section records | `PROVISION_OMITTED_MANUAL_HISTORICAL` |
| 2 | Recorded contradiction, fidelity or gap row on the provision | `WS-C-MML` registers; fixed determinations | `BLOCKED_RECORDED_P1_CONFLICT` or `QUALIFIED_RECORDED_ISSUE` |
| 3 | Cited rule amended after the unit's own date | Army Rules amendment chain | `PREDATES_AMENDMENT` |
| 4 | Unit cites the 1860, 1872 or 1973 codes | Pattern; commencement of the 2023 laws | `LEGACY_CODE_REFERENCE` with a dated dependency note |
| 5 | Unit cites a paragraph of the Regulations for the Army | Pattern; edition concordance (to be built) | `REGULATION_EDITION_UNRESOLVED` |
| 6 | Unit uses a term of an abolished institution | Lexicon: field punishment, abstract of evidence, and others from the registers | `OBSOLETE_TERM` |
| 7 | A held judgment bears on the provision | Golden register leads now; resolved citation mentions later; treatments from the evidence layer | `JUDICIAL_QUALIFICATION_CANDIDATE` |
| — | None fires | — | `UNVERIFIED_NO_RECORDED_ISSUE` |

**There is no state meaning "current".** The best a manual unit can reach without legal review is "no recorded issue".

Gate 7 is where the manual and the judgment corpus meet. Because the manual cites no cases, every judicial qualification arrives from outside: a judgment that names the provision, or a proposition in the evidence layer about it. For a commander the display is: the manual's explanation, then "later decisions bearing on this provision", each a research candidate with its passage quoted.

Gaps the gates cannot close: institutions the manual never mentions (the Tribunal; inter-services command; new evidence rules for electronic records); a note that is wrong without any amendment; policy letters and Army Orders, which are out of the corpus. These need a legal adviser reading by stage.

## 7. Integration with the 658 curated records

- **Join on provision**, then refine by stage. 209 records reach manual notes today with no new work.
- **Complementary roles.** The manual explains; the records instruct (56 checklists, 38 workflows, 93 scenarios, 15 drafting aids). On a stage page the manual unit sits above the checklist, each labelled.
- **The 376 records without a pinpoint** (pension, Tribunal, much administrative and evidence material) attach to stages the manual lacks. They show the spine cannot be the manual alone.
- **Use the manual to audit the records.** Where a record's instruction and a manual note on the same provision differ in a number, a time limit or an authority, raise a comparison row for review. Neither wins automatically.
- **Use the records to audit the manual.** The records were written recently and already carry flags on omitted provisions.
- Fifty-five annotated provisions have manual notes and no record or taxonomy coverage: candidate gaps in the curated base, for the owner to judge.

## 8. Integration with the recovered taxonomy

- The taxonomy's provision nodes and the manual's annotated provisions are the same key. 596 of 833 taxonomy files on Army Act or Rules provisions sit on provisions with manual notes. This is the route from a manual note to judgments.
- The taxonomy's chapter folders follow the Army Act's chapters; Part I follows process. Keep both: the Act's chapters for lookup by law, Part I's stages for lookup by task.
- The manual's general index is a ready vocabulary of the terms officers look things up by. Index entries become synonyms for stage and provision search. This directly addresses the retrieval weakness measured in `../A2_retrieval/`.
- All taxonomy edges stay navigation only (`is_finding: false`), as designed in `../D_graph/`.

## 9. Commander-oriented retrieval, navigation and reasoning

**Retrieval.** A situation query resolves first to a stage and its provisions (through index terms, side-headings and curated record titles), then fans out to the five lists hanging on those provisions. This avoids ranking 4,000 High Court judgments against a commander's sentence.

**Navigation.** Three ways in, all ending at the same provision pages: by task (stages), by law (Act and Rules contents), by word (the general index).

**Reasoning.** The brief for a situation is assembled, not generated: the stages in order; for each, the provisions with their version on the date; the manual units with their states; the checklist; the candidate judgments; the recorded issues. The engine's contribution is the gates and the ordering. Where a gate blocks, the brief says the manual's guidance cannot be shown as usable and why.

## 10. Demonstrations

`MANUAL_DEMONSTRATIONS.md` holds twelve unit-level questions: overstaying leave; absence beyond thirty days; a soldier held in arrest over a weekend; an insubordinate JCO; the caution at the summary of evidence; a missing rifle and collective fines; arrest by civil police for theft; field punishment; an immediate summary court-martial; rights before a court of inquiry; discharge of an undesirable soldier; limitation.

Across the twelve, 61 provision elements were assembled:

| State | Elements |
| --- | --- |
| `UNVERIFIED_NO_RECORDED_ISSUE` | 41 |
| `QUALIFIED_RECORDED_ISSUE` | 14 |
| `BLOCKED_RECORDED_P1_CONFLICT` | 4 |
| `PROVISION_OMITTED_MANUAL_HISTORICAL` | 2 |

What they show:

- **Every question found manual anchors.** All 61 provisions are in the annotated volume's index; all twelve questions reached Part I paragraphs; ten reached a curated checklist, workflow or scenario.
- **A third of the elements carry a recorded issue.** For a manual last revised three decades ago, that is the expected and important result. A system that showed the manual plainly would mislead on about one element in three.
- **The field punishment question is answered by the gate, not the manual.** Part I describes the punishment; the held section records show sections 75 and 76 omitted; the brief marks the manual passages historical.
- **The caution question is blocked.** Rule 23(3) is a fixed open conflict between sources. The brief shows the conflict and declines to give wording.
- **The insubordinate JCO question is blocked on fidelity.** Two of the Army Act transcriptions misprint sections 41(2) and 85. The later typesetting must be preferred and image-checked.
- **No Army Rule has a held rule-level record.** Every rule element shows `NO_RULE_RECORDS_HELD`. Until the Rules are split, the manual's reproduction is the only rule text the system can point at, which is the wrong way round.
- **Courts of inquiry** have 91 curated record links and little manual commentary: the stage must be built from the records and the Regulations.

The demonstrations assemble and gate. They do not state what a commander should do; that needs the text shown under licence and a legal adviser's review.

## 11. Access, licence and authentication: what must hold before any text is served

| Matter | Present position | Needed |
| --- | --- | --- |
| Access marking | `NOT_YET_ASSESSED` for all eight; no document-level marking found; the word "CONFIDENTIAL" occurs inside one file's text; file metadata shows a departmental account label | Owner's decision, recorded, on whether the text may be shown to all app users |
| Redistribution | Extracted text not committed, by owner instruction | Unchanged until that decision |
| Edition | None authenticated; cover and preliminary pages absent | Owner to supply covers or a custodian's confirmation (open questions OQ-C-01 to 04) |
| Restricted-material register | Manuals are not listed | Decide whether they belong on it |
| Transfer copy in repository history | Base64 parts remain in private history | Owner decision already flagged |

**The design works in three publication modes**, so progress does not wait on these decisions:

1. **Locator only.** The app shows "Manual of Military Law, Part I, Ch III, para 10", its heading, its state and the linked law, records and judgments. No manual wording. This is what the demonstrations do, and it can be built now.
2. **Text to Admin only**, for review.
3. **Text to all users**, after the owner's access decision.

## 12. Risks

| Risk | Mitigation |
| --- | --- |
| Commentary read as law | Authority class shown by name; `MUST` only from statute or rule; commentary never feeds a checklist requirement |
| Obsolete guidance acted on | Seven gates; no "current" state; blocks on P1 |
| Transcription errors (a dropped "not") | Prefer the typeset PDF; image-check consequential passages; show rendition differences |
| Wrong edition assumed | No edition asserted; rendition hash on every citation |
| Restricted content exposed | Three publication modes; text stays out of Git and out of releases until decided |
| The manual's silence taken as absence of law | Stage pages show what the manual does not cover and where the law is |
| My detection undercounts | Parser must start from the committed provision index |

## 13. Limits of this examination

- I read Part I Chapter III in full, sampled annotated pages and structure elsewhere, and profiled the rest by pattern. I did not read all 800,000 words.
- Note and heading counts are layout-pattern lower bounds.
- Curated-record links are by shared provision, not by reading each record against each note.
- Judgment leads in the demonstrations come from my golden register and are research candidates.
- No legal adviser has reviewed anything. No page-image check was made in this pass.
- My private extraction (pdftotext, antiword) is for reading. Locators cited here are those of the committed indices, whose DOC line numbers come from the project's reproducible extraction.
