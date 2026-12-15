# Mimamsa RC-1: product evaluation register

Independent evaluation by Fable, 15 December 2026. Instance: the RC-1 evaluation copy (package pkg-acdc424e, generation R16-mkr2g), used through the browser as the test User and test Admin at 1366x768 and 1024x768. Nothing in the corpus, the engineering branches or the protected evaluation material was touched. Screenshots are kept outside the repository because they show source text; file names below refer to the evaluator's scratch folder `rc1/shots/`.

38 findings: 22 defects, 15 design findings, 1 opportunity. No finding is rated Critical: nothing loses data, exposes restricted material or misquotes a source.

| Disposition | High | Medium | Low |
| --- | --- | --- | --- |
| Before R1 | 7 | 5 | 3 |
| R1.1 | 6 | 13 | 4 |

Kind: **defect** = the application does not do what it says or shows something wrong; **design** = works as built but hinders the user; **opportunity** = longer-term improvement. The full rows, including expected behaviour and Opus's severity scale, are in `records/FINDINGS.jsonl`.

## Summary

| ID | Module | Kind | Priority | Disposition | Finding |
| --- | --- | --- | --- | --- | --- |
| PE-01 | Search | defect | High | Before R1 | Zero results. |
| PE-11 | Ask | defect | High | Before R1 | First passage is a BNSS section badged 'Quotation' under the heading 'Bearing on the question (local model's choice)'. |
| PE-12 | Ask | defect | High | Before R1 | BNSS appeal provisions, the short-title section of the Tribunal Act and tribunal procedure rules. |
| PE-14 | Ask | defect | High | Before R1 | Not abstained. |
| PE-24 | Statutes / reader | defect | High | Before R1 | Banner, contents list, as-of-date bar, provision notes and three status banners fill the screen. |
| PE-28 | Statutes | defect | High | Before R1 | Two tribunal orders are listed as statutes. |
| PE-30 | Wording (all screens) | design | High | Before R1 | 'A4 automated provision-version candidate (AUTOMATED_CANDIDATE_NOT_VERIFIED)', 'AA1950/s.75/v01', 'not stated pending advice', 'semantic search not part of B1', 'AUTH-LEDGER version 0', 'HF 2a9eeef4', 'Serving policy epoch'. |
| PE-02 | Search | defect | Medium | Before R1 | No results. |
| PE-10 | Search | defect | Medium | Before R1 | The filter panel covers the left edge of the results; titles and text are cut off. |
| PE-25 | Reader | defect | Medium | Before R1 | The panel covers the reader toolbar (Add to Studio, copy buttons) and part of the text. |
| PE-29 | Statutes | defect | Medium | Before R1 | 'Section 180' and 's.180'. |
| PE-33 | Commander | defect | Medium | Before R1 | Army Rules entries show a heading and 'discovery only . |
| PE-09 | Search | defect | Low | Before R1 | A result is titled '(untitled; see curation_note)'. |
| PE-18 | Ask | defect | Low | Before R1 | The run continues. |
| PE-34 | Studio | defect | Low | Before R1 | Nothing happens and no message. |
| PE-04 | Search | design | High | R1.1 | Any-word matching: every document with 'Singh' or 'pension' is counted. |
| PE-07 | Search | design | High | R1.1 | After the statute, short single-bench orders rank above reasoned Supreme Court judgments. |
| PE-08 | Library content | design | High | R1.1 | The leading cases found (red ink entries, disability pension) and the Army Rules, 1954 are all 'Discovery only'. |
| PE-13 | Ask | defect | High | R1.1 | Air Force Act sections for a sepoy; Navy (Pension) Regulations for a soldier. |
| PE-15 | Ask | design | High | R1.1 | Q09 returns an unrelated punishment section and the first page of the 1992 amending Act. |
| PE-16 | Ask | design | High | R1.1 | Six passages in search-rank order after about a minute. |
| PE-03 | Search | defect | Medium | R1.1 | 'rule 180' lists section 180 of the Air Force Act, Army Act and BNSS first. |
| PE-05 | Search | defect | Medium | R1.1 | Chip 'Citation not recorded in this library', followed by 628 unrelated word-match results. |
| PE-06 | Search | opportunity | Medium | R1.1 | No suggestion. |
| PE-17 | Ask | design | Medium | R1.1 | 34-90 seconds per question (median about 52). |
| PE-19 | Ask | design | Medium | R1.1 | Double-jeopardy provisions of BNSS and CrPC and one relevant judgment; no Army Act provision; no note that the question is incomplete. |
| PE-21 | Ask | design | Medium | R1.1 | Only the strict line. |
| PE-22 | Feedback | defect | Medium | R1.1 | 'Thank you. |
| PE-26 | Reader / citations | design | Medium | R1.1 | 'The Army Act, 1950, 46 of 1950 (Parliament, 20 May 1950), p. |
| PE-31 | Statutes | design | Medium | R1.1 | A date box is shown beside 'Closed: needs a Legal Reviewer appointment'. |
| PE-32 | Graph | design | Medium | R1.1 | A form asking for a document id and a section number. |
| PE-35 | Studio / exports | design | Medium | R1.1 | HTML and Markdown only. |
| PE-36 | Administration | design | Medium | R1.1 | Withdrawal needs a typed document id. |
| PE-38 | Layout (all screens) | design | Medium | R1.1 | A permanent yellow banner, a release footer, and on Ask a results column about half the window wide with the rest empty until a passage is opened. |
| PE-20 | Ask | defect | Low | R1.1 | The same rule appears twice from two held copies (compilation and Gazette); CrPC appears from two copies. |
| PE-23 | Ask | defect | Low | R1.1 | The first passage starts with the tail of the previous section. |
| PE-27 | Reader | defect | Low | R1.1 | The last page is shown without comment. |
| PE-37 | Administration | defect | Low | R1.1 | The dialog lists the Army (Amendment) Rules, 2019 as a 'distinct edition' of the 1993 Rules; they share a notification number, not an identity. |

