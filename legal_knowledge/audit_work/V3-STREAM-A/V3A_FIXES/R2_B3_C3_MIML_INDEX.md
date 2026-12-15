# R2-B3/C3: MIML private index rebuild with authenticated pins (2026-12-10)

Branch `claude/v3-r2-b3-miml-index` from `305d045b` (consolidated replacement r1, which holds V3A-05's `miml_index_pin.py`, the
release gate and the fail-closed builder guard `399de8b3`). Work by the V3-C4 session (an agent), on the Stream A coordinator's
request under the owner's decisions of 2026-12-10. Not pushed; no Hugging Face write.

This record holds hashes, counts, paths and locators only: no Manual wording, no fingerprint or index material, no key.
`<STORE>` is the private MIML store; `<SCRATCH>` the local scratch folder; `<DATA>` the acquisition data folder.

Owner wording:
- **B3:** "Approve controlled rebuilding of the private MIML indexes and preparation of authenticated index pins. Complete
  administrator attestation through the authorised process. Preserve previous indexes."
- **C3:** "Approve adding D02/D04/D06 to the public comparison set after provenance verification, excluding editorial notes and
  restricted content."

## 1. C3: provenance of D02, D04, D06

Tool `R2_B3_C3/r2_b3_c3_public_inputs.py` (`--check` rebuilds and compares). Per-input evidence:
`R2_B3_C3/C3_INPUT_EVIDENCE_2026-12-10.csv` (sha256 `eb32d59c…`).

| Check | D02 Indian Tolls (Army and Air Force) Act 1901 | D04 Indian Soldiers (Litigation) Act 1925 | D06 TA Act Rules 1948 compilation |
| --- | --- | --- | --- |
| Raw PDF sha256 (re-hashed, size equal) | `e0c8604b…` 54,396 B | `25588347…` 265,008 B | `a45b0478…` 432,651 B |
| Source URL, retrieval time | India Code bitstream, 2026-12-09T14:21:13Z | India Code bitstream, 2026-12-09T14:21:18Z | India Code bitstream, 2026-12-09T14:21:23Z |
| Provenance JSON (sha, URL, time, HTTP 200, raw never modified) | PASS | PASS | PASS |
| Committed request log (one document request, 200, bytes, sha) | PASS | PASS | PASS |
| Host in `config/sources.yaml` `allowed_hosts`, https | PASS | PASS | PASS |
| Identity (short title, Act-number and heading markers on p.1-2) | PASS | PASS | PASS (caveat below) |
| Access marking (acquisition scan; fresh scan of the public text) | none; 0 terms | none; 0 terms | none; 0 terms |
| `config/restricted_material.json` (PDF sha, text sha, path) | not listed | not listed | not listed |
| In either Cycle 5 register (so not one of the 31 undocumented C5 copies) | no | no | no |
| **Result** | **PASS** | **PASS** | **PASS** |

**Editorial notes excluded** (only ever removes wording from the public side, so an error makes the gate stricter):
- India Code NOTES blocks (`c4_notes_lib`, rule N1): none present in any of the three.
- Page-foot editorial footnotes ("Subs. by…", "Ins. by…", "The Act has been extended…"): D02 46 lines, D04 45 lines removed.
  D06 has no footnote apparatus: its numbered page-end lines are Schedule text ("Chapter II shall be omitted"), kept as
  instrument wording; its in-rule "Note -" paragraphs are rule text, kept.
- Inline footnote reference numbers before `[` and `*`: D02 45, D04 27, D06 0.

Public texts (in `<SCRATCH>/miml-public-r2b3/acquired_r4/`, root `<PUBLIC_ACQ>`): D02 `a9a09959…`, D04 `e294a069…`,
D06 `02ef212a…`. Text tool: `pdftotext -layout` (version string recorded in the evidence CSV).

**D06 caveat (unchanged, for the legal reviewer):** r.1's short title names the Territorial Army (Amendment) Rules, 1964 and India
Code files the compilation under that record. Adding it to the comparison set says only that its wording is officially published.

