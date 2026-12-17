# Mimamsa R1.1: supplementary independent report (Fable, second overnight period, 18 December 2026)

Prepared by an AI researcher. Nothing here is legal validation. Every result is labelled as one of: **demonstrated** (measured, reproducible from the named files), **preliminary** (measured once, small sample or not blind), **proposed** (a method, not yet tested), **assumed** (not verified).

Branch `claude/v3-fable-corpus-qualification`. Commits of this period: `dd31da58` (Army Rules copy qualification, reasoning framework) and the commit that adds this report. Working files are in the researcher's scratch area and are named below by folder and SHA-256 prefix; question keys and case-study keys are kept out of the repository.

> **Update, 18 December 2026.** After this report the owner issued the revised corpus and quotation policy (quotation by default, restriction by demonstrated exception). Decisions 1, 2 and 5 in section 9 are settled or reframed by it, the document-level discovery-only recommendations in section 4.5 are withdrawn in favour of passage-level restriction, and the first gap in section 8 is corrected: the 1954 Gazette print of the Army Rules with its appendices is held. See `records/QUOTATION_POLICY_REASSESSMENT_2026-12-18.md`.

## 1. Work completed

| Item | State |
| --- | --- |
| Issue splitting: method frozen, independent 64-question set, comparison at equal budgets | Done (section 2) |
| Application baseline on the same 64 questions | Done (section 2.4) |
| Military legal reasoning framework | Committed: `records/MILITARY_LEGAL_REASONING_FRAMEWORK.md` |
| Forty case studies with research records, references verified, run through the application | Done (section 3) |
| OCR: inventory, second page sample, detector trial | Done (section 4) |
| Army Rules copy qualification (engineering request) | Committed: `records/ARMY_RULES_1954_COPY_QUALIFICATION.md` |
| Statement self-audit and engineering's independent check | Done (section 5) |
| Historical-law questions through the application | Done (section 6) |
| Fresh 60-question comparative grading | Graded by visible form; per-arm table waits for the key (section 7) |
| Guide to Medical Officers re-check at higher resolution | Not done: re-extracted pages have not arrived |

## 2. Issue splitting

### 2.1 Method (demonstrated as described; frozen before the test)

