# V3A-11 corrective action: H-G1 evidence inventory (exact bytes, duplicates, line endings, work-identity recall)

Finding: **V3A-11** (Codex, P2, confirmed limitation; `DEFECTS.md` at `97af4ec9`). Branch `claude/v3a-11-hg1-inventory`
from base `eb33cf5b`. Commit: see the branch head (the commit that adds this file). Codex owns rerun and closure; this
record does not close the finding, and nothing under `V3-INDEPENDENT-ASSURANCE/` was modified.

## 1. Reproduction of Codex's adverse cases on the base

| Codex case | Result at `eb33cf5b` (Windows checkout, `core.autocrlf=true`) |
|---|---|
| Direct P1 `--check` fails on all four outputs (EVIDENCE E03) | Reproduced: `CHECK FAIL BINARY_REGISTER.jsonl,OBSERVATION_REGISTER.jsonl,LOCAL_DISPOSITION_RECONCILIATION.jsonl,P1_INVENTORY_SUMMARY.json` |
| Path-namespace SHA-256 indexing, digest-keyed dictionaries | Confirmed in `tree_index` and `jl`/dict comprehensions: duplicate keys overwrite silently; a 64-hex segment in a `text.txt` or `.meta.json` path is treated as a hash claim and may supply the binary's size (first path wins) |
| `O.A. 7/2024` vs `Original Application 7/2024` discarded by the type gate | Reproduced (`OA` vs `APPLICATION`), test `test_spelled_out_type_old_miss_new_link` |
| Devanagari digits do not parse | Reproduced (no key), `test_devanagari_digits` |
| ASCII party matcher drops a two-letter surname; accented initial is a boundary | Reproduced, `test_two_letter_surname`, `test_accented_initial_is_not_a_boundary` |

**Additional defect found while fixing.** The committed `P1_INVENTORY_SUMMARY.json` recorded the SHA-256 of the
**CRLF checkout rendering** of its three repo-held inputs, not of the committed bytes. Each old digest equals
sha256(committed blob with LF→CRLF):

| Input | Old (CRLF rendering) | Exact committed bytes |
|---|---|---|
| `SA_F1_DRAFT_DISPOSITIONS.json` | `ed55a6fa…bce6b` | `f4b8923c…3caeb` |
| `app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json` | `d7696dfb…2036e` | `22e50776…4d786` |
| `C13…/ACQUISITION_MANIFEST_C13.csv` | `0d296b1c…afdea` | `5614422d…044f6` |

The summary is regenerated with the exact-bytes digests (only these three lines change; the other three P1 outputs
are byte-identical). `docs/architecture/c16/CYCLE16_COMPLETION.json` also pins the CRLF rendering of
`OUTCOME_REGISTER.json` (`d7696dfb…`); it is outside this area and was **not** changed. No code reads it.

## 2. What changed

**Line endings** (`.gitattributes`): `-text` for every hash-pinned register class used by H-G1: `P1/*.jsonl`,
`P1/*.json`, the three P1 repo-held inputs, the seven route B producer input registers (the same rule as `43b6c75a`,
which is not an ancestor of `eb33cf5b`), `P2/LEGACY_PATH_RECONCILIATION.json(l)` and `P2/nomenclature/*.json`. No
blob changes; the 19 affected files were re-checked-out as LF. Enforced by `LineEndingPins` (git `check-attr` says
`unset` for every pinned path; no pinned file on disk holds CRLF).

**`P1/build_p1_inventory.py`** (outputs byte-identical apart from the three summary digests above):
- `Refused` exceptions with stable codes, exit 2: `REFUSED_DUPLICATE_KEY` for every keyed input (handover, the three
  generation-v5 registers, r2, SA-F1 by digest, C13 DOWNLOADED by digest, MKR-1 outcome by doc_id, local
  inventory ids, observations); `REFUSED_SAME_BYTES_TWO_IDENTITIES` and `REFUSED_IDENTITY_ON_TWO_BYTE_SETS` for the
  handover; `REFUSED_NOT_A_SHA256`.
- `REFUSED_CRLF_CHECKOUT`: repo-held inputs are read as exact bytes and a CRLF copy of an LF-pinned file is refused,
  not hashed as a different input.
- Role-aware `tree_index`: a digest segment in a text/sidecar path is a locator reference only and never supplies a
  size; `REFUSED_AMBIGUOUS_PATH_PIN` (two digests in one path), `REFUSED_PATH_DIGEST_CONTRADICTS_LFS`,
  `REFUSED_ORIGINAL_SIZE_DISAGREES`. Iteration is sorted.
