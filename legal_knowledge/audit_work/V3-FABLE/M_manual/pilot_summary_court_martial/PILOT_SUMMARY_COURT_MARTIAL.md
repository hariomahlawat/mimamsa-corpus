# Manual-anchored knowledge pilot: Summary Court-Martial

**Status:** research pilot, third stage. 168 knowledge candidates. None is legally reviewed, none is authoritative, none may be shown as guidance. AUTH-LEDGER stays at v0. This Git copy carries statements only where they restate quoted public law (106); the other 62 appear as topic label, basis, verdict, locators and hashes, with wording in the authorised private store. Passing the deterministic checks is not legal validation.

## 1. Method, as run

| Step | Who | Result |
| --- | --- | --- |
| Source bundle: manual passages (private), held rule text cut at exact sub-rule boundaries, India Code editorial notes kept separate, held Act sections | program (`knowledge_lib/build_stage_bundle.py`) | 44 provisions |
| Independent extraction A | AI extractor, no sight of B | 136 candidates; 123 passed the checker |
| Independent extraction B | AI extractor, no sight of A | 160 candidates; 146 passed |
| Pairing and merge (`knowledge_lib/merge_extracts.py`) | program | 113 pairs; 23 only in A; 47 only in B; **168 merged**; 15 held back for failing checks |
| Deterministic checks S, Q, O, J, M, D, V, W | program | 168 of 168 pass |
| Blind adversarial review of all 168 | third AI agent, not shown extractor notes | 33 findings (1 high, 14 medium, 18 low); 10 omissions |
| Corrections | none applied automatically | every finding is attached to its candidate as an **open AI review flag** |

## 2. What two independent extractors agree on, and what that is worth

| Measure | Value |
| --- | --- |
| Share of A's candidates also found by B | 83% |
| Share of B's candidates also found by A | 71% |
| Within pairs: same modality | 96.5% |
| Within pairs: same basis | 98% |
| Within pairs: same verdict | 82% |
| Within pairs: same kind (duty, power, condition and so on) | 77% |
| Merged candidates carrying an unresolved label disagreement | 20 |
| Provisions cited by A / B / both | 44 / 44 / 42 |
| Judgments cited by A / B / both | 12 / 14 / 10 |
| Rough capture-recapture estimate of distinct statements | about 193, against 168 merged |

Reading: one extractor alone misses between a sixth and a third of what the other finds. Two extractors agree almost always on whether something is a requirement and where its force comes from, and much less often on the verdict. The verdict is the judgment-heavy label, and it is where review effort should go. The estimate of 193 says the merged set is still incomplete; the reviewer's ten omissions point the same way. None of these numbers measures legal correctness.

## 3. Candidates by where their force comes from

| Basis | Candidates |
| --- | --- |
| Army Rules, quoted | 56 |
| Army Act, quoted | 33 |
| Judgment, quoted | 18 |
| Manual's reading of the law | 41 |
| Manual's advice | 16 |
| Service practice or regulation not held | 4 |

| Verdict | Count |
| --- | --- |
| Confirmed by rule text (amendment state unresolved) | 51 |
| Confirmed by statute | 30 |
| Confirmed by judgment, or by rule text and judgment | 16 |
| **Judicial qualification not found in the manual** | 13 |
| Manual reading consistent with statute, or statute silent | 18 |
| Manual only (no held authority, or consistent with a permissive provision) | 17 |
| Partly confirmed, completeness not checked | 6 |
| **Manual wider than the authority it cites** | 4 |
| **Manual differs from the statute or the rule** | 4 |
| **Act and Rules differ** | 2 |
| Regulation not held | 4 |
| Law later than the manual; follows from statute text | 3 |

Fifteen held judgments are quoted, twelve from the Supreme Court.

## 4. Substantive observations for a legal adviser

Research observations, not conclusions of law. Each is carried by named candidates and, where unresolved, an open review item.

