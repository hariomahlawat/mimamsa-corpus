# Progressive corpus qualification: root cause, method and first qualified subset

Date: 2026-12-15. Branch `claude/v3-fable-corpus-qualification`. Preliminary research; acceptance stays with Codex.
Read-only: no build, no corpus or HF write, no product change, AUTH-LEDGER at v0. No document text is reproduced
here or in the records: identities, counts and rule outcomes only.

Evidence was read from a local content-addressed cache of the corpus at commit `2a9eeef413b8` (the pin of fetch
plan `mkr2e-0be2b74d`), re-hashing every object against the pinned tree. Code references are to `ea79dd68`.

## 1. Finding

**1,850 of the 5,471 copies in the fetch plan now have source completeness established with reproducible
evidence, a verified file and a derived text that agrees with a fresh read of the original.** They include the
Army Act, the Armed Forces Tribunal Act, the Air Force and Navy Acts, BNS, BNSS and BSA, 165 Supreme Court
reports and 1,597 Delhi High Court judgments.

The blanket `NOT_CHECKED` is **missing validation evidence with no path to carry it**, not a shown corpus
deficiency. Nothing found in this pass suggests the copies are generally incomplete.

Not yet qualified, and why:

| Reason | Copies |
|---|---|
| No automated evidence yet (no printed total, no usable structure) | 2,569 |
| Signed over the whole file; awaiting signature validation (section 6) | 516 |
| Text is OCR-derived; not quotable whatever the completeness | 355 |
| Page labels present but not matching the physical pages | 144 |
| File anomaly (repaired on open) | 35 |
| Complete, but derived text diverges from the original | 1 |
| Statute sections verified, end of print not anchored | 1 |

Army Rules 1954, the AFT rules and the Navy pension regulations are in the first row: their prints carry no page
numbering to test against. Section 7 says what each needs.

## 2. Root cause

Every copy is `NOT_CHECKED` because the value is a constant in the producers, and no rule can raise it.

- `app/b1/build/build_sample.py:196` writes v1 `source_copy.completeness: "NOT_CHECKED"` for every document.
- The only rule that changes it, F-2 (`pdf_completeness.py`), can lower it to `TRUNCATED_AT_SOURCE`. Its best
  class leaves `NOT_CHECKED`; it states that it never sets `COMPLETE`.
- `P2/build_route_b.py:693` writes identity `completeness: "NOT_CHECKED"`, `content_scope: "UNDETERMINED"`.
- `c16/adapters.py:186` maps a v1 `COMPLETE` back to identity `NOT_CHECKED`, because v1 means bytes against the
  carrier and the identity means the whole work (contract 6.2).
- The gate (`SourceCompleteness.IsEstablished`, owner decision B8) needs `COMPLETE` on both.

Classification against the three possibilities in the directive:

| Possibility | Verdict |
|---|---|
| Missing validation evidence | **Yes.** No completeness check for the work has ever been run |
| Incomplete metadata propagation | **Yes, structurally.** Even with evidence there is no input through which `COMPLETE` could reach both fields |
| Actual corpus deficiency | **Not shown.** 35 copies have a file anomaly; 23 of them are already held |

Two further links are also shut for every copy and would keep quotation refused even with completeness
established: every derivative is `text_reliability: "not_assessed"`, `quoting_permitted: false`
(`build_route_b.py:638`), and `research_eligibility` is `SEARCH_ONLY` (`:712`). The text-fidelity axis below is
the evidence for the first. `OPUS_INTEGRATION_REQUIREMENTS.md` lists all six links.

The contract already names the evidence it will accept: "a printed page sequence matching the physical pages, or a
carrier statement" (`C16_CORPUS_INTEGRATION_CONTRACT.md` 6.2). Rule SC-1 below is that test.

The figure 5,357 is not recorded in the repository at this pin; it is taken from the directive. The fetch plan
holds 5,471 documents, and the records cover all 5,501 metadata records at the pin. The difference is for the
producer to reconcile against the exclusion set; requirement R3 keeps excluded copies out.

## 3. Existing evidence examined

| Source | Use made of it | Bears on completeness of the work? |
|---|---|---|
| Pinned corpus tree and `data/meta` SHA-256 | File integrity for every copy | No: bytes only |
| `app/kbuild/config/held_copies.json` (23 damaged originals) | Cross-check: all 23 independently flagged as anomalies here; none qualified | Negative evidence only |
| F-2 tail classification | Same signal as the end-of-file check here | No, by its own terms |
| `D3/SERVED_DERIVATIVES.jsonl` (1,069 rows) | Served text hash compared with the checked text: equal in all 1,069 | No: text identity |
| `D3_SUCCESSOR_REGISTER.jsonl` | Page and image counts agree with this run where both exist | No |
| AUTH-LEDGER v0 `source_copy_register.csv` | Army Act copy `e47a4265…` matches the qualified copy; its `eligible_for_exact_anchor` stays `NO` | No: provenance is undocumented there, and stays so |
| `source_master_register.csv` `completeness_status` | `NOT_ASSESSED` or `PARTIAL` for publications; nothing reusable | No |
| C5 / C6-01 provenance registers | Carrier and acquisition provenance | No |
| India Code listing records (`source_record.listing_raw_path`) | Looked for a carrier checksum or size: the preserved record is an item listing without one | No |

