"""Retrieval experiments, round 2: provision discovery from plain-English commander questions.

Two development question sets, ALWAYS reported separately and never pooled:
  SET1  36 questions written by the builder of the first methods; gold = that author's list.
  SET2  60 questions written by an independent agent that never saw a retrieval method; gold = primary provisions
        (what the question asks about) and consequential provisions (what a legal adviser must also raise although
        the question does not mention it).
Neither set is a protected evaluation set, neither gold list is legally reviewed, and both are small. Results describe
these questions over this index (410 Army Act sections and Army Rules) and nothing wider.

What is compared
  query side   RAW question | +GLOSS fixed colloquial glossary | +LOCAL terms from a small offline model
               | +HOSTED terms written blind by a large hosted model
  lexical      BM25 over heading + legal text (LEX); over legal text + manual notes (LEXN, private index)
  semantic     five local ONNX embedding models, cosine over chunks of heading + legal text, best chunk per provision
  hybrid       reciprocal-rank fusion of a lexical and a semantic list
  rerank       local cross-encoder over the top 30 of a hybrid list
  graph        one-hop completion along printed cross-references and along Part I paragraphs that cite two provisions
               together; measured with oracle seeds (the primary gold: an upper bound) and with retrieved seeds, in
               two forms: GRAPH fuses neighbours into the ranking; APPEND keeps the top 10 as retrieved and gives
               places 11 to 20 to neighbours of the top 5
No constant was tuned on either set. The reranked hybrid uses bge-m3, chosen before any result was seen.

Reads private manual-derived units; writes aggregates only.
  <venv python> experiments2.py --units <private units> --models E:/Mimamsa-Data/models --cache <private cache dir> --out EXPERIMENTS2_RESULTS.json
"""
import argparse, collections, glob, hashlib, json, math, os, random, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--units", required=True); ap.add_argument("--models", required=True); ap.add_argument("--cache", required=True)
ap.add_argument("--local", default=os.path.join(HERE, "local_llm_understanding_qwen25_1p5b.json")); ap.add_argument("--out", required=True)
ap.add_argument("--no-embed", action="store_true")
a = ap.parse_args()
os.makedirs(a.cache, exist_ok=True)
J = lambda f: json.load(open(os.path.join(HERE, f), encoding="utf-8"))

U = json.load(open(os.path.join(a.units, "provision_units.private.json"), encoding="utf-8"))
P1 = json.load(open(os.path.join(a.units, "part1_paras.private.json"), encoding="utf-8"))
KEYS = list(U)
S1 = [{"id": q["id"], "question": q["question"], "primary": [g for g in q["gold_author"] if g in U], "consequential": [], "stage": None} for q in J("dev_questions.json")["questions"]]
S2 = [{"id": q["id"], "question": q["question"], "primary": [g for g in q["primary"] if g in U],
       "consequential": [c["provision"] for c in q["consequential"] if c["provision"] in U and c["provision"] not in q["primary"]], "stage": q.get("stage")}
      for q in J("dev_questions_set2.json")["questions"]]
SETS = {"SET1": S1, "SET2": S2}
HOSTED = {**J("llm_term_expansions.json"), **J("llm_term_expansions_set2.json")}
LOCAL = json.load(open(a.local, encoding="utf-8"))["items"] if os.path.exists(a.local) else {}
GLOSS = J("legal_glossary.json")["entries"]

STOP = set("a an the of to in on at by for and or is are was be been has have had it its this that these those with as from his her he she they them their what who whom which can must may do does did not no any such shall will would should if when where how there than then so but about into out up over after before under again also him i we you your our my me".split())


def tok(s):
    out = []
    for w in re.findall(r"[a-z0-9]+", s.lower().replace("-", " ")):
        if w in STOP or len(w) < 2:
            continue
        for suf in ("ings", "ing", "ies", "ied", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        self.ids = list(docs)
        self.tf = [collections.Counter(tok(docs[i])) for i in self.ids]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = (sum(self.len) / len(self.len)) or 1.0
        df = collections.Counter()
        for t in self.tf:
            df.update(t.keys())
        n = len(self.ids)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}
        self.k1, self.b = k1, b

    def rank(self, q):
        qt = tok(q)
        sc = []
        for i, t in enumerate(self.tf):
            s = 0.0
            for w in qt:
                f = t.get(w, 0)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s > 0:
                sc.append((s, self.ids[i]))
        sc.sort(key=lambda x: (-x[0], x[1]))
        return [k for _, k in sc]


