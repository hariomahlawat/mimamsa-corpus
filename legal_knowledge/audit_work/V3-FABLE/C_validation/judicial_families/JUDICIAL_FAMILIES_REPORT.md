# Judicial families: proposition-level treatment relationships

**Date:** 7 December 2026. **Status:** research candidates. `legal_validation: NONE` on every record. No Legal Reviewer is appointed, so nothing here is a validated proposition or a validated relationship between decisions.

## 1. What was built

Six judgment families that a unit commander meets most often were read from held judgment text. Two readers (Opus) extracted, for each family, what each court itself held, and how later decisions treat earlier ones. A program then checked that every quoted passage is on the stated line of the stated held text. A third reader of a different model (Sonnet, with read-only tools) re-read all 72 treatment edges adversarially.

| Family | Subject | Propositions | Judgments | Edges kept | Edges withdrawn |
| --- | --- | --- | --- | --- | --- |
| F03 | Judicial review of court-martial; reasons | 24 | 11 | 9 | 4 |
| F04 | Criminal court or court-martial (ss.69, 70, 125, 126) | 25 | 13 | 11 | 6 |
| F05 | Limitation for trial (ss.122, 123) | 25 | 10 | 7 | 2 |
| F06 | Summary court-martial | 25 | 12 | 9 | 3 |
| F11 | Courts of inquiry (rules 177 to 184) | 23 | 10 | 4 | 1 |
| F12 | Administrative termination and discharge | 25 | 15 | 14 | 2 |
| Total | | 147 | | 54 | 18 |

Four of the ten planned families are not started (they depend on judgments or instruments not held).

## 2. Result of the adversarial examination

| Decision | Edges | What was done |
| --- | --- | --- |
| Supported from the text | 50 | kept, with the examiner's note |
| Holding label doubtful | 2 | kept, flagged for legal review |
| Wrong type, a valid type fits | 2 | kept with the examiner's type; the extractor's type retained beside it; flagged |
| Wrong type, only a citation or a misreading | 7 | withdrawn |
| Not supported | 7 | withdrawn |
| Passage is not the court's own words | 3 | withdrawn |
| Different statute or force | 1 | withdrawn |

So 22 of 72 edges (31%) did not survive as extracted, although every one of them had passed the program's quote check. A passing quote check shows only that the words are there. It does not show that the later court did what the edge says.

Support by edge type as extracted (supported / total): follows 25/30; applies 4/6; explains 4/11; qualifies 2/3; distinguishes 6/9; disapproves 4/4; overrules 1/1; limited to facts 3/3; contrary view, earlier case not noticed 1/5. The two weakest types are the ones that need most legal judgment. "Not noticed" edges were mostly a discovery match between two cases that are not in fact opposed.

Withdrawn edges stay in each family file under `withdrawn_after_examination`, with the reason. Nothing was deleted.

## 3. Points for the Legal Reviewer

Stated as what the held texts show. None is a conclusion of law.

1. **High Court writ against Tribunal orders.** The three-judge decision of 2023 says in terms that the two-judge decision of 2015 does not lay down the correct law. The 2023 decision keeps a caveat for matters of self-discipline. This is the only overruling edge and it is supported.
2. **Start of limitation under s.122.** A 2025 Punjab and Haryana decision treats the date a report was submitted as the settled starting point. The examiner found that it misreads the 2010 Supreme Court decision it cites, and quotes counsel's submissions in the 2012 decision as that court's holding. Its proposition is held back.
3. **When the s.125 choice is made.** A line of later decisions describes the 1968 Constitution Bench decision as allowing the choice only after the charge-sheet. The 1968 text upheld a decision taken during investigation. A 2024 High Court single judge calls the 1968 decision distinguishable without reasons, in an Air Force Act case.
4. **Administrative action after limitation has run.** The 2001 larger-bench decision calls the 1996 decision too broad and confines it to its facts. It does not use the word "overruled". Its own list of situations is described by the court as illustrative, so propositions drawn from that list are doubtful as holdings.
5. **Reasons for holding a summary court-martial.** A review order of 16 February 2017 makes the requirement to record reasons apply from 5 July 2016 only. The review order is not held; it is known through a 2019 decision. Two decisions call the 2016 bench a three-judge bench; its header lists two judges.
6. **Finality of a summary court-martial finding.** A 2020 decision requires confirmation under s.164 before the finding is final; a 2015 decision says s.161(1) needs none. The 2020 decision does not notice the 2015 one. The 2015 passage opens as an added remark, so it may be obiter. Conflict recorded, not resolved.
7. **Discharge procedure.** The 2015 Supreme Court decision on the 1988 Army Headquarters procedure is opposed to a 2011 Delhi decision it does not cite. The 1988 letter itself is not held.
8. **Other forces.** Several edges rest on Air Force Act, Navy Act or Sashastra Seema Bal cases. One was withdrawn for that reason; the others are kept only where the court itself explained the extension.

## 4. Missing sources

Each family file lists them (37 entries in all). The ones that block most: Ram Sarup (1964); Kukrety (1985); Sodhi (1991); Inder Jit Kumar (1997); Santra (2009); Dinesh Prasad (2012); Jasbir Singh (2022); the 2017 review order in Vishav Priya Singh; the Army Act text before Act 37 of 1992; the Army Headquarters letter of 28 December 1988. Until held, their holdings appear only as what a held judgment says about them.

## 5. Limits

- Extractors and examiner are AI readers from one vendor. Their agreement is not legal correctness.
- The examiner read the earlier case from its own text for 14 cases; for the rest it relied on the later court's account.
- Propositions were not themselves examined one by one. The examiner flagged five whose wording overstates the court (F03-P18, F03-P21, F05-P19, F05-P24, F12-P18); these need review before any use.
- Acquired report scans carry a reporter's headnote. Quotes from before the judgment marker are rejected by the checker, but only where the marker can be found.

## 6. Files

- `F03.json` … `F12.json`: propositions, kept edges with `ai_examination`, withdrawn edges, amendments, missing sources, unresolved questions.
- `TREATMENT_VERIFICATION.json`: program checks. `TREATMENT_EXAMINATION_SUMMARY.json`: examiner decisions by family.
- Tools: `../verify_treatments.py`, `../apply_treatment_examination.py`.

## 7. Cost

| Step | Tokens | Wall time |
| --- | --- | --- |
| Reader 1 (three families) | 173,408 | 26 min |
| Reader 2 (three families) | 202,192 | 24 min |
| Examiner (72 edges) | 257,144 | 9 min |

About 4,300 tokens per proposition extracted and 3,600 per edge examined.
