# Research edition: acceptance criteria (DRAFT)

**Status:** draft for the owner, 7 December 2026, written on the owner's direction that no dedicated human legal reviewer is available. Not approved. Thresholds marked *proposed* are for the owner to set.

## 0. What these criteria are, and what they are not

A **research edition** is a build of the application whose every legal output is presented as a research candidate, with its evidence and its uncertainty state, to users who are told that nothing in it is legal advice or legally validated.

These criteria **do not satisfy, and do not replace, the formal operational legal-authority gates.** Those gates are unchanged:

- Legal Reviewer appointment, and approval artefacts at the tier the output class requires (roadmap K6, G6, R4, AG4, D4; owner decision 5);
- the operational-use gate, which fails closed until those exist;
- formal JAG status only with its approval artefact;
- AUTH-LEDGER approval boundaries. **AUTH-LEDGER stays at v0.** Nothing here creates, promotes or binds an AUTH-LEDGER entry.

Through these criteria **nothing becomes MUST, authoritative or legally validated.** Passing them means only that the research edition shows research candidates honestly: the evidence is where it is said to be, the uncertainty is stated, and known failure rates have been measured. It does not mean any statement is right, complete or current. Admin publication remains distinct from source authentication and legal validation, as before.

If any criterion below conflicts with an existing gate, the existing gate governs.

## 1. Deterministic verification (every item must pass; any failure blocks the edition)

| # | Criterion | Tool (this branch) | Pass |
| --- | --- | --- | --- |
| D1 | Every candidate manifest conforms to schema 2.1, `legal_validation` is `NONE`, no retired survivor, no private statement in a public file | `evstate/ports/check_manifests.py` | zero violations |
| D2 | Every active candidate's evidence is at the exact unit it names (sub-rule, clause, section, judgment line); editorial notes and printed orders never count as rule text | `evstate/ports/verify_candidates.py` with the held corpus and the private manual units | every active candidate passes |
| D3 | The checker refuses what it should refuse | `tests/test_verifier_port.py` (27 cases) | 27 of 27, not skipped |
| D4 | Every judicial proposition and treatment quote is on its stated line; none in a reporter's headnote | `evstate/ports/verify_treatments.py`, `evstate/ports/headnote_scan.py` | zero failures; zero flagged quotes |
| D5 | Every stored quote anywhere in the edition is machine-verified against held text, exact or whitespace-normalised, at its stated location | `evstate/quote_verifier.py` | zero failures; an empty run is a failure |
| D6 | Modality rules: MUST / MUST_NOT only on statute or rule, with a verified quote containing a word of obligation (and of prohibition for MUST_NOT), as `modality_rules.json` states; never from a judgment, manual, advice, custom or direction | D2 (check D), plus admission in `evstate/candidates.py` | zero violations |
| D7 | Every provision shown has a C2 evidence state; a provision without a held record shows "Not verifiable: record missing", never "no issue" | `evstate/evidence_state.py` | all records validate; the record-missing rule holds for every provision |
| D8 | Ported tools give the same results as the research originals on the same inputs | `tests/test_ports_parity.py`, with `MIMAMSA_HELD_CORPUS` set | identical outputs |
| D9 | No manual wording in Git, logs, fixtures or anything leaving the machine; private statements never enter a shared store | check W in D2; Q18 disclosure check when ported; `research_store` constraints | zero runs of 9 or more words in candidate fields; zero runs of 40 or more words in the repository (Q18) |

A pass in this section proves location and form. It is never reported as accuracy.

## 2. Multi-model adversarial examination (measured before any reliance)

| # | Criterion | Pass (*proposed*) |
| --- | --- | --- |
| A1 | Each procedure set is extracted by at least two independent extractors and merged; disagreements are kept and shown, never settled by majority | merge record present for every set |
| A2 | An independent examiner, of a different model family from the extractors where one is available, reads every candidate and every treatment edge against its sources | examination record covers 100% of active items |
| A3 | **Catch rate is measured with planted errors before the examiner's output is relied on**, per model and prompt, with the seeded-error harness (`score_seeded_review.py`, `seed_omissions.py`): semantic errors planted in candidates, deleted provisions planted as omissions | at least 30 planted semantic errors per set type; catch rate and its 95% interval reported; false-flag rate on clean items reported. *Proposed:* lower interval bound at least 0.80, else the examiner is not relied on and every item goes to the review queue |
| A4 | Omission testing inside and outside the source bundle is reported separately | both reported; an outside-bundle rate of 0 means completeness is unknown, and the edition says so on the set |
| A5 | Agreement between models is never presented as correctness, and a reviewer's silence is never a finding | no label, report or display says otherwise |
| A6 | Unseeded examiner flags are sampled and adjudicated by a person on whether the evidence supports the flag (an evidence check, not a legal decision) | sample of at least 30 per set, result reported |
| A7 | Catch rates are re-measured when the model, prompt or corpus release changes | measurement dated and tied to the release |

