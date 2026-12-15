# R2: the 23 release originals MuPDF must repair (held copies)

Date: 2026-12-10. Branch `claude/v3-r2-held-damaged-pdfs`, based on the Stage 1 branch `claude/v3-stage1-mkr2d`
(`cec3d57c`). No network, no HF write, no corpus-scale run, nothing deleted. The mkr2c build tree and the private MIML
store were not changed; the store was not opened.

## 1. Owner decision and what was done

Owner decision (2026-12-10, "Recover, hold the rest"): the 23 release originals that MuPDF must repair (which would make
the corrected MIML release gate UNVERIFIED) are (a) replaced where a verified complete copy of the same judgment already
exists in the corpus, and (b) otherwise held out of this release until recovered, each recorded with its evidence and
recovery pathway. No blanket exemption, no gate change, nothing deleted.

Done here:

- A reviewed, versioned, committed register `app/kbuild/config/held_copies.json` (format
  `mimamsa-kbuild-held-copies/1`, sha256 `fcf582af7ca52bccf49fe7001f6c4d45834843d6410a5bea2ba9441652b01573`, LF bytes
  pinned by `-text`): 23 entries, each with doc_id, source sha256, bytes, page count claimed, source URL, recorded
  completeness, reason `HELD_SOURCE_DAMAGED_REPAIRED_XREF`, disposition, evidence references, the complete-copy mapping
  (where one exists) and the recovery pathway.
- The build consumes it at S2 (section 3). A new spec `app/kbuild/specs/mkr2e-0be2b74d.spec.json` pins it; the Stage 1
  plan and preflight now point at `mkr2e` (section 4).
- `reconcile_population.py` reports held documents with their reason (section 5).

Not changed: `tools/legal_audit/miml_release_gate.py`, the `miml_index_pin` / reconcile / eligibility tools, the C13
producer, `pdf_completeness.py`, any contract, oracle, fixture expectation or gate, any existing acceptance test.

## 2. The 23 copies

Source of the list: the read-only MuPDF census of `<BUILD>/v3mkr2/corrected-r3/build/B-20261208-mkr2c-78d21136/S8/bundle/originals`
(`<SCRATCH>/v3r2_stage1/mupdf_census_mkr2c.json`: OK 5,129, REPAIRED_XREF 23). Re-checked here: every listed file
hashes to its name, its size is the register's, and MuPDF 1.26.6/1.26.11 reports `is_repaired` for all 23. Per-copy
facts come from the mkr2c bundle `data/documents.jsonl` (no text read). Every copy was recorded from the third-party
AWS Open Data mirror (`source_system aws-open-data:indian-high-court-judgments`, host
`indian-high-court-judgments.s3.ap-south-1.amazonaws.com`, path `data/pdf/year=<y>/court=7_26/bench=dhcdb/<CNR>_1_<date>.pdf`);
none from an official court host. All 23 doc_ids are in the Stage 1 selection (`mkr2-2a9eeef4.doc-ids.txt`).

"Class now" is `pdf_completeness.classify` at this commit (V3A-07 rule; read only). "Recorded" is
`source_copy.completeness` in the mkr2c bundle.

