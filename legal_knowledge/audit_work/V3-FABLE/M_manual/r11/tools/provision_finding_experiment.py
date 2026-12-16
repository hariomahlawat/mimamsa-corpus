"""Offline, model-free test: does MIML text help find the operative provision for officer-language questions?
Private inputs (manual text) are read from the private store; only counts and provision ids are printed.
"""
import json, re, math, sys, collections
sys.path.insert(0, __import__('os').path.dirname(__file__))
from questions import Q

P = __import__('os').environ['MIML_PRIVATE_UNITS'].rstrip('/') + '/'  # private store, outside the repository
prov = json.load(open(P + 'provision_units.private.json', encoding='utf-8'))
paras = json.load(open(P + 'part1_paras.private.json', encoding='utf-8'))

STOP = set("a an the of to in on for and or is are was be been by with at as it this that what who how can does do did has have had his her he she him they them which under from not no any there after before when where will would must may than then into out over more his its their i if so such other".split())
def stem(w):
    for suf in ('ments','ment','ings','ing','ed','ies','es','s'):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)] + ('y' if suf == 'ies' else '')
    return w
def tok(s):
    return [stem(w) for w in re.findall(r"[a-z]+", (s or '').lower().replace('court-martial', 'court martial').replace('courts-martial', 'court martial')) if w not in STOP and len(w) > 1]

class BM25:
    def __init__(self, docs):
        self.ids = list(docs); self.tf = []; self.df = collections.Counter(); self.len = []
        for i in self.ids:
            t = collections.Counter(tok(docs[i])); self.tf.append(t); self.len.append(sum(t.values()))
            for w in t: self.df[w] += 1
        self.N = len(self.ids); self.avg = sum(self.len) / max(1, self.N)
    def rank(self, q, k1=1.4, b=0.75):
        qs = tok(q); sc = []
        for n, i in enumerate(self.ids):
            s = 0.0
            for w in qs:
                f = self.tf[n].get(w, 0)
                if f:
                    idf = math.log(1 + (self.N - self.df[w] + 0.5) / (self.df[w] + 0.5))
                    s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * self.len[n] / self.avg))
            sc.append((s, i))
        sc.sort(key=lambda x: -x[0])
        return [i for s, i in sc if s > 0]

def stat(u):  # statute text: held public text where present, else the text as reproduced in the manual
    return (u.get('heading') or '') + '\n' + (u.get('statute_text_held') or u.get('manual_reproduced_text') or '')
A = {k: stat(u) for k, u in prov.items()}
B = {k: stat(u) + '\n' + (u.get('manual_notes') or '') for k, u in prov.items()}
NOTES = {k: (u.get('heading') or '') + '\n' + (u.get('manual_notes') or '') for k, u in prov.items()}
PARA = {u['unit_id']: (u.get('heading') or '') + '\n' + (u.get('text') or '') for u in paras}

def refs(text):
    out = []
    t = text.replace('\n', ' ')
    for m in re.finditer(r"(?:A\.?A\.?\s*,?\s*)(?:s|ss|sec|section)s?\.?\s*((?:\d+[A-Z]?(?:\s*\(\w+\))*(?:\s*(?:,|and|to|&|-)\s*)?)+)", t, flags=re.I):
        out += ['s.' + n for n in re.findall(r"\d+", re.sub(r"\(\w+\)", '', m.group(1)))]
    for m in re.finditer(r"(?:A\.?R\.?\s*,?\s*)(?:r|rr|rule)?s?\.?\s*((?:\d+[A-Z]?(?:\s*\(\w+\))*(?:\s*(?:,|and|to|&|-)\s*)?)+)", t, flags=re.I):
        out += ['r.' + n for n in re.findall(r"\d+", re.sub(r"\(\w+\)", '', m.group(1)))]
    return [x for x in out if x in prov]
PREF = {pid: refs(txt) for pid, txt in PARA.items()}

bmA, bmB, bmN, bmP = BM25(A), BM25(B), BM25(NOTES), BM25(PARA)

def via_paras(q, topn=5):
    sc = collections.Counter()
    for r, pid in enumerate(bmP.rank(q)[:topn]):
        for x in PREF[pid]:
            sc[x] += 1.0 / (r + 1)
    return [k for k, v in sc.most_common()]
def rrf(*lists, k=30):
    sc = collections.Counter()
    for L in lists:
        for r, x in enumerate(L[:30]):
            sc[x] += 1.0 / (k + r + 1)
    return [x for x, v in sc.most_common()]

CFG = {
 '1 statute text only': lambda q: bmA.rank(q),
 '2 statute + MIML notes (one index)': lambda q: bmB.rank(q),
 '3 statute + Part I routing (fused)': lambda q: rrf(bmA.rank(q), via_paras(q)),
 '4 statute + notes + Part I (fused)': lambda q: rrf(bmA.rank(q), bmN.rank(q), via_paras(q)),
 '  Part I routing alone': lambda q: via_paras(q),
}
missing = [(i, g) for i, q, gs in Q for g in gs if g not in prov]
print('provisions', len(prov), 'part I paras', len(paras), 'paras with extracted refs', sum(1 for v in PREF.values() if v), 'gold not in index', missing)
res = {}
for name, f in CFG.items():
    h1 = h3 = h5 = 0; mrr = 0.0; per = {}
    for i, q, gs in Q:
        L = f(q); rk = next((n + 1 for n, x in enumerate(L) if x in gs), None)
        per[i] = rk
        h1 += rk == 1; h3 += bool(rk and rk <= 3); h5 += bool(rk and rk <= 5); mrr += (1.0 / rk if rk else 0)
    res[name] = per
    print(f"{name:38s} hit@1 {h1:2d}  hit@3 {h3:2d}  hit@5 {h5:2d}  MRR {mrr/len(Q):.3f}  (n={len(Q)})")
a, d = res['1 statute text only'], res['4 statute + notes + Part I (fused)']
print('rescued by MIML (miss@5 -> hit@5):', [i for i in a if not (a[i] and a[i] <= 5) and d[i] and d[i] <= 5])
print('lost with MIML (hit@5 -> miss@5):', [i for i in a if a[i] and a[i] <= 5 and not (d[i] and d[i] <= 5)])
print('missed by all:', [i for i in a if not any(res[n][i] and res[n][i] <= 5 for n in res)])
json.dump(res, open(__import__('os').environ.get('MIML_EXP_OUT', 'exp1_result.json'), 'w'), indent=1)
if '--gold' in sys.argv:
    for i, q, gs in Q:
        print(i, [(g, (prov[g].get('heading') or '')[:50]) for g in gs if g in prov])