No earlier work established completeness of any work. The reusable evidence is all about bytes, identity and
provenance. It is used here for the file-integrity axis and for cross-checks.

## 4. Method: four axes, never merged

| Axis | Question | Evidence | States |
|---|---|---|---|
| File integrity | Are these the pinned bytes, and is the file whole as a file? | SHA-256 against the pinned tree; opens without repair; end-of-file marker; page count equals the metadata record | `VERIFIED`, `ANOMALY`, `MISMATCH`, `UNOPENABLE` |
| Source completeness | Is every page of the work present? | The work's own printed structure, read from the original, under a named rule | `ESTABLISHED` (with rule) or `NOT_ESTABLISHED` |
| Text fidelity | Does the held text say what the original says? | Page-by-page comparison of the held text with a fresh read of the original's text layer | `REDERIVED_IDENTICAL`, `REDERIVED_NEAR`, `DIVERGENT`, `OCR_DERIVED` |
| Legal validity | Is this the law, in force, authentic? | None gathered | `NOT_ASSESSED`, always |

A structurally sound PDF proves nothing about the work: a file can be perfectly formed and lack its last ten
pages. So file integrity is a precondition for the completeness test and never a substitute for it.

### Completeness rules

Each rule needs both ends anchored and no gap between them. A copy that meets no rule stays `NOT_ESTABLISHED`.

| Rule | Applies to | Test |
|---|---|---|
| **SC-1** printed total | Any copy | Every physical page *i* prints "Page *i* of *N*", and *N* is the physical page count |
| **SC-2** statute print | Acts | Printed page numbers run 1..N; the arrangement of sections is unbroken from 1 to its last number *K*; every number 1..*K* occurs again in the body after the enacting formula; the last page closes with the dated signature block that ends the print |
| **SC-3** law-report print | Supreme Court | Page 1 carries the report citation, its first page number and the bench line (page 2 does not); every later page prints a number one higher than the last; the last page ends with a disposal line and the page before it does not |

SC-1 rests on a total the document declares about itself. SC-2 and SC-3 rest on textual end anchors, which is a
weaker kind of evidence. The subset records the rule so each can be enabled separately.

### Text fidelity

`REDERIVED_IDENTICAL`: every page equal ignoring whitespace. `REDERIVED_NEAR`: token agreement of at least 0.98 on
the worst page, or at most three differing tokens on a page (a watermark word, for example). OCR text is never
compared and never qualifies.

## 5. Soundness: the page-removal probe

`tools/probe_truncation.py` takes copies a rule established, removes one page in memory (first, middle, last) and
re-applies the rule. A sound rule refuses every altered copy. The probe changed two rules, and the earlier
results are kept:

| Tool version | Result | Action |
|---|---|---|
| 1 | SC-2 accepted all 9 statutes with the last page removed | End anchor added to SC-2; the consolidated CrPC print no longer qualifies |
| 2 | SC-3 accepted 1 of 60 with the first page removed | Bench-line start anchor added; 13 reports no longer qualify |
| 3 | SC-3 accepted 3 of 168 with the last page removed | Penultimate-page condition added; 3 more reports no longer qualify |
| 4 (final) | 0 accepted of 5,187 altered copies (1,556 SC-1, 8 SC-2 and 165 SC-3 copies of three pages or more, three removals each) | — |

The probe tests one failure shape: a well-formed copy missing a whole page. It does not test a carrier print that
is itself wrong, or a page replaced by another.

## 6. Automation opportunities

