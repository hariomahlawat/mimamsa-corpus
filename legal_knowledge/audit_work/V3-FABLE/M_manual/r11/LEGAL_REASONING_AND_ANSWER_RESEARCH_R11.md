# R1.1: legal reasoning, answer generation and training data (research note, 17 December 2026)

Status: independent research. Nothing here is legal validation, and nothing is promoted to authority. No model was trained.

## 1. Main finding

The project already holds what a structured answer needs, and it is not connected to the assistant.

In early December the Manual work produced 1,902 checked statements (1,684 after retired duplicates; an earlier figure of 1,839 here came from a loader that read three discarded revision files and is withdrawn) of law ("candidates") across ten procedural subjects. Each is one short statement in the project's own words, typed (power, duty, right, condition, exception, step, consequence), tied to an actor, and anchored to an exact quotation from the held Act, Rule or judgment, with a verdict on how well the anchor supports it.

I tested this base against the eight development questions the local model answered in the written-answer run.

| | Written by the local model (two settings) | Present in the statement base |
|---|---|---|
| Acceptable answers | 0 and 1 of 7 and 6 | n/a |
| Questions where every required point is held as a checked statement | n/a | 7 of 8 |
| The eighth (a subject the library does not hold) | confident yes, both settings | no statement held, so the right outcome is "not held" |

Examples: the three-year limit for trial, when it starts, and the offences it does not cover are held as separate statute-confirmed statements; the model gave a flat three years. The ceiling on a summary court martial's sentence is held with both ranks; the model said seven years. Who may pardon is held under the pardon section; the model answered from the confirmation section.

Limits of the base: it covers 128 Army Act sections and 113 Army Rules, but only 13 of the 37 offence sections (34 to 70). 503 statements carry an open question for a competent reader. It was produced by AI extraction with checks, not by a lawyer.

## 2. How an adviser works a question, and how to represent it

| Adviser's step | Representation in Mimamsa | Who does it |
|---|---|---|
| Material facts and issues | An issue frame: person (service, rank class), act or event, date, stage (before charge, hearing, trial, after trial), what is asked (offence, power, procedure, remedy, entitlement) | Fixed form filled by rules and, where needed, a model limited to filling the form. Missing facts become questions to the user, not guesses |
| Applicable instruments | Retrieval of provisions for the issue, in the service's own law | Meaning search, as now |
| Competent authority and dates | Each statement's actor and time fields; the edition and commencement labels already shown on provisions | Lookup, no model |
| Conditions, exceptions, case law | The typed statements on the governing provision, grouped: rule, conditions, exceptions, consequences, what courts added | Lookup, no model |
| Application and conclusion | A conditional conclusion built from the group: "if A and B, the authority may C; not where D". The user supplies the facts; the system does not find them | Template. A model may reword only, and every sentence must map to one statement |
| What is not known | Statements with open questions, provisions not held, facts not given | Shown as such |

The point is that the model never decides what the law is. It fills a form at the start and may polish wording at the end. Everything between is retrieval and lookup over checked statements, each with its quotation.

Governing provision: never the top passage automatically. The frame's "what is asked" selects the statement types (a question about who may pardon selects powers; a time question selects conditions with a time field), and the provision whose statements match is the governing one.

## 3. Answer-generation evaluation (proposed to engineering)

Four arms on identical evidence, graded blind with the rubric frozen on 17 December:
1. Extractive: the governing clause quoted and named.
2. Structured from the statement base, where statements exist; extractive otherwise.
3. The present local model.
4. Other local models already on the machine.

Each fault is assigned one cause:

| Cause | Test |
|---|---|
| Retrieval | The governing provision was not among the passages |
| Selection | It was among the passages but the answer used another |
| Reasoning | Right provision, wrong or incomplete rule drawn from it |
| Unsupported | A statement not found in any cited passage |
| Citation | Statement right, cited passage wrong |
| Abstention | Declined where the text answers, or answered where it does not |
| Model limit | Malformed or empty output |

On the first run, the 12 faulty answers across the two settings split as: retrieval 3, selection 1, reasoning 4 (right provision, rule incomplete or wrong), unsupported where it should have declined 2, empty 2. Nine of twelve faults lie after retrieval.

## 4. Training and evaluation data from examination material

