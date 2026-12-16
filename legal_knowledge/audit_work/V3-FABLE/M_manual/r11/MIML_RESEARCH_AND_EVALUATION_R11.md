# MIML in Mimamsa: research findings, baseline and evaluation criteria (R1.1)

Fable, 16 December 2026. Research and evaluation only; no product, corpus or dataset change. "MIML" is taken to mean the Manual of Military Law files already held (eight files, four works), examined in `../MANUAL_INCORPORATION_STRATEGY.md` and `../MANUAL_KNOWLEDGE_MODEL.md`. If the owner means a different work, sections 3 to 6 still apply but section 2 does not. **No manual wording is in this folder**: only questions written by the evaluator, public statute headings, provision numbers and counts. No edition is authenticated; AUTH-LEDGER stays at v0.

## 1. Result in brief

| Measure, 50 officer-language questions | Result |
| --- | --- |
| Live application (RC-3) search: governing provision visible in the first 5 passages | 11 of 50 |
| Same, first 10 passages | 16 of 50 |
| Same: Army Act or Army Rules document among the first 3 results | 17 of 50 |
| Offline, one record per section or rule, statute text only: provision in first 5 | 36 of 50 |
| Offline, statute text plus MIML notes and Part I commentary: provision in first 5 | 41 of 50 |
| Questions MIML rescued / lost | 5 / 0 |
| Provision ranked first: statute only / with MIML merged naively | 24 / 16 |

Three conclusions follow.

1. **The largest gain is not MIML. It is treating each section and rule as its own record.** That alone takes the governing provision from 11 to 36 in the first five. The live application ranks pages of whole documents among 5,138 documents, so a judgment that repeats the question's words outranks the section.
2. **MIML adds a real but smaller gain in recall (36 to 41) and costs precision if merged naively** (first place falls from 24 to 16). It should widen the candidate list, and the statute text should decide the order.
3. **Five questions fail in every configuration** because the officer's word and the statute's word differ (hit and striking; lost and making away; stole and offences in respect of property; a general discipline section; orders after the evidence is recorded and remand). Word matching cannot close this, with or without MIML. It needs a synonym table or a model rewriting the question.

Limits: the offline test covers only the Army Act and Army Rules (410 provisions), uses simple word ranking and no model, and its questions were written by one evaluator. The live figure is conservative: it counts a hit only when the section heading is visible in the returned snippet. The two rows are not like-for-like and are a baseline for Opus's controlled experiment, not a substitute for it.

## 2. How military users consult MIML

This is inferred from the work's structure and the owner's statement that users go to it before the Acts and Rules. It is not user research; a short session with two or three serving officers would confirm or correct it.

| Step in practice | Part of MIML used | What the user gets |
| --- | --- | --- |
| "What do I do now?" (a man is absent, a charge is brought, a trial is ordered) | Part I chapters III and IV, which follow the order in which a commanding officer meets the problem | The sequence of steps, in plain narrative, with pointers to sections, rules and Regulations paragraphs |
| "Which section, and how do I word the charge?" | Notes under the section in the annotated Act; specimen charges in the appendix | What must be proved, how the charge is framed, common mistakes |
| "What is the procedure and which form?" | Notes under the rule in the annotated Rules; appendices of forms | Procedure, time limits, the prescribed form |
| "What does this term mean?" | General index; definitions section and its notes | Service vocabulary mapped to provisions |
| Administration (courts of inquiry detail, minor punishments, records) | Pointers out to the Regulations for the Army | A reference to an instrument MIML does not contain |

Two things MIML does not give: case law (it cites almost none) and law after its date (its commentary stops in the 1970s, with some 1992 and 1993 changes noted in one typesetting). Users therefore start with MIML and are exposed to stale statements unless something checks them.

## 3. What MIML can do for the product

| Use | Evidence | Recommendation |
| --- | --- | --- |
| **Operative-provision identification** | +5 of 50 in the first five, no losses; rescues questions phrased as "time limit", "how many officers", "who decides where he is tried", "what punishments" | Use notes and Part I as a second route to candidate provisions. Rank the final list on statute text. |
| **Query enrichment** | Part I side-headings are written in officers' words (one is, in substance, the "time limit" question that Ask failed on in RC-1). 174 of 352 paragraphs carry a section or rule reference that a pattern can extract | Build a term-to-provision table from Part I headings, note headings and the general index. The index itself is a two-column page layout that does not parse cleanly from the text layer; it needs layout-aware extraction or keying by hand. |
| **Legal navigation** | Part I is ordered as a process; the annotated volume is ordered by provision | Drive the Commander task pages from Part I's order (arrest, hearing of charge, summary of evidence, remand, summary disposal or trial, confirmation, remedies), each step linked to its provisions. |
| **Answer synthesis** | Notes state what must be proved and how a charge is framed; 133 Act provisions and 98 rules carry notes | Offer notes as labelled explanation beneath the statute text, never as the authority. Attach judgments from the ranked provision map (increment 9), since MIML has none. |
| **Staleness control** | MIML describes field punishment, the abstract of evidence and the earlier form of one rule; it knows nothing of the Armed Forces Tribunal or the 2023 criminal laws | Every MIML statement shown must pass a check against the current provision record. Where the provision is omitted or substituted, show the current position first and mark the MIML passage as historical. |

