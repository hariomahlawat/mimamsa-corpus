# DEV-REACH v1: a reach measure by dimension, frozen 23 December 2026 before any reach lane

**Why:** on sealed U and H the frozen CAND-2 reaches only about 28–31% of what is needed. The weakest dimensions are procedures, exceptions and courses of action. Opus has proposed three general lanes (remedy, implementing rule, sibling routes), registered on the provision side without sight of any needed-point list. This measure is fixed before any lane is built.

## What it counts (devreach.py)

**Population:** the U1 dev checklist on the 40 dev case studies.
- Scope: issue items whose key names an Army Act, Army Rules or AFT Act provision. That is 125 items and 199 keyed provisions.
- Each item has one dimension from tags.json.

| Dimension | Items |
| --- | --- |
| PROVISIONS | 37 |
| EXCEPTIONS | 34 |
| PROCEDURES | 28 |
| AUTHORITIES | 18 |
| COURSES | 8 |

**Reach:** an item is reached at @6 or @10 if any of its keyed provisions is shown there.

**Crediting:** at section level, by the gate_sec2 rule.
- Spans for the Army Act and Army Rules come from devret_index_v3.
- AFT spans come from aft_index.json (746906bd…). That index holds the 43 body headings on pages 5–15, checked to run in order. s.9A has no span.

**Also reported:**
- the keyed provisions over the 40 cases at @6 and @10;
- item-level keyed losses and gains at @6, which serve as the displacement guard.

**Not covered:** the 91 exception items without a provision and the 159 facts items. Only U1 judging can measure those.

## Baseline (CAND-2, out_CAND2, identical to S-D)

| Dimension | @6 | @10 |
| --- | --- | --- |
| PROVISIONS | 11 of 37 | 13 |
| AUTHORITIES | 10 of 18 | 12 |
| PROCEDURES | **3 of 28** | 7 |
| EXCEPTIONS | **2 of 34** | 2 |
| COURSES | 3 of 8 | 3 |
| All items | 29 of 125 | 37 |
| Keyed provisions | 29 of 199 | 37 |

- No AFT provision is shown on any dev case.
- **Sensitivity:** D6 scores 29 at @10 against CAND-2's 37, with @6 equal. The measure registers the earlier L1+F1 gain.

## Rule for each reach lane

One lane is registered at a time, on dev, against CAND-2.

**A lane is promising if all of these hold:**
1. **Target gain:** its target dimension(s) at @10 rise by at least 3 items.
   - Lane 2 (remedy): EXCEPTIONS plus COURSES.
   - Lane 1 (implementing rule): PROCEDURES.
   - Lane 3 (siblings): COURSES plus AUTHORITIES.
2. **No displacement:** zero item-level keyed losses at @6, and keyed @6 no lower.
3. **No harm elsewhere:** the existing gate_sec2 zero-loss holds on cases and Z, and sibling harm is no higher.
4. **Lane audit:** any table the lane uses (rule-to-section edges, remedy provisions, forum phrases) passes a seeded-50 source audit at ≥98%.

**A promising lane then needs, before it can join a candidate:**
- U1 judged on dev, reported only;
- a fresh sealed check, on a new set written for reach. No sealed set remains unused after H/P.

## Lane 2 (remedy lane, RL2): dev result, 23 December

**Arm:**
- Opus: PREREG_RL.md, bin-A3j (Web 602ad980…), table remedy_table.json (8a185f59…), output out_RL2.
- Control: out_CAND2.

**What the lane does:** after the first six items it adds at most two remedy provisions (AA s.164, AR r.15A, AFT ss.14, 15 and 30) whose object a shown unit names.

**DEV-REACH v1 (devreach.py ada47160)**

| Dimension | @6 | @10 |
| --- | --- | --- |
| EXCEPTIONS | 2 → 2 | **2 → 10 (+8)** |
| COURSES | 3 → 3 | 3 → 3 |
| PROCEDURES | 3 → 3 | 7 → 6 |
| AUTHORITIES | 10 → 10 | 12 → 11 |
| PROVISIONS | 11 → 11 | 13 → 12 |
| All items | 29 → 29 | 37 → 42 |