Finding: no military law examination papers, directing staff solutions or model answers are held in the project. Illustrative records below are therefore built from material that is held (public Act text and the statement base), in the project's own words. If the owner supplies papers, they go through the same route.

Record structure (one question, one record):

| Field | Content |
|---|---|
| id, source, source_class | Paper, year, question number; class: examination paper, staff solution, case study, project-written |
| authority_state | Who wrote the answer and whether a competent person has confirmed it |
| facts | The scenario as given |
| issues | Each legal issue, typed as in the frame |
| instruments | Provision identifiers, with edition and date |
| reasoning | Steps: rule, condition, exception, application, each tied to a provision or statement id |
| conclusion | Conditional where facts are missing |
| law_as_on | The date the answer is correct for |
| currency_check | Result of checking every cited provision against the held current text |
| use | knowledge, training, validation or acceptance; one only |

Qualification before any use:
1. Provenance and permission recorded; restricted material stays out of anything that leaves the machine.
2. Every cited provision resolved to held text. An answer citing an omitted or amended provision is kept as a historical record and marked, never used as current law.
3. Solution checked against held text; disagreements go to a competent reader and are not settled by a model.
4. Near-duplicates across years grouped, so a group falls on one side of a split only.

Separation: split by paper and by scenario group, never by question. Acceptance material is taken out first, by someone who does not build the system, and stored apart with hashes only disclosed. Suggested shares: knowledge and examples 50%, training 20%, validation 10%, acceptance 20%. Staff solutions used as knowledge are never also used to score.

Uses, in order of value and safety: independent evaluation (highest; realistic multi-issue questions are what the project lacks); reasoning examples shown to a model as worked patterns; knowledge-base statements after the checks above; fine-tuning last, and only if the first three show a gap that examples cannot close. Fine-tuning on a few hundred answers risks teaching dated law fluently.

Illustrative records (from held public text; not from any paper):

- Facts: a sepoy absented himself; four years later he is apprehended. Issue: may he be tried. Reasoning: general three-year bar; start of period; the bar does not apply to desertion; absence without leave is a different offence and is barred unless the start rule saves it. Conclusion: turns on which offence the evidence supports; state both branches. Instruments: Army Act sections 38, 39, 122.
- Facts: a commanding officer of the rank of major holds a summary court martial and awards six months' imprisonment. Issue: validity of sentence. Reasoning: the ceiling depends on the rank of the officer holding the court; below lieutenant-colonel it is three months. Conclusion: sentence exceeds the power; remedy by review or petition. Instruments: Army Act sections 120, 162, 164.
- Facts: a question asks whether a category of personnel introduced in 2022 is governed like a regular soldier. Issue: application of the Act. Reasoning: the instruments are not held. Conclusion: not answerable from the library; name what is missing. This record trains and tests abstention.

## 5. Retrieval evaluation prepared

Two further closed sets are written and hashed, unrun: 18 Army Rules and procedure questions and 10 questions that need more than one instrument. With the earlier sets (26 plain-English, 22 and 14 service) they are development checks. The formal acceptance sets remain unrun.

## 6. Recommendations

1. Connect the statement base to the assistant as arm 2 of the evaluation before trying any further model. It needs no generation and already holds the points the model missed.
2. Extend the base to the offence sections (25 of 37 missing) by the same extraction and checking route.
3. Add the issue frame as a visible form: service, rank class, date, stage, what is asked. It removes the service and date guessing that caused several misses.
4. Ask the owner for any examination papers and solutions that may be used. Take the acceptance share out first.
5. Do not fine-tune at this stage.

## 7. Product assessment as a military user (development app, 17 December)

Checked through the application's own data routes as the User account; pages were not viewed on screen in this pass.

| Check | Result |
|---|---|
| Manual units opened from the contents (25 sections, 25 rules, random) | 50 of 50; 44 carry notes |
| Annotated provision view for the same 50 | 50 of 50 |
| Cross-reference links followed from those units | 104 of 104 open |
| Links to Regulations paragraphs | 15 of 15 open |
| Speed | contents and units under 0.2 s |
| Manual search for service abbreviations | AWL, C of I, S of E, OR, FP: no results. SCM, GCM, DCM, JCO, NCO: found |
| Four questions written as an officer writes (abbreviations) | 2 good; 1 with the governing rule only in the secondary list; 1 complete miss (absence and court of inquiry, both abbreviated) |

