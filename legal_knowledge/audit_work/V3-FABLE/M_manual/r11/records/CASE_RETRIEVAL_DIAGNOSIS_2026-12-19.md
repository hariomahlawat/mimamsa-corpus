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

## Usefulness to a commander: reading of four randomly drawn cases (seed 1219)

The evaluator read each case against its key and judged the usefulness of what is shown.

| Case | What is shown | Judgement |
| --- | --- | --- |
| C34: widow's claim, death within seven years of invaliding | Pension Regulations 2008 pages and two High Court judgments | The governing 2023 Entitlement Rules provision (rule 9, post-discharge claims) appears only as an "also close" heading, not as evidence. The benefit-of-doubt and aggravation exceptions are not shown. Partly useful. |
| C25: recordable displeasure for a Major | s.80 (punishments for persons *other than* officers) and s.26 (remedy for persons *other than* officers) | The Major's own provisions (s.27, s.83, s.84) are absent. s.50 is irrelevant. **Risk of misleading:** the rank-wrong sibling provisions are shown. |
| C14: summary court-martial held by a young officiating commander | s.119 (powers of *district* courts-martial) | s.120 (summary courts-martial) is only an "also close" heading. The confirmation and correction provisions (s.161 to s.163) are absent. **Risk of misleading:** the forum-wrong sibling is shown. |
| C24: court of inquiry held in his absence | s.127 (omitted), s.106 (inquiry into *absence without leave*), Regulations para 599, an appendix page | Rules 179, 180 and 182 on courts of inquiry are absent. Not useful for the questions asked. |

A recurring pattern is **sibling confusion.** The words of the question match a neighbouring provision that applies to a different rank, forum or kind of inquiry. That neighbour is shown, while the applicable provision is missing or only named in "also close".
- For a commander this is worse than a plain miss, because the shown text looks authoritative.
- Judgments filled two of the six slots in each of these cases.
- None of the four replies prompted for missing facts, although each key lists facts the answer turns on.

The measures, and remedies to pre-register:
- **Measure:** applicability-aware scoring. Count rank-wrong or forum-wrong sibling provisions among the evidence, as a separate harm measure.
- **Remedy:** make use of the service-and-rank and forum signals already in the question, for example by preferring the sibling whose heading matches the rank or forum named.

## Proposed next steps (for Opus Engineering, pre-registered before any run)

1. **D1** (agreed): log the candidate pool per question, to explain the three keyed losses (C21 para 168, Z40 s.90, Z62 s.137).
2. **Sub-question statutory lanes:**
   - **What:** split multi-question input into its questions. For each, take the best new Act, Rules or Regulations passage from (a) the facts plus the question and (b) the question alone. Show them grouped under the question they answer, with the existing evidence kept.
   - **Gate:** issue coverage on cases and Z; Y and M; the per-item keyed gains and losses; item count.
   - **Unaffected:** index-level measures, because the index does not change.
3. **Exceptions:** surface provisos and exceptions attached to a shown provision (from provision records), rather than searching for them.

## L0: larger candidate pool (24 hits per query and 24 candidates; statute lane 5 to 8; still 6 shown), scored by Fable against D6 on 19 December

**Baseline:** D6, which is E2's corpus with carried-over vectors (sha c4da2e70). The rule is PREREG_L with Fable's seven amendments.
**Scorers:** `facet_slot.py` (sha256 218effbc…) adds facet coverage and slot share. `gate_cz.py` is unchanged.

| Measure | D6 | L0 |
| --- | --- | --- |
| Y prov@10 / @25 | 9 / 16 | 9 / 16 |
| M prov@10 / @25 | 25 / 38 | 25 / 38 |
| Cases @3 / @6 (score_ask) | 22 / 26 | 22 / **23** |
| Z @3 / @6 (score_ask) | 43 / 52 | 43 / **51** |
| Z @6, page level | 78 | **76** |
| Issues covered (of 115) | 46 | **45** |
| Keyed gains / losses | — | 1 / 6 |
| Sibling harm (cases / Z) | 3 / 0 | 3 / 0 |
| Original CONTROL Set 1 / 2 | 92 / 95 | 92 / 95 (unchanged, as required) |
| Frequency-adjusted CONTROL | 80 / 91 | 80 / 91 (unchanged, as required) |
| Judgment share of the shown slots | 28% | **33%** |

Keyed changes:
- The one gain is C02 s.81.
- The six losses are C27 s.43 and s.44, C28 s.94 and s.97, and Z25 s.105 and s.106.

