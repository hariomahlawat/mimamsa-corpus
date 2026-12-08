# V3-S1: application search measured, then S2 and S3 (roadmap Tier A)

> **Update 7 December 2026 (owner direction):** S3 result-page panel, S7 glossary, Q14 related provisions, H1 hybrid and local-model term experiments are reported in [`REVIEW.md`](REVIEW.md). The figures below are unchanged.

**Status:** development measurement and engineering on branch `claude/v3-s1-retrieval-7beecd`. Development query files only (`queries/`, copied from `e9c5777f`, see `queries/SOURCE.md`). Small sets written by one author: every figure below is a count on these queries, not an accuracy rate. Relevance lists are known items only. Nothing here is a legal finding.

## What was run

| Item | Value |
| --- | --- |
| Code | commit recorded in each `runs/*.json` (`code_commit`); measurement commit `5b6bcca7` |
| Search | the application's `SearchService` (app/b1), in-process, as Mimamsa.Web configures it: memory engine, provision-heading boost on, no semantic layer, no reranker, no service preference. No withdrawal fence (a fresh dev site has none) |
| Index | a new private dev site imported (dev trust, `make_dev_site.py`) from the MKR-1 full dev bundle, release `R16-real-full-f8a46dfa-20261205-d4b30c9c`: 4,302 documents, 266,832 passages. Not the active installation; no database |
| Harness | `app/b1/bench/RetrievalEval` (`--flags` selects the configuration); `run_s1.sh` reruns everything, `compare_runs.py` prints the comparison |
| Configurations | `baseline` (C16 behaviour), `s2`, `s3` (= s2 + provision index), `s3notes` (s3 + printed NOTES field searchable; measured only) |
| Latency | in-process wall time, 3 timed repeats after a warm-up, shared host; indicative only |

## Judgments (`dev_queries.json`)

| Class | Queries | Configuration | First relevant at rank 1 | Any in top 10 | Any in top 20 | None in top 100 | MRR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Situation | 30 | baseline | 2 | 21 | 25 | 2 | 0.269 |
| Situation | 30 | s2, s3 | 2 | 21 | 25 | 2 | 0.269 |
| Name | 8 | baseline | 7 | 8 | 8 | 0 | 0.906 |
| Name | 8 | **s2, s3** | **8** | 8 | 8 | 0 | 1.000 |

Research reference (plain BM25 over whole judgments, `A2_retrieval/`): situation 14 / 23 / 27 at 1 / 10 / 20; name 3 / 7 / 7.

- **S2 acceptance met: all 8 name queries rank the named judgment first.** The one movement is RN03 "Dharamvir Singh v Union of India", rank 4 → 1. In the baseline, five judgments share these party names and were pinned newest first (two 2026 High Court writs, a 2019 Supreme Court appeal by the Union, then the 2013 judgment).
- **Situation queries are much weaker at rank 1 than the research yardstick** (2 against 14). The application ranks passages; an Act, Rules or High Court passage that repeats the question's words usually comes first. S2 and S3 do not touch this (by design). It is the main open search defect and belongs to S4 and H4 (authority prior), not to this change.
- Citation lookup (derived set, 16 queries: every neutral and SCR citation recorded for the name-query targets): 16 of 16 at rank 1 in every configuration. SCC and AIR citations are not recorded in the metadata, so they could not be tested; the app already says "not recorded" for them.

## Provisions (`dev_questions.json`, 36 questions, 122 gold elements)

| Method | Configuration | Gold found in top 5 / 10 / 20 | First gold at rank 1 | Mean recall 5 / 10 / 20 | MRR |
| --- | --- | --- | --- | --- | --- |
| Passage results, type filter act+rules, attributed to provisions | baseline (unchanged by s2/s3) | 29 / 43 / 57 | 12 | 0.27 / 0.35 / 0.47 | 0.47 |
| Provision list, all instruments | s3 | 19 / 27 / 41 | 7 | 0.16 / 0.24 / 0.36 | 0.31 |
| Provision list, Army Act and Army Rules units only | s3 | 28 / 44 / 49 | 11 | 0.24 / 0.40 / 0.44 | 0.44 |
| Provision list, Army only, NOTES field searchable | s3notes | 30 / 44 / 52 | 13 | 0.22 / 0.38 / 0.45 | 0.47 |

