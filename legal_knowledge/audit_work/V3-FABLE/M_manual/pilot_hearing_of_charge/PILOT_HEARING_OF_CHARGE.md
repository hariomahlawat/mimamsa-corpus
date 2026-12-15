# Manual-anchored knowledge pilot: hearing of charge and summary of evidence

**Status:** research pilot, second stage (owner decision 1). 112 knowledge candidates. None is legally reviewed, none is authoritative, none may be shown as guidance. AUTH-LEDGER stays at v0. This Git copy carries statements only where they restate quoted public law (61); the other 51 appear as topic label, basis, verdict, locators and hashes, with wording in the authorised private store. Passing the deterministic checks is not legal validation.

**Why this stage.** Every disciplinary case of a person below officer rank passes through it. Rules 22 to 24 are short, the manual's treatment is long, and the courts have said a good deal about them.

## 1. Method, as run

| Step | Who | Result |
| --- | --- | --- |
| Source bundle: manual passages (private), held rules 22 to 25 cut at exact sub-rule boundaries, India Code editorial notes kept separate, held Act sections | program | 15 provisions |
| Independent extraction A | AI extractor, no sight of B | 93 candidates; 86 passed the checker |
| Independent extraction B | AI extractor, no sight of A | 95 candidates; 89 passed |
| Pairing and merge | program | 69 pairs; 24 only in A; 26 only in B; **112 merged**; 7 held back |
| Deterministic checks | program | 112 of 112 pass |
| Seeded-error experiment with two blind reviewers | seeder agent, two reviewer agents, program scoring | `SEEDED_ERROR_EXPERIMENT.md` |
| Review flags on the 82 unseeded candidates | from the same two reviews | 30 flagged; 52 drew no flag |
| Clean review of the 30 candidates used for seeding | a third reviewer, with an added step to tick every condition and proviso against the statement | 19 flagged (23 findings: 2 high, 12 medium, 9 low); 11 drew no flag |
| Corrections | none applied automatically | flags and disagreements are open items |

## 2. Agreement between the two extractors

| Measure | Value |
| --- | --- |
| Share of A's candidates also found by B | 74% |
| Share of B's candidates also found by A | 73% |
| Within pairs: same modality / same basis | 94% / 97% |
| Within pairs: same verdict | 70% |
| Within pairs: same kind | 72.5% |
| Merged candidates with an unresolved label disagreement | 20 |
| Provisions cited by A / B / both | 12 / 14 / 11 |
| Judgments cited by A / B / both | 16 / 13 / 12 |
| Rough capture-recapture estimate of distinct statements | about 128, against 112 merged |

As in the summary court-martial pilot: each extractor alone misses about a quarter of what the other finds; they agree on modality and basis and disagree on the verdict in three pairs out of ten. Agreement between extractors is not evidence of legal correctness.

## 3. Candidates by where their force comes from

| Basis | Candidates | | Verdict | Count |
| --- | --- | --- | --- | --- |
| Army Rules, quoted | 38 | | Confirmed by rule text (amendment state unresolved) | 26 |
| Army Act, quoted | 12 | | Confirmed by rule text and judgment | 9 |
| Judgment, quoted | 12 | | Confirmed by statute | 9 |
| Manual's reading of the law | 31 | | Confirmed by judgment | 5 |
| Manual's advice | 16 | | Follows from rule or statute text | 4 |
| Service practice or regulation not held | 2 | | Manual reading consistent with statute, or statute silent | 21 |
| Administrative direction | 1 | | Manual only | 12 |
| | | | Partly confirmed, completeness not checked | 8 |
| | | | **Judicial qualification not found in the manual** | 6 |
| | | | **Law later than the manual** | 3 |
| | | | **Manual wider than the authority it cites** | 3 |
| | | | **Manual differs from the rule or the statute** | 3 |
| | | | **Sources differ on the instrument** | 1 |
| | | | Regulation not held | 2 |

Seventeen held judgment files are quoted: five High Court and twelve Supreme Court, the latter being eleven distinct decisions (one is held twice under different identifiers).

## 4. Substantive observations for a legal adviser

Research observations, not conclusions of law. Wording of the manual side is private; topics and public law are stated here.