## Findings in full

### PE-01 · Search · defect · High · Before R1

- **Steps:** /r, search 'Army Rule 180' (same for 'Army Rule 22', 'Army Rule 13', 'Army Rules 180', 'rule 180 army'). evaluser, 1366x768
- **Observed:** Zero results. A chip says 'Rule 180: which instrument?' and names The Army Act, 1950; Army Rules, 1954; Army Rules,1954. The names are not clickable. 'AR 180' and 'Rule 180 of the Army Rules' return 47-50 documents.
- **Expected:** Rule 180 of the Army Rules and the judgments citing it.
- **User impact:** The commonest way an officer cites a rule finds nothing. A user will conclude the library does not hold it.
- **Recommendation:** Resolve 'Army Rule N' and 'Army Rules N' to the Army Rules. When the instrument is ambiguous, show results for the most likely one and make each option a link.
- **Evidence:** API results recorded in RESEARCH_QUESTIONS.md section 3

### PE-11 · Ask · defect · High · Before R1

- **Steps:** /r?mode=ask, ask 'A jawan has four red ink entries. Can he be discharged, and what procedure must be followed?' (also Q08, Q10, Q15, Q16). evaluser, 1366x768
- **Observed:** First passage is a BNSS section badged 'Quotation' under the heading 'Bearing on the question (local model's choice)'. The note that the model did not distinguish between passages is inside a collapsed 'About this answer'.
- **Expected:** Passages on discharge after red ink entries, or a statement that none was found.
- **User impact:** An unrelated criminal-procedure section is presented, with the strongest badge, as bearing on a service-law question. This is the main trust problem.
- **Recommendation:** When the model does not discriminate, change the heading to 'Search results, not selected' and show the note above the list. Drop a statute passage that shares no key term with the question.
- **Evidence:** Q04, Q08, Q10, Q15, Q16 in RESEARCH_QUESTIONS.md

