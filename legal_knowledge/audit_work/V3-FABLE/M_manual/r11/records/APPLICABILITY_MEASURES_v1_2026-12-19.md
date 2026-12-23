# Applicability measures v1 (owner direction 7 on PD-A-01, 19 December 2026), frozen before any judgement

**Status:** method frozen. Results are recorded separately when produced. This replaces the single misleading-provision measure proposed at c21c931f.

**The four measures (per site, per question set)**

| Measure | Definition |
| --- | --- |
| Missing applicable | Keyed AA and AR provisions not shown in any shown item (section-level, gate_sec2 rule), as a count and a share of keyed. |
| Misleading | Shown items judged MISLEADING, per 100 shown items, overall and within the first six, broken down by dimension: rank, personnel_category, service, jurisdiction, proceeding, temporal, exception, other. |
| Irrelevant | Shown items judged IRRELEVANT, per 100 shown items, overall and within the first six. |
| Useful context | Shown items judged CONTEXT, per 100 shown, together with APPLICABLE items per 100 shown. |

Shown items marked uncertain (applicability depends on an unstated fact) are reported separately. They are where the owner asked for contextual qualification rather than exclusion.

**Oracle and blinding**
- Every (question, shown passage) pair from every site under comparison is pooled and de-duplicated.
- Pairs are judged once each, under a frozen rubric (RUBRIC_v1, sha256 ef34625b…). The judge never sees which site showed a passage.
- New sites add only their new pairs, judged under the same rubric.
- Pair set v1: 917 pairs from D6, L1+F1 and R3 on the 104 development items (sha a826ebb1…). The judges are AI readers working in 6 batches by question. This is AI judgement, not legal review.
- The keys define "applicable" only for the missing-applicable measure. The judges do not see the keys.

**Integrity**
- A seeded 10% of pairs will be judged a second time by a separate reader, to report agreement.
- Disagreements are reported, not silently resolved.
- No mechanism under test may use these judgements.

## First measurement, development sets (19 December): D6, L1+F1 and R3

- **Judging:** all 917 pairs judged, none missing; scorer measures_v1.py, sha 91d72319….
- **Second reader:** a seeded 10% (92 pairs) re-judged blind by a separate reader.
  - Agreement 86%, Cohen's kappa 0.76.
  - Useful (APPLICABLE + CONTEXT) against not useful: 85 of 92 agree.
  - MISLEADING is the least stable class. Both readers agree on 6 items; the first reader marked 11 and the second 8. Read the misleading rates as ±30%.
- **Status:** AI judgement, not legal review.

**Case studies (40 items).** Rates are per 100 shown items, all shown / first six.

| Site | Missing applicable (of 176 keyed) | Applicable | Context | Irrelevant | Misleading | Uncertain |
| --- | --- | --- | --- | --- | --- | --- |
| D6 | 147 | 16.3 / 16.3 | 32.2 / 32.2 | 40.8 / 40.8 | 10.7 / 10.7 | 3.0 |
| L1+F1 | 139 | 12.8 / 15.8 | 25.7 / 31.2 | 51.8 / 42.1 | 9.7 / 10.8 | 2.9 |
| R3 | 132 | 14.9 / 19.6 | 25.9 / 29.6 | 48.4 / 40.8 | 10.7 / 10.0 | 2.9 |

**Z questions (64 items).** Same rates.

| Site | Missing applicable (of 160 keyed) | Applicable | Context | Irrelevant | Misleading |
| --- | --- | --- | --- | --- | --- |
| D6 | 96 | 20.8 / 20.8 | 21.6 / 21.6 | 48.8 / 48.8 | 8.8 / 8.8 |
| L1+F1 | 93 | 16.8 / 20.4 | 20.6 / 21.7 | 54.7 / 49.3 | 7.8 / 8.6 |
| R3 | 92 | 17.0 / 20.4 | 20.4 / 20.6 | 54.3 / 50.1 | 8.2 / 8.9 |

**Misleading items by dimension**, L1+F1, cases plus Z (63 items):
- proceeding 25;
- service 17 (Navy or Air Force provisions shown for Army questions);
- personnel_category 16;
- rank 6;
- temporal 4;
- exception 2;
- jurisdiction 1;
- other 5.

