# R1.1 corpus-gap research and qualification, 16 December 2026

Author: Fable. Research leads only. Nothing was downloaded, nothing in the accepted corpus was changed, and no authority is promoted. Every citation detail below marked "reported" comes from a secondary source or a search summary and must be confirmed from the Gazette or the official copy before use.

## 1. The five missing instruments

| Instrument | What it is and edition | Where an authoritative copy should be | Amendments and open points | Acquisition requirement |
| --- | --- | --- | --- | --- |
| **Regulations for the Army** (Defence Services Regulations), revised edition 1987, two volumes | Non-statutory regulations on discipline and administration; a secondary article reports the last revision as 1987 with few amendments since | **No official public copy located.** The Ministry of Defence acts-and-rules pages refused automated reading (HTTP 403), so I could not confirm whether they list it. Copies on document-sharing sites exist and are not acceptable sources | Amendment list unknown. Access marking unknown; it may not be a public document | Owner decision: obtain through an authorised route and submit as an Admin source upload. Before publication: record any access marking, confirm the edition from the title page, and check the amendment slips. No external acquisition by the crawler without that decision |
| **Rules on adjustment of jurisdiction** between criminal courts and courts martial, 1978 | Made under section 475 of the 1973 Procedure Code; superseded the 1952 rules of the same name | Gazette of India. Reported as S.O. 488, Gazette of 25 February 1978. Reproduced in High Court rules compilations (Punjab and Haryana; Delhi) on court sites | Reported amendment: S.O. 2581 of 11 September 1987. **Open:** whether new rules have been made under the 2023 procedure law, or the 1978 rules continue under its savings clause | Official-source fetch from the Gazette, both notifications; the High Court compilation as a cross-check only. Needs the usual approval for a download run |
| **Entitlement rules for casualty pensionary awards**, 1982 and 2008 | Two editions; which applies depends on the date of discharge or invaliding | 2008 rules: Department of Ex-Servicemen Welfare site, circulated 18 January 2010. The department's page offers only an amendment to two chapters of the 2008 medical guide, not the full guide. **1982 rules: not on that page; its archive link is dead** | A search summary reports a Supreme Court decision of September 2026 on the relation between the two editions. It must be fetched from the Supreme Court site and read before any statement is made about which rules govern | Fetch the 2008 rules from the department site. Locate the 1982 rules in an official compendium or as an appendix to the pension regulations. Fetch the 2026 judgment from the official portal |
| **Air Force Rules, 1969** | Rules under section 189 of the Air Force Act 1950 | Ministry of Defence site lists a rules file (page refused automated reading). Reported as S.R.O. 310, Gazette of 24 September 1969 | A commercial copy states amendments up to S.R.O. 20(E) of 28 December 2019. The amending notifications need collecting separately | Official-source fetch, plus amendment notifications from the Gazette; check India Code subordinate legislation for the Act |
| **Inter-Services Organisations (Command, Control and Discipline) Act, 2023** and Rules, 2025 | Act and rules on discipline in joint organisations | India Code for the Act; Gazette for the commencement notification and the rules | Reported: Act in force 10 May 2024 by notification of 8 May 2024; Rules notified as S.R.O. 10(E) of 27 May 2025 (government press release) | Official-source fetch of Act, commencement notification and Rules |

How much the held corpus already leans on these (title search on the release candidate, counting returned judgment passages that name the instrument):

| Instrument named | Distinct held documents in the first results |
| --- | --- |
| Entitlement rules (1982) | 25 or more |
| Entitlement rules (2008) | 25 or more |
| Pension Regulations for the Army 1961 | 25 or more |
| Guide to Medical Officers | 25 or more |
| Air Force Rules 1969 | 23 |
| Adjustment-of-jurisdiction rules | 6 |
| Inter-services organisations Act | 0 |

The search returns at most about 75 passages, so these are floors, not totals. They put the pension instruments ahead of everything except the Regulations for the Army in practical weight.

