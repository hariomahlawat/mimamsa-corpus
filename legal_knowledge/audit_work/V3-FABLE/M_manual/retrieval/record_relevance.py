"""Curated-record selection for a question: does joining on shared provisions bring in irrelevant records, and what fixes it?

Step 1 (--pool): rank the 658 curated records for each of the twelve original questions by each method and
write a pooled, method-blind labelling file.
Step 2 (--labels): score each method against independent relevance labels (0 not relevant, 1 background, 2 directly useful).

The question's provisions are taken as known (the gold list), to isolate record selection from provision discovery.
"""
import argparse, csv, json, math, os, re, sys, collections, random

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True)
ap.add_argument("--questions", required=True)
ap.add_argument("--pool", default=None)
ap.add_argument("--labels", default=None)
ap.add_argument("--out", default=None)
ap.add_argument("--depth", type=int, default=8)
a = ap.parse_args()

KB = [json.loads(l) for l in open(os.path.join(a.repo, "legal_knowledge/curated_originals/knowledge_base/v0.9/records_658.jsonl"), encoding="utf-8")]
REC = {r["id"]: r for r in KB}
inv = list(csv.DictReader(open(os.path.join(a.repo, "legal_knowledge/audit_work/WS-C-MML/kb658_source_coverage_inventory.csv"), encoding="utf-8")))
prov_of = collections.defaultdict(set)
for r in inv:
    for col, pre in (("aa_sections", "s"), ("ar_rules", "r")):
        for t in re.split(r"[;|]", r[col] or ""):
            m = re.match(r"\s*(\d+[A-Z]?)", t)
            if m:
                prov_of[r["record_id"]].add(f"{pre}.{m.group(1)}")
df = collections.Counter(p for s in prov_of.values() for p in s)
N = len(KB)
QS = [q for q in json.load(open(a.questions, encoding="utf-8"))["questions"] if int(q["id"][2:]) <= 12]

STOP = set("a an the of to in on at by for and or is are was be been has have had it its this that these those with as from his her he she they them their what who whom which can must may do does did not no any such shall will would should if when where how there than then so but about into out up over after before under".split())


def tok(s):
    out = []
    for w in re.findall(r"[a-z0-9]+", s.lower().replace("-", " ")):
        if w in STOP or len(w) < 2:
            continue
        for suf in ("ings", "ing", "ies", "ied", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]; break
        out.append(w)
    return out


docs = {r["id"]: r["title"] + ". " + r["body"] for r in KB}
tf = {i: collections.Counter(tok(t)) for i, t in docs.items()}
ln = {i: sum(t.values()) for i, t in tf.items()}
avg = sum(ln.values()) / N
dfw = collections.Counter(w for t in tf.values() for w in t)
idf = {w: math.log(1 + (N - d + 0.5) / (d + 0.5)) for w, d in dfw.items()}


def bm25(q, ids=None):
    qt = tok(q); sc = []
    for i in (ids or docs):
        t = tf[i]; s = 0.0
        for w in qt:
            f = t.get(w, 0)
            if f:
                s += idf[w] * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * ln[i] / avg))
        if s > 0:
            sc.append((s, i))
    return [i for s, i in sorted(sc, key=lambda x: (-x[0], x[1]))]


def rrf(*Ls, c=60):
    sc = collections.Counter()
    for L in Ls:
        for r, i in enumerate(L):
            sc[i] += 1 / (c + r + 1)
    return [i for i, _ in sorted(sc.items(), key=lambda x: (-x[1], x[0]))]


SEM = None
try:
    os.environ.setdefault("HF_HUB_OFFLINE", "1"); os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
    ids = list(docs)
    E = model.encode([docs[i][:1200] for i in ids], normalize_embeddings=True, batch_size=64, show_progress_bar=False)
    EQ = model.encode([q["question"] for q in QS], normalize_embeddings=True, show_progress_bar=False)
    SEM = True
except Exception as e:  # noqa
    print("no embeddings:", type(e).__name__)


def runs(qi, q):
    gold = set(q["gold_author"])
    share = {i: prov_of[i] & gold for i in docs if prov_of[i] & gold}
    R = {}
    R["PROVISION_JOIN"] = sorted(share, key=lambda i: (-len(share[i]), i))  # the earlier demonstrations' behaviour
    R["PROVISION_JOIN_IDF"] = sorted(share, key=lambda i: (-sum(math.log(N / df[p]) for p in share[i]) / math.sqrt(len(prov_of[i])), i))
    R["LEXICAL"] = bm25(q["question"])
    R["PROVISION_JOIN_THEN_LEXICAL"] = bm25(q["question"], list(share)) or R["PROVISION_JOIN_IDF"]
    if SEM:
        sim = E @ EQ[qi]
        R["SEMANTIC"] = [i for _, i in sorted(zip(-sim, ids))]
        sh = sorted(share, key=lambda i: -float(sim[ids.index(i)]))
        R["PROVISION_JOIN_THEN_SEMANTIC"] = sh
        R["HYBRID_RRF(JOIN_IDF,LEXICAL,SEMANTIC)"] = rrf(R["PROVISION_JOIN_IDF"][:50], R["LEXICAL"][:50], R["SEMANTIC"][:50])
    return R, len(share)


ALL = [runs(i, q) for i, q in enumerate(QS)]
if a.pool:
    random.seed(11)
    pool = []
    for q, (R, n) in zip(QS, ALL):
        s = set()
        for L in R.values():
            s.update(L[: a.depth])
        items = sorted(s); random.shuffle(items)
        for i in items:
            r = REC[i]
            pool.append({"qid": q["id"], "question": q["question"], "record_id": i, "kind": r["kind"], "title": r["title"], "body": r["body"][:900], "references": r["references"]})
    json.dump(pool, open(a.pool, "w", encoding="utf-8"), indent=1)
    print("pooled pairs", len(pool), "join sizes", [n for _, n in ALL])
if a.labels:
    lab = {(x["qid"], x["record_id"]): int(x["label"]) for x in json.load(open(a.labels, encoding="utf-8"))}
    K = a.depth
    res = {}
    for m in ALL[0][0]:
        p2 = p1 = nd = 0.0; nq = 0; unl = 0
        for q, (R, n) in zip(QS, ALL):
            L = R[m][:K]
            g = [lab.get((q["id"], i)) for i in L]
            unl += sum(1 for x in g if x is None)
            g = [x or 0 for x in g]
            ideal = sorted((v for (qq, _), v in lab.items() if qq == q["id"]), reverse=True)[:K]
            dcg = sum((2 ** x - 1) / math.log2(r + 2) for r, x in enumerate(g))
            idcg = sum((2 ** x - 1) / math.log2(r + 2) for r, x in enumerate(ideal)) or 1
            p2 += sum(1 for x in g if x == 2) / K; p1 += sum(1 for x in g if x >= 1) / K; nd += dcg / idcg; nq += 1
        res[m] = {"directly_useful_in_top%d" % K: round(p2 / nq, 3), "any_relevance_in_top%d" % K: round(p1 / nq, 3), "ndcg@%d" % K: round(nd / nq, 3), "unlabelled_slots": unl}
    out = {"note": "Twelve questions; labels by one independent AI reader, blind to method; not legal review. Provisions taken as known.",
           "records_joined_on_shared_provision_per_question": {q["id"]: n for q, (_, n) in zip(QS, ALL)},
           "label_counts": dict(collections.Counter(lab.values())), "depth": K, "methods": res,
           "hub_provisions_by_record_count": df.most_common(10)}
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(out, indent=1))