def law_text(k):
    u = U[k]
    return u["heading"] + ". " + (u["statute_text_held"] if u["statute_text_held"] is not None else u["manual_reproduced_text"])


D_law = {k: law_text(k) for k in KEYS}
D_full = {k: D_law[k] + "\n" + U[k]["manual_notes"] + "\n" + " . ".join(U[k]["part1_headings"]) for k in KEYS}
bm_law, bm_full = BM25(D_law), BM25(D_full)


def gloss_terms(q):
    qt = set(tok(q))
    out = []
    for key, terms in GLOSS.items():
        if set(tok(key)) <= qt:
            out += terms
    return out


def variants(q):
    return {"RAW": q["question"], "GLOSS": q["question"] + " " + " ; ".join(gloss_terms(q["question"])),
            "LOCAL": q["question"] + " " + " ; ".join(LOCAL.get(q["id"], {}).get("terms", [])),
            "HOSTED": q["question"] + " " + " ; ".join(HOSTED.get(q["id"], [])),
            "GLOSS_LOCAL": q["question"] + " " + " ; ".join(gloss_terms(q["question"]) + LOCAL.get(q["id"], {}).get("terms", []))}


def rrf(*lists, c=60):
    sc = collections.Counter()
    for L in lists:
        for r, k in enumerate(L):
            sc[k] += 1.0 / (c + r + 1)
    return [k for k, _ in sorted(sc.items(), key=lambda x: (-x[1], x[0]))]


# ---- graphs -------------------------------------------------------------------------------------------------------
XREF = collections.defaultdict(set)
for k in KEYS:
    t = U[k]["manual_notes"] + "\n" + (U[k]["statute_text_held"] or U[k]["manual_reproduced_text"])
    for m in re.finditer(r"(?:AA\.?\s?ss?\.?|[Ss]ections?)\s*(\d{1,3}[A-Z]?)", t):
        x = "s." + m.group(1)
        if x in U and x != k:
            XREF[k].add(x)
    for m in re.finditer(r"(?:ARs?\.?|[Rr]ules?)\s*(\d{1,3}[A-Z]?)", t):
        x = "r." + m.group(1)
        if x in U and x != k:
            XREF[k].add(x)
REV = collections.defaultdict(set)
for k, v in XREF.items():
    for x in v:
        REV[x].add(k)


def nk(t, pre):
    m = re.match(r"\s*(?:s|r)?\.?\s*(\d+[A-Z]?)", t)
    return f"{pre}.{m.group(1)}" if m else None


COCITE = collections.defaultdict(collections.Counter)   # provisions cited together by one Part I paragraph
for p in P1:
    cs = sorted({x for x in ([nk(t, "s") for t in p["aa"]] + [nk(t, "r") for t in p["ar"]]) if x in U})
    for x in cs:
        for y in cs:
            if x != y:
                COCITE[x][y] += 1
INDEG = collections.Counter(x for v in XREF.values() for x in v)


def neighbours(k, mode):
    n = set()
    if mode in ("XREF_OUT", "XREF_BOTH", "ALL"):
        n |= XREF.get(k, set())
    if mode in ("XREF_BOTH", "ALL"):
        n |= REV.get(k, set())
    if mode in ("COCITE", "ALL"):
        n |= set(COCITE.get(k, {}))
    return n


def complete(ranked, mode, seeds=5):
    """Fuse a ranked list with the one-hop neighbours of its top seeds (hub provisions damped)."""
    sc = collections.Counter()
    for r, k in enumerate(ranked[:seeds]):
        for x in neighbours(k, mode):
            sc[x] += (1.0 / (r + 1)) / math.log(2 + INDEG[x] + len(COCITE.get(x, ())))
    g = [k for k, _ in sorted(sc.items(), key=lambda x: (-x[1], x[0]))]
    return rrf(ranked, g)


