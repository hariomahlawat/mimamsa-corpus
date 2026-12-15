# Codex independent verification package: H-G1, H-G2 and the MKR-2 baseline (2026-12-08)

Branch `claude/v3-streamA-exec`. Status: T0_RESEARCH_ONLY. Nothing is released, promoted or activated. PR #101 is not
merged. AUTH-LEDGER stays at v0. No gate here is self-certified: the producer wrote the tools, ran them and wrote the
tests, so each item lists what an independent reviewer should re-derive rather than re-read.

Placeholders: `<REPO>` repository root, `<PY>` a Python 3.11+ interpreter with `requirements.txt` (run with `-I`),
`<SCRATCH>` an empty scratch folder. HF reads need read access to the private dataset `hariomahlawat/mimamsa-corpus`.

## H-G1: P1 definitive inventory

| Read | `P1/H-G1_EVIDENCE.md` |
|---|---|
| Artefacts | `P1/BINARY_REGISTER.jsonl` (8,476), `P1/OBSERVATION_REGISTER.jsonl` (8,477), `P1/LOCAL_DISPOSITION_RECONCILIATION.jsonl` (1,965), `P1/P1_INVENTORY_SUMMARY.json` |
| Re-derive | `<PY> -I P1/build_p1_inventory.py --check` (byte reproduction); `<PY> -I P1/p1_pinned_read.py` (pinned read of the HF additions) |
| Questions for the reviewer | Every binary has exactly one P1 outcome; balance 8,422 + 54 = 8,476; SA-F2 overlay (79 held under r2 kept); merges and non-merges in the reconciliation (open from Codex `ada59274`, conditions 7 and 8) |

## H-G2: P2 admission, HF batch 2 and the route B generation

| Item | Evidence | Re-derive |
|---|---|---|
| Route B generation `e4732b81` | `P2/ROUTE_B_EVIDENCE.md`, `P2/ROUTE_B_REGISTER.jsonl`, `P2/ROUTE_B_NEGATIVES.json` | `WP2/reproduce_route_b.py` at producer commit `8c5b237b` with PyMuPDF 1.26.6 rebuilds all 14,934 files byte for byte (`WP2/WP2_REPORT.md` section 4; findings R-1 CRLF-pinned inputs, R-2 unpinned PyMuPDF) |
| HF batch 2 and receipts transport | `P2/HF_TRANSPORT_EVIDENCE.md`, `P2/HF_WRITE_RECORD_v3a_2026-12-07.json`, `P2/HF_TRANSPORT_v3a_2026-12-07.json`, `P2/HF_TRANSPORT_RECEIPTS_v3a_2026-12-07.tsv` | `P2/hf_receipts_transport.py verify` re-downloads at `2a9eeef4` and compares every logical file with the git-held manifest; `P2/test_hf_receipts_transport.py` |
| Build-side transport reader | `app/kbuild/mimamsa_kbuild/receipts_transport.py`, `app/kbuild/tests/test_receipts_transport.py` | the differential test against the audit reader on the real archive (env `MIMAMSA_RECEIPTS_TAR`) |
| P2-7 reconciliation | `P2/P27_RECONCILIATION.json`, `P2/reconcile_p27.py` | rerun the script and compare |
| Nomenclature | `P2/nomenclature/` | validated against `e4732b81` (0 byte copies, 0 work candidates) |
| MKR-2 population | `P2/mkr2/DRY_RUN_POPULATION_2a9eeef4.json` | `python -m mimamsa_kbuild real-corpus --read-additions` (population dry run, metadata only) at revision `2a9eeef4` |

## MKR-2 engineering baseline

| Read | `P2/mkr2/full/MKR2_BASELINE_RECORD.md`, `P2/mkr2/full/REBUILD_COMPARISON.json`, `P2/mkr2/pilots/PILOT_FINDINGS_2026-12-07.md` |
|---|---|
| Reproduce | `<PY> -I app/b1/build/c16_mkr1_run.py --name <n> --spec app/kbuild/specs/mkr2-2a9eeef4.spec.json --fetch-plan app/kbuild/specs/mkr2-2a9eeef4.fetch.json --out-root <SCRATCH> --hf-cache <SCRATCH>/cache --dev-key <a development key> --evidence <SCRATCH>/RUN.json`; expect final stage manifest `8ef43da0…` and bundle SHA256SUMS `3b43a5cb…`. (Signatures differ under another development key; compare SHA256SUMS, not SIGNATURE.) |
| Code changes to check | `1fdafc04` (S1 fetches and S4 ships derivative texts eligible copies need), `2c0fffed` (compact re-derived postings in `LexicalIndexVerifier`; evidence equality on P1 recorded in the commit) |
| Questions for the reviewer | Does any S9 check accept something the contract refuses? Are the 442 refused copies refused for the stated reasons only? Is the B04 evidence of `2c0fffed` identical to the previous verifier on an independent bundle? |

## Corrective work packages (owner direction 2026-12-07), for review before the corrected build