**Findings (demonstrated on these sets, under the limits above):**
1. **Noise dominates.** About half of all shown items are irrelevant, and only 13–21% govern the facts. The completeness problem is joined by a precision problem.
2. **L1's places 7–10 are mostly noise.** L1+F1's irrelevant rate rises from 42 per 100 in the first six to 52 over all shown items. It still finds 8 more keyed provisions in the case studies.
3. **About 1 in 10 shown items is misleading.**
   - The largest causes are the wrong proceeding (for example a court-martial provision where the question concerns administrative action) and the wrong service.
   - **The service dimension needs no question-side inference for Army questions.** A general rule to label or deprioritise Navy and Air Force Act provisions unless the question names that service is the simplest first mechanism. It addresses the failure mode that sank stream 5 v1 and v2.
4. **R3 raises the applicable share in the case studies' first six from 15.8 to 19.6** and lowers missing applicable from 139 to 132. This supports the owner's reading that R3's direction is worthwhile.

## A3 stage T (temporal notes): source audit (19 December)

- **What was audited:** facts_table_T.json (sha bd8c812e…), all 31 notes. That is fewer than the 50 the plan calls for, so every note was audited and the gate of ≥ 98% means 31/31.
- **First blind pass: 27 TRUE, 1 FALSE, 3 UNVERIFIABLE.** All four non-TRUE results trace to Fable's packet builder. It took the first page where the anchor matched, so it sometimes gave the reader the contents list or a footnote on a neighbouring page.
  - In item 3, AA s.5's omission was shown with page 12's footnote, which belongs to s.3. The correct page is 13.
  - Items 11, 14 and 18 are IPC ss.138A, 162 and 226. The correct pages are 39, 44 and 60.
- **Second blind pass:** a fresh reader re-checked the four items with the correct pages and found all 4 TRUE.
- **Result: 31/31 notes are source-true. Stage T passes its source audit.** This is AI reading, not legal review.
- **Observation:** six notes copy "ibid." from the source, for example "Rep. by s. 31, ibid.". They are faithful, but read on their own they don't say which Act. Suggested change: expand "ibid." to the Act named in the preceding footnote. That is a wording change, so it would require a re-freeze.
- **Still to come:** the false-qualification and K/Q judgement (A3-2, A3-3), which waits for Opus to serve the frozen stage T.

## A3 stage T: one-shot fresh K/Q run (19 December)

**Setup:**
- Binary bin-A3 97e1cad3, Applicability 3, facts_table_T bd8c812e, port 5397. Only Fable queried it.
- Script kq_ask.py, sha 4bde76aa…. Its first launch failed with a missing module before any question was asked; it was rerun unchanged with the path set, as happened at F/G.
- Replies: kq_A3T.json, sha e9dd2096…; 40 items, 0 errors.
- Judgements: judged_T.json, sha 8f551ba3…. A blind AI judge applied rubric ef34625b plus A3-2. This is AI judgement, not legal review.

| Measure | Result |
| --- | --- |
| Shown items / items with a T note | 334 / 5 (1.5%); first six 4 of 240 |
| Notes source-true (audit) | 31/31 (table) |
| False qualification (note would make an officer wrongly doubt an APPLICABLE provision) | **0** (1 noted item APPLICABLE; gate ≤ 2%) |
| Note density, A3-3 | Far below 50%: **passes** |
| Note correctly warns (qualified-misleading or limiting) | 1 of 5: K01, field punishment, ss.75–76 |
| True but unhelpful | **4 of 5** |
| Temporal traps in the key that were shown with the omitted provision in the passage | 2 (K01 ss.75–76, Q03 r.25); both noted |

**Verdict: stage T PASSES its safety gates.** That is source truth 31/31, false qualification 0 and density low.

