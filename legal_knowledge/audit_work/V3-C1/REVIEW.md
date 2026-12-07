# REVIEW: V3-C1 Army Rules 1954 rule-level records

Branch `claude/v3-c1-army-rules-2de9e7`. **No PR and no merge requested.** This is a research-candidate build. It is not legal validation, and AUTH-LEDGER stays at v0.

## 1. Scope

| Item | Done | Where |
| --- | --- | --- |
| C1 | One record per rule, with rule text, separate explanatory notes, amendment footnotes as history, and provenance (sha256 and offsets). Rules 25 and 172–176 are omitted. | `build_army_rule_records.py`, `records/` |
| Owner decision 1 | A provenance, edition and reuse record for the India Code notes was written **before** the records were committed. | `INDIA_CODE_NOTES_PROVENANCE.md` (commit 10a4225e) |
| Owner decision 2 | Two independent AI examinations of r.16A NOTES and r.59A, with exact Gazette lines. Result: r.16A NOTES are statutory in origin but were not re-enacted in 1993, so they are classed rather than moved. r.59A gets a Gazette-sourced omitted record. | `EXAMINATIONS_R16A_R59A.md`, `note_classes.json`, `gazette_sourced_records.json` |
| Q4 | Every sub-rule is addressed, including `r109(1)` and `r115(2)`. r25 is omitted with no clauses. | `clauses` field |
| Q7 | Rules 13A, 84, 170, 172–176, 186 and 187 are located. "13-A." and headings containing "etc." are handled through bold-span layout rather than the old regexes. | test `test_q7_rules_located` |
| Q8 | No appendices are in the held compilation, so they are recorded as MISSING. Appendices I–V are located (locators only) in the 1954 S.R.O. 484 Gazette. | `APPENDIX_UNITS.json` |
| Q9 | Stable clause addresses, including provisos and Explanations. Hyphenation is normalised in `text_normalised`, and the raw text is kept. | `clauses`, `text_normalised` |
| Q10 | 10 apparent defects were checked against the PDF image and the Gazette: 7 SOURCE_CONFLICT, 1 APPARENT_SOURCE_DEFECT_UNVERIFIED, 2 NOT_ASSESSED, and 0 extraction defects. Nothing was corrected. | `SOURCE_DEFECTS_Q10.json` |
| Q17 | Version intervals. A date is set only from a chronology row stated in the instrument (r25, r59a); every other record has a null date with a stated basis. | `version_interval` |

## 2. Files changed on this branch
- `legal_knowledge/audit_work/V3-C1/` (all new): the builder, 216 records, manifest, build report, the registers above, README.md and this file.
- `schema/section.schema.json`: 0.3.0, **additive only**. The new properties are optional, and `origin` gains the value `gazette`. The 0.2.0 fixture still validates.
- `tests/test_v3_c1_army_rule_records.py`: new.
- `.gitattributes`: records and manifest set to `-text`, so the committed sha256 values survive Windows checkouts.

## 3. Test commands and results (run 2026-12-07, Windows, Python venv with pymupdf 1.26.6 and jsonschema)

```
python -m pytest -q tests/test_v3_c1_army_rule_records.py
  -> 33 passed, 1 skipped   (the skipped test needs the held text)
MIMAMSA_C1_HELD_TEXT=<DATA>/.../data/text/rules-army-rules-1954.txt python -m pytest -q tests/test_v3_c1_army_rule_records.py
  -> 34 passed              (every text, note, clause and footnote slice verified against the held text)
```

Rebuild check: running the builder against the held PDF and text writes records whose sha256 matches `RULE_RECORDS_MANIFEST.csv` (test `test_records_match_committed_manifest`). The full-repository result is in §7.

Gazette quotations in `gazette_sourced_records.json` and `EXAMINATIONS_R16A_R59A.md` were re-matched against the held Gazette text layers, with file sha256 re-hashed, when they were written. Those files are not in git, so this check is not part of the test suite.

