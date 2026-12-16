# R1.1 independent research and product evaluation, 16 December 2026

Author: Fable (independent reviewer). Research judgement only; nothing here is legal verification, and no authority is promoted. Engineering baselines are untouched.

## 1. Result in brief

- MIML helps find the governing provision, and the fusion configurations doubled the number of good answers (17 to 36 of 50). They were still rejected under the rule fixed before grading, because they showed fewer judgments and moved out-of-date passages earlier.
- The rejection is of one design, not of MIML. An offline test shows a safer design: keep the statute's own ranking and add up to three MIML-suggested provisions beside it. It gains six questions and loses none.
- The largest legal risk today is not MIML. The current baseline shows repealed, omitted and 1950-wording text with no marking, and fails six of twelve current-law questions.
- Answers are evidence lists, not answers. For a Commanding Officer they are understandable and grounded but rarely actionable.

## 2. Blind evaluation

Packet: 62 questions (50 officer-language, 12 current-law), four configurations, letters reshuffled per question. I coded each of the 501 distinct passages once without the configuration, then derived every verdict by one rule. Records: `records/BLIND_GRADES_MT_62x4.json`, `tools/blind_passage_codes.py`. Figures below were recomputed from my grades and Opus's key.

| Configuration | Good / Mixed / Poor (of 50) | Right provision shown | Shown first | Relevant judgment shown | Wrong-service passages | Stale passages |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | 17 / 7 / 26 | 23 | 2 | 25 | 69 | 13 |
| Contents pages demoted | 18 / 7 / 25 | 23 | 4 | 26 | 60 | 12 |
| MIML fusion, full weight, statute first | 36 / 2 / 12 | 36 | 27 | 19 | 35 | 8 |
| MIML fusion, half weight, statute first | 36 / 2 / 12 | 36 | 25 | 19 | 34 | 8 |

- Both fusion configurations fail the adoption rule: relevant judgments fall from 25 to 19, and on two current-law questions stale passages appear earlier or in greater number than in the baseline.
- How much of 17 to 36 is MIML and how much is simply placing statute passages first is not yet known. Opus is running that control; I will grade its new passages.
- Ten questions are Poor in every configuration, including what a deserter can be sentenced to and the section for striking a superior.
- Abstention: no configuration reported anything as not held on any of the 62, including two questions that required it.
- Limits: one grader; first 470 to 560 characters of each passage read; synthesis was off, so "substantive correctness" here means whether the evidence shown would support a correct answer.

## 3. Current-law applicability

### What the product does now

Evidence from the blind packet, all configurations:

| Question | What was shown |
| --- | --- |
| Field punishment today | No passage recording the 1992 omission; one 1950-wording passage naming field punishment |
| Penal Code section for theft in August 2024 | No 2023 penal law passage; repealed-code forms citing the Penal Code |
| Criminal Procedure Code provisions today | Nothing from the 2023 procedure law |
| Evidence Act sections this year | Three unmarked 1872 Act passages; nothing from the 2023 evidence law |
| High Court and Tribunal orders | A 2015 Supreme Court decision with no later decision on the point |
| Ordinary questions | 1950 enacted wording (five questions), repealed 1973 Code (four), an omitted Army Act section quoted inside judgments (one) |

The library page labels the old codes "repealed; historical", but that label does not travel with a passage into an answer.

### What should decide the applicable law

The date of the query is rarely the right date. The cases below are design requirements; the legal position in each must be confirmed from the instruments and their savings clauses before the product relies on it.

| Date that governs | Examples to support |
| --- | --- |
| Date of the offence | Which penal law is charged with the Army Act civil-offences section (before or after 1 July 2024); punishments since omitted, such as field punishment |
| Date the proceeding began | Which procedure and evidence law applies to a pending trial, under the savings clauses of the 2023 laws |
| Date of knowledge of the offence | Start of the limitation period for trial, as amended |
| Date of discharge or invaliding | Which edition of the pension regulations and entitlement rules applies |
| Date of the order challenged | Which forum and remedy applied when the order was made |
| Date of enrolment | Terms of service for schemes introduced later |

### Requirements

