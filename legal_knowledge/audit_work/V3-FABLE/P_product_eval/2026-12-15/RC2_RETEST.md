# Mimamsa RC-2: re-test of corrected workflows

Fable, 15 December 2026. Instance: RC-2 evaluation copy (package pkg-2f181044), same disposable site, database and accounts as RC-1; corpus unchanged. Tested in the browser as the test Admin (the earlier session was still signed in; none of the re-tested behaviour depends on role) at 1366x768 and 1024x768. Only the workflows Opus reported as corrected were re-checked. Finding ids refer to `PRODUCT_EVALUATION_REGISTER.md`.

## 1. Verdicts

| ID | Verdict | What I saw |
| --- | --- | --- |
| PE-01 | Fixed | 'Army Rule 180', 'Army Rules 180', 'rule 180 army' return 50 documents with the Army Rules first; 'Army Rule 22' 43; 'Army Rule 13' 151. Chip reads 'Rule 180 · Army Rules, 1954'. |
| PE-02 | Fixed | The on-screen example is now 'OA 10/2019' and returns 2 documents. |
| PE-10 | Fixed | The filter panel takes its own column at 1366; result titles and text are fully visible. |
| PE-11 | Fixed | When the model does not choose, a 'Not sorted by relevance' notice shows above the list and the heading reads 'Retrieved passages (search order)'. |
| PE-12 | Partly fixed | Q08 now includes the Supreme Court decision on the Tribunal Act's appeal sections (third, discovery only). A criminal-code reference section is still first as a Quotation and the Tribunal Act's short-title section second; the appeal sections themselves are not shown. |
| PE-13 | Mostly fixed | Q16 (sepoy) now returns the Army Act and High Court judgments on overstaying leave; no Air Force Act and no Navy pension regulations. Q06 (soldier) no longer shows Navy regulations. The Army Act section on absence without leave is still not shown for Q16. |
| PE-14 | Fixed | Q14 shows 'Not in this library: Army Order 12 of 2019'; Q15 reports the Coast Guard Act as not held. The notice is above the passages and says none of them comes from the named instrument. |
| PE-18 | Fixed | Esc with the cursor in the question box cancels: 'Cancelled. Nothing was kept.' with an 'Ask again' button. Small remainder: after Esc, Ctrl+Enter does nothing until the box is clicked again. |
| PE-24 | Fixed | Rule 180 at 1024x768 and 1366x768: the rule text is on the first screen; the contents list is a side column and the notes are one collapsed line. |
| PE-25 | Still reproduces | /d/act-army-1950?p=19 at 1366x768 with the left search column open: opening the Evidence panel covers the four right-hand toolbar buttons and the right edge of the page. It probably sits beside the document only when the left column is collapsed. |
| PE-28 | Fixed | Statutes list 'Army (30)': no tribunal orders and no internal codes in titles. |
| PE-29 | Fixed (label) | Heading reads 'Rule 180'. The heading still runs on into the first words of the rule and is cut mid-sentence. |
| PE-30 | Partly fixed | Footer now says 'corpus' instead of the hosting abbreviation. Still present: 'semantic search not part of B1' in the search header, 'AUTH-LEDGER version 0' in the banner, 'T0 Research only' in the Evidence panel. |
| PE-31 | Fixed | The as-of-date control no longer shows on the provision view. |
| PE-33 | Fixed | Commander, Court of Inquiry: each rule shows its excerpt with the discovery-only warning. No judgments linked (queued). |
| PE-34 | Fixed (title) | Creating a document with an empty title shows 'Enter a title for the new document.' The version line and 'Updated' column were not re-checked. |
| PE-09 | Partly fixed | The placeholder title now reads 'Untitled document'. The storage host still shows as the source of Supreme Court results. |

## 2. Ask re-runs

Run one at a time; 42 to 64 seconds each. The "expected" authorities are the evaluator's research judgement, not legal verification.

