# R1 branch retirement: exact plan for one owner authorisation (15 Dec 2026)

**Status: PREPARED, NOT EXECUTED.** The owner authorises this as **one consolidated operation**. It runs only after
PR #102 has been merged into `main` with a merge commit. Nothing has been tagged, closed or deleted yet.

**Plan digest:** `822eb3abfa5022090bdb3bc64fd8c064d821b35119b07acd402af8d21e9d52d0`. This is the SHA-256 of `inventory/branch_retirement_r1.csv` followed by
`inventory/pr_closure_r1.csv`, with LF line endings. The script will not execute any other list.

## 1. What is preserved, whatever happens

- **All RC tags are unchanged:** `r1-rc1-app`, `r1-rc1-corpus`, `r1-rc3-app`, `r1-rc3-corpus`. The script refuses to
  run if any is missing. No tag is moved or deleted.
- **No history is rewritten and nothing is force-pushed.** Every deleted branch is either:
  - fully contained in `main`, checked at run time against the live `main`; or
  - preserved first by an **annotated** `archive/<branch>` tag at its exact tip. The tag is checked on the remote
    before the branch is deleted.
- Every commit, review record and piece of hash-pinned evidence stays reachable, from `main` or from a tag. Links to
  specific commits, such as those in Codex records, keep working.
- **Any branch that has moved since this plan was made is skipped and reported, not deleted.** This protects any
  agent that is still working.

## 2. Resulting structure (14 branches, from 176)

