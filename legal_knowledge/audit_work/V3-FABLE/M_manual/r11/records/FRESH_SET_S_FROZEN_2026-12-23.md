# Fresh sealed procedures set S, frozen 23 December 2026 (hashes only)

**Purpose:** the single sealed check for the implementing-rule lane (IL3), which passed on dev. Not shared with Opus.

**How it was written:**
- By a separate AI agent, using only the document-text route.
- No search or ask routes, no other sets, keys or holdback folders.
- The 40 dev scenarios were avoided.
- The agent's scratch copies were deleted after hand-over.
- **Status:** AI-authored. Fable's re-run of the checker is self-audit, not independent legal verification.

**Contents:**
- 24 problems, S01–S24, each at most 950 characters.
  - 12 turn on Army Rules procedure under an Army Act power.
  - 6 turn on exceptions and limits.
  - 6 turn on courses of action and the competent authority.
- 143 issues:

| Dimension | Issues |
| --- | --- |
| EXCEPTIONS | 27 |
| COURSES | 26 |
| PROCEDURES | 26 |
| FACTS | 25 |
| AUTHORITIES | 24 |
| PROVISIONS | 15 |

- 188 keyed provisions:

| Source | Provisions |
| --- | --- |
| AA | 99 |
| AR | 75 |
| AFT | 8 |
| ER | 6 |

- 5 not_held entries.
- Fable re-check: checksums OK. Checker PASS, 188/188 anchors, 0 errors.

**Files:**

| File | sha256 |
| --- | --- |
| FRESH_PROBLEMS_S.json | 1f319b77433af652491b5924871eace4e790dd1cb68826573cc5584faa6d4e50 |
| FRESH_PROBLEMS_S_key.json | 65b0a140b30f2f06d3fbb87612c61f5ab2a65b20d2c4eaee67d01183e28fe853 |
| check_fresh_s.py | 9c2aa1a7919cf0eb00bf8d45cac3e9c341d3eddcdf109c06a4d819f6ce1bb731 |

## Run registration: IL3 (before any S run)

**Arms:** one run each on the same binary, served by Opus one at a time. Logs go unread to holdback9/logs.
- Frozen IL3: CAND-2 + LaneAppend=1 + IL table v1 796defbf, with no remedy table.
- CAND-2 control: lane off.

**Scripts:**
- s_ask.py (eba4d5bc…)
- s_reach.py (41ac7ff5…): the r_reach crediting applied to the S key. 138 of 143 issues are creditable.

**Pass rule:**
1. **No displacement.** The control is an identical prefix on every item, with zero keyed losses at @6 and @10. Transport errors invalidate the run.
2. **Target.** PROCEDURES+PROVISIONS at @all must rise by at least 2. S has 40 creditable issues in those dimensions.
3. **Judged tail.** Blind and pairwise, as for R. Gains must be at least losses, and misleading must not be higher.

Results are reported as aggregates only.

## Result (23 December): IL3 on sealed set S is a **NARROW FAIL** at gate 3. S is consumed.

**Runs.** Each was asked once on bin-A3l, with 0 errors. Logs are unread.

| Run | File | sha |
| --- | --- | --- |
| IL3 | s_IL3.json | 700de6db… |
| Control | s_CTL.json | 2f442075… |

**Results against the pass rule:**

| Gate | Requirement | Result |
| --- | --- | --- |
| 1. No displacement | Control is an identical prefix, zero keyed losses | **Pass.** Identical prefix on 24/24; 0 keyed losses at @6 and @10. |
| 2. Target | PROCEDURES+PROVISIONS @all up by 2 or more | **Pass.** +5 |
| 3. Judged tail | Gains at least losses, and misleading no higher | **Fail.** Gains and losses pass at +5/−0, but misleading is IL3 1 against control 0. |

- **Gate 2 detail:** PROCEDURES 12→17, PROVISIONS 7→7, EXCEPTIONS 9→12. Keyed @all 35→42. Lane items appear on 18 of 24 problems.
- **Gate 3 detail:** the judging was blind, pairwise and AI-performed, across 18 problems and 106 items. Identifiable items rose 50→55.

**The flag.** One item: appended AR r.197A on a problem keyed to the s.70 bar. The rule is verbatim and correct (Fable self-audit). It is still a fail under the registered rule.

**Status:** referred to the owner as PD-IL3-01. Nothing has been relaxed or re-judged.

## Owner decision PD-IL3-01 (23 December)