1. **A defect in the held text of rule 23(3).** The caution to the accused before his statement reads, in the held India Code text, "You are obliged to say anything unless you wish to do so". The word "not" is absent. A held Supreme Court judgment (2015 INSC 491) reproduces the sub-rule with "not obliged". The held text is very probably defective at this point. Until the source PDF is checked the candidate on the caution cannot be confirmed from held rule text, and no form or checklist may be generated from it. Reported to engineering (roadmap request Q2).
2. **Officers.** Held rule 22(1) applies to every person subject to the Act, and rule 25 is shown as omitted by S.R.O. 17(E) of 6 December 1993. The manual's Part I still describes a separate procedure for officers (verdict: law later than the manual). Supreme Court decisions of 1982 and 1990 on this point were decided on the earlier text. (HC-007.)
3. **Provisions in the held rule that the manual passages do not carry.** The proviso to rule 22(2), barring dismissal of certain charges without reference to superior authority, and rule 22(4), on framing further charges from the evidence (HC-017, HC-040; verdict: law later than the manual). Also the first proviso to rule 22(1), on dispensing with the hearing after a court of inquiry under rule 180: held High Court decisions apply it, and a 1997 Supreme Court decision quotes an Army Order in a different sense, recorded as sources differing on the instrument (HC-112).
4. **Summary court-martial as the forum.** 2016 INSC 495 treats it as an exception requiring a case for immediate action on the record. Not found in the manual passages. (HC-033; see the summary court-martial pilot.)
5. **Effect of breach of rules 22 to 24.** A 1982 Supreme Court decision calls them mandatory; a 1997 decision confines the consequence to vital and substantial defects. The candidates record both and do not reconcile them. This is an open review item of the first importance for any checklist built on this stage. (HC-051, HC-110, HC-111.)
6. **Whose decision it is after the hearing.** A held Delhi High Court decision (2008) holds that the decision under rule 24(1) is the commanding officer's own, with consequences where he finds no case. Not found in the manual passages. (HC-049.)
7. **Limitation.** The held section 122 states a starting point and exceptions that differ from the manual's account (verdict: manual differs from the statute), and 2012 INSC 91 addresses time taken at this stage. (HC-021, HC-022.)
8. **Two points where the manual's account differs from held rule 23:** the scope of the accused's cross-examination under rule 23(2), and witnesses not heard by the commanding officer under rule 23(1). (HC-061, HC-100.)
9. **Earlier dismissal of the charge as a bar to trial:** the manual's statement is wider than section 121, which it cites; a 1990 Supreme Court decision is quoted. (HC-018, HC-093. These two are a duplicate pair the merge did not catch.)

## 5. What the method showed

| Observation | Evidence |
| --- | --- |
| The extractors themselves surfaced a defect in a held source | Section 4, point 1. One extractor noticed the missing "not" by comparing the held rule with a held judgment that reproduces it |
| The checker now stops what it stopped late before | 13 extracted candidates failed (a quote not in the unit, MUST without a word of obligation, manual wording carried over) and were held back before any review |
| "Will" is not treated as "shall" | Rule 23(3) says the accused "will be asked"; candidates labelled MUST on that wording were held back by the modality rule. Whether "will" imports obligation is a legal question, recorded as a review item |
| Review detection rate is now measured | `SEEDED_ERROR_EXPERIMENT.md`: checker 13 of 30 planted errors, one reviewer 27 to 29, two reviewers 30 |
| Duplicates survive the merge | Section 4, point 9 |

## 6. Open items

- **49 candidates carry open AI review flags** (`candidates.json`, field `ai_review_flags`): 64 findings, of which 2 high (HC-015, HC-030: both a condition or scope problem), 20 medium, 42 low. 63 candidates drew no flag, which is not a finding that they are correct.
- The flag rate depends on the reviewer and prompt: the two experiment reviewers flagged 18% and 32% of unseeded candidates; the clean pass, whose prompt added the condition-ticking step, flagged 63% of its 30. None of these is an error rate until a person adjudicates a sample.
- 20 candidates with an unresolved extractor disagreement on a label.
- 7 candidates held back for failing deterministic checks (`EXTRACTOR_AGREEMENT.json`).
- Legal questions recorded as review items: effect of breach (point 5); "will" in rule 23(3); the Explanation to rule 22 ("shall ... may be complied with"); whether an additional summary of evidence has a basis in rules 22 to 24; the caution wording (point 1).
- No held judgment was found on oath or on counsel at this stage. That is a statement about the held corpus, not about the law.

## 7. Limits

- Bundle of fifteen provisions. Rules 26, 34, 36, 41, 53 and 130 were looked at but not extracted; "no held authority" means not found in the bundle and pattern searches of the held corpus.
- Amendment state of the Rules is unresolved; every rule confirmation carries that qualifier.
- Extractors, reviewers and seeder are models of one family.
- Judgments were read from held text; subsequent treatment was not checked.
- Process incident, recorded for completeness: the clean-pass reviewer mistakenly ran another reviewer's leftover script, which rewrote the summary court-martial review file. The rewritten file was compared with the flags already applied from the original (33 findings, identical). Reviewer agents now need separate working folders.
- No legal adviser has seen any of this.

Files: `candidates.json` (sanitised), `VERIFICATION.json`, `EXTRACTOR_AGREEMENT.json`, `SEEDED_ERROR_RESULTS.json`, `SEEDED_ERROR_EXPERIMENT.md`, `BUNDLE_MANIFEST.json`.
