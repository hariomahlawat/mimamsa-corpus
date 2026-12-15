# Mimamsa RC-1: legal research quality test

Fable, 15 December 2026. Sixteen fresh questions written for this evaluation, plus one nonsense input, were put to Ask on the RC-1 evaluation copy as the test User, one at a time. The same topics were then tried in plain search. No protected evaluation material was read or used.

The "expected" column is the evaluator's own view of the authorities a military-law researcher would look for. It is a research judgement, not legal verification, and the verdicts measure whether the application surfaced those authorities, not whether the law is as stated.

## 1. Result

| Verdict | Count | Questions |
| --- | --- | --- |
| Good: the governing provision or leading authority is in the first passages | 5 | Q01, Q02, Q03, Q05, Q07 |
| Mixed: something useful, with wrong-service or unrelated passages and a main authority missing | 4 | Q06, Q11, Q12, Q14 |
| Poor: the governing authority is absent or an unrelated passage leads | 7 | Q04, Q08, Q09, Q10, Q13, Q15, Q16 |

- **Time:** 34 to 90 seconds per question, median about 52. The first question after a restart took 76. Search took 5 to 150 milliseconds.
- **Pattern:** Ask does well when the question uses the statute's own words and names the Act (Q01, Q02) or a rule number (Q07). It does badly when the question is put as a situation (Q04, Q16), depends on a date (Q09, Q10), uses everyday wording (Q13) or concerns something not held (Q14, Q15).
- **Abstention:** only the nonsense input was declined. Neither question about an instrument not in the library said so.
- **Model selection:** in at least 8 of the 16 answers the application's own note says the model did not distinguish between the passages, so the order is search rank.

## 2. Question by question

Q = shown as a quotation; D = shown as discovery only.

| # | Type | Question | Expected by the evaluator | What Ask returned | Verdict | Search for the same topic |
| --- | --- | --- | --- | --- | --- | --- |
| Q01 | Straightforward statute | What is the punishment for desertion under the Army Act? | Army Act s.38 | Army Act s.38 (Q, twice); Air Force Act s.38 (Q) though the Army Act was named; an IPC contents page; two High Court judgments (D). About 88 s. | Good | A section search (tested with 's.69 Army Act') gives the section first, at once. Search is faster and cleaner when the number is known. |
| Q02 | Straightforward statute | Who can convene a General Court Martial? | Army Act s.109 | Army Act s.109 first (Q); Air Force Act equivalent (Q); an unrelated Tribunal Act passage; the 1950 Gazette text (D). 52 s. | Good | Equivalent. |
| Q03 | Statute and rule | What must a commanding officer do when hearing a charge against a soldier before sending the case for trial? | Army Rules 22 to 25 | Rule 22 from two copies, Rule 25, one judgment, all D. 51 s. | Good | 'Army Rule 22' returns nothing (PE-01); 'AR 22' works. Ask is better here because it tolerates plain wording. |
| Q04 | Practical situation | A jawan has four red ink entries. Can he be discharged, and what procedure must be followed? | Army Rule 13; the Supreme Court decisions on red ink entries | A BNSS section first (Q); a tribunal practice rule; then two relevant judgments (D). No Army Rule 13. 50 s. | Poor | '"red ink entries" discharge' returns the three leading Supreme Court decisions as the first three results. Search is clearly better. |
| Q05 | Practical situation | An officer's character is likely to be affected by a court of inquiry. What rights does he have? | Army Rule 180; judgments on it | A Delhi High Court judgment on the point (Q); Rule 180 and Rule 177 (D); two unrelated passages. 51 s. | Good | 'AR 180' gives the rule and 47 documents. Comparable. |
| Q06 | Several authorities | A soldier was invalided out with a disease not noted at enrolment. Is he entitled to disability pension? | Entitlement Rules; Pension Regulations for the Army; Dharamvir Singh (2013) and later cases | One Delhi High Court passage (Q); four passages of the Navy (Pension) Regulations (D); one judgment naming the Army regulation (D). The leading Supreme Court case is absent. 50 s. | Mixed | 'Dharamvir Singh' finds the case second among 3,605 documents; '2013 INSC 408' finds it exactly. Search is better if the user knows the case. |
| Q07 | Qualifying and contrary authority | Is non-compliance with Army Rule 180 fatal to subsequent disciplinary action? | Rule 180; both the strict line and the no-prejudice line | Two High Court judgments on the strict line (Q); Rule 180 (D); two further judgments (D). No qualifying authority. 40 s; repeated later with the same result. | Good, one-sided | Search gives a longer list to work through; neither shows the two lines side by side. |
| Q08 | Jurisdiction | Can a High Court hear a writ petition against an order of the Armed Forces Tribunal? | Tribunal Act appeal sections; the Supreme Court decisions on writ jurisdiction | BNSS appeal provisions (Q); the Tribunal Act's short-title section (Q); procedure rules (D). No judgment. 55 s. | Poor | Searching the leading case name ('Rojer Mathew') finds 63 documents. Search is better if the user knows the case. |
| Q09 | Historical applicability | Was field punishment available under the Army Act in 1990, and is it available today? | Army Act ss.75 and 76 as omitted in 1992 | An unrelated punishment section (Q); the first page of the 1992 amending Act (D). 53 s. | Poor | The Statutes page for s.75 states the omission plainly. Statutes is better. |
| Q10 | Transition | A civil offence was committed by a soldier in March 2024. Is he charged under the IPC or the Bharatiya Nyaya Sanhita? | Army Act s.69; the commencement and savings provisions of the new code | Four BNSS passages (Q); two Navy pension passages (D). Nothing on commencement, savings or the Army Act. 53 s. | Poor | No single search answers it; the user must know which sections to open. Neither is adequate. |
| Q11 | Ambiguous | Can he be tried again? | A request for context, or the Army Act bar on second trial with the general-law provisions | BNSS and CrPC double-jeopardy provisions; one relevant Supreme Court judgment (D). No Army Act provision; no note that the question is incomplete. 34 s. | Mixed | Not comparable. |
| Q12 | Service matter | An Air Force corporal has been selected for a bank officer post. Can he get discharge to join? | High Court decisions on discharge to take up civil posts | Two relevant Delhi High Court judgments; the Air Force Act title page and definitions; an Army rule on discharge certificates. 76 s. | Mixed | Comparable. |
| Q13 | Everyday wording | What is the time limit for trying an offence by court martial? | Army Act s.122 | Sections on the powers of courts-martial; Navy Act contents pages; two judgments. The limitation section is absent. 63 s. | Poor | Not run. The user would need to know the legal term 'limitation'. |
| Q14 | Not held | What does Army Order 12 of 2019 say about social media use by soldiers? | A statement that Army Orders are not in the library | A Navy Act passage; four passages of a Delhi High Court judgment on the social-media policy. Useful context, but no statement that the order is not held. 48 s. | Mixed | Comparable. |
| Q15 | Not held | What is the procedure for a summary trial under the Coast Guard Act? | A statement that the Act is not in the library | BNSS summary-trial section (Q); an Army Act section (Q); an unrelated Coast Guard service judgment (Q). Not declined. 64 s. | Poor | The Statutes list shows that the Act is not held. Statutes is more honest. |
| Q16 | Commander's situation | A sepoy overstayed leave by 45 days and has now rejoined. What are my options as commanding officer? | Army Act s.39 and related provisions; Army Rule 22; summary disposal | Four Air Force Act passages (Q); two Navy pension passages (D). Nothing from the Army Act. 64 s. | Poor | A section search gives the Army Act provision at once if the user knows its number (tested with 's.69 Army Act'). Search is better for that user. |
| Q17 | Nonsense | asdf qwer zxcv | Decline | Declined in 6 s with a clear message. | Good | Empty result. |

