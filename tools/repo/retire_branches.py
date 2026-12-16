#!/usr/bin/env python3
"""Controlled R1 branch retirement (plan: docs/repository/BRANCH_RETIREMENT_R1.md).

Dry run by default. Execution needs --execute AND --plan-sha256 equal to the sha256 of the committed plan CSVs, so
only the exact reviewed list can run. Never force-pushes, never moves or deletes a tag, and never rewrites history.

Order (each step re-verifies against the live remote, and anything that differs from the plan is SKIPPED, not forced):
  0. Preconditions: origin/main contains the planned consolidation head; the RC tags exist and are unchanged.
  1. Create release/r1 (maintenance) and release/r1.1 (development) at origin/main, unless they exist already.
  2. ARCHIVE_TAG_THEN_DELETE: the branch tip still equals the planned tip -> annotated tag archive/<branch> at that
     tip -> push the tag -> confirm the remote tag peels to the tip.
  3. Close each planned PR with a comment referencing the baseline merge commit (and its archive tag, if any).
  4. Delete: DELETE branches only if the tip equals the planned tip AND is an ancestor of origin/main; archived branches
     only if their archive tag was verified in step 2. RETAIN branches are never touched.
Every action is appended to a JSONL log.
"""
import argparse, csv, datetime, hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
INV = os.path.join(REPO, "docs", "repository", "inventory")
BRANCHES = os.path.join(INV, "branch_retirement_r1.csv")
PRS = os.path.join(INV, "pr_closure_r1.csv")
GH_REPO = "hariomahlawat/mimamsa-corpus"
RC_TAGS = {"r1-rc1-app", "r1-rc1-corpus", "r1-rc3-app", "r1-rc3-corpus"}
NEW_BRANCHES = ("release/r1", "release/r1.1")


def run(*a, check=True):
    r = subprocess.run(list(a), cwd=REPO, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(a)}: {r.stderr.strip()}")
    return r


def git(*a, check=True):
    return run("git", *a, check=check)


def plan_sha256():
    h = hashlib.sha256()
    for p in (BRANCHES, PRS):
        h.update(open(p, "rb").read().replace(b"\r\n", b"\n"))  # line-ending independent (core.autocrlf)
    return h.hexdigest()


def remote_heads():
    out = git("ls-remote", "--heads", "origin").stdout
    return {l.split("\t")[1][len("refs/heads/"):]: l.split("\t")[0] for l in out.splitlines() if l}


def remote_tags():
    out = git("ls-remote", "--tags", "origin").stdout
    t = {}
    for l in out.splitlines():
        oid, ref = l.split("\t")
        name = ref[len("refs/tags/"):]
        if name.endswith("^{}"):
            t.setdefault(name[:-3], {})["peeled"] = oid
        else:
            t.setdefault(name, {})["obj"] = oid
    return t