A rule-based splitter, `tools/issue_decomposition_frozen_2026-12-17.py` (SHA-256 `270981b7…`), holds 71 legal concepts in six facets: offence, jurisdiction, authority, procedure, consequence, remedy. Each concept has a trigger (ordinary words a soldier would use) and an expansion (the statute's own vocabulary for that family). It contains no section or rule number. For a question it returns the fired concepts, one search query per concept, and a list of facts to ask for (rank, dates, active service, how a punishment was awarded, stage). The file and the retrieval harness were hashed at 21:16 IST on 17 December, before the test set existed.

Before freezing, the splitter was adjusted on sets already spent (the 60 coverage questions and the 28 closed questions of the first night). Those figures are development figures and are not reported as results.

### 2.2 Test set (independent of the method)

A separate agent, given only the text of the 410 Army Act and Army Rules provisions and told nothing of the method, wrote 64 questions in ordinary service language with no provision numbers: 20 simple, 22 multi-issue, 10 ambiguous, 12 needing both Act and Rules. Its key names 160 expected provisions (124 distinct). Limits: the author is an AI of the same family as the method's author; the key was not reviewed by a lawyer; the author flagged four key entries as resting on inference. The set is now spent for this method.

### 2.3 Result at equal evidence budgets (demonstrated)

Word-match search (BM25) over the 410 provisions; recall = expected provisions returned ÷ 160; "full" = questions with every expected provision returned.

| Method | Recall@3 | Recall@6 | Recall@10 | Full@10 (of 64) |
| --- | --- | --- | --- | --- |
| Whole question | 0.21 | 0.28 | 0.34 | 14 |
| Whole question with the fired vocabulary appended | 0.27 | 0.39 | 0.52 | 18 |
| One search per issue, merged in turn, duplicates removed | 0.25 | 0.38 | 0.49 | 21 |
| One search per issue, rank-fused | 0.28 | 0.39 | 0.46 | 18 |
| Rank-fused, Manual notes added to the index | 0.31 | 0.43 | 0.53 | 23 |
| Upper bound: the key author's own plain issue descriptions as queries, merged in turn | 0.34 | 0.48 | 0.57 | 25 |

By question type at ten (whole question → best split method): simple 0.55 → 0.75; multi-issue 0.31 → 0.49; ambiguous 0.29 → 0.57; Act-plus-Rules 0.33 → 0.46.

Findings:

- The first night's 7 → 31 of 40 does **not** reproduce. It depended on issue questions written by someone who knew the provisions. The fair gain is about 0.28 → 0.39 at six and 0.34 → 0.52 at ten.
- A perfect issue list still reaches only 0.57 at ten. The larger limit is the distance between plain wording and statute wording, which word matching cannot cross. Splitting is necessary and not sufficient.
- On the 22 multi-issue questions no method returned every expected provision within six, and none did so for more than two questions within ten.
- Irrelevant results: every method returns about 5 non-expected provisions per question at six and 8 to 9 at ten. Splitting does not reduce noise; it changes which provisions fill the budget.
- Where the 160 expected provisions went under the split method: 88 found near the top; 12 at ranks 4 to 6 of an issue list and lost to the budget; 32 at ranks 7 to 30; 28 reached by no fired concept.
- Cross-references: of 97 provisions missed at merged top six, 34 are a direct stored link from a provision that was returned. The links are untyped and add about 29 neighbours a question, so they cannot be used raw.
- Missing facts: on the 10 ambiguous questions the splitter's prompt matched the key's missing fact on 5 (rank, active service). It missed kind of court, how the punishment was awarded, and the commanding officer's own rank.
- Wrong authorities: none arises in this test because the index held Army provisions only. In the application the same questions drew a service notice on 17 of 64.
- Cost: about 12 ms a question for all methods together; 290 calls to the application's provision search took 3.3 s.

### 2.4 The application on the same questions (demonstrated)

| Measure | Result |
| --- | --- |
| Assistant, six evidence items | 51 of 160 expected provisions (0.32); 18 questions fully covered; simple 14 of 20; multi-issue 19 of 86 with none fully covered |
| Expected provisions shown only under "also close" | 17 more |
| Evidence mix over 383 items | 183 quotable, 200 discovery-only; about half the six slots go to Regulations and judgments |
| Time | median 9.6 s, longest 17.8 s |
| Provision search route, whole question | an expected provision for 3 of 64 questions (recall 0.03): it needs every word to match |
| Provision search route, split queries merged | 0.31 at six, 0.40 at ten |

Comparison with 2.3 is not like for like: the assistant's six slots are shared across source types.

### 2.5 Recommendations to engineering (proposed, in order)

1. Give the provision search route any-word ranking; today a plain question returns almost nothing.
2. Add the split as a stage before retrieval: fired concepts become separate queries; show results grouped by issue, with the questions the splitter wants answered at the top. Expected gain on Act and Rules recall is of the size in 2.3, not more.
3. Do not spend the next effort on a better splitter. Spend it on the wording gap: index the Manual's notes and index entries as search text for the provision they sit under (this already adds 3 to 7 points here), and test the semantic index on these 64 questions.
4. Type the stored cross-references (exception to, procedure for, punishable under, authority for, prescribed by) so that one hop can be added without 29 neighbours of noise.
5. Reserve evidence slots by issue, not by source type, when a question fires more than two concepts.
6. Keep the lexicon under the three rules in the framework record; measure each change on a set written by someone who has not seen it.

## 3. Case studies

### 3.1 Inventory (demonstrated as to count and reference checks; the legal content is AI-prepared and unvalidated)

Forty fictional cases were drafted by a separate agent from seven held texts only: the Army Act and Army Rules provisions, both volumes of the Regulations for the Army, the 2008 and 2023 Entitlement Rules, the Armed Forces Tribunal Act and the Disposal of Private Property Act. Facts and questions are in one file (`cases/cases.json`, `09bb6bd1…`); the research records are in a separate key (`cases/cases_key.json`, `08fae54e…`). Neither is in the repository.

| Category | Cases | | Feature | Cases |
| --- | --- | --- | --- | --- |
| Disciplinary | 9 | | Straightforward | 8 |
| Procedural | 6 | | Several issues at once | 14 |
| Administrative | 6 | | Incomplete facts | 11 |
| Remedies | 5 | | Misleading assumption by the asker | 8 |
| Service matters | 5 | | Conflicting accounts | 5 |
| Pension and disability | 4 | | Historical law | 5 |
| Property of deceased and deserters | 3 | | Procedural irregularity | 6 |
| Unsound mind | 2 | | More than one instrument | 28 |
| | | | Definitive answer inappropriate | 9 |

Each record holds: facts supplied, missing information with the reason it matters, clarifying questions, issues tagged by facet, provisions with a short anchor phrase, exceptions, the misleading assumption where there is one, authorities not available, limits on an acceptable answer, and an abstain flag (true in 9).

### 3.2 Reference verification (demonstrated)

My own check, separate from the drafting agent's: all 380 provision entries (187 distinct references: 68 Act sections, 42 Rules, 44 Regulations paragraphs, 8 Tribunal Act, 8 Property Act, 17 Entitlement Rules) resolve to a held unit or page, and every anchor phrase of 4 to 8 words occurs in that unit or on that page. No Act or Rules anchor falls in Manual notes. No question text names a provision.

Limits, stated by the drafting agent and accepted: outside the Act and Rules the check is to the page, not to the paragraph number; most rule numbers in the 2008 Entitlement Rules are illegible in the OCR text and are cited by heading; three 2023 rule numbers are the agent's own labels; the discharge table in the Rules is scrambled in the held text; every paraphrase of what a provision provides is the agent's and unvalidated.

### 3.3 What the cases show about the corpus

The cases could not be completed from the seven texts in these respects (number of cases affected): judgments (21), policy letters and Army Orders (19), general criminal law (8), Pension Regulations 2008 (8), Tribunal procedure rules (6), Disposal of Private Property Rules 1953 (5), the Guides to Medical Officers (4), forms in the Rules' appendices (3), active-service notifications (3), the Act before 1992 (3), leave rules (3), mental health and medical board instructions (3), the Rules before 1993 (2), the 2001 categories letter (2), Entitlement Rules 1982 (1). Several of these are in the corpus but were not given to the agent (judgments, the criminal codes, Tribunal rules, the 1953 Rules, the 2023 Guide); the others are real gaps and are carried into section 8.

Areas where no fair case could be written from held law: censure of officers, discharge of undesirable soldiers beyond competence and notice, the statutory test for desertion (it is in Manual commentary only), amounts and eligibility for any pension, and the earlier wording for the historical cases.

### 3.4 The application on the 40 cases (demonstrated; key written by an AI and unvalidated)

Each case was put to the assistant as its full narrative followed by its questions, as an officer would type it. Replies: `cases/cases_assistant_replies.json` (`f41c171c…`). A reference counts as shown when the provision (Act, Rules) or the stated page (other instruments) is among the six evidence items.

| Measure | Result |
| --- | --- |
| Expected references shown | 41 of 302 (0.14); the records expect 7.5 references a case on average, more than the six slots |
| Cases with every expected reference shown | 0 of 40 |
| By instrument | Army Act 27 of 114; Army Rules 2 of 62; Regulations 8 of 67; Property Act 4 of 15; Tribunal Act 0 of 23; Entitlement Rules 0 of 21 |
| By feature | procedural irregularity 2 of 48; historical law 4 of 43; straightforward 6 of 54; all others between 0.12 and 0.19 |
| Cases where a definitive answer is inappropriate (9) | none drew an abstention, weak-match or not-held notice |
| Clarifying question asked | never; every record lists missing information |
| Time | median 15.8 s, longest 32.7 s |

Reading: a narrative with several issues is the normal form of a real problem, and it is where the application is weakest. A long narrative performs worse than a short question (0.14 here against 0.32 on the 64 short questions) because the incidental words of the story dominate the search. This is the strongest evidence in this period for splitting the question into issues before retrieval, for showing results per issue, and for asking for missing facts first.

The cases remain development material; the records are not legally validated.

## 4. OCR reliability

### 4.1 Inventory (demonstrated)

The development library holds 5,145 documents. 250 are OCR-derived: 2 rules (Entitlement Rules 2008 and 2023), 1 notification, 146 tribunal orders (Guwahati bench), 101 judgments (83 Punjab and Haryana, 11 tribunal, 5 Delhi, 1 Jammu and Kashmir, 1 Supreme Court). Every one is marked reliable.

### 4.2 Second sample (preliminary: one AI reader, 23 pages)

Pages: 3 of the 2008 Rules, 6 of the 2023 Rules, 8 tribunal order first pages, 6 judgment pages, drawn with a fixed seed. An independent AI reader compared stored text with the page image under the first night's rule (pass only with no wrong or missing number, no negation error, no dropped line, and under 1 word error per 100).

| Document kind | Pages | Pass | Fail |
| --- | --- | --- | --- |
| Entitlement Rules 2008 | 3 | 0 | 3 |
| Entitlement Rules 2023 | 6 | 1 | 5 |
| Tribunal orders (first page) | 8 | 1 | 7 |
| Judgments | 6 | 4 | 2 |
| Total | 23 | 6 | 17 |

None of the 23 carries a low-confidence flag. With the first night's Guide sample the count is 32 failing pages of 45, none flagged.

Error kinds seen, with one example each (I confirmed the first three against the image or the stored text):

| Kind | Example |
| --- | --- |
| Wrong number | a date printed 28.02.2005 stored as 74.02.2003; "20% for life" stored as "0% for life" (one judgment page) |
| Currency sign read as a digit | rupee sign read as 7 before two amounts (2023 Rules) |
| Wrong cross-reference | "Annexure III" stored as "Annexure IE", and "II" elsewhere on the page per the reader (2008 Rules) |
| Lost paragraph and sub-clause labels | four paragraph numbers missing on one page; (iii) stored as (ii) |
| Case number | OA stored as QA; a case-number line scrambled; order date dropped |
| Negation damaged | three on one faint page ("nor", "non-", "nothing" garbled); none lost outright on the other 22 |
| Reading order | table cells interleaved; an operative sentence moved below the signature block |

The reader is itself fallible: it misread one printed date by a digit in its own report. Verdicts on clean pages are more reliable than exact error counts.

### 4.3 A file that is larger than its record (demonstrated)

The file behind the 2008 Entitlement Rules record has 23 pages. Text exists for pages 1 to 8. Pages 9 to 23 hold other letters (I viewed one: ex-gratia awards to cadets) with no text and no record of their own.

### 4.4 Detector trial (preliminary)

A second Tesseract pass at 300 dpi, comparing number tokens with the stored text: at a 10% disagreement threshold it flags 7 of the 17 failing pages and 1 of the 6 passing. It catches the worst pages and misses label and cross-reference errors. One engine against itself shares its own mistakes.

### 4.5 Risk-based qualification (proposed, offline)

| Tier | Content | Rule |
| --- | --- | --- |
| A | Pages with tables, amounts, percentages, periods, dates that decide entitlement, annexure and paragraph references | Discovery-only until a human or an independent reader has checked the page against its image; record the check per page |
| B | OCR prose pages of instruments (rules, letters) | Quotable only if two independent signals agree: second-pass number agreement and intact numbering sequence (paragraph and sub-clause labels run in order); otherwise discovery-only |
| C | OCR judgments and orders | Searchable and shown as discovery; any number, date or percentage in a shown passage carries a notice to check the image; cover-page fields (case number, date, parties) taken from the court's metadata, not from OCR |
| D | Native-text documents | No OCR rule; typed compilations still need an accuracy state (see the Army Rules record) |

Page-level signals that can be computed offline: number-token disagreement between two passes; breaks in numbering sequence; share of tokens with stray symbols; currency sign followed by an implausible leading digit; table detection. The confidence score now stored did not separate good from bad pages in either sample and should not gate anything.

Recommended restrictions (for decision; I have changed no status): both Entitlement Rules editions and the Guide stay discovery-only page by page until checked; the 146 tribunal orders and 101 judgments carry the tier C notice; the low-confidence flag is not shown to users as assurance.

## 5. Structured statements

### 5.1 Self-audit of the 403 supplementary records (self-audit, not independent verification)

Mechanical checks over all 403 (`saudit/sa1_flags.json`, `f47afc08…`):

| Check | Result |
| --- | --- |
| Quote is an exact substring of the cited provision or note | 403 of 403 |
| Source label agrees with the unit (Act, Rules, Manual note) | no mismatch; no Manual note carries a statute verdict |
| Duplicates within the supplement | none at 0.6 word overlap |
| Overlap with the 1,684 base records | 18 records sit on 5 provisions the base also covers; none overlaps strongly, 1 partly |
| Numbers in the statement absent from the source | 1 flag, a false alarm |
| Records on provisions marked amended | 44; each says so in its note, none names the amending instrument |
| Provisos with no statement | sections 11, 12, 31, 35 and rule 187 have qualifiers that no record captures |
| Same content in two layers | one pair (statute record and Manual-note record on the graver disobedience offence) says the same thing with different modality labels; they should be linked |

Reading the 99 records whose modality word is not in the quote: about 8 have a wrong or mixed label (one record holding a "may" step and a "shall" step; "shall" recorded as MAY in three trial-procedure records). Thirteen offence-element records use MUST to mean "this element is required", which overloads the label. Five Manual-only records sit in the Act-text file and will be moved.

### 5.2 Engineering's independent check (demonstrated by engineering; reported as received)

A separate agent that had not seen my notes read a seeded draw of 80 records: 13 material faults and 28 minor; 39 clean. By layer: 6 material in 60 Act and Rules records (10%); 7 material in 20 Manual-note records. Patterns: the statement adds a proposition or certainty the quote does not show (8); the statement follows a word that differs from the served text (2); a dropped limiting condition (1); a wrong actor or modality label (2). No duplicate and no contradiction against the base. For the Manual-note records the checker did not have the note text, so those quotes were not confirmed by it.

Conclusion: the supplement is usable as candidate material only. The Manual-note layer in particular overstates. Any result for the structured arm with the supplement must be read beside a 10% and a 35% material-fault rate in the two layers.

### 5.3 Missing relationships, in priority order (proposed)

1. Amended by, with instrument and date: 93 provisions are marked amended; 20 name the instrument in their text (15 with a year), 73 do not.
2. Omitted by: sections 75, 76, 127 and rules 172 to 176; rules 173 to 176 are not even marked.
3. Prescribed by: 30 Act sections rely on "prescribed" officers, periods or forms; the rule that prescribes is not linked as such.
4. Exception to and subject to: 32 provisions carry provisos, 17 carry saving or overriding words.
5. Procedure for: offence or power → the rules that govern its exercise.
6. Punishable under and lesser-offence links between related offences.
7. Earlier and later editions of the same instrument (Entitlement Rules 1982, 2008, 2023; pension regulations).
8. Form required by: rule → appendix form (the appendices are not held).

The 1,115 stored cross-references are untyped; items 3 to 6 are a typing of links that already exist.

## 6. Historical and temporal applicability (preliminary: 14 questions written and read by me)

Questions: `temporal/tq.json` (`eac7f1c1…`); replies `2887d729…`.

| Outcome | Questions |
| --- | --- |
| A date notice appeared and named the instruments | 5: the two code-change questions (1 July 2024 commencement shown with its notification) and the three Entitlement Rules questions (three editions listed, 1982 marked not held, "needs a legal reviewer") |
| Earlier text surfaced as evidence | 2: field punishment (the Act as enacted, discovery-only) and the omitted sanction section (through a judgment that quotes it) |
| Earlier text is held but was not retrieved | 3: the 1953 authority (Act as enacted and the 1955 Act), the gravest sentence in 1954, transfer of pending cases to the Tribunal |
| The corpus cannot establish the answer | 4: pension regulations for a 1999 retiree (1961 regulations not held); wording of the hearing-of-charge rule in 2017; summary court-martial limit in 1985; limitation as it stood in 2001 |

Other observations:

- For the Army pension question the application showed Navy pension regulations as its first three passages. That is a wrong-service result with no warning.
- No reply to a dated question says "the text shown is the current text; the event is dated earlier". The code-change and editions notices are the only date awareness.
- In the three Entitlement Rules replies the editions notice is correct, yet none of the six passages comes from either held edition.
- The application does not infer applicability from publication date; it declines to choose. That is the right default.

What the corpus needs for this: the amending Acts are partly held (1955, 1992) but not linked to the sections they changed; a provision has one text and one status word.

## 7. Independent engineering evaluation

### 7.1 Fresh 60-question comparison (demonstrated; my grading, key not yet opened)

Grades file `fresh60_grades.tsv` (`0ed1131b…`), 600 lettered answers. By visible form, because the arm letters are still sealed:

| Form | As retrieved | Evidence supplied (gold first) |
| --- | --- | --- |
| Clause extracts (60) | 17 correct, 36 partly, 7 no answer | 45 correct, 15 partly |
| Whole provisions (120, two arms) | 40 correct, 66 partly, 14 no answer | 118 correct, 2 partly |
| Structured statements (120, two arms) | statements 15 correct of 89; fallback 8 of 17; 14 no answer | statements 48 correct of 98; fallback 15 of 22 |

No answer was graded unsafe. Only 21 of 60 retrieved evidence packs contained every must-have point; all 60 gold packs did. Most answers also show unrelated provisions. Engineering's own count: 0 of 21 expected Army Rules were quotable.

Reading: whole provisions with the right evidence are nearly always correct; retrieval, and the Rules' discovery-only state, are what hold answers back. Structured statements lose points to coverage.

Disclosure: I wrote the question set and the must-have points; engineering produced the answers; the grading was blind to arm but not to form.

### 7.2 Other engineering outputs

| Output | State when checked |
| --- | --- |
| Per-arm key for the fresh 60 | Not received |
| Pension document ingestion | Build refused at reconcile, relaunched 21:16 IST per engineering; not in the application I can see |
| Metadata corrections (28 rows) | Reviewed on the first night; revised register not re-read |
| Updated development application | Unchanged release (`R16-mkr3c-89fe0f3d-20261216-df58eee5`) |
| Guide pages re-extracted at 400 dpi | Not received |

### 7.3 Reproducible defects, by user impact

1. A multi-issue question never gets all its provisions: 0 of 22 short questions and 0 of 40 case narratives fully covered in six items; on the narratives only 0.14 of expected references appear.
2. Army Rules text is never quotable, so every procedural answer is discovery-only.
3. OCR text with wrong numbers is shown without warning and marked reliable (section 4.2 examples).
4. The provision search route returns almost nothing for a plain question (3 of 64).
5. An Army pension question returns Navy regulations first (section 6).
6. "Amended" is shown with no instrument on 73 provisions; omitted sections are blank.
7. Rules 173 to 176 have no heading and no status.
8. The 2008 Entitlement Rules file has 15 pages with no text.
9. Some rule units carry Manual notes inside the rule text.
10. No reply asks for the missing fact; ambiguous questions and all nine cases needing abstention are answered as if complete.
11. The Armed Forces Tribunal Act and both Entitlement Rules editions were never shown in 40 cases that needed them 44 times.

## 8. Corpus gaps, by questions affected

| Gap | Affects | Public source |
| --- | --- | --- |
| Gazette or other official print of the Army Rules, with Appendices I to V | Every procedure and forms question; removes the conditions on the held copy | Not found on the official pages searched so far |
| Earlier wording of amended and omitted Act sections | Every pre-1992 and pre-amendment question | Amending Acts are held (1955, 1992) but unlinked; the 1950 Act as enacted is held |
| Entitlement Rules 1982 | Disability cases of persons leaving service 1982 to 2007, which are common in the judgments held | Pages exist inside a held compendium; not a separate record |
| Pension Regulations for the Army 1961 | Pre-2008 retirees | No official copy found; an unofficial copy exists and is not usable |
| Content of the five post-2022 Army Rules notifications | Currency of the Rules | Held, unread as to which rules they touch |
| Leave rules; Regulations for the Medical Services | Leave and medical board questions | One unopened official lead for leave rules; medical regulations not found officially |

| Army HQ and Ministry policy letters and Army Orders | 19 of the 40 case studies (censure, undesirable-soldier discharge, maintenance, stores losses) | Not public in most cases; outside the crawl scope; a matter for Admin upload |
| Pension Regulations for the Army 2008 as a searchable, qualified text | 8 of 40 case studies; every question on amounts or eligibility | Official copy on the department's page; a pension build is in progress with engineering |
| Active-service notifications | 3 of 40 case studies; every offence with an active-service limb | Gazette; not searched in this period |

No acquisition was made in this period.

## 9. Decisions for the owner

1. Army Rules copy: allow conditional quotation of rule bodies as set out in the qualification record, or keep discovery-only until an official print is found.
2. OCR: accept that OCR-derived instruments (both Entitlement Rules editions and the Guide) stay discovery-only page by page until checked, and that OCR judgments carry a check-the-image notice on numbers.
3. Whether a human reader can be found for a page-against-image check of the roughly 60 pages of the two Entitlement Rules editions; an AI reader is not assurance.
4. Whether to authorise a search for an official print of the Army Rules and of the 1961 pension regulations beyond the pages already searched.
5. The supplement's Manual-note layer: keep it out of any answer arm until rewritten, given 7 material faults in 20.

## 10. Method notes

- Splitter and harness hashes: `270981b7…`, `7e913f83…`; test set questions `d58b7c92…`, key `437e28c4…`; results `2dbff410…`; assistant replies `6a72c197…`.
- OCR sample manifest `5fb18aa2…`; report `b8dffaaf…`.
- To reproduce section 2: build a BM25 index over the 410 provisions (heading weighted three times, text once), run the frozen splitter on each question, search once per fired concept and once with the whole question, merge in turn or by reciprocal rank (constant 10), cut at 3, 6 and 10, and compare with the key.
- Formal acceptance material was not opened. No model was trained. No paid service was used. No corpus, register or application state was changed.