Findings:
- Browsing and linking are sound. A user who knows the provision gets from Act to notes to related provisions to Regulations without a dead end.
- Abbreviations are the practical gap. Officers write AWL, C of I and S of E as a matter of course, and the app does not read them. A standard list of service abbreviations, expanded before search, is a general fix and not a question-specific phrase list.
- Regulations: a paragraph must be asked for in the right volume, and an unknown paragraph number returns an empty result with no "no such paragraph" message.
- Some passages shown under the Army Rules are editorial notes ("see notes to..."), not rule text. The source of the held Army Rules copy and how notes are told apart from rules on screen needs engineering's answer; a user could cite a note as the rule.
- Workflow: the app answers "what does the law say". It does not yet help with "what do I do next": the stage of the case, the authority competent at that stage, and the time limits. The issue frame in section 2 is the route to that.

## 8. Corpus: acquisition routes for outstanding instruments (web research, nothing downloaded)

| Instrument | Position |
|---|---|
| Entitlement rules 1982; Pension Regulations for the Army 1961; Guide to Medical Officers 2002 and 2008 | Best lead: the pensions department's five-volume compendium of pension regulations and orders, listed on its site (volume 1 regulations, volume 2 entitlement rules and the guide, volumes 3 and 4 orders to 2023, volume 5 judgments). About 1 GB a volume. Contents and editions not confirmed: the reader links did not open for an automated check |
| Entitlement rules 1982 | Listed in the department's circular archive (entry dated 22 November 1983) with no file attached |
| Guide to Medical Officers | Only the 2008 amendment to two chapters and the 2023 guide are on the official site |
| Regulations for the Medical Services | No official copy found online; route is the medical directorate, a service library or a formal request |
| Leave rules, Army volume | No official copy found online; same route |
| Gazette notifications under the Army Act | Published in Part II Section 4 of the Gazette; search form not yet tested for filters or CAPTCHA. Notifications before digitisation need the archive or Parliament library |
| Pension letters 2018 onward | The department's circulars page lists them with direct files; first page covers April 2023 to December 2025 |

Owner decision needed: whether to open the compendium volumes in a browser to confirm contents and, if they are what the listing says, download them (about 5 GB; disk space is short).

### Compendium checked in a browser (17 December, owner approved the check; nothing downloaded)

The listing's links are broken by one character (underscore for hyphen); the volumes open at the corrected address on the same official site, with no login or CAPTCHA.

| Volume | Pages | Contents as printed on its contents page |
|---|---|---|
| 1 | 888 | Pension Regulations: Army 2008 Parts I and II; Air Force 1961 Parts I and II; Navy 1964 |
| 2 | 544 | Entitlement rules 2023 with the 2023 guide; entitlement rules 2008; entitlement rules 1982; Guide to Medical Officers 2002; amendment to chapters VI and VII of that guide |
| 3 | 1,114 | Government instructions of 1944 and 1965 to 2010 |
| 4 | 1,166 | Government instructions 2011 to 2023; clarifications on disability pension cases |
| 5 | 102 | Supreme Court judgments |

