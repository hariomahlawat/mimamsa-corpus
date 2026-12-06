# Manual-anchored knowledge pilot: arrest and pre-trial custody

**Status:** research pilot. Fifty-five knowledge candidates (revision 3). None is legally reviewed, none is authoritative, none may be shown as guidance. AUTH-LEDGER stays at v0. Quotes are from held public statute, rule and judgment text only. **Since 7 December 2026 (owner decision 3) this Git copy carries no manual-derived statement or paraphrase:** such statements, the wording of review items and the reviewer's explanations are in the authorised private store; here they appear as topic labels, locators, hashes and states. The revision-2 text of this report is preserved privately. Section 9 records the revision-3 corrections.

**Why this stage.** It is a daily unit-level matter (procedure step PX-01), it has hard time limits, and it tests every part of the model: Act, Rules, an order under the Rules, regulations not held, manual commentary of three kinds, and a Supreme Court decision the manual does not know.

## 1. What was done

| Step | Result |
| --- | --- |
| Manual units read (privately) | Part I Chapter III paragraphs 1 to 12; notes to Army Act sections 101, 102, 103, 50; rule 27 and its notes |
| Held law compared | Army Act sections 3, 26, 27, 50, 83 to 85, 101 to 105, 107, 169A; held Army Rules text for rules 27, 33, 36 |
| Held judgments searched | 4,276 files for these provisions; seven name sections 101 to 103; one Supreme Court decision is directly on point (1993 INSC 280) |
| Candidates drafted | 38 |
| Deterministic checks | Caught 2 misquotes and 3 wrong line numbers of mine before review; after correction 38 of 38 passed |
| Independent adversarial review | A second model, given the sources and told to find errors: 33 findings (3 high, 17 medium, 13 low) |
| Revision | 45 logged changes; 17 candidates added; **55 candidates, 55 of 55 pass** the deterministic checks |
| Deterministic timeline | `custody_timeline.py`: dates in, duties out; 7 tests pass |

Files: `candidates.json` (sanitised Git copy, revision 3), `VERIFICATION.json`, `INDEPENDENT_REVIEW.json` (ids, severities, hashes), `custody_timeline.py`, `test_custody_timeline.py`, `migrate_v2.py`. The checker, sanitiser and modality rules are now shared: `../knowledge_lib/`.

## 2. What the candidates look like, by where their force comes from

| Basis | Candidates | Meaning for a commander |
| --- | --- | --- |
| Act | 19 | Required or permitted by the Army Act; quote verified |
| Rules | 6 | Required by the Army Rules; quote verified; amendment state unresolved |
| Order under the Rules | 1 | Who may sanction; two sources name different instruments |
| Judgment | 3 | Held by the Supreme Court in its own words |
| Manual's reading of the law | 12 | Interpretation; not law until confirmed |
| Manual's advice | 6 | Good practice with no located legal source |
| Service practice, regulation not held | 8 | Rests on Regulations for the Army; no edition held |

And by what the check found:

| Verdict | Count |
| --- | --- |
| Confirmed by statute | 16 |
| Confirmed by rule text (version unresolved), or follows from statute or rule text | 8 |
| Confirmed by, or drawn from, judgment | 4 |
| Manual interpretation, statute silent or merely consistent | 6 |
| Manual only (advice, or no authority found) | 8 |
| Regulation not held | 8 |
| **Manual wider than the authority it cites** | 1 |
| **Manual differs from the statute** | 1 |
| **Act and Rules differ** | 1 |
| **Sources differ on the instrument** | 1 |
| Partly confirmed, completeness unchecked | 1 |

Twenty-eight of fifty-five candidates are supported by quoted law. Twenty-seven are not: they are the manual's reading, its advice, service practice, or a conflict. A system that displayed the manual passage as it stands would present all fifty-five with the same apparent force.

## 3. Substantive findings

These are research observations for a legal adviser, not conclusions of law.

