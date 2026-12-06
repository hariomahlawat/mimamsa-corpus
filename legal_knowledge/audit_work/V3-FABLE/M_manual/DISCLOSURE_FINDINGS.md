# Manual material in Git: examination and findings

**Date:** 7 December 2026. **Owner decision 3:** move manual-only candidate statements and substantive manual-derived paraphrases to the authorised private store; keep sanitised topic labels, locators, hashes and states in Git; examine committed material for unintended disclosure; report without rewriting history.

**Nothing in Git history was rewritten, removed or force-pushed.** Corrections are new commits. Material committed earlier remains readable in history; whether to do anything about that is the owner's decision (section 6).

## 1. What was examined, and how

| Method | What it can show | What it cannot show |
| --- | --- | --- |
| **Verbatim scan** (`knowledge_lib/disclosure_audit.py`): every text file in commit `e9c5777f` (3,028 files scanned) for runs of nine or more consecutive words that occur in the private manual text and do not occur in held public law text | Carry-over of manual wording, anywhere in the repository | Paraphrase. Also over-counts: the public side holds only the Army Act sections and the Army Rules, so headings of sections, titles of other Acts, the Constitution, appendix forms and judgment passages that the manual also prints are counted as "manual" |
| **Provenance review** of the research folder: which files hold statements written from manual passages | Paraphrase and derived readings | Files written by other agents (not reviewed for provenance) |

The scan output (`DISCLOSURE_AUDIT.json`) holds paths, counts and hashes only.

## 2. Findings in the research folder (`V3-FABLE/`)

Eighteen files had runs (1,278 words in total). Each run was read privately and classified.

| Class | Files | Finding |
| --- | --- | --- |
| Titles of Acts and Rules; headings of Army Act sections; one clause of the Constitution | `A1_coverage/` register and baseline files, `B_pilot/` answer and span files, `retrieval/llm_term_expansions.json`, `retrieval/legal_glossary.json`, `retrieval/dev_questions_set2.json` | **Not manual material.** Public legal text that the manual also prints. The files in `retrieval/` named here were written blind, without access to the manual |
| A sentence of a printed order under rule 27, quoted from the held India Code document | `pilot_arrest_custody/candidates.json`, `custody_timeline.py` | **Not manual material.** Public text; now labelled as an order, not rule text |
| First words of manual paragraphs used as locator labels, each within the standing 60-character limit | `MANUAL_DEMONSTRATIONS.md`, `MANUAL_DEMONSTRATIONS.json` | **Within the standing rule, but weaker than intended.** Seven label instances were the opening words of a paragraph, not a printed heading (ten to fourteen words each). **Corrected in this commit:** the builder now prints a printed side-heading only, and "(no printed side-heading)" otherwise. Four printed headings of ten words remain, as the standing rule allows |
| Short manual-derived statements and reviewer explanations | `pilot_arrest_custody/candidates.json` (revision 2), `INDEPENDENT_REVIEW.json`, `apply_review.py`, `PILOT_ARREST_CUSTODY.md` as committed at `e9c5777f` | **Substantive manual-derived paraphrase, committed in good faith under the earlier short-reading practice.** No long verbatim passage; the scan found 9 to 14 word runs in the first three, none in the report. This is the material decision 3 is about. Action taken: section 3 |

No complete or extended passage of manual text was found in the research folder.

## 3. What was moved

| Item | Before | Now in Git | Private store |
| --- | --- | --- | --- |
| Custody candidates | 55 full statements | 28 statements that restate quoted public law; 27 as topic label, modality, basis, verdict, locators, statement hash | Full file, revision 3 |
| Review items (open questions) | Full wording | Id, state, hash, candidates affected | Wording |
| Independent review | Explanations and proposed wording | Ids, severities, hashes | Full file |
| Script that applied the review | Contained replacement wording | Removed | Kept |
| Pilot report | Described manual readings in prose | Rewritten: law quotes and neutral topic labels only | Earlier text |
| Hearing-of-charge and summary court-martial pilots | (new) | Sanitised from the start | Full files, extracts, reviews, seeded-error key |

The rule is mechanical (`knowledge_lib/sanitise_candidates.py`): a statement is public only if its basis is a public-law basis **and** its verdict is a confirmed verdict; otherwise only its hash is committed. Check W in the verifier rejects any statement carrying nine consecutive words of manual-only wording, in either store.

## 4. Other folders: scan result only

The scan covers the whole repository, including folders written by engineering and earlier audit agents. Research did not modify them and did not review their provenance.

| Folder (under `legal_knowledge/audit_work/` unless shown) | Files with runs |
| --- | --- |
| PILOT-01 | 36 |
| C12-CONSOLIDATION | 30 |
| C8-EVIDENCE | 23 |
| C9-LEGAL-EVIDENCE | 18 |
| C13-A6-FORMS | 14 |
| CALIBRATION-02, C10-RECONCILIATION | 13 each |
| WS-C-MML | 12 |
| C8-SOURCES | 11 |
| `app/b1/evidence` | 10 |
| about forty further folders | 1 to 9 each |

Largest by words in runs: C12-CONSOLIDATION (about 34,500) and C13-A6-FORMS (about 31,600).

**These counts are an upper bound and are not findings of disclosure.** Appendix forms of the Army Rules, rule text reproduced in registers, judgment extracts and other Acts all count as "manual" in this scan because the comparison set is narrow. A register of statutory forms will score high for that reason alone. The numbers say where to look. Deciding what is manual commentary needs the scan re-run with the wider public set (appendices, other Acts, held judgments), then a provenance review by the folder's owner.

## 5. What this examination does not establish

- It does not establish that paraphrases elsewhere in the repository are free of manual-derived content.
- It does not decide whether any of the material is restricted. Access marking of the manuals is still an open owner decision (`ACCESS_MARKING_EVIDENCE.md`); all eight originals remain `UNVERIFIED_MANUAL` / `USER_SUPPLIED`.
- A nine-word threshold misses shorter borrowed phrases and catches common legal phrases. It is a screening tool.

## 6. Decisions for the owner

1. **History.** Revision 2 of the custody candidates and review remain in commits up to `e9c5777f`. Options: leave (the repository is private); or rewrite history, which is destructive and needs explicit approval. Research recommends leaving it and recording this report as the disclosure note.
2. **Demonstration labels.** Corrected going forward (section 2). The earlier labels remain in history, as in item 1.
3. **Other folders.** Ask engineering to re-run the scan with the wider public set and to review the top folders by provenance. Research has not touched them.
4. **India Code notes on the Army Rules (decision 2).** They may be indexed and displayed separately once provenance and permitted reuse are verified. Research position: the parser now separates rule text from the notes and printed orders (`knowledge_lib/rule_text.py`, `editorial_tail`), which is the technical precondition. Still to verify by engineering before display: the publication's own statement of source and edition for the annotations; the reuse terms of the India Code site for annotated material as distinct from bare statutory text; and that every displayed note is labelled as commentary printed in that publication, never as rule text and never as independent confirmation of the manual (the two share an origin).