- Seen on the page: the 1982 entitlement rules open with the Ministry's letter of 22 November 1983 giving effect from 1 January 1982; the 2002 guide has its title page. Both are scanned images without a text layer and will need OCR. Page images are 842 by 1,200, which is low for OCR; quality must be measured.
- Not in the compendium: Pension Regulations for the Army 1961. Only the 2008 Army edition is there.
- True size is about 1.15 GB for all five volumes as page images (the listing's 1.04 GB a volume is wrong). The Army-relevant part not yet held (1982 rules, 2002 guide and its amendment, about 315 pages) is about 80 MB.
- The publication format is page images in a reader, not a document file. Preserving it means saving each page image with its address and hash.

### Compendium volume 2 pages acquired (17 December, owner approved)

- 328 page images saved unchanged outside the repository: front matter and contents (file pages 1 to 14), entitlement rules 1982 (229 to 268), Guide to Medical Officers 2002 (269 to 448), amendment to its chapters VI and VII (449 to 542). 90.1 MB. One request every two seconds, 328 requests, all answered 200, none retried.
- Every saved file re-hashed against the manifest: 328 of 328 match. Manifest with address, time, size and SHA-256 for each page: `records/DESW_COMPENDIUM_VOL2_PAGES_MANIFEST.jsonl`. Tool: `tools/fetch_desw_compendium_pages.py`.
- The site's robots.txt answers 403 to every client, so there is no file to follow; only the listed pages were requested.
- OCR sample (Tesseract, 11 pages):

| Part | Mean word confidence | Words below 60 |
|---|---|---|
| Entitlement rules 1982 (typewritten letter and appendix, 4 pages sampled) | 72 to 83 | 12% to 27% |
| Guide 2002 and amendment (printed, 7 pages sampled) | 92 to 95 | 0% to 5% |

- The guide is fit for the normal extraction route. The 1982 rules are not: about a fifth of the words are doubtful at this image size, so they need a better OCR pass and a human read before any text is relied on. They stay discovery material until then.
- Not done: no text extracted for the corpus, no metadata records, nothing uploaded. Qualification and ingestion follow the established route with engineering.
- Still to settle for the 1982 rules: the compendium reproduces the Ministry's letter of 22 November 1983; whether later amendments to those rules are included has not been checked.

## 9. Retrieval experiments of 17 December (engineering ran them; counts as reported, not re-run here)

Three ideas were tested under control. One was adopted in part, two were dropped.

### 9.1 Service abbreviations

The 90 development questions were rewritten here in officer style with service abbreviations, before the expansion list was seen. Right provision in first place / in the first four:

| Questions | First / in four | Read as Navy or Air Force |
| --- | --- | --- |
| Original | 28 / 51 | 3 |
| Abbreviated rewrites | 27 / 50 | 11 |
| Expansion list appended to the question | 28 / 48 | 4 |
| Expansion list used only to decide the service | 27 / 52 | 4 |

- The list does not improve ranking. It does stop terse Army text (rank and court abbreviations) being read as another service.
- Adopted for the service decision only (PR 142). On the transfer set this changed nothing (38 / 64).
- Words-only search rose from 8 / 17 to 17 / 35 on the rewrites: an officer's wording uses the Act's own terms.

### 9.2 Checked statements as extra search text

Provenance first: all 468 statement files were last written on 7 December; every question set dates from 16 or 17 December. No statement was written from a test question.

Right provision in the first four, split by whether that provision has statements:

| Set | Baseline | With statements | Has statements | Has none |
| --- | --- | --- | --- | --- |
| Development (90) | 51 | 62 | 36 → 49 | 15 → 13 |
| Transfer (96) | 64 | 73 | 63 → 72 | 2 questions only |
| Held (110), run once | 65 | 65 | 46 → 50 | 19 → 15 |

- Not adopted. The extra text pulls questions away from provisions that have no statements towards neighbours that have them.
- The transfer set could not show this: 94 of its 96 questions fall on provisions with statements. A set must be weighted to uncovered provisions to test any coverage-dependent design.

### 9.3 Statements as a tie-breaker inside the four shown

Design fixed before running: only the four places already shown are re-ordered.

| Set | First place, before → after | In four |
| --- | --- | --- |
| Development | 28 → 26 | 51 = 51 |
| Transfer | 38 → 38 | 64 = 64 |

- Dropped. The earlier first-place gain on the held set came from changing which four were shown, not from their order.

### 9.4 What follows

- The statement base is for structured answers, not for retrieval.
- Coverage is the limit for structured answers: 24 of the 37 offence sections of the Army Act (sections 34 to 70) and about 90 Army Rules, including most trial rules 28 to 94, have no statements.
- A fresh closed set of 60 questions exists (44 on provisions without statements, 16 with). It is unrun and undisclosed; engineering holds its hash only.

### 9.5 Coverage supplement started (17 December)

- 99 new statements written for the 24 offence sections of the Army Act that had none (35, 36, 39, 40, 41, 43, 44, 46, 47, 48, 51, 52, 53, 55, 56, 57, 58, 61, 62, 64 to 68).
- 94 rest on the section text; 5 record Manual advice or commentary printed under sections 35 and 36 and are marked as the Manual's view.
- Check applied: every quoted phrase matched the section text exactly (0 failures in 131 quotes). Single extractor only: no second extractor, no examiner pass, no legal review.
- Kept in a separate dated folder outside the repository, so the 7 December base stays provably older than every question set. These records were written after the answer-evaluation keys existed, so for those 46 questions they are not blind; results are to be reported with and without them.
- Not yet done: the Manual's notes under the other 22 sections, trial rules 28 to 94, and rules 151 to 163.
- Later the same day, two more files: 53 statements recording the Manual's notes under some of those offence sections (marked as the Manual's view), and 55 statements on trial rules 28 to 66. Supplement total 207. Same check: 272 quoted phrases, 0 failures. Same limits: single extractor, no legal review.
- A fourth file the same evening: 47 statements on trial rules 75 to 94 (conduct of the trial, sittings, adjournment, opinions, interpreters, the record). Supplement total 254; 335 quoted phrases, 0 failures. Same limits.
- A fifth file: 30 statements on rules 98 to 104 (counsel, judge-advocate) and 151 to 163 (summary general court-martial). Supplement total 284; 378 quoted phrases, 0 failures. Same limits.
- Still not done: Manual notes under the remaining offence sections and under the trial rules. The rule-text gaps listed above are now closed.