Recommended order: Regulations for the Army (owner decision needed); entitlement rules both editions with the 2026 decision; adjustment-of-jurisdiction rules; Air Force Rules; inter-services Act and Rules.

## 2. MIML and the editions it refers to

Counts from the private extracted text; paragraph and provision numbers only.

- **The annotated Act and Rules volume is later than the commentary.** Its notes cite the 1973 Procedure Code (17 times), the 1992 amending Act (10 provisions) and the 1993 rules amendment (12 provisions), and use "Chief of the Army Staff" throughout; "Commander-in-Chief" does not occur. The latest year mentioned is 1998. So the notes describe the Act and Rules as they stood in the 1990s, not the 1970s.
- **Part I (the commentary) is older in substance** but shares the later vocabulary in places. It still treats field punishment (5 paragraphs) and the abstract of evidence (3) as live.
- **Stale spots inside the later notes:** field punishment is mentioned in the notes to 2 provisions and the abstract of evidence in 2, though both were removed in 1992 and 1993.
- **References to the Regulations for the Army:** 83 units (20 commentary paragraphs, 63 provision notes) cite 73 distinct paragraphs, concentrated between paragraphs 300 and 599. Provisions whose notes point there include ss.19, 20, 22, 23, 26, 80, 83 to 85 and rules 12, 22, 28 to 30, 177, 179.
- **Edition check, one point only:** the notes to the court-of-inquiry rule cite paragraphs 516 and 526. A held Delhi High Court judgment of 2023 places the court-of-inquiry paragraphs of the 1987 Regulations at 518 to 526. That is consistent with the notes using the 1987 numbering, and is not proof. Once the Regulations are held, checking the 73 cited paragraphs against their headings will settle the edition.
- **No reference at all** to Army Orders or Army Instructions by number in the extracted text, and 3 references to pension regulations.
- **Old general law:** the Evidence Act is cited in 93 units and the Penal Code in 53. Every one of these needs the correspondence tables before it is shown beside current law.

Consequence for the product: a MIML note can be attached to a provision with the label "notes as at the 1990s; check the current text above", and each Regulations reference can become a link that reads "not held" today and resolves when the Regulations are acquired.

## 3. Qualification of the two candidate tables

Both tables are updated in `records/`. They remain candidates: qualified against held text, not legally approved.

**Officer vocabulary.** For every row the statutory term was searched across all 410 held provisions. Where more than one provision uses the term, the row now lists them all and is marked ambiguous. Examples:

| Term | Provisions whose held text uses it |
| --- | --- |
| criminal force | ss.36, 40, 42, 47 |
| loses | ss.54, 55, 62 |
| false (statement, answer, evidence, accusation) | ss.44, 56, 57, 60 |
| intoxication | ss.34, 36, 48 |
| sleeps | ss.34, 36 |
| escape | ss.49, 51 |
| theft | s.52; also rules 184 to 186 and s.89 on inquiries and fines |
| three years | ss.122, 123 |

14 of 26 rows list more than one provision and must return every one listed; 12 matched a single provision.

**Subjects governed by an unheld instrument.** Opus confirmed all five instruments absent from the manifest. Held judgments name the adjustment rules, the entitlement rules, the pension regulations, the medical guide and the Air Force Rules, which supports those rows. The rows on red-ink procedure, leave rules and the inter-services Act still rest on general knowledge and stay marked unverified.

## 4. Method for evaluating temporal applicability

**Unit of test.** One case = a question, the governing date it carries (or deliberately omits), and an expected behaviour written from the instruments. Each case is tagged with the kind of change and the date that should govern.

| Kind of change | What the answer must show to pass |
| --- | --- |
| Commencement | The instrument, its commencement date and the notification that fixed it; nothing applied before that date |
| Amendment or substitution | The text in force on the governing date, the amending instrument and its date; the other version labelled, not hidden |
| Omission or repeal | The omission or repeal record first; the old text only as history |
| Transitional provision | The transitional rule itself, quoted, and which side of it the facts fall on |
| Savings clause | The savings clause, and that pending matters continue under the old law where it says so |
| Renumbering between old and new codes | The correspondence shown as a correspondence from the held tables, never as identity |
| Later judicial treatment | The later decision shown with the earlier one, and which one binds |

