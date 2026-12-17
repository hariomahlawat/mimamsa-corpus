# Military legal reasoning framework (research, Fable, 18 December 2026)

Status: proposed method, prepared by an AI researcher. It is not legally validated and is not a statement of the law. It describes how a question is taken apart before any source is read, so that the application can ask for what is missing and fetch the right provisions. Section and rule numbers are deliberately absent: the framework names kinds of provision, and the retrieval step finds the provision.

## 1. The order a legal officer works in

1. Who is the person: service, rank group (officer, JCO, warrant officer, NCO, other rank, civilian subject to the Act), and whether still serving.
2. When and where: date of the act, date it became known to the authority, whether on active service, whether in India.
3. What happened, in plain terms, and which kind of wrong or event it is.
4. Which forum or authority can deal with it, and whether any bar applies (time, earlier trial, person no longer subject).
5. What steps the law requires and in what order, and what stage the case is at.
6. What exceptions, provisos or special cases displace the general rule.
7. What the consequences are beyond punishment (pay, rank, service, pension).
8. What the person can do about the result, and who reviews it.
9. Whether the law at the date of the event differs from the law now.
10. What cannot be answered from the facts or from the held sources.

Steps 1, 2 and 10 are fact questions for the user. Steps 3 to 9 each map to a family of provisions. The application today does none of this: it searches with the whole question and rewordings of it.

## 2. Categories

For each category: facts normally supplied, facts normally missing, what to ask, issue families, instruments, common exceptions, authority points, and when to stop.

| Category | Usually supplied | Usually missing (ask) | Issue families | Instruments | Exceptions and qualifications to look for | Authority and jurisdiction | Stop and refer when |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Disciplinary: offence | What the person did, roughly when | Rank; active service or not; intent; whether an order was lawful and personal; value or kind of property | Offence definition; attempt and abetment; civil offence | Army Act offences chapter; penal code in force on the date | Graver and lesser limbs of one offence; active-service limbs; offences only certain ranks can commit | None yet | Facts fit two offences and the choice changes the forum; civil offence that a court-martial may not try |
| Disciplinary: disposal | Who the CO is, what he wants to do | Rank of accused and of CO; whether the accused may choose trial; earlier punishment for the same act | Summary punishment powers; hearing of the charge; record of evidence; choice of trial | Act punishments chapter; Rules on investigation; Regulations on discipline | Limits that fall with the CO's rank; punishments that cannot be combined; ranks that cannot be punished summarily | Who may punish whom; who must be told afterwards | The proposed punishment exceeds the stated power or the rank is not given |
| Disciplinary: arrest and custody | That the person is held, for how long | Date of arrest; whether charge heard; reports made | Arrest power; time limits; delay reports | Act arrest chapter; Rules on delay reports | Active-service allowance; release when not tried in time | Who may arrest whom by rank | Custody already beyond a stated limit |
| Trial procedure | The step in dispute | Kind of court-martial; stage reached; whether a judge advocate sits | Convening; composition; challenge; pleas; evidence; finding; sentence | Act courts-martial chapters; Rules trial chapters; evidence law by date | Different rules for the summary court; pleas that stop a trial | Convening and confirming authorities | The answer depends on the kind of court and it is not stated |
| Post-trial | Finding and sentence | How awarded; whether confirmed and promulgated; dates | Confirmation; revision; promulgation; execution; suspension; pardon | Act confirmation, execution and pardon chapters; Rules | Sentences that need no confirmation; one revision only | Confirming and reviewing authorities | Dates of promulgation unknown and a time limit turns on them |
| Remedies | That the person is aggrieved | How the order was made; what has already been tried; dates | Complaint for redress; petition against finding or sentence; tribunal | Act remedies sections; Armed Forces Tribunal Act; tribunal rules | Tribunal limitation and exhaustion; matters outside tribunal reach | Who decides each remedy | Limitation may have run; the remedy lies outside the held sources |
| Administrative | Proposed action (discharge, removal, censure) | Rank; ground; whether notice given; service length | Dismissal and removal powers; discharge authorities; notice | Act service chapter; Rules on termination; Regulations | Cases where notice may be dispensed with; table of discharge authorities by class | Authority depends on rank and ground | The ground is not in the table or policy letters not held are needed |
| Inquiry | That an inquiry is planned or was held | Whether character is affected; whether evidence was on oath | Assembly; rights of affected person; use of the record | Rules on courts of inquiry; Regulations | Mandatory inquiries (long absence, lost arms, returned prisoners) | Assembling authority | Later use of statements at a trial is in question |
| Service and pay | The deduction or status at issue | Rank group; cause; amount; whether by sentence or by rule | Deductions; limits; remission; enrolment validity; privileges | Act pay chapter; Rules on prescribed officers | Monthly ceiling; items that do not count | Who may order or remit | Pay rules outside the Act are needed and not held |
| Pension and disability | Disability, date of leaving service | Date of invalidment or release; medical board finding; percentage; service length | Which entitlement rules apply by date; attributability; aggravation; onus; assessment | Entitlement Rules of the period; pension regulations; Guide to Medical Officers; judgments | Presumptions and their rebuttal; diseases with special rules; cut-off dates | Medical board, sanctioning authority, appellate bodies | The governing instrument for the date is not held, or the page text is OCR-derived and unchecked |
| Property and unsound mind | Event (death, desertion, illness) | Next of kin; nature of property; whether trial pending | Disposal of property; custody and later trial | Disposal of Private Property Act and Rules; Act lunacy chapter | Small estates; delivery to relatives | Committee of adjustment; prescribed officers | Succession questions under civil law |

## 3. What can be done without generative inference

| Step | Deterministic means | Evidence from this cycle |
| --- | --- | --- |
| Detect rank group, active service, dates, stage | Word lists and patterns over the question | Missing-fact prompts matched the independent key's missing fact on 5 of 10 ambiguous questions (rank and active service mostly); it did not detect missing kind of court, manner of award, or the CO's own rank |
| Detect issue families | Concept lexicon: ordinary wording on one side, the statute's own vocabulary for that family on the other | Fired on average 2.5 families per question on the independent set; 28 of 160 expected provisions were reached by no fired family |
| Fetch per issue | One search per fired family over provision-level units, merged | See the decomposition evaluation in the supplementary report |
| Apply exceptions | Typed relations between provisions (exception to, subject to, procedure for, punishable under, authority for) | Not built; 86 of 93 provisions marked amended carry no amending instrument in their text, and proviso coverage in the statement base is partial |
| Choose the law by date | Date-in-force fields per provision version | Not available: the held Act text is current text; omitted sections are empty |
| Decide to stop | Rules: required fact missing; governing instrument not held; text is OCR-derived and unchecked; two issue families conflict | Feasible now for the first three |

What still needs judgement and should stay with a human: choosing between two offences that fit, weighing conflicting accounts, deciding whether a cause was sufficient, and any conclusion that a step taken was unlawful.

## 4. Reusable concepts, not question rules

The lexicon holds about ninety concepts in six facets (offence, jurisdiction, authority, procedure, consequence, remedy). A concept is a legal category that owns a set of provisions; it is not a question. Three rules keep it from growing into a list of special cases:

- a concept is added only when a family of provisions has no concept, never because one question failed;
- the trigger side may hold ordinary words only, and the expansion side may hold only the statute's vocabulary for the family, never a section or rule number;
- every change is measured on a set written by someone who has not seen the lexicon.