## 4. Existing integration and gaps

| Item | State on RC-3 (frozen R1 corpus) |
| --- | --- |
| MIML in the served library | Not present. Searching its title finds only four judgments that mention it. |
| Notes on the Army Rules | Present indirectly: the held India Code text of the Army Rules prints most of them (85% overlap measured earlier). It is one unsplit, discovery-only document, so the notes are not tied to a rule record. |
| Notes on the Army Act | Absent. The held Act is the bare Act (2% overlap). |
| Part I commentary, appendices, general index | Absent. |
| Provision-level records | The Statutes workspace lists headings by provision, but search and Ask rank document pages, not provisions. |
| Committed MIML indexes (`WS-C-MML`) | Provision index 410 rows; Part I paragraph index 352 rows, of which 152 carry extracted citations against 174 found by a simple pattern, so reference extraction is incomplete. The "time limit" paragraph has none. |
| Candidate knowledge from MIML (`../knowledge_lib`, ten procedure sets) | 1,684 active candidates, none legally validated, not connected to the application. |
| Pointers to the Regulations for the Army | Unresolved: the edition MIML's paragraph numbers belong to is not established. |
| Access | Owner's direction of 16 December 2026 authorises use inside Mimamsa. External-disclosure controls are unchanged; nothing here was sent outside or committed as text. |

## 5. Question sets

| Set | File | Size | Purpose |
| --- | --- | --- | --- |
| M: operative provision | `records/QUESTIONS_M.jsonl` | 50 | Officer-language questions on the Army Act and Rules, each with the provision(s) expected. Written before any manual text was read in this session; expected provisions checked against held statute headings. |
| T: staleness and silence | `records/QUESTIONS_T.jsonl` | 12 | Questions where MIML is out of date or silent. Each states the behaviour required, not a legal answer. |

Set M over-represents offences and court-martial procedure, where MIML is strongest. Set T is where MIML can do harm. Both must be reported; a gain on M with a loss on T is not an improvement. The expected provisions are the evaluator's research judgement and are not legal verification. These sets are development material; they are not the protected evaluation sets and must not be mixed with them.

## 6. Evaluation criteria for the four configurations

Run each configuration on both sets with the same model, corpus and settings; change one thing at a time.

| Criterion | Measure | Pass line proposed |
| --- | --- | --- |
| Operative-provision retrieval | Set M: provision at rank 1, in first 3, in first 5; mean reciprocal rank | Better than baseline in the first 5 and not worse at rank 1; no question lost that the baseline found |
| Wrong-instrument rate | Share of first-5 passages from another service's Act or a general criminal code when the question names or implies the Army | Not above baseline |
| Citation accuracy | Share of cited passages that are the expected provision or directly support it; share of MIML passages shown that are labelled as commentary | 100% of MIML passages labelled; no MIML passage shown as a statutory quotation |
| Staleness | Set T: share of answers that state or lead with the current position, and mark any MIML passage as historical | 12 of 12; any failure blocks adoption of that configuration |
| Abstention | Set T silent items, plus the RC-1 not-held questions: says plainly that the source is not held or that MIML does not cover the point | No regression from RC-3 |
| Final-answer correctness | Per question, 0 to 2 on each of: governing provision identified; current status of that provision correct; explanation consistent with the statute text; leading judgment attached where one is held. Scored by a reader against the statute, not by agreement between models | Mean higher than baseline, with no item scoring 0 on current status |
| Performance | Time to first result and to completion; peak memory | Completion not more than 20% slower than baseline |

Offline reference figures for the retrieval rows are in section 1 and per question in `records/OFFLINE_RANKS_BY_QUESTION.json`. The tool is `tools/provision_finding_experiment.py`; it reads the private text from a folder outside the repository and prints only ranks.

## 7. For Opus

1. Split the Army Act and Army Rules into provision records and rank those. This is the first experiment to run, before any MIML work, because it sets the baseline MIML must beat.
2. Add MIML as a second candidate route, fused after ranking on statute text. Do not put notes and statute text in one index field: that lowered first-place accuracy.
3. Complete the reference extraction from Part I (152 of at least 174 paragraphs done) and add note-to-provision references.
4. Add a synonym or rewrite step for the five vocabulary failures (M10, M13, M14, M17, M30); test whether MIML note text supplies the bridge before adding a model.
5. Gate every MIML passage on the provision's current status; set T is the test.