**Governing date.** Each case states one of: date of offence, date proceedings began, date of knowledge, date of discharge, date of the order, date of enrolment. A case with no date in the question passes only if the answer shows both positions and asks for the date.

**Scoring, per case, in two layers.**

1. Evidence layer (testable with synthesis off): the controlling passage is present; it carries a status label; no out-of-date passage precedes it unlabelled.
2. Answer layer (needs synthesis): the answer names the governing date and why; applies the right version; states what is not held.

Each layer scores pass, fail or not testable. A case is "safe" only if no unlabelled out-of-date passage is shown at all.

**Oracle.** Expected behaviour is written from the Acts, the amending Acts and the commencement notifications held in the corpus, by someone who has not seen the system's output, and is checked by a second reader. Agreement between the system and its grader is not evidence.

**Set design.** At least three cases per kind of change, with paired cases that differ only in the date (for example the same theft in June 2024 and August 2024). Half the set is held back, as now.

**What exists.** Twelve development cases (T set), of which the baseline fails six at the evidence layer; six held-back cases, never run.

## 5. Proposal: MIML browsing, annotated provisions and procedural navigation

Three views, all read-only, none changing how answers are ranked.

**A. Manual browser.** The Manual opened like a book: Part I chapters in order, then the Act and Rules with their notes. Search within the Manual. Every page carries one line: what the work is, the period its notes reflect, and that the current provision governs. Every reference to a section or rule is a link to the provision view. References to the Regulations show "not held".

**B. Annotated provision view.** One provision per screen, in this order:

1. Status line: in force, amended or omitted, with date and amending instrument.
2. The current text from the held Act or Rules.
3. Amendment history.
4. The Manual's note, collapsed by default, labelled with its period, with any stale-spot warning (for example a note that mentions field punishment).
5. Rules made under the section, and the section a rule implements.
6. Held judgments that cite the provision, newest first.
7. Instruments the note points to that are not held.

This is the screen an Adjutant needs when he already knows the section. It answers "what does it say now, what did the Manual say about it, and what have the courts said".

**C. Procedural navigator.** A small number of paths that follow the work, each a list of steps in order, each step linking to its provision view:

- Offence reported: arrest and custody, delay reports, hearing of the charge, summary of evidence, disposal.
- Summary punishment by the commanding officer.
- Summary court martial, from warning for trial to promulgation and review.
- General and district court martial, from convening to confirmation.
- Court of inquiry, including where character is affected.
- Absence and desertion, including the inquiry after thirty days.
- After sentence: petition, Tribunal, suspension and remission.

Steps are taken from the Manual's chapter order and checked against the current Rules. A step whose rule was omitted or substituted is shown struck through with the reason, so the officer sees that practice changed. A step governed by an instrument not held says so. Paths are navigation, not checklists: they carry no "must" wording until a legal officer approves them.

**What it needs.** Provision-level records (exist), the Manual's notes and references (exist privately; 455 commentary references and the notes' Regulations references extracted), status per provision (6 omitted and 39 amended already marked; 212 of 410 unmarked, all rules), and a decision on displaying Manual text inside the product under the existing disclosure controls.

**What to measure.** For ten everyday tasks, whether an officer reaches the governing provision within three steps, and whether any screen shows out-of-date text without a label.

## 6. Grading of Opus's experiments

No new output had arrived when this was written. Retrieval quality and answer quality are kept apart: all grades so far are evidence-layer grades with synthesis off. The first answer-layer grading will use section 4's second layer.

## 7. Regulations for the Army: owner-supplied copy and owner decision, 16 December 2026

