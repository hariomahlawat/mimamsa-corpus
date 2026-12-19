# PREREG_A amendment A5: blind audit of Opus's provision scope table v1 (19 December 2026)

**What was audited:** Opus's scope table, sha 70e59bd1 (1,498 units; 76 scoped, 1,422 GENERAL).
- **Sample:** seed 0x70e59bd1. 60 of the 76 scoped units and 40 GENERAL units, shuffled.
- **Reader:** one AI reader labelled the personnel category each unit AFFECTS, from the unit text only, without seeing Opus's labels.
- **Status:** this is AI reading (Fable-commissioned self-audit, not independent or legal verification).
- Unit numbers only are given here. The table holds Regulations text and stays local.

## Precision of scoped labels (gate: ≥ 95%)

An error counts when Opus's label would make a provision **incompatible with a person the reader finds it covers**. That is the error that would wrongly label or demote a provision.

The reader's OTHER_RANKS for "persons other than officers" (AA s.26, s.91) came from Fable's own example mapping in the brief. Literally, the phrase covers JCOs, WOs and NCOs too. So Opus's label is counted correct there.

| Item kind | Units (Opus label → reader) | Count |
| --- | --- | --- |
| Officer label where the officer is only the person exercising a duty or power | Regs Vol I paras 353, 616, 862, 757, 913, and para 51 (arguable) | 6 |
| A mixed paragraph labelled by one limb | Regs paras 395 (NCO; also sepoys), 1340 (officer; also JCO/WO/OR), 324 (officer; also JCO/WO/OR) | 3 |
| Wrong category | Regs para 177 (officer; the reader finds JCO) | 1 |

- **Result: 50/60 correct = 83%** (85% if para 51 is counted correct). **FAILS the 95% gate.** Under PREREG_A the table is not used.
- **Minor, not counted as errors:** paras 417 and 623 differ only in whether NCOs are included. Opus's label is the more lenient, so it would not cause a wrong demotion.

## Missed scope among GENERAL units (reported, not gated)

The reader found a category limit in **10 of 40 GENERAL units (25%)**:
- AA s.120 (the SCM limit in sub-s. 3), AA s.119 (WO proviso);
- Regs paras 1337, 178, 106, 746, 1012, 331, 931, 157.

## Main causes, for the next version

1. **Duty and command paragraphs.** In the Regulations, a heading such as "duties of officers" or "commanders" names the person who performs the duty, not the person affected. The A2 rule must apply to headings too, not only to "by …" clauses and role words.
2. **Mixed units.** Paragraphs whose limbs address different categories need MIXED, meaning no action, rather than the first limb's category.
3. **Sub-section provisos** (AA s.119, s.120) are missed when the first sentence is general.

The question-side audit is still in progress and is recorded separately.

## Question-side audit: Opus's person_category.py (sha c2084950…) on the 104 development questions

- **Reference:** question-only annotations written by a separate AI reader from question text alone, without keys or Opus's script. Frozen as annotations.json, sha 3f11e0bb…. This is self-audit within the same model family.

| Outcome | Items |
| --- | --- |
| Opus category overlaps the annotation | 30 |
| Both UNKNOWN | 21 |
| Opus UNKNOWN, annotation known | 47 |
| **Opus category disjoint from the annotation (wrong)** | **6** |

- **Wrong-category rate:** 6 of the 36 items where Opus commits to a category = **17%**, against a gate of ≤ 2%. **FAILS.**
- **UNKNOWN rate:** 65%, above the 50% level at which PREREG_A says the mechanism is effectively inert.

The six errors share one pattern. An officer named in a role is taken as the person in question:
- **Roles mistaken for the person:** a Major, Lieutenant Colonel, Brigadier or Captain who is counsel, the commanding officer or another authority (C09, C12, C27, C33, C34), and "a major" who conducts a trial (Z32).
- **The real person's title is missed:** these are titles the extractor does not recognise as persons, such as "Ex-Naik", "Ex-Havildar", "Recruit" and "Havildar (Clerk)".

**Verdict:** the question side fails too. No A0 or A1 arm may run until both audits pass on new versions, each checked on a new sample or a new question set.

## Question-side audit of person_category.py v2 (sha c7e8efd3…) on sealed set H/P (48 items)

**Reference:** the person category in the sealed H/P keys, written before v2 existed. Opus has not seen H/P. Only item ids and outcomes are reported here.

| Outcome | Items |
| --- | --- |
| Agrees with the key | 14 |
| Wrong category (H03: officer where the key says JCO; a sentence-boundary error, "Lieutenant Colonel. He") | 1 |
| Commits to one category where the key says the item involves several persons (H08, H11) | 2 |
| UNKNOWN | 31 (65%) |

- **Wrong-category rate:** 1 of the 15 committed items whose key names a single category = 6.7%. Counting the two commitments on mixed items, it is 3 of 17 = 18%.
- **Verdict: FAILS** the ≤ 2% gate on either count.
- **UNKNOWN 65%:** above the 50% line, so the extractor is **inert** under PREREG_A.
- **Integrity:** the H/P question-side audit is now used up. Any later person-category version needs another question set.

## Blind audit of scope table v2 (sha d065ebce…; 50 scoped, 180 MIXED, 1,268 GENERAL)

**Sample:** seed 0xd065ebce.
- **Scoped:** v2 has only 50 scoped units, so all 50 were audited. **36 of them were among the 100 seen in the v1 audit** and are reported separately.
- **GENERAL and MIXED:** 40 GENERAL and 20 MIXED units, drawn excluding the seen units.
- **Reader:** a new AI reader, with no access to the labels. Its brief was corrected: "persons other than officers" is read literally.

**Precision of scoped labels.** A label is counted correct only if every category the reader finds affected is within Opus's scope.

| | Correct | Wrong |
| --- | --- | --- |
| Seen in v1 (36) | 35 | 1: AA s.45, which the reader labels MIXED (officer limb and JCO/WO limb). This is arguably harmless, since the union is the same. |
| New (14) | 11 | 3: Regs para 60 (the reader says MIXED), para 920 (the reader says GENERAL: the ranks named are those inspecting), para 1393 (the reader says the liability falls on the officer; MIXED is arguable) |
| **All 50** | **46 (92%)** | 4 |

- **Verdict: FAILS the 95% gate**, narrowly: 94% if AA s.45 is counted correct. On the 14 unseen scoped units precision is 79%, which is weaker evidence because the sample is small.
- **Missed scope among GENERAL (reported only):** 8 of 40 (20%):
  - Regs paras 422, 1285, 161, 1347, 1397, 91, 1218;
  - AR r.188.
- **MIXED (no action, so safe):** the reader agrees MIXED on 5 of 20, finds GENERAL on 8 and finds a single scope on 7. Treating units as MIXED costs coverage, not accuracy.

**State of stream 5:**
- Both v2 audits fail. The question-side extractor is also inert (65% UNKNOWN), so an A arm could not do much even if the table passed.
- The seen material is now extensive: 50 scoped units plus 160 others, and 152 questions. Any v3 needs new audit material.
