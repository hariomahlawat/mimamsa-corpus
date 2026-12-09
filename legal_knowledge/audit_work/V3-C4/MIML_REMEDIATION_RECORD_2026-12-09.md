# C4 remediation of the 14 MANUAL_DERIVED files (2026-12-09)

**Authority.** Owner standing direction of 2026-12-08: "Correct confirmed unauthorised disclosures through additive commits. Do not
rewrite Git history or enable a blanket regional exemption." Applied at the request of the Stream A coordinating session.

**Basis.** The C4 classification of the referral register (commit `408f507a` on `claude/v3-c4-miml-store-1bf3aa`;
`MIML_REFERRAL_DECISION_2026-12-09.md`, rule R2).

**Branch.** `claude/v3-c4-miml-remediation`, based on `eb33cf5b` (`claude/v3-integration`). The correction commit is `f848806c`.

This record holds counts, paths and hash prefixes only. No Manual wording appears here.

## What was changed

- **Scope:** only the 82 rule-R2 runs (Manual commentary, at least 12 words, under 0.60 alignment with any verified public text)
  in the 14 files. VERIFIED and UNRESOLVED runs, and all non-manual content, are byte-identical.
- **Replacement:** each run's words are replaced by
  `[MML locator <rendition> (orig sha256 <8>) p.<page> region <kind> - wording withheld C4 2026-12-09 span-sha256 <12>]`.
  - A run that crossed a structural character (quote, comma, newline, bracket, colon and so on) was replaced segment by segment,
    with `[cont.]` for the later segments, so CSV cells, JSON strings and code literals keep their structure.
  - In total, 195 segments were replaced.
  - The Manual's edition and authenticity remain unverified. The locator identifies the local rendition, not an authenticated
    edition.
- **Structure checks:**
  - every CSV has the same rows and the same cell count per row;
  - both JSON files parse;
  - `spec_forms.py` compiles;
  - the Markdown line count is unchanged.
- **No file was deleted.** None was wholly manual-derived.
- **Tool:** `c4_referral_tools/c4_remediate.py`.

## Verification (current private store: fingerprints sha256 `6067b552…`, strict index sha256 `42867fa5…`)

| Check | Before (`eb33cf5b`) | After (`f848806c`) |
|---|---|---|
| 12-word fingerprint matches | 941 in 93 files | **863 in 90 files** |
| new (path, fingerprint) findings | n/a | **0** |
| findings removed outside the 14 files | n/a | **0** |
| C4 runs re-derived | 1,266 | 1,184 (that is, 82 fewer) |
| MANUAL_DERIVED runs in the 14 files | 82 | **0** |
| Strict 9-gram gate (`--rev`, no `--allow-region`) | 152 files: SENTENCE 40, SHORT 112, failing 0 | **151 files: SENTENCE 36, SHORT 115, failing 0** |
| Strict: new paths, or paths with more words in runs | n/a | **none** |

The strict SHORT count rose by three because three files fell from SENTENCE to SHORT; no new file entered the class.

Result files are in the scratch folder: findings sha256 `5f4fbc6aaf7e…`, strict result sha256 `33f6fb95e598…`.

**Status of the 14 files after correction:**
- **No runs left (3):** `remediation-orchestrator.json`, `r187_evidence_dossier_cycle3.md`, `calibration_package.csv`.
- **UNRESOLVED (11):** the other 11 keep only their untouched R1/R3/R4 runs, so they are now UNRESOLVED_PROVENANCE at file
  level (the R4 statutory-location and R3 runs held open).

## Limits

1. **Short runs remain.** Strict 9-gram runs of 9–11 words remain in several of the files, notably `WS-C-MML/mml1_para_index.csv`
   (800 words in short runs). Under rule R2s those are UNRESOLVED, not cleared. If the owner wants short commentary runs treated as
   manual-derived, a further additive pass is needed.