### PE-12 · Ask · defect · High · Before R1

- **Steps:** /r?mode=ask, ask 'Can a High Court hear a writ petition against an order of the Armed Forces Tribunal?' (the page suggests this topic as an example). evaluser, 1366x768
- **Observed:** BNSS appeal provisions, the short-title section of the Tribunal Act and tribunal procedure rules. No judgment. Plain search for 'Rojer Mathew' finds 63 documents.
- **Expected:** The appeal sections of the Armed Forces Tribunal Act and the Supreme Court decisions on the point.
- **User impact:** A suggested example gives a wrong-looking answer on a settled, frequently asked point.
- **Recommendation:** Fix retrieval for this topic or replace the example. Test every suggested question at build time.
- **Evidence:** Q08

### PE-14 · Ask · defect · High · Before R1

- **Steps:** /r?mode=ask, ask 'What is the procedure for a summary trial under the Coast Guard Act?' and 'What does Army Order 12 of 2019 say about social media use by soldiers?'. evaluser, 1366x768
- **Observed:** Not abstained. Passages from BNSS, the Army Act and an unrelated judgment are shown for the Coast Guard question. Nothing says the named Act or Army Order is not held.
- **Expected:** A statement that the named instrument is not in the library.
- **User impact:** The user is not told the library cannot answer, and may read other Acts' provisions as the answer.
- **Recommendation:** Detect a named Act, rule set or order in the question; if it is not held, say so first and show related material under a separate heading.
- **Evidence:** Q14, Q15

### PE-24 · Statutes / reader · defect · High · Before R1

- **Steps:** /s/rules-army-rules-1954/180 at 1366x768 and 1024x768, evaladmin or evaluser.
- **Observed:** Banner, contents list, as-of-date bar, provision notes and three status banners fill the screen. At 1366x768 about 40 px of the document shows; at 1024x768 none of the rule text shows.
- **Expected:** The text of the rule visible on opening.
- **User impact:** On a standard office laptop the statute reader shows everything except the statute.
- **Recommendation:** Collapse the contents list and status banners to one line each once a provision is open, and give the document at least 60% of the height.
- **Evidence:** shots/statute_rule180_1024.jpg

### PE-28 · Statutes · defect · High · Before R1

- **Steps:** /s, group 'Army (32)'. evaluser, 1366x768
- **Observed:** Two tribunal orders are listed as statutes. Titles carry internal codes ('C5-ACQ-19', 'PR #23 archive_acq03', 'C5C-007'). The Army Rules appear twice with near-identical names.
- **Expected:** Acts, rules and regulations only, with their printed titles.
- **User impact:** The statute list, the natural starting point, looks unreliable.
- **Recommendation:** Remove orders from the list, strip internal codes from titles, and label the two Army Rules copies (current compilation; 1954 Gazette as made).
- **Evidence:** observed 15 Dec 2026

### PE-30 · Wording (all screens) · design · High · Before R1

- **Steps:** /s/act-army-1950/75, /g, /admin, footer and search header. evaluser, 1366x768
- **Observed:** 'A4 automated provision-version candidate (AUTOMATED_CANDIDATE_NOT_VERIFIED)', 'AA1950/s.75/v01', 'not stated pending advice', 'semantic search not part of B1', 'AUTH-LEDGER version 0', 'HF 2a9eeef4', 'Serving policy epoch'.
- **Expected:** Plain English for an officer.
- **User impact:** The caveats are correct but unreadable to the intended user, so they will be ignored.
- **Recommendation:** One wording pass: replace internal terms with one plain sentence each ('Not checked by a lawyer', 'Amendment history not confirmed'). Keep the codes in Details.
- **Evidence:** shots/graph_s75.jpg, shots/admin.jpg

### PE-02 · Search · defect · Medium · Before R1

