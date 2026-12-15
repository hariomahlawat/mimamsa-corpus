# D8: branch and tag protection plan (15 Dec 2026)

**Status: APPLIED 15 Dec 2026 (owner-authorised, together with D8-X).** See §6.

**Plan digest:** `8217ce9440a8c501cef517763b68f0530d9aeb003011cf5b3c7ccdabbbc6a052`. This is the SHA-256 of the four
files in `protection/`, in name order with LF line endings. The script applies nothing else.

## 1. Rulesets

| Ruleset | Applies to | Rules | Effect |
| --- | --- | --- | --- |
| `D8-main` | `main` | Block deletion; block force-push; **require a pull request**; **merge commits only** | `main` changes only by a merged PR. A squash or rebase can no longer drop RC tags out of its history |
| `D8-release-branches` | `release/**` (`release/r1`, `release/r1.1` and future ones) | Block deletion; block force-push; require a pull request (merge or squash) | Topic branches reach a release branch only by PR, as `DEVELOPMENT_WORKFLOW.md` requires |
| `D8-record-branches` | `raw-data`, `codex/v3-independent-assurance`, `claude/v3-successor`, `claude/v3-fable-corpus-qualification` | Block deletion; block force-push | Their writers can still push normally. Existing records cannot be rewritten or deleted |
| `D8-immutable-tags` | tags `r*-rc*` (all RC tags), `r[0-9]*.[0-9]*` (future release tags such as `r1.0`) and `archive/**` | Block deletion; block update, so a tag cannot be moved; block force-push | Existing RC and archive tags become permanent. New tags can still be **created** |

**Pull-request review count is 0.** GitHub does not let anyone approve their own pull request, and the owner is the
only maintainer. Requiring one approval would therefore block every merge. The PR requirement still prevents direct
pushes, and acceptance stays with Codex and the owner as it is now.

## 2. Two consequences to accept

1. **There are no bypass actors, not even the owner.** Claude, Codex and the owner all push with the same GitHub
   account, so any bypass given to the owner would also apply to every agent. As a result:
   - the owner also changes `main` and the release branches only by PR;
   - in an emergency, the owner can switch a ruleset off in *Settings → Rules → Rulesets*, which is a visible
     change. Agents will not do this.
2. **No status checks are required yet.** Every workflow that runs on pull requests is path-filtered: `app-ci`,
   `legal-audit-kit-ci`, `crawler-security-ci` and `hf-sync-guard-ci`. A required check would never report on a PR
   that doesn't touch those paths, and that would block the PR. **R1.1 proposal:** add a small workflow that always
   runs and summarises the others, then require it.

## 3. Not changed

- Repository visibility, merge settings and Actions settings stay as they are. Rebase merging stays allowed for topic
  branches.
- The 5 crawler safeguard and pending-proposal branches are not protected, so their authors can rebase them.
- Hugging Face is not affected, and no ref is created, moved or deleted.
- Rulesets can be switched off later in *Settings → Rules*; nothing about this is permanent.

## 4. Applying

```
python -I tools/repo/apply_protection.py                                   # dry run (done 15 Dec: 4 × would create)
python -I tools/repo/apply_protection.py --execute --plan-sha256 8217ce9440a8c501cef517763b68f0530d9aeb003011cf5b3c7ccdabbbc6a052
```

The script:
- creates the four `D8-*` rulesets, or updates them if they already exist;
- reads each one back and confirms it matches the definition;
- lists the rules now in force on `main`, `release/r1` and `release/r1.1`.

It never deletes a ruleset.

## 5. Correction to the retirement record, with a proposed follow-up

**The correction.** PR #7 (`claude/crawler-security-aftjabalpur`) was kept open because it was thought to hold an
unincorporated crawler-security CI workflow. The check that found the workflow missing was a **false negative**: the
shell rewrote the `<ref>:<path>` argument.
- `main` has `.github/workflows/crawler-security-ci.yml`, and in a later version than the branch, from C13-A9 (`2185a2c8`).
- The `aftjabalpur.in` block is in `crawler/config.py` (`NEVER_CONTACT`).
- The branch's 2 unique commits are therefore superseded.

**The other four kept branches were re-checked with correct quoting**, and their work is genuinely missing from `main`:
- #8, #17 and #23: `require_https` and the integrity check, which appear 0 times on `main`;
- #9: the DESW allow-list, which appears 0 times on `main`.

**Proposed follow-up D8-X** (also needs authorisation):
- create an annotated tag `archive/claude/crawler-security-aftjabalpur`;
- close #7 with a reference to the baseline;
- delete the branch.

This leaves 13 branches, and HK-1 then covers only #8, #9, #17 and #23.

**Also noted for R1.1:** pushing the 20 archive tags started several workflow runs, because those workflows have
untagged `push` triggers. A `tags-ignore: ['**']` line, or branch filters, would stop that. It is an engineering
change to the workflows, not a protection setting.

## 6. Execution record (15 Dec 2026)

**D8-X, completed first:**
- annotated tag `archive/claude/crawler-security-aftjabalpur` created at `feec0103`, and confirmed on the remote;
- PR #7 closed with a reference to the baseline;
- branch deleted.

**13 remote branches** remain.

**D8:** `apply_protection.py --execute` ran with digest `8217ce94…`; the log is `inventory/d8_apply.log.jsonl`. The
four rulesets were created, and each one read back exactly as defined:

| Ruleset | ID |
| --- | --- |
| `D8-main` | 29587583 |
| `D8-release-branches` | 29587584 |
| `D8-record-branches` | 29587586 |
| `D8-immutable-tags` | 29587587 |

No ruleset has a bypass actor. Effective rules, read back from the API:

| Branch | Rules |
| --- | --- |
| `main`, `release/r1`, `release/r1.1` | deletion, non_fast_forward, pull_request |
| `raw-data` and the three record branches | deletion, non_fast_forward |
| Safeguard and proposal branches | none |
| RC, release and archive tags | deletion, update, non_fast_forward |

**Live check:** this record was committed on `release/r1` and pushed there directly. GitHub **refused** the push,
because the ruleset requires a pull request. It was then merged through a pull request.