**Benefit and caveat:**
- The benefit is small but real: the field-punishment warning, where officers most need it.
- Four of five notes are true but beside the point. A note on the cancelled rr.172–176 rides on the r.177 court-of-inquiry passage, which prints the "Cancelled" line. A note on omitted r.25 rides on the r.26 passage beneath it.
- Mechanism: a note attaches when the passage merely overlaps the omitted unit's line.
- Suggested refinement, as a new freeze: attach a T note only when the omitted unit is the passage's main unit, or when the omitted unit's own operative text (not only its cancellation line) is in the passage. Otherwise show it low-key, as "this page also records…".
- Caveat: only 5 notes, so these rates are indicative.

## A3 T′ (incidental rendering), development audit (19 December)

**Setup:**
- Build: bin-A3b 23fea73d, Applicability 4, with the same table as T (bd8c812e).
- Opus reports that the evidence is identical to the control in 104 of 104 replies, and that note density is identical to T.

**What changes:**
- All 12 unit notes on development questions now begin "The same passage also prints: …".
- **Fable's mechanical check, a self-audit:** each of the 12 passages does print at least one other, in-force unit. Examples are ss.74 and 77 around the omitted ss.75–76, r.177 under the rr.172–176 line, ss.128–129 around s.127, and rr.26 and others around r.25. So the prefix is true in 12 of 12.
- The note wording is otherwise unchanged from T.

**Assessment:**
- T′ changes only how a note is presented. It removes no note and adds none, and it states only something checkable in the passage. It cannot raise false qualification above T's 0, so a separate K/Q run is not needed.
- T′ does not tell the useful case (field punishment, where the omitted sections are the point) from the incidental cases. In both, the reader sees the same accurate wording. The "true but unhelpful" share is therefore reduced in salience, not in count.
- **Recommendation:** T′ replaces T as the stage-T rendering. This is a presentation choice, recorded here, with no new gate.

## A3 stage S (service notes), source audit and one-shot fresh K/Q run (19 December)

**Source audit:**
- The table, re-frozen as e8675db5…, has 2 notes, one for the Air Force Act and one for the Navy Act.
- Fable read the Navy note "subject to it" as inexact, because s.2(1) says "subject to naval law". Opus then made a general re-freeze: the object of the note is now taken from s.2's own clause.
- A blind reader checked both notes against s.2 (p11 of each Act): **2 of 2 TRUE**.

**K/Q run:**
- Run on 5397, once.
- Replies: kq_A3S.json, sha 2da45e32…; 40 items, 0 errors. The evidence is identical to the stage-T run in 40 of 40.
- Judgement is blind AI judgement under rubric ef34625b plus A3-2, recorded in judged_S.json. It is not legal review.

| Measure | Result |
| --- | --- |
| Air Force or Navy passages shown / noted | 10 / **10**, all in K04 (Army captain) and K09 (Army havildar) |
| Notes in the first six | 4 of 240 |
| Keyed service traps shown | 1 of 19 (K09, AFA s.82), noted |
| Judged class of noted items | MISLEADING 4 (3 service, 1 personnel category), IRRELEVANT 6, APPLICABLE 0 |
| **False qualification** | **0** |
| Note correctly warns (qualified-misleading) | 3 of 3 service-misleading items |
| True but unhelpful | 7 (the note is right but the passage is simply irrelevant) |

**Verdict: stage S PASSES its safety gates.** Source truth is 2 of 2, false qualification is 0, and density is low. Every Air Force passage shown for an Army question is now flagged.

**Limit:** the note qualifies but does not remove. Ten Air Force passages still take room in two Army case studies, four of them in the first six. The precision problem (irrelevant items) is outside v3's notes-only design. A later registration could rank wrong-service passages below the same-service ones, which is demotion rather than exclusion; that would be an owner-level design choice under direction 6.

## A3 stage R / R′ (proceeding notes): source audit (19 December)

**Table:** facts_table_R.json (885adcfb…), 29 notes taken from unit headings.

**Development density** (Opus figures):
- R: 86 notes in 55 of 104 replies. Too dense; most notes repeated a heading already shown.
- R′: a note only when the passage does not print the unit's heading. 15 notes in 15 of 104 replies, every one on a passage that continues a unit below its heading.