- **Steps:** /r, type the example shown in the search box and on the empty search page: 'OA 411/2021'. evaluser, 1366x768
- **Observed:** No results.
- **Expected:** The application's own example returns a result.
- **User impact:** The first thing a new user tries fails.
- **Recommendation:** Replace the example with an identifier that is in the release, and test every on-screen example at build time.
- **Evidence:** search placeholder text

### PE-10 · Search · defect · Medium · Before R1

- **Steps:** /r?q=disability+pension, press B to open filters. evaluser, 1366x768
- **Observed:** The filter panel covers the left edge of the results; titles and text are cut off.
- **Expected:** Results move right or narrow to make room.
- **User impact:** Results cannot be read while filtering.
- **Recommendation:** Make the results column resize when the panel opens.
- **Evidence:** shots/search_filters_overlap_1366.jpg

### PE-25 · Reader · defect · Medium · Before R1

- **Steps:** /d/act-army-1950?p=19, press E to open the Evidence panel. evaluser, 1366x768
- **Observed:** The panel covers the reader toolbar (Add to Studio, copy buttons) and part of the text.
- **Expected:** The panel sits beside the document.
- **User impact:** The user must close the panel to use the toolbar.
- **Recommendation:** Dock the panel and narrow the page.
- **Evidence:** observed 15 Dec 2026

### PE-29 · Statutes · defect · Medium · Before R1

- **Steps:** /s/rules-army-rules-1954/10 and /180.
- **Observed:** 'Section 180' and 's.180'. Headings run on into the first sentence of the rule and are cut mid-sentence.
- **Expected:** 'Rule 180' with the full heading.
- **User impact:** Wrong term for rules; untidy headings.
- **Recommendation:** Use the instrument's own unit name (Rule, Regulation, Section) and end the heading at the first full stop.
- **Evidence:** shots/statute_rule180_1024.jpg

### PE-33 · Commander · defect · Medium · Before R1

- **Steps:** /c/court-of-inquiry. evaluser, 1366x768
- **Observed:** Army Rules entries show a heading and 'discovery only ... not offered as a quotation' with no text. Ask shows discovery excerpts of the same rules. No judgments are linked.
- **Expected:** The text of the listed rules, or at least the same excerpt Ask shows, and the leading judgments.
- **User impact:** The commander page for its main subject is a list of headings.
- **Recommendation:** Show the discovery excerpt with the same warning Ask uses, and link the top judgments from the ranked provision map.
- **Evidence:** observed 15 Dec 2026

### PE-09 · Search · defect · Low · Before R1

- **Steps:** /r, search 'disability pension' or 'para 173 pension regulations army'. evaluser, 1366x768
- **Observed:** A result is titled '(untitled; see curation_note)'. Supreme Court results show an amazonaws storage host as the source. Some show 'Issuer not recorded'.
- **Expected:** Readable titles and an official-looking source.
- **User impact:** Looks unfinished and makes official judgments look unofficial.
- **Recommendation:** Show a fallback title built from court, date and case number. Show the court as the source and keep the download host in Details.
- **Evidence:** shots/search_filters_overlap_1366.jpg

### PE-18 · Ask · defect · Low · Before R1

- **Steps:** /r?mode=ask, submit a question, press Esc with the cursor still in the question box. evaluser, 1366x768
- **Observed:** The run continues. (The Cancel button was not tested.)
- **Expected:** The run is cancelled, as the hint 'Esc cancels' says.
- **User impact:** Minor: the stated shortcut does not work in the most likely focus position.
- **Recommendation:** Let Esc cancel a running question from the question box.
- **Evidence:** observed 15 Dec 2026

### PE-34 · Studio · defect · Low · Before R1

