import json,re,sys,collections; sys.path.insert(0,'.'); from provs import *
K=json.load(open('KEY_FINAL.json')); R={a:{i:json.load(open(f'{d}/{i}.json',encoding='utf-8')) for i in K} for a,d in dict(T='out_T',U='out_U').items()}
OLD={'act-crpc-1973','act-crpc-1973-consolidated','act-evidence-1872'}; REP=OLD|{'regulations-pension-army-part-ii-2008','rules-the-army-and-air-force-disposal-of-private-property-rules-1953'}
def ps(e): return [(e['page'],e['text'])]+[(e[k].get('page') or e['page'],e[k]['text']) for k in('opening','rest') if e.get(k)]
E=lambda r,qs=('evidence','further_provisions'):[e for q in qs for e in r.get(q) or []]
got=lambda es:set().union(*[shown(e['doc_id'],p,t) or set() for e in es for p,t in ps(e)] or [set()])
print('packs',sum(bool(r.get('pack')) for r in R['U'].values()))
for nm,qs in(('all',('evidence','further_provisions')),('main',('evidence',))):
    G={a:{i:{tuple(x) for x in K[i]}&got(E(R[a][i],qs)) for i in K} for a in 'TU'}
    print(nm,'critical',{a:sum(map(len,G[a].values())) for a in G},'LOST',[(i,sorted(G['T'][i]-G['U'][i])) for i in K if G['T'][i]-G['U'][i]],'GAINED',[(i,sorted(G['U'][i]-G['T'][i])) for i in K if G['U'][i]-G['T'][i]])
sig=lambda es:[(e['doc_id'],e['page'],e['text']) for e in es]
ch=[i for i in K if sig(E(R['T'][i]))!=sig(E(R['U'][i]))]; print('changed questions',len(ch))
om=[i for i in K if any(e['doc_id'] in OLD for e in R['U'][i]['evidence'])]; oa=[i for i in K if any(e['doc_id'] in OLD for e in E(R['U'][i]))]; print('old Acts in main list',len(om),om,'anywhere',len(oa),oa)
nonew=[]; dr=collections.Counter(); ar=collections.Counter()
for i in ch:
    a,b=set(sig(E(R['T'][i]))),set(sig(E(R['U'][i]))); [dr.update([x[0][:40]]) for x in a-b]; [ar.update([x[0][:40]]) for x in b-a]
    if not any(x[0] in REP for x in b-a): nonew.append(i)
print('changed without a passage of a repaired document',nonew); print('dropped',dr.most_common(12)); print('added',ar.most_common(12))
L=lambda a:sum(len(e['text']) for i in K for e in R[a][i]['evidence'])/80; print('main list length',round(L('T')),round(L('U')),'passages',sum(len(E(r)) for r in R['T'].values()),sum(len(E(r)) for r in R['U'].values()))
for i in oa[:12]:
    for e in E(R['U'][i]):
        if e['doc_id'] in OLD: print(i,e in R['U'][i]['evidence'],e['doc_id'],e['page'],[p['label'] for p in e.get('provisions') or []],repr(e['text'][:80]),'|',{k:str(v)[:170] for k,v in e.items() if k in('status','page_notices','status_note','document_status','notices')})
