# Knowledge construction record: ten procedure sets and the pipeline that built them

**Date:** 7 December 2026. **Status:** research candidates only. Every candidate carries `legal_validation: NONE`. "AI-reviewed" means two AI readers and a program found no open defect; it does not mean the statement is correct law. No Legal Reviewer is appointed. AUTH-LEDGER stays at v0.

## 1. Where the sets stand

| Set | Total | Active | No open finding | Corrected | Queued for legal review | Retired as duplicate | Typed links |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Arrest and custody (pilot) | 66 | 66 | 37 | 22 | 7 | 0 | 40 |
| Hearing of charge, summary of evidence (pilot) | 124 | 117 | 58 | 49 | 10 | 7 | 83 |
| Summary court-martial (pilot) | 182 | 162 | 106 | 46 | 10 | 20 | 73 |
| Summary powers and punishments | 222 | 201 | 152 | 27 | 22 | 21 | 196 |
| Court of inquiry | 138 | 129 | 88 | 27 | 14 | 9 | 131 |
| Administrative action and discharge | 195 | 182 | 124 | 35 | 23 | 13 | 187 |
| Limitation and jurisdiction | 204 | 184 | 143 | 30 | 11 | 20 | 188 |
| Civil offences and concurrent jurisdiction | 127 | 107 | 62 | 33 | 12 | 20 | 113 |
| Evidence and procedural safeguards | 360 | 292 | 208 | 67 | 17 | 68 | 262 |
| Post-trial review, petitions and remedies | 284 | 244 | 161 | 64 | 19 | 40 | 209 |
| **All** | **1,902** | **1,684** | **1,139** | **400** | **145** | **218** | **1,482** |

- Every active candidate passes the deterministic checks, and all ten public manifests pass `check_manifests.py` with no violation.
- No candidate is left in the "extracted, not reviewed" state. The 335 candidates of the earlier round are now 345 active, 27 retired, 27 queued.
- Nothing was deleted. Retired candidates remain with their state and survivor. Each private candidate file keeps an append-only revision log and the previous revision file.
- Public files (`pilot_*/candidates.json`, `stage_*/candidates.json`) hold statements only where they rest on public law. Statements derived from the manual are held in the private store and appear in Git as topic label, locator, hash and state.

## 2. The pipeline as run

| Step | Who | Output |
| --- | --- | --- |
| 1. Source bundle | program | provisions for the stage with definitions, provisos, related provisions, cross-referenced rules, held judgments naming them; a list of what could not be located |
| 2. Extraction | two independent AI extractors (Opus, Sonnet) | candidates with exact quotes and locators; their own missing-source and open-question lists |
| 3. Evidence check | program | quote is in the named unit or on the named line; modality and basis rules; manual wording limit; link form. Failures are held back |
| 4. Merge | program | paired candidates, recorded disagreements, capture-recapture estimate |
| 5. Duplicate and conflict scan | program | lexical groups and conflict signals (a floor) |
| 6. Resolver | AI (Opus) | one proposal per open item: amend, retire as duplicate, keep, escalate, add |
| 7. Examiner | different AI model (Sonnet), reasons hidden | accept, accept with change, reject; link rejections; own findings |
| 8. Apply | program | applies only accepted proposals that still pass step 3; everything else goes to the human queue |
| 9. Headnote scan | program (new) | judgment quotes that sit in a reporter's headnote |
| 10. Seeded tests | AI seeder and blind reviewer, program scoring | planted semantic errors and planted omissions (run on one set) |
| 11. Human queue | none appointed | 145 candidates waiting |

## 3. Measurements

### 3.1 Extraction (seven new sets)

| Set | A | B | Paired | Share of A also found by B | Share of B also found by A | Merged | Open disagreements | Held back by checker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Summary powers | 157 | 164 | 74 | 0.47 | 0.45 | 214 | 30 | 33 |
| Court of inquiry | 110 | 102 | 69 | 0.63 | 0.68 | 131 | 20 | 12 |
| Administrative discharge | 117 | 130 | 75 | 0.64 | 0.58 | 144 | 34 | 28 |
| Limitation and jurisdiction | 127 | 168 | 79 | 0.62 | 0.47 | 200 | 29 | 16 |
| Civil offences | 95 | 92 | 58 | 0.61 | 0.63 | 118 | 19 | 11 |
| Evidence and safeguards | 258 | 299 | 187 | 0.73 | 0.63 | 357 | 81 | 13 |
| Post-trial | 232 | 196 | 125 | 0.54 | 0.64 | 282 | 45 | 21 |