- **Steps:** /studio: click Create with an empty title; open a new document; view the document list. evaluser, 1366x768
- **Observed:** Nothing happens and no message. The version line reads 'Version 1 · Draft · null · 0.3 kB'. The 'Updated' column is blank.
- **Expected:** A message asking for a title; a clean version line; an updated date.
- **User impact:** Looks unfinished.
- **Recommendation:** Show a field message, remove 'null', fill the date.
- **Evidence:** observed 15 Dec 2026

### PE-04 · Search · design · High · R1.1

- **Steps:** /r, search 'Dharamvir Singh' (3,605 documents; the 2013 Supreme Court case is second), 'pro rata pension' (2,920), 'court marshal' (4,598). evaluser, 1366x768
- **Observed:** Any-word matching: every document with 'Singh' or 'pension' is counted. Result counts are in the thousands for two-word queries.
- **Expected:** Documents containing all the words, with exact case-name and title matches first.
- **User impact:** Result counts stop meaning anything and the wanted case is easy to miss.
- **Recommendation:** Match all words by default, rank phrase and title matches first, and offer 'any word' as an option.
- **Evidence:** RESEARCH_QUESTIONS.md section 3

### PE-07 · Search · design · High · R1.1

- **Steps:** /r, search 's.69 Army Act' or 'disability pension'. evaluser, 1366x768
- **Observed:** After the statute, short single-bench orders rank above reasoned Supreme Court judgments. There is no sort by court level.
- **Expected:** Leading Supreme Court and High Court judgments before short tribunal orders.
- **User impact:** The researcher must page through orders to find the authorities that matter.
- **Recommendation:** Use court level and the reasoned-judgment signal in ranking, and add a 'court level' sort. The authority signal in increment 9 was built for this.
- **Evidence:** increment9/records/JUDGMENT_AUTHORITY_SIGNAL.jsonl

### PE-08 · Library content · design · High · R1.1

- **Steps:** /r, search '"red ink entries" discharge', '2013 INSC 408'; open Army Rules, 1954. evaluser, 1366x768
- **Observed:** The leading cases found (red ink entries, disability pension) and the Army Rules, 1954 are all 'Discovery only'. 3,128 of 5,138 documents are discovery only.
- **Expected:** The leading Supreme Court judgments and the Army Rules available as quotations.
- **User impact:** The sources a military lawyer cites most cannot be quoted, and every result carries a warning. Scope is frozen for R1 by the owner, so this is for the next release.
- **Recommendation:** Qualify the Army Rules and the 50 most-cited Supreme Court judgments first in R1.1. In R1, say plainly on the landing page how much of the library is quotable.
- **Evidence:** landing page counts; RESEARCH_QUESTIONS.md

### PE-13 · Ask · defect · High · R1.1

- **Steps:** /r?mode=ask, Q16 (sepoy overstaying leave), Q06 (soldier invalided out), Q10 (soldier, civil offence). evaluser, 1366x768
- **Observed:** Air Force Act sections for a sepoy; Navy (Pension) Regulations for a soldier. Further instances of known defect R1-D005.
- **Expected:** Army Act and Army instruments for Army ranks.
- **User impact:** Wrong-service law is shown to the user most likely to act on it.
- **Recommendation:** Map rank and service words (sepoy, jawan, naik, havildar, sailor, airman, corporal) to the service before planning searches.
- **Evidence:** Q06, Q10, Q16

### PE-15 · Ask · design · High · R1.1

- **Steps:** /r?mode=ask, Q09 (field punishment in 1990 and today), Q10 (offence in March 2024: IPC or BNS). evaluser, 1366x768
- **Observed:** Q09 returns an unrelated punishment section and the first page of the 1992 amending Act. Q10 returns BNSS sections. The Statutes page for Army Act s.75 already shows the omission correctly.
- **Expected:** The omitted section with its omission note; the commencement and savings provisions.
- **User impact:** Date-dependent questions, the hardest and most valuable kind, get no help from Ask.
- **Recommendation:** When a question has a date, route it through the statute provision records and show the provision's status line in the answer.
- **Evidence:** Q09, Q10; /s/act-army-1950/75

