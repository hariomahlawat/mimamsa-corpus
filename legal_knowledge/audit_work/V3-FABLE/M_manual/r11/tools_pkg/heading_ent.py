import sys,json
sys.path.insert(0,'<scratch>/fable-qual/holdback19'); from provs import *
K=json.load(open(H+'KEY_FINAL.json',encoding='utf-8')); D='tr_N5/'
def parts(e): return [(e['page'],e['text'])]+[((e[k].get('page') or e['page']),e[k]['text']) for k in('opening','rest') if e.get(k)]
S,T,off,W,ix=load('entitlement_rules_2008'); print('rule spans',{n:(b-a) for n,(a,b) in S.items()})
for i in K:
    r=json.load(open(D+i+'.json',encoding='utf-8')); need=[n for f,n in map(tuple,K[i]) if f.startswith('ent')]
    got=[(l[:3],e['page'],len(e['text']),sorted(n for f,n in (shown(e['doc_id'],p,t) or set()))) for l in('evidence','further_provisions') for e in r.get(l) or [] if 'entitlement' in e['doc_id'] for p,t in parts(e)[:1]]
    also=[x for x in json.dumps(r).split('"') if 'ntitlement Rules' in x and len(x)<200][:3]
    if need or got: print(i,'needed',need,'shown',got,'|',also[:2])