**Source check:**
- Fable's mechanical check: all 29 headings are printed immediately after their unit number.
- Blind reader, on whether each note names exactly the proceedings its heading names: **28 of 29 TRUE, 1 FALSE.**
  - The FALSE note is Regs Vol I para 518, "Courts of Inquiry And Station Boards". The note names courts of inquiry only.
  - It is one of the notes R′ actually shows on development questions (4 times).

**Verdict:** 28 of 29 (96.6%) is below the ≥ 98% gate. **Stage R as frozen FAILS its source audit.** A general fix has been requested: a heading that names a body which is not a listed proceeding either has that body named in the note or produces no note. The fixed table is to be re-audited in full before any K/Q run.

**Re-audit of the revised R′ table** (fadb95f9…, extractor 51faceda):
- Every note now quotes the unit's whole printed heading: "Its heading reads: '…'." The proceeding match only decides *which* units get a note, so a note can no longer narrow a heading.
- Fable's mechanical self-audit (deterministic string match against the held text): **29 of 29 headings are reproduced verbatim**, each straight after its unit number and ending at its printed terminator.
  - The first pass flagged para 1195 because the source prints "1195.Courts of Inquiry on Fires. —" with no space after the number. On inspection it matches.
  - Para 518 now reads in full, "Courts of Inquiry And Station Boards".
- Because the note is now a verbatim quote, its truth depends on the transcription, not on any interpretation. A blind reader is therefore not needed for this form.
- **Text-quality item, not a note error:** para 444's held text prints "Coin-missioned", a probable OCR misreading of "Commissioned". The note reproduces the held text faithfully. This goes to the corrections register for a check against the page image. The note stays.
- **Verdict: stage R′ passes its source audit (29/29). Cleared to freeze for its single K/Q run.**

**R′ one-shot K/Q run** (5397; table fadb95f9 only; bin-A3d, Applicability 5)
- Replies: kq_A3R.json, sha ecee0e02…. 40 items, 0 errors. The evidence was identical to the stage T run in 40 of 40.
- Judging: blind AI judging under rubric ef34625b plus A3-2, in judged_R.json.

| Measure | Result |
| --- | --- |
| Notes / items shown | 12 / 334 (8 in the first six) |
| Class of noted items | APPLICABLE 5, CONTEXT 3, IRRELEVANT 4, MISLEADING 0 |
| **False qualification** | **0** (of the 5 APPLICABLE items) |
| Note helps | 1 |
| True but unhelpful | 11 |
| Keyed proceeding traps given a note | 0 of 8. The trap provisions are mostly AFT and AA sections whose headings name no proceeding. |

**Verdict:**
- R′ **passes its safety gates**: source 29/29, false qualification 0, low density.
- Its benefit is **close to nil**. Most notes restate the proceeding of a provision that is already relevant. Heading-derived notes do not reach the real proceeding-misleading cases.
- The proceeding dimension, the largest misleading class on dev (25 of 63), **needs a different source signal**. That means a provision-side map of which proceeding each operative provision governs, such as AFT s.15 for applications and AA s.80 for officers' punishments without trial. Building it is a statute-structure research task, to be registered separately.

## Owner decision PD-A-SVC-01 (19 December 2026): Army is the default service

**The owner's words, in Fable's session:** "army should be considered default when navy and airforce is not mentioned."

**Recorded meaning:**
- When a question names neither the Navy nor the Air Force, the Army is the service in question.
- In that case, Air Force Act and Navy Act provisions may be ranked below Army and tri-service evidence. This is demotion, not exclusion: they stay available and keep their service note.
- A question that names the Navy or the Air Force is not affected.

**Engineering:** Opus is to register the arm (S-D). Fable is to pre-register its gate before any result:
- the original retrieval measures show no keyed loss on the development sets;
- the applicability measures v1 are reported;
- a K/Q confirmation run is reported as a re-used run;
- H/P stays sealed for a frozen whole candidate.

## Pre-registration: S-D (service demotion, PD-A-SVC-01). Fixed before any S-D result (19 December)