### PE-16 · Ask · design · High · R1.1

- **Steps:** /r?mode=ask, any question. evaluser, 1366x768
- **Observed:** Six passages in search-rank order after about a minute. No written answer (synthesis is off by design).
- **Expected:** A short structured response: governing provisions, leading judgments, qualifying authority, what is missing.
- **User impact:** For a commander this is a slower search. Verified quotations alone do not make a research response.
- **Recommendation:** Group passages under fixed headings (Provision, Judgments, Qualifying or contrary, Not found) with one line each on why it is there. This needs no free-text synthesis.
- **Evidence:** shots/ask_result_rule180.jpg

### PE-03 · Search · defect · Medium · R1.1

- **Steps:** /r, search 'rule 180'; 'Regulation 173'; 'Regulation 173 Pension Regulations'. evaluser, 1366x768
- **Observed:** 'rule 180' lists section 180 of the Air Force Act, Army Act and BNSS first. 'Regulation 173' lists sections 173 of three Acts. 'Regulation 173 Pension Regulations' resolves to the Navy (Pension) Regulations, 1964.
- **Expected:** Rules and regulations, or a question asking which instrument.
- **User impact:** A number typed with 'rule' or 'regulation' silently becomes a section of an unrelated Act.
- **Recommendation:** Honour the word rule/regulation/para: search only instruments of that kind, and ask when several fit.
- **Evidence:** RESEARCH_QUESTIONS.md section 3

### PE-05 · Search · defect · Medium · R1.1

- **Steps:** /r, search '(2013) 7 SCC 316'. evaluser, 1366x768
- **Observed:** Chip 'Citation not recorded in this library', followed by 628 unrelated word-match results. The case is held (found by '2013 INSC 408').
- **Expected:** Dharamvir Singh v. Union of India, or a plain statement that the citation is not held.
- **User impact:** A lawyer citing by law report is told the case is absent when it is present.
- **Recommendation:** Record reported citations printed on judgments. When a citation does not resolve, do not fall back to word matching on its digits.
- **Evidence:** RESEARCH_QUESTIONS.md section 3

### PE-06 · Search · opportunity · Medium · R1.1

- **Steps:** /r, search 'court marshal'; Ask 'What is the time limit for trying an offence by court martial?'. evaluser, 1366x768
- **Observed:** No suggestion. The limitation section of the Army Act is not returned for 'time limit'.
- **Expected:** A spelling suggestion; 'time limit' finding the limitation section.
- **User impact:** Ordinary wording and common misspellings miss the governing provision.
- **Recommendation:** Add a small synonym and spelling table for military-law terms (limitation/time limit, AWL/overstaying leave, court-martial spellings). The subject glossary in increment 9 is a starting list.
- **Evidence:** Q13

### PE-17 · Ask · design · Medium · R1.1

- **Steps:** /r?mode=ask, 17 questions timed. evaluser, 1366x768
- **Observed:** 34-90 seconds per question (median about 52). Search answers in under 0.2 seconds. One question at a time for the whole installation.
- **Expected:** First useful output within a few seconds.
- **User impact:** Users will stop using Ask once they see search is faster and often better.
- **Recommendation:** Show the search results for the question at once and let the model refine them in place.
- **Evidence:** RESEARCH_QUESTIONS.md

### PE-19 · Ask · design · Medium · R1.1

- **Steps:** /r?mode=ask, ask 'Can he be tried again?'. evaluser, 1366x768
- **Observed:** Double-jeopardy provisions of BNSS and CrPC and one relevant judgment; no Army Act provision; no note that the question is incomplete.
- **Expected:** A request for the missing context (which service, which earlier proceeding).
- **User impact:** Vague questions get confident-looking general-law passages.
- **Recommendation:** When the question names no service, Act or subject, ask one clarifying question or state the assumption made.
- **Evidence:** Q11

### PE-21 · Ask · design · Medium · R1.1

