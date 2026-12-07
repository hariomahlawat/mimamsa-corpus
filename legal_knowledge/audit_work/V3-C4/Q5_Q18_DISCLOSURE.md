# Q5 and Q18: manual disclosure check and provenance review

**Date:** 2026-12-07. **Roadmap:** revision 3 (research commit `9eb55bd5`), R2.5 Q5 and R3.5 Q18.
**Status:** tooling built and tested on synthetic text. **The real wide re-scan has not been run.** It needs the manual's derived text, and this session's permission controls blocked reading the manual material (section 4).

This file and its JSON contain **no manual wording**: only paths, run lengths, hashes and counts of source-marker strings.

## 1. Q18: pre-commit disclosure check

| Item | Path |
| --- | --- |
| Check (build-index and check) | `tools/legal_audit/miml_disclosure_check.py` |
| Hook wrapper (not installed automatically) | `scripts/hooks/miml-pre-commit` |
| Tests (11, synthetic) | `tests/test_miml_disclosure_check.py` |

**Method.** The check follows Fable's `knowledge_lib/disclosure_audit_wide.py`:
- Tokens are lower-case `[a-z0-9]+`, compared as 9-word runs.
- A run is removed if it occurs in any held public text. The comparison set is wide: every statute section and heading, all Acts, rules, regulations, notifications and references, all held judgments, and any further public folder given.
- Each file is classed by its longest surviving run: NONE, SHORT (under 15 words), SENTENCE (15 to 39) or PASSAGE (40 or more).
- **The check fails on any run of 40 words or more** (`--fail-at 40`).

**Engineering differences from the reference tool:**
- **The subtraction runs once, at index build, on the build machine.** The surviving manual runs are kept as keyed BLAKE2b-64 hashes in `disclosure_index.json` inside the private store, never in Git. A commit-time check therefore needs no manual text and no public corpus. On synthetic data it runs in under a second.
- **Each surviving run carries a coarse region tag**: `APPENDIX_FORMS` (typeset volume PDF pp. 232 to 327), `GENERAL_INDEX` (pp. 329 to 339) or `BODY`. A hit on statutory forms can be told apart from a hit on commentary without opening either file, which answers the main open point in Fable's assessment.
- **`--staged` checks the staged blob, not the working tree.** A fix made in the working tree but not re-staged still fails.
- **`--rev REV --provenance`** scans a whole revision and records the commit that added each SENTENCE or PASSAGE file, without author names.
- **Output** is paths, run lengths, run hashes and region counts only.

**Where there is no private index** (CI, other machines), the check is skipped with a warning. `--require-index` (or `MIML_REQUIRE_INDEX=1` in the hook) fails closed instead.

The hook is **not installed**. The `.git/hooks` folder is shared by every worktree of this repository, so installing it would affect other sessions. To enable it on the build machine: `git config core.hooksPath scripts/hooks`, or copy the file to `.git/hooks/pre-commit`.

## 2. Q5: wide re-scan, status

**Not run.** It needs `build-index`, which reads the manual's derived text from the private store, which needs the admission (see `C4_M1_REPORT.md` §3).

The comparison set available locally: the held corpus (11 statute section folders and 4,324 text files: Acts, rules, regulations, notifications, references, and 4,256 judgments), its OCR folder, and the 9 newly acquired judgment texts.

**Gap:** a held Gazette copy of the **Army Rules appendices (forms)** is not available locally. The source register names it (`AR54-GAZ`, source sha256 `c5ef95a9…`), but no held text was found in the accessible data folders. The region tags in section 1 are the substitute: runs in `APPENDIX_FORMS` are attributed to the statutory forms, not to commentary.

Command once the store exists (paths are placeholders):

```
python tools/legal_audit/miml_disclosure_check.py --root <store> build-index --public <held corpus>/data/sections --public <held corpus>/data/text --public <held corpus>/data/text_ocr --public <acquired judgment texts>
python tools/legal_audit/miml_disclosure_check.py --root <store> check --rev HEAD --repo . --provenance --out <private report folder>/DISCLOSURE_RESCAN.json
```

## 3. Q5: provenance review of the top folders (done, metadata only)

Input: Fable's wide-scan output (`9eb55bd5:…/DISCLOSURE_AUDIT_WIDE.json`, revision `b912beb5`), 8 PASSAGE and 32 SENTENCE files.

**Method.**
- **Changes since Fable's scan:** none. All 40 files are byte-identical at this branch's base (`5bdc8e68`), so Fable's findings still apply unchanged.
- **Marker counts:** for each file I counted source-marker strings: Gazette/S.R.O., India Code/official, manual (MML), and page-image. No file wording was printed or recorded.
- **Review-priority buckets:**
  - **A:** Gazette or official transcription;
  - **B:** manual-reading register;
  - **C:** mixed forms or review files;
  - **D:** judgment text.
- Full table: `Q5_PROVENANCE_SCREEN.json`.

| Bucket | PASSAGE | SENTENCE | Reading |
| --- | --- | --- | --- |
| B: manual-reading register | 3 | 9 | **Review first.** This includes the WS-C-MML registers that record readings of manual pages, the v2.5 page-source anchors, and two PILOT-01 review records. The three PASSAGE files here are forms registers that cite both the manual and the Gazette. Fable placed their runs near "form/appendix" in the manual, so they are probably statutory forms, but only the region-tagged re-scan can confirm it |
| C: mixed | 3 | 6 | C13-A6-FORMS comparison, oracle and generator files; CALIBRATION-02 reviewer C; one marking-hits file; one evidence dossier |
| A: Gazette or official transcription | 2 | 16 | Registers that transcribe Gazette pages or older rule versions. Most likely public law absent from the held current-rules file. Lowest priority |
| D: judgment text | 0 | 1 | An OCR'd High Court judgment: public text that quotes wording the manual also prints |

**Folder owners to review, in order:**
1. `WS-C-MML`: 5 files, all B.
2. `C12-CONSOLIDATION/forms_registry` and `C13-A6-FORMS`: all 8 PASSAGE files. Settle these with the region-tagged re-scan.
3. `PILOT-01` and `legal_knowledge/verification_batches/v2.5`.

Where a run proves to be manual commentary, the remedy is a new commit that replaces it with a locator and hash. Git history is not rewritten.

## 4. What blocked the real runs

Admitting the originals and running the re-scan both need read access to the manual material on this machine. The only local copies are under the protected data root, which this session's brief excluded. When I attempted the admission, the session's permission controls denied it. An owner decision relayed by another session does not count as approval inside this session. To proceed, the owner should either:
- confirm directly in this session (or grant the permission), or
- run the runbook in `C4_M1_REPORT.md` §4 themself.

Nothing was read, copied or written.
