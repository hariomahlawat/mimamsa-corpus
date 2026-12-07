# V3-C1: rule-level records for the Army Rules 1954 (roadmap C1, tier A)

**Status: research-candidate build. Not a corpus write, not a legal determination. AUTH-LEDGER unchanged (v0).**

## What is here
| File | Content |
| --- | --- |
| `build_army_rule_records.py` | Builder. Reads the held India Code PDF (sha256 `48f52219…`) and held text (`94b46401…`), both hash-checked; rebuilds the text span by span and refuses unless byte-identical; cuts one record per rule. |
| `RULE_RECORDS_MANIFEST.csv` | One row per record: id, status, pages, counts, text offsets, record sha256. No text. |
| `BUILD_REPORT.json` | Counts, chapters, group headings, anomalies, manual-index coverage. |
| `manual_provision_rule_ids.json` | The 212 `r.*` ids of the manual provision index (ids only), from `V3-FABLE/M_manual/PROVISION_EVIDENCE_STATES.csv` at e9c5777f. |
| `no_record_reasons.json` | Recorded reason for each indexed rule without a record. |
| `PROPOSED_INSTRUMENT_LINKS.json` | Candidate links from the instruments cited in the records to doc_ids in the Stream A route A register (read-only, `claude/v3-streamA-exec` @ cce3ed25). Review candidates; `by_doc_id` stays null. |
| `uncaptioned_notes.json` | Reviewed list (offsets only) of notes printed without a NOTES caption. |
| `tests/test_v3_c1_army_rule_records.py` | Synthetic logic tests, schema tests, committed-evidence tests; real-record acceptance when `MIMAMSA_C1_RECORDS_DIR` (and `MIMAMSA_C1_HELD_TEXT`) are set. |

Schema: `schema/section.schema.json` bumped additively to 0.3.0 (new optional fields `number_as_printed`, `explanatory_notes`, `editorial_notes`, `appended_material`, `group_headings`, `source_provenance`; action `authority_cited`). All 2,998 existing 0.2.0 section records still validate.

**Records are not committed.** They are written to `<DATA>/v3-c1/out/rules-army-rules-1954/` because the `explanatory_notes` field holds the India Code notes, which overlap the manual's notes (~85%) and whose serving awaits owner confirmation (roadmap M3, standing rule 6). Rebuild:

```
python -I legal_knowledge/audit_work/V3-C1/build_army_rule_records.py --pdf <held pdf> --text <DATA>/.../data/text/rules-army-rules-1954.txt --meta <DATA>/.../data/meta/rules-army-rules-1954.json --out <DATA>/v3-c1/out
```

## Counts
- 211 printed units → **215 records** (`172 to 176.` gives five). Ids `rules-army-rules-1954#r1` … `#r13a` … `#r205`.
- Status as printed: 208 in force, **6 omitted (r25, r172–r176, each with the printed omission line as evidence; effective date null)**, 1 amended (r147A, editorial "deemed always inserted" note, E-7/1960).
- 631 explanatory-note items on 160 records, all outside the rule-text field; notes-style detector finds nothing left in any rule text.
- Amendment history: 6 omitted, 1 inserted, 5 `authority_cited` (authority lines; no kind of change inferred).
- Manual index: 211 of 212 have a record; r.59A has a recorded reason (not printed in the held source).
- Roadmap J P1-5 check (`section_temporal_check.py` with the golden register): Army Rules rows `INSTRUMENT_NOT_SPLIT` 16 → 0 (14 `SECTION_PRESENT`, 2 `NO_RECORDED_AMENDMENT`).

## Open issues / for human legal review
1. **Amendment history is incomplete by construction.** The compilation prints few amendment notes; ARMY-RULES-CHAIN-01 records 46 events. `NO_RECORDED_AMENDMENT` for r.22 must not be read as "no amendment" (roadmap C2/C6).
2. **r.16A**: its printed NOTES contain substantive lettered provisions; they may be statutory notes made by S.R.O., not explanatory notes. Kept in `explanatory_notes`; needs review.
3. **r.65, r.91**: notes printed without a caption, moved out of rule text through the reviewed offset list (`caption_printed: false`).
4. **r.27**: an Army HQ ORDER (1987) under r.27(3) printed after the rule is held in `appended_material`, not rule text.
5. **r.59A**: no record; chain register says inserted 1982, omitted 1993. Whether to add a gazette-sourced omitted record is open.
6. r.55's heading wraps onto a bold "52." line; kept as heading text (reported as out-of-sequence number).
7. Status is the compilation's state (read 2026-11-21), not verified to the present. The cited instruments are not resolved in the records; `PROPOSED_INSTRUMENT_LINKS.json` proposes S.R.O. 17(E)/1993, 188/1979 and 116/1965 against Stream A's staged notifications. E-7/1960 is not in that register.

No source was downloaded; nothing written to Hugging Face or to any corpus directory.