Two extractors reading the same bundle found the same statement only about half to two-thirds of the time. Within pairs they agreed on modality in 71% to 87% of cases and on the verdict label in 58% to 80%. One extractor is not enough, and two do not exhaust the bundle.

### 3.2 Consolidation (all ten sets)

| Measure | Value |
| --- | --- |
| Resolver proposals examined | 1,081 |
| Candidates amended | 423 |
| Retired as duplicates | 218 |
| Added (material clause not covered), including 50 on newly addressable rules | 121 |
| Legal questions escalated | 35 |
| Proposals the examiner rejected (resolver and examiner disagree) | 45 (4.2%) |
| Further defects the examiner found on candidates the resolver had passed | 83 |
| Typed links the examiner rejected | 149 |
| Duplicates found by the lexical program, against those found by reading | about one in ten |

The examiner accepted most proposals but changed about one in eight before accepting. Its 83 own findings are the more important number: a resolver that reads a whole set still passes defects that a second reader catches.

### 3.3 Seeded tests (court of inquiry set)

| Test | Result |
| --- | --- |
| 24 planted semantic errors (dropped condition, wrong actor, changed number, swapped modality, wrong scope); every planted candidate still passed the program | program found 0 of 24 |
| Blind AI reviewer on the same set | 24 of 24 on a lenient reading, 23 of 24 strict; no flag on 96 unplanted candidates |
| Planted omissions inside the bundle | 3 of 3 found |
| Planted omissions outside the bundle | 0 of 5 found |
| Real gaps named by the reviewer beyond those planted | 5 |

The program proves a quote exists; it cannot tell that a statement misreads it. A blind reviewer catches planted errors of the kinds tried. Nobody notices what the bundle itself left out, so bundle construction decides completeness. The seeder and reviewer are one model family, and planted errors are easier than natural ones, so the 24 of 24 overstates real detection.

### 3.4 Headnote quotes

Two resolvers reported judgment quotes taken from the reporter's headnote of older Supreme Court reports. A new scan (`headnote_scan.py`) checked 781 judgment quotes on active candidates: 9 were in a headnote, all in the two sets then awaiting examination, and all were replaced by the corrections. After consolidation the scan finds none. About 230 quotes are in texts where no headnote can be detected by program.

### 3.4a Statement wording scan

The wide disclosure scan was re-run on this round's files before push. It flagged two public manifests at sentence length. A new scan (`statement_wording_scan.py`) compares every public statement with the full private manual text, after removing wording found in held Acts, rules and regulations. Five of about 1,400 public statements shared a run of 13 to 16 words (AC-32, HC-122, SC-168, AD-038, LJ-201). Their statements are now withheld from the Git copy (`knowledge_lib/WITHHELD_STATEMENTS.json`; the sanitiser reads it) and remain in the private store. Three of the five were already in pushed history from the earlier round at that length; history is left as it is under the owner's decision. The evidence checker's own wording limit uses the unit index, which is narrower than the full manual text; this scan closes that gap and should run before every commit of manifests.

### 3.5 Cost and time

Figures are those reported by the agent harness. Agents' own time estimates were found unreliable and are not used.

| Step | Tokens per run | Wall time per run |
| --- | --- | --- |
| Resolver, one set (68 to 214 proposals) | 260,000 to 345,000 | 13 to 17 min |
| Examiner, one set | 300,000 to 355,000 | 13 to 17 min |
| Seeder | 97,000 | 1.5 min |
| Blind reviewer (120 candidates) | 193,000 | 5 min |
| Supplementary extraction (7 rules, 50 candidates) | 193,000 | 8 min |
| Deterministic steps, one set | none | under 1 min |