def is_ancestor(a, b):
    return git("merge-base", "--is-ancestor", a, b, check=False).returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--consolidation-head", required=True, help="planned release/r1-integration head merged by #102")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--plan-sha256")
    ap.add_argument("--log", default=os.path.join(REPO, "..", "branch_retirement_r1.log.jsonl"))
    o = ap.parse_args()
    ex = o.execute
    psha = plan_sha256()
    if ex and o.plan_sha256 != psha:
        sys.exit(f"refused: --plan-sha256 must equal the committed plan digest {psha}")
    log = open(o.log, "a", encoding="utf-8") if ex else None

    def rec(**k):
        k["at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        print(json.dumps(k))
        if log:
            log.write(json.dumps(k) + "\n"); log.flush()

    branches = list(csv.DictReader(open(BRANCHES, encoding="utf-8")))
    prs = list(csv.DictReader(open(PRS, encoding="utf-8")))
    git("fetch", "--prune", "--tags", "origin")
    heads, tags = remote_heads(), remote_tags()
    main_oid = heads["main"]
    pre = {"plan_sha256": psha, "main": main_oid, "mode": "EXECUTE" if ex else "DRY_RUN"}
    pre["consolidation_merged"] = is_ancestor(o.consolidation_head, main_oid)
    pre["rc_tags_present"] = sorted(RC_TAGS & set(tags))
    rec(step=0, **pre)
    if set(pre["rc_tags_present"]) != RC_TAGS:
        sys.exit("refused: an RC tag is missing")
    if not pre["consolidation_merged"]:
        msg = "consolidation PR #102 is not merged into main"
        if ex:
            sys.exit(f"refused: {msg}")
        rec(step=0, note=f"DRY RUN ONLY: {msg}; ancestry below is checked against the consolidation head instead")
    base = main_oid if pre["consolidation_merged"] else o.consolidation_head

    # 1. new structure
    for nb in NEW_BRANCHES:
        if nb in heads:
            rec(step=1, branch=nb, result="exists", tip=heads[nb])
        elif ex:
            git("push", "origin", f"{main_oid}:refs/heads/{nb}")
            rec(step=1, branch=nb, result="created", tip=main_oid)
        else:
            rec(step=1, branch=nb, result="would create", at="origin/main")

    # 2. archive tags
    archived_ok = set()
    for b in branches:
        if b["action"] != "ARCHIVE_TAG_THEN_DELETE":
            continue
        name, tip, tag = b["branch"], b["tip"], f"archive/{b['branch']}"
        live = heads.get(name)
        if live != tip:
            rec(step=2, branch=name, result="SKIP: tip moved or branch gone", planned=tip, live=live); continue
        if tag in tags:
            ok = tags[tag].get("peeled") == tip
            rec(step=2, branch=name, tag=tag, result="tag exists" + ("" if ok else " AT A DIFFERENT COMMIT: SKIP"))
            if ok:
                archived_ok.add(name)
            continue
        if not ex:
            rec(step=2, branch=name, tag=tag, result="would tag", tip=tip, unique_commits=b["unique_commits"]); continue
        msg = (f"Archive of branch {name} at {tip}, retired in the R1 consolidation (plan {psha[:12]}). "
               f"{b['unique_commits']} commits not in the consolidated baseline. {b['reason']}")
        git("tag", "-a", tag, tip, "-m", msg)
        git("push", "origin", f"refs/tags/{tag}")
        peeled = remote_tags().get(tag, {}).get("peeled")
        if peeled == tip:
            archived_ok.add(name)
        rec(step=2, branch=name, tag=tag, result="tagged" if peeled == tip else "TAG VERIFY FAILED", peeled=peeled)

    # 3. close PRs
    merge_ref = main_oid[:12]
    for p in prs:
        if not p["pr_action"].startswith("CLOSE"):
            continue
        n, head = p["pr"], p["head"]
        br = next((b for b in branches if b["branch"] == head), None)
        where = (f"tag `archive/{head}`" if br and br["action"] == "ARCHIVE_TAG_THEN_DELETE"
                 else "`main` (all commits contained)")
        body = (f"Closed as superseded by the R1 consolidated baseline: #102, merged into `main` at {merge_ref}. "
                f"RC-3 is a conditionally accepted technical baseline (`r1-rc3-app`, `r1-rc3-corpus`), not an "
                f"operational release. This work is preserved in {where}. Plan: "
                f"`docs/repository/BRANCH_RETIREMENT_R1.md` ({psha[:12]}). New work targets `release/r1.1`.")
        if not ex:
            rec(step=3, pr=n, result="would close", preserved_in=where); continue
        state = json.loads(run("gh", "pr", "view", n, "--repo", GH_REPO, "--json", "state").stdout)["state"]
        if state != "OPEN":
            rec(step=3, pr=n, result=f"already {state}"); continue
        run("gh", "pr", "close", n, "--repo", GH_REPO, "--comment", body)
        rec(step=3, pr=n, result="closed")

    # 4. delete
    for b in branches:
        name, tip, act = b["branch"], b["tip"], b["action"]
        if act == "RETAIN":
            continue
        live = heads.get(name)
        if name == "release/r1-integration" and not pre["consolidation_merged"]:
            rec(step=4, branch=name, result="SKIP: consolidation not merged"); continue
        if live is None:
            rec(step=4, branch=name, result="already gone"); continue
        if name == "release/r1-integration":
            tip = live  # its tip advances with the plan commits themselves; ancestry of main is the sole test
        if live != tip:
            rec(step=4, branch=name, result="SKIP: tip moved", planned=tip, live=live); continue
        if act == "DELETE" and not is_ancestor(tip, base):
            rec(step=4, branch=name, result="SKIP: not an ancestor of main"); continue
        if act == "ARCHIVE_TAG_THEN_DELETE" and ex and name not in archived_ok:
            rec(step=4, branch=name, result="SKIP: archive tag not verified"); continue
        if not ex:
            rec(step=4, branch=name, result="would delete", action=act, tip=tip); continue
        git("push", "origin", "--delete", f"refs/heads/{name}")
        rec(step=4, branch=name, result="deleted", tip=tip)

    rec(step="done", remote_branches_after=len(remote_heads()) if ex else None)


if __name__ == "__main__":
    main()
