import sys,json,collections,re,os
sys.path.insert(0,'<scratch>/fable-qual/holdback19'); from provs import *
sys.path.insert(0,'<scratch>/fable-qual/r7'); from cmp7 import X
K=json.load(open(H+'KEY_FINAL.json',encoding='utf-8'))
def parts(e): return [(e['page'],e['text'])]+[((e[k].get('page') or e['page']),e[k]['text']) for k in('opening','rest') if e.get(k)]
def got(r,l): return set().union(*[shown(e['doc_id'],p,t,notes=False) or set() for e in r.get(l) or [] for p,t in parts(e)])
HD=re.compile(r'\A\s*\d{1,4}[A-Z]{0,2}\.\s*[A-Z][^.;:—]{2,220}[.:]?\s*\Z')
full=lambda e:''.join(t for _,t in ([(0,e['opening']['text'])] if e.get('opening') else [])+[(0,e['text'])]+([(0,e['rest']['text'])] if e.get('rest') else []))
def cmp(a,b,ids,key):
    tot=[collections.Counter(),collections.Counter()]; gain=[];lost=[];ch=[]
    for i in ids:
        R=[json.load(open(f'{d}/{i}.json',encoding='utf-8')) for d in(a,b)]; G=[(got(r,'evidence'),got(r,'evidence')|got(r,'further_provisions')) for r in R]
        k={tuple(x) for x in (key.get(i) or [])}
        for t,r,g in zip(tot,R,G):
            t['main']+=len(g[0]&k); t['any']+=len(g[1]&k); t['letters']+=sum(len(full(e)) for e in r['evidence']); t['passages']+=len(r['evidence'])
            t['bare']+=sum(bool(HD.match(full(e))) for e in r['evidence']+(r.get('further_provisions') or []) if e['doc_type'] in('act','rules','regulations'))
            t['withheld']+=sum((e['doc_id'],e['page']) in X for e in r['evidence']+(r.get('further_provisions') or []))
        gain+=[(i,*x) for x in sorted((G[1][1]-G[0][1])&k)]; lost+=[(i,*x) for x in sorted((G[0][1]-G[1][1])&k)]
        A,B=[[(e['doc_id'],e['page'],full(e)) for l in('evidence','further_provisions') for e in r.get(l) or []] for r in R]
        if A!=B: ch.append((i,[(x[0][:34],x[1],x[2][:50],x[2][-40:]) for x in A if x not in B],[(x[0][:34],x[1],x[2][:70]) for x in B if x not in A]))
    print(b,'\n before',dict(tot[0]),'\n after ',dict(tot[1]),'\n gained',gain,'\n lost',lost,'\n changed',len(ch)); return ch
if __name__=='__main__':
    ids=[i for i in K if os.path.exists(f'r7/hd80/{i}.json')]; c=cmp('tr_N5','r7/hd80',ids,K)
    c+=cmp('svc2/n_v5','r7/hd18',[f'{n:02d}' for n in range(18)],{}); c+=cmp('svc2/s_v5','r7/hd48',[f'{n:02d}' for n in range(48)],{})
    for x in c: print(x[0],'\n   -',x[1],'\n   +',x[2])
