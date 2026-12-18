# Leak-check indexes: third rebuild, for the 24 pension and disability files (2026-12-18)

**Why.** Build mkr3d was refused at S2 (`RECONCILE_COUNTS`, `RECONCILE_MISSING`, 15 documents): the eligible texts of the
pension and disability files added at corpus revision `0b5b2384` had no row in the public comparison list. This is the
check working as intended. The refused build and its report are kept (`v3r3_mkr3d_refused1`).

**Owner decision, 17 Dec 2026:** "Proceed with qualification and development corpus ingestion of the 24 pension and
disability files." The rebuild is its routine consequence: no exception is used.

**What was done**
- The r5 list (8,497 rows, sha256 `d9201116…`) was kept unchanged and 15 rows were added (`CANDIDATE.json`). The tool
  refuses any new eligible document outside the 24.
- The other 9 of the 24 are not eligible under the unchanged rule and are **not** added. They stay in the corpus as
  ineligible documents, which the reconcile allows.
- The previous indexes and manifests were copied first and hash-verified (`PRESERVED.json`, tag `2026-12-16-r5`).
- Both indexes were rebuilt with the unmodified repository tools (`BUILT_BY_TOOL`) and re-pinned in
  `config/miml/index_pins.json`.

| | Before (r5) | After (r6) |
| --- | --- | --- |
| Public list rows | 8,497 | 8,512 (sha256 `c533bfbd…`) |
| Protected 9-word phrases | 220,957 | 220,950 |
| 12-word fingerprints | 246,097 | 246,084 |
| Manual renditions covered | 8 | 8 |
| Limit (words) | 40 | 40 |

**Checks**
- Strict pin verification passed for both indexes, before and after.
- Pinned reconcile at `0b5b2384`: PASS. Eligible 5,465 and inventory 5,465. Missing, stale, obsolete and unresolved are all 0. One restricted document is excluded (`RECONCILE_0b5b2384.json`).
- The rule, the allow-list and the gate are unchanged.