**Comparison set:** `R2_B3_C3/PUBLIC_COMPARISON_SET_R2B3_2026-12-10.tsv` (sha256 `cdabad60…`) = the committed restricted-filtered
2026-12-09 TSV (`MIML_DISCLOSURE/PUBLIC_COMPARISON_SET.tsv`, 7,346 rows, byte-identical and unchanged) + 3 rows (classes
`INDIACODE_ACT_TEXT_EDITORIAL_NOTES_EXCLUDED` ×2, `INDIACODE_RULES_COMPILATION_EDITORIAL_NOTES_EXCLUDED`). 7,349 inputs.

## 2. B3: preservation and rebuild

**Preserved (byte copies, sha256 verified, nothing deleted or overwritten):**

| Store file (2026-12-09 build, no manifest existed) | Preserved as | sha256 |
| --- | --- | --- |
| `disclosure_index.json` | `disclosure_index.2026-12-09-r2.json` | `42867fa5bac6440bf3809a6f1de94d7c4e03e4e870543da5cb853e74e1bf94ff` |
| `fingerprints.json` | `fingerprints.2026-12-09-r2.json` | `6067b552a0b172ed9ceebff2a9f2024e5e64fea6146b4dfb1e62cb9f7da2be85` |

The earlier preserved versions (`*.2026-12-08-r1.json`, `disclosure_index.C4-built-2026-12-07.json`) are untouched.

**Rebuilt with the repository tools only** (the store was used only through them):

```
miml_leak_guard.py build        --public-manifest <TSV> --public-root PUBLIC_SET=<SCRATCH>/miml-public-r2 --public-root PUBLIC_ACQ=<SCRATCH>/miml-public-r2b3
miml_disclosure_check.py build-index  (same arguments)
```

Both wrote a `BUILT_BY_TOOL` manifest (tool commit `305d045b`, clean tool files) with per-rendition coverage and the recorded
public inventory (7,349 items; 0 excluded, since the restricted item was already filtered from the TSV).

| Artifact | Manifest sha256 (pinned) | Artifact sha256 | Entries | Renditions |
| --- | --- | --- | --- | --- |
| disclosure_index (9-word) | `aed37d25b4fc04f58244b3f9ae881d8e3b4e0c17a23e955588318c3660a71a52` | `1515ab03…` | 222,670 | 8 |
| fingerprints (12-word) | `940eb092293a9f115ae994198b402951e8e09bdafd6c38baeb26f989cc7cc8be` | `dc88373d…` | 247,717 | 8 |

Source inventory sha256 `6a4a7547…`; public inventory sha256 `e2307873…`. Disclosure index: 395,658 manual 9-grams, 222,670
surviving (BODY 208,004; APPENDIX_FORMS 11,376; GENERAL_INDEX 3,290). The three new inputs removed 2,656 (Acts) and 7,510
(TA Rules compilation) 9-grams.

## 3. Pins and strict checks

`config/miml/index_pins.json` now pins both manifests (hashes and counts only). `miml_index_pin.py verify`: both verified,
`BUILT_BY_TOOL`, `pin_source COMMITTED` (exit 0; it was `MIML_MANIFEST_MISSING`, exit 2, before).

| Check on the real store | Before (pin empty) | Now |
| --- | --- | --- |
| `miml_disclosure_check.py check --rev 305d045b` (strict 40-word) | 2 UNVERIFIED | **0 PASS**: 4,457 units, failing 0; diagnostic SENTENCE 39, SHORT 120 (159 files) |
| `miml_release_gate.py --tree <clean tree>` | 2 UNVERIFIED | **0 PASS** (both detectors pin-verified) |
| `miml_leak_guard.py scan` (tracked files, 12-word) | 2 UNVERIFIED | **1 FINDINGS**: verified; 221 findings = the known residue referred to C4 (not a new leak) |