def append_completion(ranked, mode, keep=10, seeds=5, add=10):
    """Completion that never displaces a retrieved result: positions 1..keep stay as retrieved; the next `add` places
    go to one-hop neighbours of the top seeds; the rest of the retrieved list follows."""
    sc = collections.Counter()
    for r, k in enumerate(ranked[:seeds]):
        for x in neighbours(k, mode):
            sc[x] += (1.0 / (r + 1)) / math.log(2 + INDEG[x] + len(COCITE.get(x, ())))
    head = ranked[:keep]
    extra = [k for k, _ in sorted(sc.items(), key=lambda x: (-x[1], x[0])) if k not in head][:add]
    return head + extra + [k for k in ranked[keep:] if k not in extra]


# ---- embeddings (ONNX, offline) -------------------------------------------------------------------------------------
EMB_MODELS = {
    "e5-small": ("multilingual-e5-small", "onnx/model.onnx", "onnx/tokenizer.json", "mean", "query: ", "passage: "),
    "e5-base": ("multilingual-e5-base", "onnx/model.onnx", "onnx/tokenizer.json", "mean", "query: ", "passage: "),
    "e5-large-q8": ("multilingual-e5-large", "onnx/model_qint8_avx512_vnni.onnx", "onnx/tokenizer.json", "mean", "query: ", "passage: "),
    "bge-m3-q8": ("bge-m3", "onnx/model_int8.onnx", "tokenizer.json", "cls", "", ""),
    "arctic-m-v2-q8": ("snowflake-arctic-embed-m-v2.0", "onnx/model_int8.onnx", "tokenizer.json", "cls", "query: ", ""),
}
SEM = {}   # model -> {variant -> {qid -> ranked list}}
TIMING = {}
ALLQ = S1 + S2
if not a.no_embed:
    import numpy as np, onnxruntime as ort
    from tokenizers import Tokenizer

    def chunks(t, n=900, cap=3):
        t = re.sub(r"\s+", " ", t).strip()
        return [t[i:i + n] for i in range(0, max(len(t), 1), n)][:cap] or [""]

    P_TEXT, P_OWNER = [], []
    for k in KEYS:
        for c in chunks(D_law[k]):
            P_TEXT.append(c); P_OWNER.append(k)

    def session(folder, onnx):
        root = glob.glob(os.path.join(a.models, folder, "*"))[0]
        so = ort.SessionOptions(); so.intra_op_num_threads = max(1, (os.cpu_count() or 4) - 2)
        return root, ort.InferenceSession(os.path.join(root, onnx), so, providers=["CPUExecutionProvider"])

    def encode(name, texts, prefix, sess, tk, pool, bs=16):
        key = hashlib.sha256((name + prefix + "\x00".join(texts)).encode("utf-8")).hexdigest()[:20]
        fp = os.path.join(a.cache, f"{name}_{key}.npy")
        if os.path.exists(fp):
            return np.load(fp)
        names = {i.name for i in sess.get_inputs()}
        out = []
        for i in range(0, len(texts), bs):
            enc = tk.encode_batch([prefix + t for t in texts[i:i + bs]])
            ids = np.array([e.ids for e in enc], dtype=np.int64); am = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": am}
            if "token_type_ids" in names:
                feed["token_type_ids"] = np.zeros_like(ids)
            h = sess.run(None, feed)[0]
            v = (h * am[..., None]).sum(1) / am.sum(1, keepdims=True) if pool == "mean" else h[:, 0]
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        E = np.vstack(out).astype(np.float32)
        np.save(fp, E)
        return E

    for name, (folder, onnx, tkf, pool, qp, pp) in EMB_MODELS.items():
        t0 = time.time()
        root, sess = session(folder, onnx)
        tk = Tokenizer.from_file(os.path.join(root, tkf))
        tk.enable_truncation(max_length=256); tk.enable_padding()
        EP = encode(name, P_TEXT, pp, sess, tk, pool)
        SEM[name] = {}
        for var in ("RAW", "HOSTED", "GLOSS_LOCAL"):
            EQ = encode(name, [variants(q)[var] for q in ALLQ], qp, sess, tk, pool)
            S = EQ @ EP.T
            d = {}
            for qi, q in enumerate(ALLQ):
                best = {}
                for s, k in zip(S[qi], P_OWNER):
                    if s > best.get(k, -9):
                        best[k] = float(s)
                d[q["id"]] = [k for k, _ in sorted(best.items(), key=lambda x: (-x[1], x[0]))]
            SEM[name][var] = d
        TIMING[name] = round(time.time() - t0, 1)
        print("embedded", name, TIMING[name], "s", flush=True)
        del sess

    RR_ROOT, RR = session("mmarco-mMiniLMv2-L12-H384-v1", "onnx/model.onnx")
    RR_TK = Tokenizer.from_file(os.path.join(RR_ROOT, "tokenizer.json"))
    RR_TK.enable_truncation(max_length=384); RR_TK.enable_padding()

    def rerank(query, ranked, top=30):
        head = ranked[:top]
        sc = []
        for i in range(0, len(head), 10):
            enc = RR_TK.encode_batch([(query, D_law[k][:1500]) for k in head[i:i + 10]])
            ids = np.array([e.ids for e in enc], dtype=np.int64); am = np.array([e.attention_mask for e in enc], dtype=np.int64)
            sc += [float(x) for x in RR.run(None, {"input_ids": ids, "attention_mask": am})[0][:, 0]]
        order = [k for _, k in sorted(zip(sc, head), key=lambda x: (-x[0], x[1]))]
        return order + ranked[top:]


