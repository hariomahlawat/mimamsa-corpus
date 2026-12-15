# Progressive release policy: C4 release-isolation reassessment and finding classification (2026-12-14)

**Status.** Preliminary reviewer's assessment by Fable under the owner's Progressive Release and Corpus Management
Policy of 2026-12-14. It proposes classifications; it clears nothing. Signing remains on HOLD. No gate, threshold,
index, register or product file was changed. No private index was read and no scan was run. Final acceptance remains
with Codex.

**Correction (2026-12-14, later the same day).** This document says the release gate fails only at 40 words. That is
wrong: the gate also fails on any 12-word residue fingerprint. The "blocker until rescanned or withheld" class given
to the shipped provision-versions file is withdrawn. See `final/FINAL_PRELIMINARY_DISPOSITION_1e6b88dd.md`, section
4.1. The original text below is left unchanged.

## 1. Conclusion

- **The outstanding C4 occurrences can be isolated from a release.** They are findings in repository working files.
  Of the 93 files in the committed referral, release code reads exactly one.
- **That one file needs a decision before release.** It is shipped whole into the bundle. It was rewritten after the
  referral scan, but I could not confirm it is now clean.
- **Isolation does not discharge the repository obligation.** The repository is itself public. All 199 occurrences
  stay open as repository remediation, on the existing closure plan.
- **The three defects from my review of `92bea1cd` are system defects, not corpus exceptions.** They are not resolved
  by withholding documents.

## 2. Basis and limits

| Item | Value |
|---|---|
| Closure denominator (Codex, private) | 199 rows in 87 tracked files |
| Committed referral used here | 941 twelve-word matches in 93 files, scanned at `eb33cf5b` |
| Head examined for release paths | `71f3480c` on `claude/v3-successor` |
| Of the 93 files at that head | 78 unchanged, 15 changed, 0 removed |

- I do not hold the 199-row view. I used the committed 93-file referral as a superset. Codex must repeat the
  intersection on the 87.
- "Reads" means a path reference in non-test code under `app/` (build, importer, application source, installer) and
  in the workflow definitions. I did not trace run-time or generated relationships.
- The release gate fails at 40 words. The referral counts 12-word matches. A gate pass therefore does not show that a
  shipped unit is free of referral-level matches.

## 3. C4 occurrences against release surfaces

| Area of the affected files | Files | Matches | Read by release code |
|---|---|---|---|
| C12 forms registry and C13 forms registers, fields, oracles and tools | 13 | 570 | No |
| Manual crosswalks (WS-C-MML) | 8 | 95 | No |
| C13 statutory (A4) | 3 | 43 | **One file: yes** |
| V3-C1 Army Rules section records | 21 | 34 | No |
| Other C12 outputs, pilot, calibration, evidence, source library and other audit records | 48 | 199 | No |

### 3.1 The one file in release lineage

- **File.** `legal_knowledge/audit_work/C13-A4-STATUTORY/records/PROVISION_VERSIONS_C13.jsonl` (6 matches at
  `eb33cf5b`).
- **Path.** It is a pinned local build input. The build removes records matched by the restricted register and writes
  the rest to the bundle as `research/a4_provision_versions.jsonl`.
- **What changed since the scan.** Two later commits rewrote 66 records, in the `change_summary` field only. All six
  matched lines are among the rewritten ones.
- **What that does not show.** A rewritten line is not a clean line. I did not rescan it. Codex's Gate 5 replay passed
  with zero findings, but at the 40-word threshold.
- **Isolation options, in order of preference.**
  1. Rescan this one file at the release pin against the authenticated index at the referral threshold. If clean,
     record it and ship.
  2. If any match remains, withhold the affected records, or the whole unit, and enter it in the exception register.
     It is labelled a research aid and its records are unverified candidates. I did not test what the application
     shows when it is absent.

### 3.2 The other 92 files

- No build, importer, application or installer module reads them. They can be left out of a release with no effect
  on the eligible corpus, because they were never in it.
- The corpus text the release serves comes from the pinned Hugging Face revision and passes the release gate on the
  shipped bytes. That is a separate control and is unaffected.
- The affected V3-C2 file is a test fixture. The V3-C2 output the application embeds is not on the list.

### 3.3 What remains open regardless

- Repository remediation of all 199 occurrences, including the 39 public-wording labels that Codex could not confirm.
- Two build inputs were outside what I could check by path: the compressed graph-edge file and the candidate package
  fetched from Hugging Face. Neither is on the referral list. I did not confirm the scan covered compressed files.

## 4. Proposed classification under the policy

| Item | Class | Reason |
|---|---|---|
| Unlisted retained cache entry changes the reconcile verdict (my 3.2) | **Release blocker** | It defeats an eligibility gate. |
| Identity merged at the ownership claim (my 3.1) | **Release blocker**, low exposure | It breaks a stated integrity invariant. |
| G06 rule and candidates of a quarantined document (my 3.3) | **Blocks reliance on parity evidence** | Oracle defect; the importer behaved correctly. |
| C4 shipped file (3.1 above) | **Release blocker until rescanned or withheld** | Disclosure on a release surface. |
| C4, other 92 files | **Not a release blocker; repository obligation** | Outside release lineage. |
| Documents already held, quarantined or dropped by the build | **Corpus exception** | Isolated at document or copy level, if registered. |

- Commit `71f3480c` states that it closes my three defects. I have not reviewed it.
- I have not reclassified Codex's open V3A findings. That is Codex's decision.

## 5. Exception register

The policy requires one persistent register of excluded material with reason, provenance, corrective requirement and
re-admission criteria. Exclusions are currently recorded in several places: the restricted register, the quarantine
ledger, the D3 successor register, the truncated-recovery register and the build's dropped-source list. I did not find
a single consolidated register. One should exist, generated from those sources, before the first Research Edition.

## 6. Tasks for Codex and the C4 reviewer

1. Intersect the 87 files with the release inputs at the final pin and confirm the count is one.
2. Rescan the shipped provision-versions file at the referral threshold and record the result.
3. Confirm the referral scan covered compressed inputs, or scan the graph-edge file and the candidate package.
4. If the unit is withheld, verify the application's behaviour without it.
5. Review `71f3480c` against the three defects independently.

## 7. Disclosure screen

Paths, counts, commit ids and line counts only. No Manual wording, source wording, fingerprint or private occurrence
record was read or reproduced.