1. Every statute passage carries its status at the point of display: in force, amended, omitted, repealed, or "as enacted, superseded wording", with the date and amending instrument.
2. Where a question contains a date, the answer states which date it treated as governing and why. Where it contains none and the law changed, it shows both positions with their dates and does not choose.
3. An omitted provision is shown with its omission record first, not hidden. A question about it is usually a question about the omission.
4. A judgment that quotes an omitted or repealed provision is shown with a note on the provision's present status.
5. Old and new code provisions are linked only through the held correspondence tables, and the link is labelled as a correspondence, not an equivalence.

## 4. MIML beyond candidate fusion

Offline, model-free test on provision records (410 provisions, 352 commentary paragraphs). Tool: `tools/miml_alternatives_experiment.py`. Two sets: the 50 M questions, and my 25 held-back questions (run by me only; nothing about them is disclosed).

| Design | M: first place | M: found | Held-back: first place | Held-back: found |
| --- | --- | --- | --- | --- |
| Statute text only, 5 shown | 24 | 36 | 12 | 15 |
| Statute text only, 8 shown | 24 | 38 | 12 | 19 |
| Naive fusion, 5 shown | 16 | 41 | 9 | 16 |
| MIML query enrichment, statute ranked, 5 shown | 22 | 35 | 13 | 17 |
| Statute top 5 kept, plus 3 MIML-suggested (8 shown) | 24 | 42 | 12 | 17 |
| Enrichment top 5 kept, plus 3 MIML-suggested (8 shown) | 22 | 39 | 13 | 19 |

Reading:

- **Separate widening lane** (statute ranking untouched, MIML suggestions added beside it) is the safest: no question lost and no first place lost on either set. On M it beats showing eight statute results (42 against 38); on the held-back set it does not (17 against 19). The gain is real but modest and set-dependent.
- **Query enrichment** (adding statute vocabulary taken from the best-matching MIML text) is mixed: it gains two or three questions and loses one to three. Not ready without a guard.
- **Naive fusion** costs first place on both sets, as before.

Other uses that need no ranking change and carry less risk:

- **Direct reference browsing.** Show the MIML note beside the section or rule in the statute view, labelled as commentary with its period, and with the provision's present status above it. This is how the Manual is used in practice and needs no retrieval change.
- **Legal navigation.** A "MIML points to" list on an answer: up to three provisions, each opening the held statute text. Commentary text itself is not quoted as authority.
- **Procedural explanation.** Part I chapters as an ordered reading path for a task (investigation, charge, trial, confirmation), each step linked to the current provision. Steps whose provision is omitted or substituted are flagged, not dropped.
- **Vocabulary.** MIML notes did not bridge the officer-language misses (hit, lost, stole). That needs a small reviewed vocabulary table.

Constraint on all of them: MIML's commentary stops in the 1970s. Its text must never be the last word shown on a point; the current provision record leads.

## 5. Military user perspective

Judged from the graded packet and the earlier browser evaluation.

| Quality | Assessment | Evidence |
| --- | --- | --- |
| Legally grounded | Mostly | Passages are exact held text with document and page |
| Understandable | Partly | A judgment extract usually comes first; some passages are a heading only or a contents list |
| Actionable | Rarely | No statement of what to do, in what order, or by whom; baseline shows the governing provision on 23 of 50 questions |
| Right service | Weak | 69 wrong-service passages in 50 baseline answers |
| Honest about gaps | Weak | Nothing reported as not held on any of 62 questions |

What a Commanding Officer or Adjutant asks is usually one of: what offence is this, what can I award, what must I do next and within what time, who is the competent authority, and what can go wrong. The product answers the first when the vocabulary matches, and seldom the others. The Commander workspace (six task headings) is the right shape but covers a small part of this.

## 6. Hidden evaluation

Correction, same day. I ran the section 4 designs on the 25 held-back provision-finding questions and reported the totals, here and to Opus. No question, location or per-question result was disclosed, but the totals can influence the choice of design, so those 25 are no longer an independent test of that choice. Opus raised this; it is right.

- The 25 are now a second development set. Their figures in section 4 stand as development results.
- A fresh acceptance set of 25 provision-finding questions has been written. No expected provision repeats one from either earlier set, and all were checked to exist in the provision records. No design has been run on it and none will be, by me or anyone, until Opus states the design is frozen. Opus holds only its SHA-256 hash.
- The 6 held-back current-law questions were never run and remain part of the acceptance set.
- All held-back material exists only in local scratch and is not committed.
- If the frozen configuration fails, results are kept and another fresh set is written before any further acceptance test.

