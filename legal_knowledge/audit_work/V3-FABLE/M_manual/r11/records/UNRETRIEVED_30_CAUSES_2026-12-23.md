# The 30 unretrieved dev issues on CAND-3: cause classification (owner item 5)

Fable, 23 December 2026. Self-audit on the SEEN dev set. Preliminary: no remedy is selected yet.

## Method

- **Scope:** the 30 items are the stage-6 items of stage_diag2. No keyed AA, AR or AFT provision of the issue appears in any of the case's agent queries: not at k=8, not as lane-ranked, not in a k=20 call.
- **Mechanical features** (reach/unretrieved_feat.py):
  - whether the unit appears in any statute-lane list across all 403 dev queries;
  - heading-word overlap with the case's queries;
  - whether a shown unit cross-refers to the keyed one.
- **Then** each item was read and given one primary cause.

## Finding common to all items: query formulation

On CAND-3, **all 403 of 403 agent queries are verbatim fragments of the question text**: the whole text plus up to four sentences. The retriever never issues a query phrased in legal terms ("period of limitation", "deductions from pay", "review of summary award"). The primary causes below apply on top of this.

## Primary cause per item

| Cause | Items | Which |
| --- | --- | --- |
| **Absent legal relationship.** The issue arises by legal implication from the facts, and the facts never describe it. | 18 | C02-I4 s.20; C04-I4 r.22; C08-I4 s.122; C08-I5 s.91; C11-I4 AFT ss.2,22; C12-I2 AFT ss.1,22; C13-I4 rr.129,201; C17-I4 s.169A; C19-I4 s.56; C23-I3 s.122; C23-I5 s.27/AFT; C33-I4 AFT ss.22,3; C34-I6 AFT s.2; C35-I2 r.180; C35-I4 s.91; C35-I5 r.182; C39-I4 s.149; C40-I4 s.55 |
| **Vocabulary mismatch.** The facts describe the matter in everyday words. | 8 | C02-I3 ss.40,41 ("refused" for disobeys); C04-I1 s.40 ("punched/slapped" for criminal force); C07-I2 ss.3,9 ("counter-insurgency deployment" for active service); C11-I2 ss.87,88 ("red ink entry" for a summary award under review); C16-I1 s.153/r.71 ("subject to confirmation"); C22-I3 r.18 ("with effect from"); C31-I3 s.39/r.22 (leave dates for overstaying); C38-I1 ss.3,9 ("missing at a high-altitude post") |
| **Indexing deficiency (suspected).** The query words overlap the heading, but the unit is never ranked anywhere, or its heading text is corrupted. | 3 | C26-I2 r.17 (body begins with a garbled amendment line); C28-I1 s.25 and C28-I4 r.205 ("authorised deductions" is in the queries, yet neither unit is lane-ranked in any of the 403 queries) |
| **Missing source material.** | 1 | C10-I3 r.172: the rule is omitted, and its former text is not held |

- **Units never lane-ranked in any dev query:** s.9, s.25, s.153, r.172, r.205, AFT s.1 and s.2. Apart from r.172, these need an exact check against the provision index. Requested from Opus. Until that check, the indexing class is a suspicion, not a finding.
- **Absent relationships, typical patterns:**
  - an offence or delay brings in limitation (s.122, AFT s.22);
  - absence or hospital brings in pay deductions (s.91);
  - an award or order brings in review and remedy (ss.87/88, s.27, r.201, AFT ss.2/3);
  - an inquiry brings in its safeguards (rr.180, 182);
  - a sentence brings in custody set-off (s.169A).

  These are general consequence relations, not phrases specific to a question.

## Implications (proposed directions, not adopted)

1. **Relations (18 items).** A general consequence-relation lane, of the same kind as RL2b and IL3. A shown unit or fact class brings its legally linked units, taken from a table audited against the source: limitation, deductions, review, remedy, safeguards. It is tested on dev, then on a fresh sealed set.
2. **Vocabulary (8 items).** Extend the MIML plain-language-to-statute bridge for general everyday terms (refuse, punch or slap, overstay, effective date). It must be built from source definitions and general usage, never from these items' words. It is evaluated only on unseen sets.
3. **Indexing (3 or more).** Opus checks the never-ranked units in the provision index and fixes any general defect, such as corrupted headings or missing units.
4. **Missing source.** r.172's former text could be acquired from a historical edition, but only as a superseded and qualified historical source.

**Do not tune to these 30 items.** Any remedy is judged on unseen sets.

## Update (23 December, later): indexing suspicion not confirmed. Reclassified as query formulation.

**Opus's exact index check (C4 server, /api/provision):** all seven units are present with correct headings and none is omitted. The seven are s.9, s.25, s.153, r.205, r.17, AFT s.1 and AFT s.2.

| Unit | In the k=20 retrieval for its own cases | Why it fell short |
| --- | --- | --- |
| s.25, r.205 | 0 of 403 queries | Their stems do match the C28 queries. But the queries are 829- and 866-character narratives, and the lane head goes to units matching more of the narrative's words (s.90, s.91, para 533). |
| s.153 | 0 of 403 queries | Not checked further |
| r.17 | 26 queries | My packet's garbled body text was my own extraction, not the index |

- s.25 and r.205 therefore fail through **lexical dilution by the verbatim-narrative queries**.

**Revised primary causes:** absent legal relationship 18; vocabulary 8; **query formulation (dilution) 3**; missing source 1; **indexing 0**.
