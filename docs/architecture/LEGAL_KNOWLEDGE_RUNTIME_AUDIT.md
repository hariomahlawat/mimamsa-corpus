# What legal knowledge the application holds, and what an answer uses

**24 December 2026**, against the research candidate WP7 (`config/research/wp7.json`) on `release/r1.1`. Prepared on the
owner's consolidation direction, item 3: establish what exists before building more.

**Method.** Two separate readings of the code by AI agents, one from the data side and one from the start-up and request
path, then compared. The points marked *observed* were also checked on a running instance. This is an engineering audit.
It says nothing about whether any of the knowledge is legally right: nothing here has been approved by a legal reviewer.

## In short
1. **An answer is built from search over the printed text.** What decides the passages is the provision index, word
   search, meaning search, the Manual used as a guide to provisions, about thirty hand-written plain-word rules, and service rules.
2. **Most of the knowledge built on top of the text does not reach the answer.** The knowledge graph, amendment history,
   citing judgments, printed cross-references and outcomes are loaded and shown on their own pages only.
3. **The largest body of structured legal knowledge is not in the application at all:** ten procedure sets drawn from the
   Manual, 1,684 active statements with 1,482 links, all marked as not legally validated.
4. **No legal issue is recognised from a question.** A question is split by sentence, not by issue.
5. So the first step is to connect what exists. New infrastructure is not needed to begin.

## Where each component stops

| Component | Size | Loaded | Chooses passages | Shown in the answer | Otherwise shown |
| --- | --- | --- | --- | --- | --- |
| Passage word search | 226,728 passages, 5,168 documents *(observed)* | Yes | **Yes** | Yes | Search |
| Provision index | sections, rules and paragraphs of every held instrument | Yes | **Yes** | Whole provisions | Provision page |
| Meaning search | 15,638 texts *(observed)* | Yes, from a pinned file | **Yes** | Yes | |
| Manual as a guide | 352 paragraph records | Yes | **Yes**, weight 0.5 | Never quoted; a link to compare | Manual pages |
| Plain-word rules | about 30 | Yes | **Yes** | | |
| Abbreviations | 1,221 | Yes | **Yes** | | |
| Service rules | code | Yes | **Order only** | Note | |
| Old and new criminal codes | three code pairs | Yes | **Yes** | Notice | Statute pages |
| Provision facts (whom and when) | 491 units, 15 documents | Yes | No | **Notes** | |
| Remedy table | 7 rows, 6 shown | Yes | No | **Links** | |
| Later treatment of judgments | from printed tables; 3 candidate overrulings | Yes | No | **Label**, rarely | Graph |
| Knowledge graph | 16,389 nodes, 32,892 edges *(observed)* | Yes | No | No | Graph page |
| Judgments citing a provision | 9,518 candidate links | Yes | No | **No** | Provision page |
| Amendment history | 488 versions | Yes | No | **No** | Provision page |
| Printed cross-references | from the text | Yes | No | **No** | Provision page |
| Judgment outcomes | 5,447 candidates | Yes | No | No | Document page |
| Glossary | 84 entries, inside the program | No reader switched on | No | No | |
| Whom a provision covers (scope table) | 1,498 units | No | No | No | |
| Act section to implementing Rule | 73 rows | No | No | No | |
| Optional question on stage | 12 choices, 134 units | No (experimental) | No | No | |
| **Procedure sets from the Manual** | 1,684 statements, 1,482 links | **No route in** | No | No | |
| Rule records (C1) | 216 | No reader | No | No | |
| Evidence states (C2) | 410 | Off | No | No | A page, when on |
| Holdings from judgments | 3,268 | No reader | No | No | |
| Earlier curated records | 658 records, 53 cases | No reader | No | No | |
| Forms register | 106 rows | No reader | No | No | |
| Rule engine | code, no rule packs | Closed until legal approval | No | No | |
| Corpus relationship and topic files | empty in the served library | Yes, empty | No | No | |

Document status is unknown for 5,107 of 5,168 documents. The status a reader sees is worked out from the text at run time.

## Findings to act on

| # | Finding | Effect on an officer | Action |
| --- | --- | --- | --- |
| 1 | An answer never leads to the provision's own page | The judgments, amendments and related provisions already held for a quoted section stay unseen. On 104 development problems, 102 replies show at least one provision with judgments citing it | One line under each quoted provision. **Done** (24 December 2026) |
| 2 | The procedure sets have no route in | Competent authority, steps, safeguards and time limits are held as statements but never offered | Three subject frameworks were built from them and read twice against the earlier task pages: +0.50 with one misleading item, then +0.31 of five with none (needed +0.5). Not adopted; kept on branch `claude/r11-frameworks` |
| 3 | Act sections do not bring their Rule | An officer sees the power but not the procedure, unless search finds both | Test inside the frameworks. An earlier version put every such rule in the main list and was not adopted, because placement cost too much reading |
| 4 | Remedy links are the same whatever is shown | The table's triggers decide nothing on the page: the six links depend only on the service named | Say so in the note, or let the stage decide. Needs its own test |
| 5 | Profile requirements were not enforced | The same profile could search differently on two machines | **Fixed** in the WP7 integration |
| 6 | The profile's two tables, the vectors and the Manual store are outside Git | A checkout alone cannot start the candidate | Tables hold phrases from held sources: private dataset, pinned by hash |
| 7 | An activated site refuses the profile and the quotation register | A pilot would run less than was evaluated | [Readiness register](../release/RESEARCH_EDITION_READINESS.md), blocker 1 |
| 8 | The glossary is shipped and unused | None today: earlier tests did not justify switching it on | Leave off |

## What should not be reconnected as it stands
- **Judgment links as a ranking signal.** A citation does not show that a judgment supports the point. Links, yes; order, no.
- **Holdings, outcomes and curated records.** They are unverified statements about what a court decided. They need a legal
  reviewer before any officer sees them as such.
- **The scope table as a filter.** Hiding provisions on an inferred rank or status removed useful ones in testing.

## Not established
- Whether the procedure statements are accurate enough to show. They passed source checks, not legal review.
- How many judgments carry a later-treatment label in this library.