**Verdict: L0 fails.** Issue coverage falls, keyed losses exceed gains / 3, and cases and Z both fall below the baseline.

A larger pool admits more judgments, which displace Act sections from the six shown slots. More candidates without per-issue allocation therefore makes the evidence worse. This supports L1 (per-clause lanes with their own slots) over simply widening the pool.

## L1: per-clause statute lanes (base six unchanged; one new act, rules or regulations passage per clause; at most 10 items), scored against D6 on 19 December

**How coverage is counted.** The base six items are untouched by construction, so @3 and @6 equal D6. Coverage is measured over all shown items, which is what L1 was designed to change and what amendment 5 implies. The scorers are `gate_cz.py` and `facet_slot.py` with the first-six cut raised to ten.

| Measure | D6 | L1 |
| --- | --- | --- |
| Y, M, cases and Z on the original measures | 9/16; 25/38; 22/26; 43/52 | identical |
| Items shown per question (mean / max) | 5.85 / 6 | 8.46 / 10 |
| Issues covered, all shown items (of 115) | 46 | **52** |
| Keyed provisions, cases / Z (all shown, page level) | 54 / 78 | 64 / 81 |
| Keyed losses | — | 0 |
| Sibling harm (cases / Z) | 3 / 0 | **4 / 1** |
| Both CONTROL sets | 92/95; 80/91 | unchanged |

Facet changes in issue coverage:
- procedure: 8 to 11;
- competent authority: 9 to 11;
- offence: 7 to 8;
- no facet falls.

Slot share in L1: Act 34%, Regulations 27%, judgments 19%, Rules 19%.

**Verdict under the agreed rule: L1 fails, on sibling harm only.** The rule allows no rise, and two new rank- or forum-wrong siblings appear:
- C23 now shows s.106 (inquiry into absence without leave) where the key needs the court-of-inquiry rule r.180.
- Z59 shows r.14 where r.13 and s.22 are keyed.

Every other condition passes: issue coverage +6 (at least +3 required), no facet loss, no keyed loss, and CONTROL unchanged.

**Scorer defect found.** The provision-page index (`devret_index.json`) lacks Army Rules 178 to 182, the court-of-inquiry rules, as well as r.84.
- Effect: issues and harm that turn on those rules are misjudged identically on every site.
- Fix: rebuild the index for the next arms and re-score all baselines with it. The frozen version remains on record.

Gains are smaller than the simulation predicted (+6 rather than +20), because Regulations passages take many of the added slots (27% of all shown items).

**Rebuilt index (v3, sha256 ca8bf41e…).** The frozen index's sequential heading scan stopped after Army Rule 171. v3 keeps v1 for rules up to 171 and takes rules 177 to 205 from a scan with a wider window. Rules 84, 172 to 176 and 187 are still not located; rules 172 to 176 include omitted rules.

Re-scored with v3:

| Site | Cases @6 / issues | Z @6 | Sibling harm (cases / Z) |
| --- | --- | --- | --- |
| mkr3d | 56 / 46 | 82 | 4 / 1 |
| D6 | 54 / 46 | 81 | 4 / 2 |
| L0 | 51 / 45 | 79 | 4 / 2 |
| L1, all shown items | 64 / 52 | 84 | **6 / 3** |

The verdicts are unchanged:
- L0 fails.
- L1 gains six issues with no keyed loss, but sibling harm rises from 4/2 to 6/3, so it fails.

From now on, measures use v3. The v1 results stay on record.

## L2: proviso, explanation and exception annexe (port 5398), scored against D6 on 19 December (index v3)

- **Evidence:** identical to D6 on all 104 items, as designed. Every measure in the original gate is therefore unchanged.
- **Annexe:** 75 items on 48 replies (at most 4 each).
- **Attachment:** every annexe item is attached to a shown evidence reference. None introduces an unshown provision.
- **Exception issues** (Act and Rules keyed, cases): 2 of 12 by evidence, and still 2 of 12 with the annexe. The keyed exceptions belong to provisions that are not shown at all, so an annexe limited to shown provisions cannot reach them.
- **Presentation:** only about 21 of the 75 annexe passages begin with the drafting marker. The rest are passages containing a marker line further down; for example, some begin with a section heading such as "119. Powers". The annexe should show the text from the marker line.

**Verdict under the agreed rule: L2 is not adoptable.** Issue coverage does not improve, although nothing is harmed.

Its value lies in showing provisos of provisions already shown, and the case keys do not measure that. Assessing it needs a reading of the annexe items for correctness and relevance, which is a separate measure to pre-register if L2 is to be reconsidered.