## 4. Out of scope (not done here)
- The amendment chain to the present (roadmap C2/C6). 2019 (S.R.O. 17(E)/2019) and 2022 (S.R.O. 6(E)/2022) are not applied, and status is the compilation's own state.
- Resolving `by_doc_id` for cited instruments: it stays null, with proposals only in `PROPOSED_INSTRUMENT_LINKS.json`.
- Appendix and form text, and Document Studio templates (R3.7/D1).
- Army Act, AFT Act, BSA and BNS defect items from the roadmap Q10 list (other workstreams).
- Corpus or Hugging Face writes, external downloads, MML material, and protected evaluation material.

## 5. Risks and open issues for the reviewer
1. **Reuse basis.** The India Code terms of use were not held or checked. Display of the notes rests on owner decision 1, not on a licence (`INDIA_CODE_NOTES_PROVENANCE.md` §4).
2. **Currency.** The edition date is undetermined; the text is current to at least S.R.O. 17(E)/1993. The records must not be read as current law.
3. **r.16A NOTES.** Classed `statutory_origin_not_reenacted_1993` on two converging AI examinations. Whether they survive is a legal question. Agreement between models is not correctness.
4. **r.59A.** The insertion's effective date is null (not stated in the instrument). S.R.O. 235/1991 is not held. The link to rule 58 is a candidate only.
5. **Clause addressing is layout-heuristic.**
   - Markers are recognised only at the start of a line.
   - Three duplicate markers in the source get `~n` suffixes.
   - A fix in this round recovered 35 clauses after lines ending "; and" / "; or", which had been taken for wrapped cross-references, and corrected two proviso attachments (r.15(1), r.22(3)).
   - Tables inside rules (r.13, r.16A(5)) are not addressed as rows.
6. **Q10.** The 7 source conflicts are recorded, not resolved. Which text is operative depends on amendments not held. r.184(1) is unverified, and r.16A(5)(c) and the r.13 table were not assessed.
7. **Note class default.** The 630 `explanatory` items carry the compilation default and were not verified item by item. A NOTES block can hold statutory text, as r.16A shows.
8. **Explanatory notes are not law** and cannot support a MUST (standing rule 5).

## 6. Dependencies on other branches and work (all read-only)
- `claude/v3-streamA-exec` @ cce3ed25: the route A register used by `PROPOSED_INSTRUMENT_LINKS.json`, plus the held Gazette archive copies (S.R.O. 484/1954, 188/1979, 246/1982 and 17(E)/1993) used by the examinations, Q8 and Q10.
- `legal_knowledge/audit_work/ARMY-RULES-CHAIN-01/army_rules_provision_chronology.csv` (on main): read by the builder for version intervals.
- Fable `claude/mimamsa-v3-legal-reasoning-395718` (e9c5777f, 9eb55bd5): the manual provision index ids only. No manual wording.
- Held corpus files (not in git): the compilation PDF and text, and metadata `rules-army-rules-1954`.

## 7. Full-repository test run (this Windows host, 2026-12-07)

`python -m pytest -q tests --continue-on-collection-errors` gave **773 passed, 66 failed, 13 skipped, 14 errors**.

**None of these failures come from this branch.** Control run: the same 66 failing test ids were run again with `schema/section.schema.json` restored to the pre-change version (HEAD 10a4225e). All 66 still failed. The schema is the only file outside `V3-C1/` that this branch changes in a way that could affect other tests.

The failures and errors are environmental:
- Collection errors: `bs4`, `pyarrow` and `pdfplumber` are missing from this venv, and the AUTH-LEDGER module refuses to run on a platform without O_NOFOLLOW.
- `test_schemas::test_format_checks_are_active`: no format-checker package is installed.
- Reproduction and sha256 checks of other workstreams fail on this Windows checkout. The visible causes are CRLF/encoding (`UnicodeDecodeError 0x96`), missing local data (`IndexError`, `KeyError`), and hash mismatches.

A reviewer on the project's Linux CI environment should see these pass or fail as they do on main.
