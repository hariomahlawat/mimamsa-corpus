import sys,json,collections,re
sys.path.insert(0,'<scratch>/fable-qual/holdback19'); from provs import *
K=json.load(open(H+'KEY_FINAL.json',encoding='utf-8')); P={p['id']:p['problem'] for p in json.load(open(H+'PROBLEMS.json',encoding='utf-8'))}; Q={v.strip():k for k,v in P.items()}
T={Q[t['question'].strip()]:t for t in map(json.loads,open('trc/all80.jsonl',encoding='utf-8')) if t['question'].strip() in Q}; print('traces matched',len(T))
print(json.dumps(T['a11']['queries'][0]['deep']['words'][:2]),json.dumps(T['a11']['queries'][0]['lane'][:2])[:400])
B={'army_act':'act-army-1950#s','army_rules':'rules-army-rules-1954#r','regs_vol1':'regulations-army-1987-vol-1#','regs_vol2':'regulations-army-1987-vol-2#','aft_act':'act-armed-forces-tribunal-2007#s','entitlement_rules_2008':'rules-entitlement-casualty-pensionary-awards-2008#r'}
D='tr_N5/'
def parts(e): return [(e['page'],e['text'])]+[((e[k].get('page') or e['page']),e[k]['text']) for k in('opening','rest') if e.get(k)]
def name(x): return x if isinstance(x,str) else x.get('unit') or x.get('id') or x.get('u')
def rk(L,f,n):
    b=B[f]; c=[i for i,x in enumerate(L,1) if name(x) and name(x).startswith(b.split('#')[0]) and re.sub(r'^.*#[a-z]*','',name(x)).upper()==n.replace('-','').upper()]
    return c[0] if c else None
O=[]
for i,k in K.items():
    r=json.load(open(D+i+'.json',encoding='utf-8')); g=set().union(*[shown(e['doc_id'],p,t,notes=False) or set() for l in('evidence','further_provisions') for e in r.get(l) or [] for p,t in parts(e)])
    for f,n in map(tuple,k):
        if i not in T: continue
        w=[rk(q['deep']['words'],f,n) for q in T[i]['queries']]; m=[rk(q['deep']['meaning'],f,n) for q in T[i]['queries']]
        O.append(dict(q=i,f=f,n=n,ok=(f,n) in g,w0=w[0],m0=m[0],w=min([x for x in w if x] or [999]),m=min([x for x in m if x] or [999])))
json.dump(O,open('part1/lost.json','w'))
bk=lambda x:'1-3' if x<=3 else '4-10' if x<=10 else '11-30' if x<=30 else '31-100' if x<=100 else '101-300' if x<=300 else 'never'
for f in list(B)+['all']:
    s=[o for o in O if (f=='all' or o['f']==f)]; 
    for ok in(True,False):
        z=[o for o in s if o['ok']==ok]; c=collections.Counter(bk(min(o['w'],o['m'])) for o in z); print(f,'shown' if ok else 'MISSING',len(z),{a:c[a] for a in('1-3','4-10','11-30','31-100','101-300','never')})