| Package | Report | State |
|---|---|---|
| WP-1 PDF image accounting | `WP1/WP1_REPORT.md`; code `1b919228` (`app/importer/mimamsa_importer/pdf_images.py`, `c16.py`, `tests/test_c16_pdf_images.py`) | merged into this branch; 406 of 407 verify on P1b; 17 negatives fail closed; an independent re-import served 955 C16 copies. Open owner decisions R1, R2, R4, R7 |
| WP-2 derivative reconciliation | `WP2/WP2_REPORT.md`, `WP2/WP2_INVENTORY.jsonl`, `WP2/HF_PUBLICATION_RECORD_wp2.md`, `WP2/HF_WRITE_RECORD_wp2_2026-12-07.json`, `WP2/VALIDATION_SUCCESSOR_HF_78d21136.json` | successor `CG-20261207-streama-c14-95dfc4c6` (GENERATION.json `e7cb8225…`) reproduced byte for byte; published on HF branch `stream-a-mkr2` at `78d21136` (new paths only on `2a9eeef4`; `main` unchanged) and verified by re-download |
| Delhi HC originals | `DHC7/DHC7_REPORT.md`, `F2/F2_REPORT.md` | 7 unopenable downloads; F-2 (`13daae7e`) flags 22 PDF originals truncated at source as `TRUNCATED_AT_SOURCE` at S2 |

## Corrected MKR-2 build (for comprehensive corpus acceptance)

| Item | Value |
|---|---|
| Read | `P2/mkr2/corrected/MKR2_CORRECTED_BUILD_RECORD.md`, `P2/mkr2/corrected/RUN_mkr2c-full-r3.json` |
| Inputs | `app/kbuild/specs/mkr2c-78d21136.spec.json`, `app/kbuild/specs/mkr2c-78d21136.fetch.json` (sha256 `a291a55b…`), commit `84298ba1`; built at `1cf71059` |
| Change from the baseline | producer generations: predecessor at `2a9eeef4`, then the successor at `78d21136` (ships); same 5,471-document selection and canonical pin; code adds WP-1, F-2 |
| Plan tool | `make_fetch_plan.py --receipts-transport FILE@REVISION`; regenerating the baseline plan with its original arguments reproduces `fb21ed98…` byte for byte |
| Expected | 1,068 of 1,069 eligible C16 copies served (1 `/Matte` copy fails closed, R4); 22 originals marked `TRUNCATED_AT_SOURCE` |
| Result | BUILT, S9 passed; final stage manifest `65bcd1c9…`; bundle 22,419 files, SHA256SUMS `9649484f…`; **5,458 served** (4,390 v1 + 1,068 C16); `C16_RECEIPT_UNVERIFIABLE` 1 (the `/Matte` copy); 22 `TRUNCATED_AT_SOURCE`; peak 2.605 GiB |
| Reproducibility | fresh-cache rebuild byte-identical: final manifest, all 10 stage manifests, 22,419 bundle files, reference import and S9 records (`P2/mkr2/corrected/REBUILD_COMPARISON_mkr2c.json`) |
| Population | 5,471 selected = 5,458 served + 12 dropped `PDF_UNOPENABLE` + 1 quarantined (`P2/mkr2/corrected/reconcile_population.py`, `POPULATION_RECONCILIATION.json`) |
| Reproduce | `<PY> -I app/b1/build/c16_mkr1_run.py --name <n> --spec app/kbuild/specs/mkr2c-78d21136.spec.json --fetch-plan app/kbuild/specs/mkr2c-78d21136.fetch.json --out-root <SCRATCH> --hf-cache <SCRATCH>/cache --dev-key <a development key> --evidence <SCRATCH>/RUN.json` at `1cf71059` or later with no `app/` change; expect final stage manifest `65bcd1c9…` and SHA256SUMS `9649484f…` (compare SHA256SUMS, not SIGNATURE, under another key) |
| Code changes to check | `1b919228` (WP-1), `13daae7e` (F-2), `84298ba1` (plan tool), `2e0d8815` and `1cf71059` (S1 listing: retries; a 404 counts as an empty listing only when `X-Error-Code` is `EntryNotFound`) |
| Questions for the reviewer | Does `_absent_entry` accept anything except a path missing at a valid revision? Do 406 PDF image accountings recompute independently of `pdf_images.py` (for example with another PDF library)? Do the 113 successor derivatives match the predecessor's bytes apart from path? |

Also for review:
- `DECISIONS_WP1_WP2_2026-12-08.md`, the open decisions;
- `RECOVERY/TRUNCATED_RECOVERY_REGISTER.md`, 34 truncated originals: 9 recovered in the corpus and 25 needing manual
  official download;
- `V3_INTEGRATION_PLAN_2026-12-08.md`, which asks Codex to accept each of the five V3 branches before it is merged.

The spec files are `-text` in git, so a checkout keeps their bytes, and the pinned plan sha256 holds on any platform.

Requested of Codex: re-derive rather than re-read; in particular, an independent PDF image enumeration for WP-1 (not
PyMuPDF-backed tests written by the same author), and an independent check that the WP-2 successor differs from the
predecessor only in derivative paths, provenance records and the generation id.
