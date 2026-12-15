# Increment 9: scope freeze, and research-intelligence records for the assistant

Date: 2026-12-15. Preliminary research; read-only. No corpus, build or product change. The records are
screening aids for ranking and display. They state no law and are not legally reviewed.

## 1. Owner decision recorded

The owner directed: "Retain the 78 adjacent judgments and the 18 unclear records for R1. Freeze the current
corpus scope." and "No further relevance-screening or exclusion exercise is required for this release unless a
material integrity issue emerges."

**Correction to my earlier count.** The adjacent records number 80, not 78: 3 in the first review, 48 in the
second, 29 in the third. I had added the first two as 49. The reviews covered 546 judgments, not 544 (109 + 150
+ 287): 224 military, 80 adjacent, 224 general law (all isolated), 18 unclear. No isolation list is affected;
all 80 adjacent and 18 unclear records are untouched and retained.

## 2. What is delivered

| Record | Rows | Use |
|---|---|---|
| `records/JUDGMENT_AUTHORITY_SIGNAL.jsonl` | 5,359 judgments | Whether a judgment is a reasoned decision or a bare order; subject labels; forces mentioned |
| `records/PROVISION_AUTHORITY_MAP_RANKED.jsonl` | 204 provisions | Quotable judgments per provision, ordered by role, court and depth, with treatment cues |
| `records/GLOSSARY_SUBJECT_ADDITIONS.json` | 27 entries | Plain-language subject phrases mapped to the words judgments use |
| `records/RETAINED_ADJACENT_AND_UNCLEAR_LABELS.jsonl` | 98 | Display category for the retained adjacent and unclear records |

### 2.1 Authority signal

More than half of the judgment corpus is not reasoned decision.

| Signal | Judgments |
|---|---|
| Reasoned judgment (long, with citations or several provisions) | 1,706 |
| Long, few references | 602 |
| Short order | 1,101 |
| Bare order (under 4,000 characters, no citation, at most one provision) | 1,487 |
| Interim or listing order | 402 |
| Procedural disposal (withdrawn, infructuous, non-prosecution) | 60 |
| No usable text | 1 |

A bare order that says a petition is withdrawn is not authority for anything, yet word matching ranks it level
with a reasoned judgment. In the earlier provision map, 72 of the 378 top-three places were held by short or
bare orders.

### 2.2 Ranked provision map

For each provision of the Army Act, Army Rules, Air Force Act, Navy Act and AFT Act cited in a quotable
judgment: the judgments ordered by role (discusses, refers, order only), then court, then number of mentions.
61 provisions have at least one judgment that discusses them; 17 have a Supreme Court one.

Each entry carries cue counts from the text around the mention: strict (mandatory, vitiates), qualifying
(directory, no prejudice, substantial compliance), not applicable, validity, and precedent treatment. 25
provisions have both strict and qualifying cues among their judgments; those are where the assistant should
show both lines rather than one. Cues are word matches, not findings about what a court held.

### 2.3 Subject labels and glossary additions

Eighteen subject labels by pattern (posting and transfer 992 judgments; disability pension 2,097;
recruitment and medical 805; court-martial and discipline 604; and so on). Against the item review, the label
agreed on 99 of 104 judgments the reader described as posting or pro rata pension cases.

The 27 glossary entries cover service matters the existing 84 entries do not: leaving for civil employment,
pro rata pension, postings, premature retirement, supersession, confidential reports, recruitment medicals,
family pension, tribunal delay and review. Every term kept occurs in corpus judgment text; the count is given.

## 3. Integration requirements for the producer

1. **Rank by authority signal.** In judgment retrieval, order candidates so reasoned judgments come before
   short orders, and do not offer bare, interim or procedural orders as authority unless nothing else exists;
   when shown, label them as an order without reasons.
2. **Use the ranked map for provision questions.** When the statute lane returns a provision, take its
   discussing judgments from the map first (Supreme Court, then High Court, then AFT) before word search.
3. **Show both lines where cues conflict.** Where a provision has strict and qualifying cues, retrieve at least
   one judgment of each kind and present them as possibly differing; never state which prevails.
4. **Apply the glossary to the judgment query as well.** Today it expands only the provision-list query, so
   service-matter questions that cite no statute gain nothing from it.
5. **Use subject and force labels as filters and display tags.** They replace nothing; the `topics` field does
   not cover these subjects.
6. **Label retained adjacent records.** Show the display note so a central armed police or resettlement case is
   never presented as a decision under the service Acts.

## 4. Limits

- All signals are pattern-based. I checked samples, not every row: 12 judgments for the authority signal, and
  the 104-judgment subject comparison above. The role and cue fields were not sampled against a reader.
- Length is a proxy. A short order can state a point of law; a long one can be all facts.
- The map covers only the qualified pool (2,238 copies), so scanned Supreme Court
  judgments, which include many leading cases, are absent from it.

## 5. Queue for the next incremental release (not for R1)

| Item | Source |
|---|---|
| Re-extract text for 17 records with unreadable derived text | increment 8 |
| Repair the relevance filter keyword (require a service or force term) | increments 6 and 7 |
| Resolve the 18 unclear records from court files | increments 7 and 8 |
| Statutory acquisitions and metadata fixes | increment 4, `STATUTORY_COVERAGE.md` |
| Provision-level qualification of Army Rules 1954 | increment 4, held for final review |
| Qualification route for scanned Supreme Court judgments | correction 1 |

## 6. Reproduce

`tools/authority_signals.py <cache_root> <qualified_pool.jsonl> <isolated_ids.txt> <out_dir>` at corpus pin
`2a9eeef413b85f845af8b34748a2db59d4754906`. A second run reproduced both record files with no difference.
