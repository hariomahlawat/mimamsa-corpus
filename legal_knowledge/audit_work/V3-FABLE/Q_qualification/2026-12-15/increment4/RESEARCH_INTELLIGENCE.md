# Legal research intelligence: findings and changes the producer can make

Date: 2026-12-15. Preliminary. Based on a read of `claude/r1-ai-research` at `624b957c` and on the two
developer-visible question sets in `V3-S1/queries/` (36 and 60 questions, both marked not protected). No
protected material was opened. Nothing was run against the application; the measurements quoted from `V3-S1`
are the producer's own.

Points marked **(checked)** I confirmed in the code myself. The rest come from a code-mapping pass and should
be treated as leads.

## 1. The main finding

**The research assistant does not use the parts of the application that were measured to work best.** They
exist, they are tested, and they are switched off or bypassed on the assistant's path.

| Capability | State in the code | Measured effect (producer's `V3-S1`) | On the assistant's path |
|---|---|---|---|
| Provision index (one unit per section or rule) | Built; off by default **(checked: `Program.cs:216`)** | Section and rule lookups 84 of 84 at rank 1 | Not used |
| Military glossary (quarter guard, red-ink entry, AWL…) | Built; off by default **(checked: `Program.cs:218`)** | Primary-provision recall at 10: 0.42 → 0.58 on the 60-question set | Not used |
| Any filter by document type, court or date | Supported by search | — | Assistant passes an empty filter **(checked: `Api.Agent.cs:115`)** |
| Provision list for plain-language questions | Built | — | Skipped, because the assistant calls search with `plainAfterConfirmation: true` **(checked: `SearchService.cs:259`)** |
| Amendment versions, omitted flags | Loaded | — | Shown on the document page only |
| Citation graph, "cited by" counts | Built as candidates | — | Not used |

The passage search the assistant does use placed a relevant result first for 2 of 30 situation questions, by
the producer's own measurement.

## 2. What the question sets say about sources

Each development question names the provisions a correct answer rests on. Matching those against what can be
quoted:

| | 60-question set | 36-question set |
|---|---|---|
| Rests on the Army Act alone (quotable today) | 25 | 11 |
| Also needs Army Rules; every rule tests complete under the provision-level proposal | 30 | 20 |
| Needs a rule that does not test complete (r.17, r.132, r.172, r.182) | 5 | 5 |

So about half of realistic commander questions cannot be answered with a quotation until the Army Rules can be
quoted. This is the practical case for `PROVISION_LEVEL_PROPOSAL.md`. Three of the 60 questions are flagged by
their author as outside the held law (administrative discharge, medical boards, deserters' effects), which
matches items 3 and 6 of the coverage list.

## 3. Changes, in order of value

**A. Retrieve statutes and judgments in separate lanes.** Run the provision index for the statute lane and the
passage search, filtered to judgments, for the authority lane. Give each a fixed share of the evidence slots
(for example three and three). Today one ranked list serves both, and statute passages that repeat the
question's words crowd judgments out.

**B. Turn the glossary on for the statute lane.** It is the largest measured gain. The producer already records
the risk of over-reach; keep the glossary's expansions visible in the answer ("searched also for: military
custody") so a wrong expansion can be seen.

**C. Add a second hop from provision to authority.** Once the statute lane has named a provision, search
judgments for that provision by identifier ("section 69 Army Act", "rule 22"), which the identifier tier
already resolves. Order by the existing cited-by count. This needs no model and gives the researcher the
judgments that actually apply the provision, which a plain-language question rarely retrieves.

**D. Find qualifying material structurally, not by asking the small model.** The model's "contrary" label is
recorded by the producer as weak. Two deterministic sources are better:

- *For a provision:* its own provisos, exceptions and explanations. The rule records already mark these as
  separate clauses. Always show them with the provision they qualify.
- *For a judgment:* passages in the second-hop results containing treatment words (overruled, distinguished,
  per incuriam, not good law, doubted, confined to its facts), and any candidate overruling edge in the graph
  touching a retrieved judgment. Show these as "possible later treatment, not verified".

**E. Read a date from the question and state its effect.** A simple pattern for dates and years is enough to
start. Use it for three things:

1. choose between the Penal Code family and the 2023 codes at 1 July 2024, and say which was chosen and why;
2. show each provision's recorded version status and any omitted flag next to its quotation;
3. when no date is given, say that the answer assumes present law.

The comparison at 1 July 2024 already exists in `EvidenceAssessor`; it is not connected to the assistant.

**F. Fix the planner prompt.** It tells the model to name "Pension Regulations" and "Entitlement Rules". The
1982 Entitlement Rules and the 1961 Pension Regulations are not held, so those queries cannot succeed. Build the
list of instrument names from the index at start-up. Its single worked example concerns disability pension;
the producer already found the model copying it into unrelated questions. Use two short examples from
different areas, or none.

**G. Show the model the right 360 characters.** Passages are cut to 360 characters for the relevance step. If
that is the head of the passage, the words that matched may not be in it. Cut a window around the matched
terms, and for a provision always include the number and heading.

**H. Compose the answer from a fixed frame, not free prose.** Synthesis is off because its support checks can
be bypassed. A frame needs no such checks, because it contains only labels and quotations:

1. the provision that governs, quoted, with its scope label;
2. its provisos and exceptions;
3. authorities applying it, quoted;
4. possible later treatment or contrary passages;
5. what was not checked (currency, applicability to the facts, sources not held).

This gives the researcher a reasoned shape without any generated statement of law.

**I. Measure the assistant, not only search.** There is no answer-quality measure for the assistant. The
60-question set gives one cheaply: for each question, is a primary provision among the evidence shown? Report
it per stage (arrest, summary trial, inquiry, discharge…). Run it before and after A to C.

## 4. What I did not do

- I did not run the assistant or the search bench, to keep clear of the producer's builds. Every effect size
  above is the producer's earlier measurement or an expectation, not a new result.
- The question sets were written by AI agents, as the producer's own review notes. A set from a serving officer
  is still missing. Gains on these sets may not carry over.
- Items C, D and E are designs, not tested changes.
