# R1.1: legal reasoning, answer generation and training data (research note, 17 December 2026)

Status: independent research. Nothing here is legal validation, and nothing is promoted to authority. No model was trained.

## 1. Main finding

The project already holds what a structured answer needs, and it is not connected to the assistant.

In early December the Manual work produced 1,839 checked statements of law ("candidates") across ten procedural subjects. Each is one short statement in the project's own words, typed (power, duty, right, condition, exception, step, consequence), tied to an actor, and anchored to an exact quotation from the held Act, Rule or judgment, with a verdict on how well the anchor supports it.

I tested this base against the eight development questions the local model answered in the written-answer run.

| | Written by the local model (two settings) | Present in the statement base |
|---|---|---|
| Acceptable answers | 0 and 1 of 7 and 6 | n/a |
| Questions where every required point is held as a checked statement | n/a | 7 of 8 |
| The eighth (a subject the library does not hold) | confident yes, both settings | no statement held, so the right outcome is "not held" |

Examples: the three-year limit for trial, when it starts, and the offences it does not cover are held as separate statute-confirmed statements; the model gave a flat three years. The ceiling on a summary court martial's sentence is held with both ranks; the model said seven years. Who may pardon is held under the pardon section; the model answered from the confirmation section.

Limits of the base: it covers 128 Army Act sections and 110 Army Rules, but only 12 of the 37 offence sections. 503 statements carry an open question for a competent reader. It was produced by AI extraction with checks, not by a lawyer.

## 2. How an adviser works a question, and how to represent it

| Adviser's step | Representation in Mimamsa | Who does it |
|---|---|---|
| Material facts and issues | An issue frame: person (service, rank class), act or event, date, stage (before charge, hearing, trial, after trial), what is asked (offence, power, procedure, remedy, entitlement) | Fixed form filled by rules and, where needed, a model limited to filling the form. Missing facts become questions to the user, not guesses |
| Applicable instruments | Retrieval of provisions for the issue, in the service's own law | Meaning search, as now |
| Competent authority and dates | Each statement's actor and time fields; the edition and commencement labels already shown on provisions | Lookup, no model |
| Conditions, exceptions, case law | The typed statements on the governing provision, grouped: rule, conditions, exceptions, consequences, what courts added | Lookup, no model |
| Application and conclusion | A conditional conclusion built from the group: "if A and B, the authority may C; not where D". The user supplies the facts; the system does not find them | Template. A model may reword only, and every sentence must map to one statement |
| What is not known | Statements with open questions, provisions not held, facts not given | Shown as such |

The point is that the model never decides what the law is. It fills a form at the start and may polish wording at the end. Everything between is retrieval and lookup over checked statements, each with its quotation.

Governing provision: never the top passage automatically. The frame's "what is asked" selects the statement types (a question about who may pardon selects powers; a time question selects conditions with a time field), and the provision whose statements match is the governing one.

## 3. Answer-generation evaluation (proposed to engineering)

Four arms on identical evidence, graded blind with the rubric frozen on 17 December:
1. Extractive: the governing clause quoted and named.
2. Structured from the statement base, where statements exist; extractive otherwise.
3. The present local model.
4. Other local models already on the machine.

Each fault is assigned one cause:

| Cause | Test |
|---|---|
| Retrieval | The governing provision was not among the passages |
| Selection | It was among the passages but the answer used another |
| Reasoning | Right provision, wrong or incomplete rule drawn from it |
| Unsupported | A statement not found in any cited passage |
| Citation | Statement right, cited passage wrong |
| Abstention | Declined where the text answers, or answered where it does not |
| Model limit | Malformed or empty output |

On the first run, the 12 faulty answers across the two settings split as: retrieval 3, selection 1, reasoning 4 (right provision, rule incomplete or wrong), unsupported where it should have declined 2, empty 2. Nine of twelve faults lie after retrieval.

## 4. Training and evaluation data from examination material

Finding: no military law examination papers, directing staff solutions or model answers are held in the project. Illustrative records below are therefore built from material that is held (public Act text and the statement base), in the project's own words. If the owner supplies papers, they go through the same route.

Record structure (one question, one record):

| Field | Content |
|---|---|
| id, source, source_class | Paper, year, question number; class: examination paper, staff solution, case study, project-written |
| authority_state | Who wrote the answer and whether a competent person has confirmed it |
| facts | The scenario as given |
| issues | Each legal issue, typed as in the frame |
| instruments | Provision identifiers, with edition and date |
| reasoning | Steps: rule, condition, exception, application, each tied to a provision or statement id |
| conclusion | Conditional where facts are missing |
| law_as_on | The date the answer is correct for |
| currency_check | Result of checking every cited provision against the held current text |
| use | knowledge, training, validation or acceptance; one only |

Qualification before any use:
1. Provenance and permission recorded; restricted material stays out of anything that leaves the machine.
2. Every cited provision resolved to held text. An answer citing an omitted or amended provision is kept as a historical record and marked, never used as current law.
3. Solution checked against held text; disagreements go to a competent reader and are not settled by a model.
4. Near-duplicates across years grouped, so a group falls on one side of a split only.

Separation: split by paper and by scenario group, never by question. Acceptance material is taken out first, by someone who does not build the system, and stored apart with hashes only disclosed. Suggested shares: knowledge and examples 50%, training 20%, validation 10%, acceptance 20%. Staff solutions used as knowledge are never also used to score.

Uses, in order of value and safety: independent evaluation (highest; realistic multi-issue questions are what the project lacks); reasoning examples shown to a model as worked patterns; knowledge-base statements after the checks above; fine-tuning last, and only if the first three show a gap that examples cannot close. Fine-tuning on a few hundred answers risks teaching dated law fluently.

Illustrative records (from held public text; not from any paper):

- Facts: a sepoy absented himself; four years later he is apprehended. Issue: may he be tried. Reasoning: general three-year bar; start of period; the bar does not apply to desertion; absence without leave is a different offence and is barred unless the start rule saves it. Conclusion: turns on which offence the evidence supports; state both branches. Instruments: Army Act sections 38, 39, 122.
- Facts: a commanding officer of the rank of major holds a summary court martial and awards six months' imprisonment. Issue: validity of sentence. Reasoning: the ceiling depends on the rank of the officer holding the court; below lieutenant-colonel it is three months. Conclusion: sentence exceeds the power; remedy by review or petition. Instruments: Army Act sections 120, 162, 164.
- Facts: a question asks whether a category of personnel introduced in 2022 is governed like a regular soldier. Issue: application of the Act. Reasoning: the instruments are not held. Conclusion: not answerable from the library; name what is missing. This record trains and tests abstention.

## 5. Retrieval evaluation prepared

Two further closed sets are written and hashed, unrun: 18 Army Rules and procedure questions and 10 questions that need more than one instrument. With the earlier sets (26 plain-English, 22 and 14 service) they are development checks. The formal acceptance sets remain unrun.

## 6. Recommendations

1. Connect the statement base to the assistant as arm 2 of the evaluation before trying any further model. It needs no generation and already holds the points the model missed.
2. Extend the base to the offence sections (25 of 37 missing) by the same extraction and checking route.
3. Add the issue frame as a visible form: service, rank class, date, stage, what is asked. It removes the service and date guessing that caused several misses.
4. Ask the owner for any examination papers and solutions that may be used. Take the acceptance share out first.
5. Do not fine-tune at this stage.
