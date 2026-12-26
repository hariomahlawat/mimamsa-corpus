"""pages7.py <out.json>: quotable or not: the 522 withheld pages, all pages of the 17 letters, 300 other pages (fixed draw)."""
import json,sys,random,collections,cmp7
from r5pages_g import g
import os
X=sorted(cmp7.X); L=json.load(open('<scratch>/r7letters.json')); S='<scratch>/r7/sample300.json'
R={}
def rng(d,a,b):
    r=g(f'/api/documents/{d}/text?from={a}&to={b}'); return {x['page']:[x.get('quotable'),x.get('page_restricted') or x.get('restricted'),__import__('hashlib').sha256(x['text'].encode()).hexdigest()[:12]] for x in r.get('pages',[])}
by=collections.defaultdict(list); [by[d].append(p) for d,p in X]
for d,ps in by.items():
    todo=sorted(ps)
    while todo:
        q=rng(d,todo[0],todo[0]+14)
        if todo[0] not in q: R[f'X|{d}|{todo[0]}']=None; todo=todo[1:]; continue
        for p in list(todo):
            if p in q: R[f'X|{d}|{p}']=q[p]; todo.remove(p)
for d in L:
    p=1
    while (q:=rng(d,p,p+14)):
        R.update({f'L|{d}|{k}':v for k,v in q.items()}); p=max(q)+1
if not os.path.exists(S):
    U=sorted({(e['doc_id'],e['page']) for D in('b7_80','svc2/s_r7','b7_nc_case','b7_nc_fc') for f in __import__('glob').glob(D+'/*.json') for r in [json.load(open(f,encoding='utf-8'))] if 'evidence' in r for l in('evidence','further_provisions') for e in r.get(l) or []}-set(X)); 
    docs=sorted({d for d,_ in U}); rd=random.Random(20261226); out=[]
    while len(out)<300:
        d,p=rd.choice(U); p=max(1,p+rd.randint(-3,3))
        if (d,p) not in set(X) and [d,p] not in out: out.append([d,p])
    json.dump(out,open(S,'w'))
for d,p in json.load(open(S)): R[f'S|{d}|{p}']=rng(d,p,p).get(p)
json.dump(R,open(sys.argv[1],'w'))
for k in 'XLS': print(k,collections.Counter(str((v or ['no page'])[0]) for q,v in R.items() if q[0]==k))
