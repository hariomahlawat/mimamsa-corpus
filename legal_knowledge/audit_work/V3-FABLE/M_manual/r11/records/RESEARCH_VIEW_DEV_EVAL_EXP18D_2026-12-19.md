# Research-view evidence: mkr3d against exp18d on development case studies and questions (19 December 2026)

Fable measured this under owner decision PD-SEG-01, item 6. The decision was relayed by Opus from the owner's own message.

Generative answers are off (PD-AI-02), so this measures the evidence the research view shows. It does not grade generated prose.

## Scope

- **Development material only.** Formal acceptance sets were not run.
- **Sets:**
  - the 40 case studies (cases.json, keyed by cases_key.json);
  - the 64 decomposition questions (Z set, frozen 17 December).
  - Both have been seen before, so they are development sets, not acceptance sets.
- **Sites:**
  - 5396: mkr3d.
  - 5397: exp18d, the development reference under PD-SEG-01, pending Codex.
  - Each site was queried from its own process.
- **Repeatability:** a second run on 5396 gave identical evidence for all 104 items, so the research view is deterministic and the differences below are build effects.

## Results

The score counts expected Army Act or Army Rules provisions from the keys found among the shown evidence items.

| Set | Expected provisions | mkr3d @3 / @6 | exp18d @3 / @6 |
| --- | --- | --- | --- |
| Case studies (40) | 176 | 23 / 27 | 23 / 31 |
| Z questions (64) | 160 | 43 / 52 | 45 / 52 |

Other measures:
- **Abstentions:** none on either site.
- **Service notes and code-change notes:** unchanged (3 and 17 service notes; a code-change note on every item).
- **How many items change:** 78 of the 104 show a different evidence set, even though exp18d changes only corrected Gazette, Entitlement Rules and AFT pages. Most changed items swap one or two Army Act, Army Rules or Regulations pages. The likely cause is corpus-wide statistics (passage count and average length), not the corrected pages themselves. This is not yet tested.
- **Movement in expected-provision hits at @6:**
  - Gains: C01, C12, C16, C19, C27, Z08, Z37.
  - Losses: C21, Z40, Z62.

## Item-level check against the keys (gains and losses within the first six evidence items)

**Gains: seven keyed provisions newly shown.**

| Item | Provision gained |
| --- | --- |
| C01 | s.91 |
| C12 | r.17 |
| C16 | r.168 |
| C19 | s.26 |
| C27 | s.43 |
| Z08 | s.46 |
| Z37 | s.34 |

**Losses: three keyed provisions no longer shown.** Opus independently read the same items and found the same swaps, without the keys.

