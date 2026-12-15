# Independent architectural recommendations

**Status:** research opinion for the owner. Not binding, not an implementation approval. Where it rests on something I measured or read, it says so; where it is judgement, it says that.

**Basis:** the pilot (`../B_pilot/`), the trials (`../C_validation/`), the retrieval baseline (`../A2_retrieval/`), the taxonomy analysis (`../D_graph/`), the research survey (`RESEARCH_SURVEY_EVIDENCE.md`), and a reading of the intelligence architecture package on `claude/v3-streamA-exec`.

## Verdict on Astra's ten recommendations

| # | Astra's recommendation | My view | Basis |
| --- | --- | --- | --- |
| 1 | Keep signed releases, PostgreSQL, lexical search, provenance and gates | **Agree** | Nothing in the pilot needed more. The pilot's whole store is three small files |
| 2 | Build a small replayable legal-evidence layer first | **Agree, and it is smaller than proposed** | The pilot does it in about 240 lines with no model call |
| 3 | Take one complete legal issue end to end | **Agree. Done** | `../B_pilot/` |
| 4 | Bitemporal modelling | **Agree in substance; simplify the mechanism** | See R3 below |
| 5 | Record speaker and evidence roles | **Agree; this is the highest-value item** | Four real attribution traps in three judgments |
| 6 | Keep AI discoveries apart from approved authority | **Agree; enforce in the schema, not by label** | `../D_graph/` section 2 |
| 7 | Preserve withdrawn and overruled knowledge | **Agree** | The Article 227 answer changed three times in a night; each version is reproducible |
| 8 | Defer RDF, ontologies and rule runtimes | **Agree strongly** | Survey: no measured benefit; pilot needed none |
| 9 | Ten-family pilot before a hundred | **Agree, with an exit test** | `../C_validation/TEN_FAMILY_VALIDATION_PLAN.md` |
| 10 | .NET 10 baseline | **No view on the merits** | Outside what I tested. The evidence layer is plain data and runs on any stack |

I do not dissent from any of the ten. My disagreements are about order, about what is missing, and about how much of the wider intelligence package should be built at all yet.

## Where I differ

### R1. The binding constraint is a legal adviser, not architecture

Every result tonight ends at the same wall. Whether a statement is a holding, what a disapproval reaches, which bench prevails: no check I built and no model I ran can settle these, and the models disagree with each other on them (29, 36 and 44 "holdings" from the same three judgments).

The intelligence package has eleven documents, three review rounds and seventeen plus nine findings on serving, revocation, claim verification and agent tool contracts. It has no named person who can say a proposition is right. Until one is appointed, every feature downstream of "approved authority" has nothing to serve.

**Recommendation.** Treat the appointment of a Legal Reviewer as the critical path. Size all near-term engineering to what is useful with AUTH-LEDGER empty: search, status labels, evidence display, research candidates clearly marked.

### R2. Fix retrieval before building anything on top of it

Measured on the held corpus with a plain lexical baseline:

- For "can a soldier challenge an Armed Forces Tribunal order directly in the High Court by writ petition", the controlling Supreme Court decision is **not in the top 100**.
- Searching "Dharamvir Singh v Union of India" puts the judgment itself **37th**, behind judgments that cite it.

The application's own search may do better; it should be run on the same 38 queries. But these failures come from the corpus's shape (4,000 High Court judgments repeating the words of a few hundred authorities), so any ranker without a notion of authority will share them.

An agent, a graph or a rule engine fed from a search that cannot find the leading case will reason confidently about the wrong cases.

**Recommendation.** Before any agentic or GraphRAG work: case-name and citation fields with exact match; a citation-count prior; court weighting; status labels. All deterministic, all cheap, all measurable with `../A2_retrieval/`.

### R3. "Bitemporal" needs two things, and neither is a temporal database feature

What the pilot needed:

1. **Legal time.** Each proposition and treatment carries the date it took effect. A query has an `as_of` date.
2. **System time.** An append-only log of ingest, correct and withdraw events. A query may name a `known_as_of` instant.

That is one date column and one log table. It does not need system-versioned tables, temporal extensions or range types across the schema. Range types are worth using in exactly one place: section versions, where a text is in force from one date to another.

What bitemporal modelling does **not** solve, and the design should say so:

- **Retrospective effect.** When a larger bench says an earlier decision "does not lay down the correct law", was the law always so? The engine flags this and stops. It is a legal question per case.
- **Undated boundaries.** The held Army Act record prints an amendment date as "6-9-192". No model fixes a typo in the source.
- **Change by reference.** Army Act section 69 has not been amended, but "civil offence" has pointed at a different penal code since 1 July 2024. The section's own history shows nothing. Dependencies between instruments need their own edges.

### R4. Role labels need a deterministic first pass

Speaker role is the most valuable thing the evidence layer records, and tonight it was assigned by reading. Reported Supreme Court judgments carry headings ("Submissions on behalf of...", "Held:", the headnote block before the judgment proper) that a parser can use. High Court and Tribunal orders are less regular.

**Recommendation.** Build a heading-based role segmenter for reported judgments first. Use a model only for spans the segmenter cannot place, and mark those `AI_PROPOSED`. Measure both against a sample a legal adviser labels.

### R5. Do not let a model build the graph

The survey found weak or negative evidence for graphs built by language models in legal retrieval. The pilot shows why: the edges that matter (this case doubts that one, to this extent) are exactly the ones models get wrong or state too widely. My own proposition P-PD-3 was too wide and passed every automated check.

**Recommendation.** Three kinds of edge only, each from a different source and never merged: extracted citations (deterministic), curated navigation (the owner's taxonomy), and reviewed treatments (the evidence layer). No model-written summaries of nodes or communities.

### R6. The curated taxonomy is an asset with a narrower reach than hoped

It is a provision index for Army Act, Army Rules and evidence-law work. It has no node for the Tribunal Act, the Air Force Act, pension rules or the 2023 criminal laws, and the pilot family is almost absent from it. By a crude match, few of its files correspond to judgments in the served corpus.

**Recommendation.** Use it as a navigation route and as a guide to what the owner considers important to ingest. Do not design retrieval around it. Finish the reconciliation of the local collection first; until then it describes documents the application mostly does not serve.

### R7. Treat omission as the main risk, and measure it

Tonight's real errors were two omissions and one overstatement, all mine, all invisible to deterministic checks, all found by a second reader. Every architecture document I read concentrates on verifying what is asserted. None measures what is missing.

**Recommendation.** Make the adviser's random sample of unflagged items a required step (methodology, Tier 3 item 4). It is the only estimate of undetected error.

### R8. Abstention is a feature with two failure modes

The engine's most useful outputs were `CONTESTED`, `UNSETTLED` and the flags. But the small model over-abstained on a question with a clear answer. A system that hedges everything is as unhelpful to a commander as one that is confidently wrong.

**Recommendation.** Score over-abstention explicitly (rubric R9) alongside prohibited statements.

### R9. Scope the first research edition to what can be honest

**Recommendation for a first edition, with AUTH-LEDGER at v0:**

- Search that finds the authority (R2).
- Every judgment page shows known later treatment, labelled "research candidate", with the treating passage quoted.
- Every provision page shows its version history, its undated or missing history, and cross-instrument dependencies.
- Evidence spans with roles, so a reader sees at a glance whether a sentence is the Court's or counsel's.
- No generated legal conclusions. The pilot's answer classes can be shown as a research aid for the few families done, marked as such.
- The feedback mechanism in `../E_feedback/`.

This is less than the intelligence package describes. It is also something a legal adviser could start checking on day one.

## What I would not build yet

| Item | Why not yet |
| --- | --- |
| Agent orchestration, tool contracts, budget reservations | Nothing approved to act on; retrieval not yet reliable |
| A rule-pack engine for operational eligibility | The gate is closed at v0. The pilot's thirteen plain rules were enough for one family; generalise after ten |
| GraphRAG answer generation | Survey evidence weak; R5 |
| Dense retrieval | Worth a trial after R2's cheap fixes, judged by the same query file. Must run offline on the target machine |
| RDF, OWL, LegalRuleML | No measured need |

## What would change my mind

- If the application's search already ranks the leading authorities well on the 38 queries, R2 drops in priority.
- If a legal adviser labels a sample and model role labels turn out reliable on hard passages, R4's deterministic segmenter matters less.
- If the reconciliation shows most curated files do match served documents, R6's caution is too strong.
- If ten families show the thirteen rules do not generalise, a rule runtime may be justified earlier.