def run_question(q):
    v = variants(q)
    R = {}
    for name in ("RAW", "GLOSS", "LOCAL", "HOSTED", "GLOSS_LOCAL"):
        R[f"LEX[{name}]"] = bm_law.rank(v[name])
    R["LEXN[RAW]"] = bm_full.rank(v["RAW"])
    R["LEXN[HOSTED]"] = bm_full.rank(v["HOSTED"])
    R["LEXN[GLOSS_LOCAL]"] = bm_full.rank(v["GLOSS_LOCAL"])
    for m in SEM:
        R[f"SEM:{m}[RAW]"] = SEM[m]["RAW"][q["id"]]
        R[f"SEM:{m}[HOSTED]"] = SEM[m]["HOSTED"][q["id"]]
        R[f"HYB(LEX[RAW],SEM:{m}[RAW])"] = rrf(R["LEX[RAW]"], R[f"SEM:{m}[RAW]"])
        R[f"HYB(LEX[HOSTED],SEM:{m}[HOSTED])"] = rrf(R["LEX[HOSTED]"], R[f"SEM:{m}[HOSTED]"])
    if SEM:
        R["OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL])"] = rrf(R["LEXN[GLOSS_LOCAL]"], SEM["bge-m3-q8"]["GLOSS_LOCAL"][q["id"]])
        R["HYB(LEXN[RAW],SEM:bge-m3-q8[RAW])"] = rrf(R["LEXN[RAW]"], R["SEM:bge-m3-q8[RAW]"])
        R["HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED])"] = rrf(R["LEXN[HOSTED]"], R["SEM:bge-m3-q8[HOSTED]"])
        h = R["HYB(LEX[RAW],SEM:bge-m3-q8[RAW])"]
        R["RERANK(HYB(LEX[RAW],SEM:bge-m3-q8[RAW]))"] = rerank(q["question"], h)
        R["RERANK(HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED]))"] = rerank(q["question"], R["HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED])"])
        base = "HYB(LEXN[HOSTED],SEM:bge-m3-q8[HOSTED])"
        off = "OFFLINE_STACK HYB(LEXN[GLOSS_LOCAL],SEM:bge-m3-q8[GLOSS_LOCAL])"
    else:
        base = off = "LEXN[HOSTED]"
    for mode in ("XREF_OUT", "XREF_BOTH", "COCITE", "ALL"):
        R[f"GRAPH:{mode}({base})"] = complete(R[base], mode)
    for mode in ("XREF_BOTH", "ALL"):
        R[f"APPEND:{mode}({base})"] = append_completion(R[base], mode)
    R[f"APPEND:ALL({off})"] = append_completion(R[off], "ALL")
    R["APPEND:ALL(LEX[HOSTED])"] = append_completion(R["LEX[HOSTED]"], "ALL")
    R[f"GRAPH:ALL({off})"] = complete(R[off], "ALL")
    R["GRAPH:ALL(LEX[RAW])"] = complete(R["LEX[RAW]"], "ALL")
    return R