| Opportunity | Copies it could reach | What it needs |
|---|---|---|
| **SC-4: signature over the whole file.** A signature whose byte range spans the file shows the bytes are exactly what the signer issued | 516 not yet qualified, 394 of them Punjab and Haryana (`records/SIGNATURE_COVERAGE.jsonl`) | Cryptographic validation of the signature and a decision on which signers count as the carrier. Byte-range coverage alone was measured here; nothing was validated |
| Offset page labels | 144, of which a third print a total one less than the page count (an unnumbered cover) | A rule that accepts one unlabelled cover page, plus a start anchor for the cover |
| Bare running page numbers with a per-page signing stamp (Punjab and Haryana, J&K) | Several hundred | A start anchor (cause title) and an end anchor (judge's name and reportability lines) |
| AFT orders | 469 with a text layer | An end anchor on the members' signature block; no printed total exists |
| Supreme Court copies that fail SC-3 | 208 | Mostly older scans whose embedded text misreads page numbers; needs a second read or a carrier listing |

Manual examination is needed only where the print gives nothing to test: Army Rules 1954, the AFT rules and
notifications, schedules split out as separate records, and Gazette facsimiles.

## 7. Priority sources

| Source | Copy | Result |
|---|---|---|
| Army Act 1950 | `act-army-1950` `e47a4265813e` | **Qualified, SC-2**: 51 pages, sections 1 to 196 |
| Armed Forces Tribunal Act 2007 | `act-armed-forces-tribunal-2007` `665863d1abb8` | **Qualified, SC-2**: 16 pages, sections 1 to 43 |
| Air Force Act 1950 | `act-air-force-1950` `ef50375ea055` | **Qualified, SC-2**: 55 pages, 194 sections |
| Navy Act 1957 | `act-navy-1957` `db6d2b3ef1e6` | **Qualified, SC-2**: 63 pages, 188 sections |
| BNS, BNSS, BSA 2023 | `act-bns-2023`, `act-bnss-2023`, `act-bsa-2023` | **Qualified, SC-2** |
| Army and Air Force (Disposal of Private Property) Act | `act-army-af-disposal-private-property-1950` | **Qualified, SC-2** |
| Army Rules 1954 | `rules-army-rules-1954` | Not qualified. 214 pages, no printed page numbers, last page blank. Needs a rule-sequence check against an authoritative list of rules and appendices, or manual examination |
| AFT (Procedure) Rules 2008 and other AFT rules | `rules-aft-*` | Not qualified. Bilingual Gazette prints; the embedded text is too poor to read page numbers. Manual, or re-read with OCR for numbering only |
| Navy (Pension) Regulations 1964 | `regs-the-navy-pension-regulations-1964` | Not qualified; no usable numbering |
| Army pension regulations | — | Not in the corpus as a regulations record. The one pension-related record, `ca01-cda-army-pension-part-i`, is untitled and typed as a judgment; it needs identification before anything else |
| IPC, Evidence Act, CrPC | `act-ipc-1860`, `act-evidence-1872`, `act-crpc-1973*` | Not qualified. Section numbers not all found in the body (likely omitted sections printed in a form the pattern misses); CrPC consolidated lacks an end anchor |
| Supreme Court | 370 in plan | 161 qualified under SC-3 (4 more Supreme Court copies qualify under other record names) |
| Delhi High Court | 2,149 in plan | 1,597 qualified under SC-1 |
| AFT Guwahati | 682 | 17 qualified; 186 are OCR |

No retrieval logs were available, so "frequently retrieved" could not be measured. The Delhi High Court and
Supreme Court sets are the bulk of the military-law judgments and were taken as the proxy.

## 8. Other findings for the producer

1. **Twelve copies open only after repair and are not in `held_copies.json`.** All are Delhi High Court, 2025.
   They are listed in `NOT_QUALIFIED_REGISTER.jsonl` with reason `FILE_INTEGRITY_ANOMALY`. Whether F-2 already
   marks them truncated in the current build was not checked.
2. **Thirty metadata records have no original in the cache used** (`ORIGINAL_NOT_AVAILABLE_TO_THIS_RUN`). They
   are outside the fetch plan and were not assessed.
3. **One complete copy has divergent text**: `hc-delhi-2025-w-p-c-7161-2025-…`. Complete under SC-1, not qualified.
4. **Hindi prints of the Acts** (`-hi`) do not carry the page numbering the English prints do and are not qualified.

## 9. Limits

- Completeness is judged against the copy's own numbering. A print the carrier published short, with
  self-consistent numbering, would pass SC-1.
- Many High Court copies were acquired from a public mirror, not the court's own site. That is a provenance
  matter (`source_authenticity` stays `UNKNOWN`); it does not affect whether the pages are all present.
- The text read uses PyMuPDF 1.26; the corpus text came from the project pipeline. Agreement between the two is
  evidence of fidelity to the text layer, not that the text layer matches the page image.
- SC-2 and SC-3 patterns were written for the prints in this corpus. They are not general parsers.
- Nothing here is legal review. Agreement between tools is not legal correctness.

## 10. Reproduction

```
python -I tools/qualify.py <cache_root> <out_dir> --served <SERVED_DERIVATIVES.jsonl>
python -I tools/probe_truncation.py <cache_root> <out_dir>/QUALIFICATION_RECORDS.jsonl <probe_out.jsonl> 2000
python -I tools/build_subset.py <out_dir>/QUALIFICATION_RECORDS.jsonl <fetch_plan.json> records/SIGNATURE_COVERAGE.jsonl <out_dir>
```

Single process, no network, about ten minutes. Output is deterministic for a given cache and PyMuPDF version;
`SHA256SUMS` lists every file.

## 11. Files

| File | Content |
|---|---|
| `OPUS_INTEGRATION_REQUIREMENTS.md` | What to write, where, and the tests to add |
| `records/QUALIFIED_SUBSET.jsonl` | The qualified copies, one per row |
| `records/QUALIFICATION_RECORDS.jsonl` | Four-axis record for all 5,501 metadata records |
| `records/NOT_QUALIFIED_REGISTER.jsonl` | Reason for each copy in the plan that is not qualified |
| `records/SIGNATURE_COVERAGE.jsonl` | Copies with an embedded signature, and whether a byte range spans the file |
| `records/SUMMARY.json` | Counts by source group |
| `probes/` | Page-removal probe results for each tool version |
| `tools/` | `qualify.py`, `lib.py`, `build_subset.py`, `probe_truncation.py` |
