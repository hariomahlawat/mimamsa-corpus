"""Reference lexical baseline for the retrieval evaluation. Pure Python BM25 over whole documents.

This is a yardstick for the evaluation method. It is NOT the application search and not a proposal to replace it.
Relevance lists are incomplete (known items only), so recall here is a lower bound on known items.

  python -I bm25_baseline.py --text-dir <corpus text dir> --queries dev_queries.json
"""
import argparse, json, math, os, re, collections, hashlib

ap = argparse.ArgumentParser()
ap.add_argument("--text-dir", required=True)
ap.add_argument("--queries", required=True)
ap.add_argument("--out", default=None)
a = ap.parse_args()

STOP = set("the of and to in a is that for on by be as with it or at this was which an are not from has have had his he been were shall any such may no under but can does do who when its".split())


def tok(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 1]


docs = sorted(f[:-4] for f in os.listdir(a.text_dir) if f.startswith(("sc-", "hc-")))
post = collections.defaultdict(dict)
dl = {}
for i, d in enumerate(docs):
    c = collections.Counter(tok(open(os.path.join(a.text_dir, d + ".txt"), encoding="utf-8", errors="replace").read()))
    dl[i] = sum(c.values())
    for w, n in c.items():
        post[w][i] = n
N = len(docs)
avg = sum(dl.values()) / N
k1, b = 1.2, 0.75


def search(q, k=100):
    s = collections.defaultdict(float)
    for w in set(tok(q)):
        p = post.get(w)
        if not p:
            continue
        idf = math.log(1 + (N - len(p) + 0.5) / (len(p) + 0.5))
        for i, n in p.items():
            s[i] += idf * n * (k1 + 1) / (n + k1 * (1 - b + b * dl[i] / avg))
    return [docs[i] for i, _ in sorted(s.items(), key=lambda x: (-x[1], docs[x[0]]))[:k]]


Q = json.load(open(a.queries, encoding="utf-8"))
rows = []
agg = collections.defaultdict(collections.Counter)
docset = set(docs)
for q in Q["queries"]:
    r = search(q["q"])
    rel = q["relevant"]
    ranks = {x: (r.index(x) + 1 if x in r else None) for x in rel}
    best = min([v for v in ranks.values() if v] or [0])
    row = {"id": q["id"], "class": q["class"], "ranks": ranks, "first_relevant_rank": best or None,
           "recall_at_10": sum(1 for v in ranks.values() if v and v <= 10) / len(rel),
           "recall_at_20": sum(1 for v in ranks.values() if v and v <= 20) / len(rel),
           "relevant_not_in_corpus_text": [x for x in rel if x not in docset]}
    sup = q.get("superseded_if_ranked_first")
    if sup:
        s0 = ranks.get(sup[0])
        row["superseded_ranked_above_current"] = bool(s0 and all((ranks.get(x) or 10 ** 9) > s0 for x in rel if x not in sup))
    rows.append(row)
    g = agg[q["class"]]
    g["n"] += 1
    g["hit1"] += best == 1
    g["hit10"] += 0 < best <= 10
    g["hit20"] += 0 < best <= 20
    g["none100"] += best == 0
    g["r10"] += row["recall_at_10"]
    g["r20"] += row["recall_at_20"]
    g["mrr"] += (1 / best if best else 0)

summary = {c: {"queries": g["n"], "first_relevant_at_1": g["hit1"], "any_relevant_in_top_10": g["hit10"],
               "any_relevant_in_top_20": g["hit20"], "none_in_top_100": g["none100"],
               "mean_recall_at_10": round(g["r10"] / g["n"], 3), "mean_recall_at_20": round(g["r20"] / g["n"], 3),
               "mrr": round(g["mrr"] / g["n"], 3)} for c, g in agg.items()}
out = {"set_id": Q["set_id"], "queries_sha256": hashlib.sha256(open(a.queries, "rb").read()).hexdigest(), "documents": N,
       "method": "BM25 k1=1.2 b=0.75, whole document, no stemming, no fields", "summary": summary, "per_query": rows}
dest = a.out or os.path.join(os.path.dirname(os.path.abspath(a.queries)), "BASELINE_BM25.json")
json.dump(out, open(dest, "w", encoding="utf-8"), indent=1)
print(json.dumps(summary, indent=1))
for r in rows:
    print(r["id"], r["first_relevant_rank"], list(r["ranks"].values()), r.get("superseded_ranked_above_current", ""), r["relevant_not_in_corpus_text"] or "")
