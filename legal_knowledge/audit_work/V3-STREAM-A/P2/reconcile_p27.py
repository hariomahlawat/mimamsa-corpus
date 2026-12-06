"""V3 Stream A P2-7: reconcile the independent reassessment of the BORDERLINE relevance items into the decisions register.

Two blind passes reviewed every P2-3 BORDERLINE item from P2-7 evidence (relevance_evidence_p27.py; best readable text:
page OCR, image OCR or the derivative), under RELEVANCE_REVIEW_CRITERIA.md with its P2-7 addendum (R3, N4):
  pass 1  claude-streamA-p27-pass1 (general-purpose subagents, default model)
  pass 2  claude-streamA-p27-pass2 (general-purpose subagents, a different model; never shown pass 1)
Rule (conservative, as the addendum states):
  * both passes RELEVANT, or both NOT_RELEVANT -> that decision (AGREED; pass-1 criterion and rationale, both recorded);
  * both BORDERLINE -> BORDERLINE (pass-1 B-code) and the item stays in the review queue;
  * otherwise -> BORDERLINE: the B-code of the pass that chose BORDERLINE, else B4 (R vs N disagreement). Never RELEVANT.
Each register row for a reassessed item is replaced by a new row that keeps the P2-3 decision verbatim under `p2_3`
(nothing is lost); rows that were not BORDERLINE are untouched. Every pass row is validated: exactly the BORDERLINE
population, one row per item, a known code whose letter matches the decision, rationale <= 300 chars.

    python -I reconcile_p27.py --decisions RELEVANCE_DECISIONS.jsonl --work <scratch p27 dir> --out RELEVANCE_DECISIONS.jsonl
        [--summary P27_RECONCILIATION.json] [--check]
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
from pathlib import Path

CODES = {"RELEVANT": {"R1", "R2", "R3"}, "NOT_RELEVANT": {"N1", "N2", "N3", "N4"}, "BORDERLINE": {"B3", "B4"}}
P1, P2 = "claude-streamA-p27-pass1", "claude-streamA-p27-pass2"


def load(pattern: str, population: set) -> tuple[dict, list[str]]:
    out, problems = {}, []
    for f in sorted(glob.glob(pattern)):
        for n, line in enumerate(open(f, encoding="utf-8"), 1):
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                problems.append(f"{Path(f).name}:{n} not JSON")
                continue
            k = (d.get("doc_id"), d.get("sha256"))
            if k not in population:
                problems.append(f"{Path(f).name}:{n} not in the BORDERLINE population: {k}")
            elif k in out:
                problems.append(f"{Path(f).name}:{n} duplicate {k}")
            elif d.get("criterion") not in CODES.get(d.get("decision"), ()):
                problems.append(f"{Path(f).name}:{n} code {d.get('criterion')} does not fit {d.get('decision')}")
            elif len(d.get("rationale") or "") > 300 or not d.get("rationale"):
                problems.append(f"{Path(f).name}:{n} rationale missing or > 300 chars")
            else:
                out[k] = {"decision": d["decision"], "criterion": d["criterion"], "rationale": d["rationale"],
                          "page": d.get("page")}
    missing = population - set(out)
    if missing:
        problems.append(f"{len(missing)} items without a decision, e.g. {sorted(missing)[:3]}")
    return out, problems


def reconcile(p1: dict, p2: dict) -> tuple[str, str, str]:
    a, b = p1["decision"], p2["decision"]
    if a == b:
        return a, p1["criterion"], "AGREED" if a != "BORDERLINE" else "BOTH_BORDERLINE"
    if a == "BORDERLINE":
        return "BORDERLINE", p1["criterion"], "DISAGREED_TO_BORDERLINE"
    if b == "BORDERLINE":
        return "BORDERLINE", p2["criterion"], "DISAGREED_TO_BORDERLINE"
    return "BORDERLINE", "B4", "DISAGREED_TO_BORDERLINE"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary", default="P27_RECONCILIATION.json")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--round2", action="store_true", help="apply <work>/round2 (ONLY.txt, pass1_NN, pass2_NN)")
    a = ap.parse_args(argv)
    rows = [json.loads(x) for x in open(a.decisions, encoding="utf-8") if x.strip()]
    # idempotent: an already reassessed row is reconciled again from its preserved P2-3 decision
    base = [r["p2_3"] if "p2_3" in r else r for r in rows]
    pop = {(r["doc_id"], r["sha256"]) for r in base if r["decision"] == "BORDERLINE"}
    first, pr1 = load(str(Path(a.work) / "pass1_[0-9][0-9].jsonl"), pop)
    second, pr2 = load(str(Path(a.work) / "pass2_[0-9][0-9].jsonl"), pop)
    if pr1 or pr2:
        print(json.dumps({"problems_pass1": pr1[:20], "problems_pass2": pr2[:20]}, indent=1))
        return 1
    # round 2 (optional): items whose round-1 evidence was not page OCR were re-reviewed blind on whole-copy page OCR
    # by two new passes; for those items round 2 supersedes round 1 (round 1 is kept on the row).
    r2dir = Path(a.work) / "round2"
    round1 = {}
    if a.round2:
        pop2 = {k for k in pop if k[1] in set((r2dir / "ONLY.txt").read_text(encoding="utf-8").split())}
        f2, q1 = load(str(r2dir / "pass1_[0-9][0-9].jsonl"), pop2)
        s2, q2 = load(str(r2dir / "pass2_[0-9][0-9].jsonl"), pop2)
        if q1 or q2:
            print(json.dumps({"problems_round2_pass1": q1[:20], "problems_round2_pass2": q2[:20]}, indent=1))
            return 1
        for k in pop2:
            round1[k] = {"first_pass": {**first[k], "reviewer": P1}, "second_pass": {**second[k], "reviewer": P2},
                         "evidence": "P2-7 round 1 (native text layer or image OCR)"}
            first[k], second[k] = f2[k], s2[k]
    out, moves = [], collections.Counter()
    for r in base:
        k = (r["doc_id"], r["sha256"])
        if k not in pop:
            out.append(r)
            continue
        dec, crit, how = reconcile(first[k], second[k])
        src = first[k]
        rationale = src["rationale"] if how != "DISAGREED_TO_BORDERLINE" else (
            f"Passes disagree (pass 1 {first[k]['decision']} {first[k]['criterion']}; pass 2 {second[k]['decision']} "
            f"{second[k]['criterion']}); kept BORDERLINE for review. Both rationales are recorded.")[:300]
        out.append({"doc_id": r["doc_id"], "sha256": r["sha256"], "decision": dec, "criterion": crit,
                    "rationale": rationale, "page": src.get("page"), "reviewer": "claude-streamA-relevance-reassessment",
                    "reviewer_kind": "PRODUCER_OPERATOR", "reassessment": "P2-7",
                    "first_pass": {**first[k], "reviewer": P1 + ("-round2" if k in round1 else "")},
                    "second_pass": {**second[k], "reviewer": P2 + ("-round2" if k in round1 else "")},
                    "reconciliation": how, "p2_3": r,
                    **({"round": 2, "evidence": "whole-copy page OCR", "round1": round1[k]} if k in round1 else
                       {"round": 1})})
        moves[(r["criterion"], dec, crit)] += 1
    body = "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in out).encode("utf-8")
    p27 = [r for r in out if r.get("reassessment") == "P2-7"]
    summary = {"record_kind": "v3_streamA_p27_reconciliation", "population": len(pop),
               "decisions_after": dict(collections.Counter(r["decision"] for r in p27)),
               "criteria_after": dict(sorted(collections.Counter(r["criterion"] for r in p27).items())),
               "reconciliation": dict(collections.Counter(r["reconciliation"] for r in p27)),
               "pass1_decisions": dict(collections.Counter(v["decision"] for v in first.values())),
               "pass2_decisions": dict(collections.Counter(v["decision"] for v in second.values())),
               "by_p2_3_code": {f"{a_}->{b_}:{c_}": n for (a_, b_, c_), n in sorted(moves.items())},
               "round2_items": len(round1),
               "round2_changed_from_round1": sum(1 for r in p27 if r.get("round") == 2 and (
                   reconcile(r["round1"]["first_pass"], r["round1"]["second_pass"])[0] != r["decision"])),
               "register_rows": len(out), "register_sha256": hashlib.sha256(body).hexdigest()}
    sb = (json.dumps(summary, indent=1) + "\n").encode("utf-8")
    if a.check:
        ok = Path(a.out).read_bytes() == body and Path(a.summary).read_bytes() == sb
        print(json.dumps({"check": "OK" if ok else "DIFFERS"}))
        return 0 if ok else 1
    Path(a.out).write_bytes(body)
    Path(a.summary).write_bytes(sb)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