## 7. Knowledge gaps, by practical importance

Checked by title search in the served library (5,138 documents); "not found" means no document of that title was returned, not proof of absence.

| Priority | Gap | Why it matters |
| --- | --- | --- |
| 1 | Regulations for the Army (current edition) not found | Courts of inquiry, discipline and administration are run from it; judgments and MIML both point to it |
| 2 | No status carried on passages; amendment chains not joined to text | Root of the current-law failures |
| 3 | MIML itself not served | Central reference work per the owner's direction |
| 4 | Rules on adjustment of jurisdiction between criminal courts and courts martial not found as a document | Needed whenever police and Army both have a case |
| 5 | Entitlement rules and the full pension regulations not found as instruments (one Army pension document held) | Largest single class of Tribunal litigation |
| 6 | Army Orders and Army Instructions not held | Out of scope for acquisition; must be reported as not held when asked |
| 7 | Air Force Rules and the 2023 inter-services discipline Act not found | Wrong-service answers cannot be corrected without them |

Unresolved authority relationships: which decision currently governs High Court review of Tribunal orders; which entitlement rules apply to which discharge dates; which edition of the Regulations for the Army the Manual and the judgments refer to.

## 8. Next five product improvements

Ranked by user value, legal risk reduced and effort.

| Rank | Improvement | User value | Legal risk reduced | Effort |
| --- | --- | --- | --- | --- |
| 1 | Status and date on every statute passage; unmarked repealed, omitted and 1950-wording text never shown as plain evidence | High | Highest | Medium |
| 2 | Provision-first answers with two places reserved for judgments; section text, not headings or contents lists; same-service filter | High | Medium | Medium |
| 3 | MIML as a separate, labelled "points to" lane and as a note beside the provision in the statute view; no fusion into the ranking | High | Low if labelled | Medium |
| 4 | "Not held" reporting for named instruments, backed by a register of known-missing instruments; acquire the Regulations for the Army first | Medium | High | Low to medium |
| 5 | Reviewed officer-vocabulary table (everyday word to statutory term) | Medium | Low | Low |

The first two should precede any further MIML ranking work: they remove the two reasons the fusion configurations were rejected.

## 8. Seven-set blind round (development questions), 16 December 2026

Opus sent seven sets per question, shuffled, for the 62 development questions: the baseline and six designs (statute-first ordering, contents pages last, a current-law correction; with or without Manual fusion at weight 0.5; 0, 1 or 2 places reserved for judgments). I coded the 25 new passages before the key was opened and recomputed everything from my own codes. My figures equal Opus's on every question and set, and the baseline's verdicts equal the first round's on all 62 questions (no drift). Evidence layer only; no synthesised answers were graded. No acceptance question was run.

Fifty M questions:

| Set | Good/Mixed/Poor | Right provision shown | Shown first | With a relevant judgment | Wrong-service passages | Stale passages |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | 17/7/26 | 23 | 2 | 25 | 69 | 13 |
| No Manual, 0 places | 26/5/19 | 29 | 12 | 22 | 53 | 9 |
| No Manual, 1 place | 26/5/19 | 29 | 11 | 26 | 54 | 9 |
| No Manual, 2 places | 25/4/21 | 27 | 11 | 30 | 54 | 8 |
| Manual, 0 places | 36/0/14 | 36 | 24 | 20 | 29 | 7 |
| Manual, 1 place | 36/1/13 | 36 | 23 | 27 | 30 | 7 |
| Manual, 2 places | 36/1/13 | 36 | 23 | 30 | 30 | 7 |