Refusals still hold (synthetic stores): `tests/test_miml_disclosure_check.py`, `test_miml_leak_guard.py`,
`test_miml_release_gate.py`, `test_miml_store.py`, `test_miml_builder_guard.py`, `test_miml_app_access_parity.py`: **80 passed,
1 skipped** (empty index with empty or valid key, wrong index with its own manifest, canary pass/fail, pin mismatch). The skipped
test is the real-store fingerprint scan; run with the store set it **fails on the same known residue** (it asserts zero 12-word
shingles in tracked files). The B10 `CommittedPin` test was not touched; with `MIMAMSA_MIML_STORE` set it trips on the store's
folder name, which occurs in the pin format string itself (being fixed separately on `claude/v3-r2-b10-committedpin`).

**Attestation.** The tool's authorised process is a fresh `build` / `build-index` on the Admin build machine (which writes the
`BUILT_BY_TOOL` manifest) plus committing the printed pin entries; no separate Admin step exists in the tools. Both were done here
by an agent, not a person. If the owner wants a person's confirmation on record, the Admin can run, read-only, on the build machine:

```
python -I tools/legal_audit/miml_index_pin.py --root <STORE> verify
```

and check that both records say `verified: true`, `attestation: BUILT_BY_TOOL` and the two manifest hashes above, before the pin
commit is merged. It prints hashes and counts only.

## 4. 12-word classification counts on the replacement tree

Tool `R2_B3_C3/r2_b3_c3_counts.py`; result `R2_B3_C3/COUNTS_12WORD_305d045b_2026-12-10.json`. Population: the 159 C4 r3 register
rows read at `305d045b`. Each run keeps its C4 r3 rule (nothing reclassified). BEFORE = the preserved fingerprints the r3
classification used; AFTER = the new pinned fingerprints. All 159 files mapped to their r3 runs (0 unmapped; the 14 remediated
files map after removing their R2 runs). The BEFORE figures reproduce the C4 remediation record (863 matches, 1,184 runs).

| Measure | Before | After | Change |
| --- | --- | --- | --- |
| 12-word matches | 863 (VERIFIED 505, UNRESOLVED 358) | **842** (VERIFIED 484, UNRESOLVED 358) | −21 |
| 12-word runs | 1,184 (VERIFIED 732, UNRESOLVED 452) | **1,158** (VERIFIED 706, UNRESOLVED 452) | −26 (R1A 13, R1 13) in 8 files |
| MANUAL_DERIVED runs | 0 | 0 | – |
| Rows: VERIFIED / UNRESOLVED / MANUAL_DERIVED / no 12-word match | 38 / 52 / 0 / 69 | **37 / 52 / 0 / 70** | 1 row moved |

Moved row: `legal_knowledge/audit_work/C13-A1-OCR/inputs/TEXT_LAYER_USABLE_PAGES.jsonl` (VERIFIED → no 12-word match). As expected,
only VERIFIED runs left the residue: the new public texts are exactly the sources r3 had verified them against. No UNRESOLVED run
changed. The r3 register and decision files are unchanged.

## 5. Files

| File | Purpose |
| --- | --- |
| `config/miml/index_pins.json` | the two pins (changed) |
| `R2_B3_C3/r2_b3_c3_public_inputs.py` | C3 verification and public-text preparation |
| `R2_B3_C3/C3_INPUT_EVIDENCE_2026-12-10.csv` | per-input evidence |
| `R2_B3_C3/PUBLIC_COMPARISON_SET_R2B3_2026-12-10.tsv` | the comparison set the indexes were built from |
| `R2_B3_C3/r2_b3_c3_counts.py`, `COUNTS_12WORD_305d045b_2026-12-10.json` | step 4 |

## 6. For the owner
- The attestation was carried out by an agent through the tools; whether a person's verify run (section 3) is wanted is the
  owner's call.
- The D06 short-title caveat stays open for the legal reviewer.
- The 12-word residue (842 matches, 52 UNRESOLVED rows) remains with C4; the leak-guard scan stays at exit 1 until it is cleared.