Catch rates on planted errors are development measurements. They are never reported as legal accuracy (standing rule 11).

## 3. Independent evaluation (separate from protected evaluation)

| # | Criterion | Pass |
| --- | --- | --- |
| E1 | Development question sets and protected evaluation sets are kept apart; development agents never read protected material | access log shows no read of protected material by development work |
| E2 | Scores on protected material are requested from the evaluation custodian, who runs them; the request and the returned figures are recorded | custodian record present. *Until a custodian is appointed this criterion is unmet and the edition says so* |
| E3 | An independent oracle (questions and expected sources written from the law, not from the system's output) is used for at least one evaluation in addition to the developer sets | oracle provenance recorded |
| E4 | Every reported figure is per set, with an interval, and is not generalised | report form checked |
| E5 | Prohibited-statement and attribution failures (rubric in `A3_reasoning/`) are counted on every evaluated answer | counts reported; *proposed:* zero prohibited-statement failures on the evaluated set |

## 4. Explicit uncertainty shown to the user (every output)

| # | Criterion |
| --- | --- |
| U1 | A persistent banner: research edition; not legal advice; not legally validated; check with a competent legal adviser before acting |
| U2 | Each provision shows its C2 display state and qualifiers (omitted, blocked, qualified, **not verifiable: record missing**, unverified) |
| U3 | Each candidate shows its basis label from `modality_rules.json` (for example "The manual's reading", "Service practice (source not held)") and its state; only `AI_REVIEWED_NO_OPEN_FINDING` and `AI_REVIEWED_CORRECTED` candidates appear, each labelled "Research candidate, not legally validated" |
| U4 | Queued (`HUMAN_REVIEW_QUEUE`), retired and unconsolidated candidates never appear (enforced by `research_store.research_edition_feed`) |
| U5 | Treatment export held from commissioning (V3A-04): an edge may appear only when bound to a verified release, its source bytes, the verbatim quote at its locator, source and target identities and the final examiner decision SUPPORTED, with its qualifications and linked contrary edges. Treatment edges appear as "research reading", with the examiner's decision; withdrawn edges never appear; **no edge is shown as overruled or disapproved** (legal approval gate closed) |
| U6 | Every set carries its "not located" and "missing source" lists; a missing record is never shown as "no issue"; an empty search result is shown as "none found by this search", never as "no authority exists" |
| U7 | No answer is produced where the deterministic no-answer rule applies; a model is never the safeguard for declining |
| U8 | Dates matter: each item states the text version it rests on where known, and "version unresolved" where not |

## 5. Release conditions

- A dated, checksummed snapshot of every input (manifests, families, corpus release, rules file version, model and prompt versions).
- All D-criteria results, A-criteria measurements and E-criteria figures attached to the snapshot, with failures listed rather than summarised.
- A change list against the previous research edition.
- Re-run on every corpus or model change.

## 6. Status against these criteria today (7 December 2026)

| Area | Status |
| --- | --- |
| D1 | Met on the ten research manifests (port and original identical, zero violations) |
| D2, D3, D4, D8 (real text) | **Not run on this branch**: the held corpus and private units are not available here. Ready to run where they are |
| D5, D7 | Tools built and tested on synthetic and committed inputs; real-text run pending |
| D6 | Enforced by the ported checker; the K1 admission interface enforces the MUST-basis rule but not yet the obligation-word rule (REVIEW.md, risk 3) |
| D9 | Check W needs the private units; Q18 not ported |
| A1 to A7 | Research has measured planted-error catch rates on two stages (R2.4, R3.3); not yet per model and prompt for an edition; A6 not done |
| E1 to E5 | E2 unmet: no custodian appointed |
| U1 to U8 | Store-level enforcement of U3, U4 and U5 exists in `research_store.py`; no user interface built |

The research edition is therefore **not ready**, and these criteria, even when met, do not authorise operational use.