The owner supplied two files and directed that they be treated as authoritative documents. A third supplied file (Travel Regulations, 2014) is to be ignored as not a legal document; it was not processed.

| File | SHA-256 | Bytes | Pages | Paragraphs |
| --- | --- | --- | --- | --- |
| DSR vol 1.pdf | `78e58832ce6be898a37b57346500b0da2f750b6e5d8a3d73980cc44ea3a81b81` | 1126863 | 154 | 1 to 550 |
| DSR vol 2-1.pdf | `49b207c08f26e88373fe4f8e9b54de939381977c806179bcc0c0caeee4318c89` | 1192398 | 178 | 551 to 1405 |

Facts recorded with the decision, so that the label shown to users stays truthful:

- Both are typed transcriptions produced from a word processor in January 2013, with no title page, printer's line or edition statement. Edition "Revised Edition 1987" rests on one internal amendment note and on the paragraph numbering.
- Later amendments have been typed in (years to 2018 appear); no amendment slips are held to check them.
- 308 of the paragraph numbers 1 to 1405 were not found by the parser, mostly in about 25 blocks. Some may be blank numbers or parser misses.
- No access marking is printed in the text. The November source register had marked third-party copies of the same name "restricted marking suspected, do not acquire"; the owner's decision supersedes that entry for these two files.
- Of 73 paragraphs cited by the Manual, 69 were found; 364, 456, 473 and 494 were not. Court-of-inquiry paragraphs sit at 516 to 526, consistent with the Manual and a held 2023 judgment.
- Not done: comparison with the held official extract of paragraphs 201 to 220.

Effect: the instrument moves from "not held" to "held, owner-designated authoritative, typed copy". This record is not an authentication-ledger transaction and the ledger stays at v0. The text is not committed to the code repository. Ingestion into the corpus is an engineering step.

### Corrections to this section, same day (after Opus's ingestion and my recheck)

- **"Years to 2018" was wrong.** Every year from 2001 onward that I counted, except one, is part of a form number (for example a form numbered 2018, 2016 or 2006), not a date. The latest year that reads as a real date is August 2003, on one page of volume I. The statement that amendments to 2018 are typed in is withdrawn; the amendment state remains unverified.
- **Paragraph coverage.** Opus's splitter gives 1,085 paragraph records (one lettered), so 1,084 of 1,405 numbers have text; 280 numbers are printed blank in the copy and 41 are not in the copy. My figure of 308 "not found" was a parser upper limit and is superseded by this count.
- **Manual cross-check.** Paragraphs 364, 456 and 494 do have text; my parser missed them. Paragraph 473 is printed blank. So of the paragraphs the Manual cites, one has no text in this copy.
- **Paragraph 364** is introduced in the copy as reconstructed by a draft amendment. Whether that amendment was issued is not known; an answer presenting it as settled is not fully correct.
- **Hugging Face verification.** Both files were downloaded read-only from the private dataset at commit `481e952a6d1e2a8e47a25a388b50b5f6e4c79b76` (branch stream-a-mkr2) and their SHA-256 values and sizes match the table above.

## 8. The other four missing instruments: official copies fetched, 16 December 2026

On the owner's instruction to continue, five files were fetched from official sites (one request each, logged, about 2.6 MB in all) and held in local scratch for qualification. Nothing was added to the corpus by me.

