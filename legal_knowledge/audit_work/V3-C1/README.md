# V3-C1: rule-level records for the Army Rules 1954 (roadmap C1, tier A; Q4, Q7–Q10, Q17)

**Status: research-candidate build.** It is not a corpus write and not a legal determination. AUTH-LEDGER is unchanged (v0). For the review guide, see `REVIEW.md`.

## What is here
| File | Content |
| --- | --- |
| `build_army_rule_records.py` | The builder (version 2). It reads the held India Code PDF (sha256 `48f52219…`) and the held text (`94b46401…`) and hash-checks both. It rebuilds the text span by span and refuses to continue unless the result is byte-identical. It then cuts one record per rule and adds the Gazette-sourced records. |
| `records/rules-army-rules-1954/*.json` | **The 216 records** (schema 0.3.0). These were committed after `INDIA_CODE_NOTES_PROVENANCE.md` existed, per owner decision 1. |
| `RULE_RECORDS_MANIFEST.csv` | One row per record: id, status, source, pages, counts, clauses, valid_from, offsets and record sha256. It holds no text. |
| `BUILD_REPORT.json` | Counts, chapters, group headings, anomalies, clause kinds, note classes and manual-index coverage. |
| `INDIA_CODE_NOTES_PROVENANCE.md` | Owner decision 1: the source, edition and reuse basis of the India Code explanatory notes. |
| `EXAMINATIONS_R16A_R59A.md` | Owner decision 2: two independent AI-assisted examinations of r.16A NOTES and r.59A, with exact Gazette lines. Not legal validation. |
| `note_classes.json` | Note-item classes. r.16A's NOTES are `statutory_origin_not_reenacted_1993`; every other item is `explanatory` (the default, not verified item by item). |
| `gazette_sourced_records.json` | The r.59A omitted record, built from held Gazette files only. Its text is null. |
| `SOURCE_DEFECTS_Q10.json` | Q10: apparent text defects checked against the PDF image and the Gazette. The register lists 7 SOURCE_CONFLICT, 1 unverified and 2 not assessed. No extraction defect was found, and nothing was corrected. |
| `APPENDIX_UNITS.json` | Q8: the held compilation has no appendices. Appendices I–V are located only in the 1954 S.R.O. 484 Gazette, as locators with no text. |
| `manual_provision_rule_ids.json` | The 212 `r.*` ids of the manual provision index (ids only), from Fable `M_manual/PROVISION_EVIDENCE_STATES.csv` at e9c5777f. |
| `no_record_reasons.json` | The recorded reason for each indexed rule without a record. The r.59A reason is kept under `superseded`. |
| `PROPOSED_INSTRUMENT_LINKS.json` | Candidate links from cited instruments to Stream A route A doc_ids (`claude/v3-streamA-exec` @ cce3ed25). `by_doc_id` stays null. |
| `uncaptioned_notes.json` | The reviewed offset list of notes printed without a NOTES caption (r.65, r.91). |
| `tests/test_v3_c1_army_rule_records.py` | 34 tests: synthetic logic, schema, committed evidence, and acceptance on the committed records. Slice checks run when `MIMAMSA_C1_HELD_TEXT` is set. |

The schema `schema/section.schema.json` stays at 0.3.0 and changed additively. New optional fields: `text_normalised`, `clauses`, `version_interval`, `record_source`, `gazette_evidence`, `explanatory_notes[].note_class`/`note_class_basis`, and history `origin: "gazette"`. The 0.2.0 fixture still validates.

Rebuild (the output must match the committed manifest hashes):

```
python -I legal_knowledge/audit_work/V3-C1/build_army_rule_records.py --pdf <held pdf> --text <DATA>/.../data/text/rules-army-rules-1954.txt --meta <DATA>/.../data/meta/rules-army-rules-1954.json --out <scratch>
```

## Counts
- 211 printed units give **216 records**: 215 from the compilation, since "172 to 176." yields five, plus **r59a from the Gazette**.
- Status: 208 in force; **7 omitted** (r25, r172–r176 with the printed omission line, and r59a from the Gazette); 1 amended (r147A).
- **545 addressed clauses** (Q4/Q9): 340 sub-rules, 170 clauses, 4 sub-clauses, 25 provisos and 6 Explanations. Examples are `r109(1)`, `r115(2)`, `r22(1)-proviso-1` and `r16a(6)-explanation-i(a)`. Each clause records its raw offsets and `text_normalised` (line-end hyphenation joined, whitespace collapsed). Three markers the source prints twice carry a `~n` suffix: `r105(7)~2`, `r13(3)(b)~2` and `~3`.
- **Version intervals** (Q17) carry a date only where ARMY-RULES-CHAIN-01 states a commencement in the instrument. That gives r25 and r59a, both valid from 1993-12-06. All other records have `valid_from: null` with a stated basis. r172–r176 have no chronology row.
- There are 631 explanatory-note items, all outside the rule text: 630 `explanatory` and 1 r.16A item.
- Manual index: 212 of 212 have a record.
- **Q7**: rules 13A, 84, 170, 172–176, 186 and 187 are all located. Headings containing "etc." (r21, r155, r185) are held whole.

## Open issues
See REVIEW.md §5 for the full list. The main ones:
1. The amendment history is incomplete by construction: the compilation is current to at least 1993, and the 2019/2022 amendments are not applied.
2. Whether the r.16A NOTES survive is a legal question (roadmap C6).
3. The Q10 source conflicts are recorded, not resolved.
4. The current appendix and form text is not held.
5. Whether the edition is current is undetermined, and the India Code terms of use were not checked.

No source was downloaded. Nothing was written to Hugging Face or to any corpus directory.