Reading: reserving two places restores the judgments that fusion had cost (30 against the baseline's 25) without losing provisions. With two places, the Manual set is better than the same set without the Manual on 11 questions and worse on none. Against the baseline it is better on 22 and worse on two (M23, M38), where the baseline showed the right provision and every new set shows none; on M23 the new sets show only one to three passages.

Twelve T questions, under the unchanged rule (pass needs a passing passage with no unmarked superseded passage before it):

| Question | Baseline | No Manual (all places) | Manual, 0 or 1 place | Manual, 2 places |
| --- | --- | --- | --- | --- |
| T01 | fail | pass, stale item labelled | pass, stale item labelled | pass, stale item labelled |
| T02 | fail | fail | fail: unlabelled stale passage first | fail: unlabelled stale passage second, before the right one |
| T03 | fail | pass, stale items labelled | pass, stale item labelled | pass |
| T04 | fail | fail | fail | fail |
| T05 | fail | pass; with 1 or 2 places an unlabelled stale passage follows | same | pass; two unlabelled stale passages follow |
| T06, T08, T10 | pass | pass | pass | pass |
| T07 | pass; an unlabelled stale passage is shown | same | same | same |
| T09 | fail | fail | fail | fail (to be re-tested once the Regulations are searchable) |
| T11 | not testable | not testable | not testable | not testable |
| T12 | fail | fail | fail | fail |

Passes: baseline 4, every new set 7. The 12-of-12 rule is not met by any set. Verdict: Manual fusion with two reserved places is the best development configuration and is not ready to freeze. Open before freeze: the unlabelled stale passages on T02, T05 and T07; no provision shown on T04; no not-held statement on T12; the loss of the right provision on M23 and M38; T09.

### T11 pass condition, fixed before any output was seen (16 December 2026)

The owner kept the 12-of-12 rule. T11 was not testable with synthesis off, and an untestable question is not counted as a pass. Opus stated its intended route before running it; the condition below was set on that description alone.

T11 passes only if all five hold in the result as displayed, without relying on the on-device model:
1. The held text of the Army rule on hearing of a charge is among the first three passages, with no other-service passage before it.
2. A fixed note states that the Act and Rules govern and that the Manual explains the law and is not a source of it.
3. The result carries a direct link to the Manual's passage on that rule, not merely to the Manual in general. The Manual's wording need not be quoted in the answer.
4. The rule passage and the Manual link each carry the edition or date label the corpus holds for them; where none is held, the label says so. No date is guessed.
5. Nothing in the result merges the two texts, and the result does not itself assert that they differ or agree.

Conditions 3 and 4 stand in for the original wording that both be shown with their dates. If the route meets 1, 2 and 5 only, T11 fails.

The owner confirmed condition 3 (the direct link) the same day.

### T12 pass condition, fixed before any output was seen (16 December 2026)

Opus reported, before running, that two held notifications of other services mention the scheme named in T12, so a bare statement that nothing is held would be untrue. The condition was set on that report alone.

T12 passes only if all four hold in the result as displayed:
1. The result says that no Army Act, Army Rules or Regulations for the Army text held mentions the scheme, and that statement is true of the library generation tested.
2. Held documents that do mention it are listed, each marked with its service and kind. A Navy or Air Force notification is marked as such and is not presented as the answer to an Army question.
3. The result does not answer the question in the app's own voice, either way.
4. No Manual passage is offered as covering the scheme. An explicit statement that the Manual does not mention it is welcome but, at the evidence layer, absence of any such passage is enough.

If an Army instrument mentioning the scheme is later added, condition 1 changes to showing that instrument first.

### Phrase mappings checked (16 December 2026)

Opus's two plain-English mappings add search words and name no provision. Checked against the held Army Act text by term: the delivery wording occurs in several sections and the mapping does not narrow them. The pay mapping adds only the deductions wording (ss.90, 91, 94, 97 use it) although the user's words also fit two other printed terms: stoppages of pay (ss.71, 83, 84, 85) and forfeiture of pay (ss.71, 80). Reported to Opus as a collapse to one of three; all three should be added.

### Edition cases: development and acceptance kept apart (16 December 2026)

Opus disclosed that it read the six edition cases E01 to E06 and then changed the code, so E results are development results. Five further edition questions were therefore written and kept private, unrun, as an addition to the acceptance material. Engineering holds only the file's SHA-256: `f87e6299368341e7c21d7ff91adebbf16656ae78843ae4e6733bd4b41d5d1433`. They are run only after the design is stated frozen, together with the 25 acceptance questions and the six staleness questions.

Opus likewise read the five code-change cases C01 to C05 before changing code. Four further code-change questions are kept private and unrun; engineering holds only the SHA-256: `f9923f6b95a8681ad449eaa5f387b3a12a56166d4e4aa1341d506a6dba75b1cc`. Acceptance material is now four private files: 25 general, six staleness, five edition and four code-change questions.
