# V3A fixes, area D3_SUCCESSOR_R2: D-3 successor regenerated under the owner decisions of 2026-12-09

Status: local generation ready for the coordinator's HF write; evidence submitted for Codex's independent rerun. No
finding is marked closed. Nothing under `V3-INDEPENDENT-ASSURANCE/` was changed. No HF write, no push.

- **Findings addressed:** V3A-02 (producer side: G06 binds the served derivative; the generation now carries the
  producer-scoped rule set). V3A-15 is **not** fixed here; its fix (`2e681358`) was only run read-only on this
  generation's new transport archive, as the coordinator asked (exit 0).
- **Branch:** `claude/v3-streamA-d3-successor-r2`, base **`019c769c`** (`claude/v3-streamA-d3-successor`).
- **Commits:** `b0d624a7` (tool: route B 1.2.1, checks, comparison, tests; the producer commit the generation names),
  then the evidence/report commit that adds this file (SHA in the coordinator report).
- Full technical record: `D3/D3_SUCCESSOR_REPORT.md` section 13 (additive); evidence in `D3/R2/`.

## 1. Owner decisions applied

| Q | Answer | Change |
|---|---|---|
| Q1 | A (113 only) | none needed; the generation keeps 113 rule-2.0 revisions |
| Q2 | B, `streama-route-b-admission` 1.2 | producer `RULE_SET_V12`, revision reason text, `d3_successor_checks.RULE_SET_D3`, `d3_compare_generations.RULE_SET_D3`; tool version 1.2.1 and id date 20261209, so the new generation cannot reuse the withdrawn `ef6a2cc9` id |
| Q3 | B, proposal only | `D3/CONTRACT_2_2_PROPOSAL.md`; contract 2.1 code and schemas untouched |
| Q4 | A | fences verified (`D3/R2/d3r2_fence_check.py`); target branch `stream-a-mkr2` only |

Also: `P2/hf_branch_write.py` gains batch `d3r2_2026-12-09` (git-held files in `D3/R2`, parent `78d21136`) and marks
`d3_2026-12-08` **withdrawn** (`upload` refuses it before any network use); the HF commit description is now taken from
the batch instead of the WP-2 text.

Deliberately not changed: the importer, the contract, `app/`, the build trees, the predecessor/original generations,
the `ef6a2cc9` files in `D3/` (kept as the record of the withdrawn preparation), and the 1.1.0 behaviour of route B.
Route B 1.2.1 can no longer emit the 1.2.0 label; `ef6a2cc9` stays reproducible from `169d43a7`.

## 2. Result

| | |
|---|---|
| Generation | `CG-20261209-streama-c14-ae63b116`, GENERATION.json sha256 `9fea65d72228baf17513c3edf5a345de16fdcd5ec4d9a6f8aea880a5931dc231` |
| Predecessor | `CG-20261207-streama-c14-95dfc4c6` (unchanged, HF `78d21136`) |
| Git-held file list + sha256 manifest | `D3/R2/D3_SUCCESSOR_SHA256SUMS` (14,989 files) and `D3/R2/HF_UPLOAD_MANIFEST_d3r2_2026-12-09.tsv` (`f4971a85…`, HF paths) |
| Transport archive | `registers_receipts.tar`, ustar, sha256 `114b4b08828687398a3bfeeeb86d1fb30c2bfec7ef565e2445b05f96bd0c9a48`, 10,141 receipts |
| V3A-15 admission (`2e681358`, read only) | exit 0, `admitted: true`, `CANONICAL_USTAR` |

## 3. Tests and checks (commands in `D3/D3_SUCCESSOR_REPORT.md` 7 and 13.7; paths as placeholders)

Negative (must fail closed), new:
- `test_revision_under_the_contract_wide_label_is_refused`: a changed binding whose revision carries `c16-admission`
  1.2, or `streama-route-b-admission` 1.1, gives `D3_REVISION_RECORD_MISSING`.
- `test_withdrawn_d3_batch_upload_is_refused`: `upload --batch d3_2026-12-08` refuses ("withdrawn") without touching
  the network.
- Real data control: the unmodified corrected build (predecessor `95dfc4c6`) imported with `dfe9fae8` quarantines
  exactly **113** copies with `C16_SERVED_TEXT_NOT_G06_BOUND` (955 eligible copies served).

Positive, new: `test_producer_scoped_rule_set_is_used_everywhere`, `test_d3r2_batch_is_generation_only_on_the_wp2_head_in_d3_r2`;
`test_successor_id_differs_from_both_predecessors` now also proves the 1.2.1 id differs from the 1.2.0 one.

| Run | Result |
|---|---|
| `python -I -m pytest -q P2/test_route_b_d3.py P2/test_hf_wp2_batch.py P2/test_hf_receipts_transport.py P2/test_cover_metadata.py WP2/test_wp2.py` with `D3_STAGE=<stage>` | **92 passed** (base `019c769c`: 88 passed per its report; +4 new) |
| strict validator (unchanged) | `strict_valid: true`, 0 issues, 6,821 SITE_VERIFIED / 3,207 ASSERTED_BOUND |
| schema check | 0 errors over 16,273 records |
| `d3_successor_checks --bundle` | ok; 1,069 bind the served text; **113** binding changes |
| compare with `95dfc4c6` | only intended differences: exactly 113 new revisions and 113 new G06 receipts, 0 decisions changed |
| second build from scratch | byte-identical |
| 1.1.0 regression at `b0d624a7` | reproduces `95dfc4c6` byte for byte |
| fences | ok (280/280 page-OCR derivatives not quotable, `not_assessed`; eligible `SEARCH_ONLY`/`SEARCHABLE`) |
| disposable-site import | activated with `dfe9fae8`; IR-1 byte equality **1,069 of 1,069**; 0 `C16_SERVED_TEXT_NOT_G06_BOUND`; 1,068 served (the `/Matte` copy stays quarantined); control on `95dfc4c6`: 113 quarantined |

## 4. Codex adverse case

Codex's V3A-02 case (served text differs from the G06-bound text for the 113 WP-2 copies) reproduces on the
predecessor through the IR-1 importer (control import: 113 quarantined) and does not occur on the regenerated
successor (0; 1,069 of 1,069 eligible copies byte-equal). Codex's scripts were not run or modified here.

## 5. Residual limits and open items

- The disposable import substitutes only the C16 layer of a scratch copy of the corrected S4 tree and re-signs with
  the development key; the accounting row carries an all-zero `hf_revision` sentinel because no HF revision exists
  yet. A real MKR-2 build pinning this generation (section 9 of the report) is still needed after the write;
  estimated about 1.6 h wall clock (S0-S9 of the corrected build took 5,617 s), about 13 GB build root, 1.7 GB peak
  memory; needs the coordinator's resource window.
- V3A-15: the build-side reader must admit the new archive pin when that build runs; the admission check already
  passes on the local archive and must be repeated on the re-downloaded copy (report 13.7).
- Legal review of rule 2.0 stays open (Q4); nothing here asserts OCR accuracy or legal validity.
- Pushes still required before the write: this branch (tool commit `b0d624a7`).
- Pre-existing failures: none observed in the suites run here.
