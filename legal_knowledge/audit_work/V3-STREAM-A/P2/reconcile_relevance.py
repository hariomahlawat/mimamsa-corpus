"""V3 Stream A P2-3: reconcile first-pass item reviews with the independent second pass into one decisions register.

Rule (conservative):
- an item with no second-pass decision keeps its first-pass decision;
- first and second pass agree on the decision -> that decision (second-pass criterion and rationale);
- they disagree -> BORDERLINE (the second pass's B-criterion when it chose BORDERLINE, else B4), never RELEVANT.
The second pass covered every first-pass RELEVANT decision and a seeded sample of 90 NOT_RELEVANT decisions.
Run: python -I reconcile_relevance.py --work <scratch relevance dir> --out <REPO>/.../P2/RELEVANCE_DECISIONS.jsonl
"""
import argparse
import collections
import glob
import json
from pathlib import Path

REVIEWER = "claude-streamA-relevance-review"


def load(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for line in open(f, encoding="utf-8"):
            if line.strip():
                d = json.loads(line)
                k = (d["doc_id"], d["sha256"])
                if k in out:
                    raise SystemExit(f"duplicate decision {k} in {f}")
                out[k] = d
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    first = load(str(Path(a.work) / "decisions_[0-9][0-9].jsonl"))
    second = load(str(Path(a.work) / "verify_[0-9].decisions.jsonl"))
    if set(second) - set(first):
        raise SystemExit("second-pass item without a first-pass decision")
    rows, c = [], collections.Counter()
    for k in sorted(first, key=lambda x: (x[0], x[1])):
        f, s = first[k], second.get(k)
        fp = {x: f[x] for x in ("decision", "criterion")}
        if s is None:
            dec, crit, rat, page, how = f["decision"], f["criterion"], f["rationale"], f["page"], "FIRST_PASS_ONLY"
        elif s["decision"] == f["decision"]:
            dec, crit, rat, page, how = s["decision"], s["criterion"], s["rationale"], s["page"], "AGREED"
        else:
            dec = "BORDERLINE"
            crit = s["criterion"] if s["decision"] == "BORDERLINE" else "B4"
            rat, page, how = s["rationale"], s["page"], "DISAGREED_HELD_BORDERLINE"
        c[(how, f["decision"], dec)] += 1
        rows.append({"doc_id": k[0], "sha256": k[1], "decision": dec, "criterion": crit, "rationale": rat[:300], "page": page,
                     "first_pass": fp, "second_pass": ({x: s[x] for x in ("decision", "criterion")} if s else None),
                     "reconciliation": how, "reviewer": REVIEWER, "reviewer_kind": "PRODUCER_OPERATOR"})
    Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    print(json.dumps({"items": len(rows), "final": dict(collections.Counter(r["decision"] for r in rows)),
                      "by_path": {"|".join(k): v for k, v in sorted(c.items())}}, indent=1))


if __name__ == "__main__":
    main()