1. **The Supreme Court treats the Summary Court-Martial as an exception, not the ordinary forum.** Held decisions 2016 INSC 495 and 2019 INSC 729 require a case for immediate action to appear from the record. The manual passages for this stage do not carry that qualification (verdict: judicial qualification not in the manual; thirteen candidates).
2. **Which commanding officer may hold the trial.** The same 2016 decision addresses trial by the commanding officer of a unit to which the accused is attached. The reviewer flags one candidate (SC-132) where the quoted passage is a fact-dependent remark recorded as a holding. The point is open.
3. **The Act and the Rules state the reference requirement differently.** Section 120(2) and the proviso to rule 22(3) do not read identically on when a commanding officer may try certain offences without reference to superior authority. The reviewer's one high-severity finding (SC-021, with SC-020, SC-031, SC-129) is that candidates read the Act alone and miss that the Rule requires both conditions together. This is an Act-against-Rule difference that needs a legal adviser.
4. **Bias and the officer holding the trial.** 1987 INSC 285 (Ranjit Thakur) is quoted on section 130 and on proportionality of sentence. The corpus holds two byte-identical files of this judgment under different identifiers, a duplicate for engineering.
5. **Plea of guilty.** The held text of rule 115 has a sub-rule (2A) on ascertaining that the accused understands the charge and the effect of the plea; held High Court decisions (Jammu and Kashmir, 2020; Delhi, 2008) apply it, and one of them is recorded as a judicial qualification not found in the manual. The reviewer lists rule 115(1), (2) and (3) among provisions with propositions no candidate covers, partly because the bundle did not expose those sub-rules as addressable units.
6. **Friend of the accused.** A held Supreme Court decision (2018 INSC 1182) is quoted on rule 129, in one candidate as confirmation and in another as a qualification not found in the manual.
7. **Review after trial.** A held Supreme Court decision (2015 INSC 2) is quoted on section 162. Candidates on sections 161, 162 and 164 were flagged: one records the statute as silent on the approving officer's power although sections 162 and 179 give express powers (SC-106); one treats the petition route as unstated although held rule 201 names the officer (SC-168); one records an inference from a General Court-Martial case as a holding on Summary Court-Martial review (SC-166).
8. **Held rules outside the bundle answered questions the bundle left open.** The reviewer used rules 34, 146(2), 149, 188, 201, 202 and 203 from the held text to show that four candidates marked "manual only" or "no held authority" have a held source. "No held authority found" in this pilot means "not found in the bundle", and the bundle was too narrow.

## 5. What the review showed about the method

| Observation | Evidence |
| --- | --- |
| The checker and the reviewer find different things | All 168 passed the checker. The reviewer's findings are of kinds the checker cannot see: law elsewhere that qualifies the statement (6), a passage that is not a holding (8), the wrong verdict (6), a better unit (4) |
| No actor, number or polarity error was reported | The reviewer raised none on 168 candidates. The seeded-error experiment on the hearing-of-charge set measures how far that silence can be trusted |
| Bundle scope drives "no authority" verdicts | Section 4, point 8 |
| Duplicates survive the merge | The reviewer lists about 18 overlapping groups, some with inconsistent verdicts for one passage. Pairing by word overlap misses reworded duplicates |
| Sub-rule addressing still has gaps | Rule 115(2) and rule 109(1) were not addressable in the bundle. The parser fails closed, which is right, but the gap then becomes an extraction omission |

## 6. Open items

- 33 open AI review flags, on the candidates (`candidates.json`, field `ai_review_flags`: reviewer, defect class, severity; explanations private).
- 20 candidates with an unresolved extractor disagreement on a label.
- 10 omissions by provision: rules 107, 109(1), 111(2), 115(1), 115(2), 115(3), 116(2), 118, 126, 130.
- 15 candidates held back for failing deterministic checks (`EXTRACTOR_AGREEMENT.json`).
- Amendment state of every quoted rule is unresolved.

## 7. Limits

- One reviewer, same model family as the extractors. Its detection rate on planted errors is measured on a different set (hearing of charge); it is not assumed here.
- 135 candidates drew no flag. That is not a finding that they are correct.
- Regulations for the Army are not held.
- Judgments were read from held text, not certified copies. Subsequent treatment of each decision was not checked.
- No legal adviser has seen any of this.

Files: `candidates.json` (sanitised), `VERIFICATION.json`, `EXTRACTOR_AGREEMENT.json`, `AI_REVIEW_SUMMARY.json`, `BUNDLE_MANIFEST.json`.