- `--check` reports a reason per output (`OK`, `CRLF_CHECKOUT`, `DIFFERS`, `MISSING`); `--check-git <rev>` compares
  with the git blobs at `<rev>` (pinned retrieval, independent of checkout conversion).

**`P1/p1_hash_basis.py`** (new) and its outputs `P1_HASH_BASIS.jsonl`, `P1_HASH_BASIS_SUMMARY.json`,
`P1_PATH_BYTE_LEDGER.jsonl`: per binary, what establishes that the digest is the SHA-256 of the exact bytes:

| Basis | Binaries |
|---|---:|
| `EXACT_LFS_SHA256_AT_PIN` (LFS oid of an original path at `f8a46dfa`) | 3,203 |
| `PIN_BLOB_LEDGER_VERIFIED` (sha256 and git-blob sha1 of the bytes = path digest and pinned blob id): 1,617 via `LEGACY_PATH_RECONCILIATION`, 785 verified offline now from local content-addressed caches and recorded in `P1_PATH_BYTE_LEDGER.jsonl` | 2,402 |
| `LOCAL_PRODUCER_EXACT_BYTES` (generation-v5 producer digest; physical rehash available with `--local-root`) | 1,964 |
| `UNVERIFIED_PATH_CLAIM` (902 MKR2_ADMISSION_CANDIDATE, 5 PENDING_IDENTITY…): only a path segment names them; `P1_PINNED_READ.json` attests them in aggregate only, so they are **not** counted verified | **907** |

`--require-complete` fails closed (exit 1) while any binary lacks an exact-bytes basis. Refusals: ledger rows that
contradict the tree, their path digest or are not `BYTE_VERIFIED`; cache bytes contradicting the pin; register size
not equal to the pinned size; observation locators not at the pin; duplicate register rows; CRLF registers.
The summary also lists the **population omitted by the source-path constraint**: 33 byte-verified legacy originals
outside P1 (`data/raw/indiacode` 21, `data/raw/hc` 12, the same 33 Codex counted) and 15 LFS objects outside the two
pinned namespaces and outside P1 (`judgment_originals` 5, `judgment_sources` 1, `manual_sources` 8, one report). They
are recorded for scope disposition; no admission, relevance or identity decision is made.

**`P1/p1_pinned_read.py`**: optional `--ledger` writes the per-path byte proof (path, pinned blob id, sha256, size,
verdict) that `p1_hash_basis.py` accepts. Not run (network).

**`P2/nomenclature/work_identity.py`** (new matcher; `validate_against_generation.py` and its committed result are
unchanged): canonical case types (abbreviated and spelled-out forms, `No.` stripped, unknown types compared by
letters), any Unicode decimal digit, leading zeros and `No. .. of ..`, Indian-order and long date forms, folded
Unicode party tokens (2-letter tokens kept, either party order). Refusals: `AMBIGUOUS_REFUSED` (several records on the
strongest basis, or two bases pointing to different records), `DATE_CONFLICT_REFUSED` (same case number, different
date: a different order in the same case), no link on parties+date when the printed case numbers differ, and
`BasisRefused` for any filename-, path- or LLM-derived field. Links are `CANDIDATE_FOR_REVIEW` only.

**`P2/nomenclature/measure_work_identity.py`** (new) → `WORK_IDENTITY_RECALL.json` (aggregates only; per-item detail
stays on scratch). Population: the 4,247 judgment/order v1 records of the P1 inventory, each meta file verified against
the pinned tree blob id (4,344/4,344 verified). Fields used only with provenance `rule`/`crawler`; file names are never
read.

## 3. Recall and precision (pinned validator → new matcher)

Variant benchmark: each record re-expressed from its own recorded fields; the query must link back to it.

| Variant | Queries | Old recall | Old candidate precision | New recall | New precision | New refusals |
|---|---:|---:|---:|---:|---:|---|
| Control (as recorded) | 4,247 | 0.911 | 0.809 | 0.913 | 1.000 | 2 ambiguous; 368 no usable identifier |
| Type spelled out | 3,696 | 0.610 | 0.715 | 1.000 | 1.000 | – |
| Devanagari digits | 3,814 | 0.000 | – | 1.000 | 1.000 | – |
| `No. 000n of yyyy` | 3,814 | 0.613 | 0.720 | 1.000 | 1.000 | – |
| Long date form | 3,814 | 1.000 | 0.998 | 1.000 | 1.000 | – |
| Parties + date | 3,878 | 0.617 | 0.725 | 0.983 | 1.000 | 56 ambiguous |
| Parties swapped + date | 3,878 | 0.0003 | 0.04 | 0.983 | 1.000 | 56 ambiguous |
| Accents/case + date | 3,878 | 0.617 | 0.725 | 0.983 | 1.000 | 56 ambiguous |