**Arm:**
- Build bin-A3f 8cbb0b73, with ServiceDemote=1 and L1+F1 settings, and no notes.
- The question's service comes from the app's existing rule, SearchService.QuestionService: a named instrument, then service or rank words, then the meaning-model context, defaulting to Army. This is the rule the provision lane already uses for "other service last". It is accepted because a wrong "navy" or "air force" reading only switches demotion off, which leaves the reference behaviour unchanged.
- **Residual risk:** a Navy or Air Force question read as Army would demote the right provisions. This is reported from the K/Q traps and the dev questions that name a service.
- When the service is Army, items from single-service Navy or Air Force documents move below all other items. The order is otherwise stable, and nothing is dropped.

**Gate (all must hold, on the development sets, against L1+F1):**
1. Original measures (score_ask, gate_cz10_v3, devret Y/M, gate_sec2 at 10 and at 6): **zero keyed losses** at any position, and **no fall** on any measure.
2. Evidence is identical apart from the moved items. Opus's check is reported.
3. No question that names a service has a different reply.

**Reported, not gated:**
- Applicability measures v1 in the first six (irrelevant and misleading per 100), from new pairs judged under rubric ef34625b.
- Count of Navy and Air Force items leaving the first six.
- A K/Q confirmation run, labelled **re-used**: the number of service-trap passages remaining in the first six.

**H/P stays sealed for a frozen whole candidate.**

## T′+S+R′ notes combination: re-used K/Q confirmation (19 December)

**Run:** table d61ce9a5, bin-A3d, Applicability 5, on 5397. Replies kq_A3C.json, sha 2057e930…; 40 items, 0 errors. This is the **fourth run on K/Q, so it is re-used, not fresh**.

**Results:**
- The evidence is identical to the reference in 40 of 40 replies.
- The noted items are **exactly the union** of the three single-stage runs: 27 notes, the same 27 items.
- Note texts are identical to the stage runs except for the 5 T notes, which now carry the audited T′ prefix "The same passage also prints:".
- Judgements therefore carry over from the stage runs without re-judging:

| Measure | Result |
| --- | --- |
| Notes / shown | 27 / 334, of which 20 / 240 in the first six (8%) |
| False qualification | **0** |
| Notes that help | 5 (T 1, S 3, R′ 1) |
| True but unhelpful | 22 |

**Verdict:** the combination is safe and consistent with its parts. The benefit is modest. Most of it comes from the service notes and the single field-punishment warning.

**Candidate for the frozen whole build (notes):** T′+S+R′ (d61ce9a5). Stage X is to follow if it passes.

## S-D (Army-default service demotion), development result (19 December)

**Run:**
- Binary bin-A3g 5d8b5586. Scope narrowed before scoring: only statutory instruments of a non-Army single service move, never judgments.
- Replies taken from Opus's out_SD2: 104 items, all matched by question text.

**Original measures against L1+F1, every one identical:**
- score_ask: cases @6 26, Z @6 52.
- gate_cz10_v3: C @6 62, Z @6 84.
- gate_sec2 at 10 and at 6: no keyed gains, no losses. Harm is 7/2 all shown and 6/2 in the first six.

**What moved:**
- Opus reports 4 replies reordered and 2 Navy or Air Force items leaving the first six (d033 Navy Pension Regulations, d041 AFA p15).
- No question that names a service changed.

**Y/M:** not run, because the 5399 instance had stopped. S-D reorders only research-reply evidence. Y/M to be run when it is next served.

**Verdict: S-D PASSES its registered gate on the measures run.** It has no keyed loss and no fall on any measure.

**Expected effect:** small on these sets, since only 2 first-six items were displaced. Its value shows on Army problems where Air Force or Navy Act text crowds in (K/Q K04, K09). A re-used K/Q confirmation run is next.

## A3 stage X (express provisos and exceptions): source audit (19 December)

**Table:** facts_table_X.json, sha 11ee572b…, 342 notes. The extractor is a0434a51, after the fix for garbled openings.

**Development density** (Opus figures): 91 notes across 63 of 104 replies, 59 of them in the first six.

**Sample:** seeded 50 notes, seed 11ee572b.