IL3 is approved by explicit owner exception as a development candidate. The narrow fail above is preserved unchanged.

## Rule 197A flag: examination and general safeguard (Fable, 23 December; self-audit, not independent)

**What happened.**
- On S15, the base list showed AA s.125, the choice between a criminal court and a court-martial.
- IL3 appended AR r.197A, which names the prescribed officer under s.125, "except in cases falling under Section 69 … in which death has resulted".
- The keyed point was the s.70 bar on trying a civilian's murder by court-martial. **Neither arm showed s.70.**
- The rule is verbatim, and its link to s.125 is correct. The judge's concern was an inference that a reader missing s.70 could draw from the exception clause.

**What it shows generally.** The IL table (73 rows) was profiled with reach/il_xref.py:

| Feature of the rule's own text | Rows |
| --- | --- |
| Refers to another Army Act section besides its object | 33 |
| Contains exception or proviso words | 20 |
| Both | 9 (rules 197A, 22, 26, 201) |

- The table also links r.197A to **s.69**, yet s.69 appears in that rule only inside its exception clause. A rule that carves cases out of section X does not implement section X. That link is a table defect of a general class.

**Proposed general safeguard: SG1.** It qualifies rather than excludes, and contains nothing specific to a question.

| Part | What it does |
| --- | --- |
| SG1a, table hygiene | Link a rule to section X only if X is named outside exception or proviso clauses ("except", "unless", "other than", "provided that", "save as"). Re-audit the table. |
| SG1b, exception cross-reference note | When an appended rule's exception or proviso names an Army Act section not shown in the reply, add an applicability note: "Appended because section N is shown. Its exception refers to section M, which is not shown; read them together before relying on it." |
| SG1c, presentation | Show lane and append material under a separate "Further provisions" heading (owner item 4). Measured separately. |

**Gate.**
- dev identity of the base list;
- SG1a re-audit on a seeded 50 at ≥98%;
- note correctness on every note;
- K/Q false qualifications 0;
- dev tail judgement with no new misleading;
- then a fresh sealed set.

The 197A item itself stays as recorded and is not re-judged.

**Stated limit.** SG1 flags the dependency, but it cannot supply s.70. That absence is a reach gap, and it is part of the investigation into the 30 unretrieved issues.

## Owner confirmation and the refined safeguard (23 December, later)

The owner confirmed PD-IL3-01 directly for development, with the failed verdict preserved. The owner directed that the 197A safeguards distinguish **operative references, exceptions, provisos and incidental references**, and asked for an investigation into retrieving, alongside, a provision that an exception refers to, where the corpus holds it.