t0 = time.time()
RUNS = {name: [run_question(q) for q in qs] for name, qs in SETS.items()}
print("ranked", round(time.time() - t0), "s", flush=True)
METHODS = list(RUNS["SET1"][0])
BIG = 10 ** 6


def per_question(qs, runs, m, field, K):
    """Per-question recall of `field` gold within the top K (None where the question has no such gold)."""
    out = []
    for q, run in zip(qs, runs):
        gold = q[field]
        if not gold:
            out.append(None); continue
        pos = {k: i + 1 for i, k in enumerate(run[m])}
        out.append(sum(1 for g in gold if pos.get(g, BIG) <= K) / len(gold))
    return out


def boot(vals, base=None, n=2000, seed=20261207):
    idx = [i for i, v in enumerate(vals) if v is not None]
    rng = random.Random(seed)
    mean = lambda ix, xs: sum(xs[i] for i in ix) / len(ix)
    ms, ds = [], []
    for _ in range(n):
        s = [idx[rng.randrange(len(idx))] for _ in idx]
        ms.append(mean(s, vals))
        if base is not None:
            ds.append(mean(s, vals) - mean(s, base))
    ms.sort(); ds.sort()
    r = {"mean": round(mean(idx, vals), 3), "ci95": [round(ms[int(0.025 * n)], 3), round(ms[int(0.975 * n)], 3)], "questions": len(idx)}
    if base is not None:
        r["delta_vs_LEX[RAW]"] = round(mean(idx, vals) - mean(idx, base), 3)
        r["delta_ci95"] = [round(ds[int(0.025 * n)], 3), round(ds[int(0.975 * n)], 3)]
    return r


def table(setname):
    qs, runs = SETS[setname], RUNS[setname]
    res = {}
    specs = [("primary", 10), ("primary", 20)] + ([("consequential", 20), ("consequential", 50)] if setname == "SET2" else [])
    for m in METHODS:
        res[m] = {}
        for field, K in specs:
            v = per_question(qs, runs, m, field, K)
            res[m][f"{field}_recall@{K}"] = boot(v, None if m == "LEX[RAW]" else per_question(qs, runs, "LEX[RAW]", field, K))
        rr = []
        for q, run in zip(qs, runs):
            pos = {k: i + 1 for i, k in enumerate(run[m])}
            f = min((pos.get(g, BIG) for g in q["primary"]), default=BIG)
            rr.append(1.0 / f if f < BIG else 0.0)
        res[m]["mrr_first_primary"] = round(sum(rr) / len(rr), 3)
        if setname == "SET2":
            res[m]["questions_with_every_primary_and_consequential_in_top20"] = sum(
                1 for q, run in zip(qs, runs) if all(g in run[m][:20] for g in q["primary"] + q["consequential"]))
    return res


def oracle_graph():
    """Upper bound for graph completion on SET2: start from the primary gold itself."""
    out = {}
    for mode in ("XREF_OUT", "XREF_BOTH", "COCITE", "ALL"):
        reach, tot, size = 0, 0, []
        for q in S2:
            nb = set()
            for g in q["primary"]:
                nb |= neighbours(g, mode)
            nb -= set(q["primary"])
            size.append(len(nb))
            reach += sum(1 for c in q["consequential"] if c in nb); tot += len(q["consequential"])
        out[mode] = {"consequential_reachable_in_one_hop": round(reach / tot, 3), "consequential_elements": tot,
                     "mean_neighbourhood_size": round(sum(size) / len(size), 1), "max_neighbourhood_size": max(size),
                     "precision_of_neighbourhood": round(reach / max(1, sum(size)), 3)}
    return out


