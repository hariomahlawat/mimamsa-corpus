# R1 consolidation and branch retirement: execution record (15 Dec 2026)

**Authorisation.** The owner authorised two things together ("Authorise both"):
- merging PR #102 into `main`;
- one run of the consolidated retirement plan `BRANCH_RETIREMENT_R1.md`, plan digest
  `822eb3abfa5022090bdb3bc64fd8c064d821b35119b07acd402af8d21e9d52d0`.

## 1. Consolidation merge

- PR #102 was merged with a **merge commit**: `main` = `bbfaf52b37900ba3ebd9b1342a231cdee571eb32`.
- Its parents are the previous `main` (`21de3531`) and the consolidation head (`40704ad7`). The merge was pinned to
  that head with `--match-head-commit`.
- In the merged tree, `app/b1` (`daffd7e0`) is identical to `r1-rc3-app`, and `app/kbuild` (`465cb3e6`) is
  identical to `r1-rc3-corpus`. Both RC-3 tags are reachable from `main`.
- **RC-3 is a conditionally accepted technical baseline, not an operational release.** Production signing and
  operational commissioning remain on HOLD.

## 2. Retirement run

The run used `tools/repo/retire_branches.py --execute` with the plan digest above. The full log is
`inventory/branch_retirement_r1.log.jsonl` (217 records, sha256 `4222ded735ba6b47268f64a9cc49c8f0bd860cc8e8a72ca56412a5067436cb38`).

| Step | Result |
| --- | --- |
| Pre-checks | #102 merged, and all four RC tags present and unchanged (`r1-rc1-app` `acdc424e`, `r1-rc1-corpus` `31f96492`, `r1-rc3-app` `13767a33`, `r1-rc3-corpus` `31f96492`). A dry run against the live `main` immediately beforehand was clean, with 0 skips |
| New branches | `release/r1` (R1 maintenance) and `release/r1.1` (R1.1 development), both at `bbfaf52b` |
| Archive tags | **20** annotated `archive/<branch>` tags. Each was confirmed on the remote to point at the planned tip before its branch was deleted |
| Pull requests | **28 closed** with a comment naming the baseline merge and where the work is kept. **#1 was already MERGED**: GitHub recorded it as merged when #102 brought its commits into `main`. **#101 was closed, not merged.** #7, #8, #9, #17 and #23 remain open for R1.1 item HK-1 |
| Deletions | **164 branches**: 143 fully contained, each tip checked unchanged and as an ancestor of `main`; 20 archived; and `release/r1-integration`. **0 skipped, 0 failures** |
| Result | **14 remote branches** remain, exactly as planned |

## 3. Branch structure now

| Branch | Role |
| --- | --- |
| `main` | Accepted line, containing the RC-3 baseline |
| `release/r1` | R1 maintenance: fixes to the RC-3 line only |
| `release/r1.1` | R1.1 development; topic branches start here |
| `claude/acq-01-config`, `claude/acq-02-config`, `claude/acq-03-config`, `claude/crawler-security-aftjabalpur`, `claude/desw-allowlist` | Crawler safeguards not yet incorporated (open PRs #8, #17, #23, #7, #9; HK-1) |
| `claude/v3-successor-inputs-digest-proposal`, `claude/v3-r2-b7-lifecycle-harness` | Pending proposals |
| `codex/v3-independent-assurance`, `claude/v3-successor`, `claude/v3-fable-corpus-qualification` | Active assurance and qualification records |
| `raw-data` | Secondary raw-file copy of official public sources |

## 4. What was not done

- No history was rewritten and nothing was force-pushed. No tag was moved or deleted.
- No evidence file was changed.
- Local worktrees and local branches on the development machine are untouched.
- Branch and tag protection (D8) is not yet applied; that is a separate settings change.
- Moving bulky outputs to Hugging Face (D9) was not done.
