"""Seeded-omission set: remove every candidate that cites any of N randomly picked law units, so a completeness reviewer can be scored.

A unit is (source, unit) from a candidate's authority list, for the Army Act and the Army Rules only. Only units cited by 1 to --max-cands
candidates are eligible, so that removal does not gut the set. The blind review copy drops extractor notes and merge data.

  python -I seed_omissions.py --candidates candidates.private.json --n 8 --seed 20261207 --out reduced.private.json --key OMISSION_KEY.private.json

Score afterwards with --score REVIEW.json (expects a "not_covered" list of {"unit": "AR:r.180" ...}): prints aggregates only.
"""
import argparse, collections, json, random, re

DROP = ("origin", "extractors", "pair_similarity", "extractor_disagreement", "partner_failed_checks", "open_question", "note", "searched", "ai_review_flags")
ap = argparse.ArgumentParser()
ap.add_argument("--candidates"); ap.add_argument("--n", type=int, default=8); ap.add_argument("--seed", type=int, default=20261207); ap.add_argument("--max-cands", type=int, default=4)
ap.add_argument("--out"); ap.add_argument("--key", required=True); ap.add_argument("--score"); ap.add_argument("--report")
a = ap.parse_args()


def units(c):
    return {f"{x['src']}:{x['unit']}" for x in c.get("authority") or [] if x.get("src") in ("AA", "AR") and x.get("unit")}


base = lambda u: re.sub(r"\(.*$", "", u)            # AR:r.180(2) -> AR:r.180
if a.score:
    K = json.load(open(a.key, encoding="utf-8")); R = json.load(open(a.score, encoding="utf-8"))
    named = {str(x.get("unit") if isinstance(x, dict) else x).replace(" ", "") for x in R.get("not_covered") or []}
    gone = set(K["units_with_no_remaining_candidate"]); picked = set(K["picked"])
    exact = {u for u in gone if u in named}
    loose = {u for u in gone if base(u) in {base(n) for n in named}}
    false_named = sorted(n for n in named if base(n) not in {base(u) for u in gone})
    rep = {"note": "Process measurement. Finding a planted omission is not evidence that the set is complete.",
           "units_left_without_any_candidate": len(gone), "picked": len(picked), "candidates_removed": K["removed_candidates"],
           "found_exact_unit": len(exact), "found_same_section_or_rule": len(loose), "missed": sorted(gone - loose),
           "units_named_that_were_not_planted": len(false_named),
           "units_named_that_were_not_planted_note": "Each is either a real gap left by the extractors or a false alarm; not adjudicated here."}
    if a.report:
        json.dump(rep, open(a.report, "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps(rep, indent=1))
else:
    D = json.load(open(a.candidates, encoding="utf-8")); C = D["candidates"]
    cnt = collections.Counter(u for c in C for u in units(c))
    elig = sorted(u for u, n in cnt.items() if 1 <= n <= a.max_cands)
    picked = sorted(random.Random(a.seed).sample(elig, min(a.n, len(elig))))
    kept = [c for c in C if not (units(c) & set(picked))]
    after = {u for c in kept for u in units(c)}
    key = {"picked": picked, "units_with_no_remaining_candidate": sorted(set(cnt) - after), "removed_candidates": len(C) - len(kept),
           "removed_ids": [c["id"] for c in C if units(c) & set(picked)], "units_before": len(cnt)}
    json.dump(key, open(a.key, "w", encoding="utf-8", newline="\n"), indent=1)
    json.dump({"stage": D.get("stage"), "candidates": [{k: v for k, v in c.items() if k not in DROP} for c in kept]}, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in key.items()}))