Research reference (`M_manual/retrieval/`): lexical over legal text 0.27 / 0.35 / 0.47; with manual notes and headings 0.33 / 0.44 / 0.58; after rewriting into legal terms 0.63 / 0.77 / 0.86.

Provision lookup (derived set: "Army Act section N" / "Army Rules rule N" for each of the 84 distinct gold elements):

| | baseline | s3 |
| --- | --- | --- |
| First passage contains the asked provision | 76 | 76 (passages unchanged) |
| First passage is that provision alone | 15 | 15 |
| **Provision record at rank 1 in the provision list** | n/a | **84 of 84** |

Readings:

- **S3 does what it is for:** a section or rule query now resolves to the section or rule record itself (84 of 84), including omitted ones (s.75, s.76, r.172 show "printed as omitted"). Before, the first passage usually contained it but mixed with neighbouring provisions (only 15 of 84 were the provision alone), and r.172 was not reachable.
- **S3 does not improve plain-language provision questions.** Restricted to the Army instruments, the provision list matches the passage baseline (44 against 43 at ten, fewer at five and twenty); across all instruments it is worse, because Navy, Air Force and other Acts' units take places. This agrees with the research finding that the vocabulary gap, not the index unit, limits these questions. The levers are S7 (synonym table), S6 (local query rewriting) and a service or instrument preference, measured on these questions. Nothing was tuned here.
- **NOTES field:** searchable notes change little on these 36 questions (first gold at rank 1 for 13 against 11). It stays off (`ProvisionIndexNotes=false`) pending the owner's decision on M3.

Latency (in-process, p50 / p95, ms): judgments 41 / 108 baseline, 36 / 153 s3; provisions 22 / 57 baseline, 21 / 48 s3. Provision index: 3,127 units across all held English Acts, Rules and Regulations; built with the heading boost in 0.9 s at start-up (`runs/s3.json`).

## Changes

| Item | Where | Default |
| --- | --- | --- |
| S2: case-name matches ordered by (1) party match, where "X v Y" in the printed order beats the reverse order; (2) how many other held judgments print the judgment's own neutral or SCR citation; (3) court level; (4) date. The order and the count are shown in the hit's reasons, and the count is labelled a text match, not treatment | `SearchService.CaseNameExactOrder`, `LegalIdentifierResolver.PartyExactness`, `CourtLevel` | on (`Mimamsa:Search:CaseNameExactOrder`) |
| S3: `ProvisionSegmenter` (one unit per section, rule or regulation of each English Act, Rules or Regulations; printed NOTES kept in a separate field; omissions as printed; ranges such as "172 to 176" expanded) and `ProvisionIndex` (reference tier + BM25 over heading x3 and text). The search response carries a separate `provisions` list; passage ranking is unchanged | `Search/ProvisionSegmenter.cs`, `Search/ProvisionIndex.cs`, `Api.cs` | **off** (`Mimamsa:Search:ProvisionIndex`), because the result page does not yet show the list; notes off (`ProvisionIndexNotes`) pending M3 |
| Tests | `tests/Mimamsa.Tests/V3SearchTests.cs` (synthetic text only) | |

Segmentation of the held texts: Army Act 196 units (1 to 194, 169A, 193A; omitted 5, 75, 76, 127, 194), no number missing. Army Rules 215 units (to 205 with lettered rules), no number missing; 25 and 172 to 176 printed as omitted; 158 rules have a NOTES block, kept out of the rule text. Known limit: for rule numbers below about ten a NOTES item numbered like the next rule may be read as a note; the per-run segmentation report lists every missing number (none on the held texts).

## Tests

With the SYN fixture site (built in scratch with `app/b1/build/build_fixture_site.py`): 191 pass, 56 fail. The 56 are all database or HTTP-service tests that need `MIMAMSA_TEST_DB` (no disposable test database was created). All search, segmenter, generation and site tests pass, including the C14/C16 search tests on SYN.

## Not done, and next

- Database-backed tests not run (needs a disposable dev database).
- The result page now renders the `provisions` list (see `REVIEW.md` for the switch-on condition).
- Situation-query rank 1 (2 of 30): S4 and H4.
- Plain-language provision questions: S7 and S6, measured with this harness (`--flags`); a Tier B experiment goes behind a new flag, off by default.
- C1 (rule-level records with amendment footnotes) can reuse `ProvisionSegmenter`; its NOTES split and omission flags already meet the C1 checks for rules 25 and 172 to 176.