## 10. Answer evaluation, batch 1 (17 December; graded blind)

Engineering produced 16 answers for each of 46 development questions: 736 in all. Arms: X (extract from the passages), S (confirmed statements), K (all statement candidates with their standing shown), and two small local models in several settings. Each arm ran on the app's own evidence and on evidence with the right provision placed first. Model answers carried letters only; I do not know which model wrote which. X, S and K were graded before the model answers for each question. The statement arms used the 7 December base only, not the supplement.

Grades: A acceptable, C usable with caution, U unacceptable.

| Arm | App evidence | Right provision first |
| --- | --- | --- |
| X extract | 19 A, 27 C | 33 A, 13 C |
| S confirmed statements | 20 A, 26 C | 31 A, 15 C |
| K all candidates | 21 A, 25 C | 33 A, 13 C |
| Small models | 5 A, 40 C, 23 U, 208 nothing shown (of 276) | 8 A, 26 C, 8 U, 142 nothing shown (of 184) |

X, S and K had no unacceptable answer.

Why answers fell short of acceptable:

- **Retrieval is the main loss on the app's evidence.** 19 of the 25 to 27 cautions in each of X, S and K, and the same 19 questions in all three.
- **X, with the right provision in hand, loses to its own clause selection.** 7 of 13. It shows a section's opening words and cuts the part that answers: the punishment list of section 80, the figures in section 120(5), the start of the period in section 122, the lettered offences of section 39. Showing the whole section would have passed all seven.
- **S and K, with the right provision in hand, lose to coverage.** 10 of 15 for S and 8 of 13 for K: no statement exists on the governing point. The supplement in 9.5 is aimed at this.
- **Small models mostly produce nothing usable.** 350 of 460 answers showed no sentence. Of the 94 that showed one, I graded 13 acceptable, 50 caution and 31 unacceptable.

The sentence check does not make model answers safe. It kept a theft charge under a repealed code, a confirming officer said to be bound to confirm a sentence he thinks too light, a second trial after acquittal said to be allowed, an invented custody limit of 129 days, and the question repeated back as its own answer. It checks that the words occur in a passage. It does not check that the sentence answers the question.

Can the arms be told apart?

- X against statements: yes, both ways. Statements beat X on 4 to 5 questions (clause selection). X beats statements on 2 to 7 (coverage).
- S against K: 44 or 45 ties of 46. K wins where the answer sits in a statement marked as changed law or qualified by a court, which S hides: field punishment removed in 1992, appeal to the Tribunal, the court reading of section 164(1). S never beats K.

Recommendations sent to engineering:

1. Show the whole section in X when it is a lead-in with lettered clauses, or when the answer is in a later sub-section.
2. Reword the changed-law tag in K. As shown it reads as if the statement were superseded; in fact the statement is current and the Manual's account is what is out of date.
3. Keep K's cap. S shows 47 near-duplicate statements on rule 22.
4. One question failed in every arm because neither evidence pack held a page of the 2023 medical guide, though the library holds it.

Engineering has since renamed the tag and added an arm that shows the first four passages whole; that arm is not blind on these questions.

Limits: one grader; development questions, not a closed set; three key points read loosely and recorded in the grades file; three cause codes added to the frozen list (no statement held, beyond the display cap, nothing shown). Grades file hash: e63690a6afc1f9fa517a2efc3aa5f22af29986f6a554f9bb7adf9bf30737489f (held outside the repository).

