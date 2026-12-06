"""Automatic provision discovery from natural-language commander questions: measured comparison.

Reads PRIVATE manual units (never committed). Writes aggregates and per-question ranks only.

Methods
  HELD_ONLY        BM25 over held statute records only (Army Act sections; no Army Rules records are held)
  LEX_LAW          BM25 over heading + legal text (Act: held record; Rules: manual's reproduction, private)
  LEX_LAW_NOTES    as LEX_LAW plus the manual's notes and Part I side-headings (manual-derived terminology)
  STAGE_LEX        BM25 over Part I paragraphs -> provisions those paragraphs cite (procedural-stage matching)
  SEM_LAW          sentence-embedding cosine over heading + legal text
  SEM_LAW_NOTES    as SEM_LAW, provision score = best chunk among law and note chunks
  STAGE_SEM        embeddings over Part I paragraphs -> provisions cited
  GRAPH(x)         x fused with one-hop expansion of x's top seeds along printed cross-references
  RRF(a,b,..)      reciprocal-rank fusion
No parameter was tuned on these questions; constants are the defaults written here.
"""
import argparse, json, math, os, re, sys, collections, random

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--units", required=True)
ap.add_argument("--questions", required=True)
ap.add_argument("--gold2", default=None, help="independent labeller's gold (optional)")
ap.add_argument("--out", required=True)
ap.add_argument("--no-embed", action="store_true")
ap.add_argument("--expansions", default=None, help="blind LLM rewriting of each question into legal terms; appended to the query")
a = ap.parse_args()

U = json.load(open(os.path.join(a.units, "provision_units.private.json"), encoding="utf-8"))
P1 = json.load(open(os.path.join(a.units, "part1_paras.private.json"), encoding="utf-8"))
QS = json.load(open(a.questions, encoding="utf-8"))["questions"]
EXP = json.load(open(a.expansions, encoding="utf-8")) if a.expansions else None
if EXP:
    for q in QS:
        q["question"] = q["question"] + " " + " ; ".join(EXP.get(q["id"], []))
G2 = json.load(open(a.gold2, encoding="utf-8")) if a.gold2 and os.path.exists(a.gold2) else None
KEYS = list(U)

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
        return sc


def law_text(k, held_only=False):
    u = U[k]
    if u["statute_text_held"] is not None:
        return u["heading"] + ". " + u["statute_text_held"]
    return "" if held_only else u["heading"] + ". " + u["manual_reproduced_text"]


D_held = {k: law_text(k, True) for k in KEYS if law_text(k, True)}
D_law = {k: law_text(k) for k in KEYS}
D_full = {k: law_text(k) + "\n" + U[k]["manual_notes"] + "\n" + " . ".join(U[k]["part1_headings"]) for k in KEYS}
D_p1 = {p["unit_id"]: " ".join([p["chapter_title"], p["sub_heading"], p["heading"], p["text"]]) for p in P1}


def nk(tok_, pre):
    m = re.match(r"\s*(?:s|r)?\.?\s*(\d+[A-Z]?)", tok_)
    return f"{pre}.{m.group(1)}" if m else None


P1_CITES = {p["unit_id"]: [x for x in ([nk(t, "s") for t in p["aa"]] + [nk(t, "r") for t in p["ar"]]) if x in U] for p in P1}

bm_held, bm_law, bm_full, bm_p1 = BM25(D_held), BM25(D_law), BM25(D_full), BM25(D_p1)


def via_paras(ranked_paras, top=8):
    sc = collections.Counter()
    for r, (s, pid) in enumerate(ranked_paras[:top]):
        for k in P1_CITES[pid]:
            sc[k] += 1.0 / (r + 1)
    return sorted(((v, k) for k, v in sc.items()), key=lambda x: (-x[0], x[1]))


# printed cross-references (one hop)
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
INDEG = collections.Counter(x for v in XREF.values() for x in v)


def graph_expand(ranked, seeds=5):
    sc = collections.Counter()
    for r, (s, k) in enumerate(ranked[:seeds]):
        for x in XREF.get(k, ()):
            sc[x] += (1.0 / (r + 1)) / math.log(2 + INDEG[x])  # damp hub provisions
    return sorted(((v, k) for k, v in sc.items()), key=lambda x: (-x[0], x[1]))


def rrf(*lists, c=60):
    sc = collections.Counter()
    for L in lists:
        for r, (_, k) in enumerate(L):
            sc[k] += 1.0 / (c + r + 1)
    return sorted(((v, k) for k, v in sc.items()), key=lambda x: (-x[0], x[1]))