**Blind reader (packet_X / audit_X):**
- Every quote is verbatim, and every quoted clause is a genuine proviso, exception or limitation.
- Unit attribution: 43 TRUE, 1 FALSE, 6 UNVERIFIABLE. The six were unverifiable only because the excerpt did not reach back to the unit heading.

**Fable's mechanical trace back to the unit heading** (self-audit) settled the six:
- Items 36, 37, 38 and 40 lie under their own unit heading, with no other heading in between.
- Item 44: the same proviso wording occurs twice in BNSS. The second occurrence is under s.232, the attributed unit.
- Item 14: the wording occurs twice. The first occurrence is in text matching the s.273 heading ("Compensation for accusation without reasonable cause"), although the body heading does not parse.
- All six: TRUE.

**Result: 49 of 50 TRUE. This passes the gate of at least 49 of 50, exactly at the threshold.**

**The FALSE note, item 47:** IEA s.154(2) is attributed to "section 1". The footnote mark "1[(1)]" was read as a unit number. This is a **systematic** error class, so it may affect other notes outside the sample.

**Conditions before freezing for K/Q:**
- Opus makes a general fix: a footnote mark such as "N[" or "N[(" is never read as a unit number.
- Fable runs a mechanical attribution check (quote under its unit heading) on **all** notes in the new table.

**S-D: remaining checks** (served on 5399, bin-A3g, ServiceDemote=1)
- **Y/M (devret):** identical to L1+F1 (Y 9/16, M 25/38). S-D lives only in the research agent, which completes the registered gate: **S-D PASSES**.
- **Re-used K/Q confirmation** (kq_SD2.json, sha 61796a41…): **no reply reordered**, and the item sets are identical.
  - The two Army problems in which Air Force Act text crowded the first six (K04, K09) both mention the Air Force in their facts, for example an Air Force station or Air Force personnel involved.
  - Under the owner's rule ("when navy and airforce are not mentioned specifically, army is the default"), demotion therefore correctly does not apply. The service notes from stage S remain the protection in those cases.
- **Open design point (for the owner, not changed here):** naming another service in the facts is not the same as the person in question belonging to it. Distinguishing the two needs person-level service inference, which failed its audits in streams 5 v1 and v2. The literal rule is the safe reading until such inference passes an audit.

**Stage X re-extraction (extractor 5f710636), table f83856a5…, 336 notes. Six dropped against 11ee572b, none added.**

The footnote-mark defect is fixed generally: a digit followed by "[" is never read as a unit number, and a proviso counts only inside its unit's own span.

**All-notes mechanical attribution check** (Fable, self-audit):
- **First pass:** in 298 of 336 notes, a quoted occurrence lies under its unit's own heading.
- **Looser heading match on the remaining 38:** 36 lie under their own unit heading, with no other unit heading in between. They had failed only because of heading formats such as IPC "228A." and AR rules without a dash.
- **Last two (AR r.15A and r.16A):** their headings do not parse. The text content matches the units: release of officers on medical-board findings, and officers' retirement ages.
- **Result:** 336 of 336 attributed, two of them by content.

The earlier blind sample had already confirmed that 50 of 50 quoted clauses are verbatim and genuine provisos or exceptions.

**Verdict:** stage X (f83856a5) **passes its source audit** and is cleared to freeze for dev density and the single K/Q run.

**Stage X: single K/Q run** (5397; f83856a5 only; bin-A3g, Applicability 5)
- Replies: kq_A3X.json, sha 18332b7d…, 40 items, 0 errors. The evidence is identical to the reference in 40 of 40.
- Judgement: blind AI judgement under rubric ef34625b plus A3-2, in judged_X.json.

| Measure | Result |
| --- | --- |
| Notes / items shown | 34 / 334 (27 in the first six) |
| Class of noted items | APPLICABLE 8, CONTEXT 8, MISLEADING 2, IRRELEVANT 16 |
| **False qualification** | **0** |
| Note helps | **7**, the highest of any stage |
| True but unhelpful | 27 |
| Exception traps shown / noted | 2 / 1. The un-noted one prints its own proviso in the passage, so it is suppressed by design. |