## L3n and L3w: sibling choice by the rank or forum named in the question, scored against D6 on 19 December

- **Term spec:** v1.1, sha a33c6c72, held by Opus.
- **Ports:** L3n on 5397, L3w on 5399.
- **New measure:** `gate_sec.py` (sha256 782d8418…), written before L3 results were seen. It identifies the sections actually present in each shown Army Act or Army Rules item, so that a swap within one page is visible.
- **Result:** the two arms give the same evidence outcome on these sets. L3w's wider rank table changes which replies swap, but not the scores.

| Measure | D6 | L3n / L3w |
| --- | --- | --- |
| Cases @3 / @6 (score_ask) | 22 / 26 | 23 / 28 |
| Z @3 / @6 (score_ask) | 43 / 52 | **42 / 51** |
| Issues covered (page level, v3) | 46 | 48 |
| Sibling harm (page level, cases / Z) | 4 / 2 | 4 / 2 (did not fall) |
| Section level: issues covered | 28 | 31 |
| Section level: sibling harm (cases / Z) | 6 / 2 | 3 / **3** |
| Section level: keyed gains / losses | — | C17 s.155, C20 s.27, C25 s.27 / Z05 s.26 |

Fable read the swaps themselves: 15 in L3n, 14 in L3w.
- **Right:** s.26 to s.27 for officers (C20, C25).
- **Wrong:** the commonest swap is s.80 (a commanding officer's summary punishment of persons other than officers, JCOs and WOs) to **s.74 (cashiering of officers)**. It occurs in C06, C10, C12, C14, C16, C25, C35, Z27 and Z32, mostly cases about sepoys. s.74 is not in the sibling-harm groups, so neither harm measure counts it.
- **Questionable:** C17 s.120 (summary courts-martial) to s.119 (district courts-martial), s.85 to s.90, and in L3w only, s.90 to s.80 in C37.

**Verdict: L3n and L3w both fail the gate.**
- Z falls below D6 on the original measure.
- Sibling harm does not fall at page level, and rises on Z at section level.
- Most swaps are wrong. The "nearest unit in the chapter naming a compatible category" rule picks provisions that the retrieval never supported (for example cashiering).
- Mention of an officer anywhere in a case is taken as the category of the person concerned.

**What a revised L3 would need** (a design note, not adopted):
- a swap target that is already in the candidate pool or lane;
- a category taken from the person whose conduct or rights are in question, not from any mention.

L1+L3n and L1+L3w were registered before these results. They are expected to inherit the wrong swaps.

## F1: a provision that cannot be shown no longer takes a meaning slot (scored against D6, 19 December)

Port 5398, D6 vectors (c4da2e70). Scored with the same measures as the L arms.

| Measure | D6 | F1 |
| --- | --- | --- |
| Y prov@10 / @25 | 9 / 16 | 9 / 16 |
| M prov@10 / @25 | 25 / 38 | 25 / 38 |
| Cases @3 / @6 (score_ask) | 22 / 26 | 22 / 26 |
| Z @3 / @6 (score_ask) | 43 / 52 | 43 / 52 |
| Issues covered (page level, v3) | 46 | 46 |
| Section level: issues, harm (cases / Z) | 28, 6 / 2 | 28, 6 / 2 |
| Keyed gains / losses | — | 0 / 0 |
| Slot share (judgments) | 28% | 28% |

- Four replies change, but no keyed provision is gained or lost.
- As Opus reported, C08 loses the blank Entitlement slot without getting AA s.38 or s.39 back.
- CONTROL probes were not rerun. F1 does not touch the word index.

**Verdict:** harmless, with no measured gain. It does not meet the coverage condition for adoption as a retrieval improvement. It is acceptable as a correctness rule: no blank slot displaces a provision that could be shown. C08's missing s.38 and s.39 are a ranking problem, not a slot problem.

## L1 harm guard: analysis, and a correction to the section-level measure (19 December)

**Measure correction.** `gate_sec.py` credited an item without its own heading to the earliest provision spanning its page. In Z59 (L1) this credited a rule 15 item (termination of officers for inefficiency) to rule 14.
- **v2:** `gate_sec2.py`, sha256 13f1f57d…. It credits such an item to the last heading on the page before the item's start offset, using the served page text.
- Applied to every arm alike. It was found after the L-arm results were seen, so it is disclosed here as a post-hoc correction.
- **D6 under v2:** section-level issues 29; harm 6 (cases) / 2 (Z).

**L1 (per-clause lanes, cap 10), scored with v2 on all shown items:**
- **Issues covered:** 29 → 38.
- **Keyed gains:** 12. They are C08 s.38, C10 s.80, C12 s.26, C13 s.39, C14 s.116, C15 r.34, C27 r.8, C28 r.22, C39 s.145, Z28 s.146, Z29 s.160 and Z56 r.147. **No losses.**
- **Sibling harm:** cases 6 → 7, Z 2 → 2.
- **The first six items are identical to D6 in every reply.** All gains and the one harm item sit in places 7 to 10.
- **The one harm item:** C24 shows rule 177. That is the general rule defining a court of inquiry; the expected items are the specific procedure rules 179, 180 and 182. Fable's reading: this is context rather than a misleading sibling. The fixed sibling-group measure counts it anyway.
- **Z59:** the rule 15 item is officer-specific, shown for a question about a sepoy. It is irrelevant, but no sibling group covers it.

**Search for a general guard (no question-specific rules), all on L1's 13 changed items:**
- **Agreement between two or more clause queries:** keeps 3 of the 11 gains. Rejected.
- **Top rank within the clause:** gains and the harm item are both rank 1 or 2. Does not separate them.
- **Meaning-score margin over the next lane candidate:** gains include margins as small as 0.001 (C39); the Z59 margin is 0.008. Does not separate them.

So no general guard removes the harm item without losing gains. Any rule that dropped exactly C24's rule 177 would be tuning to this question set.

**Verdict:** L1 fails the pre-registered harm condition narrowly, by one item that Fable reads as context. Under the pre-registration discipline, the gate is not relaxed here. The narrow fail goes to the owner, with this evidence. If the owner accepts L1, F1 travels with it as a correctness rule. The fresh F/G set stays unrun until the design is frozen; it would be the independent check of L1's gains.

## L1+L3n and L1+L3w: completing the record (19 December)

Both arms were registered before any L3 result. They give identical outcomes on these sets.

| Measure, all shown | D6 | L1 | L1+L3n / L1+L3w |
| --- | --- | --- | --- |
| Z @6 (score_ask, original) | 52 | 52 | **51** |
| Cases @6 (score_ask) | 26 | 26 | 28 |
| Page-level issues (v3) | 46 | 52 | 54 |
| Section-level issues (v2) | 29 | 38 | 41 |
| Section-level harm, cases / Z (v2) | 6 / 2 | 7 / 2 | 4 / **3** |
| Keyed losses (v2) | — | 0 | 1 (Z05 s.26) |

**Verdict: both fail.**
- Z falls below D6 on the original measure, and Z05 loses s.26.
- They also inherit L3's wrong swaps, such as s.80 to s.74 (cashiering of officers) in sepoy cases. No measure counts these.
- The L3 part's apparent cut in case harm comes partly from those swaps removing sibling items. It is not a gain in correctness.

## Stream 7 (first six): R1 and R2 against the L1+F1 reference, development sets (19 December)

Both arms ran on bin-A (local/a-arms 8427f5a1), with the PREREG_R amendments R-a to R-e.

| Measure | L1+F1 | R1 (clause fusion) | R2 (diversity cap) |
| --- | --- | --- | --- |
| Keyed in first six, cases / Z (v2) | 29 / 64 | 36 / **59** | 29 / 64 |
| Cases @6 / Z @6 (score_ask) | 26 / 52 | 28 / **46** | 26 / 52 |
| Section issues, all shown | 37 | 44 | 37 |
| Keyed losses, any position (v2) | — | **2** (C04 s.47, Z44 s.70) | 0 |
| Sibling harm, all shown (cases / Z) | 7 / 2 | 6 / 1 | 7 / 2 |
| Y / M | 9/16, 25/38 | equal | equal |

**R1 FAILS.**
- Keyed losses are not zero.
- Z @6 falls from 52 to 46.
- The net gain in keyed provisions in the first six is +2 (cases +7, Z −5), below the +3 required.
- It does help the case studies: in the first six, 11 provisions are gained and 9 lost. In particular, the procedure facet rises from 11/27 to 14/27 and remedies from 5/14 to 9/14.
- It hurts the short Z questions. Fusing in clause rankings displaces whole-question hits that were already right.

**R2 FAILS.** Its replies are identical to L1+F1 on every item. The cap never triggers on these sets.

**Reading:** fusion trades the plain questions against the case studies. A length-aware variant could be a new pre-registered idea, but it is not adopted here. For example, it could fuse only when the question has three or more clauses.

## R1+R2 and R3 against L1+F1, development sets (19 December)

R3 applies R1 only to questions with three or more clauses. Its registration was disclosed as motivated by R1's result, so a development PASS would be weak evidence and the H/P one-shot would decide.

| Measure | L1+F1 | R1+R2 | R3 |
| --- | --- | --- | --- |
| Keyed in first six, cases / Z (v2) | 29 / 64 | 36 / 59 | 36 / **64** |
| Cases @6 / Z @6 (score_ask) | 26 / 52 | 28 / 46 | 28 / **50** |
| Section issues, all shown | 37 | 44 | 44 |
| Keyed losses, any position | — | 2 | **1** (C04 s.47) |
| Sibling harm, all shown (cases / Z) | 7 / 2 | 6 / 1 | 6 / 1 |
| Y / M | 9/16, 25/38 | equal | equal |

**R1+R2:** scores identical to R1. Twelve replies differ in content but not in any keyed measure. FAILS, as R1 does.

**R3 FAILS narrowly** on two conditions:
- one keyed loss at any position (C04 s.47);
- Z @6 falls from 52 to 50 on the original measure. Z questions with three or more clauses are still fused.

Every other condition passes:
- keyed in the first six rises by 7;
- section issues rise from 37 to 44;
- sibling harm falls;
- procedure is 14/27 and remedies 9/14, against 11 and 5.

Under the pre-registration discipline the gate is not relaxed. The narrow fail goes to the owner. If the owner allows it by exception, the H/P one-shot would still decide.

## Owner item 2: why R3 loses AA s.47 in C04 and drops Z @6 from 52 to 50 (diagnosis, 19 December)

**What changed in the first six (section level, v2).**

| Item | Lost | Gained | Replaced by |
| --- | --- | --- | --- |
| C04 ("scuffle at the guard room", 3 questions) | **s.47 (ill-treating a subordinate)**, the only keyed Act section shown. It drops out of the shown set entirely. | — | **Five** Regulations passages: Vol I p135, p97, and Vol II p120 **twice** (two passages from one page), p44, p131 (a canteen board) |
| Z27 (73 words) | s.84 | — | s.20 (dismissal or reduction by the Chief of the Army Staff) |
| Z48 (40 words) | s.122 (and s.130) | — | Regulations passages (p94 on disease due to neglect, p137 on subscriptions) and s.146 |
| Z56 | — | r.147 | — |
| Z63 | — | r.181/182 | — |

- On Z the first six is net 0 at section level (2 lost, 2 gained).
- score_ask counts the two losses (52 → 50) but not the gains. The gains are passages that do not start at the provision number.

**Mechanism (demonstrated from the replies; the arithmetic follows from the registered design).** R3 fuses rankings by reciprocal rank (k = 60). Each ranking counts equally, one for the whole question and one per clause.
- A passage ranked first in **any single clause** scores 1/61 ≈ 0.0164.
- That beats a passage ranked second or lower **only** by the whole question (1/62 or less).
- So with three or more clauses, the whole-question ranking is outvoted.
- The top hit of a minor clause, often a Regulations passage that matches one phrase, displaces provisions the whole question found.
- In C04 the whole question ranked s.47 fourth. Clause tops outranked it, and the refill pushed it past the last shown place.
- A second, separate defect: two passages from the same Regulations page both take places (C04, Vol II p120).

**Practical effect for an officer reading the reply:**
- In C04 the reply no longer shows the central offence provision, s.47, for ill-treatment of a subordinate. It shows five Regulations passages instead, two of them about unrelated matters such as canteen administration.
- In Z27 a dismissal power replaces the summary-punishment provision.
- In Z48 two irrelevant Regulations passages enter the first six.
- Against this, R3 brings relevant procedure and remedy provisions into the first six in many case studies (procedure 11 → 14 of 27, remedies 5 → 9 of 14).

**General remedies (proposals only; each would need its own pre-registration; none tuned to these items):**
1. **Weight the whole-question ranking** equal to the sum of the clause weights, so a single clause cannot outvote it.
2. **Protect the whole question's top statutory hits.** A passage that the whole question ranks in its top three statutory items keeps a first-six place.
3. **One passage per page** in the shown set, unless the page holds two different provisions.
4. **Corroboration for fused-in Regulations passages.** A passage that only one clause ranks, and that the whole question does not rank in its top 25, may fill places 7–10 but not the first six.

## V1: batch-1 (batch-independent) meaning vectors on the frozen L1+F1 binary, development sets (19 December)

V1 runs the same binary and settings as L1+F1. Only the vector file changes: the batch-1 build, sha 50175e55…, with the same 15,476 keys.

| Measure | L1+F1 (vectors c4da2e70) | V1 |
| --- | --- | --- |
| Y / M | 9/16, 25/38 | equal |
| Cases @6 / Z @6 (score_ask) | 26 / 52 | **29 / 53** |
| Keyed shown, cases / Z (v2, all shown) | 37 / 67 | **43 / 71** |
| Keyed in the first six, cases / Z (v2) | 29 / 64 | 33 / 64 |
| Section issues, all shown | 37 | 42 |
| Sibling harm, all shown (cases / Z) | 7 / 2 | 5 / 2 |
| Keyed gains / losses, all shown | — | 15 / **5** (C12 s.26, C39 s.145, Z07 s.40, Z48 s.43, Z59 r.11) |
| Replies differing | — | 97 of 104 |

**Verdict under PREREG_V: FAILS the zero-keyed-loss condition** (5 losses). Every other original measure improves or holds.

**Reading:**
- Re-embedding changes almost every reply.
- We showed earlier that re-embedding alone moves keyed items both ways (the "vector noise" withdrawal of 19 December). So V1's individual gains and losses are not attributable to a better model of meaning.
- V1's value is reproducibility: the same text gets the same vector in any build.
- Its net effect here is +10 keyed shown and +3 / +1 on the original @6 measures. That is positive, but it is one sample of re-embedding.

**Narrow fail:** goes to the owner. Adopting V1 would make future builds reproducible, at the cost of five specific keyed losses on the development sets.

## R4: weighted whole question, protected top-3 statute hits, one passage per provision-page; development sets (19 December)

**Arm:** bin-A3 97e1cad3 with ClauseFusion 9 on L1+F1 settings, port 5399. Replies sha 2e1d9045…, 104 items, 0 errors.

| Measure | L1+F1 | R3 | R4 |
| --- | --- | --- | --- |
| Y / M | 9/16, 25/38 | equal | equal |
| Cases @6 / Z @6 (score_ask) | 26 / 52 | 28 / 50 | 28 / **49** |
| Keyed shown, all (cases / Z) | 37 / 67 | — | 43 / 69 |
| Keyed in first six (cases / Z) | 29 / 64 | 36 / 63 | 33 / 62 |
| Sibling harm (cases / Z) | 7 / 2 | — | 6 / 1 |
| Keyed losses, all shown | — | 1 | **4** (C12 s.26, C15 r.34, C27 r.8, Z28 s.146) |
| Keyed losses, first six | — | — | 5, including **C04 s.47 and Z27 s.84, the two R3 losses R4 was designed to fix** |

**Verdict under PREREG_R4: FAILS.**
- There are keyed losses (4 all-shown), and Z@6 falls from 52 to 49, which is worse than R3.
- In the first six, R4 is also behind R3: 33 against 36 in cases.

**Reading:**
- Protecting the whole question's top three statutory hits did not keep C04 s.47 or Z27 s.84 in the first six.
- Weighting the whole question by clause count lowered Z@6 further.
- R4 keeps some of R3's procedure gains (C13 r.116, C18 r.147, C24 r.22, Z63 r.182), but not without losses.
- Not adoptable. The H/P set stays sealed.
- Diagnosing why the protection rule did not hold s.47 needs Opus's per-question logs: whether s.47 was in the whole-question top three, and the first-six assembly order.

**R4 mechanism, from Opus's logs; Fable checked the arithmetic.**
- There was no implementation defect. Protection fired as designed.
- Both lost provisions ranked 4th among statute items for the whole question, so a top-three rule could not reach them:

| Item | Provision | Before | After |
| --- | --- | --- | --- |
| C04 | s.47 | place 4 | place 8 |
| Z27 | s.84 | place 4 | place 7 |

- Weighting by clause count C does not change the vote-count behaviour:
  - Under RRF with k = 60, adjacent whole-question ranks differ by C/((60+r)(61+r)), about C/4160 near rank 4.
  - A single clause vote adds about 1/61.
  - So for C below about 64, one clause vote outweighs a one-place whole-question lead.
- **Conclusion:** rank fusion of this kind cannot protect whole-question items from minor-clause votes without a cap on clause contributions. R-arm work is **paused**, and effort moves to precision (A3).
- **Not yet tested:** a future design in which clause lanes only add items below the whole-question first six, never reorder them.