- **Steps:** /r?mode=ask, Q07 (non-compliance with Rule 180). evaluser, 1366x768
- **Observed:** Only the strict line. The note says the model found no contrary passage.
- **Expected:** Both the strict line and the no-prejudice line of authority.
- **User impact:** The answer looks one-sided on a point where authority goes both ways.
- **Recommendation:** Run a second search for qualifying wording (prejudice, waiver, substantial compliance) on every question about a procedural requirement. The ranked provision map in increment 9 marks provisions with both lines.
- **Evidence:** Q07

### PE-22 · Feedback · defect · Medium · R1.1

- **Steps:** After an answer, click 'Missing source'; then sign in as evaladmin and open /admin. evaluser, 1366x768
- **Observed:** 'Thank you. Feedback recorded.' with no further input. The Admin audit log shows the response id and the category only.
- **Expected:** A box to say which source is missing, and a place where an Admin can read feedback.
- **User impact:** Feedback cannot be acted on.
- **Recommendation:** Add an optional comment and an Admin feedback list that shows the question with the user's consent.
- **Evidence:** shots/feedback_recorded.jpg, shots/admin.jpg

### PE-26 · Reader / citations · design · Medium · R1.1

- **Steps:** /d/act-army-1950?p=19, Copy citation. evaluser, 1366x768
- **Observed:** 'The Army Act, 1950, 46 of 1950 (Parliament, 20 May 1950), p. 19 (metadata not verified)'. Page only; no section.
- **Expected:** A citation with section and page, ready to paste.
- **User impact:** The citation needs editing before use; the caveat text is pasted into the user's draft.
- **Recommendation:** Add the section or paragraph when the cursor is in a known provision. Keep the caveat out of the copied text or make it a second line.
- **Evidence:** observed 15 Dec 2026

### PE-31 · Statutes · design · Medium · R1.1

- **Steps:** /s/<any>/<n>, 'As of date' control.
- **Observed:** A date box is shown beside 'Closed: needs a Legal Reviewer appointment'.
- **Expected:** Either a working date control or none.
- **User impact:** Invites a use that is not available.
- **Recommendation:** Hide the control until it works, and keep one line explaining why.
- **Evidence:** shots/statute_rule180_1024.jpg

### PE-32 · Graph · design · Medium · R1.1

- **Steps:** /g. evaluser, 1366x768
- **Observed:** A form asking for a document id and a section number. Output is tables of typed relationships with internal status codes.
- **Expected:** Find a provision or case by name and see what cites it.
- **User impact:** Usable by developers only. The same information is more useful as 'Cited by' on the statute and reader pages.
- **Recommendation:** Keep Graph as an advanced view; put 'Judgments citing this provision' on each statute page and take the Graph tab out of the main bar for ordinary users.
- **Evidence:** shots/graph_s75.jpg

### PE-35 · Studio / exports · design · Medium · R1.1

- **Steps:** /studio/<doc>, export. evaluser, 1366x768
- **Observed:** HTML and Markdown only. The Markdown export is clean and carries the not-approved notice and release id.
- **Expected:** Word or PDF export.
- **User impact:** Officers work in Word; Markdown will not be used.
- **Recommendation:** Add .docx export.
- **Evidence:** export read on 15 Dec 2026

### PE-36 · Administration · design · Medium · R1.1

- **Steps:** /admin as evaladmin.
- **Observed:** Withdrawal needs a typed document id. The log shows the date without the time. Withdrawal rows show the actor as an internal id. No create, reset or unlock action is visible for accounts. Withdraw and reinstate themselves work well: search drops the document at once and reinstatement re-checks it.
- **Expected:** Withdraw from the document itself; times in the log; account actions; readable actor names.
- **User impact:** Workable for a technical Admin, slow for anyone else.
- **Recommendation:** Add 'Withdraw' to the reader for Admins, show time and account name, add unlock and reset.
- **Evidence:** shots/admin.jpg, shots/admin_withdraw_dialog.jpg