| Item | Lost (keyed) | Replaced by |
| --- | --- | --- |
| C21 | Regulations for the Army para 168 (discharge certificate) | s.20 |
| Z40 | s.90 (deductions from officers' pay) | s.36 |
| Z62 | s.137 (commissions to examine witnesses) | r.139 |

Each lost provision answers a sub-question in its case. These are user-visible regressions, unlike s.91 in M38.

**Scorer artefact.** The C21 "loss" of r.13 that `score_ask.py` reports is not real. exp18d still shows Army Rules page 9, but the passage starts at sub-rule (2), so the scorer cannot read the rule number.

**Net effect:** seven keyed gains against three keyed losses, within six evidence items per question.

## E1: average passage length pinned to mkr3d's (port 5399, 19 December)

E1 is diagnostic only and was pre-registered.

Opus's start-up logs give the average passage length in tokens: 93.38 on mkr3d and 93.27 on exp18d, a 0.12% difference.

E1 matches exp18d on every measure:
- Y: 9 / 16.
- M: 24 / 38.
- Probes (LOST / CONTROL):
  - Set 1: 82 / 78.
  - Set 2: 191 / 79.
- Frequency-adjusted CONTROL: 74 of 124 (Set 1) and 76 of 133 (Set 2).
- Cases and Z: identical, with 0 of 104 evidence sets differing from exp18d.

So the global average length does not cause the 78 changed evidence sets.

The remaining candidates (untested) are:
- the global passage count, through IDF;
- corrected-page passages taking candidate slots before the research view selects its evidence.

## D1: candidate-pool logging (mkr3d on 5398, exp18e on 5397; PR 167 binaries), 19 December

Fable ran all 104 cases and Z questions on both instances.

**Logging changes nothing.** The evidence is identical to that of 5396 and of the earlier exp18e run, for all 104 items.

Fable's own aggregation of the candidate logs over the 78 items whose shown evidence differs:

| Where the pool differs | Items |
| --- | --- |
| Only the statute lane, lookup tier (the provision index) | 69 |
| The statute lane and the plain ranking | 8 |
| The plain ranking only | 1 |

Corrected pages appear in only 4 exp18e pools and in the shown evidence of only 1 item.

This confirms Opus's mechanism across the whole set, not just for C21, Z40 and Z62. The corrected Entitlement Rules text yields 110 more provision units (15,528 against 15,638). The provision lookup computes its BM25 statistics and its meaning-rank fusion over all units, so adding units to one instrument reorders the Army Act and Army Rules sections.

The seven keyed gains and the three keyed losses come from the same mechanism. Separating the units by instrument would remove both.

## D2a (5398) and D3 (5399), scored by Fable on 19 December

**Additional measures.** `gate_cz.py` (sha256 0fa297fa…) was written and run on the reference sites before any D2a or D3 result was seen. It adds:
- page-level keyed hits;
- issue coverage;
- keyed gains and losses against E2;
- a harm count: a shown provision from a rank or forum sibling group whose keyed member is a different one, and is not shown.

| Measure | mkr3d | E2 | D2a | D3 |
| --- | --- | --- | --- | --- |
| Y prov@10 / @25 | 9 / 16 | 9 / 16 | 9 / 16 | 9 / 16 |
| M prov@10 / @25 | 24 / 39 | 25 / 38 | 25 / 38 | 25 / 38 |
| Cases @3 / @6 (score_ask) | 23 / 27 | 23 / 31 | 23 / 31 | 23 / 31 |
| Z @3 / @6 (score_ask) | 43 / 52 | 45 / 52 | 45 / 52 | 44 / **51** |
| Cases @3 / @6 (page level) | 45 / 56 | 45 / 57 | 45 / 57 | 45 / 55 |
| Z @3 / @6 (page level) | 64 / 78 | 65 / 76 | 65 / 76 | 63 / 74 |
| Issues covered (of 115) | 46 | 46 | 46 | 45 |
| Harm count (cases / Z) | 3 / 0 | 3 / 0 | 3 / 0 | 3 / 0 |
| Original CONTROL Set 1 / Set 2 | 75 / 82 | 92 / 95 | 92 / 95 | 92 / 95 |
| Frequency-adjusted CONTROL Set 1 / Set 2 | 70 / 79 | 80 / 91 | 80 / 91 | 80 / 91 |
| Keyed gains / losses against E2 | — | — | 0 / 0 | 0 / 4 |
| Evidence sets differing from E2 | 78 | 0 | 0 | 19 |

D3's four keyed losses against E2 are C08 s.139, C25 s.27, Z60 s.153 and Z60 s.155.

Readings:
- **D2a** is identical to E2 on every item. Freezing the provision index's global BM25 statistics changes nothing, so it is not the mechanism.
- **D3** (per-instrument statistics) fails the gate: Z @6 is 51 against mkr3d's 52. It also loses four keyed provisions against E2 and recovers none of the three.
- **Page-level scoring of E2 itself:** E2 is already below mkr3d on Z @6 (76 against 78). The registered `score_ask` measure ties (52 against 52).

## Root cause found by Opus, and D6 scored by Fable (19 December)

**Root cause (Opus).** The provision-meaning vectors for every exp18* build were re-embedded from scratch. The same text then receives slightly different vectors:
- Of 15,321 common texts, only 432 have identical vectors.
- The median cosine between the two versions of a text is 0.985.

That alone reorders the statute lane.

**D6.** D6 is E2 with mkr3d's vector file reused, plus only the 155 texts that mkr3d lacked. On D6, C21, Z40 and Z62 are byte-identical to mkr3d.

**Correction to earlier sections of this record.** The original text above is kept.
- The seven keyed gains, the three keyed losses and the "78 of 104 items changed" all came from this vector noise, not from the corrected text.
- The earlier reading ("neutral to mildly positive", "+4 at @6") is withdrawn.

**D6 against mkr3d: the clean effect of E2's corpus change on the research view.**
- **Changes:** 9 of 104 evidence sets differ, each by one or two items. Only one involves a corrected page (Z31, a Gazette notification page).
- **Keyed effect:** D6 loses C08 s.38 and s.39 (Army Act page 19) and gains no keyed provision.

| Measure | mkr3d | E2 | D6 |
| --- | --- | --- | --- |
| Y prov@10 / @25 | 9 / 16 | 9 / 16 | 9 / 16 |
| M prov@10 / @25 | 24 / 39 | 25 / 38 | 25 / 38 |
| Cases @3 / @6 (score_ask) | 23 / 27 | 23 / 31 | 22 / 26 |
| Z @3 / @6 (score_ask) | 43 / 52 | 45 / 52 | 43 / 52 |
| Cases @3 / @6 (page level) | 45 / 56 | 45 / 57 | 44 / 54 |
| Z @3 / @6 (page level) | 64 / 78 | 65 / 76 | 65 / 78 |
| Issues covered (of 115) | 46 | 46 | 46 |
| Harm (cases / Z) | 3 / 0 | 3 / 0 | 3 / 0 |
| Original CONTROL Set 1 / 2 | 75 / 82 | 92 / 95 | 92 / 95 |
| Frequency-adjusted CONTROL | 70 / 79 | 80 / 91 | 80 / 91 |
| LOST Set 1 / 2 | 1 / 17 | 99 / 211 | 99 / 211 |

**Reading:**
- **Index-level effect:** E2's corpus change is large and positive for searchability (LOST and CONTROL).
- **Research-view effect:** small and slightly negative on cases (C08, desertion: s.38 and s.39 lost).
- **Product defect (Opus to pursue, with its own pre-registration):** meaning vectors should not depend on what else is embedded in the same run.
- **Comparisons:** every future comparison must hold the vector file fixed, apart from new texts.

## Reading

- **On these keys**, exp18d is neutral to mildly positive: +4 at @6 on the case studies, +2 at @3 on Z, and no net loss.
- **Effects are spread across the corpus:** many unrelated questions show a different evidence page. Changes to corrected text therefore need to be judged on development question sets, not only on probes of the pages they touch.
- **Limit of the keys:** they list Army Act and Army Rules provisions only. Evidence from Regulations, Entitlement Rules or judgments counts as irrelevant here, even where it is useful.
- **Not measured:** procedural usefulness, status and date labels, and missing-information prompts. These need case-by-case reading.
- **Label:** this is self-audit by the evaluator, not independent verification.