1. **The custody clock has six points, set by five different texts.** On committal (written account, section 50(b)); 48 hours (investigation and report, section 102); every eight days (section 103, rule 27(1)); 48th day (copy to the Deputy Judge Advocate General, rule 27(2); the accused's right to apply, rule 33(6)); two months (sanction, rule 27(3)(i)); three months (Central Government approval, rule 27(3)(ii)). No single legal text sets this out. The manual's contribution here is the arrangement, which is recorded as locators only.

2. **A Supreme Court decision qualifies this stage and is absent from every manual file.** In 1993 INSC 280 the Court agreed that custody beyond three months without Central Government approval was illegal, held that this did not undo a validly convened court-martial or its conviction, and raised compensation from Rs 1,000 to Rs 30,000 for breach of personal liberty, though no bad faith was shown. (AC-25, AC-27, AC-28.)

3. **The Act and the Rules give different end-points for the eight-day reports.** Section 103: until a court-martial "is assembled". Rule 27(1): until one "is ordered to assemble", or a section 80 punishment is awarded. I missed this; the independent reviewer found it. (AC-44, OQ-AC-11.)

4. **Civil arrest: the Act's text and the manual's Part I account differ.** Section 104 places a duty on magistrates and police to aid in apprehension on the commanding officer's signed written application. Section 105(1) places a duty on the commanding officer to inform civil authorities of a desertion, and section 105(2) requires the police to bring the person before the nearest magistrate. The nature of the difference is recorded privately (verdict MANUAL_DIFFERS_FROM_STATUTE). I had left civil arrest out; the reviewer found it. (AC-40 to AC-43.)

5. **One manual statement is wider than the provisions it cites** (verdict MANUAL_WIDER_THAN_CITED_AUTHORITY). The cited provisions are section 102(2) and rule 27(1), which arise only after 48 hours and eight days. The wider duty may rest on the Regulations, of which no edition is held. (AC-14, OQ-AC-4.)

6. **Three interpretive glosses have no located authority.** Their topics: when the 48-hour duty is met; the meaning of "charged with an offence"; the effect of a sanction given after the event. No held authority decides any of them. Wording is private. (AC-09, AC-05, AC-26.)

7. **A possible slip in the reported judgment.** The Court's description of rule 27(3) says the sanction applies where a court-martial "has been ordered to assemble"; the rule says "has not". If it is not a slip, candidate AC-23 is contradicted. (OQ-AC-6.)

8. **Who may sanction custody beyond two months: two sources, two instruments.** The held India Code text prints an order of 17 December 1987 after the rule; the other source names a later instrument. Same subject, different authority. (AC-22, OQ-AC-5.)

9. **The Sunday and holiday exclusion is narrower than a reader might assume.** It applies to the 48 hours of section 102(1) only, not to the separate 48 hours for the written account, nor to any later period. (AC-12, AC-13.)

10. **Active service removes the eight-day reports and the two and three month sanctions, not the 48-hour duties.** (AC-17, AC-49.)

## 4. A provenance finding that changes how the Rules are used

The held "official" Army Rules text from India Code is itself an **annotated edition**. It prints notes after the rules that are near-identical to the manual's, and appears to be an earlier state of the same annotations. So:

- Agreement between a manual note and a note in the held Rules text is **not** independent confirmation. Both are commentary. Candidates resting on such notes are marked accordingly.
- When the Rules are split into records, notes must go in a separate field and never into rule text.
- The two sets of notes differ for rule 27 on three points (the note naming the authorised officer; the note on the two and three month sanctions; the note on sanction after a convening order). The comparison is held privately. One held India Code note appears garbled; that is a defect in a held document and should be checked against its source PDF.

## 5. What the method showed

| Observation | Evidence |
| --- | --- |
| Machine-checking quotes is necessary | I misquoted section 102 twice (dropped commas changed nothing in meaning, but the quote was not the text) and gave three wrong line numbers. All five were caught by program, none by reading |
| One author misses things | The reviewer found 3 high-severity problems: two of my statements misstated the practical effect of their source, and I had omitted civil arrest entirely |
| The reviewer also checked what I could not see in my own work | It confirmed that all twelve judgment quotes are from the Court's own reasoning, not the headnote or the High Court's quoted words |
| Review found omissions as well as errors | 6 of 33 findings were knowledge in the cited passages that I had not extracted |
| Passing the checks is not correctness | The 38 candidates passed every deterministic check **before** the review found 33 problems. The checks prove the evidence is where it is said to be. They do not prove the statement is right or complete |
| Agreement is not validation | Reviewer and author are models of the same family. Twelve candidates drew no finding; that is not a finding that they are correct |

**The reviewer's detection rate was unknown when this pilot was written.** It has since been measured on the hearing-of-charge set: see `../pilot_hearing_of_charge/SEEDED_ERROR_EXPERIMENT.md`.

## 6. The deterministic timeline

`custody_timeline.py` takes the date custody began, when it was reported, whether the person is on active service, holidays, and any date a court-martial was ordered. It returns the dated duties, each tied to its candidate, basis and verdict.

Example: reported Friday 4 December 2026 at 18:00, not on active service. Output: written account due at committal; investigation and, if still held, report by Monday 7 December 18:00 (Sunday excluded); first eight-day report on 12 December.

Revision 2 of the tool documents eight counting assumptions (A1 to A8), each an open question, and its calculations now follow them exactly. It rejects contradictory or impossible inputs (release before committal, report before committal, trial events out of order, a horizon before the start) instead of computing from them. Every line it prints says it is an unreviewed candidate. A MUST never appears without a statute or rule basis; a test enforces that. 45 tests pass, including boundary and negative tests written against the statutory text, not against the tool.

## 7. Open questions for competent human validation

Fourteen, in `candidates.json` (`OQ-AC-1` to `OQ-AC-14`). The ones that matter most to a commander:

| # | Question |
| --- | --- |
| OQ-AC-3 | What satisfies the 48-hour duty in section 102(1)? |
| OQ-AC-11 | After a convening order but before the court assembles, are eight-day reports still required by the Act? |
| OQ-AC-5 | Which instrument currently authorises the General Officer Commanding-in-Chief to sanction custody beyond two months? |
| OQ-AC-7 | Is custody beyond two months without sanction illegal, and can later sanction cure it? |
| OQ-AC-13 | Which declarations of active service are in force? |
| OQ-AC-9 | Which edition of the Regulations for the Army applies? |
| OQ-AC-10 | Has rule 27 been amended since the held text? |
| OQ-AC-14 | Does suspension from duty count as custody for these provisions? |

## 8. Limits

- One stage. Verdict proportions will differ elsewhere.
- Regulations for the Army are not held; eight candidates could be checked only for fidelity to the manual.
- Amendment state of the Rules is unresolved. The judgment applies rule 27 as it stood in 1989.
- Sections 3(i), 9, 42, 49, 80 and 91 and Appendix III were not compared.
- The judgment was read from held text of the law report, not a certified copy.
- "No held authority found" rests on pattern searches of the held corpus; it is not a statement that no authority exists.
- Three topics in or near the cited passages were not extracted; they are listed privately.
- Revision 2 of `candidates.json`, as committed at `e9c5777f`, carried short manual-derived statements. They remain in Git history (history is not rewritten); see `../DISCLOSURE_FINDINGS.md`.
- No legal adviser has seen any of this.

## 9. Revision 3 (7 December 2026): corrections after owner review

The owner asked for exact provision boundaries, excluding editorial notes. The stricter check found real defects that revision 2 and its AI review had passed:

| Defect found by the stricter check | Candidates | Correction |
| --- | --- | --- |
| A quote taken from an editorial note or a printed ORDER had been accepted as rule text, because the old check searched a window of text around the rule | AC-18, AC-22 | AC-22 re-sourced as an order (not rule text); AC-18's note quote removed from authority and recorded as commentary |
| MUST on a quote with no word of obligation | AC-08, AC-29, AC-31 | AC-08: the obligation sentence of the provision is now quoted; AC-29, AC-31: modality lowered to CONSEQUENCE |
| Statement carried nine or more consecutive words of manual-only wording | six candidates | reworded privately |
| A sub-rule printed without brackets in the held text was not addressable | rule 33(6) | parser handles the printing; fails closed where it cannot |

AC-18 had been listed as "no issue found" by the AI reviewer. That is direct evidence for the roadmap rule that AI review does not replace deterministic boundary checks, and neither replaces legal review.

Result: 55 candidates; 28 statements public (they restate quoted public law); 27 private. 55 of 55 pass checks S, Q, O, J, M, D, V, W. Passing these checks shows that evidence is where it is said to be and that labels follow the modality rules. It is not legal validation.