Precision probe (case number shifted by one, same date and parties; nothing may link back): the old validator names
the origin record in **2,338 of 3,814** queries; the new matcher **0** (3,623 no link, 75 date-conflict refusals, 116
links to *other* records that really print the shifted number and that date). The benchmark's new-matcher precision of
1.000 is bounded by construction (truth is in the index); the probe is the meaningful precision evidence.

Real runs (no ground truth, counts only): records against each other: old 160 records with another candidate; new 2
links (parties+date), 6 date-conflict refusals, 4,239 no link. Local own-text identifiers (952 of 1,965 local items
carry a case number or date read from their text): 0 links old and new, consistent with Codex E05 (the populations
share no work on these identifiers). A zero result remains bounded by these methods.

## 4. Tests (all from the folder named)

| Command | Result |
|---|---|
| `P1> python -I test_p1_inventory.py` | 24 tests OK (6 builder refusals, 4 tree-index incl. the pre-fix size hazard, 1 compare, 10 hash-basis, 3 line-ending pins) |
| `P2/nomenclature> python -I test_work_identity.py` | 19 tests OK (5 Codex adverse cases with the pinned validator's miss shown, 10 refusals, 4 parsing) |
| `P2/nomenclature> python -I test_nomenclature.py` | 28 tests OK (pre-existing, unchanged) |
| `python -I P1/build_p1_inventory.py --paths <DATA>/v3-exec/paths.json --repo . --out <P1> --check` | `CHECK OK` (base: 4 FAIL); on the old CRLF checkout: `REFUSED_CRLF_CHECKOUT` |
| `… --check-git <this commit>` | `CHECK OK` |
| `python -I P1/p1_hash_basis.py --repo . --tree <pinned tree> --local-gen <generation-v5> --out <P1> --check` | `CHECK OK` without any cache; `--require-complete` exits 1 (907) |

## 5. Residual limits and open items

- **907 binaries (40.3 MB; C14 tier-1 extension 608, PHHC recovery 291, C5 7, curated SC 1) need a per-path byte
  proof.** Rerun `p1_pinned_read.py --ledger` for those paths (network read of our private dataset at `f8a46dfa`,
  ~40 MB, minutes), then `p1_hash_basis.py --ledger <file>`; `--require-complete` should then pass. Needs coordinator
  approval (no network was used here).
  **Done 2026-12-09 (coordinator).**
  - Authority: the standing HF instruction, which covers integrity verification by re-download at a pinned revision.
  - The read: `p1_pinned_read.py --ledger` read the whole wanted set, 5,010 files and 669,921,304 bytes, at `f8a46dfa`, into a fresh cache. It skipped 0 restricted files and needed 0 retries. All 5,010 files were verified. Every one of the 2,505 originals equals its content address, and 1,692 git-blob originals are byte-proven.
  - The ledger is committed as `P1/P1_PINNED_READ_LEDGER_f8a46dfa.jsonl`. It holds HF paths, blob ids, sha256 and sizes only.
  - Result: `p1_hash_basis.py --ledger P1/P1_PINNED_READ_LEDGER_f8a46dfa.jsonl --require-complete` (and `--check`) gives 8,476 binaries, all exact bytes:
    - LFS 3,203;
    - local producer 1,964;
    - pinned-blob ledger 3,309;
    - **not verified 0**.
  - P1 tests: 24 OK.
  - P1_HASH_BASIS outputs are regenerated. The runbook's `--check` command now also takes `--ledger P1/P1_PINNED_READ_LEDGER_f8a46dfa.jsonl`.
- Local custody (1,964) relies on the producer digest; Codex's E02 rehashed them independently. `--local-root` rehashes
  in place (≈1.9 GB read) when the coordinator provides the collection root.
- The work-identity benchmark measures recall against the variation classes Codex named; it cannot measure unknown
  variation (alternate numbering schemes across courts, transliteration, OCR errors). Case types outside the canonical
  table are compared by letters only. Real-population precision cannot be measured without adjudicated truth; links
  remain review candidates. The committed nomenclature validation (`NOMENCLATURE_VALIDATION_e4732b81.json`) is a
  filename-parse result and was not re-run; its stage is not held locally.
- Not changed: the P1 registers' content, route B, any HF state, `CYCLE16_COMPLETION.json`, Codex files.
- No pre-existing test failures were observed in the suites above. Heavy verification remaining: the 907-path pinned
  read (light) and an optional local rehash (≈1.9 GB, minutes).