Keyed provisions @10: 37 → 40.

**Gates:**
1. **Target gain:** EXCEPTIONS+COURSES at @10 rose by 8 (needed at least 3). **Met.**
2. **Displacement:** no keyed losses at @6; keyed @6 29 = 29. **Met.**
3. **gate_sec2 at @6:** C and Z are identical (C 29, Z 64), harm is equal, with no gains or losses. **Met.**
4. **Source audit (Fable's mechanical self-audit):**
   - **Remedy rows:** 5 of 5.
     - Each quote is verbatim, and each is a genuine grant of a petition, application or appeal against the outcome of the named proceeding.
     - AR r.15A's heading does not parse, so its quote is placed in that rule by content: release on medical grounds, as in the stage X check.
   - **Triggers:** seeded 50 of 169 (seed 20261223), 50 of 50.
     - A first parse flagged three Army Rules units (r.17, r.28, r.40). The flags came from the parser, not the triggers: it had landed on editorial notes printed below the rules.
     - In the body text, each rule names courts-martial and an outcome word.
   - **Met.**

**Cost at @10 (reported, not gated):**
- 5 keyed provisions are pushed beyond place 10: C10 s.80, C12 s.26, C15 r.34, C27 r.8 and C28 r.22. Against these there are 4 keyed gains (s.163 and s.164 in C09, C14, C16 and C18).
- In items, the lane trades 3 lost (one each in procedures, authorities and provisions) for 8 gained in exceptions.

**Verdict:** RL2 is **promising**.

**Next steps:**
- U1 judged on dev, reported only.
- The fresh sealed reach set R, now being written.
- A variant placing remedies after place 10 would avoid the @10 cost. It would be its own registration.

### RL2: judged usefulness of the tail (U1 variant, reported only, not a gate)

**Design:**
- The first six are identical, so only places 7–10 were judged, pairwise.
- 40 dev cases and 262 checklist items (issues and exceptions; facts items excluded).
- Two blind AI judges each saw the shared first six and two unlabelled tails, X and Y, in random order. Files: tb/tj 1–2; the map is sealed.

**Results:**

| | CAND-2 | RL2 |
| --- | --- | --- |
| Identifiable within 10 | 77 | 74 |
| Tails likely to mislead | 4 | **0** |

- 59 items were identifiable from the first six alone.

**Item-level differences, 13 in all:**
- **RL2 gains 5:** 4 in exceptions, 1 in procedures. All are petition or appeal routes: AA s.164 and AFT s.15.
- **RL2 loses 8:** procedures 4, exceptions 2, authorities 1, provisions 1. Every loss is a base item at places 9–10 that the remedies displaced.

**Reading:**
- The remedies help where they land.
- The judged loss confirms DEV-REACH's @10 cost: as placed at 7–8, RL2 is not a net usefulness gain.
- **Recommendation:** RL2b, remedies appended after place 10, keeps the 5 gains without the 8 losses. It should be registered and tested on its own before any sealed check of the remedy lane.

## Lane 1 (implementing rules, IL1): dev result, 23 December

**Arm:**
- Opus: PREREG_IL.md, bin-A3k, table implementing_table.json (d98b3e0a…, 76 rows).
- Output: out_IL1. Control: out_CAND2.

**What the lane does:** after the first six items, it adds at most two Army Rules that cite a shown Army Act section.

**DEV-REACH v1:**

| Measure | @6 | @10 |
| --- | --- | --- |
| PROCEDURES | 3 → 3 | 7 → **8 (+1)** |
| PROVISIONS | 11 → 11 | 13 → 13 |
| EXCEPTIONS | 2 → 2 | 2 → 3 |
| AUTHORITIES | 10 → 10 | 12 → 11 |
| All items | 29 → 29 | 37 → 38 |
| Keyed provisions | 29 → 29 | 37 → 43 (+6) |

**Gates:**
1. **Target gain:** PROCEDURES+PROVISIONS rose by 1 at @10, against the 3 required. **NOT MET.**
2. **Displacement:** no losses at @6. Met.

**Verdict:** IL1 **does not meet** the registered promise rule. The table audit was not run, because gate 1 already fails.

**Note:** keyed provisions rose by 6 while issue items rose by only 1. The added rules mostly land on issues already reached, and give little to procedure issues not yet reached. The combination RL2+IL1 is not scored as a candidate, because one component fails.

## Append variants (LaneAppend=1, bin-A3l): dev result, 23 December

**Change:** lane items now follow every base item; they never displace one.

**Measure:** DEV-REACH v1.1 (devreach11.py, 9fdef029…). This adds **@all**, meaning every shown item, written before any append run was scored. @6, @10, the displacement guard and the targets are unchanged; only the window for the target becomes @all.

| Arm | Target gain @all | @6 losses | @10 losses | Other changes @all |
| --- | --- | --- | --- | --- |
| **RL2b** (remedies) | EXCEPTIONS+COURSES **+8** (2 → 10) | 0 | 0 | PROCEDURES +1; keyed @all 37 → 45 |
| **IL2** (implementing rules) | PROCEDURES+PROVISIONS **+3** (exactly at threshold) | 0 | 0 | EXCEPTIONS +1; keyed @all 37 → 46 |
| RL2b+IL2 (secondary) | EXCEPTIONS +9, PROCEDURES +3, PROVISIONS +1 | 0 | 0 | all items @all 37 → 50; keyed @all 37 → 54 |

**RL2b: PROMISING.**
- Target met and nothing displaced. The base list is an identical prefix (Opus check 104/104), so gate_sec2 at @6 is unchanged by construction.
- Table audit: already passed (5/5 + 50/50).

**IL2: target met, but the table audit FAILS.**
- Fable's mechanical and reading self-audit, seeded 50 of 76 rows (seed 20261223), found 47/50. The threshold is ≥98%.
- **The three defects, each a general class:**
  1. **Number-prefix boundary.** r.150 is mapped to AA s.34, but the text cites "section 340 of the Code of Criminal Procedure". A number must end at a word boundary.
  2. **Other-instrument exclusion missed in a list.** r.147A is mapped to AA s.3, but the text cites "sections 3 and 5 of the Indian [Official Secrets Act]". The exclusion must look past the whole number list.
  3. **"Sub-section N of section M" read as section N.** r.201 is mapped to s.2 from "sub-section 2 of section 164".
- **Recorded but not counted as defects:**
  - Two r.199 rows whose quote did not match the served text verbatim, apparently a line-break artefact.
  - r.204 maps to both s.169 (its heading) and s.179 (its text). That is a discrepancy in the printed Rules, and both are genuine citations in the rule's own text.
- **Next step:** Opus to fix the three classes generally and re-extract. Then a fresh seeded 50 on the new table, followed by an IL2 re-run before any judgement.

**Judged tail of RL2b** (pairwise, places 7 and on): to follow. The combination waits for the IL2 fix.

### RL2b: judged tail (pairwise, places 7 onwards; reported only)

**Design:** the 38 dev cases where RL2b appended anything, 249 checklist items, judged pairwise by two blind AI judges. Files: useful_rl2b tb/tj 1–2; the map is sealed.

**Result:**

| | CAND-2 | RL2b |
| --- | --- | --- |
| Identifiable | 67 | **70** |
| Misleading | 2 | 2 |

- **RL2b gains 3**, all in exceptions: C15-I4 and C18-I4 through AFT s.15, and C18-X3.
- **RL2b loses 0.**
- **Misleading flags:** the same in both arms. In C34 both arms show a base Navy Pension Regulations passage that runs against the checklist point. It is not a lane item. It is a base passage that S-D moves later but does not remove, and is noted for the applicability stream.

**Judges versus the mechanical count:** the judges credit fewer gains (3) than DEV-REACH (+8 items). A remedy provision shown is not always judged enough to identify the remedy point in full.

**Verdict:** RL2b is a **net gain without loss**, so it is cleared for a frozen build and its single run on sealed set R.

## IL table v1 and IL3 (23 December)

**What Opus fixed** (extractor 1ff70d1e). The three defect classes, plus "of the said Act" or "of the aforesaid Act" read as the Army Act. Table v1, 796defbf…, has 73 rows.

**Audit (Fable's self-audit):** a fresh seeded 50 (seed 20261224) passed **50/50**.
- All 50 quotes are verbatim in the served text. For r.18 and r.199 only after whitespace normalisation, which is a line-break artefact.
- Each quote is a genuine citation of the mapped Army Act section, with no other-instrument or sub-section misreading.
- r.150 → ss.59/60 was checked: the rule cites "sections 59 and 60" with no other instrument named.

**IL3 on dev** (out_IL3, LaneAppend=1):
- PROCEDURES+PROVISIONS @all: +3;
- EXCEPTIONS: +1;
- keyed @all: 37 → 46;
- 0 losses at @6 and @10.

**Verdict:** IL3 is **promising**.

**Next:** the judged tail. Because set R is single-use, it is held for the combination RL2b+IL3 if IL3's judgement holds. The R registration will be amended before any run.

### IL3: judged tail (pairwise, places 7 onwards; reported only)

**Design:** the 30 dev cases with rules appended, 196 checklist items, two blind AI judges. Files: useful_il3 tb/tj 1–2; the map is sealed.

**Results:**

| | CAND-2 | IL3 |
| --- | --- | --- |
| Identifiable | 59 | **63** |
| Misleading | 0 | 0 |

- IL3 gains 4: exceptions 3 and authorities 1. The sources are AR r.182 (the cross-examination proviso), the court-of-inquiry rules, and r.193 (the prescribed officer under s.91).
- IL3 loses 0.

**Verdict:** IL3 is a **net gain without loss**. It is eligible for a sealed check on its own fresh set, since R is being used for RL2b.

**Note on set R:** it was run once on frozen RL2b, as originally registered, because Opus served it before the hold request arrived. So the hold described above did not apply, and the R registration stands unamended.

## Lane 3, step 1: forum map audit (23 December)

**What was audited:** Opus's map, PREREG_FM.md, forum_map.json (d027fdd6…, 193 units). A seeded 50 (seed 20261225), read by Fable as a self-audit. Each row was checked against the unit's heading and first sentence.

**Result: 47/50. FAILS** the 98% threshold. There are three defect classes:

1. **Negation leak.** AR r.18 is labelled CM from a heading about dismissal "otherwise than by sentence or court-martial". The earlier fix for "otherwise than by court-martial" does not reach intervening words, so a negation scope must cover the whole "otherwise than by …" phrase.
2. **A coordinated kind missed.** AA s.182 is labelled CM and SGCM from "empowered to convene a general or a summary general court-martial", so GCM is missed. Coordinated adjectives before "court-martial" must each yield a kind.
3. **Role, not forum.** AA s.34, an offence, is labelled CO because its first sentence mentions compelling "any commanding officer". A forum or authority must be the one deciding, trying, awarding or acting under the unit; a person acted upon does not count.
   - AR r.123, "previous convictions … by a court-martial or by a criminal court", is the same kind of case. It is recorded but not counted.

**Passed on reading:** the other rows, including several where my display caught the arrangement-of-sections list instead of the body. In those cases the labels were checked against the body heading.

**Next step:** Opus fixes the three classes generally and re-extracts. Then a fresh seeded 50.

**Lane mechanism:**
- Opus's proposal is acceptable as the basis for a registration, with two conditions. Triggers must use only deciding-role forum rows, so class 3 matters for triggers as well. Placement must be append.
- **Gate:** COURSES+PROCEDURES @all of at least +3, no displacement, and the judged tail.

## RL2b + IL3 combined (out_RLIL3): dev, 23 December

The combination was scored with DEV-REACH v1.1 against CAND-2.

| Measure at @all | CAND-2 | RL2b+IL3 | Change |
| --- | --- | --- | --- |
| EXCEPTIONS | 2 | 11 | +9 |
| PROCEDURES | 7 | 10 | +3 |
| PROVISIONS | 13 | 14 | +1 |
| All items | 37 | 50 | +13 |
| Keyed provisions | 37 | 54 | +17 |

- Losses at @6 and @10: 0. The RL2b list is an identical prefix (Opus check, 104/104).
- **Additivity:** the combination's gain equals the sum of RL2b's and IL3's.
- **Status:** RL2b has passed sealed set R. IL3 is waiting for sealed set S, now being written. If S passes, the combination becomes the candidate.

### Forum map v1 audit (23 December)

**Map:** forum_map.json 2cab77a4…, 184 rows, built by extractor e1f3d1c5.

**Audit:** a fresh seeded 50 (seed 20261226). This is Fable's reading self-audit, checked against each unit's body heading and first sentence. **Result: 49/50, at the threshold. PASSES.**

**The three v0 classes are all fixed:**
- the r.18 negation;
- the s.182 coordination: GCM and SGCM are now distinct where the forum decides;
- role: CO as the person acted upon is dropped. In the sample, the deciding-role rows were all correct: s.85, s.104 "signed by his commanding officer", s.168, r.31 and s.102.

**One residual miss:** AR r.149's first sentence reads "it appears that a court-martial had jurisdiction to try". That is a deciding-role subject inside a "that"-clause, and it got no CM label. The row carries SCM only. This is a recall miss, not a wrong label, and it was noted for the lane registration.

**On s.182 "convene":** the convened forum is not taken as the unit's forum. I accept this as registered; it is not a defect.

**Verdict:** the forum map passes, and lane 3 may be registered on the agreed terms. The terms are:
- deciding-role triggers;
- append placement after lanes 2 and 1;
- a gate of COURSES+PROCEDURES @all ≥3;
- no displacement;
- the judged tail.

## Lane 3, SR1: sibling disposal routes (dev, 23 December)

**Arm:** PREREG_SR.md; disposal table 18267edf…, built over the audited forum map v1; bin-A3m; append placement; out_SR1.

**What the lane did:**
- It fired on 85 of 104 questions, always adding 2 items.
- Only 3 distinct added sets occur. The most common are {79, 119}, 45 times, and {118, 119}, 39 times.

**DEV-REACH v1.1 at @all:**

| Measure | Change |
| --- | --- |
| COURSES | +0 |
| PROCEDURES | +2 |
| PROVISIONS | +1 |
| All items | 37 → 40 |
| Keyed provisions | 37 → 39 |
| Losses at @6 / @10 | 0 / 0 |

**Gate:** COURSES+PROCEDURES must rise by at least 3. It rose by **2**, so the gate is **NOT MET**.

**Verdict:** SR1 is **not promising**. No judging was done.

**Fable's ruling on SR2** (a tighter trigger):
- **Not now.** A trigger redesigned after seeing SR1's result would be a fresh registration fitted to the same dev set.
- **The dev measure is weak for this lane.** It has only 8 COURSES items, which cannot separate trigger designs reliably.
- **Revisit when:**
  - a dev set rich in course-of-action problems is available, or
  - the owner asks specifically for disposal-route guidance.
- **For now,** priority goes to IL3's sealed check (set S) and the applicability follow-up (the C34 service note).

## RL2b specificity variant RLS1 (dev, 23 December): NOT PROMISING

Opus registered PREREG_RL_S1: the court-martial trigger fires only when the unit's own text ties a finding, sentence or order to a court-martial.

| | RL2b | RLS1 |
| --- | --- | --- |
| Fire rate | 96/104 | **55/104 (52.9%)**, against the <50% registered |
| EXCEPTIONS @all, change from CAND-2 | +8 | +5 |

- RLS1 also shows COURSES +0 and keyed @all 37 → 43, with no losses.
- RLS1 is less specific than registered and keeps only part of RL2b's gain. RL2b stays.
- No re-tuning on the seen dev set.

## Base-reach loss diagnosis on CAND-3 (dev, 23 December)

**Data and method:**
- **Dump:** Opus's cand20_CAND3, on CAND-3 exactly. Replies are identical to out_V2 on 104/104. 403 agent queries.
- **Scripts:** stage_diag2.py, plus reach/stage_diag.py (v1, superseded because it over-counted lane units past the k=8 cut).
- **Stages:** each of the 125 issue items gets the earliest stage at which a keyed AA/AR/AFT provision of its own is present.
- **Crediting:** lane units are counted exactly. Plain passages are credited at page level, which is an upper bound.
- **Assumption:** the lane items in packed_k are the first n of provision_lane.

| Stage | Items | Share |
| --- | --- | --- |
| Shown in the reply | 46 | 37% |
| In the agent's input but not shown: lane | 15 | 12% |
| In the agent's input but not shown: plain (upper bound) | ≤7 | ≤6% |
| Ranked by the statute lane just below the k=8 cut | 14 | 11% |
| Only in a k=20 retrieval (upper bound) | ≤13 | ≤10% |
| Not retrieved by any query | 30 | 24% |

**Losses by dimension:**
- **Not retrieved:** concentrated in PROVISIONS (14 of 33 issues) and EXCEPTIONS (9 of 34).
- **Lane cut:** concentrated in PROCEDURES (7).
- **Dropped by the agent:** spread across dimensions, including COURSES 3 of 8.

**Reading (preliminary, seen dev set):**
- About 29 items (23%) reach the agent's lane input or sit just below the lane cut, but are not shown. That is a mechanical loss, recoverable without new retrieval.
- About 30 items (24%) are a query or vocabulary gap.

**Proposed mechanism for Opus to register: LC1, "lane carry-through" (append).**
- After all base items and lanes, append up to N statute-lane units that the agent received but did not show.
- Optionally, also include lane units ranked just below the cut.
- The gate follows the RL2b and IL3 pattern: dev reach @all, no displacement, the judged tail, then a fresh sealed set.
- A sealed set must be written before LC1 is promoted.

## Burden measure BURDEN v1 (owner item 4), frozen 23 December before any LC1 result

**Script:** reach/burden.py, bc9abae0….

**What it reports, per append arm against its base, on dev:**
- the prefix check;
- fire rate;
- added items and characters;
- reply length;
- **duplication**, at two levels:
  - unit level: the added item's credited AA/AR/AFT units were already shown earlier;
  - text level: at least 50% character 5-gram overlap with an earlier item.

**Judged measures:** misleading and **irrelevant** are judged per tail passage in the blind tail judgement. The judge prompt gains an irrelevant flag.

**Coverage** is reported by DEV-REACH v1.1 at @all, together with Opus's exact provision-level logging once it is supplied.

**Reference reading: RL2b as part of CAND-3** (out_CAND2 → out_V2):

| Measure | Value |
| --- | --- |
| Fires on | 96/104 questions (92%) |
| Items added | 189, at most 2 per question |
| Characters added per fired question | median 1394, max 3073 |
| Reply length | median 8 → 10 items |
| Duplicates | 0 at either level |
| Non-prefix questions | 2, the S-D2 reorders on d056/d065 |

**LC1 gate (registered now, owner item 3).** LC1 and LC1b are each judged independently against out_V2.

| Requirement | Threshold |
| --- | --- |
| ALL @all | +6 or more |
| Displacement | none (identical prefix) |
| Text-duplicate added items | at most 10% of added items |
| Judged tail | gains ≥ losses; misleading not higher; irrelevant reported |

- A variant that passes goes to a fresh sealed set.
- The variants are compared on coverage per 1000 added characters.

## LC1 and LC1b, lane carry-through (dev, 23 December), judged independently against out_V2 (CAND-3)

**Candidate order confirmed by Opus.** Lane items are the first n eligible provisions of provision_lane, in order.

| Measure | LC1 | LC1b |
| --- | --- | --- |
| Base prefix identical | 104/104 | 104/104 |
| ALL @all | 46 → 52 (+6; the gate is ≥ +6) | same |
| Keyed @all | +7 | same |
| Losses @6/@10 | 0 | 0 |
| Fire rate | 99% | 100% |
| Added items | 363 | 378 |
| Added characters per fired question, median | 2,018 | 2,108 |
| Reply items, median | 10 → 14 | 10 → 14 |
| Text duplicates | 15 (4%) | 15 (4%) |
| **Judged tail** (2 blind AI judges, 40 cases, 421 items) | +7 / −0; misleading 4 v 4 | +7 / −0; misleading 5 v 5 |
| **Added passages judged irrelevant** | 140 / 149 (94%) | 138 / 149 (93%) |
| Existing tail passages (place 7 onwards) judged irrelevant, for calibration | 177 / 216 (82%) | — |

**Verdicts.**
- **LC1** meets its registered dev gate: coverage, no displacement, duplicates and judged tail.
- **LC1b** gives the same coverage at greater burden, so it is dominated.

**Reading cost.**
- LC1 yields about 0.03 newly covered issue points per 1,000 added characters.
- For comparison, RL2b on the same dev set yielded +9 points for about 134,000 characters, about 0.07 per 1,000.
- Most added material is judged irrelevant.

**Recommendation.**
- LC1 must not join the main list as it stands.
- Register LC1 shown under a separate, collapsed **"Further provisions"** heading (owner item 4). It would be measured as a separate section, so the main list's reading burden is unchanged.
- Only then commission a sealed set for it.
- Any reduction of N is a new dev registration.

**Corpus finding.** Both judges independently flagged the same base-tail passage in C34 as misleading in both arms: a garbled Navy Pension Regulations passage that points the wrong way on aggravation below 50%. This is a corpus-quality defect, owner item 7, separate from the V2 service note. It has been referred to Opus for the OCR and corpus-correction queue.

### LC1/LC1b exact provision-level coverage (owner item 3), 23 December

**Data:** Opus's re-runs on bin-A3s, where every shown item carries its provision units. Each re-run matches its earlier run on evidence and disclosures, 104/104. The control prefix is identical 104/104.

**Script:** reach/exactreach.py. An issue item is reached when a keyed AA/AR/AFT provision is among the units of the shown items.

**Exact results (CAND-3 → LC1; LC1b identical):**

| Measure | @6 | @10 | @all |
| --- | --- | --- | --- |
| ALL | 32 → 32 | 39 → 39 | **48 → 55 (+7)** |
| Keyed provisions | 35 → 35 | 44 → 44 | **52 → 61 (+9)** |

- By dimension at @all: EXCEPTIONS +3, PROVISIONS +2, COURSES +1, PROCEDURES +1.
- **Comparison with section-level crediting:** devreach v1.1 gave a CAND-3 base of 46 and +6. Exact crediting gives 48 and +7, so the earlier figures were slightly conservative. The judged +7/−0 agrees with the exact gain.
- **Misleading and irrelevant:** these were already judged per passage, so they are exact. Irrelevant 140/149 (LC1) and 138/149 (LC1b); misleading equal to CAND-3.
- **Verdicts unchanged:** LC1 meets its dev gate, with the burden and relevance caveat recorded above. LC1b is dominated.

## First VOC and IX dev runs against C4 (CAND-3 + IL3), mechanical only, 23 December

These are Opus's runs under PREREG_VOC_REL and PREREG_IL_X, scored by Fable with DEV-REACH v1.1 (section crediting) and BURDEN v1. They are dev data only. None of them is the compliant B or A arm.

| Arm | What it changes | ALL @all (C4 = 50) | Keyed losses @6/@10 | Lists that differ from C4 |
| --- | --- | --- | --- | --- |
| VOC1 | glossary as lookup expansion | 49 (−1) | C30 s.29 lost at both | 18 |
| VOC2 | abbreviation table | 50 (0) | none | 2 |
| VOC3 | both | 49 (−1) | C30 s.29 lost at both | 18 |
| IX1, IX2 | exception-aware IL tables | 50 (0) | none | 17 (tail only) |
| IX3 | adds the provision an exception names | 50 (0) | none | 17; 5 items added on 5 questions |

**Reading.**
- Putting the glossary into the lookup **changes the original searches and loses a keyed provision with no gain.** This confirms the owner's direction: the vocabulary approach must add searches and append their results (arm B1), never rewrite the lookup. VOC1 and VOC3 are not candidates.
- The abbreviation table does nothing measurable on dev.
- The IX arms are reach-neutral on dev, as expected for a safeguard. Their value is judged on notes and misleading material, under PREREG_XR.
- REL2 was incomplete when scored (25 of 104 files).

## B1, A1 and XRc2 on dev, mechanical, 23 December (judgement pending)

Opus's runs under PREREG_B1_A1 and the PREREG_XR correction. Controls: C6 (CAND-3 + IL3 on bin-A3w) for B1 and A1; C5 for XRc2. Base prefix identical 104/104 in every arm. DEV-REACH v1.1 and BURDEN v1.

| Arm | What it adds | ALL @all (base 50) | Keyed @all (base 54) | Losses @6/@10 | Fires | Items added | Median added characters (fired) | Text duplicates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1g | one added glossary search, results appended | 53 (+3) | 60 (+6) | none | 73/104 | 202 | 1,488 | 18 |
| B1a | one added abbreviation search | 51 (+1) | 55 (+1) | none | 30/104 | 81 | 1,421 | 2 |
| B1ga | both | 53 (+3) | 60 (+6) | none | 78/104 | 215 | 1,468 | 17 |
| A1 | RT1 neighbours incl. operative | 55 (+5) | 63 (+9) | none | 101/104 | 261 | 1,808 | 22 |
| A1x | exception, proviso and limitation neighbours only | 54 (+4) | 59 (+5) | none | 74/104 | 150 | 1,133 | 1 |
| XRc2 | carry-alongside with chained limits, no duplicates | 52 (+2) | 56 (+2) | none | 25/104 | 36 | 690 | 1 |

- **By dimension.** B1g gains PROCEDURES +2 and COURSES +1. A1x gains EXCEPTIONS +3 and PROVISIONS +1. XRc2 gains EXCEPTIONS +2.
- **Selection for judging.** B1g stands for approach B (B1ga adds nothing over it; B1a is weak). A1x stands for approach A: it uses only the audited reference classes and gains nearly as much as A1 with 43% fewer items. A1's operative part rests on the class that failed audit.
- **Efficiency (points per 1,000 added characters, total):** XRc2 about 0.12; A1x about 0.05; B1g about 0.03. RL2b was about 0.07 and LC1 about 0.03.
- B1g's 18 text duplicates are 8.9% of its items, inside the ≤10% rule.

### Blind judgement of B1g, A1x and XRc2 on dev, 23 December

Two blind judges per arm, sides randomised, places 7 onwards, against the arm's control (AI judgement, not legal review). Only cases whose lists differ are judged.

| Arm | Cases / items judged | Gains / losses | Misleading (arm v base) | Extra passages seen | Of those, irrelevant |
| --- | --- | --- | --- | --- | --- |
| B1g (vocabulary) | 39 / 412 | +7 / 0 | **5 v 4** | 110 | 92 (84%) |
| A1x (relations) | 31 / 324 | +8 / 0 | 4 v 4 | 70 | 59 (84%) |
| XRc2 (safeguard carry) | 12 / 124 | +4 / 0 | 2 v 2 | 13 | 10 (77%) |

For comparison, the base tail itself is judged about 78–80% irrelevant in these same packets.

**Verdicts on dev.**
- **XRc2 passes.** Its earlier fault (a carried provision shown without its own limit) is gone: no misleading difference, no losses. With XRa and XRb it completes the 197A safeguard.
- **A1x passes on gains and misleading.** Its added passages are mostly irrelevant to the question asked.
- **B1g does not pass: misleading is higher by one.** The extra flag is an Air Force passage brought in by the added glossary search on an Army question. The added search does not go through the service handling (S-D2 demotion and note) that the main list has. That is a general fault, with a general fix.

**The irrelevance problem is common to every appended lane.** RL2b, LC1, A1x, B1g and XRc2 all add material that is 77–94% irrelevant to the particular question, close to the base tail's own rate. The plan registered for set W allows at most 25% irrelevant additions. On this evidence no arm as built would meet it.

**Consequences (no gate is changed here).**
1. B1 must apply the same service handling to its added results before it can go to W.
2. A and B should put their additions in a separate collapsed field (as designed for LC1-H), so that the main list's reading burden is unchanged.
3. The 25% rule for W stands unless the owner amends it before any W run. The option for the owner is recorded as PD-W-01: judge added material against the base tail's own irrelevance rate, not against a fixed 25%.
