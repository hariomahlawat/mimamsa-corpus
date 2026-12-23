# Audit of existing knowledge mechanisms against the CAND-3 runtime (owner direction 2)

Fable, 23 December 2026. Read-only. Drafted by a read-only agent over the engineering branch local/a-arms (CAND-3 frozen at ecb136b2; code read at 17f8200e, whose later commits are dev diagnostics only) and Opus's configuration records. Fable spot-checked the key wiring claims in the Web Program.cs: glossary off, MIML on, related-provisions off, procedure sets unreferenced. Counts only; no MIML or Regulations text.

## CAND-3 runtime path

1. The ask route rejects questions over 1,000 characters.
2. There is no planner model (NoPlanner), so the query is the question verbatim.
3. The statute lane combines:
   - lookup plus PlainWords expansion;
   - old-to-new code successors;
   - MIML paragraph fusion;
   - a meaning-search lead;
   - a heading lead;
   - plain ranking.
4. The selected items follow, then the L1 clause items (one per verbatim clause), then the remedy append (RL2b).
5. Notices close the reply: law status, code change, also-close, manual-compare, applicability and service notes.

## Findings

| Mechanism | What exists | Used at runtime in CAND-3 | Built but disconnected from retrieval |
| --- | --- | --- | --- |
| **Knowledge graph** | Runtime GraphBuilder, published at start-up. The offline C13 graph has about 45,000 candidate edges, 171 reviewed, and no APPLIES_PROVISION edges. The C11 case-citation graph has 23,222 edges; statute–judgment links number 11,077. StatuteRelations covers instrument families, repeal and correspondence. ProvisionIndex holds printed cross-references (refers_to). There are also the lane tables: remedy, implementing, disposal and forum map. | **Partial.** The graph itself is not used in retrieval. Only these are: the remedy append lane, code successors, post-retrieval status notices, and applicability notes. | Graph-citing guidance (set only by a bench flag). The ProvisionIndex printed cross-references: the agent never uses them, and the related-provisions option is off. The C13 and C11 offline graphs. The C16 knowledge rows. The implementing table (IL3 pending integration) and the disposal table. |
| **Vocabulary** | A built-in military glossary: 84 entries, 279 terms, marked not legally reviewed. 27 proposed additions, not applied. PlainWords: 28 rules, centred on the Army Act. bge-m3 meaning search. 15 instrument aliases. Code-name rules. | **Partial.** PlainWords, meaning search and aliases are on. **The glossary is off** in both the agent path and the search page, although an earlier search-page measurement (V3-S1) recorded recall@10 gains. | The agent glossary (set only by bench and test flags). The search-page glossary (needs two flags left unset). The proposed additions. The l3 terms. |
| **MIML-derived relations** | Private units: 410 provision note units. Manual Part I: 352 paragraphs with 455 references to provisions. 10 Manual procedure sets: 1,902 candidates, 1,684 active, 1,482 typed links. A MIML locator scaffold. | **Yes, lexically.** BM25 matches the question against the paragraphs, and the provisions those paragraphs cite enter the lane (weight 0.5; skipped when an instrument or provision is named). Notes are embedded in the meaning vectors. A manual-compare notice is shown. | **The procedure sets and their 1,482 typed links**, which are the only MIML-derived relation set: no application code refers to them. The locator, which is not wired. The paragraph index (bench only). No MIML edges exist in the graph. |
| **Issue decomposition** | A model planner (up to 3 sub-queries); a clause splitter on punctuation; clause fusion (R1/R2/R4); judgment issue tags (3,948 judgments, 25 topics); a commander task map. | **Partial.** With no planner, the only query is the question itself. L1 re-queries each verbatim clause for statutes only. **No legal issues are inferred.** | The planner (no model in CAND-3). Clause fusion. The judgment issue tags. Commander tasks (graph and statute routes only). Two serve-script variables (MeaningClauses, Siblings) that no code reads. |

## What this implies for the owner's two approaches (proposal)

**Approach A, implicit legal relationships.** Build first from **existing, source-derived, disconnected** relations, not from new hand mappings:
- **A1:** ProvisionIndex printed cross-references, classified by RT1 (operative, exception, proviso, limitation, incidental).
- **A2:** co-citation of provisions within Manual Part I paragraphs (455 references) and within the procedure sets' typed links (1,482). These relations are general, written by the Manual's authors, and not tied to any question.
- Either is appended as hypotheses ("related provision: …"), never as facts or conclusions.

**Approach B, everyday-to-legal vocabulary.**
- **B1:** connect the existing glossary (84 entries, already measured on the search page) to the agent path, as **added** queries. The original searches are kept and results are appended.
- **B2, only after B1:** extend coverage with general vocabulary drawn from source definitions.
- Before use, Opus must record the provenance of the glossary and of the 27 proposed additions. Anything derived from dev failures must be excluded from the test (owner direction 4).

**Hygiene.** Remove or wire the two dead serve variables. Record CAND-3's settings as the single source.

**Status.** This audit is a self-audit aid, not independent verification. Each claim cites code or file paths in the agent's working notes.