| # | RC-1 | RC-2 | Change |
| --- | --- | --- | --- |
| Q04 red ink entries | Criminal-code section first; Army Rule 13 absent | Two Army Act discharge sections (Q), then three Supreme Court decisions on red ink entries (D) | Poor to good. Army Rule 13 itself is still not shown. |
| Q06 disease not noted at enrolment | One judgment, four Navy pension passages | One High Court passage (D) only | Wrong-service passages gone; now thin. The leading Supreme Court case is still absent. Mixed, as before. |
| Q08 writ against a Tribunal order | No judgment | Leading Supreme Court decision third; criminal-code section still first | Poor to mixed. |
| Q10 offence in March 2024: IPC or BNS | Four criminal-procedure passages, two Navy pension passages | One criminal-procedure illustration, chosen by the model | Still poor. Nothing on commencement, savings or the Army Act section on civil offences. Queued as PE-15. |
| Q14 Army Order 12 of 2019 | No statement that the order is not held | 'Not in this library' notice, then the High Court case on the policy and an Army Act section | Mixed to good. |
| Q15 Coast Guard Act summary trial | Three unrelated passages, no notice | 'Not in this library' notice, one criminal-code summary-trial section | Poor to acceptable: the user is told plainly. |
| Q16 sepoy overstaying leave | Air Force Act and Navy pension regulations | Four judgments on overstaying leave and two Army Act passages | Poor to mixed. Some of the judgments concern other uniformed forces; the governing Army Act section is not shown. |

Of the six that were poor or mixed for the reasons corrected, four improved clearly (Q04, Q14, Q15, Q16), one improved partly (Q08), and Q10 did not improve.

## 3. Position after the re-test

- The three items I ranked first before release (PE-01, PE-11, PE-24) are fixed.
- Of the seven before-release items, five are fixed (PE-01, PE-11, PE-14, PE-24, PE-28) and two partly (PE-12, PE-30).
- Still open before release, small: PE-25 (Evidence panel over the toolbar), the remaining internal terms under PE-30, and the criminal-code section leading Q08.
- Not changed and not expected to be in this build: date-dependent questions (PE-15), ranking by court level (PE-07), quotable coverage (PE-08).
- I no longer see a reason to hold a release labelled Research Edition on product grounds, provided the landing page says plainly that Ask finds passages and does not write an answer. Final acceptance is Codex's.

## 4. Not re-tested

Studio version line and date column; the wording of the Graph and Admin pages; anything Opus queued for R1.1. Tested as Admin only.

## 5. Regression check on the criminal codes (added after Opus's note)

- **Q11 "Can he be tried again?"** re-run on RC-2, 36 seconds, passages chosen by the model: the criminal-procedure double-jeopardy provisions are still shown, and the Army Act section prohibiting a second trial now appears second, with the same Supreme Court judgment as before. Mixed to good; no regression.
- **Q10** shows one criminal-procedure passage in RC-2 against four in RC-1. Neither build showed the Penal Code, the new Sanhita's commencement or savings provisions, or the Army Act section on civil offences, so this is not a loss of the answering code; it remains the open date-question finding (PE-15).
- **Rank words:** no rank-related miss was seen in the re-run questions (sepoy, jawan and soldier all resolved to the Army). Corporal, naik and the other ranks Opus listed as missing were not re-tested.

## 6. RC-3 confirmation (package pkg-13767a33), three checks

Same disposable copy and accounts, tested as the test Admin at 1366x768, 15 December 2026.

| Check | Verdict | What I saw |
| --- | --- | --- |
| PE-25, Evidence panel with the search column open, /d/act-army-1950?p=19 | Fixed | The panel has its own column and every toolbar button is visible. Small remainder: with three columns the Original/Text switch is squeezed so the 'Original' label is cut to 'Ori', and the page needs sideways scrolling at fit-width. The label 'Research only: not legally reviewed' has replaced the internal term. |
| Q08, writ against a Tribunal order | Improved; acceptable | 50 s. No criminal-code passage. Order: Tribunal Act (short-title section, Q); the Supreme Court decision on the Act's appeal sections (D); an older Supreme Court decision; a High Court order; one unrelated Army Rules passage. The Act's appeal sections themselves are still not shown, and the list is in search order (model did not choose). Poor in RC-1, mixed in RC-2, now acceptable as a starting point. |
| Criminal-code caution: Q10 and Q11 | No regression | Q11 (36 s) identical to RC-2: criminal-procedure provisions retained, Army Act second-trial section second. Q10 (38 s) identical to RC-2: one criminal-procedure passage, so the codes are not suppressed when named; the question itself remains unanswered (PE-15, queued). |

Nothing in these checks needs a further build. Remaining before-release items from my register: none that I would hold a Research Edition for.