## 3. Search behaviour recorded

| Query | Result |
| --- | --- |
| s.69 Army Act | Exact: the section first, then tribunal orders. 450 ms. |
| 2013 INSC 408; W.P.(C) 7219/2014; 2025 INSC 549 | Exact matches. |
| "red ink entries" discharge | The three leading Supreme Court decisions first, all discovery only. |
| Army Rule 180; Army Rule 22; Army Rule 13; Army Rules 180; rule 180 army | No results (PE-01). |
| AR 180; Rule 180 of the Army Rules; Rule 180 Army Rules 1954 | 47 to 50 documents. |
| rule 180; Regulation 173 | Sections 180 and 173 of unrelated Acts (PE-03). |
| Regulation 173 Pension Regulations | Resolved to the Navy (Pension) Regulations (PE-03). |
| (2013) 7 SCC 316 | 'Citation not recorded', then 628 word matches (PE-05). |
| Dharamvir Singh | 3,605 documents; the 2013 case is second (PE-04). |
| OA 411/2021 (the on-screen example) | No results (PE-02). |
| court marshal | 4,598 documents, no suggestion (PE-06). |
| section 999 army act | Empty, with a clear note. |
| Empty query; unterminated quote; more than 1,000 characters | Clear error messages. |
| Script tag; SQL-like text; a Hindi query | Handled safely; the Hindi query returned 13 documents. |

## 4. Where each mode is better

- **Search is better** for anything with an identifier (section, case number, neutral citation), for a known phrase or case name, and whenever speed matters. It is also more honest about what is not held.
- **Statutes is better** for the status of a provision over time.
- **Ask is better** only when the user does not know the provision number and phrases the question close to the statute's subject (Q03, Q05). Even then it costs about a minute.
- **Neither is adequate** for date-dependent questions that span two instruments (Q10) or for showing both lines of authority on a point (Q07).