EMB = None
if not a.no_embed:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    from sentence_transformers import SentenceTransformer
    import numpy as np
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")

    def chunks(t, n=700):
        t = re.sub(r"\s+", " ", t).strip()
        return [t[i:i + n] for i in range(0, max(len(t), 1), n)] or [""]

    law_chunks, law_owner, note_chunks, note_owner = [], [], [], []
    for k in KEYS:
        for c in chunks(D_law[k])[:6]:
            law_chunks.append(c); law_owner.append(k)
        for c in chunks(U[k]["manual_notes"])[:20]:
            if c:
                note_chunks.append(U[k]["heading"] + ". " + c); note_owner.append(k)
    p1_ids = list(D_p1)
    E_law = model.encode(law_chunks, normalize_embeddings=True, batch_size=64, show_progress_bar=False)
    E_note = model.encode(note_chunks, normalize_embeddings=True, batch_size=64, show_progress_bar=False)
    E_p1 = model.encode([D_p1[i][:1500] for i in p1_ids], normalize_embeddings=True, batch_size=64, show_progress_bar=False)
    E_q = model.encode([q["question"] for q in QS], normalize_embeddings=True, show_progress_bar=False)

    def best(sim, owners):
        b = {}
        for s, k in zip(sim, owners):
            if s > b.get(k, -1):
                b[k] = float(s)
        return b
    EMB = True


def methods(qi, q):
    R = {}
    R["HELD_ONLY"] = bm_held.rank(q)
    R["LEX_LAW"] = bm_law.rank(q)
    R["LEX_LAW_NOTES"] = bm_full.rank(q)
    R["STAGE_LEX"] = via_paras(bm_p1.rank(q))
    R["GRAPH(LEX_LAW_NOTES)"] = rrf(R["LEX_LAW_NOTES"], graph_expand(R["LEX_LAW_NOTES"]))
    R["RRF(LEX_LAW_NOTES,STAGE_LEX)"] = rrf(R["LEX_LAW_NOTES"], R["STAGE_LEX"])
    if EMB:
        bl = best(E_law @ E_q[qi], law_owner)
        bn = best(E_note @ E_q[qi], note_owner)
        R["SEM_LAW"] = sorted(((v, k) for k, v in bl.items()), key=lambda x: (-x[0], x[1]))
        both = {k: max(bl.get(k, -1), bn.get(k, -1)) for k in KEYS}
        R["SEM_LAW_NOTES"] = sorted(((v, k) for k, v in both.items()), key=lambda x: (-x[0], x[1]))
        sp = sorted(((float(s), pid) for s, pid in zip(E_p1 @ E_q[qi], p1_ids)), key=lambda x: (-x[0], x[1]))
        R["STAGE_SEM"] = via_paras(sp)
        R["RRF(LEX_LAW,SEM_LAW)"] = rrf(R["LEX_LAW"], R["SEM_LAW"])
        R["RRF(LEX_LAW_NOTES,SEM_LAW_NOTES)"] = rrf(R["LEX_LAW_NOTES"], R["SEM_LAW_NOTES"])
        R["RRF(LEX_LAW_NOTES,SEM_LAW_NOTES,STAGE_LEX)"] = rrf(R["LEX_LAW_NOTES"], R["SEM_LAW_NOTES"], R["STAGE_LEX"])
        R["RRF(LEX_LAW_NOTES,SEM_LAW_NOTES,STAGE_LEX,STAGE_SEM)"] = rrf(R["LEX_LAW_NOTES"], R["SEM_LAW_NOTES"], R["STAGE_LEX"], R["STAGE_SEM"])
        h = R["RRF(LEX_LAW_NOTES,SEM_LAW_NOTES,STAGE_LEX)"]
        R["GRAPH(RRF3)"] = rrf(h, graph_expand(h))
    return {m: [k for _, k in L] for m, L in R.items()}


RUNS = [methods(i, q["question"]) for i, q in enumerate(QS)]
METHODS = list(RUNS[0])


def score(gold_of, subset=None, kind=None):
    res = {}
    for m in METHODS:
        hit = {5: 0, 10: 0, 20: 0}
        tot = 0; rr = []; full = 0; nq = 0; perq10 = []
        for q, run in zip(QS, RUNS):
            if subset and not subset(q):
                continue
            gold = [g for g in gold_of(q) if g in U and (kind is None or g.startswith(kind))]
            if not gold:
                continue
            nq += 1
            L = run[m]
            pos = {k: i + 1 for i, k in enumerate(L)}
            for K in hit:
                hit[K] += sum(1 for g in gold if pos.get(g, 10 ** 6) <= K)
            tot += len(gold)
            first = min((pos.get(g, 10 ** 6) for g in gold))
            rr.append(1.0 / first if first < 10 ** 6 else 0.0)
            full += all(pos.get(g, 10 ** 6) <= 20 for g in gold)
            perq10.append(sum(1 for g in gold if pos.get(g, 10 ** 6) <= 10) / len(gold))
        res[m] = {"questions": nq, "gold_elements": tot, "recall@5": round(hit[5] / tot, 3), "recall@10": round(hit[10] / tot, 3),
                  "recall@20": round(hit[20] / tot, 3), "mrr_first_gold": round(sum(rr) / nq, 3), "all_gold_in_top20": full,
                  "_perq10": perq10}
    return res


