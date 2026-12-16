"""Offline test of MIML uses other than candidate fusion: query enrichment, and a separate widening lane.
Reads private text from MIML_PRIVATE_UNITS; prints counts and provision ids only."""
import json, re, math, sys, os, collections, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import provision_finding_experiment as B
QS = {'M': B.Q}
hb = os.environ.get('HOLDBACK_N')
if hb and os.path.exists(hb):
    QS['N'] = [(r['id'], r['question'], r['expected_provisions']) for r in map(json.loads, open(hb, encoding='utf-8'))]
MIML = dict(B.NOTES); MIML.update(B.PARA)
bmM = B.BM25(MIML); bmA = B.bmA
def expand(q, m=5, t=8):
    top = bmM.rank(q)[:m]; qt = set(B.tok(q)); sc = collections.Counter()
    for r, uid in enumerate(top):
        tf = collections.Counter(B.tok(MIML[uid]))
        for w, f in tf.items():
            if w in qt or len(w) < 4 or w not in bmA.df: continue      # only words the statute itself uses
            idf = math.log(1 + (bmA.N - bmA.df[w] + 0.5) / (bmA.df[w] + 0.5))
            sc[w] += (1.0 / (r + 1)) * idf * min(f, 3)
    return [w for w, v in sc.most_common(t)]
def enriched(q, **kw):
    return bmA.rank(q + ' ' + q + ' ' + ' '.join(expand(q, **kw)))   # original words count double
def widen(q, keep=5, extra=3):
    base = bmA.rank(q)[:keep]; add = [x for x in B.rrf(B.bmN.rank(q), B.via_paras(q)) if x not in base][:extra]
    return base + add
CFG = {
 'A statute text only (top 5)': (lambda q: bmA.rank(q), 5),
 'A statute text only (top 8)': (lambda q: bmA.rank(q), 8),
 'B naive fusion (top 5)': (lambda q: B.rrf(bmA.rank(q), B.bmN.rank(q), B.via_paras(q)), 5),
 'C MIML query enrichment, statute ranked (top 5)': (lambda q: enriched(q), 5),
 'D statute top 5 kept + 3 MIML-suggested (8 shown)': (lambda q: widen(q), 8),
 'E enrichment top 5 kept + 3 MIML-suggested (8)': (lambda q: (lambda b: b + [x for x in B.rrf(B.bmN.rank(q), B.via_paras(q)) if x not in b][:3])(enriched(q)[:5]), 8),
}
for name, Q in QS.items():
    print('== set', name, 'n=%d' % len(Q)); res = {}
    for c, (f, n) in CFG.items():
        h1 = hn = 0; per = {}
        for i, q, gs in Q:
            L = f(q); rk = next((k + 1 for k, x in enumerate(L) if x in gs), None); per[i] = rk
            h1 += rk == 1; hn += bool(rk and rk <= n)
        res[c] = (per, n); print('  %-50s first %2d  within shown %2d' % (c, h1, hn))
    a = res['A statute text only (top 5)'][0]
    for c in list(CFG)[2:]:
        p, n = res[c]
        print('   ', c[:1], 'gained', [i for i in a if not (a[i] and a[i] <= 5) and p[i] and p[i] <= n], 'lost', [i for i in a if a[i] and a[i] <= 5 and not (p[i] and p[i] <= n)], 'first place lost', sum(1 for i in a if a[i] == 1 and p[i] != 1))
    if name == 'M':
        print('    still missed by E:', [i for i in a if not (res[list(CFG)[5]][0][i] and res[list(CFG)[5]][0][i] <= 8)])
