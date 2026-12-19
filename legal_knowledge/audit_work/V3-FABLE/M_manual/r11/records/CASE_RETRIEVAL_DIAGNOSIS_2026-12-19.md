# Why so few expected provisions reach the evidence shown to officers (E2, 19 December 2026)

Fable wrote this under the owner's instruction of 19 December, given in chat: "Investigate why so few expected provisions appear within the evidence presented to officers".

- **Material:** development material only (40 case studies and 64 Z questions). Formal acceptance sets and the fresh F/G set were not used.
- **Site:** E2 (exp18e) on port 5397.
- **Status:** this is self-audit by the evaluator, with keys written by the evaluator. It is not independent verification.

## How the research view builds its evidence

The replies on record show the following:
- **One query, the whole text.** With the planner off, the query is the entire case text (`planned_by: deterministic`). There is no per-question or per-issue search.
- **A small pool.** The evidence is selected by search rank from 8 candidates (`counts.candidates = 8`), and 6 are shown. A case asks 2 to 5 questions and its key lists about 4.4 Act and Rules provisions on average, so one 8-candidate pool cannot cover the issues.
- **Judgments take slots.** Of the 589 evidence items shown, 162 (27%) are judgments and 98 are Regulations. Judgments cost statutory slots, although they can be useful.
- **The "also close" list helps a little.** It names provision headings beyond the six, and covers some issues the evidence misses (see below).

## Measured coverage (cases; Act and Army Rules provisions only)

An issue counts as covered when at least one of its keyed provisions is on a page shown in the evidence. Page match is lenient: one page can carry several provisions.

| What is shown | Issues covered (of 115) |
| --- | --- |
| Research-view evidence (6 items) | 46 |
| Evidence plus the "also close" headings | 55 |

Coverage by facet, evidence only:

| Facet | Covered |
| --- | --- |
| offence | 7 of 13 |
| competent authority | 9 of 16 |
| punishment or consequence | 8 of 17 |
| procedure | 8 of 27 |
| remedy or review | 4 of 14 |
| exception | 2 of 12 |

Procedure, remedies and exceptions are the weakest. These are exactly what a commander needs in order to act correctly.

Flat provision recall, counted at page level, is 57 of 176 on the cases and 76 of 160 on Z. The older `score_ask.py` gives lower figures (31 and 52) because it reads only passages that begin with a section number.

## Simulation of a general remedy (preliminary)

**Method.** For each question in a case, two extra searches through the ordinary passage search:
1. the facts plus that question;
2. that question alone.

From each search, add the first Army Act or Army Rules page not already shown.

**Result:**

| Evidence | Issues covered (of 115) | Items per case |
| --- | --- | --- |
| Research view now | 46 | 5.7 |
| Plus one new statutory page per search, per question | **66** | 9.7 |

The largest gains:

| Facet | Now | With the extra searches |
| --- | --- | --- |
| procedure | 8 | 15 |
| competent authority | 9 | 12 |
| punishment or consequence | 8 | 11 |
| remedy or review | 4 | 7 |

Exceptions stay weak (3 of 12). Exceptions sit inside provisos and sub-rules that lexical search on the question does not target. They probably need provision-level links (proviso and exception edges) rather than more searching.

**Not question-specific.** The method splits the officer's own questions and does not depend on any expected answer.

**Caveats:**
- The keys were written by the same evaluator.
- Regulations provisions (89 keyed) are not mapped by this scorer.
- The cost is about four more items per case.
- The effect must be confirmed on Z, Y and M and later on the unseen F/G set.

## Proposed next steps (for Opus Engineering, pre-registered before any run)

1. **D1** (agreed): log the candidate pool per question, to explain the three keyed losses (C21 para 168, Z40 s.90, Z62 s.137).
2. **Sub-question statutory lanes:**
   - **What:** split multi-question input into its questions. For each, take the best new Act, Rules or Regulations passage from (a) the facts plus the question and (b) the question alone. Show them grouped under the question they answer, with the existing evidence kept.
   - **Gate:** issue coverage on cases and Z; Y and M; the per-item keyed gains and losses; item count.
   - **Unaffected:** index-level measures, because the index does not change.
3. **Exceptions:** surface provisos and exceptions attached to a shown provision (from provision records), rather than searching for them.
