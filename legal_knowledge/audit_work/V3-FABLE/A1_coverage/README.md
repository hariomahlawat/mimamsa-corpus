# A1. Golden source register (corpus coverage)

**Status:** research candidate, developer-visible, `protected: false`. It lists sources a research edition should hold. It contains no questions, answers or reasoning and states no law.

**For Claude (Stream A):** `GOLDEN_SOURCE_REGISTER.citations.json` is a valid input for `coverage/source_coverage_report.py` at `ae651e75`. It was run unchanged; the result is `COVERAGE_BASELINE.{json,md}`.

## Files

| File | What it is |
| --- | --- |
| `build_golden_register.py` | The register source. Edit this, then run it; the three register files are generated |
| `GOLDEN_SOURCE_REGISTER.jsonl` | 222 sources with tier, bundle, audience, identity basis and the reason each is essential |
| `GOLDEN_SOURCE_REGISTER.citations.json` | The same sources as a `source-citation-set/1` (31 bundles used as `question_id`) |
| `GOLDEN_SOURCE_REGISTER.md` | Readable register |
| `COVERAGE_BASELINE.{json,md}` | Output of Stream A's tool on the register |
| `section_temporal_check.py` | New: section-record and as-of-date check (the extension Stream A's README lists as planned) |
| `SECTION_VERSION_COVERAGE.{json,md}` | Its output on the register |

## How the register is built

- **Tiers.** P1: a research edition is not credible without it. P2: needed for routine practice. P3: depth and history.
- **Bundles.** Each bundle is one area a commanding officer or legal officer works in (for example "court-martial or criminal court"). Judgments are grouped into **judicial families**, so the earlier line, the contrary line and the later treatment sit together.
- **Identity basis.** `CORPUS_METADATA` means the neutral citation and doc_id were read from the corpus metadata at dataset commit `f8a46dfa`. `RECALLED_UNVERIFIED` means the source was named from recall: case name, court and year only. No neutral citation is given for these, and any reported citation is stored only as an acquisition lead.
- **Versions.** 15 provision entries carry `required_as_of`, chosen where the answer differs by date (sections 75, 127 and 169A of the Army Act around 1992; Army Rule 22; the 1 July 2024 criminal-law change).

Counts: 74 instruments, 64 provisions, 84 judgments. Of the judgments, 62 are identified in the corpus, one was read on the official site by an independent subagent, and 21 are recalled.

**Correction in v1.0 (same night).** The first build listed 54 judgments as held. Eight more were in the corpus and had been missed because the author's lookup showed only the first three matches per name, and High Court rows sorted first. The independent source check supplied neutral citations that exposed the miss. The lookup now filters to Supreme Court rows.

## Baseline result (Stream A's tool, MKR-1 plus C13 and SA-F1 registers)

| Measure | Result |
| --- | --- |
| Citations | 222 |
| `PRESENT_SERVED` | 152 |
| `NOT_FOUND` | 37 |
| `INSUFFICIENT_IDENTIFIER` | 33 |
| Bundles `COVERED_NOW` | 14 of 31 |
| Bundles `NEEDS_REVIEW` | 10 |
| Bundles `GAP` | 7 |

The cached C15 records were not supplied to the run, so a source held only there would show as not found.

**What is missing, by priority.** These are the P1 sources the tool did not find:

- **Army:** Regulations for the Army 1987; Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules 1978.
- **Air Force and Navy procedure:** Air Force Rules 1969; Navy (Discipline and Miscellaneous Provisions) Regulations 1965.
- **Inter-services:** the Inter-Services Organisations (Command, Control and Discipline) Act 2023 and its Rules.
- **Pension:** Pension Regulations for the Army 1961 and 2008; Entitlement Rules 1982 and 2008; Guide to Medical Officers.
- **Cross-cutting:** the Constitution; General Clauses Act 1897; both AFSPA statutes; the commencement notifications for the 2023 criminal laws; Army Act section 9 active-service notifications; the Manual of Military Law.
- **Judgments:** 10 P1 judgments, including two of the six in the pilot family (L. Chandra Kumar, Rojer Mathew). They are absent because the collection kept only judgments matching armed-forces keywords; constitutional authorities that military-law judgments rest on were filtered out.

The disability-pension family is open: the September 2026 ruling named in the project brief is *Union of India v. Col. NC Isaac (Retd.)*, 2026 INSC 993 (15 September 2026), identified on the official site by the independent check. It is not in the corpus.

## Section and version result (new check)

Of 64 provision entries: 35 present, 16 on instruments with no section records (all Army Rules 1954: the full download of section records at the pinned commit holds eleven Acts and no rule-level records for the Rules), 13 date-sensitive.

Three findings that matter for design:

1. **Only the current consolidated text is held.** Section 127 of the Army Act is recorded as omitted with effect from 6 September 1992; the text in force before that date is not in the corpus. A question about a 1991 trial cannot be answered from held text.
2. **A source typo breaks a version boundary.** India Code prints the omission of section 75 as "w.e.f. 6-9-192". The pipeline correctly refused to guess, so the effective date is null and the boundary cannot be placed. Section 169A's insertion has no date in its footnote at all.
3. **Footnotes do not record change by reference.** Section 69 (civil offences) shows no amendment, yet what it reaches changed on 1 July 2024 when the penal code it refers to was replaced. A version model built only from amendment footnotes will report "unchanged" for the most consequential change in the corpus.

## Recommended improvements to the coverage interface

Each is small and keeps the tool's "never decide identity from a title" rule.

| # | Change | Why (observed) |
| --- | --- | --- |
| 1 | Add an instrument alias table (`Bharatiya Nyaya Sanhita 2023` → `act-bns-2023`, `Army Rules 1954` → `rules-army-rules-1954`) | Slug matching returned `NOT_FOUND` for five held instruments until a doc_id was supplied |
| 2 | Add status `NOT_HELD_CANDIDATE_BY_PARTY_YEAR` for judgments with court, year and party tokens but no neutral citation; list candidates, never choose | 21 judgments report `INSUFFICIENT_IDENTIFIER`, which hides the difference between "cannot tell" and "looked, nothing plausible" |
| 3 | Collapse duplicate identities that share one neutral citation and one original sha256 | The corpus holds pairs such as `sc-1987-ranjit-thakur-1987insc285` and `sc-1988-ranjit-thakur-1987insc285`; a neutral-citation match alone would report `AMBIGUOUS` |
| 4 | Adopt `section_temporal_check.py` (or its statuses) for the planned section and `required_as_of` checks | Section presence and version reachability are separate questions from instrument presence |
| 5 | Add optional fields `tier` and `family` to the citation schema | Lets the report rank gaps and show whether a judicial family is complete; today they live only in the JSONL |
| 6 | Report essential and non-essential gaps separately in the Markdown | A P3 gap currently reads the same as a P1 gap |

## Limits

- The register reflects one author's view of what is essential. It needs review by a serving legal officer; expect additions in service-specific areas (Navy, Air Force, Territorial Army).
- Recalled entries may carry wrong years or reporter references. An independent source check was commissioned; its results are in the research dossier.
- Provision numbers for the 2023 criminal laws were checked against the held section records: BNSS 521 (delivery to commanding officers; the author's recalled "520" was wrong), BNSS 531, BNS 358 and BSA 170 (repeal and savings).
- Schema conformance was checked by field inspection and by the tool accepting the file; no JSON Schema validator was available in the system Python.