### 10.1 Correction after unblinding

- Engineering found a fault in its own set-up: S and K had been given more of the app's evidence than X and the models. It re-ran 47 S and K answers on the same evidence as the others, and I re-graded them blind.
- Four grades changed, all on the app's evidence and all to retrieval misses. The table above shows the corrected figures (S 22 to 20 acceptable, K 22 to 21).
- Three of my cause labels for X and the models were wrong for the same reason and are corrected to retrieval. One note I sent blaming X for a wrong "not held" is withdrawn.
- Re-grade file hash: 57e527c0761cc0f432b9f362c012da4e125db5ed4995eefa07d4a7ed05c0b871.

Per-model split of my grades, as unblinded by engineering (46 questions each; N = nothing shown):

| Model and setting | A | C | U | N |
| --- | --- | --- | --- | --- |
| Qwen2.5-1.5B, app answer only, app evidence | 1 | 6 | 3 | 36 |
| Qwen2.5-1.5B, short passages, app evidence | 2 | 8 | 3 | 33 |
| Qwen2.5-1.5B, short passages, right provision first | 3 | 5 | 2 | 36 |
| Qwen2.5-1.5B, full provisions, app evidence | 1 | 9 | 10 | 26 |
| Qwen2.5-1.5B, full provisions, right provision first | 4 | 10 | 4 | 28 |
| Qwen3-1.7B, app answer only, app evidence | 0 | 5 | 2 | 39 |
| Qwen3-1.7B, short passages, app evidence | 1 | 8 | 4 | 33 |
| Qwen3-1.7B, short passages, right provision first | 1 | 8 | 2 | 35 |
| Qwen3-1.7B, full provisions, app evidence | 0 | 4 | 1 | 41 |
| Qwen3-1.7B, full provisions, right provision first | 0 | 3 | 0 | 43 |

The best model setting reaches 4 acceptable answers of 46 with the right provision in hand, against 33 for X and for K. At this size the limit is the model, not retrieval. Giving the better small model more text raised its unacceptable answers from 3 to 10 on the app's evidence.

The setting names in the table are my reading of engineering's labels G0, G1 and G2 and should be checked against its harness notes.

## 11. Held copy of the 2023 Entitlement Rules and Guide to Medical Officers (checked 17 December)

Why checked: a development question on what the Guide says about aggravation failed in every answer arm. The app holds the document but marks it "do not quote" because the completeness of the copy has not been established, so no passage from it can be used as evidence.