### PE-38 · Layout (all screens) · design · Medium · R1.1

- **Steps:** Any page. evaluser, 1366x768
- **Observed:** A permanent yellow banner, a release footer, and on Ask a results column about half the window wide with the rest empty until a passage is opened. Meta text is small.
- **Expected:** Most of the screen given to content.
- **User impact:** Less content per screen than professional research tools; small text tires the reader.
- **Recommendation:** Reduce the banner to a badge with a link, use the full width for Ask results, raise the smallest text size.
- **Evidence:** shots/ask_result_rule180.jpg

### PE-20 · Ask · defect · Low · R1.1

- **Steps:** /r?mode=ask, Q03 and Q11. evaluser, 1366x768
- **Observed:** The same rule appears twice from two held copies (compilation and Gazette); CrPC appears from two copies.
- **Expected:** One passage per provision.
- **User impact:** Duplicates take two or three of the six places.
- **Recommendation:** Collapse passages for the same provision across copies and show 'also in' links.
- **Evidence:** Q03, Q11

### PE-23 · Ask · defect · Low · R1.1

- **Steps:** /r?mode=ask, Q01. evaluser, 1366x768
- **Observed:** The first passage starts with the tail of the previous section. The 'Partial' badge is not explained on screen.
- **Expected:** A passage that starts at the provision asked about, and an explanation of badges.
- **User impact:** Small loss of clarity.
- **Recommendation:** Start statute passages at the section heading. Add a tooltip for 'Partial'.
- **Evidence:** Q01

### PE-27 · Reader · defect · Low · R1.1

- **Steps:** /d/act-army-1950?p=9999; open a passage from an Ask answer. evaluser, 1366x768
- **Observed:** The last page is shown without comment. The toolbar says 'no hits' while the passage is marked.
- **Expected:** A message that the page does not exist; a hit count that matches the marked passage.
- **User impact:** Minor confusion.
- **Recommendation:** Say 'page 9999 does not exist; showing the last page'. Show '1 passage' when a passage is marked.
- **Evidence:** shots/ask_passage_in_reader.jpg

### PE-37 · Administration · defect · Low · R1.1

- **Steps:** /admin, withdraw 'notification-army-amendment-rules-1993-s-r-o-17-e-1993'.
- **Observed:** The dialog lists the Army (Amendment) Rules, 2019 as a 'distinct edition' of the 1993 Rules; they share a notification number, not an identity.
- **Expected:** Only true other editions of the same document listed.
- **User impact:** An Admin could think two different instruments are editions of one.
- **Recommendation:** Group editions by number and year, not number alone.
- **Evidence:** shots/admin_withdraw_dialog.jpg

## What works well

- Search answers in 5-150 ms and matches sections, case numbers and neutral citations exactly ('s.69 Army Act', 'W.P.(C) 7219/2014', '2013 INSC 408').
- Phrase search finds leading cases: '"red ink entries" discharge' returns the three leading Supreme Court decisions first.
- The reader opens the original PDF at the right page with the passage marked, with an Original/Text switch and page navigation.
- Omitted provisions are shown correctly: the Army Act s.75 page states the 1992 omission.
- Error handling is clean: empty query, unterminated quote, over-long query, script and SQL-like input, unknown document, unknown path, wrong password.
- A nonsense question is declined in 6 seconds with a useful message.
- Add to Studio from the reader works; documents are private; the export carries the not-approved notice.
- Admin withdrawal takes effect in search at once; reinstatement re-checks the document; a User is refused the Admin page; sign-out applies across tabs.
- Keyboard shortcuts, a screen-reader mode and a light/dark switch are provided; form fields are labelled.

## Not tested

Session timeout and account lockout; the Cancel button on a running question; the Commander presentation switch; dark theme; the HTML export; Ask at 1024 px; a keyboard-only pass and measured colour contrast; a second concurrent user.