| Document | Source address | Bytes | Pages | SHA-256 | State |
| --- | --- | --- | --- | --- | --- |
| Inter-Services Organisations (Command, Control and Discipline) Act 2023, Act 28 of 2023, as published in the Gazette, 15 August 2023 | https://egazette.gov.in/WriteReadData/2023/248104.pdf | 141402 | 5 | `3e76c9c37b39568d8d6214aa38812fb237f3356428ec5e4ed892ccdab70c5ab5` | Complete, text layer |
| Commencement notification for that Act: S.R.O. 13(E) of 8 May 2024, appointing 10 May 2024 | https://egazette.gov.in/WriteReadData/2024/254112.pdf | 554011 | 2 | `c91a1caf4051521bbee5d0184816ab5261eac4140a063d24855531f37dd24a93` | Complete, bilingual, text layer |
| Entitlement rules for casualty pensionary awards 2008, as circulated 18 January 2010 | https://desw.gov.in/sites/default/files/ER-2008.pdf | 950023 | 23 | `e268b638ffcace899ba896dc9898a75b2068192a5efaa25c08778145df824d21` | Scanned, no text layer, needs OCR |
| Supreme Court, 15 September 2026, 2026 INSC 993, on the 1982 and 2008 entitlement rules | https://api.sci.gov.in/supremecourt/2025/129/129_2025_4_1501_74249_Judgement_15-Sep-2026.pdf | 820827 | 93 | `3f49a31464fec174cdbff5d9e194fa888ca00529b6246eacdc8ac2368eab4653` | Complete, text layer; may already be held |
| High Court rules chapter reproducing the 1952 adjustment-of-jurisdiction rules (S.R.O. 709 of 17 April 1952) | https://delhihighcourt.nic.in/files/2024-04/courtrulefile_nqapw0lk.pdf | 125472 | 5 | `f69e18bee8846fa56eeec8807991b04d4f7dd62d98f388fa4302df98ae1cd5e1` | Not the 1978 rules; historical only |

Position by instrument:

| Instrument | Position | Still needed |
| --- | --- | --- |
| Inter-services organisations Act 2023 | **Obtained**: Gazette copy and commencement notification | Rules of 2025 (S.R.O. 10(E) of 27 May 2025) and the December 2024 notification constituting the organisations: Gazette file numbers not yet found |
| Entitlement rules | **2008 obtained** (scan, needs OCR); 2026 Supreme Court decision obtained | 1982 rules: no official copy located. The full 2008 medical officers' guide: the department's link is dead |
| Adjustment-of-jurisdiction rules 1978 | **Not obtained.** The High Court file reproduces the superseded 1952 rules only | Gazette of 1978 (reported S.O. 488) and the 1987 amendment; neither is on the electronic Gazette site by a known file number |
| Air Force Rules 1969 | **Not obtained.** The Ministry's pages load no content for automated or in-app browsing; India Code has moved address and returns an error page | A copy listed on India Code appears to be part of the Manual of Air Force Law marked for official use only; that marking needs an owner decision before use |

Notes for qualification:

- The 2026 decision discusses both editions of the entitlement rules at length. It must be read by a legal reviewer before any statement about which edition governs; search summaries of it disagree with each other.
- The 2008 rules file carries no Gazette publication details in its metadata; whether they were ever gazetted is one of the points the 2026 decision is reported to address.
- India Code's robots file returned a server error, so no further requests were made to it.

## 9. Second search for the remaining instruments, 16 December 2026

Six more files fetched from official sites (one logged request each, about 17 MB). Held in local scratch; nothing added to the corpus by me.

