# Leak-check index rebuild for the development library (16 Dec 2026)

**Why.** Build mkr3a was correctly refused at S2 (`BUILD_PUBLIC_INVENTORY_NOT_RECONCILED`): five official files added at
corpus revision 89fe0f3d were not in the public comparison list, which dated from 2a9eeef4. A read-only check also found
one 46-word run in Regulations volume 1 (limit 40), which would have refused the build at S4.

**Owner decision, 16 Dec 2026:** "Yes, rebuild", in answer to: rebuild the private leak-check index with the five files and
both Regulations volumes.

**What was done**
- The current list (8,488 rows) was kept unchanged and seven rows were added. See `CANDIDATE.json`.
- The five official files are eligible under the existing rule.
- The two Regulations volumes are **not** eligible under that rule (source host not allow-listed). They are included only by
  the owner's exception, as class `OWNER_EXCEPTION_REGULATIONS_ARMY_TEXT`. The rule and the allow-list are unchanged.
- The previous indexes and manifests were copied first and hash-verified (`PRESERVED.json`).
- Both indexes were rebuilt with the unmodified repository tools and re-pinned in `config/miml/index_pins.json`.

**Effect.** Wording that the Manual shares with these texts is no longer reported as Manual wording.

| | Before | After |
| --- | --- | --- |
| Protected 9-word phrases | 221,530 | 220,965 |
| 12-word fingerprints | 246,555 | 246,097 |
| Manual renditions covered | 8 | 8 |
| Limit (words) | 40 | 40 |

**Checks**
- Strict pin verification: passed for both indexes.
- Reconcile at 89fe0f3d: PASS; eligible 5,450; missing, stale, obsolete and unresolved 0; restricted 1, excluded.
- Leak check on the eight new texts: PASS, no findings.
- MIML tests: 75 passed, 1 failed. `test_no_manual_shingle_in_tracked_files` reports findings in 93 tracked files. It is a
  known failure (see `V3-STREAM-A/INTEGRATION_VERIFICATION_eb33cf5b.md`), and none of those files is changed on this branch.
  The exact findings were not compared with the previous index.

**Consequence for other checkouts.** Branches that still carry the previous pins will refuse the live index. To check them,
use the preserved copies.