**Reference typology RT1** (Fable; for Opus's extractor over the AA, AR and AFT body text):

| Class | Cue in the referring unit's own text | Meaning |
| --- | --- | --- |
| operative | "for the purposes of / under / referred to in / in accordance with section N" | the unit works within or carries out section N |
| exception | "except (in cases falling under / as provided in) … section N", "other than … section N", "save …" | the unit carves section N's cases out |
| proviso | "Provided (further) that … section N" | a qualification inside the unit names section N |
| limitation | "subject to (the provisions of) section N", "notwithstanding … section N" | section N limits or overrides the unit |
| incidental | any other mention (a definition reference, "see", a list) | no applicability effect |

- The owner's four classes are operative, exception, proviso and incidental. "Limitation" is split out of "incidental" because "subject to section N" governs applicability. AA s.69, "subject to the provisions of section 70", is the general form of the 197A gap.
- **Rough size** (Fable regex probe, not an audited figure). Of 124 section references in the AA text and 97 in the AR text, about 130 are operative. Only about 7 are exception, proviso or limitation references. Retrieving these alongside would therefore add little reading burden.

**Proposed experiment XR1: limit carry-alongside.** It is part of the safeguard work, not one of the two new approaches.
- **What it does:** when a shown or appended unit has an exception, proviso or limitation reference to a held AA, AR or AFT unit that is not shown, append that unit with a note: "Shown because section N's exception or limit refers to it."
- **Placement:** append, after all other lanes. Original searches are untouched.
- **Gate:**
  - an RT1 table audit on a seeded 50 at ≥98%;
  - base identity;
  - the BURDEN v1 measures;
  - the judged tail, with misleading and irrelevant;
  - then fresh set W.

### RT1 audit (Fable self-audit, 23 December): PASS for exception, proviso and limitation; FAIL as an operative/incidental classifier

**Extractor:** rt1_extract.py 338dc870 → rt1_edges.jsonl d0c7447c. It found 425 edges:

| Class | Edges |
| --- | --- |
| Incidental | 286 |
| Operative | 123 |
| Exception | 7 |
| Limitation | 7 |
| Proviso | 2 |

**Sample:** RT1_AUDIT_SAMPLE_50 (seed 20261223). It holds all 16 exception, proviso and limitation edges and 34 random others, each read against its cue in the referrer's own text.

**Exception, proviso and limitation: 16/16 correct.** These include:
- r.197A → s.69 (exception);
- AA s.69 → s.70 (limitation);
- r.22 → r.180 and r.22 → s.120 (proviso);
- AFT s.30 → s.19 (exception) and s.30 → s.31 (limitation);
- s.9 → s.3 ("notwithstanding");
- r.147A → r.147.

These are the classes SG1b and XR1 use, so **SG1b and XR1 may proceed.**

**Operative versus incidental: not reliable.**
- **Clear misses of the operative "under" cue:** s.91 → s.89, and r.166 → s.168 and → s.169 ("under the provision of section").
- **"Manner", "as provided", "as required" and "complying with" references,** which are classed incidental but carry real procedural dependence. Examples: r.68 → r.62 and r.64; s.79 → s.85; r.154 and r.44 → s.130; r.136 → r.34; rr.42 and 43 → rr.41 and 42.
- **Consequence:** the strict operative-only IL table (**XRs**, 73 → 54 links) must **not** proceed; it already drops genuine links such as r.17 → s.20. The **wide SG1a table** (it drops only the exception or proviso citations r.197A → s.69 and r.22 → s.120) is acceptable.
- **If an operative-only use is wanted later,** the operative cues must be widened ("under the provision of", "in the manner laid down in", "as provided by", "as required by", "after complying with") and re-audited.

### Safeguard arms on dev against C5 (CAND-3 + IL3), 23 December

Opus's runs under PREREG_XR. Reach is by DEV-REACH v1.1. Judging was blind and AI-performed (not legal review).

| Arm | What it does | Reach @all (C5 = 50) | Losses @6/@10 | Judged |
| --- | --- | --- | --- | --- |
| XRa | SG1a: drops the exception-only and proviso-only IL links (r.197A → s.69, r.22 → s.120) | 50 (0) | none | not needed: no new material |
| XRb | XRa plus the SG1b exception note | 50 (0) | none | 5 noted passages, with and without the note: misleading 0 with, 1 without; false qualification 0; preferred 2, same 3 |
| XRc | XRb plus XR1, carrying alongside the provision an exception, proviso or limit names | 53 (+3); keyed +4 | none | 21 cases, 215 items: gains 5, losses 1; **misleading 3 against 2**; irrelevant 143/178 against 123/152 (both about 80%) |

- **XRb's notes.** All five are r.197A's exception naming s.69. Fable checked that s.69 is not shown in any of the five replies. The one case misleading without the note is a death case, the situation the exception covers.
- **Verdicts.**
  - **XRa and XRb pass on dev.** Together they are the 197A safeguard: hygiene plus note. They are proposed to accompany IL3 wherever it is used.
  - **XRc is a narrow fail on misleading** (3 against 2).
- **Why XRc's extra flag arose.** On C07, XR1 carried s.69 alongside because r.197A's exception names it. But s.69 is itself "subject to the provisions of section 70", and s.70 was not carried. The judge found s.69 alone suggests a court-martial may try the case. Carrying a provision without its own limiting provision recreates the 197A gap one step along.
- **General fix proposed (XRc2, a new registration).**
  - When a carried provision has its own limitation, exception or proviso edge to a held provision that is not shown, carry that too (one further step, within the same cap), or else do not carry it.
  - Exclude carry items whose provision is already shown (the 21 duplicates).
  - No question-specific rule is involved.

### XRc2 on dev, 23 December: PASS

XRc2 is XRc with the general correction: a carried provision brings its own limitation, exception or proviso target (one further step, same cap) or is not carried, and items whose provision is already shown are excluded.

- Against C5: prefix identical; fires 25/104; 36 items added; median 690 added characters where it fires; 1 duplicate.
- Reach @all 50 → 52, keyed 54 → 56, no losses.
- Blind judgement (12 cases, 124 items): +4 gained, 0 lost; misleading 2 against 2.
- s.69 is carried four times, each time followed by s.70 (Opus's mechanical check).

The 197A safeguard on dev is therefore XRa + XRb + XRc2. It still needs a fresh sealed check before adoption.