Two runs reported far fewer tokens (about 85,000 and 114,000) for the same kind of work; those figures are probably incomplete. Extraction-agent usage for the seven sets was not retained in this record. Review (resolver and examiner) costs roughly 650,000 tokens and 30 minutes per set, or about 3,000 tokens per candidate reviewed.

Unresolved per set after the pipeline: 7 to 23 candidates queued; 22 to 27 missing sources; 24 to 87 open questions (`stage_*/STAGE_RECORD.json`).

### 3.6 Reviewer diversity

Extractors, resolver and examiner are two models of one vendor. Resolver and examiner are different models, and the examiner does not see the resolver's reasons. Models of other vendors were not used: sending manual-derived text to another service is not compatible with source custody. A local model could review the public-law candidates on this machine; section 4 of `D_local_models/LOCAL_MODEL_RESULTS.md` reports what the tested models can and cannot do. Agreement between these readers is not legal correctness.

## 4. What the sets show (public law only; for the Legal Reviewer)

Each line states what held text shows or where held texts conflict. None is a conclusion. Manual positions are referred to only as "the manual differs".

**Summary powers.** Section 85 allows reprimand to a JCO since 1992. Held rule 26(1) prints "twenty for hours". Regulations for the Army paragraphs on scales of punishment are not held.

**Court of inquiry.** Rule 180 is treated as mandatory once character or military reputation is affected (2013), and breach bars reliance on the inquiry. Rule 184(2) gives a right to copies subject to an exception for the Chief of the Army Staff; held rule 184(1) prints "prosecution on defence" and rule 185(2) "loss of theft". Section 89(1) says "half squadron" where rule 185(1) says "squadron". Rule 186 cannot be quoted because rule 187 is not located in the held text.

**Administrative action and discharge.** Held rule 13 table is garbled. The 1988 Army Headquarters procedure, central to the 2015 Supreme Court decision, is not held. Finality of a summary court-martial finding: 2015 and 2020 decisions conflict. Rule 13A as reproduced by the Supreme Court in 2006 adds the Military Secretary; the held text does not. Rule 16A: the text described in a 1991 decision differs from the held text; rule 16A(5)(c) and rule 16B(2) are garbled as held.

**Limitation and jurisdiction.** Sections 122 and 123(2) were substituted and section 127 omitted by Act 37 of 1992, which is not held with its transitional provisions. Courts differ on whose knowledge starts time under section 122(1)(b), on who is a "person aggrieved", and on whether trial commences at the convening order or at assembly. A stay obtained by the accused and later vacated: 2001 and 2010 decisions point different ways. Summary court-martial without reference under section 120(2): treated as going to jurisdiction (1991, 2016, 2019), with reasons required from 5 July 2016. Held section 3(xxi) is garbled.

**Civil offences and concurrent jurisdiction.** When the section 125 choice may be made is unsettled (1968, 1987, 2009, 2012 decisions). Held section 69(a) still says "transportation"; the provision that read it as life imprisonment (IPC section 53A) was repealed on 1 July 2024 and no held BNS provision repeats it. Whether a court-martial may go below a sentence fixed by civil law under section 69(a) is open. The 1978 Adjustment of Jurisdiction Rules are not held; whether they continue under BNSS section 521 is open. Decisions before 1992 reason partly from section 127.

**Evidence and safeguards.** Army Act section 133 still names the Evidence Act 1872. Held BSA section 138 reads "corroborated" where Evidence Act section 133 reads "uncorroborated"; held BSA section 131 reads "when". Held rule 23(3) appears to lack "not"; rule 33(6) prints "forty-eight days"; rule 34(1) prints "less that ninety-six hours". Rule 58(2) lets the accused give sworn evidence. Whether rule 149 can save a finding after a breach of rule 34 (2009 decision) is open. Section 132(1) on majority decisions is subject to sub-sections (2) to (4).

**Post-trial.** Revision and non-confirmation: 1985, 1998 and 2001 decisions conflict on whether the confirming authority is bound and whether retrial is open. Petitions: rule 201, not section 164(2), reaches a summary court-martial; rule 202 appears to leave no prescribed officer able to annul one. High Court writ against Tribunal orders: the 2023 three-judge decision disapproves the 2015 decision, with a caveat. Held AFT Act section 22(1)(b) and (c) look truncated, and the rule fixing time for section 15 appeals is not held. Section 169(1) makes the place-of-imprisonment direction mandatory. Rule 170 is not located by the parser.