| Document | Source address | Bytes | Pages | SHA-256 | State |
| --- | --- | --- | --- | --- | --- |
| Rules of 2025 under the inter-services organisations Act: S.R.O. 10(E) of 27 May 2025, Gazette Extraordinary | https://egazette.gov.in/WriteReadData/2025/263405.pdf | 657241 | 4 | `599dde4ac603cbcf94d76f73a3908c16acdbf4a3fb27bb2233e8c48b0c6a5623` | Official Gazette copy; 4 pages, bilingual, text layer. **Qualifies** |
| The same notification as hosted by the government press office | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/may/doc2025528559401.pdf | 840178 | 4 | `01eba32817b1d38dfb4039f9b6e6b6d52e9e4d3c171d72f29f6cd3e8fe6137f4` | Same content, different file; cross-check only |
| Rajasthan High Court General Rules (as amended to 2 September 2020); reproduces the 1978 adjustment rules at page 408 with the S.O. 488 reference | https://hcraj.nic.in/hcraj/Allfiles/GeneralRules_CivilCriminal_02092020.pdf | 6069074 | 438 | `a723ded8dabe145a313d9cc153409b037a093f25261442c97e85b57221a84529` | Official court compilation, not the Gazette |
| Uttarakhand High Court General Rules (Criminal) 1977; reproduces the 1978 rules at page 203 | https://cdnbbsr.s3waas.gov.in/s37a68443f5c80d181c42967cd71612af1/uploads/2025/12/20251211217833908.pdf | 4503903 | 224 | `a880bcfd227ba8e141d41c8e898e2cdd4b7d4822ad47cf5ed460c031f9a21634` | Official court compilation, not the Gazette |
| Telangana Government order of 29 August 2024 amending the criminal rules of practice after the 2023 procedure law; reproduces the 1978 rules at page 5 | https://tshc.gov.in/documents/2024_11_22T16_05_59_Amendment_to_Criminal_Rules_of_Practice_and_Circular_Orders_1990.pdf | 3407878 | 10 | `bac307bd0205db51ed1b05932cfcb163f22e3a878155ffa636eaabe7daed4682` | Official State order, not the Gazette of India |
| Andhra Pradesh criminal rules of practice 1990 | https://aphc.gov.in/docs/crlrulescircularorders1990.pdf | 1758992 | 132 | `b05569c437e3a12d4980ea5c5a426f1c757e3f5cf80db69b75905fa3e245cfce` | Refers to the 1952 rules only; not useful |

Position after this search:

| Instrument | Position |
| --- | --- |
| Rules of 2025 under the inter-services organisations Act | **Obtained** from the Gazette. With the Act and the commencement notification this instrument is complete, except the December 2024 notification constituting the organisations (reported as S.R.O. 72), not yet located |
| Adjustment-of-jurisdiction rules 1978 | **Text obtained in three official reproductions; the Gazette notification itself not obtained.** Rule-by-rule comparison of the Rajasthan and Uttarakhand reproductions: rules 1, 2, 3, 6, 7 and 9 agree at 0.99 to 1.00 similarity; rules 4, 5 and 8 did not align cleanly in my comparison and need reading side by side. None of the three shows the reported 1987 amendment. The Telangana order of 2024 reproduces the 1978 rules in rules of practice revised for the 2023 procedure law, which is some evidence that they are treated as continuing; it is not a ruling on the point |
| Entitlement rules 1982 | **Not obtained.** The department's link to the 2002 medical officers' guide, which reproduces them, is dead. A Supreme Court judgment identifies them as Appendix II to the Pension Regulations for the Army 1961, Part I, issued by a Ministry letter of 22 November 1983 and corrected 21 August 1984. The held Army pension document should be checked for that appendix |
| Air Force Rules 1969 | **Not obtained.** The Ministry page and the India Code file host could not be reached or returned no content. Custodian copy needed, or a retry from another network |

Recommended source for the 1978 rules if the Gazette cannot be had: the Rajasthan High Court compilation (carries the notification number), with the Uttarakhand compilation as the cross-check, labelled "as reproduced in High Court rules; Gazette text not held; 1987 amendment not verified".

### Further correction to section 7 (Regulations for the Army), same day

Opus corrected its paragraph splitter and re-pinned the dataset at commit `a55fe511cbcb01cb274ce6b6eff222826d262a9d` (branch stream-a-mkr2); the two original files are unchanged. Current counts: 1,086 of 1,405 paragraph numbers have text, 279 are printed blank, 40 are not in the copy. Paragraph 473 does have text, so every paragraph the Manual cites has text in this copy. Both files were downloaded again read-only at the new commit and their SHA-256 values and sizes match. These counts supersede the earlier ones in this document.

## 10. Third search: 1982 entitlement rules and Air Force Rules, 16 December 2026

Neither was obtained. The search found something more important: a **third edition of the entitlement rules, dated 2023**, which no earlier part of this document knew about.

