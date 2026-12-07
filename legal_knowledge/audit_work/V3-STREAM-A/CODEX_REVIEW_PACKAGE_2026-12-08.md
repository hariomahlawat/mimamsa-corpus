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
| WP-1 PDF image accounting | `WP1/WP1_REPORT.md` (branch `worktree-agent-a85098de503fd73ee`, `cf1c2a33`; not yet merged into this branch) | 406 of 407 verify on P1b; 17 negatives fail closed; an independent re-import served 955 C16 copies |
| WP-2 derivative reconciliation | `WP2/WP2_REPORT.md`, `WP2/WP2_INVENTORY.jsonl`, `WP2/HF_UPLOAD_DRYRUN_wp2_2026-12-07.json` | successor `CG-20261207-streama-c14-95dfc4c6` (GENERATION.json `e7cb8225…`) reproduced byte for byte; HF write pending |
| Delhi HC originals | `DHC7/DHC7_REPORT.md` | 7 truncated downloads; 11 more truncated but converted (F-2) |

Requested of Codex: re-derive rather than re-read; in particular, an independent PDF image enumeration for WP-1 (not
PyMuPDF-backed tests written by the same author), and an independent check that the WP-2 successor differs from the
predecessor only in derivative paths, provenance records and the generation id.
