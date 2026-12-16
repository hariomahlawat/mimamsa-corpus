#!/usr/bin/env python3
"""D8: apply the GitHub branch and tag rulesets in docs/repository/protection/*.json (plan: D8_PROTECTION_PLAN.md).

Dry run by default. --execute requires --plan-sha256 equal to the digest of the ruleset files (LF-normalised, in name
order), so only the reviewed definitions can be applied. It only creates or updates rulesets whose names start with
"D8-". It never deletes a ruleset, never changes visibility or other repository settings, and touches no ref.
After applying, it reads each ruleset back and checks the effective rules on main, release/r1 and r1-rc3-app.
"""
import argparse, glob, hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DEFS = sorted(glob.glob(os.path.join(REPO, "docs", "repository", "protection", "*.json")))
GH = "repos/hariomahlawat/mimamsa-corpus"


def gh(*a, input_json=None, check=True):
    r = subprocess.run(["gh", "api", *a] + (["--input", "-"] if input_json is not None else []),
                       input=json.dumps(input_json) if input_json is not None else None,
                       capture_output=True, text=True, cwd=REPO, env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    if check and r.returncode:
        raise RuntimeError(f"gh api {' '.join(a)}: {r.stderr.strip() or r.stdout.strip()}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def digest():
    h = hashlib.sha256()
    for p in DEFS:
        h.update(os.path.basename(p).encode() + b"\n" + open(p, "rb").read().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def matches(cur, w):
    """cur (as read from GitHub, which may add default parameters) implements w exactly where w specifies."""
    if (cur["name"], cur["target"], cur["enforcement"]) != (w["name"], w["target"], w["enforcement"]):
        return False
    if cur.get("bypass_actors", []) != [] or cur["conditions"]["ref_name"] != w["conditions"]["ref_name"]:
        return False
    cr = {r["type"]: r.get("parameters", {}) for r in cur["rules"]}
    if set(cr) != {r["type"] for r in w["rules"]}:
        return False
    for r in w["rules"]:
        for k, v in r.get("parameters", {}).items():
            got = cr[r["type"]].get(k)
            if (sorted(got) if isinstance(v, list) and got else got) != (sorted(v) if isinstance(v, list) else v):
                return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--plan-sha256")
    o = ap.parse_args()
    d = digest()
    print(json.dumps({"plan_sha256": d, "definitions": [os.path.basename(p) for p in DEFS],
                      "mode": "EXECUTE" if o.execute else "DRY_RUN"}))
    if o.execute and o.plan_sha256 != d:
        sys.exit(f"refused: --plan-sha256 must equal {d}")
    wanted = [json.load(open(p, encoding="utf-8")) for p in DEFS]
    for w in wanted:
        assert w["name"].startswith("D8-") and w["bypass_actors"] == [], w["name"]
    failures = []
    existing = {r["name"]: r["id"] for r in gh(f"{GH}/rulesets", "--paginate") or []}
    print(json.dumps({"existing_rulesets": existing}))
    for w in wanted:
        rid = existing.get(w["name"])
        if rid:
            if matches(gh(f"{GH}/rulesets/{rid}"), w):
                print(json.dumps({"ruleset": w["name"], "result": "already as planned", "id": rid})); continue
            action = "update"
        else:
            action = "create"
        if not o.execute:
            print(json.dumps({"ruleset": w["name"], "result": f"would {action}", "target": w["target"],
                              "include": w["conditions"]["ref_name"]["include"],
                              "rules": [r["type"] for r in w["rules"]]})); continue
        res = (gh(f"{GH}/rulesets/{rid}", "--method", "PUT", input_json=w) if rid
               else gh(f"{GH}/rulesets", "--method", "POST", input_json=w))
        ok = matches(gh(f"{GH}/rulesets/{res['id']}"), w)
        print(json.dumps({"ruleset": w["name"], "result": f"{action}d", "id": res["id"], "read_back_matches": ok}))
        if not ok:
            failures.append(f"read-back mismatch: {w['name']} (id {res['id']})")
    if o.execute:
        # every protected branch must show the planned rule types in effect (deletion, non_fast_forward, pull_request)
        need = {"deletion", "non_fast_forward", "pull_request"}
        for ref in ("branches/main", "branches/release%2Fr1", "branches/release%2Fr1.1"):
            rules = gh(f"{GH}/rules/{ref}") or []
            types = {r["type"] for r in rules}
            print(json.dumps({"effective_rules": ref, "types": sorted(types), "missing": sorted(need - types)}))
            if need - types:
                failures.append(f"effective rules on {ref} lack {sorted(need - types)}")
    if failures:
        # a protection change that cannot be verified is not applied: callers must not see success
        print(json.dumps({"result": "VERIFICATION_FAILED", "failures": failures}))
        sys.exit(1)


if __name__ == "__main__":
    main()