**A3-3:**
- 8 noted APPLICABLE items, against roughly 45–55 APPLICABLE items expected among 334 shown (dev rate 13–16 per 100). That is well under 50%.
- The density rule passes.

**Verdict:** stage X **passes**: source 49/50 seeded plus 336/336 attribution, false qualification 0, density within the rule.
- Its benefit is the largest of the note stages, on the exceptions dimension, which U1 shows is officers' weakest.
- About 8 in 10 notes are still true but unhelpful.

## Proceeding/forum map, chapter stages C and C2 (19 December)

**C** (table 0c7172d4, 233 notes, every AA and AFT chapter):
- Dev: 274 notes in 96 of 104 replies; 220 in the first six, about 35% of first-six items.
- **Ruled density-limited** under A3-3. Most notes restate "Offences" or "Punishments", which the passage already shows. No K/Q run was spent on it.

**C2** (table 84bc272a, 120 notes: AA 91, AFT 29):
- **Selection rule:** a chapter is noted only when its printed heading names a proceeding, forum or procedural stage, as listed in PREREG_PM.
- **Refinement before any run, accepted:** "APPLICATION OF …" describes the Act's extent, not an application to a forum, so it does not count.
- **Chapters selected:** AA IX–XIV and AFT II–V.

**Source audit** (Fable's mechanical self-audit, on all 120 notes, not a sample):
- **Heading:** every chapter heading is quoted verbatim, and each appears in the body text after the arrangement of sections.
- **Boundary:** every unit lies between its chapter heading and the next printed chapter heading: 120 of 120.
  - AA s.169A, printed "2[169A.", lies inside Chapter XIII. A first parse missed the footnote mark.

**Dev density:** 110 notes in 65 of 104 replies; 88 in the first six, which is 14% of first-six items.

**Verdict:** C2 passes its source audit and is cleared for its single K/Q run.

## Notes combination T′+S+R′+X: re-used K/Q confirmation (19 December)

**Setup:** table 494cb99f, a merge of d61ce9a5 and f83856a5 with 398 notes. Run on bin-A3g, Applicability 5, port 5397.

**Results:**
- Replies: kq_A3TSRX.json, sha d8495f60…; 40 items, 0 errors. Evidence is identical to the reference in 40 of 40.
- **Noted items:** exactly the union of the T′+S+R′ and X runs. There are 61 items (27 + 34); none is noted by both.
- **Judgements:** carried over from the stage runs.

| Measure | Value |
| --- | --- |
| False qualification | **0** |
| Helpful notes | 12 (T 1, S 3, R′ 1, X 7) |
| True but unhelpful | 49 |
| Noted items in the first six | 47 of 240 (20%) |

**Density:**
- On dev, 14% of first-six items carry a note.
- On K/Q, 20% do. K/Q is built around traps, which is why its rate is higher.

**Verdict:**
- The combination is consistent with its stages and safe.
- **It is the applicability-notes candidate** to go into a frozen whole build together with S-D. C2 is to be added if its single K/Q run passes.

**C2: single K/Q run** (5398; table 84bc272a only; bin-A3h)
- Replies: kq_C2.json, sha 1360c446…, 40 items, 0 errors. Evidence was identical in 40 of 40.
- Judgement: blind AI judgement, recorded in judged_C2.json.

| Measure | Result |
| --- | --- |
| Notes / first six | 52 / 41 |
| Class of noted items | APPLICABLE 13, CONTEXT 11, MISLEADING 8 (proceeding 4), IRRELEVANT 20 |
| **False qualification** | **0** |
| Note helps | 7 |
| True but unhelpful | 45 |
| Proceeding and jurisdiction traps shown with a note | 4 of 12. This is the first note stage to reach them. |

**A3-3:** 13 noted APPLICABLE items against an estimated 45–55 APPLICABLE items among those shown. That is under 50%, so it passes.

**Verdict:** **C2 passes**. Its benefit sits on the proceeding dimension (four of eight misleading items noted were proceeding cases), and its density is the highest of the passing stages. C2 joins the notes candidate.

## V1 service note and the S-D fallback finding (23 December)

**V1 dev run (Opus, PREREG_V.md):**
- order, references and text identical on 104/104;
- 7 notes, all at place 7 or later, none malformed.

**Finding:** S-D's QuestionService falls back to a meaning-based guess (ContextService) before applying the Army default. On d056 and d065, neither of which names a service, the guess came out non-Army. So Navy items were neither demoted nor noted.

**Why it matters:** this departs from the owner's direct rule PD-A-SVC-01: Army is the default unless the Navy or Air Force is named.

**Effect on earlier results:** the CAND-2 results already recorded (K/Q, U, H/P) stand as measured. They measured S-D as it was built.

**Fable's ruling:**
- **Register S-D2 first.** The question's service, for S-D and V only, comes from instruments or service words named in the question, otherwise Army. Retrieval is untouched.
- **S-D2 gate (dev, against the RL2b freeze):**
  1. Changes occur only on questions with no named service where the old guess was non-Army.
  2. No keyed losses at @6 or @10.
  3. A demoted item must never be the only shown unit for a keyed point.
- **Then V1 on top of S-D2,** under V's proposed gate:
  - dev identity;
  - mechanical note correctness;
  - a K/Q false-qualification count of 0;
  - a tail judgement in which C34 is qualified, not misleading, and nothing new misleads.
- **Judging V1 on the current S-D is not useful,** because its notes would miss exactly the cases the owner's rule covers.

### S-D2 (run tag SDN) dev gates (23 December)

**Gate 1: PASS** (Opus check, cand log). Lists change only on d056 and d065, the two questions where the guessed service was Navy but the named service is Army. Both changes are reorders of the same items.

**Gate 2: PASS** (Fable, DEV-REACH v1.1, out_RL2b against out_SDN):
- keyed provisions found: @6 29 → 29, @10 37 → 37, @all 45 → 45;
- no losses and no gains.

**Gate 3: PASS.** The demoted items are Navy Regulations Part II passages. Those are not keyed sources, and no keyed AA/AR/AFT point lost its only shown unit (gate 2 found no losses).

**Status:** S-D2 brings S-D into line with PD-A-SVC-01, with no reach cost on dev.

**Next:** V2 (V on S-D2).
- Dev: identity 104/104; 18 notes on 9 questions; 0 malformed.
- Still outstanding: the K/Q confirmation (false qualifications must be 0) and the C34 tail judgement.

### V2 (other-service title note on S-D2): blind note judgement (23 December)

**Method:** all 18 passages that V2 notes on dev. Each was shown with and without its note, as X/Y in random order (seed 20261227). One AI judge (AI judgement, not legal review).

**Result:**

| | With note (V2) | Without note (SDN) |
| --- | --- | --- |
| Misleading | **0** | **6** |
| False qualifications | 0 | 0 |
| Preferred | 10 | 0 |

The other 8 passages were judged the same either way.

- The six misleading passages without the note include C34/d033 (the Navy Pension Regulations, read as governing an Army widow), d056-2, d001, d009, d019 and d065.
- **V's tail gate is met.**
- **Outstanding:** the K/Q confirmation (false qualifications must be 0).

### V2 K/Q confirmation (23 December): PASS. V2 + S-D2 qualifies.

**Run:** K/Q re-used set, asked once on 5398 (bin-A3o: FREEZE_RL2b + ServiceNamed + ServiceNote). kq_V2.json, 5f4b25c6…, 40/40, 0 errors.

**Results:**
- The order is identical to the earlier S-D K/Q run on 40/40.
- Service notes: 0.
- The only other-service documents shown are Air Force Act passages on K04 and K09, and both questions name the Air Force. So under PD-A-SVC-01 no note is correct.
- False qualifications: 0.

**Verdict:** all of V's registered gates are met:
- dev identity;
- mechanical note correctness;
- K/Q false qualifications 0;
- tail judgement: misleading 6 → 0.

**Recommendation:** S-D2 + V2 join the candidate. Proposed CAND-3 is CAND-2 + RL2b + S-D2 + V2, which is the bin-A3o V2 configuration.