2. **Rebuilding reintroduces the wording.** The generators of these files read Manual text:
   - `WS-C-MML/scripts/build_mml1_para_index.py`, `build_crosswalk*.py`, `build_procedure_crosswalk.py`;
   - `COORDINATION/CALIBRATION-01/build_calibration_package.py`;
   - the C12 forms-registry builders.

   Re-running them would put the wording back. They need a locator-only output mode before any rebuild.
3. **Tests.** The forms-registry and C13 A6 tests that compare outputs byte for byte, or pin input hashes, fail the same way (7
   failures) at the untouched base `eb33cf5b` in this environment. This change does not alter that result. Once those tests run
   where their inputs exist, the pinned hashes of the corrected files will need an additive update.

## Addendum (owner decision 1, 2026-12-09): per-run replacement record and locator precision

Owner: "Continue C4's additive correction of the 14 confirmed Manual-derived files. Preserve locators, source identities and historical provenance."

**`MIML_REMEDIATION_REPLACEMENTS_2026-12-09.csv`** has one row per replaced run: 82 rows, 14 files, 1,176 words. Each row gives:
- the file, and the line before correction;
- the run's word count and the reason code (`R2_MANUAL_COMMENTARY_NO_VERIFIED_PUBLIC_SOURCE`);
- the Manual rendition and its full original sha256;
- the page (or `n/a` for the unpaginated .doc renditions) and the candidate paragraph number;
- the region, the edition status (UNVERIFIED) and the replaced span's sha256 prefix;
- the commit that first added the file (historical provenance) and the commit that replaced the run.

No wording is recorded.

**Locator precision.** In `f848806c` the locators for runs in the `.doc` renditions (`MML 1.doc`: 70 runs; `MML vol 2(AR).doc-1.doc`: 3) read `p.1`. Those renditions have no pagination. This additive commit changes them:
- `.doc` runs now read `unpaginated para <n>`;
- all other locators gain `para <n>`.

The paragraph number is the nearest preceding numbered paragraph in the rendition: 80 of 82 found, the other 2 marked `n/a`. Each locator keeps its span sha256, so every replacement can be traced to its CSV row.

## Addendum: builders guarded against reintroducing the wording

`tools/legal_audit/miml_builder_guard.py` is now called at the start of each builder that writes a corrected file:

| Area | Builder | Output |
|---|---|---|
| WS-C-MML | `build_mml1_para_index.py` | `mml1_para_index.csv` |
| WS-C-MML | `build_crosswalk.py` | `mml_provision_crosswalk.csv` |
| WS-C-MML | `build_crosswalk_v2_cycle3.py` | `mml_provision_crosswalk_v2_cycle3.csv` |
| CALIBRATION-01 | `build_calibration_package.py` | `calibration_package.csv` |
| C12 | `build_forms_registry.py` | `FORM_FIELDS.csv`, outputs folder |
| C12 | `hf_verify_c12.py report` | `MARKING_HITS.csv` |
| C13-A6 | `build_a6.py` | `FORM_FIELDS_C13_v2.csv` |

How the guard behaves:
- **Default: hard refusal.** Any run that would write exits with code 3 and writes nothing.
- **`--check` runs still work.** They rebuild in memory and report drift by file name only. They now report drift on the corrected
  files, which is expected.
- **Override.** A write is possible only with `MIML_BUILDER_OVERRIDE_DECISION` set to an owner decision reference. Even then,
  every declared output is scanned on exit with the private 12-word fingerprints. If the store is missing or any fingerprint is
  found, the outputs are restored from HEAD and the run exits with code 3 (fail closed).

No PILOT-01, `r187` dossier, `page_image_checks_wsc`, `mml_edition_status` or `procedural_contradictions_cycle3` builder writes those
files; they are hand-authored or agent-authored.

`tests/test_miml_builder_guard.py` uses a synthetic repository and invented text. It covers:
- refusal;
- `--check` pass-through;
- fail-closed behaviour without a store;
- restore when a fingerprint is found;
- keeping clean output.