def strip(r):
    return {m: {k: v for k, v in d.items() if not k.startswith("_")} for m, d in r.items()}


ga = lambda q: q["gold_author"]
main = score(ga)
out = {
    "note": "Development measurement on 36 author-written questions. Gold is the author's core list; not legally reviewed. Recall is over gold elements. No parameter tuned. Private manual text was read by the index and is not reproduced here.",
    "query_expansion": bool(EXP), "embedding_model": None if not EMB else "sentence-transformers/all-MiniLM-L6-v2 (general-purpose English, local, not legal-tuned)",
    "candidate_provisions": len(KEYS), "printed_cross_reference_edges": sum(len(v) for v in XREF.values()),
    "all_questions": strip(main),
    "original_12": strip(score(ga, lambda q: int(q["id"][2:]) <= 12)),
    "new_24": strip(score(ga, lambda q: int(q["id"][2:]) > 12)),
    "army_act_gold_only": strip(score(ga, kind="s.")),
    "army_rules_gold_only": strip(score(ga, kind="r.")),
    "by_area_recall@10": {},
}
areas = sorted({q["area"] for q in QS})
for ar in areas:
    s = score(ga, lambda q, ar=ar: q["area"] == ar)
    out["by_area_recall@10"][ar] = {m: s[m]["recall@10"] for m in METHODS}
if G2:
    out["independent_gold_core"] = strip(score(lambda q: G2.get(q["id"], {}).get("core", [])))
    out["intersection_gold"] = strip(score(lambda q: [g for g in q["gold_author"] if g in set(G2.get(q["id"], {}).get("core", []) + G2.get(q["id"], {}).get("related", []))]))
    agree = []
    for q in QS:
        A = set(q["gold_author"]); B = set(G2.get(q["id"], {}).get("core", [])); B2 = B | set(G2.get(q["id"], {}).get("related", []))
        agree.append({"id": q["id"], "author": len(A), "independent_core": len(B), "author_in_independent_core": len(A & B), "author_in_independent_any": len(A & B2), "independent_core_not_in_author": sorted(B - A)})
    out["gold_agreement"] = {"author_elements": sum(x["author"] for x in agree), "author_elements_in_independent_core": sum(x["author_in_independent_core"] for x in agree),
                             "author_elements_in_independent_core_or_related": sum(x["author_in_independent_any"] for x in agree),
                             "independent_core_elements": sum(x["independent_core"] for x in agree), "per_question": agree}

# paired bootstrap on per-question recall@10 against the best method
best_m = max(METHODS, key=lambda m: (main[m]["recall@10"], main[m]["recall@20"]))
random.seed(7)
boot = {}
n = len(main[best_m]["_perq10"])
for m in METHODS:
    if m == best_m:
        continue
    d = [x - y for x, y in zip(main[best_m]["_perq10"], main[m]["_perq10"])]
    means = sorted(sum(random.choice(d) for _ in range(n)) / n for _ in range(4000))
    boot[m] = {"mean_diff_macro_recall@10": round(sum(d) / n, 3), "ci95": [round(means[100], 3), round(means[3899], 3)]}
out["best_method_by_recall@10"] = best_m
out["paired_bootstrap_best_minus_other"] = boot
out["per_question_rank_of_gold"] = {q["id"]: {m: [(g, (run[m].index(g) + 1) if g in run[m] else None) for g in q["gold_author"]] for m in ("LEX_LAW", "LEX_LAW_NOTES", "STAGE_LEX", best_m) if m in run} for q, run in zip(QS, RUNS)}
json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
print(f"{'method':58s} R@5   R@10  R@20  MRR   full20")
for m in METHODS:
    d = main[m]
    print(f"{m:58s} {d['recall@5']:.3f} {d['recall@10']:.3f} {d['recall@20']:.3f} {d['mrr_first_gold']:.3f} {d['all_gold_in_top20']}/{d['questions']}")
for name in ("original_12", "new_24", "army_act_gold_only", "army_rules_gold_only"):
    print(name, {m: out[name][m]["recall@10"] for m in METHODS})
print("best", best_m); print(json.dumps(boot, indent=0)[:1500])
