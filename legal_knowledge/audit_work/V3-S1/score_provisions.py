"""Score RetrievalEval --provision-experiment output. Development sets only; the two sets are reported separately,
never pooled. Small-set figures are counts and proportions on these questions, not accuracy rates.

Per method and set: primary recall at 10 and 20 (mean over questions of the share of primary gold in the top k), mean
reciprocal rank of the first primary, consequential recall at 20 and 50 (SET2), questions with every primary and
consequential provision in the top 20; 95% bootstrap intervals over questions and paired intervals of the difference
against reference methods (2,000 resamples, seed fixed, as in the research scripts).
  python -I score_provisions.py runs/provisions.json [more.json ...] --out runs/provisions_scores.json --md runs/provisions_scores.md
"""
import argparse, json, random

ap = argparse.ArgumentParser()
ap.add_argument("runs", nargs="+"); ap.add_argument("--out", required=True); ap.add_argument("--md", required=True)
a = ap.parse_args()
R = [json.load(open(p, encoding="utf-8")) for p in a.runs]
BIG = 10 ** 6
B, SEED = 2000, 20261207


def merged(name):
    """Questions of one set with the runs of every input file merged (same question order in each file)."""
    qs = None
    for r in R:
        if name not in r["sets"]:
            continue
        if qs is None:
            qs = [dict(q, runs=dict(q["runs"])) for q in r["sets"][name]]
        else:
            for q, q2 in zip(qs, r["sets"][name]):
                assert q["id"] == q2["id"]
                q["runs"].update(q2["runs"])
    return qs or []


def recall(run, gold, k):
    if not gold:
        return None
    pos = {x: i + 1 for i, x in enumerate(run)}
    return sum(1 for g in gold if pos.get(g, BIG) <= k) / len(gold)


def rr(run, gold):
    pos = [i + 1 for i, x in enumerate(run) if x in gold]
    return 1.0 / pos[0] if pos else 0.0


def boot(vals, seed=SEED):
    v = [x for x in vals if x is not None]
    if not v:
        return None
    rnd = random.Random(seed)
    ms = sorted(sum(rnd.choice(v) for _ in v) / len(v) for _ in range(B))
    return [round(ms[int(0.025 * B)], 3), round(ms[int(0.975 * B) - 1], 3)]


def paired(x, y, seed=SEED):
    d = [a - b for a, b in zip(x, y) if a is not None and b is not None]
    if not d:
        return None
    rnd = random.Random(seed)
    ms = sorted(sum(rnd.choice(d) for _ in d) / len(d) for _ in range(B))
    return {"mean": round(sum(d) / len(d), 3), "interval": [round(ms[int(0.025 * B)], 3), round(ms[int(0.975 * B) - 1], 3)]}


REFS = ["LEX[RAW]", "LEX[GLOSS]"]
out = {"inputs": [{k: r.get(k) for k in ("code_commit", "site_release", "units", "army_units", "printed_references", "army_reference_edges",
                                       "unresolved_references", "glossary", "local_terms", "embedding", "gold_keys_not_in_index", "lexical_latency_ms_p50")} for r in R],
       "bootstrap": {"resamples": B, "seed": SEED}, "sets": {}}
md = []
for name in ("SET1", "SET2"):
    qs = merged(name)
    if not qs:
        continue
    methods = list(qs[0]["runs"])
    res = {}
    per = {}
    for m in methods:
        p10 = [recall(q["runs"][m], q["primary"], 10) for q in qs]
        p20 = [recall(q["runs"][m], q["primary"], 20) for q in qs]
        c20 = [recall(q["runs"][m], q["consequential"], 20) for q in qs]
        c50 = [recall(q["runs"][m], q["consequential"], 50) for q in qs]
        mrr = [rr(q["runs"][m], set(q["primary"])) for q in qs]
        full = sum(1 for q in qs if q["primary"] and all(g in q["runs"][m][:20] for g in q["primary"] + q["consequential"]))
        per[m] = {"p10": p10, "c20": c20}
        mean = lambda v: round(sum(x for x in v if x is not None) / max(1, sum(1 for x in v if x is not None)), 3)
        res[m] = {"primary_recall_10": mean(p10), "primary_recall_10_interval": boot(p10), "primary_recall_20": mean(p20), "mrr_first_primary": mean(mrr),
                  "consequential_recall_20": mean(c20) if any(x is not None for x in c20) else None,
                  "consequential_recall_50": mean(c50) if any(x is not None for x in c50) else None,
                  "questions_everything_in_top20": full, "questions": len(qs)}
    for m in methods:
        for ref in REFS:
            if ref in per and m != ref:
                res[m][f"vs {ref} primary_recall_10"] = paired(per[m]["p10"], per[ref]["p10"])
                if res[m]["consequential_recall_20"] is not None:
                    res[m][f"vs {ref} consequential_recall_20"] = paired(per[m]["c20"], per[ref]["c20"])
    out["sets"][name] = res
    fired = sum(1 for q in qs if q.get("glossary_entries"))
    md.append(f"### {name} ({len(qs)} questions; glossary fired on {fired})\n")
    md.append("| Method | Primary recall@10 [95%] | vs LEX[RAW] [paired 95%] | vs LEX[GLOSS] [paired 95%] | Primary recall@20 | MRR | Consequential recall@20 | vs LEX[GLOSS] [paired 95%] | Consequential recall@50 | All in top 20 |")
    md.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    f = lambda p: "" if not p else f"{p['mean']:+.2f} [{p['interval'][0]:+.2f}, {p['interval'][1]:+.2f}]" + (" **+**" if p["interval"][0] > 0 else " **-**" if p["interval"][1] < 0 else "")
    for m in methods:
        x = res[m]
        iv = x["primary_recall_10_interval"]
        md.append(f"| `{m}` | {x['primary_recall_10']:.2f} [{iv[0]:.2f}, {iv[1]:.2f}] | {f(x.get('vs LEX[RAW] primary_recall_10'))} | {f(x.get('vs LEX[GLOSS] primary_recall_10'))} | "
                  f"{x['primary_recall_20']:.2f} | {x['mrr_first_primary']:.2f} | {'' if x['consequential_recall_20'] is None else f'{x[chr(99)+'onsequential_recall_20']:.2f}'} | "
                  f"{f(x.get('vs LEX[GLOSS] consequential_recall_20'))} | {'' if x['consequential_recall_50'] is None else f'{x[chr(99)+'onsequential_recall_50']:.2f}'} | {x['questions_everything_in_top20']} |")
    md.append("")
json.dump(out, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1)
open(a.md, "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
print("\n".join(md))
