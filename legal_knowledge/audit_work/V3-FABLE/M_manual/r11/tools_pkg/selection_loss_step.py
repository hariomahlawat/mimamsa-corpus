exec(open('part1/lost.py',encoding='utf-8').read().split("O=[]")[0].replace("print(","(lambda *a:None)("))
import builtins; P_=builtins.print
inv={b.split('#')[0]:f for f,b in B.items()}
def nm(u): d,_,n=u.split('|')[0].partition('#'); return (inv.get(d),re.sub(r'^[a-z]*','',n).upper())
O=json.load(open('part1/lost.json')); C=collections.Counter(); ex=collections.defaultdict(list)
for o in O:
    if o['ok'] or min(o['w'],o['m'])>10: continue
    t=T[o['q']]; x=(o['f'],o['n'].replace('-','').upper()); lane=False; top=False; bw=bm=999
    for q in t['queries']:
        lane|=any(nm(u if isinstance(u,str) else name(u))==x for u in q['lane'])
        top|=any(nm(u)==x for h in q['top20'] for u in h['units'])
        for l in('words','meaning'):
            r=rk(q['deep'][l],o['f'],o['n']) or 999
            if l=='words': bw=min(bw,r)
            else: bm=min(bm,r)
    sh=any(nm(u)==x for e in t['shown'] for u in e['units'])
    src='both<=10' if bw<=10 and bm<=10 else 'words' if bw<=10 else 'meaning'
    st='in shown units, text cut' if sh else 'in lane+page list, not shown' if lane and top else 'in lane only' if lane else 'page list only' if top else 'never in lane'
    near='1-3' if min(bw,bm)<=3 else '4-10'
    C[near,src,st]+=1; ex[near,st].append((o['q'],o['f'],o['n'],bw,bm))
for k,v in sorted(C.items()): P_(k,v)
for k,v in ex.items():
    if k[0]=='1-3' or 'cut' in k[1]: P_(k,v)
P_('entitlement docs shown:',collections.Counter(e['doc_id'] for i in T for e in json.load(open(D+i+'.json',encoding='utf-8'))['evidence'] if 'entitlement' in e['doc_id']),'needed',[o for o in O if o['f'].startswith('ent')])
