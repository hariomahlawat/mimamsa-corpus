# Usability of the r4 candidate for officers in everyday language (25 December 2026)
Fourteen tasks registered beforehand (`USABILITY_TASKS_REGISTERED_2026-12-25.md`), asked once each, no rewording, on the reviewer's own copy of commit c6bb44b2. The expected provisions and the judgement are the reviewer's (AI). Not a legal review.

## Result
26 critical provisions were expected.

| Where the officer finds it | Provisions |
| --- | --- |
| in the main list | 10 |
| under "Further provisions" | 2 |
| only as a link at the foot | 5 |
| not in the answer | 9 |

One of the 10 (Tribunal Act s.22, the six months) comes from a scanned second copy and is labelled "Rule 22"; the script counted it absent, the reviewer read it and counts it.

**By the marks fixed beforehand: 1 of 14 usable (U04, detention without investigation), 13 not usable.** The mark counts any off-subject passage or officers' provision in the first three as misleading, even when the application labels it. That is stricter than intended, and it is not changed here. As a second, separate reading, counting only missing provisions: 5 complete (U04, U07, U09, U12, U13), 4 with one missing (U02, U08, U10, U11), 5 with two or more missing from the main list (U01, U03, U05, U06, U14).

## What an officer would miss
| Task | Missing from the answer | On a task page? |
| --- | --- | --- |
| Late from leave: what can I award? | the CO's own powers (s.80, link only), hearing of the charge (Rule 22) | yes, both |
| Missing 35 days | telling the civil authorities (s.105) | no |
| Police arrested my man | choice of court (ss.125, 126), delivery to the CO (BNSS s.521) | **no, none** |
| After a summary court martial | carrying out (s.161), sending on (s.162, further), petition (s.164, link) | **no, none** |
| Removing an officer | the power (s.19), show cause (Rule 14); both links only | yes, both |
| Four red ink entries | Rule 13, authority and show cause | yes |
| Injury on leave | Ministry order of 1998 | no |
| Time limit for the Tribunal | other remedies first (s.21, link) | yes |
| Accused wants to question witnesses | hearing (Rule 22); summary of evidence (Rule 23, further) | yes, both |

Of the 16 not in the main list, the five task pages hold 8. With them, 18 of 26 can be reached; the officer must know to open them.

## On screen
- Good: the provision opens on its original page; notices are plain; "covers only officers" stands beside ss.27 and 90; what was not checked is said.
- **An answer cannot be printed: the sheet is blank** (see the clean-copy record).
- Nothing on the answer page saves the answer or puts a passage into a working document.
- The answer never says that something important may be missing for this kind of matter, except in general words.

## Recommendation, not adopted
1. Fix printing before any officer tries the build.
2. Close the two gaps in the task pages: arrest by the civil police, and what follows a summary court martial. Both are common, and neither is covered. This adds content to the pages, so it needs the usual check.
3. Show the matching task page first when the question is of that kind, instead of the same five links each time. To be tested on questions not used here.
4. These 14 questions are now seen. Do not tune to them.

Files: `tools_pkg/usability_score.py`, `tools_pkg/usability_tasks_2026-12-25.py`.

## Task-page candidate at 926b69b4 (read against the held text, not run; 25 December 2026)
Two new groups on the disciplinary page: "Civil police and criminal courts" (Army Act 69, 70, 104, 105, 125, 126) and "After a summary court-martial" (161, 162, Rule 133, 164, 165); section 121 joins the safeguards. **Every provision fits its heading.** Two are missing:
- **BNSS 521**, delivery of an arrested person to the commanding officer. Army Act 104 and 105 cover only arrest at the commanding officer's request and arrest of deserters, so the common case, a soldier arrested by the police for a civil offence, is not covered.
- **Armed Forces Tribunal Act 15**, the appeal against a court-martial. Without it the group shows the petition as the only remedy.

The 14 usability questions showed these gaps, so they cannot measure the gain; that needs fresh questions. Whether the groups are added is for the owner (the existing task pages stay as decided).