| Branch | Role |
| --- | --- |
| `main` | Accepted line. Contains the RC-3 baseline after #102 |
| `release/r1` (**new**, at the #102 merge commit) | **R1 maintenance.** Fixes to the RC-3 line only; no features. RC-3 stays frozen until signing is authorised |
| `release/r1.1` (**new**, at the #102 merge commit) | **R1.1 development.** Integration branch for the R1.1 improvement register; topic branches start here |
| `claude/acq-01-config` (retained) | Unincorporated crawler safeguards: require_https, fetch-time pinned integrity (PR #8; HK-1) |
| `claude/acq-02-config` (retained) | Unincorporated crawler safeguards, stacked on #8 (PR #17; HK-1) |
| `claude/acq-03-config` (retained) | Unincorporated crawler safeguards, stacked on #17 (PR #23; HK-1) |
| `claude/crawler-security-aftjabalpur` (retained) | Unincorporated crawler safeguard: crawler-security CI workflow (PR #7; R1.1 HK-1) |
| `claude/desw-allowlist` (retained) | Unincorporated DESW allow-list proposal (PR #9; HK-1) |
| `claude/v3-fable-corpus-qualification` (retained) | Active Fable corpus-qualification records (R1.1) |
| `claude/v3-r2-b7-lifecycle-harness` (retained) | Pending proposal (B7 lifecycle harness) |
| `claude/v3-successor` (retained) | Active successor ledger and registers (44 commits not in the baseline) |
| `claude/v3-successor-inputs-digest-proposal` (retained) | Pending proposal |
| `codex/v3-independent-assurance` (retained) | Active assurance records (Codex writes here) |
| `main` (retained) | Permanent line |
| `raw-data` (retained) | Secondary raw-file copy of official public sources (D7: kept) |

`release/r1-integration` is deleted once #102 has merged; `release/r1` takes over its role.

## 3. Pull requests

**Kept open (5):** #7, #8, #9, #17, #23. These carry crawler safeguards that have not been
incorporated yet: `require_https`, fetch-time pinned integrity, the crawler-security CI workflow and the DESW
allow-list. They are tracked as R1.1 item HK-1, and should be retargeted to `release/r1.1` when that work starts.

**Merged:** #102 (owner-authorised consolidation).

**Closed as superseded (29):** #1, #58, #59, #62, #63, #64, #65, #76, #81, #82, #83, #84, #85, #86, #87, #88, #89, #90, #91, #92, #93, #94, #95, #96, #97, #98, #99, #100, #101.
- Each gets a comment that names the #102 merge commit and where its work is kept: `main`, or `archive/<branch>`.
- #101 is closed, **not merged**, as the standing restriction requires.

## 4. Archive tags, then delete (20 branches with commits not in the baseline)

| Branch | Tip | Commits not in baseline | PR |
| --- | --- | --- | --- |
| `claude/c11-integration-candidate` → `archive/claude/c11-integration-candidate` | `0fbd3400e031` | 5 | – |
| `claude/c14-walkthrough-audit` → `archive/claude/c14-walkthrough-audit` | `571cf14045ea` | 4 | #64 |
| `claude/c16-b01-importer` → `archive/claude/c16-b01-importer` | `33df109ac4ad` | 3 | #85 |
| `claude/c16-tranche-b-plan` → `archive/claude/c16-tranche-b-plan` | `65bae509cd32` | 3 | #81 |
| `claude/c8-evidence-verification` → `archive/claude/c8-evidence-verification` | `152045bd5ae8` | 3 | – |
| `claude/gifted-bardeen-byeim6` → `archive/claude/gifted-bardeen-byeim6` | `b20843d6f363` | 38 | – |
| `claude/v3-r2-acq2-gazettes` → `archive/claude/v3-r2-acq2-gazettes` | `05620f45e2bd` | 2 | – |
| `claude/v3-r2-acq3-a2-documented` → `archive/claude/v3-r2-acq3-a2-documented` | `29148aa35f66` | 7 | – |
| `codex/c13-n01-poc` → `archive/codex/c13-n01-poc` | `fbeda3745b21` | 2 | – |
| `codex/c16-final-independent-verification` → `archive/codex/c16-final-independent-verification` | `ada5927463b4` | 2 | – |
| `codex/c16-local-corpus-reconciliation` → `archive/codex/c16-local-corpus-reconciliation` | `21e711712b4d` | 129 | #76 |
| `corpus/c14-ca01-reconciliation-20261126` → `archive/corpus/c14-ca01-reconciliation-20261126` | `f1bbd15dc9a5` | 53 | #58 |
| `corpus/c14-ca03-adoption-gate` → `archive/corpus/c14-ca03-adoption-gate` | `8ed353a882fe` | 33 | #59 |
| `corpus/c14-collection-discovery-20261126` → `archive/corpus/c14-collection-discovery-20261126` | `9837bb3827c0` | 104 | #65 |
| `corpus/cloud-first-transition-20261126` → `archive/corpus/cloud-first-transition-20261126` | `1b9846843287` | 11 | – |
| `corpus/cloud-wp1-20261126` → `archive/corpus/cloud-wp1-20261126` | `276b3acdc1e0` | 67 | #62 |
| `corpus/cloud-wp1-dispatch-registration` → `archive/corpus/cloud-wp1-dispatch-registration` | `645c88279883` | 2 | #63 |
| `review/intelligence-architecture-pr53-f1682c66` → `archive/review/intelligence-architecture-pr53-f1682c66` | `47b102883aff` | 1 | – |
| `review/intelligence-architecture-pr53-r2-0c05d5a` → `archive/review/intelligence-architecture-pr53-r2-0c05d5a` | `ef2b5f2c6a4d` | 1 | – |
| `review/intelligence-architecture-pr53-r3-05cd3bf` → `archive/review/intelligence-architecture-pr53-r3-05cd3bf` | `e97b3de26560` | 1 | – |

## 5. Delete, fully contained in the baseline (144 branches)

At run time, each tip must still equal the planned tip **and** be an ancestor of `main`. The full tips are in the CSV.

- **assurance/ (1)**: `c13-technical-acceptance`
- **claude/ (138)**: `ai-claim-verifier`, `audit-pilot-01`, `baseline-register-fix`, `c10-auth-ledger-integrity`, `c10-unified-reconciliation`, `c11-judicial-quality`, `c11-ledger-fifo-hardening`, `c12-blueprint-fixes`, `c12-consolidation`, `c12-integration`, `c13-a0-eval`, `c13-a2-outcome`, `c13-a3-holdings`, `c13-a4-statutory`, `c13-a5-graph`, `c13-a6-forms`, `c13-a7-acquisition`, `c13-b-app`, `c13-b-poc`, `c13-b1`, `c13-eval`, `c13-gov`, `c13-integration`, `c13-security-aft`, `c14-integration`, `c14-reader`, `c14-safety`, `c14-scale-hybrid`, `c14-search`, `c15-graph-reasoning`, `c15-hybrid`, `c15-integration`, `c15-search-index`, `c15-workspace-studio`, `c16-b-interfaces`, `c16-b01-classification`, `c16-b02-build`, `c16-b03-rows`, `c16-b06-journal`, `c16-contract`, `c16-cp1`, `c16-evaluator`, `c16-integration`, `c16-s3-acceptance`, `c16-s3-integration`, `c16-s3-review`, `c16-s3a-build`, `c16-s3b-verify`, `c16-s3c-install`, `c16-s3d-runtime`, `c16-s3e-hybrid`, `c16-s4-core`, `c16-s4-corpus`, `c16-s4-integration`, `c16-s4-site`, `c16-stage4`, `c16-stage4-plan`, `c16-text-store`, `c4-rev-a`, `c4-rev-b`, `c4-rev-c`, `c4-rev-d`, `c4-rev-e`, `c7-authentication-overlay`, `c7-ledger-hardening`, `c8-ci-full-history`, `c8-primary-sources-quality`, `c8-security-closeout`, `c9-evidence-clean`, `c9-legal-evidence`, `cycle3-planning`, `dev-password-min-6`, `hf-sync-guard-staging`, `integration-cycle2`, `integration-cycle3`, `local-commission-c13`, `mimamsa-v3-legal-reasoning-395718`, `next-stage-proposal`, `r1-ai-research`, `r1-corpus-cq1`, `r1-corpus-sc1`, `r1-exclusion-hardening`, `r1-restricted-profile`, `v3-activation-lifecycle`, `v3-app-integration-prep`, `v3-build-input-inventory`, `v3-c1-army-rules-2de9e7`, `v3-c2-evidence-state-128f01`, `v3-c3-golden-coverage-cd1bb5`, `v3-c4-miml-remediation`, `v3-c4-miml-store-1bf3aa`, `v3-c4-r3-reclassify`, `v3-integration`, `v3-item7-app-integration`, `v3-kbuild-streaming`, `v3-r2-acq`, `v3-r2-b1-quote-gate`, `v3-r2-b10-committedpin`, `v3-r2-b2-softmask`, `v3-r2-b3-miml-index`, `v3-r2-b6-app-fingerprint`, `v3-r2-gate-integration`, `v3-r2-gate4`, `v3-r2-gate5`, `v3-r2-held-damaged-pdfs`, `v3-r2-p4-gate-pdf-scan`, `v3-reference-resolution`, `v3-replacement-r1`, `v3-replacement-r2`, `v3-s1-retrieval-7beecd`, `v3-stage1-mkr2d`, `v3-stage1-mkr2e`, `v3-streamA-copy-links`, `v3-streamA-d3-successor`, `v3-streamA-d3-successor-r2`, `v3-streamA-exec`, `v3-streamA-prep`, `v3-successor-lifecycle-diag`, `v3a-01-wp1-occurrence`, `v3a-02-g06-binding`, `v3a-03-incomplete-source`, `v3a-04-c2-export-gate`, `v3a-05-c4-strict-coverage`, `v3a-09-c3-reconcile`, `v3a-11-hg1-inventory`, `v3a-15-tar-envelope`, `ws-a-cycle3`, `ws-a-cycle3-reconcile`, `ws-a-statutory`, `ws-b-cycle3`, `ws-b-cycle3-reconcile`, `ws-b-judgments`, `ws-c-cycle3`, `ws-c-cycle3-reconcile`, `ws-c-mml`, `ws-d-cycle3`, `ws-d-cycle3-reconcile`, `ws-d-quality`
- **docs/ (2)**: `mimamsa-intelligence-architecture-2026-11-25`, `mimamsa-product-blueprint-2026-11-24`
- **legal-knowledge/ (2)**: `claude-audit-agents-v1`, `v2.5-staging`
- **release/ (1)**: `r1-integration`

## 6. Execution (after #102 has merged and the owner has authorised)

```
python -I tools/repo/retire_branches.py --consolidation-head <#102 head>                 # dry run against the live main
python -I tools/repo/retire_branches.py --consolidation-head <#102 head> --execute --plan-sha256 822eb3abfa5022090bdb3bc64fd8c064d821b35119b07acd402af8d21e9d52d0
```

The script runs in this order:
1. Check the preconditions.
2. Create `release/r1` and `release/r1.1`.
3. Create and verify the archive tags.
4. Close the pull requests.
5. Delete the branches.

It logs each action to JSONL. A record of the run will be committed to `release/r1`.

**Tested as a dry run on 15 Dec 2026, before the merge:**
- 2 branches would be created;
- 20 archive tags would be made;
- 29 pull requests would be closed;
- 163 branches would be deleted;
- `release/r1-integration` waits for the merge;
- 0 branches were skipped.

**Not part of this operation:**
- branch and tag protection (D8), which is a separate settings change;
- moving bulky outputs to Hugging Face (D9);
- deleting local worktrees on this machine.