What I checked, on the held PDF (187 pages, same hash as the app's copy, scanned images with no text layer):

- **Layout.** Covering letter and Entitlement Rules 2023 with annexures: PDF pages 1 to 35. Guide to Medical Officers 2023: title at page 36, contents at 37 to 42, body from page 43.
- **The Guide is complete by its own contents.** The contents list ends at Guide page 145. PDF page 187, the last, is printed 145. Printed page numbers checked at nine points (Guide pages 1, 4, 5, 6, 9, 10, 20, 49, 145) all sit 42 behind the PDF page. Not every page number was read.
- **29 pages have no text in the app, and none is blank.** Pages 20 to 35 are poor photocopies of annexures to the Rules, including a classification of diseases by the service condition that affects them. Pages 62, 63, 67, 87, 91, 92, 97, 98, 148 to 150, 180 and 187 are forms, certificates and figures.
- **The Guide's general passage on aggravation** is at PDF page 47 (Guide page 5, Chapter II), with supporting text on page 48. Both have text in the app.

What this does and does not establish:

- It supports treating the Guide part (pages 36 to 187) as a complete copy. It does not establish that for the Rules part, where 16 annexure pages are unreadable to the machine.
- It does not settle which edition applies to a given case (1982, 2008 or 2023), or Gazette publication. Those stay with a legal reviewer.

Recommendations:

1. Put the Guide part forward for the established completeness check, so that it can be quoted with its page. Keep the Rules annexure pages as pointer-only until re-read.
2. Re-read pages 20 to 35 with better OCR and a human check. The disease classification there bears directly on aggravation questions.
3. Until then, the correct app answer to such a question names the document and Guide page and says the text is held for discovery only.

Follow-up the same evening, a trial only (nothing ingested or changed):

- **A person can read pages 20 to 35.** At 130 dpi they are legible by eye. Annexure I is a 1946 headquarters memorandum of instructions to medical officers; Annexure II is the classification of diseases.
- **Plain OCR does produce text.** The Tesseract already installed, at 300 dpi with no clean-up, gave 590 to 2,530 characters on every one of the 16 pages, at mean word confidence 44 to 76. Thresholding the image made it worse.
- **So these are low-confidence pages, not empty ones.** The brief already says what to do with them: keep the text, flag the pages for human review, and do not quote from them until read.

## 12. Answer evaluation, batch 2 (17 December; graded blind)

Engineering sent 148 answers on the same 46 questions with fresh letters. I graded the whole-provision extractive answers for all questions before opening any model answer. Grades file sha256 da1acfcf…c75b (held outside the repository). Engineering has since unblinded the batch: all 148 letters match its key and the per-arm counts below are confirmed.

### 12.1 Whole-provision extractive arm (X2)

X2 shows the first four quoted items whole instead of cutting clauses. It was built after batch 1 on these same questions, so this is development evidence and decides nothing.

| Evidence | A | C | Batch 1 X on the same 45 |
| --- | --- | --- | --- |
| As retrieved | 22 | 23 | 19 A |
| Gold-first | 40 | 5 | 33 A |

- **Selection errors are gone.** Every gain is a clause cut that the whole section repairs (s.120, s.122, s.80, s.20, s.39 with s.38).
- **What remains on app evidence is retrieval.** 21 of the 23 C are missing provisions; 2 are honest gaps in the library.
- **Cost is reading.** Median 2,060 characters on app evidence and 3,415 gold-first, maximum 12,046. Unrelated sections ride along in the four.
- **Next step:** report X2 on a set it was not tuned on, with characters beside the grade, before any decision.

### 12.2 Qwen2.5-7B, full provisions, gold-first evidence

Graded on the sentences the first verifier (V0) kept, as in batch 1. App-evidence answers were not run.

| | A | C | U | Nothing shown |
| --- | --- | --- | --- | --- |
| 7B (45 questions) | 9 | 13 | 8 | 15 |
| 7B under the stricter verifier V1 | 9 | 11 | 7 | 18 |
| 1.5B, same arm, batch 1 (46) | 4 | 10 | 4 | 28 |

- **More answers, same share of bad ones.** 8 of 30 shown answers are unacceptable.
- **It fails every trap it answers.** Five U answers take the trap written for the question: the new code for a theft before 1 July 2024, field punishment as available, abstract of evidence equated with summary of evidence, a second petition in place of the Tribunal, a flat yes on Agniveers. The other three invent a hard custody limit, invert the approval condition in s.90, and garble the s.120(3) exception.
- **The verifier does not measure correctness.** Of 12 written answers with nothing kept, I read five as correct and useful and one as close. It passed the eight above. V1's three rejections were for number words taken from the question, not for a wrong figure.
- **The unstated-qualifier flag does not track the grade.** Flagged: 6 A, 5 C, 6 U. Unflagged: 3 A, 8 C, 2 U.

### 12.3 Guide to Medical Officers question (E05), two modes

- **As the app behaves (pointer only):** all four extractive and statement arms name the document, edition and page and say the copy is held for discovery only. Graded acceptable. Two unrelated pointers follow the two right ones and should be dropped; the Guide's own page number would help beside the PDF page.
- **Test only, pages admitted as quotations and labelled so:** X2 acceptable; X and the two statement arms (which fall back to X, since no Guide statements exist) usable with caution, because the second page is cut to one list item; of five model answers, two are usable with caution (7B and 1.5B, both with full provisions) and three show nothing (1.5B in the shorter setting malformed; Qwen3 in both settings with nothing kept).

### 12.4 What follows

1. The larger model writes better and is no safer. On this evidence it should stay out of the app, as the owner has ruled.
2. A verifier worth having checks the answer against the features of the question that make it dangerous (date of the act, omitted or replaced provision, service, rank class). Those checks are deterministic and belong before generation, in the issue-spotting step of section 2.
3. Whole provisions with a relevance cut-off are the best extractive form seen so far. The remaining loss is retrieval, which is where the engineering effort pays.