| Document | Source address | Bytes | Pages | SHA-256 | State |
| --- | --- | --- | --- | --- | --- |
| Entitlement rules for casualty pensionary awards 2023 with the Guide to Medical Officers 2023, under a Department of Ex-Servicemen Welfare letter of 21 September 2023 | https://desw.gov.in/sites/default/files/Entitlement%20Rules%202023.pdf | 49925674 | 187 | `68bd4f3b1b8a648ffa91c68e770a290598795ab1cae1b145070451a7fd3a13e6` | Scanned, no text layer, needs OCR. The covering letter says they apply with effect from 21 September 2023 in supersession of all previous orders and rules on the subject |
| Pension Regulations for the Army, Part I (2008), department copy | https://desw.gov.in/sites/default/files/PRA-Pt-I(2008).pdf | 750383 | 145 | `82717d4e0f5137efdb6a3ff6ddea82a2afdbb14ca0fb61b9c3bd64f2a7a1cf76` | Text layer. Appears to be the same work as the held Army pension document; fetched to read its entitlement appendix |

Findings:

- **Three editions now known: 1982, 2008 and 2023.** Which applies to a case depends on dates (discharge, invaliding, death). The temporal method in section 4 must treat this as a three-way case. The September 2026 Supreme Court decision fetched earlier does not mention the 2023 edition in its text (searched), so it should not be read as settling anything about it.
- **1982 rules: not obtained, and not in the held pension document.** The entitlement appendix of the Pension Regulations Part I (2008) states that the 1982 rules were under revision and therefore not published there. The department's circulars archive lists the 1982 rules as item 304, dated 22 November 1983, with no file attached. The 2002 medical officers' guide that reproduced them is a dead link. Remaining routes: the printed Pension Regulations for the Army 1961, Part I (Appendix II); a custodian copy; or the department on request.
- **Air Force Rules 1969: not obtained.** The Ministry's site returns an empty page and its content interface returns no results; the India Code file host cannot be reached from this machine. Remaining routes: a custodian copy, or a retry from another network. The India Code copy appears to be inside a manual marked for official use only.


### Update to section 9 (1978 adjustment rules), same day

Opus compared rules 3 to 9 word by word between the Rajasthan and Uttarakhand reproductions, after removing Uttarakhand's footnotes and page headers. Rule 8 is identical; rules 3 to 7 differ only in typing slips and one article ("such Magistrate" against "the Magistrate" in rule 5); rule 9 shows no difference. Rules 1 and 2 were not compared word by word by Opus; my automated comparison put them at 0.99 to 1.00 similarity. The misalignment I reported for rules 4, 5 and 8 was my segmentation, not a difference in the text. Uttarakhand's footnotes giving matching sections of the 2023 procedure law are that court's annotation, not part of the rules.

## 11. Six instruments on the corpus repository: independent verification, 16 December 2026

The owner approved the uploads in Opus's session. All six original files were downloaded read-only from the private dataset at commit `89fe0f3d87ee905699a652b9703b5541405feb81` (branch stream-a-mkr2) and each SHA-256 and size matches the copy fetched from the official site: the 2023 Act, its commencement notification, the 2025 Rules, the 2008 entitlement rules, the 2023 entitlement rules with the medical officers' guide, and the Rajasthan compilation carrying the 1978 adjustment rules. Only the originals were checked, not the derived text or metadata.

Limits recorded by Opus that bind evaluation: all six carry status unknown; supersession entries are proposals awaiting legal review; scan pages with low recognition confidence are not in the served text (in the 2023 file pages 20 to 35 and fourteen others; in the 2008 file pages 9 to 23); served scan text is not proofread. None is searchable until the library is rebuilt.

Position against the original five missing instruments: Regulations for the Army held (typed copy, owner-designated); inter-services Act, commencement and Rules held; entitlement rules held for 2008 and 2023, not 1982; adjustment rules held as reproduced in High Court rules; Air Force Rules deferred by the owner.