def local_stage():
    if not LOCAL:
        return None
    ok, n, conf = 0, 0, collections.Counter()
    for q in S2:
        it = LOCAL.get(q["id"])
        if not it or not q["stage"]:
            continue
        n += 1; ok += it["stage"] == q["stage"]
        if it["stage"] != q["stage"]:
            conf[f"{q['stage']} -> {it['stage']}"] += 1
    return {"set": "SET2", "questions": n, "stage_label_matches_question_author": ok, "accuracy": round(ok / n, 3) if n else None,
            "most_common_confusions": conf.most_common(8), "labels_in_author_set": sorted({q["stage"] for q in S2 if q["stage"]})}


def expansion_stats():
    r = {}
    for nm, src in (("GLOSS", lambda q: gloss_terms(q["question"])), ("LOCAL", lambda q: LOCAL.get(q["id"], {}).get("terms", [])), ("HOSTED", lambda q: HOSTED.get(q["id"], []))):
        for sn, qs in SETS.items():
            n = [len(src(q)) for q in qs]
            hit = []
            for q in qs:   # share of gold provisions whose legal text shares at least one content word with the added terms and not with the question
                qt = set(tok(q["question"])); et = set(tok(" ".join(src(q)))) - qt
                gold = q["primary"] + q["consequential"]
                hit.append(sum(1 for g in gold if et & set(tok(D_law[g]))) / len(gold) if gold else 0)
            r[f"{nm}/{sn}"] = {"mean_terms_added": round(sum(n) / len(n), 1), "questions_with_no_terms": sum(1 for x in n if x == 0),
                               "mean_share_of_gold_provisions_sharing_a_new_word": round(sum(hit) / len(hit), 3)}
    return r


out = {
    "note": "Development measurement on two small question sets, reported separately. Gold lists are not legally reviewed. Intervals are 95% bootstrap intervals over questions (2000 resamples); the delta interval is paired against LEX[RAW] on the same resamples. Nothing here supports a claim about other questions, other corpora or production accuracy.",
    "index": {"provisions": len(KEYS), "printed_cross_reference_edges": sum(len(v) for v in XREF.values()), "co_citation_pairs": sum(len(v) for v in COCITE.values()) // 2},
    "sets": {n: {"questions": len(q), "mean_primary": round(sum(len(x["primary"]) for x in q) / len(q), 2), "mean_consequential": round(sum(len(x["consequential"]) for x in q) / len(q), 2)} for n, q in SETS.items()},
    "embedding_models": {k: {"folder": v[0], "file": v[1], "pooling": v[3], "seconds_to_embed_index_and_queries_cpu": TIMING.get(k)} for k, v in EMB_MODELS.items()} if SEM else None,
    "reranker": "mmarco-mMiniLMv2-L12-H384-v1 (ONNX), top 30" if SEM else None,
    "local_model": {"name": "Qwen2.5-1.5B-Instruct (pinned revision, CPU, greedy)", "questions_answered": len(LOCAL), "stage_labelling": local_stage()},
    "expansion_sources": expansion_stats(),
    "SET1": table("SET1"), "SET2": table("SET2"),
    "graph_oracle_SET2": oracle_graph(),
}
json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
for sn in SETS:
    f = "primary_recall@10"
    print("\n", sn)
    for m in METHODS:
        r = out[sn][m]
        extra = f"  cons@20 {r['consequential_recall@20']['mean']:.3f} cons@50 {r['consequential_recall@50']['mean']:.3f} all@20 {r['questions_with_every_primary_and_consequential_in_top20']}" if sn == "SET2" else ""
        print(f"{r[f]['mean']:.3f} [{r[f]['ci95'][0]:.2f},{r[f]['ci95'][1]:.2f}] d={r[f].get('delta_vs_LEX[RAW]', 0):+.3f} @20 {r['primary_recall@20']['mean']:.3f} mrr {r['mrr_first_primary']:.3f}{extra}  {m}")
print(json.dumps(out["graph_oracle_SET2"], indent=1)); print(json.dumps(out["local_model"], indent=1)); print(json.dumps(out["expansion_sources"], indent=1))