| # | doc_id | Case; CNR; order date | sha256 (first 12) | Bytes | Pages claimed | Recorded | Class now | Complete copy in corpus | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | hc-delhi-2010-w-p-c-274-2009-dlhc010077842009-1-2010-09-13 | W.P.(C)/274/2009; DLHC010077842009; 2010-09-13 | `584dac5bd4f1` | 222,609 | 33 | NOT_CHECKED | UNDETERMINED (STARTXREF_BEYOND_REVISION) | none recorded | HELD_PENDING_RECOVERY |
| 2 | hc-delhi-2025-w-p-c-1019-2025-dlhc010029062025-1-2025-08-05 | W.P.(C)/1019/2025; DLHC010029062025; 2025-08-05 | `ef700c5dc063` | 860,056 | 17 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 1171 0) | `ce55eaab30f4` (1,687,604 B, 17 pp; served under 6 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 3 | hc-delhi-2025-w-p-c-10779-2025-dlhc010490312025-1-2025-07-25 | W.P.(C)/10779/2025; DLHC010490312025; 2025-07-25 | `31e7ddead4a8` | 257,704 | 8 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 38 0) | none recorded | HELD_PENDING_RECOVERY |
| 4 | hc-delhi-2025-w-p-c-11223-2025-dlhc010513192025-1-2025-07-31 | W.P.(C)/11223/2025; DLHC010513192025; 2025-07-31 | `610c2bfd2e71` | 999,304 | 3 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 139 0) | none recorded | HELD_PENDING_RECOVERY |
| 5 | hc-delhi-2025-w-p-c-11227-2025-dlhc010513232025-1-2025-07-31 | W.P.(C)/11227/2025; DLHC010513232025; 2025-07-31 | `33811c34df74` | 540,608 | 8 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 321 0) | none recorded | HELD_PENDING_RECOVERY |
| 6 | hc-delhi-2025-w-p-c-11300-2025-dlhc010513972025-1-2025-07-31 | W.P.(C)/11300/2025; DLHC010513972025; 2025-07-31 | `7fbf3e5736d1` | 1,245,032 | 8 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 323 0) | none recorded | HELD_PENDING_RECOVERY |
| 7 | hc-delhi-2025-w-p-c-11442-2025-dlhc010522202025-1-2025-08-01 | W.P.(C)/11442/2025; DLHC010522202025; 2025-08-01 | `1ec6da41fcaa` | 241,666 | 4 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 188 0) | none recorded | HELD_PENDING_RECOVERY |
| 8 | hc-delhi-2025-w-p-c-1279-2025-dlhc011044222024-1-2025-08-05 | W.P.(C)/1279/2025; DLHC011044222024; 2025-08-05 | `03439ba04b14` | 671,690 | 17 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 1171 0) | `ce55eaab30f4` (served under 6 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 9 | hc-delhi-2025-w-p-c-13403-2025-dlhc010633642025-1-2025-09-01 | W.P.(C)/13403/2025; DLHC010633642025; 2025-09-01 | `b0e55ad712c2` | 788,410 | 8 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 38 0) | none recorded | HELD_PENDING_RECOVERY |
| 10 | hc-delhi-2025-w-p-c-13409-2025-dlhc010634592025-1-2025-09-01 | W.P.(C)/13409/2025; DLHC010634592025; 2025-09-01 | `fdd7c7ab9012` | 1,135,506 | 8 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 313 0) | none recorded | HELD_PENDING_RECOVERY |
| 11 | hc-delhi-2025-w-p-c-13815-2025-dlhc010663582025-1-2025-09-24 | W.P.(C)/13815/2025; DLHC010663582025; 2025-09-24 | `b2698d44f4d8` | 53,274 | 1 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 21 0) | none recorded | HELD_PENDING_RECOVERY |
| 12 | hc-delhi-2025-w-p-c-1472-2025-dlhc010050772025-1-2025-08-05 | W.P.(C)/1472/2025; DLHC010050772025; 2025-08-05 | `50ed026f70e7` | 393,194 | 17 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 1171 0) | `ce55eaab30f4` (served under 6 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 13 | hc-delhi-2025-w-p-c-14906-2025-dlhc010732812025-1-2025-09-25 | W.P.(C)/14906/2025; DLHC010732812025; 2025-09-25 | `b76d5486dbea` | 196,584 | 9 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 40 0) | none recorded | HELD_PENDING_RECOVERY |
| 14 | hc-delhi-2025-w-p-c-16646-2024-dlhc010881022024-1-2025-07-17 | W.P.(C)/16646/2024; DLHC010881022024; 2025-07-17 | `b17da38647e0` | 1,048,576 | 35 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 2398 0) | `e1eafb46003e` (1,806,406 B, 35 pp; served under 31 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 15 | hc-delhi-2025-w-p-c-1885-2025-dlhc010071512025-1-2025-08-05 | W.P.(C)/1885/2025; DLHC010071512025; 2025-08-05 | `fd7076a43faa` | 802,816 | 17 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 1171 0) | `ce55eaab30f4` (served under 6 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 16 | hc-delhi-2025-w-p-c-1907-2025-dlhc011067402024-1-2025-08-05 | W.P.(C)/1907/2025; DLHC011067402024; 2025-08-05 | `3416aeebaa66` | 1,519,616 | 17 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 1171 0) | `ce55eaab30f4` (served under 6 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 17 | hc-delhi-2025-w-p-c-2011-2025-dlhc010076222025-1-2025-08-05 | W.P.(C)/2011/2025; DLHC010076222025; 2025-08-05 | `2e14a2a0aafd` | 1,445,888 | 17 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 1171 0) | `ce55eaab30f4` (served under 6 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 18 | hc-delhi-2025-w-p-c-2318-2025-dlhc011080072024-1-2025-07-17 | W.P.(C)/2318/2025; DLHC011080072024; 2025-07-17 | `b4320988beeb` | 524,288 | 8 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 312 0) | none recorded | HELD_PENDING_RECOVERY |
| 19 | hc-delhi-2025-w-p-c-3004-2025-dlhc011098562024-1-2025-07-17 | W.P.(C)/3004/2025; DLHC011098562024; 2025-07-17 | `9f299cc2467f` | 720,896 | 35 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 2398 0) | `e1eafb46003e` (served under 31 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |
| 20 | hc-delhi-2025-w-p-c-3525-2025-dlhc010148212025-1-2025-08-07 | W.P.(C)/3525/2025; DLHC010148212025; 2025-08-07 | `c038752cf4da` | 466,944 | 9 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 332 0) | none recorded | HELD_PENDING_RECOVERY |
| 21 | hc-delhi-2025-w-p-c-4596-2022-dlhc010111202022-1-2025-08-27 | W.P.(C)/4596/2022; DLHC010111202022; 2025-08-27 | `9809fac1c661` | 745,384 | 12 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 545 0) | none recorded | HELD_PENDING_RECOVERY |
| 22 | hc-delhi-2025-w-p-c-7153-2025-dlhc010329542025-1-2025-08-28 | W.P.(C)/7153/2025; DLHC010329542025; 2025-08-28 | `b602cdf555e0` | 217,088 | 1 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 81 0) | none recorded | HELD_PENDING_RECOVERY |
| 23 | hc-delhi-2025-w-p-c-990-2025-dlhc011027202024-1-2025-08-05 | W.P.(C)/990/2025; DLHC011027202024; 2025-08-05 | `ce6748620bee` | 917,504 | 17 | TRUNCATED_AT_SOURCE | TRUNCATED (INDIRECT_OBJECT 1171 0) | `ce55eaab30f4` (served under 6 doc_ids) | COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS |

Full sha256 values are in the register (`app/kbuild/config/held_copies.json`), in this order (sorted by doc_id).

**Summary: 9 have a verified complete copy of the same judgment in the corpus; 14 are held pending recovery**
(13 of F-2's 22 plus W.P.(C) 274/2009).

### 2.1 Mapping to complete copies (the 9)

| Complete copy | Bytes / pages | Class now (this commit) | Held copies that are strict byte prefixes of it | Served under (mkr2c bundle; all in the Stage 1 selection) |
| --- | --- | --- | --- | --- |
| `ce55eaab30f497c4d5e55f8af4d6f074ddca2789971d438a2467c772ae541e06` | 1,687,604 / 17 | COMPLETE_TAIL; final xref VERIFIED; signature ranges consistent; MuPDF VERIFIED (no repair, 17 pages) | #2, #8, #12, #15, #16, #17, #23 (all 2025-08-05) | 6 doc_ids: W.P.(C) 13731/2024, 2524/2025, 2732/2025, 804/2025, 821/2025, 824/2025 |
| `e1eafb46003e5324578fe7f60d20008d799b11852d7a60388ad5d2e29d8d8eba` | 1,806,406 / 35 | COMPLETE_TAIL; same checks VERIFIED (35 pages) | #14, #19 (both 2025-07-17) | 31 doc_ids (listed in the register entry) |

The evidence that each is the same judgment and complete is the existing record, not new work here:
`RECOVERY/TRUNCATED_RECOVERY_REGISTER.md` section 5 (strict byte prefix; the `/ByteRange` total of every prefix equals
the complete size; the held copy's case number is on the common judgment's cover text with the same order date; every
page's PDFium text is equal), and the copy links written to HF `stream-a-mkr2` `fc51640c`
(`RECOVERY/HF_WRITE_RECORD_copylinks_2026-12-08.md`, relation `COMPLETE_COPY_OF_SAME_WORK`,
`EXTRACTED_BYTE_AND_IDENTITY_CHECKED`: automated, not a human or legal review). This commit adds only the re-check
that both complete copies pass the current (V3A-07) rule including MuPDF without repair, and are not in the census's
23.

The complete copies are already served under their own doc_ids. Identities are **not merged**: the held doc_id is not
rebound to the complete copy, and the complete copy's doc_ids are untouched. Whether the held doc_id should later be
served by the complete copy (an alternate-copy record) stays the item-review decision named in the recovery register
section 7, item 2.

For the other 14, no verified complete copy is recorded anywhere in the corpus: the recovery register (section 6) found
none for the 13, and for W.P.(C) 274/2009 the mkr2c bundle holds no other copy of that case and date, and C11
`JUDGMENT_IDENTITY_REGISTER.csv` records `SOLE_COPY_OF_JUDGMENT`.

### 2.2 W.P.(C) 274/2009: why F-2 missed it

Re-checked with `pdf_completeness.classify` (read only, this commit): **UNDETERMINED, `STARTXREF_BEYOND_REVISION`**.

- The file (222,609 bytes) has two revisions. The first is consistent: its `startxref` names offset 217889, where its
  xref table is. The second, an incremental update, ends cleanly with `startxref ... %%EOF` and nothing after it.
- The second revision's `startxref` names offset **230418, beyond the end of the file**. Its actual xref section is at
  offset 222224 (8,194 bytes earlier), and every entry in it points at the matching object header. So all objects are
  present and indexed; only the final pointer is wrong. MuPDF cannot follow it and rebuilds the xref (repair); PDFium
  opens 33 pages.
- **Why F-2 did not flag it.** mkr2c's S2 ran the original F-2 rule (recorded `completeness_rule`: "TRUNCATED when ...
  the bytes after its last %%EOF ... begin PDF body syntax"). That rule reads only the bytes after the last `%%EOF`,
  which here are empty, so the copy was not flagged and kept `NOT_CHECKED`. F-2's report likewise counted only the 22
  with an unterminated tail.
- The stricter V3A-07 rule (in this base) does verify the final xref, and gives UNDETERMINED here, not TRUNCATED,
  because there is no evidence of missing bytes. By design UNDETERMINED is reported only
  (`pdf_completeness_undetermined_not_flagged`) and the record is unchanged. It would therefore have been bundled in
  mkr2d and would have reached the corrected gate. That is why the owner decision covers it and it is held here.
- Whether this is a producer error in the court's file or damage in transfer is not established. Its sha256 matches
  the corpus manifests and the GitHub raw-data mirror (C10 `COPY_EQUIVALENCE_REGISTER.csv`); no HEAD was sent to the
  mirror for it.

## 3. Mechanism

How the build already excludes with a reason: S2 (`real_corpus.convert_canonical`) drops documents with a recorded
reason (`PDF_UNOPENABLE`, ...) into `report.canonical.dropped`, and `reconcile_population.py` requires every unbundled
selected document to carry a recorded reason. Holding reuses that place and that accounting, with a separate list so
the existing `dropped` semantics (and the recovery tools that read `dropped` as unopenable) are unchanged:

- **Register** `app/kbuild/config/held_copies.json`, module `mimamsa_kbuild/held_copies.py`. Exact keys; reason from a
  closed set; disposition `COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS` (complete copy sha256, `served_under_doc_ids`,
  evidence required; the complete copy may not be the held sha256, may not be served under the held doc_id and may not
  itself be held) or `HELD_PENDING_RECOVERY` (no complete copy); non-empty evidence and recovery; sorted, one entry per
  doc_id. Anything else refuses `BUILD_HELD_REGISTER`.
- **Pin.** The spec pins it as the `config_sha256` of tool `mimamsa_kbuild.held_copies` (the `page_rederive` pattern).
  Naming the tool without a valid pin refuses `BUILD_INPUT_UNPINNED`. A spec without the tool holds nothing (earlier
  specs, including `mkr2d`, are unaffected).
- **S0** (`context_issues`) loads it from the repository and refuses a hash that is not the pin
  (`BUILD_PIN_MISMATCH`), a missing file or a malformed register. `SPEC_REPORT.json` records `held_copies_sha256`.
  The dry run reports it (entries, entries in the selection, by reason and disposition).
- **S1** adds it to `INVENTORY.json` `local_inputs` (`held_copies`), so it is bound into the build-input digest and the
  stage manifests, and refuses a hash that is not the pin. (It is also under `app/kbuild/config/`, which the
  `code:kbuild` inventory group already digests.)
- **S2** (`convert_real`) re-checks the cached register against the pin, parses it and passes it to
  `convert_canonical`. After the original's bytes are verified against the manifest sha256, a document whose
  **(doc_id, sha256)** pair is listed is not converted: no v1 record, derivative, original, candidate or text. It is
  listed in `report.canonical.held` (doc_id, sha256, bytes, reason, disposition, complete-copy sha256), with
  `held_by_reason` and `held_register` (register sha256, entries, matched, and the entries that matched nothing). A
  different sha256 of the doc_id, or the sha256 under another doc_id, is not held. An unlisted copy is never held,
  whatever its condition. These are S2 outputs (`CONVERTED.json`, `VALIDATION.json` conversion), hashed into the S2
  manifest.

Nothing about the gate changed: it still sees every original that is bundled, and an unlisted repaired PDF still
reaches it (test below). The P4 gate PDF scan (`422c2feb`) is not in this base; it is what turns a bundled repaired
PDF into UNVERIFIED.

**Re-admission.** A recovered copy has a different sha256, so the register does not hold it: it flows through S2 like
any other copy and must then pass F-2 and the gate on its own. The stale register entry is reported in
`held_register.not_matched` until the register is revised. Recovering under the same doc_id needs a governed corpus
change (new original, old sha256 kept as an alias; a manifest addition may not restate a base doc_id, so this is a
new canonical pin or a new doc_id: a corpus decision, not made here).

## 4. Spec and plan

New spec `app/kbuild/specs/mkr2e-0be2b74d.spec.json` (canonical spec sha256
`9bf171e3d3c6ad3af2d7f13b90cda38dd86fbef3ef3e2a577754568dee3b7120`). Diff against `mkr2d-0be2b74d.spec.json`:

```
-  "build_id": "B-20261210-mkr2d-0be2b74d",
+  "build_id": "B-20261210-mkr2e-0be2b74d",
+   {
+    "commit": null,
+    "config_sha256": "fcf582af7ca52bccf49fe7001f6c4d45834843d6410a5bea2ba9441652b01573",
+    "name": "mimamsa_kbuild.held_copies",
+    "version": "1"
+   },
-  "output_dir": "build/B-20261210-mkr2d-0be2b74d",
+  "output_dir": "build/B-20261210-mkr2e-0be2b74d",
-   "release_id": "R16-mkr2d-0be2b74d-20261210-e4f768c7",
+   "release_id": "R16-mkr2e-0be2b74d-20261210-e4f768c7",
```

Unchanged: the fetch plan (`mkr2d-0be2b74d.fetch.json`, `e4f768c7…`), selection (5,471), HF pins, the three producer
generations, restricted register, page-rederive pin, resources, stages, `release_sequence` 4 (`mkr2d` was never
built; the importer refuses only an older-or-equal sequence on a site). The release id keeps the plan-sha suffix
convention. `mkr2d-0be2b74d.spec.json` is kept as it was.

`STAGE1/STAGE1_BUILD_PLAN.md`: section 1 table (spec, ids, held-copies pin), new section 1.3, and the step 4/6
commands and ids now use `mkr2e`; step 4 expects 23 held, step 6 expects `HELD_AT_S2` 23. `STAGE1/stage1_preflight.py`:
`SPEC` points at the `mkr2e` spec (the plan path is unchanged).

Validation (no corpus-scale run):

| Check | Result |
| --- | --- |
| `python -m mimamsa_kbuild build --spec app/kbuild/specs/mkr2e-0be2b74d.spec.json --fetch-plan app/kbuild/specs/mkr2d-0be2b74d.fetch.json --out-root <SCRATCH>/dryroot --dry-run` | exit 0; `spec_issues: []`; 5,471 documents; 3 producer generations; `held_copies`: 23 entries, 23 in the selection, `HELD_SOURCE_DAMAGED_REPAIRED_XREF` 23, dispositions 9 / 14; stages S0-S9 to run; nothing written |
| S0 stage function alone (scratch output) | `spec_issues: []`; `fetch_plan_sha256` `e4f768c7…`, `page_rederive_config_sha256` `b596db98…`, `held_copies_sha256` `fcf582af…` |
| Register vs census and bundle (read only) | sha256 set = the census's 23; each file hashes to its name and size; MuPDF `is_repaired` 23 of 23; each held sha256 is the source of exactly one bundled doc_id; no bundled record names a held sha256 as an alternate copy |

## 5. Population reconciliation

`P2/mkr2/corrected/reconcile_population.py` (extended minimally): a selected document listed in
`report.canonical.held` gets state `HELD_AT_S2:<reason>` (with its sha256 in `not_served`), and the record adds
`held_at_s2` and `held_register` (only when the build has a register, so earlier builds reconcile exactly as before).
A held document that is bundled, or whose held original is in `S8/bundle/originals` by any path, is
`HELD_BUT_BUNDLED` and the tool exits 1, as it does for `NOT_BUNDLED_UNEXPLAINED`. Re-run on the mkr2c build: the
same JSON content as the committed `POPULATION_RECONCILIATION.json` (5,471 = 5,458 served + 13 not served).

Expected for the `mkr2e` build: 5,471 selected = served + 12 `DROPPED_AT_S2:PDF_UNOPENABLE` + 23
`HELD_AT_S2:HELD_SOURCE_DAMAGED_REPAIRED_XREF` + any C16 quarantines.

## 6. Recovery pathway per copy

For all 23 the re-admission rule is the same: a **new copy with a different sha256** that passes F-2
(`pdf_completeness.classify` COMPLETE_TAIL, which includes MuPDF opening it without repair), preserved as a new
original through the governed HF route with documented provenance (official URL, retrieval date; the held sha256
kept as an alias, never overwritten or deleted). Downloads from the court's own site are an **owner action**: the
Delhi High Court and eCourts judgment searches are CAPTCHA-gated per project records and off the crawler allow-list;
nothing may be automated and no CAPTCHA bypassed.

| # | Case (CNR; order date) | Pathway | Acceptance (in addition to the rule above) |
| --- | --- | --- | --- |
| 2, 8, 12, 15, 16, 17, 23 | W.P.(C) 1019, 1279, 1472, 1885, 1907, 2011, 990 of 2025 (2025-08-05) | None needed for the judgment: complete copy `ce55eaab…` served under 6 doc_ids. Optional owner download per doc_id | byte prefix of the official copy; size 1,687,604 if byte-identical to `ce55eaab…` |
| 14, 19 | W.P.(C) 16646/2024, 3004/2025 (2025-07-17) | None needed for the judgment: complete copy `e1eafb46…` served under 31 doc_ids. Optional owner download | as above, 1,806,406 |
| 3 | W.P.(C) 10779/2025 (DLHC010490312025; 2025-07-25) | Owner manual download, Delhi HC site or eCourts by CNR | size 1,367,722 (`/ByteRange`); held copy is a byte prefix |
| 4 | W.P.(C) 11223/2025 (DLHC010513192025; 2025-07-31) | as above | 1,491,245 |
| 5 | W.P.(C) 11227/2025 (DLHC010513232025; 2025-07-31) | as above | 1,622,493 |
| 6 | W.P.(C) 11300/2025 (DLHC010513972025; 2025-07-31) | as above | 1,622,746 |
| 7 | W.P.(C) 11442/2025 (DLHC010522202025; 2025-08-01) | as above | 1,535,623 |
| 9 | W.P.(C) 13403/2025 (DLHC010633642025; 2025-09-01) | as above | 1,372,932 |
| 10 | W.P.(C) 13409/2025 (DLHC010634592025; 2025-09-01) | as above | 1,618,564 |
| 11 | W.P.(C) 13815/2025 (DLHC010663582025; 2025-09-24) | as above | 1,346,828 |
| 13 | W.P.(C) 14906/2025 (DLHC010732812025; 2025-09-25) | as above | 1,377,128 |
| 18 | W.P.(C) 2318/2025 (DLHC011080072024; 2025-07-17) | as above | 1,614,550 |
| 20 | W.P.(C) 3525/2025 (DLHC010148212025; 2025-08-07) | as above | 1,632,046 |
| 21 | W.P.(C) 4596/2022 (DLHC010111202022; 2025-08-27) | as above; one official copy also covers the dropped W.P.(C) 3631/2022 (common judgment, recovery register section 6) | 1,669,025 |
| 22 | W.P.(C) 7153/2025 (DLHC010329542025; 2025-08-28) | as above | 1,474,649 |
| 1 | W.P.(C) 274/2009 (DLHC010077842009; 2010-09-13) | as above. Optionally, with owner approval, one metadata-only HEAD on the recorded mirror URL to see whether the mirror object changed (not done) | no `/ByteRange`; the cover shows the case number and date; page text agrees with the held copy's 33 pages |

Each register entry carries its own pathway text and evidence references.

## 7. Tests

New, with planted negatives:

- `app/kbuild/tests/test_r2_held_copies.py` (20 tests):
  - a held (doc_id, sha256) is not converted or bundled (no record, original, text, derivative or candidate), is
    listed in `held` with its reason, and every other record is byte-identical to the conversion without a register;
  - a different sha256 of the same doc_id is bundled (`not_matched` reports the stale entry), and the held sha256
    under another doc_id is not held;
  - an **unlisted repaired-xref PDF** (the W.P.(C) 274/2009 shape: complete update, final `startxref` past the end;
    PDFium opens, MuPDF `is_repaired`, classify UNDETERMINED `STARTXREF_BEYOND_REVISION`) is converted and its original
    bundled unchanged: never silently held;
  - no register: report and outputs identical to before;
  - a complete-copy entry holds only its own doc_id; the complete copy's doc_ids stay;
  - 12 malformed-register cases refuse `BUILD_HELD_REGISTER`; a pin mismatch, a one-byte register edit, a missing
    file and a tool named without a pin refuse; on the fixture spec with a held pin, S0 accepts and S1 binds the
    register into `local_inputs`, and a tampered register refuses at S0 and at S1 (`BUILD_PIN_MISMATCH`);
  - the committed register (23 entries, 9 / 14, 22 TRUNCATED_AT_SOURCE, both complete copies, all doc_ids in the
    selection, LF bytes) and the `mkr2e` spec agree; `mkr2d` pins nothing; the specs differ only by ids and the pin.
- `P2/mkr2/corrected/test_reconcile_population.py` (4 tests): held counted with reason; held but bundled fails; held
  bytes shipped by another path fail; an unexplained gap still fails and no register adds no keys.

Runs (`<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider`, `PYTHONPATH` = `app/kbuild`, `app/contract`,
`app/importer`; basetemp in the session scratch):

| Command | Result |
| --- | --- |
| `tests/test_r2_held_copies.py` (from `app/kbuild`) | 20 passed |
| `legal_knowledge/audit_work/V3-STREAM-A/P2/mkr2/corrected/test_reconcile_population.py` | 4 passed |
| full kbuild suite `tests` (from `app/kbuild`) | 415 passed, 1 skipped (611 s), exit 0; includes the 20 new tests (base has no `held_copies` tests; no existing test changed) |

## 8. Assumptions (fail closed)

1. All 23 are held, including the 9 with a complete copy: "replaced" is satisfied by the complete copy already being
   served under its own doc_ids; rebinding the held doc_ids to it would merge identities, which the decision excludes.
2. Matching is on the verified bytes (after the manifest hash check), so a register entry can never hold bytes that
   differ from the listed sha256.
3. W.P.(C) 274/2009 is held under the same reason code as the 22, because the decision covers "the 23 release
   originals that MuPDF must repair"; its evidence states the different defect (wrong final `startxref`, no missing
   bytes shown).
4. The release sequence stays 4 because `mkr2d` was never built.
5. Held documents are kept out of `dropped` (a separate `held` list): existing readers of `dropped`
   (`build_recovery_register.py` treats every `dropped` row as `PDF_UNOPENABLE`) keep their meaning.

## 9. Open items

- The producer generation `ae63b116` was not read here. The mkr2c bundle's `corpus-v2` names none of the 23 sha256
  values, and D-3 r2 changed G06 bindings only, but if a generation ever admits a held sha256, S2 does not hold the C16
  path. The population tool's `S8/bundle/originals` check would then fail the reconciliation (`HELD_BUT_BUNDLED`).
- The 14 manual recoveries (owner action), and the item-review decision on serving the 9 held doc_ids from their
  complete copies.
- The P4 gate scan (`422c2feb`) must be integrated with this branch for the gate to check the remaining originals.

## For Codex

- **Claims to re-verify.**
  1. `held_copies.json` sha256 = the `mkr2e` spec pin `fcf582af…`. Its 23 sha256 values = the census's `not_ok`.
  2. For each entry, the mkr2c bundle `documents.jsonl` row (doc_id ↔ `source_copy.sha256`, bytes, `page_count`,
     `source_url`, `completeness`) matches.
  3. The 9 complete-copy mappings match `RECOVERY/TRUNCATED_RECOVERY_REGISTER.jsonl` (`verified_complete_copy`) and
     `v3a_2026-12-08_copy_links.jsonl`.
  4. `pdf_completeness.classify` gives UNDETERMINED `STARTXREF_BEYOND_REVISION` for `584dac5b…` and COMPLETE_TAIL for
     `ce55eaab…` / `e1eafb46…`.
- **Adverse cases worth adding independently.**
  - A register listing a doc_id with the sha256 of a *different* selected document: neither should be held.
  - A register whose entries are re-ordered or carry a trailing space: different bytes, so a pin mismatch.
  - A spec naming the tool with `config_sha256: null`: must refuse at S0, not silently hold nothing.
  - A build whose generation admits a held sha256: the C16 path is not held by S2; the reconciliation must fail.
  - Run the P4 gate (`422c2feb`) on a release tree built from this branch with one held entry removed: the gate must
    be UNVERIFIED again.
- **Code to read.** `app/kbuild/mimamsa_kbuild/held_copies.py`, the `held` block in `real_corpus.convert_canonical`,
  the four `held_copies` hooks in `stages.py` (`context_issues`, `s0_spec`, `collect_inventory`, `convert_real`), the
  dry-run block in `cli.py`, and `reconcile_population.py`.
- **Not touched.** `tools/legal_audit/miml_release_gate.py`, `miml_index_pin` / reconcile / eligibility tools, the C13
  producer, `pdf_completeness.py`, existing tests and oracles.