**Pilots (unchanged from the earlier record):** rule 23(3) conflict; section 169 default custody; rule 22 and the 2016 reasons requirement.

## 5. Missing sources (consolidated)

1. Regulations for the Army, authenticated edition: about 60 paragraphs relied on across the sets. Custodian requirement (owner decision).
2. Army Rules: appendices and forms (the held text has none); authenticated text and amendment history of rules 13, 13A, 15A, 16A to 16C, 22, 23, 26, 33, 34, 58, 68, 96, 97, 147, 182, 184, 185; rules 84, 170, 172 to 176 and 187 are not located by the parser.
3. Army (Amendment) Act 1992 with commencement and transitional provisions; pre-1992 text of sections 122, 123, 127.
4. Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules 1978 and predecessors.
5. Armed Forces Tribunal rules on time for appeals; authentic AFT Act section 22.
6. Gazette notifications: sections 2, 6, 9, 70(c) of the Army Act; commencement of BNS, BNSS, BSA; authentic BSA sections 131 and 138. The e-Gazette is reachable again at the TLS level but its robots file returned HTTP 503 (acquisition addendum 2).
7. Judgments: Ram Sarup (1964), Kukrety (1985), Sodhi (1991), Pahwa (1994), Inder Jit Kumar (1997), Santra (2009), Dinesh Prasad (2012), Grewal (2014), Jasbir Singh (2022), the 2017 review order in Vishav Priya Singh, and others listed per set.
8. Army Headquarters letter of 28 December 1988; Army Orders and policy letters named by courts (out of crawl scope; Admin upload route).

Nothing was asserted from a source that is not held.

## 6. Open items that remain

- **145 candidates in the human queue**, by reason: escalated legal question 35; resolver and examiner disagree 45; examiner's own finding 83 (some candidates have more than one reason). They need a Legal Reviewer. They are excluded from "no open finding" counts.
- **Cross-set duplicates.** The program finds 79 duplicate groups (179 candidates) and 101 pairs with a conflict signal across the ten sets (`CROSS_STAGE_DUPLICATES.json`). Sets overlap by design (for example section 122 appears in three). These are not yet resolved: the next round should consolidate across sets with the same resolver and examiner method, keeping one carrier per statement.
- **Links.** Examiners read all replaced link lists and a sample of the rest; 149 were rejected. Unread links are probably wrong at a similar rate (16% in the reviews that counted).
- **Evidence set, lower-priority candidates.** About 70 non-mandatory candidates were compared with their own quotes only, not with the full provision.
- **One known tool gap, fixed during the round:** link rejections on newly added candidates were not applied by the first version of `apply_corrections.py`. The two supplements were re-applied. One such rejection in the first court of inquiry consolidation was not re-applied.
- **Next modules** (not started): absence and desertion; offences chapter by chapter; pay, deductions and forfeiture; general and district court-martial procedure.

## 7. Files

- Per set: `pilot_*/` and `stage_*/` with `candidates.json`, `BUNDLE_MANIFEST.json`, `EXTRACTOR_AGREEMENT.json`, `VERIFICATION.json`, `DUPLICATES_AND_CONFLICTS.json`, `CONSOLIDATION_REPORT.json` (and `_SUPPLEMENT`), `STAGE_RECORD.json`.
- Across sets: `CROSS_STAGE_DUPLICATES.json`, `HEADNOTE_SCAN.json`, `DISCLOSURE_ASSESSMENT_WIDE.md`.
- Tools and briefs: `knowledge_lib/` (briefs, schema `knowledge_candidate_manifest.v2_1`, `run_stage.py`, `verify_candidates.py`, `merge_extracts.py`, `detect_duplicates.py`, `blind_proposals.py`, `apply_corrections.py`, `headnote_scan.py`, `seed_omissions.py`, `score_seeded_review.py`, `stage_record.py`, `check_manifests.py`, `test_verifier.py`).
